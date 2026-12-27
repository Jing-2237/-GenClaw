"""Paper-aligned scoring for the fixed, paired, 16-task external run."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import secrets
import sys
from pathlib import Path
from statistics import mean

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from benches import genevalpp, imgedit

ARMS = ("direct", "guided")
BENCHES = {"ge": genevalpp, "ie": imgedit}
FIELD = ROOT / "runs/field"
ARCHIVE = ROOT / "study/results.json"


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest():
    cases = read(ROOT / "runs/mini/manifest.json")["cases"]
    if cases != genevalpp.prepare(ROOT) + imgedit.prepare(ROOT):
        raise ValueError("Expected the original one-per-category mini manifest")
    return {c["id"]: c for c in cases}


def materialize(case, path):
    """Capture exactly the judge payload constructed by the shared adapters."""
    files = {}

    class Captured(Exception):
        pass

    def capture(messages, **kwargs):
        content = messages[-1]["content"]
        text = content[0]["text"]
        if case["bench"] == "genevalpp":
            text = messages[0]["content"] + "\n\n" + text
            encoded = content[1]["image_url"]["url"].split(",", 1)[1]
            files["after.jpg"] = base64.b64decode(encoded, validate=True)
        else:
            files["before.jpg"] = Path(content[1]["path"]).read_bytes()
            files["after.png"] = Path(content[2]["path"]).read_bytes()
        files["rubric.txt"] = text.encode("utf8")
        raise Captured

    try:
        BENCHES[case["id"][:2]].score(ROOT, case, path, capture)
    except Captured:
        return files
    raise RuntimeError("No judge input produced")


def blind(task, folder):
    cases = manifest()
    pairs = [(key, arm) for key in cases if key.startswith(task + "-") for arm in ARMS]
    keyfile = FIELD / f"blind_{task}.json"
    previous = read(keyfile) if keyfile.exists() else None
    if previous:
        pairs = [(item["id"], item["arm"]) for item in previous.values()]
    else:
        secrets.SystemRandom().shuffle(pairs)
    mapping = {}
    for i, (key, arm) in enumerate(pairs, 1):
        label = f"s{i:02d}"
        path = FIELD / arm / (key + ".png")
        files = materialize(cases[key], path)
        mapping[label] = {"id": key, "arm": arm, "sha256": digest(path.read_bytes()),
                          "inputs": {name: digest(data) for name, data in files.items()}}
        if previous and previous[label] != mapping[label]:
            raise ValueError(f"{label} changed. Do not reuse judgments.")
        dest = folder / task / label
        dest.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (dest / name).write_bytes(data)
    write(keyfile, mapping)
    print(f"{len(mapping)} anonymous samples in {folder / task}")


def inputs(case, arm, base):
    k = case["id"]
    path = base / arm / (k + ".png")
    meta = read(path.with_suffix(".json"))
    if (meta["id"], meta["arm"], meta["source"]) != (k, arm, case["source"]):
        raise ValueError(f"Incorrect task/source {k}/{arm}")
    original = case["prompt"]
    matches = (meta["prompt"] == original if arm == "direct"
               else meta["prompt"].startswith(original + "\n"))
    if not matches:
        raise ValueError(f"Incorrect prompt {k}/{arm}")
    if k.startswith("ge-") and arm == "guided":
        if meta["sketch"] != f"sketch/{k}/step2_draft.png":
            raise ValueError(f"Bad draft path for {k}")
        meta["draft_sha256"] = digest((base / arm / meta["sketch"]).read_bytes())
    with Image.open(path) as image:
        if image.format != "PNG":
            raise ValueError(f"Expected a PNG: {path}")
        dimensions = list(image.size)
        image.verify()
    return path, meta, dimensions


def checksums(files):
    return {k: digest(v) for k, v in files.items()}


def grade(case, path, raw, rubric):
    if isinstance(raw, dict):
        raw = json.dumps(raw, ensure_ascii=False)
    parsed = BENCHES[case["id"][:2]].score(ROOT, case, path, lambda *a, **kw: raw)
    if case["bench"] == "imgedit":
        expected = [line.split(":")[0].strip() for line in rubric.splitlines()
                    if ": A number from 1 to 5" in line]
        if list(parsed["ratings"]) != expected:
            raise ValueError(f"Unexpected dimensions for {case['id']}: {parsed['ratings']}")
    else:
        parsed["raw"] = raw
    return parsed


def report(rows):
    """Exactly one pair per category. No substitution or implicit weighting."""
    grouped = {(r["id"], r["arm"]): r for r in rows}
    if len(grouped) != len(rows):
        raise ValueError("Duplicated outputs")
    for k in {r["id"] for r in rows}:
        if any((k, arm) not in grouped for arm in ARMS):
            raise ValueError(f"Incomplete pair for {k}")
        if len({grouped[k, arm]["category"] for arm in ARMS}) != 1:
            raise ValueError(f"Different categories for {k}")
    by_task = {}
    for task, cats in (("ge", genevalpp.TAGS), ("ie", imgedit.CATEGORIES)):
        keys = sorted(k for k, a in grouped if k.startswith(task + "-") and a == ARMS[0])
        for arm in ARMS:
            if sorted(grouped[k, arm]["category"] for k in keys) != sorted(cats):
                raise ValueError("Missing or duplicate categories")
        by_task[task] = keys
    if len(grouped) != 2 * sum(map(len, by_task.values())):
        raise ValueError("Unpaired outputs")

    def compare(keys, access):
        cols = {a: [access(grouped[k, a]) for k in keys] for a in ARMS}
        if any(v is None for col in cols.values() for v in col):
            raise ValueError("Missing score in planned denominator")
        delta = [y - x for x, y in zip(*cols.values())]
        return dict(n=len(delta), **{a: mean(col) for a, col in cols.items()},
                    delta=mean(delta), wins=sum(x > 0 for x in delta),
                    ties=delta.count(0), losses=sum(x < 0 for x in delta))

    gen, edit = by_task["ge"], by_task["ie"]
    seven = [k for k in edit if grouped[k, ARMS[0]]["category"] not in ("style", "extract")]
    six = [k for k in edit if grouped[k, ARMS[0]]["category"] not in imgedit.SKIP]
    summary = {}
    for judge in rows[0]["judgments"]:
        def score(row):
            return row["judgments"][judge]["score"]
        summary[judge] = {
            "genevalpp": compare(gen, score),
            "imgedit9": compare(edit, score),
            "imgedit7": compare(seven, score),
        }
    summary["pixels"] = {m: compare(six, lambda r: r["pixels"][m])
                         for m in ("psnr", "ssim", "ssim_masked")}
    if "second" in summary:
        for task, keys in by_task.items():
            differences = []
            for k in keys:
                for arm in ARMS:
                    j = grouped[k, arm]["judgments"]
                    differences.append(abs(j["primary"]["score"] - j["second"]["score"]))
            summary[task + "_agreement"] = dict(n=len(differences), equal=differences.count(0),
                                                mean_absolute_difference=mean(differences))
    return summary


def make_row(case, arm, base, entry, ratings):
    path, meta, dimensions = inputs(case, arm, base)
    files = materialize(case, path)
    if digest(path.read_bytes()) != entry["sha256"] or checksums(files) != entry["inputs"]:
        raise ValueError(f"Judged files changed for {case['id']}/{arm}")
    parsed = {j: grade(case, path, raw, files["rubric.txt"].decode("utf8"))
              for j, raw in ratings.items()}
    pixels = imgedit.preservation(ROOT, case, path) if case["bench"] == "imgedit" else {}
    return dict(**entry, category=case["category"], original_prompt=case["prompt"],
                generation=meta, size=dimensions, judgments=parsed, pixels=pixels)


def collect(folder):
    cases = manifest()
    rows = []
    for task in BENCHES:
        mapping = read(FIELD / f"blind_{task}.json")
        ratings = {j: read(folder / f"ratings_{task}{i}.json")
                   for i, j in enumerate(("primary", "second"), 1)}
        if any(set(scores) != set(mapping) for scores in ratings.values()):
            raise ValueError(f"Incomplete rating set for {task}")
        for label, entry in mapping.items():
            files = {n: (folder / task / label / n).read_bytes() for n in entry["inputs"]}
            if checksums(files) != entry["inputs"]:
                raise ValueError(f"Review packet changed for {task}/{label}")
            rows.append(make_row(cases[entry["id"]], entry["arm"], FIELD,
                                 dict(entry, label=label),
                                 {j: scores[label] for j, scores in ratings.items()}))
    rows.sort(key=lambda r: (list(cases).index(r["id"]), r["arm"]))
    data = {"protocol": "mini32 / surrogate / Codex image tool / two blinded Codex reviews",
            "summary": report(rows), "rows": rows}
    write(FIELD / "results.json", data)
    return data


def compare_archive(old, new):
    if isinstance(old, float) and isinstance(new, (int, float)) and abs(old-new) < 1e-6:
        return
    if isinstance(old, dict) and isinstance(new, dict) and old.keys() == new.keys():
        for k in old:
            compare_archive(old[k], new[k])
    elif isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        for x, y in zip(old, new):
            compare_archive(x, y)
    elif old != new:
        raise ValueError(f"Replay mismatch: {str(old)[:100]} vs {str(new)[:100]}")


def replay(base, archive=ARCHIVE):
    saved = read(archive)
    cases = manifest()
    rows = []
    for r in saved["rows"]:
        entry = {k: r[k] for k in ("id", "arm", "label", "sha256", "inputs")}
        row = make_row(cases[r["id"]], r["arm"], base, entry,
                       {j: val["raw"] for j, val in r["judgments"].items()})
        compare_archive(r, row)
        rows.append(row)
    compare_archive(saved["summary"], report(rows))
    print("Verified 32 PNGs, 7 draft PNGs, 64 recorded judgments and 12 pixel comparisons.")
    folder = base / "geometry"
    if (folder / "extra.png").exists():
        diag = read(ROOT / "study/diagnosis.json")
        case = cases[diag["case"]]
        frozen = next(r for r in rows if r["id"] == diag["case"] and r["arm"] == "guided")
        compare_archive(diag["prompt"], frozen["generation"]["prompt"])
        compare_archive(diag["geometry"], read(folder / "geometry.json"))
        compare_archive(diag["hashes"]["upstream.png"], frozen["generation"]["draft_sha256"])
        for name, expected in diag["hashes"].items():
            compare_archive(expected, digest((folder / name).read_bytes()))
        extra = folder / "extra.png"
        files = materialize(case, extra)
        compare_archive(diag["inputs"], checksums(files))
        for review in diag["reviews"]:
            grade(case, extra, review, files["rubric.txt"].decode("utf8"))
        print("Verified the separate post-hoc ge-041 trial. It is excluded from the summary.")
    return saved


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("blind")
    p.add_argument("task", choices=BENCHES)
    p.add_argument("folder", type=Path)
    sub.add_parser("collect").add_argument("folder", type=Path)
    p = sub.add_parser("replay")
    p.add_argument("base", type=Path, nargs="?", default=FIELD)
    args = parser.parse_args()
    if args.cmd == "blind":
        blind(args.task, args.folder)
    else:
        data = collect(args.folder) if args.cmd == "collect" else replay(args.base)
        print(json.dumps(data["summary"], indent=2))
