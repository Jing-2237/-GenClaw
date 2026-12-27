"""CPU-only preparation. No evaluation masks are inputs to segmentation or rendering."""
import argparse
import base64
import json
import sys
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from benches import imgedit
from layers.segment import segment

HERE = ROOT / "layers"
BASE = ROOT / "runs/layer"


def plans():
    return [json.loads(line) for line in (HERE / "plans.jsonl").read_text(encoding="utf8").splitlines()]


def source(item):
    k = item["id"].split("-")[1]
    task = json.loads(imgedit._asset(ROOT / "data/imgedit", "basic_edit.json").read_bytes())[k]
    return ROOT / "data/imgedit/source" / task["id"]


def datauri(path):
    mime = "jpeg" if path.suffix == ".jpg" else "png"
    return "data:image/" + mime + ";base64," + base64.b64encode(path.read_bytes()).decode()


def savepng(path, data):
    if not data.startswith("data:image/png;base64,"):
        raise ValueError("Invalid canvas output")
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(base64.b64decode(data.split(",",1)[1], validate=True))


def crops(items=None, base=BASE):
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.getenv("GC_CHANNEL") or None, args=["--disable-gpu"])
        page = browser.new_page()
        for item in (plans() if items is None else items):
            if item["roi"] is None:
                continue
            url = page.evaluate("""async ([src, box]) => {
              const img = new Image(); img.src=src; await img.decode();
              const [x,y,x2,y2]=box.map((n,i)=>Math.round(n*(i%2?img.height:img.width)/1000));
              const c=document.createElement('canvas'); c.width=x2-x; c.height=y2-y;
              c.getContext('2d').drawImage(img,-x,-y); return c.toDataURL();
            }""", [datauri(source(item)), item["roi"]])
            savepng(base / "inputs" / (item["id"]+".png"), url)
        browser.close()


def masks(target=False, items=None, base=BASE, object_file=HERE/"new_objects.json"):
    if target:
        objects = json.loads(object_file.read_bytes())
    for item in (plans() if items is None else items):
        k = item["id"]
        if target and k not in objects:
            continue
        path = base / "plates" / (k+".png") if target else source(item)
        boxes = objects[k] if target else item["boxes"]
        for i, box in enumerate(boxes):
            file = base/"masks"/k/(("new" if target else "old")+str(i)+".png")
            info = segment(path, box, file)
            file.with_suffix(".json").write_text(json.dumps(dict(info, box=box), indent=2),encoding="utf8")
            print(k, i, round(info["predicted_iou"], 3), info["bbox_xyxy"], flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage", choices=["sources","targets","crops"])
    stage = ap.parse_args().stage
    if stage == "sources":
        imgedit.prepare(ROOT, 0)
        crops()
        masks()
    elif stage == "targets":
        masks(True)
    else:
        crops()
