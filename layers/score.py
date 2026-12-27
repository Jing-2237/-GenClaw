"""Blind, collect and replay an ImgEdit paired experiment."""
from __future__ import annotations

import argparse
import json
import secrets
import sys
from collections import Counter
from pathlib import Path
from statistics import mean

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from benches import imgedit
from study import evaluate

HERE = ROOT / "layers"
BASE = ROOT / "runs/layer"
ARMS = ("direct", "code")
JUDGES = ("primary", "second")
METRICS = ("psnr", "ssim", "ssim_masked", "preserved_fraction", "unchanged")
CATEGORIES = {"erase": "remove", "replace": "replace", "background": "background", "tint": "adjust"}
COUNTS = dict.fromkeys(CATEGORIES.values(), 3)
SCRIPT = "plans.jsonl"
LABELS = tuple(f"s{i:02d}" for i in range(1, 25))


def use_photos(extended=False):
    """Select the independent photographic sample for this CLI process."""
    global HERE, BASE, CATEGORIES, COUNTS, LABELS, SCRIPT
    name = "extend" if extended else "photos"
    HERE, BASE = ROOT / name, ROOT / "runs" / name
    CATEGORIES = {"erase": "remove", "adjust": "adjust", "replace": "replace"}
    COUNTS = dict.fromkeys(CATEGORIES.values(),14) if extended else {"remove": 9, "adjust": 8, "replace": 1}
    LABELS = tuple(f"s{i:02d}" for i in range(1, 1 + sum(COUNTS.values()) * len(ARMS)))
    SCRIPT = "edits.jsonl"


def read(path):
    def unique(items):
        if len(dict(items)) != len(items):
            raise ValueError(f"Duplicate JSON key in {path}")
        return dict(items)
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def plan():
    lines = (HERE / SCRIPT).read_text(encoding="utf8").splitlines()
    tasks = [json.loads(line) for line in lines]
    ids = {t["id"]: CATEGORIES[t["op"]] for t in tasks}
    if len(tasks) != len(ids) or Counter(ids.values()) != COUNTS:
        raise ValueError(f"Expected unique tasks with counts {COUNTS}")
    return ids


def manifest(offline=False):
    if offline:
        for name in imgedit.HASHES:
            if not (ROOT / "data/imgedit" / name).is_file():
                raise FileNotFoundError(f"Offline replay needs cached data/imgedit/{name}")
    ids = plan()
    available = {c["id"]: c for c in imgedit.prepare(ROOT, 0)}
    if any(k not in available or available[k]["category"] != cat for k, cat in ids.items()):
        raise ValueError("Layer plan and ImgEdit categories disagree")
    return {k: available[k] for k in ids}


def check_mapping(mapping, cases):
    expected = {(k, a) for k in cases for a in ARMS}
    if set(mapping) != set(LABELS) or {(v["id"], v["arm"]) for v in mapping.values()} != expected:
        raise ValueError("Expected exactly one anonymous sample per planned task and arm")


def packet(case, arm, base):
    path = base / arm / (case["id"] + ".png")
    with Image.open(path) as img:
        if img.format != "PNG":
            raise ValueError(f"Expected PNG: {path}")
        size = list(img.size)
    files = evaluate.materialize(case, path)
    inputs = evaluate.checksums(files)
    entry = dict(id=case["id"], arm=arm, size=size, sha256=inputs["after.png"],
                 mask_sha256=case["meta"]["mask_sha256"], inputs=inputs)
    return path, files, entry


def blind(folder):
    cases = manifest()
    keyfile = BASE / "blind.json"
    previous = read(keyfile) if keyfile.exists() else None
    if previous is None:
        if folder.exists() and any(folder.iterdir()):
            raise ValueError("Use an empty review directory for a new randomization")
        pairs = [(k, a) for k in cases for a in ARMS]
        secrets.SystemRandom().shuffle(pairs)
    else:
        check_mapping(previous, cases)
        pairs = [(previous[s]["id"], previous[s]["arm"]) for s in LABELS]

    mapping, packets = {}, {}
    for label, (k, arm) in zip(LABELS, pairs, strict=True):
        _, packets[label], mapping[label] = packet(cases[k], arm, BASE)
    if previous is not None and previous != mapping:
        raise ValueError("Inputs changed since blinding. Do not reuse judgments.")
    if previous is None:
        evaluate.write(keyfile, mapping)
    for label, files in packets.items():
        dest = folder / label
        dest.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            path = dest / name
            if path.exists() and path.read_bytes() != data:
                raise ValueError(f"Existing review packet differs: {path}")
            path.write_bytes(data)
    print(f"{len(mapping)} anonymous samples in {folder}")


def unchanged(case, path):
    """Fraction of preserved pixels with three identical 8-bit RGB channels."""
    with (Image.open(ROOT / case["source"]) as src, Image.open(path) as dst,
          Image.open(ROOT / case["meta"]["mask"]) as mask):
        # Match imgedit.preservation before normalization, including threshold order.
        ref = np.asarray(src.convert("RGB"))
        rgb = dst.convert("RGB")
        if rgb.size != src.size:
            rgb = rgb.resize(src.size, Image.Resampling.BILINEAR)
        keep = np.asarray(mask.convert("L")) > 128
        if mask.size != src.size:
            keep = np.asarray(Image.fromarray(keep).resize(src.size, Image.Resampling.NEAREST))
        if case["category"] == "background":
            keep = ~keep
        if not keep.any():
            raise ValueError(f"Empty preservation mask for {case['id']}")
        return float((ref == np.asarray(rgb)).all(axis=2)[keep].mean())


def make_row(case, base, label, entry, answers, folder=None):
    path, files, current = packet(case, entry["arm"], base)
    if current != entry:
        raise ValueError(f"Inputs changed for {label}")
    if folder is not None:
        submitted = {name: (folder / label / name).read_bytes() for name in files}
        if evaluate.checksums(submitted) != current["inputs"]:
            raise ValueError(f"Review packet changed for {label}")
    if set(answers) != set(JUDGES) or not all(isinstance(v, str) for v in answers.values()):
        raise ValueError(f"Expected two raw review strings for {label}")
    rubric = files["rubric.txt"].decode("utf8")
    judgments = {j: evaluate.grade(case, path, answers[j], rubric) for j in JUDGES}
    pixels = imgedit.preservation(ROOT, case, path)
    pixels["unchanged"] = unchanged(case, path)
    return dict(**current, label=label, category=case["category"], original_prompt=case["prompt"],
                judgments=judgments, pixels=pixels)


def report(rows):
    """Pair by planned ID. Positive differences and wins favor the code arm."""
    ids = plan()
    grouped = {(r["id"], r["arm"]): r for r in rows}
    expected = {(k, arm) for k in ids for arm in ARMS}
    if len(grouped) != len(rows) or set(grouped) != expected:
        raise ValueError("Incomplete, duplicate or unplanned pair")
    if any(r["category"] != ids[r["id"]] for r in rows):
        raise ValueError("Unexpected category for planned pair")

    def summarize(keys):
        def compare(access):
            cols = {a: [access(grouped[k, a]) for k in keys] for a in ARMS}
            if any(v is None for col in cols.values() for v in col):
                raise ValueError("Missing score in planned denominator")
            delta = [y - x for x, y in zip(cols["direct"], cols["code"])]
            return dict(n=len(keys), direct=mean(cols["direct"]), code=mean(cols["code"]),
                        delta=mean(delta), wins=sum(d > 0 for d in delta),
                        ties=delta.count(0), losses=sum(d < 0 for d in delta))

        summary = {j: compare(lambda r: r["judgments"][j]["score"]) for j in JUDGES}
        summary["pixels"] = {m: compare(lambda r: r["pixels"][m]) for m in METRICS}
        reviews = [grouped[k, a]["judgments"] for k in keys for a in ARMS]
        diffs = [abs(j["primary"]["score"] - j["second"]["score"]) for j in reviews]
        summary["agreement"] = dict(n=len(diffs), equal=diffs.count(0),
                                    mean_absolute_difference=mean(diffs))
        return summary

    return {"all": summarize(list(ids)),
            "by_category": {cat: summarize([k for k in ids if ids[k] == cat])
                            for cat in CATEGORIES.values()}}


def collect(folder):
    cases = manifest()
    mapping = read(BASE / "blind.json")
    check_mapping(mapping, cases)
    reviews = {j: read(folder / f"ratings{i}.json") for i, j in enumerate(JUDGES, 1)}
    if any(set(scores) != set(LABELS) for scores in reviews.values()):
        raise ValueError("Incomplete or unexpected review labels")
    rows = [make_row(cases[entry["id"]], BASE, label, entry,
                     {j: reviews[j][label] for j in JUDGES}, folder)
            for label, entry in mapping.items()]
    rows.sort(key=lambda r: (list(cases).index(r["id"]), ARMS.index(r["arm"])))
    data = {"summary": report(rows), "rows": rows}
    evaluate.write(BASE / "results.json", data)
    return data


def replay(base):
    saved = read(HERE / "results.json")
    cases = manifest(offline=True)
    labels = {r["label"]: r for r in saved["rows"]}
    if len(labels) != len(saved["rows"]):
        raise ValueError("Duplicate anonymous label")
    check_mapping(labels, cases)
    rows = []
    for label, old in labels.items():
        entry = {k: old[k] for k in ("id", "arm", "size", "sha256", "mask_sha256", "inputs")}
        answers = {j: review["raw"] for j, review in old["judgments"].items()}
        row = make_row(cases[old["id"]], base, label, entry, answers)
        evaluate.compare_archive(old, row)
        rows.append(row)
    data = {"summary": report(rows), "rows": rows}
    evaluate.compare_archive(saved["summary"], data["summary"])
    print(f"Verified {len(rows)} PNGs, {len(rows)*len(JUDGES)} recorded judgments "
          f"and {len(rows)} preservation measurements.")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--photos", action="store_true")
    profiles.add_argument("--extend", action="store_true")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for command in ("blind", "collect"):
        sub.add_parser(command).add_argument("folder", type=Path)
    sub.add_parser("replay").add_argument("base", type=Path)
    args = parser.parse_args()
    if args.photos or args.extend:
        use_photos(args.extend)
    if args.cmd == "blind":
        blind(args.folder)
    else:
        data = collect(args.folder) if args.cmd == "collect" else replay(args.base)
        print(json.dumps(data["summary"], indent=2, allow_nan=False))
