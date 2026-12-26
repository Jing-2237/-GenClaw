"""Re-evaluate the four pilot PNGs without ever using saved responses for new images."""
import argparse
import json
from pathlib import Path

import backend
from bench import ROOT, MODULES, read, save, sha


def replay(folder: Path, live=False, config=ROOT / "config.yaml"):
    spec = read(ROOT / "examples" / "pilot.json")
    tasks = {c["id"]: c for m in MODULES.values() for c in m.prepare(ROOT)}
    for item in spec["samples"]:
        p = folder / item["file"]
        if not p.is_file() or sha(p) != item["sha256"]:
            raise ValueError(f"Missing or different file {p}. Never reuse the stored judgments on other images.")
    models = backend.configure(config, vlm=True) if live else {}
    result = {"mode": spec["mode"], "judge": models or spec["judge"], "items": []}
    target = folder / ("new-vlm.json" if live else "replay.json")
    if live and target.exists():
        raise FileExistsError("new-vlm.json already exists; archive it before spending more")
    for item in spec["samples"]:
        case = tasks[item["id"]]
        name = case["bench"]
        path = folder / item["file"]
        row = {"file": item["file"], "sha256": sha(path)}
        if not item["prompt"].startswith(case["prompt"]):
            raise ValueError("Pilot prompt and official dataset disagree")
        if name == "imgedit":
            row["pixels"] = MODULES[name].preservation(ROOT, case, path)
        if live:
            row["vlm"] = MODULES[name].score(ROOT, case, path, backend.make_judge(models[name]))
        else:
            row["recorded_reviews"] = [
                MODULES[name].score(ROOT, case, path, lambda *args, **kw: answer)
                for answer in item["blind_responses"]
            ]
        result["items"].append(row)
        save(target, result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--config", type=Path, default=ROOT / "config.yaml")
    p.add_argument("--live", action="store_true", help="pay for four new judgments using the configured judge models")
    args = p.parse_args()
    print(json.dumps(replay(args.folder, args.live, args.config), indent=2, ensure_ascii=False))
