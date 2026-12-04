#!/usr/bin/env bash
# Install Ollama in the session, start the server on the GPU in the
# background and pull the teacher models. Safe to run again: it skips what is
# already there.
#
# usage: ollama.sh [MODEL ...]          default: gemma3:12b gemma3:4b llama3.2-vision
#
# Model files go to $OLLAMA_MODELS on the scratch disk. The server keeps one
# model loaded at a time (a 12B at 4-bit plus its context is most of a 16 GB
# card) and answers two requests at once, which is what --workers 2 in the
# teacher runner sends. The context length is raised from the 4096 default
# because a compatibility prompt with eight images is about 2,300 tokens on
# Gemma 3 (256 per image) and the reply has to fit after it.
set -euo pipefail
source "$(dirname "$0")/env.sh"
models=("$@")
[ ${#models[@]} -gt 0 ] || models=(gemma3:12b gemma3:4b llama3.2-vision)

if command -v ollama >/dev/null; then
    echo "ollama $(ollama --version 2>/dev/null | head -1) already installed"
else
    # The installer unpacks a .tar.zst and stops if zstd is missing, which it
    # is on the Kaggle image.
    if ! command -v zstd >/dev/null; then
        apt-get update -qq && apt-get install -y -qq zstd
    fi
    curl -fsSL https://ollama.com/install.sh | sh
fi

export OLLAMA_HOST=${OLLAMA_HOST:-127.0.0.1:11434}
export OLLAMA_NUM_PARALLEL=${OLLAMA_NUM_PARALLEL:-2}
export OLLAMA_MAX_LOADED_MODELS=1
export OLLAMA_CONTEXT_LENGTH=${OLLAMA_CONTEXT_LENGTH:-8192}
export OLLAMA_KEEP_ALIVE=${OLLAMA_KEEP_ALIVE:-30m}
mkdir -p "$OLLAMA_MODELS"

if curl -fsS "http://$OLLAMA_HOST/api/version" >/dev/null 2>&1; then
    echo "ollama server already running on $OLLAMA_HOST"
else
    nohup ollama serve > "$SCRATCH/ollama_serve.log" 2>&1 &
    for i in $(seq 1 60); do
        curl -fsS "http://$OLLAMA_HOST/api/version" >/dev/null 2>&1 && break
        sleep 1
    done
    curl -fsS "http://$OLLAMA_HOST/api/version" >/dev/null || die "ollama serve did not come up; see $SCRATCH/ollama_serve.log"
    echo "ollama server started, log $SCRATCH/ollama_serve.log"
fi

for model in "${models[@]}"; do
    tagged=$model
    [[ $model == *:* ]] || tagged=$model:latest
    if ollama list 2>/dev/null | awk '{print $1}' | grep -qx "$tagged"; then
        echo "have $model"
    else
        ollama pull "$model"
    fi
done
ollama list
# The log says which GPU the server found; "no compatible GPUs" here means
# the accelerator is off in the notebook settings.
grep -i -m3 -E 'inference compute|no compatible|cuda' "$SCRATCH/ollama_serve.log" || true
