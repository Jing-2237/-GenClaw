"""Export this snapshot's public, numeric evidence without extracting or running the archive."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import csv
import io
import json

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT = "1abe6808801a35f54029882b9db9cc3020e5c0187c45a993a3920267dabfea71"
MODELS = ["Base", "Reproduced-SFT", "Official-SFT", "Official-GRPO"]
EVIDENCE = "runs/evidence/"
TRAIN = "runs/sft-qwen3.8-27b/"
CKPT = TRAIN + "checkpoint-2200/"


def pick(mapping, keys):
    return {key: mapping[key] for key in keys.split()}


class Snapshot:
    def __init__(self, archive):
        self.archive = archive

    def read(self, name):
        return self.archive.read("Pictor-Handoff/" + name).decode("utf-8-sig")

    def obj(self, name):
        return json.loads(self.read(name))

    def records(self, name):
        return csv.DictReader(io.StringIO(self.read(name), newline=""))


def write_csv(dest, rows):
    with dest.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            # Prompts and VQA are JSON-only. CSV holds numbers, enums, IDs and hashes.
            for value in row.values():
                if str(value).lstrip().startswith(("=", "@", "+", "-")):
                    raise ValueError(f"Unsafe CSV field in {dest.name}")
            writer.writerow(row)


def write_json(dest, value, indent=None):
    dest.write_bytes((json.dumps(value, allow_nan=False, ensure_ascii=False, indent=indent,
                                 separators=(",", ":") if indent is None else None) + "\n").encode())


def config(src):
    meta = src.obj("SNAPSHOT.json")
    receipt = src.obj(CKPT + "CHECKPOINT_COMPLETE.json")
    adapter = src.obj(CKPT + "adapter_config.json")
    env = dict(s.split("=", 1) for s in src.read(TRAIN + "resolved-config.env").splitlines() if s)
    recipe = pick(receipt["recipe"], "max_steps stop_step gradient_accumulation_steps "
                  "per_device_train_batch_size learning_rate seed max_len loss_chunk "
                  "sampling precision lora_r lora_alpha ranks")
    recipe.update(lora_dropout=adapter["lora_dropout"], target_modules=adapter["target_modules"],
                  warmup_steps=int(env["SFT_WARMUP_STEPS"]), save_steps=int(env["SFT_SAVE_STEPS"]),
                  validation_enabled=bool(int(env["SFT_VAL"])),
                  batch_size=recipe["gradient_accumulation_steps"] *
                  recipe["per_device_train_batch_size"] * recipe["ranks"])
    merge = src.obj(EVIDENCE + "my-sft.json")
    protocol = src.obj("data/eval/protocol.json")
    info = src.obj(EVIDENCE + "data-report.json")
    corpus = src.obj("data/sft/geneval-flux/manifest.json")
    models = {name: pick(src.obj(EVIDENCE + repo + ".json"), "repo revision")
              for name, repo in (("Base", "qwen3.8-27b"), ("Official-SFT", "Pictor-27B-SFT"),
                                 ("Official-GRPO", "Pictor-27B"))}
    models["Reproduced-SFT"] = {"base": "Base", "step": receipt["global_step"],
                                "adapter_sha256": receipt["files"]["adapter_model.safetensors"]["sha256"]}
    runs = [pick(src.obj(f"runs/{ds}/{arm}/config.json"),
                 "dtype spec_k max_num_seqs sampling protocol_sha256")
            for ds in ["eval", "eval-bench"] for arm in MODELS]
    if not all(setting == runs[0] for setting in runs):
        raise ValueError("Sampling configurations differ")
    packages = {}
    for line in src.read(EVIDENCE + "train.txt").splitlines():
        name, _, version = line.partition("==")
        if name in {"peft", "transformers", "torch", "vllm", "trl", "accelerate", "flash-linear-attention"}:
            packages[name] = version
    return {
        "snapshot": meta["snapshot"], "archive_sha256": SNAPSHOT,
        "upstream": pick(meta, "repo git GenEval2 WISE ELLA"),
        "models": models, "train_packages": packages,
        "training": recipe,
        "corpus": dict(pick(corpus, "version family_counts teacher_counts"),
                       train_sha256=receipt["training_data_sha256"],
                       train=pick(info["train"], "rows length over kept"),
                       validation=pick(info["validation"], "rows length over kept")),
        "merge": dict(pick(merge, "mtp targets changed worst_relative_error"),
                      dtype=merge["source"]["dtype"]),
        "progress": pick(src.obj(EVIDENCE + "throughput.json"),
                         "step examples distinct tokens supervised timed_steps timed_seconds "
                         "samples_per_s tokens_per_s loss loss_mean_last_50_steps"),
        "generation": runs[0],
        "primary_rendering": protocol["rendering_reference"],
        "geneval2_judge": pick(protocol["judges"]["geneval2"], "model reference_revision scorer_sha256"),
        "dpg_judge": {"model": "mPLUG-large", "images_per_prompt": 1,
                      "unscorable_case": "dpg-0000-00", "unscorable_item": "partiprompts97"},
    }


def training_rows(src):
    throughput = {r["step"]: r for r in src.records(EVIDENCE + "throughput.csv")}
    for row in src.records(EVIDENCE + "loss.csv"):
        history = pick(row, "step epoch loss grad_norm learning_rate s_per_update")
        speed = pick(throughput[row["step"]], "examples tokens supervised seconds tokens_per_s samples_per_s")
        yield {**history, **speed}


def evaluation(src):
    prompts = {}
    for line in src.read("data/eval/endpoint-cases.jsonl").splitlines():
        obj = json.loads(line)
        if obj["benchmark"] == "geneval2":
            prompts[obj["case_id"]] = dict(case=obj["case_id"], **pick(
                obj, "seed prompt atom_count skills vqa_list"), models={})
    attempts = {(r["model"], r["case"]): r for r in src.records(EVIDENCE + "cases.csv")}
    public = []
    for arm in MODELS:
        answers = src.read(f"runs/bench/dpg/{arm}/dpg-mplug-large/answers-0of1.jsonl")
        widths = {row["row_id"]: row.get("resolution") for row in map(json.loads, answers.splitlines())}
        for case in sorted(case for model, case in attempts if model == arm):
            row = attempts[arm, case]
            item = pick(row, "model benchmark case seed status finish tokens flagged judged")
            item.update(gm=None, am=None, dpg=None, dpg_width=None)
            if row["benchmark"] == "geneval2":
                item.update(gm=100 * float(row["gm"] or 0), am=100 * float(row["am"] or 0))
                atom_values = None
                if row["judged"] == "scored":
                    score = src.obj(f"runs/eval/{arm}/geneval/scores/{case}.json")
                    if score["image_sha256"] != row["image_sha256"]:
                        raise ValueError("Mismatched image hash for " + case)
                    atom_values = [100 * v for v in score["atoms"]]
                prompts[case]["models"][arm] = dict(status=row["status"], tokens=int(row["tokens"]),
                                                    gm=item["gm"], am=item["am"], atoms=atom_values)
            elif row["benchmark"] == "dpg":
                item.update(dpg=100 * float(row["dpg"]) if row["dpg"] else None,
                            dpg_width=widths[case])
            item.update(pick(row, "program_sha256 image_sha256"))
            public.append(item)
    return public, list(prompts.values())


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    # Reject different archives before any output. New snapshots need a separate privacy review.
    buf = args.archive.read_bytes()
    if sha256(buf).hexdigest() != SNAPSHOT:
        parser.error("Expected the original Pictor-Handoff.zip from 2026-12-28.")
    with ZipFile(io.BytesIO(buf)) as archive:
        src = Snapshot(archive)
        attempts, prompts = evaluation(src)
        settings = config(src)
        history = list(training_rows(src))
    args.out.mkdir(exist_ok=True, parents=True)
    write_csv(args.out / "attempts.csv", attempts)
    write_csv(args.out / "training.csv", history)
    write_json(args.out / "config.json", settings, indent=2)
    write_json(args.out / "geneval2.json", prompts)
    print(f"Exported {len(attempts)} attempts, {len(prompts)} GenEval2 cases and {len(history)} training records.")


if __name__ == "__main__":
    main()
