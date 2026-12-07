#!/usr/bin/env bash
# Evaluate a trained adapter on the fixed test files and score it against
# the baseline.
#
# usage: evaluate.sh [NAME]              default seed0
#
# Takes the newest checkpoint of the run. A run that has not finished is
# refused unless EVAL_ANYWAY=1, so a half-trained adapter is not scored by
# accident. The base is loaded in 4-bit, as it was during training.
# predict_all.sh resumes and saves as it goes, so a session that is cut off
# is continued by the same command; the report is written once every file
# is complete.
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

RESULTS_NAME=03_train bash training/kaggle/predict_all.sh "$name" --adapter "$run/checkpoint-$step" --load-4bit
bash training/kaggle/report.sh "$name" base
bash training/kaggle/push_results.sh 03_train
