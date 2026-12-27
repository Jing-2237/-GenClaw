"""Execute the checked-in JSONL layer programs on the frozen images and predicted masks."""
import argparse
import hashlib
import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright
from prepare import BASE, HERE, datauri, savepng, source


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def execute(base=BASE, destination=BASE, script=HERE/"plans.jsonl", only=None,
            object_file=HERE/"new_objects.json"):
    plans = [json.loads(s) for s in script.read_text(encoding="utf8").splitlines() if s.strip()]
    names = set()
    new_objects = json.loads(object_file.read_bytes())
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.getenv("GC_CHANNEL") or None, args=["--disable-gpu"])
        page = browser.new_page()
        page.route("**/*", lambda route: route.abort())
        for item in plans:
            k = item["id"]
            if not k.startswith("ie-") or not k[3:].isdigit() or k in names:
                raise ValueError(k)
            names.add(k)
            if only and k != only:
                continue
            assets = {"source": source(item)}
            if item["op"] != "tint":
                assets["plate"] = base/"plates"/(k+".png")
            for prefix, boxes in (("old", item["boxes"]), ("new", new_objects.get(k,[]))):
                for i in range(len(boxes)):
                    assets[prefix+str(i)] = base/"masks"/k/(prefix+str(i)+".png")
            layer_stack = item["stack"]
            if not layer_stack or any(l["src"] not in ("source","tint","plate","shadow") for l in layer_stack):
                raise ValueError("Bad layer list")
            data = page.evaluate((HERE/"compose.js").read_text(encoding="utf8"),
                                 {"assets": {name:datauri(path) for name,path in assets.items()},
                                  "plan":item, "stack":layer_stack})
            output = destination/"code"/(k+".png")
            savepng(output, data["image"])
            mask = destination/"matte"/(k+".png")
            savepng(mask, data["matte"])
            log = dict(id=k, plan=item, chromium=browser.version,
                       assets={name:sha(path) for name,path in assets.items()},
                       matte=sha(mask), image=sha(output))
            output.with_suffix(".json").write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding="utf8")
            print(k, log["image"][:12], flush=True)
        browser.close()
    if only and only not in names:
        raise ValueError(f"Unknown ID {only}")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",type=Path,default=BASE)
    parser.add_argument("--out",type=Path,default=BASE)
    parser.add_argument("--program",type=Path,default=HERE/"plans.jsonl")
    parser.add_argument("--only",help="Render only this task ID, e.g. ie-519")
    args=parser.parse_args()
    execute(args.base,args.out,args.program,args.only)
