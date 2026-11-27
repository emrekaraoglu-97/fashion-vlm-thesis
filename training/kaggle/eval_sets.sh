#!/usr/bin/env bash
# The fixed evaluation files under datasets/processed/eval/: the whole size
# and fit test sets and the official Fashionpedia test, plus seeded 2,000-row
# samples of the big Polyvore and Fashionpedia test files. The samples are
# files of their own because the metric scripts score every gold row, so a
# prediction file that covers 2,000 of 18,000 rows would count the rest as
# empty answers. Seed 0 makes the samples identical in every session, which
# is what lets a LoRA run be paired with the baseline row by row.
#
# usage: eval_sets.sh        (skips files that exist)
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"
mkdir -p "$PROC/eval"

copy_or_skip() { [ -f "$2" ] && echo "have $2" || cp "$1" "$2"; }
sample_or_skip() { [ -f "$2" ] && echo "have $2" || python3 training/kaggle/sample_rows.py "$1" "$2" "$3" --seed 0; }

copy_or_skip "$PROC/sizefit/test.jsonl" "$PROC/eval/sizefit_test.jsonl"
copy_or_skip "$PROC/sizefit/eval_edge_cases.jsonl" "$PROC/eval/sizefit_edge.jsonl"
copy_or_skip "$PROC/vqa/test_official.jsonl" "$PROC/eval/vqa_test_official.jsonl"
sample_or_skip "$PROC/vqa/test.jsonl" "$PROC/eval/vqa_test_2000.jsonl" 2000
sample_or_skip "$PROC/compat/disjoint/compat_test.jsonl" "$PROC/eval/compat_test_2000.jsonl" 2000
sample_or_skip "$PROC/compat/disjoint/fitb_test.jsonl" "$PROC/eval/fitb_test_2000.jsonl" 2000
wc -l "$PROC"/eval/*.jsonl
