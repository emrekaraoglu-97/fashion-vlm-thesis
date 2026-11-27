#!/usr/bin/env bash
# Bring back what earlier sessions saved: the JSONL, teacher outputs and
# reply cache from thesis-data, and with --images the image archive from
# thesis-images (attach it to the notebook as an input so this is a tar
# extraction and not a download).
#
# usage: restore_data.sh [--images]
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"

bash training/kaggle/kaggle_ds.sh pull "$DS_DATA" "$PROC"
if [ "${1:-}" = --images ]; then
    bash training/kaggle/kaggle_ds.sh pull "$DS_IMAGES" "$PROC" --link
fi
if [ -f "$PROC/sizefit/test.jsonl" ]; then
    bash training/kaggle/eval_sets.sh
fi
echo "datasets/processed now holds:"
find "$PROC" -maxdepth 2 -name '*.jsonl' | sort | head -60 | sed 's/^/  /'
