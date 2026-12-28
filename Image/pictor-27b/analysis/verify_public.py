"""Recompute main scores from public data. Pass --bootstrap to check all 128 paired intervals."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from statistics import mean
import csv
import json
import math
import re
import zlib

ROOT = Path(__file__).resolve().parent.parent
MODELS = ("Base", "Reproduced-SFT", "Official-SFT", "Official-GRPO")
COUNTS = dict(geneval2=800, prism=700, dpg=1065, wise=1000)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def close(actual, expected, context):
    check(abs(float(actual) - float(expected)) < 1e-8, f"{context}: {actual} != {expected}")


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def training(data):
    config = json.loads((data / "config.json").read_text(encoding="utf-8"))
    history = records(data / "training.csv")
    recipe, progress = config["training"], config["progress"]
    warmup, total = recipe["warmup_steps"], recipe["max_steps"]
    check([int(r["step"]) for r in history] == list(range(5, recipe["stop_step"] + 1, 5)), "Step gaps")
    for row in history:
        # Trainer logs the learning rate used for this update, before the scheduler advances.
        i = int(row["step"]) - 1
        lr = recipe["learning_rate"] * min(i / warmup, (total - i) / (total - warmup))
        check(abs(float(row["learning_rate"]) - lr) < 1e-12, "Unexpected learning rate")
        check(all(math.isfinite(float(row[k])) for k in ("loss", "grad_norm")), "Non-finite training metric")
    for k in ("examples", "tokens", "supervised"):
        check(sum(int(r[k]) for r in history) == progress[k], f"Unexpected total for {k}")
    close(mean(float(r["loss"]) for r in history[-10:]), progress["loss_mean_last_50_steps"], "Mean loss")
    timed = [r for r in history if r["seconds"]]
    check(len(timed) * 5 == progress["timed_steps"], "Timed steps")
    close(sum(int(r["tokens"]) for r in timed) / sum(float(r["seconds"]) for r in timed),
          progress["tokens_per_s"], "Throughput")
    print(f"Training: {len(history)} records, {progress['step']} steps, {progress['tokens']} tokens")


def bind(data):
    attempts = {arm: {} for arm in MODELS}
    for row in records(data / "attempts.csv"):
        case, arm, ds = row["case"], row["model"], row["benchmark"]
        check(case not in attempts[arm] and case.startswith(ds + "-"), "Case ID error: " + case)
        check(row["status"] in {"ok", "blank", "timeout", "code_error"}, case)
        has = row["status"] in {"ok", "blank"}
        check(bool(row["image_sha256"]) == has, case)
        for key in ("program_sha256", "image_sha256") if has else ("program_sha256",):
            check(re.fullmatch("[0-9a-f]{64}", row[key]), case + " " + key)
        if ds == "dpg":
            excluded = case == "dpg-0000-00"
            check((row["judged"] == "official_unscorable") == excluded == (row["dpg"] == ""), case)
            if not excluded:
                check(bool(row["dpg_width"]) == has and 0 <= float(row["dpg"]) <= 100, case)
                if not has or row["flagged"] == "True":
                    close(row["dpg"], 0, case)
        if ds in ("prism", "wise"):
            check(not any(row[k] for k in ("gm", "am", "dpg")), case)
        row["has"] = has
        attempts[arm][case] = row
    base = attempts["Base"]
    for arm, table in attempts.items():
        check(Counter(r["benchmark"] for r in table.values()) == COUNTS, arm)
        check({k: v["seed"] for k, v in table.items()} == {k: v["seed"] for k, v in base.items()}, arm)
    questions = json.loads((data / "geneval2.json").read_text(encoding="utf-8"))
    prompts = {p["case"]: p for p in questions}
    check(len(prompts) == len(questions) == 800, "GenEval2 coverage")
    for case, p in prompts.items():
        check(len(p["skills"]) == len(p["vqa_list"]), case)
        for arm in MODELS:
            row, item = attempts[arm][case], p["models"][arm]
            check(p["seed"] == int(row["seed"]) and row["status"] == item["status"], case)
            check(int(row["tokens"]) == item["tokens"], case)
            atoms = item["atoms"]
            check((atoms is not None) == row["has"] == (row["judged"] == "scored"), case)
            if atoms is not None:
                check(len(atoms) == len(p["skills"]) and min(atoms) >= 0, case)
                gm = math.exp(mean(map(math.log, atoms))) if all(atoms) else 0
                am = mean(atoms)
            else:
                gm = am = 0
            for metric, calculated in (("am", am), ("gm", gm)):
                close(calculated, row[metric], case + " " + arm + " " + metric)
                close(calculated, item[metric], case + " " + arm + " " + metric)
    return attempts, prompts


def scores(attempts, reference):
    expected = {r["model"]: r for r in records(reference)}
    check(set(expected) == set(MODELS), "Missing models in metrics table")
    print("Model                  GM      AM   Valid %     DPG   DPG Valid %")
    for arm, table in attempts.items():
        ge = [r for r in table.values() if r["benchmark"] == "geneval2"]
        dpg = [r for r in table.values() if r["benchmark"] == "dpg"]
        result = {
            "valid_pct": 100 * mean(r["has"] for r in ge),
            "DPG_valid_pct": 100 * mean(r["status"] == "ok" and r["flagged"] == "False" for r in dpg),
        }
        for key, rows in (("GM", ge), ("AM", ge), ("DPG", [r for r in dpg if r["dpg"]])):
            result[key] = mean(float(r[key.lower()]) for r in rows)
            result["rendered_" + key] = mean(float(r[key.lower()]) for r in rows if r["has"])
        for key, value in result.items():
            close(value, expected[arm][key], arm + " " + key)
        print(f"{arm:18} {result['GM']:6.2f} {result['AM']:7.2f} {result['valid_pct']:9.3f} "
              f"{result['DPG']:7.2f} {result['DPG_valid_pct']:13.3f}")


def bootstrap(attempts, prompts, reference):
    import numpy as np

    intervals = records(reference)
    seen = set()
    for r in intervals:
        target, base, metric, mode = [r[k] for k in ("target", "reference", "metric", "mode")]
        seen.add((target, base, metric, mode))
        a, b = attempts[base], attempts[target]
        if metric == "DPG":
            ids = [k for k in a if a[k]["dpg"]]
            suffix = "dpg:score"
        else:
            ids = list(prompts)
            suffix = "GenEval2:" + metric
        if metric.startswith("GM,"):
            ids = [k for k in ids if prompts[k]["atom_count"] == int(metric.split()[1])]
        if mode == "joint":
            ids = [k for k in ids if a[k]["has"] and b[k]["has"]]
        ids.sort()
        n = len(ids)
        check(n == int(r["n"]), "Sample count: " + metric)
        # Source compares official minus reproduced. Reverse the scores but preserve its seed.
        left, right = ((target, base) if (target, base) == MODELS[1:3] else (base, target))
        seed = zlib.crc32(f"{left}:{right}:{suffix}".encode())
        check(seed == int(r["seed"]), "Seed: " + metric)
        if metric.startswith("skill "):
            skill = metric.split()[1]
            den = np.array([prompts[k]["skills"].count(skill) for k in ids])

            def vector(arm):
                values = []
                for k in ids:
                    p = prompts[k]
                    atoms = p["models"][arm]["atoms"] or []
                    values.append(sum(v for s, v in zip(p["skills"], atoms) if s == skill))
                return np.array(values)
            diff = vector(target) - vector(base)
        else:
            key = metric.split(",")[0].lower()
            den = np.ones(n)
            diff = np.array([float(b[k][key]) - float(a[k][key]) for k in ids])
        # Resample entire prompts, including all VQA subquestions from the same prompt.
        rng = np.random.default_rng(seed)
        draws = []
        for _ in range(40):
            idx = rng.integers(0, n, (250, n))
            draws.extend(diff[idx].sum(axis=1) / den[idx].sum(axis=1))
        low, high = np.percentile(draws, [2.5, 97.5])
        for key, actual in (("delta", diff.sum() / den.sum()), ("lo95", low), ("hi95", high)):
            close(actual, r[key], f"{target} vs {base} / {metric} / {mode} / {key}")
    check(len(seen) == len(intervals) == 128, "Missing or duplicate intervals")
    print("128 paired intervals verified using 10,000 resamples each.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    parser.add_argument("--bootstrap", action="store_true", help="Requires NumPy")
    args = parser.parse_args()
    training(args.data)
    attempts, prompts = bind(args.data)
    scores(attempts, args.results / "metrics.csv")
    if args.bootstrap:
        bootstrap(attempts, prompts, args.results / "paired_ci.csv")


if __name__ == "__main__":
    main()
