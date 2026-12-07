#!/usr/bin/env bash
# LoRA fine-tuning of Qwen2.5-VL-3B-Instruct with ms-swift, first-run config
# from setup_notes.md.
#
# usage: run_lora.sh NAME SEED [smoke|full] [--qlora]
#
#   NAME     run folder under $RUNS_DIR (default: <repo>/runs)
#   SEED     passed to --seed
#   smoke    30 steps on 200 training rows, grad accumulation 1, fresh folder
#   full     EPOCHS (default 2) passes over the whole training file
#   --qlora  4-bit nf4 base with fp16 compute, for a 16 GB T4 or P100
#
# A checkpoint is written every SAVE_STEPS (default 100) and the script
# always resumes from the newest complete checkpoint in the run folder, so a
# session that is cut off is continued by running the same command again.
# Environment knobs, all optional: RUNS_DIR, DATA_DIR, MODEL, SAVE_STEPS,
# EVAL_STEPS, VAL_ROWS, EPOCHS, MAX_PIXELS, MAX_LENGTH, CUDA_VISIBLE_DEVICES.
set -euo pipefail

usage() { sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }

NAME=${1:-}
SEED=${2:-}
MODE=${3:-full}
[ -n "$NAME" ] && [ -n "$SEED" ] || usage
case "$MODE" in smoke|full) ;; *) echo "mode must be smoke or full, got '$MODE'" >&2; usage ;; esac
shift 3 2>/dev/null || shift $#
QLORA=0
for arg in "$@"; do
    case "$arg" in
        --qlora) QLORA=1 ;;
        *) echo "unknown argument '$arg'" >&2; usage ;;
    esac
done

REPO=$(cd "$(dirname "$0")/.." && pwd)
RUNS_DIR=${RUNS_DIR:-$REPO/runs}
DATA_DIR=${DATA_DIR:-$REPO/datasets/processed}
MODEL=${MODEL:-Qwen/Qwen2.5-VL-3B-Instruct}
SAVE_STEPS=${SAVE_STEPS:-100}
EVAL_STEPS=${EVAL_STEPS:-$SAVE_STEPS}
VAL_ROWS=${VAL_ROWS:-300}
EPOCHS=${EPOCHS:-2}
MAX_PIXELS=${MAX_PIXELS:-200704}
MAX_LENGTH=${MAX_LENGTH:-4096}
OUT=$RUNS_DIR/$NAME
TRAIN=$DATA_DIR/final/train.jsonl
VAL=$DATA_DIR/final/val.jsonl

for f in "$TRAIN" "$VAL"; do
    [ -f "$f" ] || { echo "missing $f (written by data_prep/package.py)" >&2; exit 1; }
done

# A smoke run is disposable by definition, so it never resumes.
if [ "$MODE" = smoke ] && [ -d "$OUT" ]; then
    echo "removing old smoke folder $OUT"
    rm -rf "$OUT"
fi
mkdir -p "$OUT"

# The trainer stages a checkpoint as tmp-checkpoint-N and renames it when the
# write is complete, so anything named checkpoint-N with a trainer_state.json
# is whole. Newest means highest step, not newest mtime.
resume=()
for step in $(ls -d "$OUT"/checkpoint-* 2>/dev/null | sed 's/.*checkpoint-//' | grep -E '^[0-9]+$' | sort -rn || true); do
    if [ -f "$OUT/checkpoint-$step/trainer_state.json" ]; then
        resume=(--resume_from_checkpoint "$OUT/checkpoint-$step")
        echo "resuming from $OUT/checkpoint-$step"
        break
    fi
    echo "checkpoint-$step has no trainer_state.json, ignoring it" >&2
done
if [ -f "$OUT/DONE" ]; then
    echo "$OUT/DONE exists, this run already finished; delete it to train again"
    exit 0
fi

if [ "$MODE" = smoke ]; then
    data=(--dataset "$TRAIN#200" --val_dataset "$VAL#20"
          --max_steps 30 --gradient_accumulation_steps 1
          --save_steps 10 --eval_steps 10 --logging_steps 1)
else
    data=(--dataset "$TRAIN" --val_dataset "$VAL#$VAL_ROWS"
          --num_train_epochs "$EPOCHS" --gradient_accumulation_steps 16
          --save_steps "$SAVE_STEPS" --eval_steps "$EVAL_STEPS" --logging_steps 5)
fi

if [ "$QLORA" = 1 ]; then
    # T4 and P100 have no bf16, so the compute dtype is fp16 here.
    precision=(--torch_dtype float16
               --quant_method bnb --quant_bits 4 --bnb_4bit_quant_type nf4
               --bnb_4bit_compute_dtype float16 --bnb_4bit_use_double_quant true)
else
    precision=(--torch_dtype bfloat16)
fi

log=$OUT/train_$(date +%Y%m%d_%H%M%S).log
echo "run $NAME, seed $SEED, mode $MODE, qlora $QLORA, log $log"

export CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-0}
export MAX_PIXELS
export ROOT_IMAGE_DIR=$DATA_DIR

# --add_version false keeps the output folder exactly $OUT; by default
# ms-swift appends v0-<timestamp>, which would hide the checkpoints from the
# resume logic above.
set +e
set -x
swift sft \
    --model "$MODEL" \
    --use_hf true \
    "${data[@]}" \
    "${precision[@]}" \
    "${resume[@]}" \
    --tuner_type lora \
    --lora_rank 16 \
    --lora_alpha 32 \
    --lora_dropout 0.05 \
    --target_modules all-linear \
    --freeze_vit true \
    --freeze_aligner true \
    --learning_rate 1e-4 \
    --warmup_ratio 0.05 \
    --per_device_train_batch_size 1 \
    --per_device_eval_batch_size 1 \
    --max_length "$MAX_LENGTH" \
    --save_total_limit 2 \
    --dataloader_num_workers 4 \
    --seed "$SEED" \
    --output_dir "$OUT" \
    --add_version false \
    2>&1 | tee -a "$log"
status=${PIPESTATUS[0]}
set +x
set -e
if [ "$status" -ne 0 ]; then
    echo "swift sft exited with $status" >&2
    exit "$status"
fi
# Only a run that reached the end writes this; a cut-off session never gets
# here, so the next session resumes instead of evaluating a half-trained adapter.
date > "$OUT/DONE"
echo "finished $NAME, checkpoints in $OUT"
