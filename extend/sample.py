"""Rebuild the held-out sample deterministically from the frozen benchmark."""
import hashlib
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261227
CATEGORIES = ("remove", "adjust", "replace")
# The orange scooter diorama and painted windmill were recorded at source review.
EXCLUDED = {"transport/000143869.jpg", "architecture/000403575.jpg"}


def select():
    tasks = json.loads((ROOT/"data/imgedit/basic_edit.json").read_bytes())
    tested = set()
    for name in ("photos", "layers", "study"):
        for row in json.loads((ROOT/name/"results.json").read_bytes())["rows"]:
            if row["id"].startswith("ie-"):
                tested.add(row["id"][3:])
    by_hash = {}
    for key, task in tasks.items():
        source = ROOT/"data/imgedit/source"/task["id"]
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        by_hash.setdefault(digest, []).append(key)

    pool = []
    for keys in sorted(by_hash.values(), key=lambda ks: min(map(int, ks))):
        if tested.intersection(keys):
            continue
        jobs = [dict(id="ie-"+k, category=tasks[k]["edit_type"],
                     source="data/imgedit/source/"+tasks[k]["id"], prompt=tasks[k]["prompt"])
                for k in keys if tasks[k]["edit_type"] in CATEGORIES]
        if jobs and not any(tasks[k]["id"] in EXCLUDED for k in keys):
            pool.append(jobs)
    if len(pool) != 66:
        raise ValueError("Unexpected number of eligible photos")
    random.Random(SEED).shuffle(pool)
    chosen = []
    for category in CATEGORIES*14:
        for index, jobs in enumerate(pool):
            task = next((j for j in jobs if j["category"] == category), None)
            if task:
                chosen.append(task)
                pool.pop(index)
                break
        else:
            raise ValueError("Exhausted sample pool")
    return chosen


if __name__ == "__main__":
    chosen = select()
    path = ROOT/"runs/extend/jobs.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and chosen != json.loads(path.read_bytes()):
        raise ValueError("Existing sample differs")
    path.write_text(json.dumps(chosen, indent=2, ensure_ascii=False), encoding="utf8")
    print("42 unique images selected")
