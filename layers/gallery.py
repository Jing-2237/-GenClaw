"""Generate a portable gallery, or include local research references with --references."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from prepare import BASE, HERE, ROOT, datauri, plans
from benches import imgedit


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(base, refs):
    cases = {c["id"]: c for c in imgedit.prepare(ROOT,0)} if refs else {}
    report = json.loads((HERE / "results.json").read_bytes())
    program = plans()
    rows = report["rows"]
    extras = ["ie-636","ie-710","ie-728"]
    originals, masks = {}, {}
    for k, case in cases.items():
        if k in extras or k in {p["id"] for p in program}:
            originals[k] = datauri(ROOT / case["source"])
            if k not in extras:
                masks[k] = datauri(ROOT / case["meta"]["mask"])
    with (base/"scores.csv").open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f)
        out.writerow(["id","arm","category","prompt","primary","second","psnr","ssim",
                      "ssim_masked","unchanged","preserved_fraction","sha256"])
        for r in rows:
            if checksum(base/r["arm"]/(r["id"]+".png")) != r["sha256"]:
                raise ValueError(r["id"])
            out.writerow([r["id"], r["arm"], r["category"], r["original_prompt"],
                          *(r["judgments"][j]["score"] for j in ("primary","second")),
                          *(r["pixels"][m] for m in ("psnr","ssim","ssim_masked","unchanged",
                                                      "preserved_fraction")),r["sha256"]])
    demo = {}
    if refs:
        demo = {s.stem:datauri(s) for s in (base/"masks/ie-1107").glob("old*.png")}
    diagnostic = json.loads((HERE/"ablation.json").read_bytes())
    if not all((base/"ablation"/(r["id"]+".png")).is_file() for r in diagnostic["rows"]):
        diagnostic = None
    data = dict(originals=originals, masks=masks, rows=rows, summary=report["summary"],
                plans=program, demo=demo, extras=extras, diagnostic=diagnostic,
                booth=(base/"ablation/ie-1122.png").is_file())
    payload=json.dumps(data,ensure_ascii=False).replace("</","<\\/")
    page=(HERE/"viewer.html").read_text(encoding="utf8")
    page=page.replace("/*compose*/",(HERE/"compose.js").read_text(encoding="utf8")).replace("/*data*/",payload)
    (base/"index.html").write_text(page,encoding="utf8")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base",type=Path,nargs="?",default=BASE)
    parser.add_argument("--references",action="store_true",help="Embed local original photos and masks")
    args=parser.parse_args()
    build(args.base,args.references)
