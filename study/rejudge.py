"""Optional API regrading of the frozen outputs. Never call an image generator."""
from __future__ import annotations

import argparse
from pathlib import Path

from evaluate import BENCHES, FIELD, ROOT, manifest, replay, report
import backend
from bench import lock, read, save


def rejudge(base, live=False, config=ROOT / "config.yaml", dest=ROOT / "runs/rejudge32"):
    # Fail before any model request if a single original or output has changed.
    original = replay(base)
    if not live:
        print("Dry run. Up to 14 GenEval++ and 18 ImgEdit judge requests with --live.")
        return
    cases = manifest()
    models = backend.configure(config, vlm=True)
    lock(dest / "settings.json", {"models": models, "hashes": [r["sha256"] for r in original["rows"]]})
    rows = []
    for r in original["rows"]:
        key, arm = r["id"], r["arm"]
        case = cases[key]
        path = base / arm / (key + ".png")
        output = dest / f"{key}-{arm}.json"
        model = models[case["bench"]]
        if not output.exists():
            result = BENCHES[key[:2]].score(ROOT, case, path, backend.make_judge(model))
            save(output, dict(sha256=r["sha256"], judge=model, result=result))
        saved = read(output)
        if (saved["sha256"], saved["judge"]) != (r["sha256"], model):
            raise ValueError(f"Unexpected cached result in {output}")
        rows.append(dict(r, judgments={"api": saved["result"]}))
    save(dest / "report.json", {"judges": models, "summary": report(rows), "rows": rows})
    print(dest / "report.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path, nargs="?", default=FIELD)
    parser.add_argument("--config", type=Path, default=ROOT / "config.yaml")
    parser.add_argument("--dest", type=Path, default=ROOT / "runs/rejudge32")
    parser.add_argument("--live", action="store_true", help="May incur API fees")
    args = parser.parse_args()
    rejudge(args.base, args.live, args.config, args.dest)
