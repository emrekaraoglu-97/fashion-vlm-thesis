#!/usr/bin/env bash
# One training session on Kaggle: restore the run folder, train until the
# run finishes or the time box stops it, and keep the checkpoints safe.
#
# usage: train.sh [NAME] [SEED]          default seed0 0
#
# run_lora.sh resumes from the newest checkpoint, so every session is the
# same command. The run folder (two newest checkpoints, logs) is saved to
# thesis-runs every SAVE_MINUTES (30) and once more at the end, and the
# logs go to the repo with it; sessions have died without warning often
# enough that a save only at the end is not one. A checkpoint is written
# every 50 optimizer steps, about twenty minutes on a T4.
#
# EPOCHS defaults to 1 here. At 1.5 s a row the 23,000-row file takes about
# ten hours a pass, and the weekly GPU quota is thirty.
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"
name=${1:-seed0}
seed=${2:-0}

bash training/kaggle/kaggle_ds.sh pull "$DS_RUNS" "$RUNS_DIR"

save() {
    PUSH_EXCLUDE="predictions smoke" bash training/kaggle/kaggle_ds.sh push "$DS_RUNS" "$RUNS_DIR" "thesis runs" \
        || echo "save to $DS_RUNS failed, continuing"
    bash training/kaggle/push_results.sh 03_train || echo "results push failed, continuing"
}
( while sleep $(( ${SAVE_MINUTES:-30} * 60 )); do save; done ) & saver=$!

finish() {
    kill "$saver" 2>/dev/null || true
    echo "---- saving the run folder ($(stamp))"
    save
}
trap finish EXIT
trap 'echo "---- stopped by the time box ($(stamp))"; exit 143' TERM

EPOCHS=${EPOCHS:-1} SAVE_STEPS=${SAVE_STEPS:-50} VAL_ROWS=${VAL_ROWS:-100} \
    bash training/run_lora.sh "$name" "$seed" full --qlora & pid=$!
wait "$pid"
