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
# same command. The files are fixed here so every model is scored on the
# same rows. They are split over the two T4s, one process per card: the
# text and single-image sets on the first, the multi-image Polyvore sets on
# the second. The predictions are saved to thesis-results and to the repo
# every SAVE_MINUTES (30) while this runs and once more when it ends or is
# stopped by the time box, because a session can die without warning.
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"
name=${1:?NAME}; shift
extra=("$@")
out=$RUNS_DIR/predictions/$name
# thesis-results holds the predictions of every model in one archive, and a
# save replaces it. A fresh session therefore starts from what is stored,
# or saving one model would drop the others.
if ! ls "$RUNS_DIR"/predictions/*/*.jsonl >/dev/null 2>&1; then
    bash training/kaggle/kaggle_ds.sh pull "$DS_RESULTS" "$RUNS_DIR/predictions"
fi
mkdir -p "$out"
[ -f "$PROC/eval/sizefit_test.jsonl" ] || bash training/kaggle/eval_sets.sh

# file                 max new tokens
FIRST_GPU=(
"sizefit_test          256"
"sizefit_edge          256"
"vqa_test_official     128"
"vqa_test_2000         128"
)
SECOND_GPU=(
"compat_test_2000      128"
"fitb_test_2000         32"
)

save() {
    bash training/kaggle/kaggle_ds.sh push "$DS_RESULTS" "$RUNS_DIR/predictions" "thesis results" \
        || echo "save to $DS_RESULTS failed, continuing"
    bash training/kaggle/push_results.sh "${RESULTS_NAME:-02_baseline}" || echo "results push failed, continuing"
}

predict_sets() {
    local gpu=$1; shift
    local line set tokens
    for line in "$@"; do
        read -r set tokens <<< "$line"
        echo "== $name on $set, gpu $gpu ($(stamp))"
        CUDA_VISIBLE_DEVICES=$gpu python3 training/predict.py --test "$PROC/eval/$set.jsonl" --out "$out/$set.jsonl" \
            --image-root "$PROC" --max-pixels 200704 --max-new-tokens "$tokens" "${extra[@]}" 2>&1 | sed -u "s/^/[$set] /"
    done
}

gpus=$(nvidia-smi -L 2>/dev/null | wc -l || true)
pids=()
if [ "$gpus" -ge 2 ]; then
    predict_sets 0 "${FIRST_GPU[@]}" & pids+=($!)
    predict_sets 1 "${SECOND_GPU[@]}" & pids+=($!)
else
    predict_sets 0 "${FIRST_GPU[@]}" "${SECOND_GPU[@]}" & pids+=($!)
fi
( while sleep $(( ${SAVE_MINUTES:-30} * 60 )); do save; done ) & saver=$!

finish() {
    kill "$saver" 2>/dev/null || true
    echo "---- saving predictions ($(stamp))"
    save
    wc -l "$out"/*.jsonl 2>/dev/null || true
}
trap finish EXIT
trap 'echo "---- stopped by the time box ($(stamp))"; exit 143' TERM

status=0
for pid in "${pids[@]}"; do wait "$pid" || status=$?; done
exit "$status"
