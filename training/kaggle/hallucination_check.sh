#!/usr/bin/env bash
# Second-model check on a sample of the teacher's image-grounded rows
# (prompts.md, last section): a different model family reads the image, the
# labels and the generated text and flags anything not visible or
# contradicting a label.
#
# usage: hallucination_check.sh [N]     default 300 rows across the three image jobs
#
# The check script itself is not in the repo yet; this is the call the
# notebook makes once it is (see training/README.md).
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"
n=${1:-300}
require_script "$HALLUCINATION_CHECK"
export TEACHER_BASE_URL=${TEACHER_BASE_URL:-http://127.0.0.1:11434/v1}
export TEACHER_API_KEY=ollama

inputs=()
for file in style/train.jsonl compat/disjoint/compat_train_explained.jsonl vqa_open/train.jsonl; do
    [ -f "$PROC/$file" ] && inputs+=("$PROC/$file")
done
[ ${#inputs[@]} -gt 0 ] || die "no teacher outputs yet; run teacher_jobs.sh full first"

python3 "$HALLUCINATION_CHECK" --root "$PROC" --sample "$n" --seed 0 \
    --backend openai_compatible --model llama3.2-vision \
    --cache "$PROC/teacher/teacher_cache.sqlite" \
    --out "$PROC/teacher/hallucination_check.jsonl" "${inputs[@]}"
