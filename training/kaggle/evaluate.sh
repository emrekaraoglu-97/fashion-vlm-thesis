#!/usr/bin/env bash
# Evaluate a trained adapter on the fixed test files and score it against
# the baseline.
#
# usage: evaluate.sh [NAME]              default seed0
#
# Two models are run. base_hint is the untuned model with the answer format
# and one example added to every prompt (predict.py --format-hint): the
# plain baseline loses most of its points to answers the scorers cannot
# read, and a comparison against it would mostly measure formatting. Then
# the adapter, from the newest checkpoint of the run, with the base loaded
# in 4-bit as it was during training. A run that has not finished training
# is refused unless EVAL_ANYWAY=1.
#
# predict_all.sh resumes and saves as it goes, so a session that is cut off
# is continued by the same command. The reports (base_hint against base,
# the adapter against base_hint) cover the files that are complete, and a
# random sample of rows with the images and every model's answer is written
# to runs/qualitative.
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"
name=${1:-seed0}
run=$RUNS_DIR/$name

[ -d "$run" ] || bash training/kaggle/kaggle_ds.sh pull "$DS_RUNS" "$RUNS_DIR"
[ -d "$run" ] || die "no run folder $run, and none in $DS_RUNS"
if [ ! -f "$run/DONE" ] && [ "${EVAL_ANYWAY:-0}" != 1 ]; then
    die "$name has not finished training (no $run/DONE); set EVAL_ANYWAY=1 to score the newest checkpoint anyway"
fi
step=$(ls -d "$run"/checkpoint-* | sed 's/.*checkpoint-//' | grep -E '^[0-9]+$' | sort -n | tail -1)
[ -n "$step" ] || die "no checkpoint in $run"
echo "evaluating $name, checkpoint-$step ($(stamp))"

summarise() {
    bash training/kaggle/report.sh base_hint base
    bash training/kaggle/report.sh "$name" base_hint
    python3 evaluation/qualitative.py --eval-dir "$PROC/eval" --image-root "$PROC" \
        --predictions "$RUNS_DIR/predictions" --models base base_hint "$name" --out "$RUNS_DIR/qualitative"
    bash training/kaggle/push_results.sh 03_train
}

export RESULTS_NAME=03_train
bash training/kaggle/predict_all.sh base_hint --format-hint
summarise
bash training/kaggle/predict_all.sh "$name" --adapter "$run/checkpoint-$step" --load-4bit
summarise
