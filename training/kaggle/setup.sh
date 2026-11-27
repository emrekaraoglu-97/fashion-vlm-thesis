#!/usr/bin/env bash
# First step of every notebook after the clone: show the machine, put the big
# folders on the scratch disk and write the Kaggle API credentials.
#
# usage: setup.sh
# Needs KAGGLE_USERNAME and KAGGLE_KEY in the environment (the notebook's
# first cell copies them from the Kaggle secrets).
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"

echo "== $(stamp), $(hostname), python $(python3 --version 2>&1 | cut -d' ' -f2)"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null || echo "no GPU visible"
df -h / /kaggle/working "$SCRATCH" 2>/dev/null | sed 's/^/  /' || true

# datasets/raw and datasets/processed are gitignored, so a fresh clone has
# neither. Both become links to the scratch disk; the validator resolves the
# root with realpath, so a link at this level is fine, a link below it is not.
mkdir -p "$SCRATCH/raw" "$SCRATCH/processed" "$HF_HOME" "$OLLAMA_MODELS" "$RUNS_DIR" "$LOGS" "$RESULTS"
for name in raw processed; do
    if [ -e "$REPO/datasets/$name" ] && [ ! -L "$REPO/datasets/$name" ]; then
        # A real folder from an earlier session in the same container; move
        # its contents across rather than hide them behind the link.
        cp -a "$REPO/datasets/$name/." "$SCRATCH/$name/" && rm -rf "$REPO/datasets/$name"
    fi
    [ -L "$REPO/datasets/$name" ] || ln -s "$SCRATCH/$name" "$REPO/datasets/$name"
done

if [ -n "${KAGGLE_USERNAME:-}" ] && [ -n "${KAGGLE_KEY:-}" ]; then
    mkdir -p ~/.kaggle
    printf '{"username": "%s", "key": "%s"}\n' "$KAGGLE_USERNAME" "$KAGGLE_KEY" > ~/.kaggle/kaggle.json
    chmod 600 ~/.kaggle/kaggle.json
    echo "kaggle credentials written for $KAGGLE_USERNAME"
else
    echo "KAGGLE_USERNAME or KAGGLE_KEY not set; dataset push and pull will fail" >&2
fi

pip install -q --root-user-action=ignore huggingface_hub kaggle 2>&1 | grep -v -i 'already satisfied' || true
echo "repo $REPO, scratch $SCRATCH, runs $RUNS_DIR"
