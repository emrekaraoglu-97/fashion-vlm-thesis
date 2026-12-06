#!/usr/bin/env bash
# Score one model's predictions with evaluation/metrics/report.py and keep
# the table and the JSON next to the predictions. With a second name, the
# first model is scored against it row by row (paired bootstrap).
#
# usage: report.sh NAME [BASELINE]
#
# Sets with no prediction file yet, or with predictions for only part of
# the rows, are skipped, so a partial session still gets a correct table.
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"
name=${1:?NAME}; base=${2:-}
out=$RUNS_DIR/predictions/$name
runs=()
for set in sizefit_test sizefit_edge vqa_test_official vqa_test_2000 compat_test_2000 fitb_test_2000; do
    pred=$out/$set.jsonl
    [ -s "$pred" ] || { echo "no predictions for $set, skipped"; continue; }
    # The metric scripts count a gold row with no prediction as a wrong
    # answer, so a set that is only partly predicted is left out until it
    # is complete.
    have=$(wc -l < "$pred"); want=$(wc -l < "$PROC/eval/$set.jsonl")
    [ "$have" -ge "$want" ] || { echo "$set has $have of $want predictions, skipped until complete"; continue; }
    if [ -n "$base" ] && [ -s "$RUNS_DIR/predictions/$base/$set.jsonl" ]; then
        runs+=(--run "$PROC/eval/$set.jsonl" "$RUNS_DIR/predictions/$base/$set.jsonl" "$pred")
    else
        runs+=(--run "$PROC/eval/$set.jsonl" "$pred")
    fi
done
[ ${#runs[@]} -gt 0 ] || { echo "no complete set to score under $out yet"; exit 0; }
python3 evaluation/metrics/report.py "${runs[@]}" --bootstrap "${BOOTSTRAP:-500}" --json "$out/report.json" \
    | tee "$out/report.txt"
