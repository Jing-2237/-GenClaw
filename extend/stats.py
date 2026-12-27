"""Paired analysis of unique source photos. Run with python -m extend.stats."""

import json
import math
from pathlib import Path
import re

import numpy as np


HERE = Path(__file__).resolve().parent
SEED = 20261227
DRAWS = 50_000
ARMS = ("direct", "code")
METRICS = ("primary", "second", "two_round_mean", "prompt", "psnr", "ssim", "ssim_masked")


def _sha(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-fA-F]{64}", value):
        raise ValueError("invalid SHA-256")
    return value.lower()


def _number(value, lower, upper):
    if type(value) not in (int, float) or not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError(f"invalid numeric value {value!r}")
    return value


def _values(row, dimensions):
    size = row["size"]
    # Native output sizes can differ between direct and code.
    if len(size) != 2 or any(type(d) is not int or d <= 0 for d in size):
        raise ValueError("invalid output size")
    if _sha(row["sha256"]) != _sha(row["inputs"]["after.png"]):
        raise ValueError("output SHA-256 mismatch")
    judges = row["judgments"]
    scores = []
    for name in ("primary", "second"):
        ratings = judges[name]["ratings"]
        if set(ratings) != dimensions or "Prompt Compliance" not in ratings or len(ratings) != 3:
            raise ValueError("inconsistent rating dimensions")
        if any(type(r) is not int or not 1 <= r <= 5 for r in ratings.values()):
            raise ValueError("invalid rating")
        scores.append(_number(judges[name]["score"], 1, 5))
    pixels = row["pixels"]
    return [
        *scores,
        round(sum(scores) / 2, 3),  # Published scores have two decimals. Avoid spurious ties/losses.
        judges["primary"]["ratings"]["Prompt Compliance"],
        _number(pixels["psnr"], 0, math.inf),
        _number(pixels["ssim"], -1, 1),
        _number(pixels["ssim_masked"], -1, 1),
    ]


def _pairs(rows):
    grouped = {}
    for row in rows:
        key, arm = row.get("id"), row.get("arm")
        if not isinstance(key, str) or not key.strip() or arm not in ARMS:
            raise ValueError(f"invalid id/arm {key!r}/{arm!r}")
        pair = grouped.setdefault(key, {})
        if arm in pair:
            raise ValueError(f"{key}: duplicate {arm}")
        pair[arm] = row
    if not grouped:
        raise ValueError("empty cohort")
    pairs = {}
    for key, pair in grouped.items():
        if len(pair) != 2:
            raise ValueError(f"{key}: incomplete pair")
        try:
            direct, code = (pair[arm] for arm in ARMS)
            for field in ("category", "original_prompt"):
                if not direct[field].strip() or direct[field] != code[field]:
                    raise ValueError(f"{field} mismatch")
            source = _sha(direct["inputs"]["before.jpg"])
            if source != _sha(code["inputs"]["before.jpg"]):
                raise ValueError("source SHA-256 mismatch")
            if source in pairs:
                raise ValueError(f"repeated source from {pairs[source][0]}")
            if _sha(direct["mask_sha256"]) != _sha(code["mask_sha256"]):
                raise ValueError("different masks")
            if _sha(direct["inputs"]["rubric.txt"]) != _sha(code["inputs"]["rubric.txt"]):
                raise ValueError("different rubrics")
            dimensions = set(direct["judgments"]["primary"]["ratings"])
            values = [_values(pair[arm], dimensions) for arm in ARMS]
            pairs[source] = key, direct["category"], values
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ValueError(f"{key}: {exc}") from exc
    return pairs


def _intervals(deltas):
    """Resample whole photos using identical indices across all metrics."""
    rng = np.random.default_rng(SEED)
    n, m = deltas.shape
    boot = np.empty((DRAWS, m))
    for start in range(0, DRAWS, 1024):
        block = boot[start:start + 1024]
        indices = rng.integers(n, size=(len(block), n))
        block[:] = deltas[indices].mean(axis=1)
    return np.percentile(boot, [2.5, 97.5], axis=0, method="linear").T


def _sign_p(wins, losses):
    n = wins + losses
    if n == 0:
        return None
    tail = sum(math.comb(n, i) for i in range(min(wins, losses) + 1))
    return min(1.0, 2 * tail / 2**n)


def _metrics(values, *, inference):
    n = len(values)
    deltas = values[:, 1, :] - values[:, 0, :]
    if inference:
        intervals = _intervals(deltas)
    result = {}
    for j, metric in enumerate(METRICS):
        d = deltas[:, j]
        wins, losses = int((d > 0).sum()), int((d < 0).sum())
        summary = {
            "n": n, "direct": float(values[:, 0, j].mean()), "code": float(values[:, 1, j].mean()),
            "delta": float(d.mean()), "wins": wins, "ties": n - wins - losses, "losses": losses,
        }
        if inference:
            loo = (d.sum() - d) / (n - 1) if n > 1 else None
            summary.update(
                ci95=intervals[j].tolist(),
                sign_p=_sign_p(wins, losses),
                loo_range=[float(loo.min()), float(loo.max())] if n > 1 else None,
            )
        result[metric] = summary
    return result


def _summarize(pairs):
    ids, categories, data = zip(*sorted(pairs.values()))
    values = np.asarray(data, dtype=float)
    scores = values[:, :, :2]
    differences = scores[:, 1] - scores[:, 0]
    return {
        "n": len(ids),
        "ids": list(ids),
        "metrics": _metrics(values, inference=True),
        "by_category": {
            cat: _metrics(values[np.asarray(categories) == cat], inference=False)
            for cat in sorted(set(categories))
        },
        "agreement": {
            "outputs": 2 * len(ids),
            "equal": int((scores[:, :, 0] == scores[:, :, 1]).sum()),
            "mean_absolute_difference": float(abs(scores[:, :, 0] - scores[:, :, 1]).mean()),
            "pairs": len(ids),
            "same_direction_including_ties": int((np.sign(differences[:, 0]) == np.sign(differences[:, 1])).sum()),
            "opposite_direction": int((differences[:, 0] * differences[:, 1] < 0).sum()),
        },
    }


def build_stats(old_rows, new_rows):
    """Reject overlap instead of silently choosing which observation to keep."""
    old, new = _pairs(old_rows), _pairs(new_rows)
    if old.keys() & new.keys():
        raise ValueError("repeated source across cohorts")
    if {p[0] for p in old.values()} & {p[0] for p in new.values()}:
        raise ValueError("repeated id across cohorts")
    return {
        "method": {
            "unit": "one unique before.jpg SHA-256 per paired task",
            "primary": "primary",
            "sensitivity": ["second", "two_round_mean"],
            "prompt": "primary Prompt Compliance",
            "delta": "code minus direct",
            "ci95": "percentile bootstrap of mean paired delta, linear interpolation",
            "seed": SEED, "draws": DRAWS,
            "sampling": "NumPy default_rng restarted per cohort, IDs sorted lexicographically",
            "sign_p": "two-sided exact binomial sign test excluding ties, null if all tied, unadjusted",
            "loo_range": "min and max mean delta after deleting one pair, null for n=1",
        },
        "old": _summarize(old),
        "new": _summarize(new),
        "combined": _summarize(old | new),
    }


def main():
    old = json.loads((HERE.parent / "photos/results.json").read_text(encoding="utf-8"))
    new = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    report = build_stats(old["rows"], new["rows"])
    (HERE / "stats.json").write_text(
        json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
