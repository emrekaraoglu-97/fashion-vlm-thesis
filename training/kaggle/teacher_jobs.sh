#!/usr/bin/env bash
# Run the teacher jobs against the local Ollama server, in the planned order
# and with the planned sizes, writing to the files data_prep/package.py reads.
#
# usage: teacher_jobs.sh preview [RUN ...]   20 rows per run into datasets/processed/teacher/preview/, printed
#        teacher_jobs.sh full [RUN ...]      the full targets into the output files below
#        teacher_jobs.sh list
#
# A run is one job over one input file. Text jobs use gemma3:4b, image jobs
# gemma3:12b (the 4b could not keep an advice dialogue in shape, so advice
# uses the 12b too). Advice goes last: it is the job most likely to need
# another round and the task the thesis can drop, so a session that runs out
# of time loses the least. All runs share one reply cache, so the 20 preview
# replies are not paid for again, and run.py appends and resumes by itself,
# so a run cut off by the session cap continues from where it stopped. Input
# subsets are drawn once with a fixed seed, so a rerun sends the same rows.
# When the time box stops the script, it saves once more before it exits.
# Override a
# target with TARGET_<run>=N; WORKERS (default 2) is the number of calls in
# flight and should match OLLAMA_NUM_PARALLEL.
#
# A full run goes through its input in chunks of CHUNK rows (default 500) and
# saves datasets/processed to the Kaggle dataset between chunks, at most once
# every CHECKPOINT_MINUTES (default 30). A session that dies in the middle of
# a run therefore loses at most the current chunk. The preview ends with a
# save too, which also proves the Kaggle credentials early.
#
# Advice scenarios with with_image: true have no image attached (the pool
# was never built), so about one in six is written as a text-only dialogue
# and marked image_dropped.
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"
mode=${1:-}; shift || true

# name          job                 input                                   output                                        model       target
RUNS=(
"style_train    style_label         teacher_inputs/style_label_train.jsonl  style/train.jsonl                             gemma3:12b  3500"
"style_val      style_label         teacher_inputs/style_label_val.jsonl    style/val.jsonl                               gemma3:12b  200"
"vqa_open_train vqa_open            teacher_inputs/vqa_open_train.jsonl     vqa_open/train.jsonl                          gemma3:12b  2500"
"vqa_open_val   vqa_open            teacher_inputs/vqa_open_val.jsonl       vqa_open/val.jsonl                            gemma3:12b  150"
"sizefit_train  sizefit_paraphrase  sizefit/train.jsonl                     sizefit/train_paraphrased.jsonl               gemma3:4b   3000"
"sizefit_val    sizefit_paraphrase  sizefit/val.jsonl                       sizefit/val_paraphrased.jsonl                 gemma3:4b   300"
"compat_train   compat_explanation  compat/disjoint/compat_train.jsonl      compat/disjoint/compat_train_explained.jsonl  gemma3:12b  3500"
"compat_val     compat_explanation  compat/disjoint/compat_valid.jsonl      compat/disjoint/compat_valid_explained.jsonl  gemma3:12b  250"
"advice_train   advice_dialogue     advice/scenarios_train.jsonl            advice/dialogues_train.jsonl                  gemma3:12b  2000"
"advice_val     advice_dialogue     advice/scenarios_val.jsonl              advice/dialogues_val.jsonl                    gemma3:12b  300"
)

case "$mode" in
    list) printf '%s\n' "${RUNS[@]}"; exit 0 ;;
    preview|full) ;;
    *) sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac

export TEACHER_BASE_URL=${TEACHER_BASE_URL:-http://127.0.0.1:11434/v1}
export TEACHER_API_KEY=ollama
# TEACHER_BACKEND=fake runs the whole script offline with canned replies.
backend=${TEACHER_BACKEND:-openai_compatible}
if [ "$backend" != fake ]; then
    curl -fsS "${TEACHER_BASE_URL%/v1}/api/version" >/dev/null || die "no Ollama server at $TEACHER_BASE_URL; run ollama.sh first"
fi

wanted=("$@")
work=$PROC/teacher
cache=$work/teacher_cache.sqlite
mkdir -p "$work/preview" "$work/inputs"
workers=${WORKERS:-2}

last_save=0
checkpoint() {
    # "force" saves regardless of the clock; a failed save must not stop the generation
    local now; now=$(date +%s)
    if [ "${1:-}" != force ] && [ $((now - last_save)) -lt $(( ${CHECKPOINT_MINUTES:-30} * 60 )) ]; then return 0; fi
    echo "---- saving datasets/processed to $DS_DATA ($(stamp))"
    if bash training/kaggle/push_data.sh; then last_save=$(date +%s); else echo "save failed, continuing"; fi
    # The newest thirty rows of every output go to the repository with each
    # save, so the generation can be read while it runs.
    # Locals, because the caller is in the middle of a run and uses the same names.
    local line name job input output model target
    for line in "${RUNS[@]}"; do
        read -r name job input output model target <<< "$line"
        [ -f "$PROC/$output" ] && tail -n 30 "$PROC/$output" > "$work/preview/latest_$name.jsonl"
    done
    bash training/kaggle/push_results.sh 01_data_and_teacher || echo "results push failed, continuing"
}

show_rows() {
    python3 - "$1" <<'EOF'
import json, sys
with open(sys.argv[1], encoding="utf-8") as f:
    rows = [json.loads(l) for l in f if l.strip()]
for row in rows[:3]:
    for turn in row["messages"]:
        if turn["role"] != "system":
            print(f"[{turn['role']}] {turn['content'][:400]}")
    print("--")
print(f"{len(rows)} rows in {sys.argv[1]}")
EOF
}

# In full mode the runs are gone through twice: first FIRST_PASS rows of
# every run (default 60), saved and pushed, so real output from all five jobs
# can be read within the first half hour; then the rest. The first pass is
# not thrown away, the second continues from it.
run_all() {
    local first=$1
    for line in "${RUNS[@]}"; do
        read -r name job input output model target <<< "$line"
        if [ ${#wanted[@]} -gt 0 ]; then
            case " ${wanted[*]} " in *" $name "*) ;; *) continue ;; esac
        fi
        inp=$PROC/$input
        [ -f "$inp" ] || die "missing $inp for $name (prepare_data.sh writes it)"
        override="TARGET_$name"
        target=${!override:-$target}
        subset=$work/inputs/${name}_${target}_shuffled.jsonl
        [ -f "$subset" ] || python3 training/kaggle/sample_rows.py "$inp" "$subset" "$target" --seed 0 --shuffle
        image_root=(--image-root "$PROC")
        [ "$job" = sizefit_paraphrase ] && image_root=()
        # A four-exchange dialogue does not fit the default reply length.
        extra=(); [ "$job" = advice_dialogue ] && extra=(--max-tokens 1800)

        echo
        echo "==== $name: $job on $(count_rows "$subset") rows with $model ($(stamp))"
        if [ "$mode" = preview ]; then
            out=$work/preview/$name.jsonl
            # A preview always starts clean, so a changed prompt is really tried
            # and not skipped because an older preview wrote the same row ids.
            rm -f "$out" "${out%.jsonl}.failures.jsonl"
            python3 data_prep/teacher/run.py --job "$job" --in "$subset" --out "$out" --cache "$cache" \
                --backend "$backend" --model "$model" "${image_root[@]}" --limit 20 --dry-run
            python3 data_prep/teacher/run.py --job "$job" --in "$subset" --out "$out" --cache "$cache" \
                --backend "$backend" --model "$model" "${image_root[@]}" "${extra[@]}" --limit 20 --workers "$workers"
            echo "---- first rows of $out"
            show_rows "$out"
        else
            out=$PROC/$output
            mkdir -p "$(dirname "$out")"
            total=$(count_rows "$subset")
            [ -n "$first" ] && [ "$first" -lt "$total" ] && total=$first
            # Advice is the slowest job, nine seconds a dialogue; 500 of them
            # would be eighty minutes between saves.
            chunk=${CHUNK:-500}; [ "$job" = advice_dialogue ] && chunk=${CHUNK:-200}
            upto=0
            while [ "$upto" -lt "$total" ]; do
                upto=$((upto + chunk)); [ "$upto" -gt "$total" ] && upto=$total
                # run.py skips rows already written, so each pass only does the new chunk
                python3 data_prep/teacher/run.py --job "$job" --in "$subset" --out "$out" --cache "$cache" \
                    --backend "$backend" --model "$model" "${image_root[@]}" "${extra[@]}" --workers "$workers" --limit "$upto"
                checkpoint
            done
            echo "$name: $(count_rows "$out") rows in $output, $(count_rows "${out%.jsonl}.failures.jsonl") failures"
        fi
    done
}

if [ "$mode" = full ]; then
    # timebox.sh ends the script with SIGTERM at the session deadline and
    # allows two minutes before it kills. That is enough for one last save,
    # so the rows since the last checkpoint are not lost with the session.
    trap 'echo "---- stopped by the time box ($(stamp)), saving what is there"; checkpoint force; exit 143' TERM
    run_all "${FIRST_PASS:-60}"
    checkpoint force
fi
run_all ""

[ "$mode" = preview ] && checkpoint force

if [ "$mode" = full ]; then
    checkpoint force
    echo
    echo "==== teacher outputs ($(stamp))"
    for line in "${RUNS[@]}"; do
        read -r name job input output model target <<< "$line"
        printf '  %-15s %7s rows  (target %s)  %s\n' "$name" "$(count_rows "$PROC/$output")" "$target" "$output"
    done
    if [ -f "$PROC/sizefit/train_paraphrased.jsonl" ]; then
        # The job checks every row before writing it; this is the second look.
        python3 data_prep/teacher/check_numbers.py \
            --original "$PROC/sizefit/train.jsonl" --rewritten "$PROC/sizefit/train_paraphrased.jsonl" | tail -3
    fi
fi
