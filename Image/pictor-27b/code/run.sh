#!/usr/bin/env bash
# Portable driver for the public Pictor reproduction. Does not submit online jobs.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
h=$here/helpers
revision=1ce75edf1271b0e80204e1ad295eccc1ea209170
arms=(Base Reproduced-SFT Official-SFT Official-GRPO)
usage() {
  cat <<'EOF'
PICTOR_ROOT=/path/to/codeimagegen bash run.sh COMMAND [MODEL]
  setup | models | data | train-smoke | train | merge
  eval-smoke MODEL | eval MODEL | extra-setup | extra MODEL
  summary | index
MODEL: Base | Reproduced-SFT | Official-SFT | Official-GRPO
The evaluation commands render model-generated JavaScript. Use an isolated worker.
EOF
}
case "${1:-help}" in
  -h|--help|help) usage; exit 0 ;;
  setup|models|data|train-smoke|train|merge|extra-setup|summary|index)
    [[ $# == 1 ]] || { usage; exit 2; } ;;
  eval-smoke|eval|extra)
    [[ $# == 2 ]] || { usage; exit 2; }
    case "$2" in
      Base) policy=models/qwen3.8-27b ;;
      Reproduced-SFT) policy=runs/policies/my-sft ;;
      Official-SFT) policy=runs/policies/Pictor-27B-SFT ;;
      Official-GRPO) policy=runs/policies/Pictor-27B ;;
      *) usage; exit 2 ;;
    esac ;;
  *) usage; exit 2 ;;
esac
cd "${PICTOR_ROOT:?Set PICTOR_ROOT to a clean checkout of codeimagegen}"
[[ $(git rev-parse HEAD) == "$revision" ]] || { echo "Expected upstream $revision" >&2; exit 1; }
cmp data/eval/protocol.json "$here/snapshot/protocol.json"
unset PYTHONPATH PYTHONOPTIMIZE SFT_REPO DATA_DIR BASE_DIR BASE TRAIN_ENV OUT
export PYTHONNOUSERSITE=1 WANDB_MODE=offline HF_HUB_DISABLE_TELEMETRY=1 VLLM_NO_USAGE_STATS=1
export PYTHONDONTWRITEBYTECODE=1
mkdir -p runs/{logs,evidence,policies}
train=venvs/train/bin/python
eval_py=venvs/eval/bin/python
sft=runs/sft-qwen3.8-27b
check_ckpt() { PYTHONPATH=train "$train" "$h/validate_checkpoint.py" "$1" "$2"; }

if [[ $1 == train || $1 == train-smoke ]]; then
  set -a
  source "$here/snapshot/sft.env"
  set +a
  export SFT_CONFIG=configs/sft-qwen3.8-27b.env
fi

case "$1" in
  setup)
    USE_UV=1 bash envs/setup_envs.sh
    PY="$eval_py" TPY="$train" bash docs/run_tests.sh 2>&1 | tee runs/evidence/cpu-final.log
    grep -q 'ALL TESTS PASSED' runs/evidence/cpu-final.log
    ;;
  models)
    NO_WEIGHTS=1 bash bench/fetch.sh geneval2
    "$train" "$h/model.py" Qwen/Qwen3.8-27B 1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0 models/qwen3.8-27b ''
    "$train" "$h/model.py" Qwen/Qwen3-VL-8B-Instruct 0c351dd01ed87e9c1b53cbc748cba10e6187ff3b runs/geneval2/Qwen3-VL-8B-Instruct ''
    "$train" "$h/model.py" CodeImageGen/Pictor-27B-SFT 73ea01b22ed4c93b1f34a6b369dfc3846e7167f9 runs/policies/Pictor-27B-SFT ''
    "$train" "$h/model.py" CodeImageGen/Pictor-27B 5a80bfdc8f5b646e7ae9b0af26cb750de61f5dc8 runs/policies/Pictor-27B ''
    ;;
  data)
    "$eval_py" train/fetch_sft_data.py geneval-flux --repo CodeImageGen/Pictor-SFT-35k --out data/sft/geneval-flux
    PYTHONPATH=train HF_HUB_OFFLINE=1 "$train" "$h/token_audit.py"
    ;;
  train-smoke)
    export OUT="$PWD/runs/smoke/sft" SFT_NAME=smoke-sft
    mkdir -p "$OUT"
    for n in 2 5; do
      if [[ ! -f $OUT/checkpoint-$n/CHECKPOINT_COMPLETE.json ]]; then
        SFT_STOP_STEP=$n bash train/sft.sh 2>&1 | tee "$OUT/step-$n.log"
      fi
      check_ckpt "$OUT" "$n"
    done
    grep -q 'resuming from .*checkpoint-2' "$OUT/step-5.log"
    grep -q 'adapter tensors from .*checkpoint-2' "$OUT/step-5.log"
    touch "$OUT/verified"
    ;;
  train)
    test -f runs/smoke/sft/verified
    export OUT="$PWD/$sft"
    mkdir -p "$OUT"
    bash train/sft.sh 2>&1 | tee -a "$OUT/train.log"
    check_ckpt "$OUT" 2200
    "$train" "$h/training_stats.py"
    ;;
  merge)
    check_ckpt "$sft" 2200
    base="$PWD/models/qwen3.8-27b"
    ck="$sft/checkpoint-2200"
    out=runs/policies/my-sft
    if [[ ! -e "$out" ]]; then
      BASE_DIR="$base" bash grpo/t2i/launch/prepare_policy.sh "$ck" float16 "$out" 2>&1 | tee runs/logs/merge.log
    fi
    (cd "$out" && sha256sum -c SHA256SUMS)
    PYTHONPATH=. "$train" "$h/verify_merge.py" "$ck" "$base" "$out"
    ;;
  eval-smoke|eval|extra)
    arm=$2
    source configs/lib.sh
    cuda_env "$PWD/venvs/train"
    test -s "runs/evidence/$(basename "$policy").json"
    export EVAL_GPUS=0,1,2,3,4,5,6,7 EVAL_TP=1 EVAL_DTYPE=bfloat16 EVAL_ATTN=FLASH_ATTN
    export EVAL_SETS=bench EVAL_EVERY=1 EVAL_RENDER=1
    EVAL_SPEC_K=$("$train" -c 'import json,sys; print(4 if any(k.startswith("mtp.") for k in json.load(open(sys.argv[1]))["weight_map"]) else 0)' "$policy/model.safetensors.index.json")
    export EVAL_SPEC_K
    case "$1" in
      eval-smoke) mode=smoke; out="runs/smoke/eval/$arm"; export EVAL_EVERY=100 ;;
      eval) mode=full; out="runs/eval/$arm"; test -f "runs/smoke/eval/$arm/checked" ;;
      extra) mode=extra; out="runs/eval-bench/$arm"; test -f "runs/eval/$arm/checked"
        export EVAL_SETS=dpg,wise EVAL_RENDER=0
        export DPG_MPLUG_DIR="${DPG_MPLUG_DIR:-$PWD/runs/dpg/modelscope/models/damo--mplug_visual-question-answering_coco_large_en/snapshots/master}"
        test -d "$DPG_MPLUG_DIR"
        ;;
    esac
    PYTHONPATH="$h/ports" bash grpo/t2i/eval/run_inference.sh "$policy" "$out"
    PYTHONPATH=. "$train" "$h/check_eval.py" "$out" "$mode"
    if [[ $mode == extra ]]; then
      "$eval_py" bench/render.py "$out" "$arm"
      d="runs/bench/dpg/$arm"
      flags="runs/bench/$arm-flagged.json"
      "$eval_py" bench/flag.py "$d/programs" "runs/bench/wise/$arm/programs" --out "$flags"
      "$eval_py" "$h/dpg_compat.py"
      # One scorer processes the same single-image protocol serially, without shard concatenation.
      CUDA_VISIBLE_DEVICES=0 PYTHONPATH=runs/dpg/compat venvs/dpg/bin/python bench/dpg_score.py "$d" --out "$d/dpg-mplug-large"
      "$eval_py" bench/cells.py --arm "$arm" --flags "$flags" | tee "runs/bench/$arm-cells.json"
    else
      bash grpo/t2i/eval/score_geneval.sh "$out"
      PYTHONPATH=. "$train" - "$out" "$mode" <<'PY'
from pathlib import Path
import sys
from grpo.t2i.eval.score_geneval import pending
out = Path(sys.argv[1])
todo, counts = pending([out])
c = counts[out.name]
assert not todo and c["scored"] > 0 and c["eligible"] + c["no_image"] == (8 if sys.argv[2] == "smoke" else 800)
PY
    fi
    touch "$out/checked"
    ;;
  extra-setup)
    UV_LINK_MODE=copy uv venv --python "$(readlink -f "$train")" --allow-existing venvs/dpg
    UV_LINK_MODE=copy uv pip install --python venvs/dpg/bin/python -r envs/dpg-venv.txt
    NO_WEIGHTS='' bash bench/fetch.sh wise dpg
    "$eval_py" bench/build_cases.py
    ;;
  summary)
    for arm in "${arms[@]}"; do test -f "runs/eval/$arm/checked"; done
    "$train" -m grpo.t2i.eval.summarize --policies "${arms[@]}" \
      --compare Base:Reproduced-SFT Base:Official-SFT Reproduced-SFT:Official-SFT Official-SFT:Official-GRPO
    PYTHONPATH=. "$train" "$h/report.py"
    PYTHONPATH=. "$train" "$h/extra_report.py"
    ;;
  index)
    for arm in "${arms[@]}"; do test -f "runs/eval-bench/$arm/checked"; done
    PYTHONPATH=. "$train" "$h/case_index.py"
    ;;
esac
