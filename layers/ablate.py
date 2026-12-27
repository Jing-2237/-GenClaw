"""Post-hoc diagnostic. Same generated patch, same placement, switch only layer alpha."""
import argparse
import json
import math
from statistics import mean
from pathlib import Path

from prepare import BASE, HERE, ROOT, plans
from render import execute, sha
from layers.score import manifest, read, unchanged
from benches import imgedit


def run(base, dest, *, extended=False):
    if extended:
        from layers import score
        from extend import run as extension
        score.use_photos(True)
    cases=manifest(offline=True)
    selected=extension.plans() if extended else [p for p in plans() if p["op"] in {"erase","replace"}]
    if extended:
        frozen={r["id"]:r for r in read(base/"blind.json").values() if r["arm"]=="code"}
    else:
        frozen={r["id"]:r for r in read(HERE/"results.json")["rows"] if r["arm"]=="code"}
    for p in selected:
        p["stack"][1].pop("mask")
    dest.mkdir(parents=True,exist_ok=True)
    script=dest/"no_matte.jsonl"
    script.write_text("".join(json.dumps(p,ensure_ascii=False)+"\n" for p in selected),encoding="utf8")
    if extended:
        execute(base,dest,script,object_file=extension.TARGETS)
    else:
        execute(base,dest,script)
    rows=[]
    for p in selected:
        k=p["id"]
        if sha(base/"code"/(k+".png")) != frozen[k]["sha256"]:
            raise ValueError(f"Changed original {k}")
        ref=read(base/"code"/(k+".json"))
        test=read(dest/"code"/(k+".json"))
        if ref["assets"] != test["assets"]:
            raise ValueError(f"Asset mismatch for {k}")
        path=dest/"code"/(k+".png")
        pixels=imgedit.preservation(ROOT,cases[k],path)
        pixels["unchanged"]=unchanged(cases[k],path)
        if extended:
            original=base/"code"/(k+".png")
            frozen[k]["pixels"]=imgedit.preservation(ROOT,cases[k],original)
            frozen[k]["pixels"]["unchanged"]=unchanged(cases[k],original)
        rows.append(dict(id=k,plate=ref["assets"]["plate"],no_matte=test["image"],
                         unmasked=pixels,masked=frozen[k]["pixels"]))
    def aggregate(metric):
        a=[r["unmasked"][metric] for r in rows]
        b=[r["masked"][metric] for r in rows]
        if not all(map(math.isfinite,a+b)):
            raise ValueError(metric)
        return dict(unmasked=mean(a),masked=mean(b),delta=mean(b)-mean(a),
                    wins=sum(y>x for x,y in zip(a,b)),n=len(rows))
    summary={k:aggregate(k) for k in ("psnr","ssim","ssim_masked","unchanged")}
    result=dict(summary=summary,rows=rows)
    (dest/"ablation.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--extend",action="store_true")
    ap.add_argument("--base",type=Path,default=BASE)
    ap.add_argument("--out",type=Path,default=ROOT/"runs/layer-ablation")
    args=ap.parse_args()
    if args.extend:
        if args.base==BASE:
            args.base=ROOT/"runs/extend"
        if args.out==ROOT/"runs/layer-ablation":
            args.out=ROOT/"runs/extend-ablation"
    run(args.base,args.out,extended=args.extend)
