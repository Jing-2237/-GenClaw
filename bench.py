"""GenClaw small benchmark CLI. Run from the repository root with Python 3.12."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import shutil
import statistics
import sys
import time

from PIL import Image

import backend
from backend import ROOT, sha
from benches import genevalpp, imgedit

MODULES = {"genevalpp": genevalpp, "imgedit": imgedit}


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def lock(path, data):
    if path.exists() and read(path) != data:
        raise ValueError(f"Settings changed for {path.name}; use a different --name")
    if not path.exists():
        save(path, data)


def prepare(args, dest):
    cases = []
    for name, module in MODULES.items():
        if args.bench in ("both", name):
            cases.extend(module.prepare(ROOT, args.per_category))
    if args.ids:
        ids = set(args.ids.split(","))
        cases = [c for c in cases if c["id"] in ids]
        missing = ids.difference(c["id"] for c in cases)
        if missing:
            raise ValueError(f"ID not in the requested subset: {sorted(missing)}. Adjust --per-category.")
    arms = args.arms.split(",")
    if len(set(arms)) != len(arms) or set(arms) - {"agent", "direct", "draft"}:
        raise ValueError("Use comma-separated direct,agent,draft without duplicates")
    if "draft" in arms and any(c["source"] for c in cases):
        raise ValueError("The draft ablation requires --bench genevalpp")
    if args.repeats < 1 or not cases:
        raise ValueError("Need at least one item and one repetition")
    jobs = []
    for r in range(1, args.repeats + 1):
        for i, c in enumerate(cases):
            for arm in (arms if (i + r) % 2 else arms[::-1]):
                jobs.append({"job": f"{c['id']}-r{r}-{arm}", "id": c["id"], "arm": arm, "repeat": r})
    manifest = {"upstream": backend.PIN, "cases": cases, "jobs": jobs}
    lock(dest / "manifest.json", manifest)
    print(f"{len(cases)} cases, {len(jobs)} image slots. No model calls. {dest / 'manifest.json'}")
    for c in cases[:20]:
        print(f"{c['id']:9} {c['category']:26} {c['prompt']}")
    return manifest


def config_or_abort(dest, args, plan, generation):
    if not args.live:
        raise ValueError("Model calls require --live. For offline scoring omit --vlm.")
    models = backend.configure(args.config, generate=generation, vlm=not generation,
                               planner=any(j["arm"] != "direct" for j in plan["jobs"]))
    settings = {"models": models, "manifest": sha(dest / "manifest.json")}
    if generation:
        if not (1 <= args.turns <= 60 and 1 <= args.image_budget <= 10):
            raise ValueError("Require 1..60 turns and 1..10 image requests")
        settings.update(turns=args.turns, image_budget=args.image_budget)
    lock(dest / ("generator.json" if generation else "judge.json"), settings)
    return models


def one_image(case, job, folder, args):
    log = folder / "generation.json"
    final = folder / "final.png"
    if log.exists():
        previous = read(log)
        if previous["status"] == "ok":
            if not final.exists() or sha(final) != previous["sha256"]:
                raise ValueError("Output changed; create a new run")
            return
        if not args.retry_incomplete:
            raise ValueError(f"Unfinished {job['job']}; inspect the log before --retry-incomplete")
    attempt = 1 + len(list(folder.glob("attempt-*")))
    work = folder / f"attempt-{attempt:02}"
    work.mkdir(exist_ok=False, parents=True)
    info = dict(job, status="started", attempt=attempt, prompt=case["prompt"])
    save(log, info)
    started = time.monotonic()
    try:
        src = backend.run_one(case, job["arm"], work, args.turns, args.image_budget, info)
        with Image.open(src) as image:
            image.load()
            info["size"] = image.size
            if image.format == "PNG":
                shutil.copyfile(src, final)
            else:
                image.convert("RGB").save(final, "PNG")
        info.update(status="ok", sha256=sha(final))
    except Exception as exc:
        info.update(status="failed", error=type(exc).__name__)
        raise
    finally:
        info["seconds"] = round(time.monotonic() - started, 3)
        save(log, info)
        save(work / "record.json", info)


def evaluate_image(case, folder, models, retry):
    final = folder / "final.png"
    gen = folder / "generation.json"
    if not gen.exists() or read(gen)["status"] != "ok":
        return
    if sha(final) != read(gen)["sha256"]:
        raise ValueError("The image no longer matches the generation record")
    bench = case["bench"]
    pixels = folder / "preservation.json"
    if bench == "imgedit" and not pixels.exists():
        save(pixels, imgedit.preservation(ROOT, case, final))
    record = folder / "judgment.json"
    if not models:
        return
    if record.exists():
        if read(record)["status"] == "ok":
            return
        if not retry:
            raise ValueError("Check the prior incomplete judgment, then use --retry-incomplete")
        record.rename(folder / f"judgment-{time.time_ns()}.json")
    name = models[bench]
    entry = {"status": "started", "model": name, "image": sha(final)}
    save(record, entry)
    try:
        judge = backend.make_judge(name)
        result = MODULES[bench].score(ROOT, case, final, judge)
        entry.update(status="ok", **result)
    except Exception as exc:
        entry.update(status="failed", error=type(exc).__name__)
        raise
    finally:
        save(record, entry)


def avg(values):
    valid = [v for v in values if v is not None]
    return statistics.mean(valid) if valid else None


def summarize(rows):
    """Only publish a macro score when every planned VLM judgment is valid."""
    stats = {}
    for bench, arm in sorted({(x["bench"], x["arm"]) for x in rows}):
        group = [x for x in rows if (x["bench"], x["arm"]) == (bench, arm)]
        by_category = defaultdict(list)
        for row in group:
            by_category[row["category"]].append(row["score"])
        categories = {}
        category_precision = 4 if bench == "genevalpp" else 2
        for tag, values in by_category.items():
            clean = [x for x in values if x is not None]
            categories[tag] = {"valid": len(clean), "planned": len(values),
                               "mean": round(avg(clean), category_precision) if clean else None}
        valid = sum(c["valid"] for c in categories.values())
        macro = None
        if valid == len(group):
            macro = round(avg(c["mean"] for c in categories.values()), 4)
        stats[f"{bench}/{arm}"] = dict(
            planned=len(group), images=sum(x["status"] == "ok" for x in group),
            failed=sum(x["status"] == "failed" for x in group), judged=valid,
            macro=macro, micro_valid_only=avg(x["score"] for x in group), categories=categories,
            pixel_n=sum(x["psnr"] is not None for x in group),
            **{k: avg(x[k] for x in group) for k in ("psnr", "ssim", "ssim_masked")},
            draft_inputs=sum(bool(x["used_draft"]) for x in group),
            image_calls=sum(x["requests"] for x in group),
        )
    return stats


def paired(rows):
    """Match by benchmark, original task and repeat. No substitution for missing grades."""
    out = {}
    for bench in sorted({row["bench"] for row in rows}):
        group = [x for x in rows if x["bench"] == bench]
        direct = {(x["id"], x["repeat"]): x for x in group if x["arm"] == "direct"}
        if not direct:
            continue
        for arm in sorted({x["arm"] for x in group} - {"direct"}):
            data = [x for x in group if x["arm"] == arm]
            diffs = {}
            for field in ("score", "psnr", "ssim", "ssim_masked"):
                delta = []
                for item in data:
                    base = direct.get((item["id"], item["repeat"]))
                    if base and base[field] is not None and item[field] is not None:
                        delta.append(item[field] - base[field])
                diffs[field] = {"n": len(delta), "delta": avg(delta),
                                "wins": sum(d > 0 for d in delta), "ties": delta.count(0),
                                "losses": sum(d < 0 for d in delta)}
            out[f"{bench}/{arm}-direct"] = diffs
    return out


def report(dest, plan):
    cases = {c["id"]: c for c in plan["cases"]}
    rows = []
    for j in plan["jobs"]:
        folder = dest / j["job"]
        c = cases[j["id"]]
        def load(name):
            f = folder / (name + ".json")
            return read(f) if f.exists() else {}
        notes, pixels, rating = load("generation"), load("preservation"), load("judgment")
        if notes.get("status") == "ok" and sha(folder / "final.png") != notes["sha256"]:
            raise ValueError(f"Image changed: {j['job']}")
        calls = notes.get("image_calls", [])
        inputs = [ref for call in calls for ref in call["refs"]]
        used = any("code_scene_draft" in ref or ref.startswith("draft/") for ref in inputs)
        rows.append(dict(j, bench=c["bench"], category=c["category"], used_draft=used,
                         source_used="source" in inputs, requests=len(calls),
                         status=notes.get("status", "pending"), seconds=notes.get("seconds"),
                         judge_status=rating.get("status", "pending"), score=rating.get("score"),
                         **{k: pixels.get(k) for k in ("psnr", "ssim", "ssim_masked")}))
    stats = summarize(rows)
    pairs = paired(rows)
    save(dest / "results.json", {"group": stats, "paired": pairs, "items": rows})
    table = ["# 子集运行记录", "",
             "宏平均只在本组所有计划项均有有效裁判结果时显示。像素均值仅含可计算的题。不同题库独立报告。", "",
             "|题库 / 路径|计划|成图|生成失败|判分|子集宏均|像素题数|PSNR|SSIM|区域 SSIM|用过草图|",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for key, group in stats.items():
        metrics = ("planned", "images", "failed", "judged", "macro", "pixel_n", "psnr", "ssim", "ssim_masked", "draft_inputs")
        cells = ["—" if v is None else str(round(v, 4)) for v in (group[x] for x in metrics)]
        table.append("|" + "|".join([key, *cells]) + "|")
    table += ["", "结果明细见 results.json。生成失败、缺图、判官解析失败均不补零。草图列按传入图像模型的实际路径统计。"]
    for name, fields in pairs.items():
        for metric, state in fields.items():
            if state["n"]:
                table.append(f"\n{name} · {metric} 配对 {state['n']}，平均差 {state['delta']:+.4f}，"
                             f"胜 / 平 / 负 {state['wins']} / {state['ties']} / {state['losses']}。")
    missed = [x["job"] for x in rows if x["status"] == "ok" and x["bench"] == "imgedit" and not x["source_used"]]
    if missed:
        table.append("\n注意，以下编辑路径未直接将原照送入图像模型，需审计调用链。\n\n" + ", ".join(missed))
    content = "\n".join(table) + "\n"
    (dest / "report.md").write_text(content, encoding="utf-8")
    print(content)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(required=True, dest="action")
    for cmd in ("prepare", "run", "score", "report"):
        s = sub.add_parser(cmd)
        s.add_argument("--name", default="mini")
        if cmd == "prepare":
            s.add_argument("--bench", choices=["both", *MODULES], default="both")
            s.add_argument("--per-category", type=int, default=1, help="first k per category, 0 for all")
            s.add_argument("--ids", help="comma-separated IDs within the sampled cases")
            s.add_argument("--arms", default="direct,agent")
            s.add_argument("--repeats", type=int, default=1)
        if cmd in ("run", "score"):
            s.add_argument("--live", action="store_true", help="enable paid model requests")
            s.add_argument("--config", default=ROOT / "config.yaml", type=Path)
            s.add_argument("--retry-incomplete", action="store_true")
        if cmd == "run":
            s.add_argument("--turns", type=int, default=20)
            s.add_argument("--image-budget", type=int, default=1)
        if cmd == "score":
            s.add_argument("--vlm", action="store_true", help="invoke benchmark judges, requires --live")
    return p


def main():
    args = parser().parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.name):
        raise ValueError("Invalid run name")
    dest = ROOT / "runs" / args.name
    if args.action == "prepare":
        prepare(args, dest)
        return
    plan = read(dest / "manifest.json")
    cases = {c["id"]: c for c in plan["cases"]}
    if args.action == "report":
        return report(dest, plan)
    is_run = args.action == "run"
    models = config_or_abort(dest, args, plan, is_run) if is_run or args.vlm else None
    try:
        for job in plan["jobs"]:
            folder, case = dest / job["job"], cases[job["id"]]
            print(job["job"], flush=True)
            if is_run:
                one_image(case, job, folder, args)
            else:
                evaluate_image(case, folder, models, args.retry_incomplete)
    finally:
        report(dest, plan)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Avoid exposing provider errors, credentials or base64 payloads in shared logs.
        import os
        msg = str(error)
        for k, v in os.environ.items():
            if v and ("KEY" in k or "TOKEN" in k):
                msg = msg.replace(v, "***")
        sys.exit(f"{type(error).__name__}: {msg[:240]}")
