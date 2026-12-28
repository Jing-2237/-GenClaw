"""Export the 30 fixed comparisons from the handoff. No archive code is executed."""
import argparse
import csv
import hashlib
import io
import json
import re
import struct
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("Base", "Reproduced-SFT", "Official-SFT", "Official-GRPO")


def export(path):
    with zipfile.ZipFile(path) as z:
        def read(key):
            return z.read("Pictor-Handoff/" + key)
        records = csv.DictReader(io.StringIO(read("runs/evidence/cases.csv").decode("utf-8-sig"), newline=""))
        lookup = {(r["case"],r["model"]):r for r in records}
        prompts = [json.loads(line) for line in read("data/eval/endpoint-cases.jsonl").splitlines()]
        gallery = []
        images = {}
        for prompt in prompts[::50]:
            case = prompt["case_id"]
            assert re.fullmatch(r"[a-z0-9_-]+", case)
            row = dict(case=case, benchmark=prompt["benchmark"], prompt=prompt["prompt"],
                       seed=prompt["seed"], models={})
            for model in MODELS:
                r = lookup[case, model]
                assert str(prompt["seed"]) == r["seed"]
                assert hashlib.sha256(prompt["prompt"].encode()).hexdigest() == r["prompt_sha256"]
                sample = dict(status=r["status"],tokens=int(r["tokens"]),
                              program_sha256=r["program_sha256"], image_sha256=r["image_sha256"] or None)
                row["models"][model] = sample
                if sample["image_sha256"]:
                    name = f"{model}-{case}.png"
                    png = read("runs/eval/summary/comparison/"+name)
                    assert png.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II",png[16:24]) == (512,512)
                    assert hashlib.sha256(png).hexdigest() == sample["image_sha256"]
                    images[name] = png
            gallery.append(row)
        assert len(gallery)==30 and len(images)==112
        (ROOT / "images").mkdir(exist_ok=True)
        (ROOT / "data").mkdir(exist_ok=True)
        for name, png in images.items():
            (ROOT / "images" / name).write_bytes(png)
        (ROOT / "data/gallery.json").write_text(json.dumps(gallery, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        print(len(gallery), "cases;",len(images),"verified PNGs")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip",type=Path)
    export(parser.parse_args().zip)
