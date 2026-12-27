"""Build a no-server, relocatable viewer of the GenEval++ 70 × 4 experiment.

Run from the checkout with python -m gen70.gallery [path/to/GenClaw-70].
SVG source is text, never executed. Scores are displayed only alongside their
actual image. Missing files remain visibly pending in intermediate exports.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from benches.genevalpp import TAGS, _checklist


HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parents[2] / "outputs" / "GenClaw-70"
ARMS = "ABCD"
CATEGORIES = {
    "color_attr": "颜色",
    "spatial_count_attr": "位置与数量",
    "color_spatial_attr": "颜色与位置",
    "color_count_attr": "颜色与数量",
    "multi_object_count_attr": "多对象计数",
    "size_spatial_attr": "位置与大小",
    "counting": "单类计数",
}


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else {}


def build(out: Path, src: Path = HERE) -> dict:
    cases, prompts, zh = [read(src / f"{name}.json") for name in ("cases", "prompts", "zh")]
    scores = read(out / "scores.json")
    checks = read(out / "sketch/audit.json")
    if Counter(x["category"] for x in cases) != Counter({t: 10 for t in TAGS}):
        raise ValueError("Expected 10 cases for each of the seven benchmark categories")
    known = {x["id"] for x in cases}
    if len(known) != len(cases) or set(scores) - known:
        raise ValueError("Duplicate cases or score outside the frozen sample")

    def rel(path: str):
        file = out / path
        return path if file.is_file() and file.stat().st_size else None

    rows = []
    for case in cases:
        uid = case["id"]
        if not re.fullmatch(r"ge-\d{3}", uid):
            raise ValueError(uid)
        row = dict(id=uid, tag=case["category"], cn=zh.get(uid, ""), prompt=case["prompt"],
                   checklist=_checklist(case["meta"]), arms={}, drafts={})
        row["audit"] = checks.get(uid) or {}
        for arm in ARMS:
            full = rel(f"images/{arm}/{uid}.png")
            thumb = rel(f"thumbs/{arm}/{uid}.jpg") if full else None
            judge = scores.get(uid, {}).get(arm) or {}
            score = judge.get("correct")
            if score is not None and (type(score) not in (int, float) or score not in (0, 1) or not full):
                raise ValueError(f"{uid} {arm}: expected binary score and matching PNG")
            realism = judge.get("realism")
            if realism is not None and (type(realism) not in (int, float)
                                        or not 1 <= realism <= 5 or not full):
                raise ValueError(f"{uid} {arm}: expected realism from 1 to 5 and matching PNG")
            prompt = prompts.get(uid, {}).get(arm)
            if arm == "A":
                prompt = prompt or case["prompt"]
                if prompt != case["prompt"]:
                    raise ValueError(f"{uid}: A must use the original instruction")
            row["arms"][arm] = dict(full=full, preview=thumb or full, prompt=prompt,
                                    score=score, realism=realism, reason=judge.get("reason") or "")
            if arm in "CD":
                svg = rel(f"sketch/{arm}/{uid}.svg")
                row["drafts"][arm] = dict(full=rel(f"sketch/{arm}/{uid}.png"), svg=svg,
                                          source=(out / svg).read_text(encoding="utf-8") if svg else "")
        rows.append(row)
    return dict(rows=rows, categories=CATEGORIES,
                links=[(title, path) for title, path in [
                    ("结果分析", "analysis.md"), ("其他日常题与真实场景", "other.md"), ("实验协议", "protocol.md"),
                    ("提示词", "prompts.json"), ("逐题评分 CSV", "scores.csv"),
                    ("评分 JSON", "scores.json"), ("检查日志", "sketch/audit.json")
                ] if rel(path)])


def export(out: Path = DEFAULT) -> Path:
    data = build(out)
    # File URLs cannot portably fetch JSON or read SVG as source. Embed the text
    # once, outside the DOM for every hidden question, and load images lazily.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    template = (HERE / "viewer.html").read_text(encoding="utf-8")
    if template.count("/*DATA*/") != 1:
        raise ValueError("Missing gallery template payload marker")
    out.mkdir(exist_ok=True, parents=True)
    dest = out / "index.html"
    dest.write_text(template.replace("/*DATA*/", payload), encoding="utf-8")
    print(f"{dest}    {len(data['rows'])} cases, "
          f"{sum(a['score'] is not None for r in data['rows'] for a in r['arms'].values())} ratings")
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, nargs="?", default=DEFAULT)
    export(parser.parse_args().out)
