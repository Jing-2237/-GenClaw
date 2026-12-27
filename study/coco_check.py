"""Export CoCoEdit inputs and compare its separate CLI's results, without importing it."""
from __future__ import annotations

import argparse
import math
import os
import shutil
from pathlib import Path

from evaluate import ARMS, FIELD, ROOT, imgedit, inputs, manifest, read, write

DEST = ROOT / "runs/coco_check"


def export(base):
    meta = read(ROOT / "data/imgedit/metafile_imgeditbench.json")
    selected = {}
    for case in manifest().values():
        if not case["source"]:
            continue
        k = case["meta"]["key"]
        item = selected[k] = meta[k]
        for field, path in (("ref_image_path", case["source"]),
                            ("mask_image_path", case["meta"]["mask"])):
            item[field] = Path(os.path.relpath(ROOT / path, DEST)).as_posix()
        for arm in ARMS:
            output, _, _ = inputs(case, arm, base)
            folder = DEST / arm
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(output, folder / (k + ".png"))
    write(DEST / "metafile_imgeditbench.json", selected)
    print(f"Ready for CoCoEdit in {DEST}. Score direct and guided separately.")


def compare(base):
    cases = [c for c in manifest().values() if c["source"] and c["category"] not in imgedit.SKIP]
    for arm in ARMS:
        official = read(DEST / "results_score" / arm / "psnr_ssim.json")
        rows = {r["key"]: r for r in official}
        if set(rows) != {c["meta"]["key"] for c in cases} | {"mean"} or len(official) != 7:
            raise ValueError("Expected six eligible tasks and the mean")
        errors = []
        for c in cases:
            output = base / arm / (c["id"] + ".png")
            ours = imgedit.preservation(ROOT, c, output)
            theirs = rows[c["meta"]["key"]]
            for metric in ("psnr", "ssim"):
                error = abs(ours[metric] - theirs[metric])
                if not math.isfinite(error) or error > 1e-6:
                    raise ValueError(f"{arm} {c['id']} {metric} mismatch: {error}")
                errors.append(error)
            print(arm, c["id"], *(round(ours[k], 6) for k in
                                   ("psnr", "ssim", "ssim_masked", "preserved_fraction")))
        print(arm, "max absolute error", max(errors), "upstream means", rows["mean"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["export", "compare"])
    parser.add_argument("base", type=Path, nargs="?", default=FIELD)
    args = parser.parse_args()
    (export if args.action == "export" else compare)(args.base)
