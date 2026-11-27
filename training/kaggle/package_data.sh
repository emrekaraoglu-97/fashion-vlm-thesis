#!/usr/bin/env bash
# Build the training file from the converter and teacher outputs, fix the
# evaluation files, and tar the images those rows need.
#
# usage: package_data.sh
#
# usage: package_data.sh [MIX.json]
#
# package.py takes the first existing alternative per entry, so the teacher
# files are used as soon as they exist and the rating-only or templated
# files otherwise. Its own CONFIG keeps the teacher entries at cap 0; the
# mix files under training/ raise them (training/README.md says which to
# use when). The image archive goes to the scratch disk, where push_data.sh
# picks it up.
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"
mix=${1:-}
config=()
if [ -n "$mix" ]; then
    [ -f "$mix" ] || die "no mix file $mix"
    config=(--config "$mix")
    echo "mix: $mix"
fi

echo "== package ($(stamp))"
python3 "$PACKAGE" "${config[@]}" --root "$PROC" --out "$PROC/final" --seed 0 --drop-leaks
python3 data_prep/validate_jsonl.py --root "$PROC" "$PROC/final/train.jsonl" "$PROC/final/val.jsonl"

echo "== evaluation files ($(stamp))"
bash training/kaggle/eval_sets.sh

echo "== image archive ($(stamp))"
python3 training/kaggle/collect_images.py --root "$PROC" --out "$SCRATCH/$DS_IMAGES.tar" \
    "$PROC/final/train.jsonl" "$PROC/final/val.jsonl" "$PROC"/eval/*.jsonl
ls -lh "$SCRATCH/$DS_IMAGES.tar"
