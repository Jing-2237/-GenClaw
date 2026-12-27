"""Export frozen pairs for CoCoEdit, then check its separately produced scores."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benches import imgedit
from layers.score import ARMS, BASE, HERE, ROOT, manifest, read

DEST = ROOT / "runs/layer-coco"
META = "metafile_imgeditbench.json"
METRICS = ("psnr", "ssim")


def inputs(base, dest, *, export):
    cases = manifest(offline=True)
    archive = HERE / "results.json"
    records = read(archive)["rows"] if archive.exists() else read(base / "blind.json").values()
    hashes = {(r["id"], r["arm"]): r["sha256"] for r in records}
    if len(records) != len(hashes) or set(hashes) != {(k, a) for k in cases for a in ARMS}:
        raise ValueError("Expected one frozen output per planned ID and arm")

    meta = read(ROOT / "data/imgedit" / META)
    selected = {}
    for task, case in cases.items():
        key = case["meta"]["key"]
        item = selected[key] = meta[key]
        for field, path in (("ref_image_path", case["source"]),
                            ("mask_image_path", case["meta"]["mask"])):
            item[field] = Path(os.path.relpath(ROOT / path, dest)).as_posix()
        for arm in ARMS:
            original = base / arm / (task + ".png")
            data = original.read_bytes()
            if hashlib.sha256(data).hexdigest() != hashes[task, arm]:
                raise ValueError(f"Frozen output changed: {original}")
            copy = dest / arm / (key + ".png")
            if export and not copy.exists():
                copy.parent.mkdir(parents=True, exist_ok=True)
                copy.write_bytes(data)
            elif copy.read_bytes() != data:
                raise ValueError(f"CoCoEdit input differs: {copy}")
    path = dest / META
    if export and not path.exists():
        path.write_text(json.dumps(selected, indent=2) + "\n", encoding="ascii")
    elif read(path) != selected:
        raise ValueError(f"CoCoEdit metadata differs: {path}")
    return cases


def compare(base, dest, cases):
    expected = {case["meta"]["key"] for case in cases.values()} | {"mean"}
    for arm in ARMS:
        scores = read(dest / "results_score" / arm / "psnr_ssim.json")
        rows = {row["key"]: row for row in scores}
        if len(rows) != len(scores) or set(rows) != expected:
            raise ValueError(f"{arm}: expected {len(cases)} unique task scores and the mean")
        maxima = dict.fromkeys(METRICS, 0.0)
        for task, case in cases.items():
            ours = imgedit.preservation(ROOT, case, base / arm / (task + ".png"))
            theirs = rows[case["meta"]["key"]]
            for metric in METRICS:
                error = abs(ours[metric] - theirs[metric])
                if not math.isfinite(error) or error > 1e-6:
                    raise ValueError(f"{arm} {task} {metric}: {ours[metric]} vs {theirs[metric]}")
                maxima[metric] = max(maxima[metric], error)
            print(arm, task, *(f"{m}={ours[m]:.9f}" for m in METRICS))
        print(arm, "max absolute differences", maxima, "CoCoEdit means", rows["mean"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--photos", action="store_true")
    profiles.add_argument("--extend", action="store_true")
    parser.add_argument("action", choices=("export", "compare"))
    parser.add_argument("base", type=Path, nargs="?", default=BASE)
    parser.add_argument("--dest", type=Path, default=DEST)
    args = parser.parse_args()
    if args.photos or args.extend:
        from layers import score
        score.use_photos(args.extend)
        HERE = score.HERE
        if args.base == BASE:
            args.base = score.BASE
        if args.dest == DEST:
            args.dest = ROOT / "runs" / (HERE.name+"-coco")
    cases = inputs(args.base, args.dest, export=args.action == "export")
    if args.action == "export":
        print(f"Ready in {args.dest}. Run CoCoEdit separately for direct and code.")
    else:
        compare(args.base, args.dest, cases)
