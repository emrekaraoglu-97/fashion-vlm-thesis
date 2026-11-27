#!/usr/bin/env bash
# Run predict.py over the fixed evaluation files for one model and collect
# the predictions under $RUNS_DIR/predictions/NAME/.
#
# usage: predict_all.sh NAME [--adapter DIR] [--load-4bit] [--limit N]
#
#   NAME        base, or the run name whose adapter is given
#   --adapter   a checkpoint folder from run_lora.sh
#   --load-4bit load the base in nf4 (what the --qlora run trained against)
#   --limit N   first N rows of every file, for a quick check
#
# predict.py appends and resumes, so a cut-off session is continued by the
# same command. The files and their order (text first, the big multi-image
# ones last) are fixed here so every model is scored on the same rows.
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"
name=${1:?NAME}; shift
extra=("$@")
out=$RUNS_DIR/predictions/$name
mkdir -p "$out"
[ -f "$PROC/eval/sizefit_test.jsonl" ] || bash training/kaggle/eval_sets.sh

# file                 max new tokens
SETS=(
"sizefit_test          256"
"sizefit_edge          256"
"vqa_test_official     128"
"vqa_test_2000         128"
"compat_test_2000      128"
"fitb_test_2000         32"
)
for line in "${SETS[@]}"; do
    read -r set tokens <<< "$line"
    echo "== $name on $set ($(stamp))"
    python3 training/predict.py --test "$PROC/eval/$set.jsonl" --out "$out/$set.jsonl" \
        --image-root "$PROC" --max-pixels 200704 --max-new-tokens "$tokens" "${extra[@]}"
done
wc -l "$out"/*.jsonl
