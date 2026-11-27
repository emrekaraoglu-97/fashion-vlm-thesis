#!/usr/bin/env python3
"""Write the three Kaggle notebooks as .ipynb files. The notebooks are
short on purpose: every step is one call into training/kaggle/, so the
logic lives in the repo and the notebook only orders the steps and sets
the knobs. Edit this file and run it; do not edit the .ipynb by hand.

usage: make_notebooks.py [--out training/kaggle]
"""
import argparse
import json
import os

GITHUB_REPO = "emrekaraoglu-97/fashion-vlm-thesis"
SECRETS = ["GITHUB_TOKEN", "HF_TOKEN", "KAGGLE_USERNAME", "KAGGLE_KEY"]


def first_cell(settings):
    """Secrets, clone, setup. `settings` are the notebook's own knobs, exported
    to the environment so the shell cells below see them."""
    lines = [f'REPO = "{GITHUB_REPO}"', "SESSION_HOURS = 11      # the 12-hour cap minus time for the pushes at the end"]
    lines += [f"{k} = {v!r}" for k, v in settings.items()]
    lines += [
        "",
        "import os, subprocess, time",
        "from kaggle_secrets import UserSecretsClient",
        "secrets = UserSecretsClient()",
        f"for name in {SECRETS}:",
        "    os.environ[name] = secrets.get_secret(name)",
        'os.environ["GITHUB_REPO"] = REPO',
        'os.environ["SESSION_DEADLINE"] = str(int(time.time() + SESSION_HOURS * 3600))',
    ]
    lines += [f'os.environ["{k}"] = str({k})' for k in settings]
    lines += [
        "",
        'path = "/kaggle/working/thesis"',
        'url = f"https://{os.environ[\'GITHUB_TOKEN\']}@github.com/{REPO}.git"',
        "if os.path.isdir(path):",
        '    subprocess.run(["git", "-C", path, "pull", "-q", "--rebase", url, "main"], check=True)',
        "else:",
        '    subprocess.run(["git", "clone", "-q", url, path], check=True)',
        "    # the token stays out of .git/config, which a saved notebook version would keep",
        '    subprocess.run(["git", "-C", path, "remote", "set-url", "origin", f"https://github.com/{REPO}.git"], check=True)',
        "os.chdir(path)",
        "",
        "def run(log, script):",
        '    """One shell step: stops the notebook if it fails, logs to /kaggle/working/logs/<log>.log."""',
        '    body = f"source training/kaggle/env.sh\\n{{ {script}\\n}} 2>&1 | tee -a $LOGS/{log}.log"',
        '    subprocess.run(["bash", "-eo", "pipefail", "-c", body], check=True)',
        "",
        'subprocess.run(["bash", "training/kaggle/setup.sh"], check=True)',
    ]
    return "\n".join(lines)


def sh(body, log):
    """A code cell that runs one shell step through run() from the first
    cell, so its output streams into the notebook and a failure stops Run
    All, which is what we want for every step except the ones whose body
    says otherwise."""
    return f'run("{log}", """\n{body.strip(chr(10))}\n""")'


def notebook(cells):
    out = {"cells": [], "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"}},
        "nbformat": 4, "nbformat_minor": 5}
    for i, (kind, source) in enumerate(cells):
        cell = {"cell_type": kind, "id": f"cell-{i}", "metadata": {}, "source": source.rstrip("\n") + "\n"}
        if kind == "code":
            cell.update({"execution_count": None, "outputs": []})
        out["cells"].append(cell)
    return out


NOTEBOOKS = {}

NOTEBOOKS["01_data_and_teacher"] = [
    ("markdown", """# 01: data and teacher generation

Downloads the raw datasets, rebuilds `datasets/processed`, runs the teacher jobs on a local Ollama server and packages the training file. Settings for this notebook: accelerator GPU T4 x2, internet on, and the four secrets attached (`GITHUB_TOKEN`, `HF_TOKEN`, `KAGGLE_USERNAME`, `KAGGLE_KEY`).

The whole thing does not fit one session. Every step skips what an earlier session already produced, the teacher step stops at the session deadline, and the last cell saves the state to the Kaggle dataset `thesis-data` and the small outputs to GitHub. Run it with Save and Run All as many times as it takes; `training/README.md` has the expected times."""),
    ("code", first_cell({})),
    ("markdown", "Bring back the JSONL, teacher outputs and reply cache from the previous session, if there was one. Then download the raw sets, put the images where the rows expect them and run every converter; the first session spends about an hour here, later sessions redo only the downloads and unpacking because the scratch disk is wiped between sessions."),
    ("code", sh("bash training/kaggle/restore_data.sh\nbash training/kaggle/prepare_data.sh", "01_prepare")),
    ("markdown", "Install Ollama, start the server on the GPU and pull `gemma3:12b` (image jobs), `gemma3:4b` (text jobs) and `llama3.2-vision` (the second-model check). Then twenty rows per job, printed, so the replies can be read before the full run; they are cached, so the full run does not pay for them again. To stop here and read, run the notebook interactively up to this cell."),
    ("code", sh("bash training/kaggle/ollama.sh\nbash training/kaggle/teacher_jobs.sh preview", "01_teacher_preview")),
    ("markdown", "The full targets, in order: size and fit paraphrases, advice dialogues, style labels, compatibility explanations, open VQA questions, then the small validation runs. Stops at the session deadline and resumes next time."),
    ("code", sh('bash training/kaggle/timebox.sh --until "$SESSION_DEADLINE" bash training/kaggle/teacher_jobs.sh full', "01_teacher_full")),
    ("markdown", "Second-model check with `llama3.2-vision` on 300 generated rows (the check script is not written yet, so this reports that and moves on rather than stopping the notebook). Then package the training file with the smaller Kaggle mix (`training/mix_kaggle.json`; drop the argument for the mix in `package.py` itself), drop rows whose image is in a test file, fix the evaluation files and tar the images the final rows need."),
    ("code", sh('bash training/kaggle/hallucination_check.sh 300 || echo "hallucination check did not run (exit $?)"\n'
               "bash training/kaggle/package_data.sh training/mix_kaggle.json", "01_package")),
    ("markdown", "Save everything: data and images to the Kaggle datasets, the small outputs (previews, failure files, packaging stats, logs) to `results/01_data_and_teacher/<time>/` on GitHub."),
    ("code", sh("bash training/kaggle/push_data.sh\nbash training/kaggle/push_results.sh 01_data_and_teacher", "01_push")),
]

NOTEBOOKS["02_baseline"] = [
    ("markdown", """# 02: baseline

The untuned `Qwen2.5-VL-3B-Instruct` on the fixed evaluation files: all of size and fit, all of the official Fashionpedia test, and 2,000-row samples of the Fashionpedia test, the Polyvore compatibility test and the fill-in-the-blank test. Then `evaluation/metrics/report.py` with 500 bootstrap resamples.

Settings: GPU T4 x2, internet on, the four secrets, and the datasets `thesis-data` and `thesis-images` attached as inputs (Add Input, Your Work). Predictions resume, so if the session deadline stops the run, Save and Run All again."""),
    ("code", first_cell({})),
    ("markdown", "The inference stack on top of Kaggle's torch, then the evaluation files and the images they need."),
    ("code", sh("bash training/kaggle/install.sh\nbash training/kaggle/restore_data.sh --images", "02_setup")),
    ("markdown", "Base model, fp16, greedy decoding, images capped at 448 x 448 like the training run. Roughly 11,000 rows; the printed rate says how long it will take."),
    ("code", sh('bash training/kaggle/timebox.sh --until "$SESSION_DEADLINE" bash training/kaggle/predict_all.sh base', "02_predict")),
    ("markdown", "The closed-form metrics with bootstrap intervals, printed as one table and saved as JSON next to the predictions."),
    ("code", sh("bash training/kaggle/report.sh base", "02_report")),
    ("markdown", "Save the predictions and the report: the Kaggle dataset `thesis-results` is what notebook 03 reads for the paired comparison, `results/02_baseline/<time>/` on GitHub is where I read them."),
    ("code", sh('bash training/kaggle/kaggle_ds.sh push thesis-results "$RUNS_DIR/predictions" "thesis results"\n'
               "bash training/kaggle/push_results.sh 02_baseline", "02_push")),
]

NOTEBOOKS["03_train"] = [
    ("markdown", """# 03: LoRA training

One run of `training/run_lora.sh` per notebook run: a smoke test the first time, then the full run in 4-bit (`--qlora`, the T4 has no bf16) until the session deadline, then the run folder goes to the Kaggle dataset `thesis-runs` so the next session resumes from the newest checkpoint. When a run has finished (`DONE` in its folder), the evaluation cell scores the adapter on the evaluation files against the baseline.

Settings: GPU T4 x2, internet on, the four secrets, and `thesis-data`, `thesis-images` and (from the second session on) `thesis-runs` attached as inputs. `RUN_NAME` and `SEED` below are the only things to change between seeds."""),
    ("code", first_cell({"RUN_NAME": "seed0", "SEED": 0, "QLORA": 1, "EVAL_ANYWAY": 0})),
    ("markdown", "The training stack per `training/environment.md`, the data and images, and whatever earlier sessions saved: checkpoints from `thesis-runs`, baseline predictions from `thesis-results`."),
    ("code", sh("bash training/kaggle/install.sh --swift\n"
               "bash training/kaggle/restore_data.sh --images\n"
               'bash training/kaggle/kaggle_ds.sh pull thesis-runs "$RUNS_DIR"\n'
               'bash training/kaggle/kaggle_ds.sh pull thesis-results "$RUNS_DIR/predictions"', "03_setup")),
    ("markdown", "Smoke test (30 steps on 200 rows) only when this run has no checkpoint yet. Look for the trainable-parameter count under the language model only, a finite loss from step 1, and the seconds per step, which is the number the time estimates in `training/README.md` need."),
    ("code", sh('flags=(); [ "$QLORA" = 1 ] && flags=(--qlora)\n'
               'if ls -d "$RUNS_DIR/$RUN_NAME"/checkpoint-* >/dev/null 2>&1; then echo "checkpoints exist for $RUN_NAME, smoke test skipped"\n'
               'else bash training/run_lora.sh smoke "$SEED" smoke "${flags[@]}"; fi', "03_smoke")),
    ("markdown", "The full run, resumed from the newest checkpoint if there is one, stopped at the session deadline. Then the run folder goes to `thesis-runs` (smoke and predictions left out)."),
    ("code", sh('flags=(); [ "$QLORA" = 1 ] && flags=(--qlora)\n'
               'bash training/kaggle/timebox.sh --until "$SESSION_DEADLINE" bash training/run_lora.sh "$RUN_NAME" "$SEED" full "${flags[@]}"\n'
               'PUSH_EXCLUDE="predictions smoke" bash training/kaggle/kaggle_ds.sh push thesis-runs "$RUNS_DIR" "thesis runs"', "03_train")),
    ("markdown", "Once the run has finished: predictions with the adapter on the same evaluation files (resumable, usually a session of its own) and the report paired with the baseline. `EVAL_ANYWAY=1` in the first cell scores the newest checkpoint of an unfinished run."),
    ("code", sh('run="$RUNS_DIR/$RUN_NAME"\n'
               'if [ ! -f "$run/DONE" ] && [ "$EVAL_ANYWAY" != 1 ]; then echo "$RUN_NAME has not finished; no evaluation this session"; exit 0; fi\n'
               "ckpt=$(ls -d \"$run\"/checkpoint-* | sed 's/.*checkpoint-//' | sort -n | tail -1)\n"
               'load=(); [ "$QLORA" = 1 ] && load=(--load-4bit)\n'
               'bash training/kaggle/timebox.sh --until "$SESSION_DEADLINE" bash training/kaggle/predict_all.sh "$RUN_NAME" --adapter "$run/checkpoint-$ckpt" "${load[@]}"\n'
               'bash training/kaggle/report.sh "$RUN_NAME" base\n'
               'bash training/kaggle/kaggle_ds.sh push thesis-results "$RUNS_DIR/predictions" "thesis results"', "03_eval")),
    ("code", sh("bash training/kaggle/push_results.sh 03_train", "03_push_results")),
    ("markdown", """## The three-seed plan

The thesis reports the mean and spread over seeds 0, 1 and 2. Each seed is this notebook with `RUN_NAME` and `SEED` changed, and each needs at least one session of its own for training plus most of a session for the predictions. How many training sessions a seed takes depends on the seconds per step the smoke test prints and on the mix size (`training/README.md` has the arithmetic). If the weekly 30 GPU hours do not stretch to three seeds before the deadline, the thesis reports seed 0 with its bootstrap interval and says so; that decision is written down in `planning/milestones.md`."""),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.dirname(os.path.abspath(__file__)))
    args = ap.parse_args()
    for name, cells in NOTEBOOKS.items():
        path = os.path.join(args.out, f"{name}.ipynb")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(notebook(cells), f, indent=1, ensure_ascii=False)
            f.write("\n")
        print(f"wrote {path}, {len(cells)} cells")


if __name__ == "__main__":
    main()
