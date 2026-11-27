#!/usr/bin/env bash
# Score one model's predictions with evaluation/metrics/report.py and keep
# the table and the JSON next to the predictions. With a second name, the
# first model is scored against it row by row (paired bootstrap).
#
# usage: report.sh NAME [BASELINE]
#
# Sets with no prediction file yet are skipped, so a partial session still
# gets a table.
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"
name=${1:?NAME}; base=${2:-}
out=$RUNS_DIR/predictions/$name
runs=()
for set in sizefit_test sizefit_edge vqa_test_official vqa_test_2000 compat_test_2000 fitb_test_2000; do
    pred=$out/$set.jsonl
    [ -s "$pred" ] || { echo "no predictions for $set, skipped"; continue; }
    if [ -n "$base" ] && [ -s "$RUNS_DIR/predictions/$base/$set.jsonl" ]; then
        runs+=(--run "$PROC/eval/$set.jsonl" "$RUNS_DIR/predictions/$base/$set.jsonl" "$pred")
    else
        runs+=(--run "$PROC/eval/$set.jsonl" "$pred")
    fi
done
[ ${#runs[@]} -gt 0 ] || die "nothing to score under $out"
python3 evaluation/metrics/report.py "${runs[@]}" --bootstrap "${BOOTSTRAP:-500}" --json "$out/report.json" \
    | tee "$out/report.txt"
