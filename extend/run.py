"""Prepare, render and verify the held-out 42 pairs. Run as python -m extend.run."""
import argparse
import json
from pathlib import Path

from photos.run import ROOT, audit, prepare, score, render
from extend.sample import select

HERE = ROOT / "extend"
BASE = ROOT / "runs/extend"
PROGRAM = HERE / "edits.jsonl"
TARGETS = HERE / "new_objects.json"


def plans():
    return [json.loads(s) for s in PROGRAM.read_text(encoding="utf8").splitlines()]


def validate():
    score.use_photos(True)
    cases = score.manifest()
    chosen = select()
    if list(cases) != [j["id"] for j in chosen]:
        raise ValueError("Reconstructed selection differs")
    for job, item in zip(chosen,plans(),strict=True):
        if any(cases[job["id"]][k] != v for k,v in job.items()):
            raise ValueError("Task mismatch")
        if not item["request"].startswith(job["prompt"] + "\n"):
            raise ValueError("Incorrect edit prompt")
    return chosen


def freeze():
    if (HERE/"assets.json").exists():
        raise FileExistsError("Asset hashes already frozen")
    data = {x.relative_to(BASE).as_posix():render.sha(x)
            for folder in ("inputs","plates","masks","matte","code","direct")
            for x in sorted((BASE/folder).rglob("*.png"))}
    if any(sum(p.startswith(group+"/") for p in data) != 42
           for group in ("inputs","plates","matte","code","direct")):
        raise ValueError("Expected exactly 42 images in each arm, matte and model folder")
    (HERE/"assets.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("sources","crops","targets","render","freeze","audit"))
    parser.add_argument("--out",type=Path)
    parser.add_argument("--only")
    args=parser.parse_args()
    items=plans()
    if args.only:
        items=[i for i in items if i["id"] == args.only]
        if not items or args.stage not in ("targets","render"):
            parser.error("--only requires a known target or render ID")
    if args.stage == "render":
        render.execute(BASE,args.out or BASE,PROGRAM,args.only,TARGETS)
    elif args.stage == "targets":
        prepare.masks(True, items, BASE, TARGETS)
    elif args.stage in ("sources","crops"):
        jobs=validate()
        BASE.mkdir(exist_ok=True,parents=True)
        (BASE/"jobs.json").write_text(json.dumps(jobs,indent=2,ensure_ascii=False),encoding="utf8")
        prepare.crops(items,BASE)
        if args.stage == "sources":
            prepare.masks(False,items,BASE)
    else:
        jobs=validate()
        if args.stage=="freeze":
            freeze()
        audit(items,jobs,BASE,HERE)


if __name__=="__main__":
    main()
