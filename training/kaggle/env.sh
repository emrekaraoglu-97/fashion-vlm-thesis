# Paths and small helpers shared by the Kaggle scripts. Sourced, never run.
#
# On Kaggle the repo lives in /kaggle/working/thesis and the big data in
# /kaggle/tmp (the scratch disk; /kaggle/working is capped at about 20 GB and
# is what a saved notebook version keeps). Outside Kaggle the same scripts
# work from the repo folder with a scratch/ folder next to datasets/.

REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
if [ -d /kaggle ]; then
    SCRATCH=${SCRATCH:-/kaggle/tmp}
    RUNS_DIR=${RUNS_DIR:-/kaggle/working/runs}
    LOGS=${LOGS:-/kaggle/working/logs}
    INPUT=/kaggle/input
else
    SCRATCH=${SCRATCH:-$REPO/scratch}
    RUNS_DIR=${RUNS_DIR:-$REPO/runs}
    LOGS=${LOGS:-$SCRATCH/logs}
    INPUT=${INPUT:-$SCRATCH/input}
fi
RAW=$REPO/datasets/raw
PROC=$REPO/datasets/processed
RESULTS=$REPO/results
export HF_HOME=${HF_HOME:-$SCRATCH/hf}
export OLLAMA_MODELS=${OLLAMA_MODELS:-$SCRATCH/ollama}
export RUNS_DIR DATA_DIR=$PROC
export PYTHONUNBUFFERED=1

# Kaggle dataset slugs. The owner is the KAGGLE_USERNAME secret.
DS_DATA=thesis-data
DS_IMAGES=thesis-images
DS_RUNS=thesis-runs
DS_RESULTS=thesis-results

# The data_prep scripts the notebooks call, in one place. The hallucination
# check is the one that is not written yet (26 Nov); the notebook step that
# needs it stops with a message until it exists under this name.
MAKE_TEACHER_INPUTS=$REPO/data_prep/fashionpedia/make_teacher_inputs.py
PACKAGE=$REPO/data_prep/package.py
HALLUCINATION_CHECK=$REPO/data_prep/teacher/hallucination_check.py

die() { echo "$*" >&2; exit 1; }

require_file() { [ -e "$1" ] || die "missing $1${2:+: $2}"; }

require_script() {
    [ -f "$1" ] || die "$1 is not in the repo yet; see training/README.md, section 'Scripts the notebooks expect'"
}

stamp() { date -u +%Y-%m-%dT%H:%M:%SZ; }

# Prints how many lines a JSONL has, 0 when it is missing.
count_rows() { if [ -f "$1" ]; then grep -c '' "$1"; else echo 0; fi; }
