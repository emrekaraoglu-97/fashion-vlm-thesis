#!/usr/bin/env bash
# Copy the small outputs of a session into results/<notebook>/<time>/ in the
# repo and push them to GitHub, which is where I can read them from the
# workstation. Checkpoints and images never go through here; they go to the
# Kaggle datasets.
#
# usage: push_results.sh NOTEBOOK        e.g. 01_data_and_teacher
# Needs GITHUB_TOKEN and GITHUB_REPO (owner/name) in the environment.
#
# What is copied, when it exists: the logs of this session, teacher previews
# and failure files, stats.json and test_manifest.json from packaging,
# prediction JSONL with report.json and report.txt, the qualitative pages
# with their scaled-down images, and for a training run
# its log, args.json, logging.jsonl and the trainer_state.json of the newest
# checkpoint. Files over 50 MB are skipped and named. The commit is made as
# me, pulled with --rebase first so two sessions pushing on the same day do
# not collide, and pushed to main.
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"
notebook=${1:?NOTEBOOK}
: "${GITHUB_TOKEN:?set GITHUB_TOKEN}"
: "${GITHUB_REPO:?set GITHUB_REPO as owner/name}"

session=$(date -u +%Y-%m-%dT%H-%MZ)
dest=$SCRATCH/results_out/$notebook/$session
mkdir -p "$dest"

take() {
    # take SRC [NAME]: copy one file into $dest, under NAME when given, unless it is too big.
    local src=$1 name=${2:-}
    [ -f "$src" ] || return 0
    if [ "$(stat -c %s "$src")" -gt $((50 << 20)) ]; then
        echo "skipped $src (over 50 MB)"; return 0
    fi
    [ -n "$name" ] || name=$(basename "$src")
    mkdir -p "$dest/$(dirname "$name")"
    cp "$src" "$dest/$name"
}

for log in "$LOGS"/*.log; do take "$log" "logs/$(basename "$log")"; done
for f in "$PROC"/teacher/preview/*.jsonl; do
    case "$f" in *.failures.jsonl) ;; *) take "$f" "teacher_preview/$(basename "$f")" ;; esac
done
# The trailing slash makes find follow datasets/processed when it is a link.
while IFS= read -r f; do take "$f" "failures/${f#"$PROC"/}"; done < <(find "$PROC/" -name '*.failures.jsonl' 2>/dev/null)
take "$PROC/final/stats.json" packaging/stats.json
take "$PROC/final/test_manifest.json" packaging/test_manifest.json
take "$PROC/teacher/hallucination_check.jsonl" hallucination_check.jsonl
for dir in "$RUNS_DIR"/predictions/*/; do
    [ -d "$dir" ] || continue
    name=$(basename "$dir")
    for f in "$dir"/*.jsonl "$dir"/report.json "$dir"/report.txt; do take "$f" "predictions/$name/$(basename "$f")"; done
done
while IFS= read -r f; do take "$f" "qualitative/${f#"$RUNS_DIR"/qualitative/}"; done \
    < <(find "$RUNS_DIR/qualitative" -type f 2>/dev/null)
for run in "$RUNS_DIR"/*/; do
    [ -f "$run/args.json" ] || [ -n "$(ls "$run"/train_*.log 2>/dev/null)" ] || continue
    name=$(basename "$run")
    for f in "$run"/train_*.log "$run"/args.json "$run"/logging.jsonl "$run"/DONE; do take "$f" "runs/$name/$(basename "$f")"; done
    newest=$(ls -d "$run"/checkpoint-* 2>/dev/null | sed 's/.*checkpoint-//' | grep -E '^[0-9]+$' | sort -n | tail -1 || true)
    if [ -n "$newest" ]; then
        take "$run/checkpoint-$newest/trainer_state.json" "runs/$name/checkpoint-$newest/trainer_state.json"
        take "$run/checkpoint-$newest/adapter_config.json" "runs/$name/checkpoint-$newest/adapter_config.json"
    fi
done

count=$(find "$dest" -type f | wc -l)
if [ "$count" = 0 ]; then
    echo "nothing to push for $notebook"; rmdir "$dest"; exit 0
fi
echo "$count files in $dest ($(du -sh "$dest" | cut -f1))"

# RESULTS_REMOTE is only for running this outside Kaggle against a mirror.
url=${RESULTS_REMOTE:-https://$GITHUB_TOKEN@github.com/$GITHUB_REPO.git}
# The push goes through a separate clone. Pulling into the working copy
# would swap the scripts under a job that is still running from them.
clone=$SCRATCH/results_clone
if [ ! -d "$clone/.git" ]; then
    git clone -q --depth 1 "$url" "$clone"
fi
git -C "$clone" fetch -q --depth 1 "$url" main
git -C "$clone" reset -q --hard FETCH_HEAD
mkdir -p "$clone/results/$notebook"
cp -r "$dest" "$clone/results/$notebook/"
git -C "$clone" add "results/$notebook/$session"
git -C "$clone" -c user.name="Emre Karaoglu" -c user.email="${GIT_EMAIL:-emre.karaoglu@tensor-omega.com}" \
    commit -q -m "results from kaggle session $session"
git -C "$clone" push -q "$url" HEAD:main
rm -rf "$dest"
echo "pushed results/$notebook/$session to $GITHUB_REPO"
