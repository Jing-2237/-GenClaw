"""Reproduce preparation, layer execution or integrity checks for the 18 photographs."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(ROOT/"layers")]
from layers import score, render, prepare
from PIL import Image

BASE = ROOT / "runs/photos"
PROGRAM = HERE / "edits.jsonl"
OBJECTS = HERE / "new_objects.json"


def plans():
    return [json.loads(line) for line in PROGRAM.read_text(encoding="utf8").splitlines()]


def requests(items):
    score.use_photos()
    cases = score.manifest()
    jobs = []
    for item in items:
        k = item["id"]
        case = cases[k]
        if not item["request"].startswith(case["prompt"] + "\n"):
            raise ValueError(f"{k}: mismatched edit instruction")
        jobs.append({key: case[key] for key in ("id", "source", "prompt", "category")})
    return jobs


def audit(items, jobs, base, profile=HERE):
    objects = score.read(profile/"new_objects.json")
    for name, digest in score.read(profile/"assets.json").items():
        if render.sha(base/name) != digest:
            raise ValueError(f"Changed archived asset: {name}")
    archive = profile/"results.json"
    known = {(r["id"], r["arm"]): r["sha256"] for r in score.read(archive)["rows"]} if archive.exists() else {}
    seen = set()
    for item, job in zip(items, jobs, strict=True):
        k = job["id"]
        plate_job = dict(id=k, source=f"runs/{profile.name}/inputs/{k}.png", prompt=item["request"])
        for folder, expected in (("plates", plate_job), ("direct", job)):
            if score.read(base/folder/(k+".json")) != expected:
                raise ValueError(f"{folder}/{k}: request mismatch")
        trace = score.read(base/"code"/(k+".json"))
        assets = dict(source=ROOT/job["source"], plate=base/"plates"/(k+".png"))
        for prefix, boxes in [("old", item["boxes"]), ("new", objects.get(k, []))]:
            for i, box in enumerate(boxes):
                name = prefix + str(i)
                path = assets[name] = base/"masks"/k/(name+".png")
                if score.read(path.with_suffix(".json"))["box"] != box:
                    raise ValueError(f"{k}: {name} box mismatch")
        if trace["plan"] != item or trace["assets"] != {s:render.sha(p) for s,p in assets.items()}:
            raise ValueError(f"{k}: invalid rendering trace")
        for name, folder in [("image","code"), ("matte","matte")]:
            if render.sha(base/folder/(k+".png")) != trace[name]:
                raise ValueError(f"{k}: {name} mismatch")
        for folder in ("direct","plates","code"):
            path = base/folder/(k+".png")
            with Image.open(path) as img:
                img.verify()
            h = render.sha(path)
            if h in seen or (known and folder != "plates" and h != known[k, folder]):
                raise ValueError(f"{k}: duplicate or changed result in {folder}")
            seen.add(h)
    print(f"Verified {len(jobs)} photo pairs with distinct assets, prompts and layer traces.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["sources","crops","targets","render","audit"])
    parser.add_argument("--base", type=Path, default=BASE)
    parser.add_argument("--out", type=Path, help="Separate render destination")
    parser.add_argument("--only", help="Render only one ID")
    args = parser.parse_args()
    items = plans()
    if args.stage == "sources":
        jobs = requests(items)
        args.base.mkdir(parents=True, exist_ok=True)
        (args.base/"jobs.json").write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf8")
        prepare.crops(items, args.base)
        prepare.masks(False, items, args.base)
    elif args.stage == "crops":
        prepare.crops(items, args.base)
    elif args.stage == "targets":
        prepare.masks(True, items, args.base, OBJECTS)
    elif args.stage == "render":
        render.execute(args.base, args.out or args.base, PROGRAM, args.only, OBJECTS)
    else:
        audit(items, requests(items), args.base)
