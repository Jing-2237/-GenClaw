"""Render the Map-to-View report for offline use. Run python -m mind10.gallery."""
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[2] / "outputs" / "MindBench-10"
SHORT = {
    "m05": "巨石阵", "m08": "卢浮宫", "m15": "勃兰登堡门", "m17": "挪威西海岸",
    "m18": "自由女神像", "m24": "广州塔", "m27": "吉萨金字塔", "m38": "帝国大厦",
    "m46": "大卫塔城堡", "m49": "老城广场",
}


def read(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.is_file() else {}


def build(out: Path=OUT):
    raw = read(out / "maps/inputs.json")
    if not raw:
        raise ValueError("Missing anonymized maps/inputs.json")
    locations, refs, prompts, scores = [read(out / (n+".json")) for n in ("location","refs","prompts","scores")]
    repeat=read(out/"repeat.json")
    keys = {x["key"] for x in raw}
    if len(keys) != len(raw) or any(not re.fullmatch("m[0-9]{2}", k) for k in keys):
        raise ValueError("Expected distinct map keys like m05")
    if set(scores) - keys:
        raise ValueError("Unknown score IDs")

    def file(s):
        return s if (out / s).is_file() and (out/s).stat().st_size else ""

    rows = []
    for entry in raw:
        k = entry["key"]
        pred = locations.get(k, {})
        score = scores.get(k)
        paths = [file(f"maps/{k}.png"),file(f"refs/{k}.jpg"),file(f"generated/{k}.png")]
        if not paths[0]:
            raise ValueError(f"{k} missing input")
        if score:
            checks = score.get("checks") or []
            if not paths[2] or not checks or not all(type(x["correct"]) is bool for x in checks):
                raise ValueError(f"{k} missing photo or checklist")
            if score["correct"] not in (0,1) or int(all(x["correct"] for x in checks)) != score["correct"]:
                raise ValueError(f"{k} invalid strict score")
        rows.append({"key":k,"label":SHORT.get(k,pred.get("place",k).split("，")[0]),
                     "raw":entry["prompt"],"loc":pred,"ref":refs.get(k,{}),
                     "prompt":prompts.get(k,""),"photos":paths,"score":score,"repeat":repeat.get(k)})
    links = [(label, fn) for label,fn in [
        ("实验协议","protocol.md"),("逐题复评","repeat.csv"),("结果分析","analysis.md"),("逐题评分 CSV","scores.csv"),("评分 JSON","scores.json"),
        ("定位记录","location.json"),("提示词","prompts.json"),("参考图来源","refs.json")
    ] if file(fn)]
    return {"rows":rows,"links":links}


def export(out: Path=OUT):
    data = build(out)
    payload = json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    template = (HERE / "template.html").read_text(encoding="utf-8-sig")
    assert template.count("/*DATA*/") == 1
    target = out / "index.html"
    target.write_text(template.replace("/*DATA*/",payload),encoding="utf-8")
    print(target, len(data["rows"]), "maps,",sum(bool(r["score"]) for r in data["rows"]), "scored")
    return target


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path,nargs="?",default=OUT)
    export(parser.parse_args().folder)
