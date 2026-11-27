#!/usr/bin/env bash
# Install the inference stack on top of Kaggle's preinstalled torch, and with
# --swift the training stack as well. Pins follow training/environment.md.
#
# usage: install.sh [--swift]
#
# Kaggle's torch is kept rather than replaced: it matches the driver on the
# machine and ms-swift accepts anything from 2.0. The versions below were
# the ms-swift README's recommendations in October 2026; if pip cannot
# resolve one, the fix is here, and pip check at the end says what Kaggle's
# own packages think of the result.
set -euo pipefail
source "$(dirname "$0")/env.sh"

TRANSFORMERS=${TRANSFORMERS:-5.12.1}
PEFT=${PEFT:-"<0.21"}
MS_SWIFT=${MS_SWIFT:-4.6.0}
TRL=${TRL:-0.29.1}
DATASETS=${DATASETS:-4.8.4}

pip install -q --root-user-action=ignore "transformers==$TRANSFORMERS" "peft$PEFT" accelerate qwen_vl_utils bitsandbytes 2>&1 | grep -v -i 'already satisfied' || true
if [ "${1:-}" = --swift ]; then
    pip install -q --root-user-action=ignore "ms-swift==$MS_SWIFT" "trl==$TRL" "datasets==$DATASETS" 2>&1 | grep -v -i 'already satisfied' || true
fi
python3 - <<'EOF'
import importlib.util
import torch, transformers, peft, accelerate
print(f"torch {torch.__version__}, cuda {torch.version.cuda}, available {torch.cuda.is_available()}")
print(f"transformers {transformers.__version__}, peft {peft.__version__}, accelerate {accelerate.__version__}")
if importlib.util.find_spec("swift"):
    import swift
    print(f"ms-swift {swift.__version__}")
EOF
pip check || echo "pip check found conflicts; usually Kaggle's own packages, harmless unless an import above failed"
