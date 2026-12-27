"""Audit the frozen input/output assets and reproduce the post-hoc sensitivity analysis."""
import argparse
import json
from pathlib import Path
from statistics import mean

from prepare import BASE, HERE, ROOT, plans
from render import sha
from layers.score import read, manifest, ARMS
from benches import imgedit


def snapshot(base):
    cases=manifest(offline=True)
    rows=read(HERE/"results.json")["rows"]
    frozen={(row["id"],row["arm"]):row["sha256"] for row in rows}
    plate_prompts=read(HERE/"plate_prompts.json")
    layers={}
    for item in plans():
        k=item["id"]
        case=cases[k]
        direct=read(base/"direct"/(k+".json"))
        if any(direct[key]!=case[key] for key in ("id","source","prompt")):
            raise ValueError(f"Wrong direct input for {k}")
        for arm in ARMS:
            if sha(base/arm/(k+".png"))!=frozen[k,arm]:
                raise ValueError(f"Frozen output mismatch: {k}/{arm}")
        log=read(base/"code"/(k+".json"))
        if log["plan"]!=item or log["image"]!=frozen[k,"code"]:
            raise ValueError(f"Plan or trace mismatch: {k}")
        assets={"source":case["meta"]["source_sha256"]}
        if item["op"]!="tint":
            plate=read(base/"plates"/(k+".json"))
            expected=case["source"] if item["roi"] is None else f"runs/layer/inputs/{k}.png"
            if (plate["id"],plate["prompt"],plate["source"])!=(k,plate_prompts[k[3:]],expected):
                raise ValueError(f"Plate request mismatch: {k}")
            assets["plate"]=sha(base/"plates"/(k+".png"))
        for path in (base/"masks"/k).glob("*.png"):
            assets[path.stem]=sha(path)
        if log["assets"]!=assets or log["matte"]!=sha(base/"matte"/(k+".png")):
            raise ValueError(f"Layer inputs changed for {k}")
        layers[k]={"assets":assets,"matte":log["matte"],"chromium":log["chromium"]}
        if item["roi"]:
            layers[k]["crop"]=sha(base/"inputs"/(k+".png"))
    benchmark=imgedit.prepare(ROOT,0)
    examples={}
    for k in ["636","710","728"]:
        case=next(c for c in benchmark if c["id"]=="ie-"+k)
        record=read(base/"style"/("ie-"+k+".json"))
        if (record["source"],record["prompt"])!=(case["source"],case["prompt"]):
            raise ValueError("Style request changed")
        examples[k]=dict(record,sha256=sha(base/"style"/("ie-"+k+".png")))
    style=[c for c in benchmark if c["category"]=="style"]
    inventory=dict(tasks=len(benchmark),paths=len({c["source"] for c in benchmark}),
                   unique_bytes=len({c["meta"]["source_sha256"] for c in benchmark}),
                   style_tasks=len(style),style_sources=len({c["meta"]["source_sha256"] for c in style}),
                   style_instructions=len({c["prompt"] for c in style}))
    sensitivity={}
    for arm in ARMS:
        group=[r for r in rows if r["arm"]==arm and r["id"] not in {"ie-1140","ie-243"}]
        sensitivity[arm]={m:mean(r["pixels"][m] for r in group)
                          for m in ("psnr","ssim","ssim_masked","unchanged")}
        sensitivity[arm]["primary"]=mean(r["judgments"]["primary"]["score"] for r in group)
    return dict(inventory=inventory,exclude_1140_243=sensitivity,layers=layers,style=examples,
                booth_fix=sha(base/"ablation/ie-1122.png"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base",type=Path,nargs="?",default=BASE)
    parser.add_argument("--record",type=Path,help="Write a separate snapshot instead of comparing")
    args=parser.parse_args()
    data=snapshot(args.base)
    if args.record:
        with args.record.open("x",encoding="utf8") as out:
            json.dump(data,out,ensure_ascii=False,indent=2)
            out.write("\n")
    else:
        expected=read(HERE/"assets.json")
        if data!=expected:
            raise ValueError("Asset audit mismatch")
        for row in read(HERE/"ablation.json")["rows"]:
            if sha(args.base/"ablation"/(row["id"]+".png"))!=row["no_matte"]:
                raise ValueError("Ablation PNG changed")
    print("Checked",len(data["layers"]),"paired tasks and",len(data["style"]),"style examples")
    print(data["inventory"])
