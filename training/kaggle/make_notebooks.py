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
    ("markdown", '# 01. Data preparation and teacher generation\n\nBuilds `datasets/processed` from the raw datasets, generates the synthetic text with the teacher model (Gemma 3 served by Ollama) and packages the training file. All steps are resumable; state is kept in the Kaggle dataset `thesis-data`.\n\nRequires GPU T4 x2, internet, and the secrets `GITHUB_TOKEN`, `HF_TOKEN`, `KAGGLE_USERNAME`, `KAGGLE_KEY`.'),
    ("code", first_cell({})),
    ("markdown", '## 1. Raw data and converters\n\nRestores the outputs of the previous session, downloads the raw datasets, unpacks the images and runs the converters.'),
    ("code", sh("bash training/kaggle/restore_data.sh\nbash training/kaggle/prepare_data.sh", "01_prepare")),
    ("markdown", '## 2. Teacher model and preview\n\nStarts Ollama with `gemma3:12b` (image jobs), `gemma3:4b` (text jobs) and `llama3.2-vision` (second-model check), then generates twenty rows per job for inspection. Replies are cached.'),
    ("code", sh("bash training/kaggle/ollama.sh\nbash training/kaggle/teacher_jobs.sh preview", "01_teacher_preview")),
    ("markdown", '## 3. Full generation\n\nStyle labels, open VQA questions, size and fit paraphrases, advice dialogues, compatibility explanations. The cell first restores the data and restarts the model server if the session was reset, runs 60 rows of every job, then the full targets, saving every 30 minutes. Stops at the session deadline.'),
    ("code", sh("bash training/kaggle/restore_data.sh\nbash training/kaggle/prepare_data.sh\nbash training/kaggle/ollama.sh\n"
               'bash training/kaggle/timebox.sh --until "$SESSION_DEADLINE" bash training/kaggle/teacher_jobs.sh full', "01_teacher_full")),
    ("markdown", '## 4. Second-model check and packaging\n\nChecks 300 generated rows with `llama3.2-vision`, then packages the training file (`training/mix_kaggle.json`), removes rows that share an image with a test file, and writes the fixed evaluation files.'),
    ("code", sh('bash training/kaggle/hallucination_check.sh 300 || echo "hallucination check did not run (exit $?)"\n'
               "bash training/kaggle/package_data.sh training/mix_kaggle.json", "01_package")),
    ("markdown", '## 5. Save outputs\n\nData and images to Kaggle datasets; previews, failure files, packaging statistics and logs to `results/01_data_and_teacher/` in the repository.'),
    ("code", sh("bash training/kaggle/push_data.sh\nbash training/kaggle/push_results.sh 01_data_and_teacher", "01_push")),
]

NOTEBOOKS["02_baseline"] = [
    ("markdown", '# 02. Baseline evaluation\n\nPackages the training file and evaluates the untuned `Qwen2.5-VL-3B-Instruct` on the fixed evaluation files: size and fit (all), the official Fashionpedia test (all), and 2,000-row samples of the Fashionpedia test, Polyvore compatibility and fill-in-the-blank. Metrics from `evaluation/metrics/report.py` with 500 bootstrap resamples.\n\nRequires GPU T4 x2, internet and the four secrets.'),
    ("code", first_cell({})),
    ("markdown", '## 1. Data and packaging\n\nRestores the generated data, rebuilds the image folders, packages the training file (`training/mix_kaggle.json`) and writes the evaluation files.'),
    ("code", sh("bash training/kaggle/restore_data.sh\nbash training/kaggle/prepare_data.sh\n"
               "bash training/kaggle/package_data.sh training/mix_kaggle.json\nbash training/kaggle/push_data.sh", "02_package")),
    ("markdown", '## 2. Predictions\n\nBase model, fp16, greedy decoding, images capped at 448 x 448 as in training, one process per GPU. Resumable; predictions are saved every 30 minutes to `thesis-results` and to `results/02_baseline/`.'),
    ("code", sh("bash training/kaggle/install.sh\n"
               'bash training/kaggle/kaggle_ds.sh pull thesis-results "$RUNS_DIR/predictions"\n'
               'bash training/kaggle/timebox.sh --until "$SESSION_DEADLINE" bash training/kaggle/predict_all.sh base', "02_predict")),
    ("markdown", '## 3. Metrics\n\nClosed-form metrics with bootstrap intervals, as a table and as JSON.'),
    ("code", sh("bash training/kaggle/report.sh base\nbash training/kaggle/push_results.sh 02_baseline", "02_report")),
]

NOTEBOOKS["03_train"] = [
    ("markdown", '# 03. LoRA fine-tuning\n\nTrains one seed with `training/run_lora.sh` in 4-bit (`--qlora`; the T4 does not support bf16). Checkpoints are stored in the Kaggle dataset `thesis-runs` and training resumes from the newest one. After the run finishes, the adapter is evaluated on the same files as the baseline.\n\nRequires GPU T4 x2, internet, the four secrets, and the datasets `thesis-data`, `thesis-images` and `thesis-runs` as inputs. `RUN_NAME` and `SEED` select the seed.'),
    ("code", first_cell({"RUN_NAME": "seed0", "SEED": 0, "QLORA": 1, "EVAL_ANYWAY": 0})),
    ("markdown", '## 1. Environment, data and checkpoints'),
    ("code", sh("bash training/kaggle/install.sh --swift\n"
               "bash training/kaggle/restore_data.sh --images\n"
               'bash training/kaggle/kaggle_ds.sh pull thesis-runs "$RUNS_DIR"\n'
               'bash training/kaggle/kaggle_ds.sh pull thesis-results "$RUNS_DIR/predictions"', "03_setup")),
    ("markdown", '## 2. Smoke test\n\n30 steps on 200 rows, only when the run has no checkpoint yet. Checks that only the language model has trainable parameters, that the loss is finite, and gives the seconds per step.'),
    ("code", sh('flags=(); [ "$QLORA" = 1 ] && flags=(--qlora)\n'
               'if ls -d "$RUNS_DIR/$RUN_NAME"/checkpoint-* >/dev/null 2>&1; then echo "checkpoints exist for $RUN_NAME, smoke test skipped"\n'
               'else bash training/run_lora.sh smoke "$SEED" smoke "${flags[@]}"; fi', "03_smoke")),
    ("markdown", '## 3. Training\n\nResumes from the newest checkpoint, stops at the session deadline, then saves the run folder to `thesis-runs`.'),
    ("code", sh('flags=(); [ "$QLORA" = 1 ] && flags=(--qlora)\n'
               'bash training/kaggle/timebox.sh --until "$SESSION_DEADLINE" bash training/run_lora.sh "$RUN_NAME" "$SEED" full "${flags[@]}"\n'
               'PUSH_EXCLUDE="predictions smoke" bash training/kaggle/kaggle_ds.sh push thesis-runs "$RUNS_DIR" "thesis runs"', "03_train")),
    ("markdown", '## 4. Evaluation\n\nPredictions with the adapter on the evaluation files and the report paired with the baseline. `EVAL_ANYWAY=1` evaluates the newest checkpoint of an unfinished run.'),
    ("code", sh('run="$RUNS_DIR/$RUN_NAME"\n'
               'if [ ! -f "$run/DONE" ] && [ "$EVAL_ANYWAY" != 1 ]; then echo "$RUN_NAME has not finished; no evaluation this session"; exit 0; fi\n'
               "ckpt=$(ls -d \"$run\"/checkpoint-* | sed 's/.*checkpoint-//' | sort -n | tail -1)\n"
               'load=(); [ "$QLORA" = 1 ] && load=(--load-4bit)\n'
               'bash training/kaggle/timebox.sh --until "$SESSION_DEADLINE" bash training/kaggle/predict_all.sh "$RUN_NAME" --adapter "$run/checkpoint-$ckpt" "${load[@]}"\n'
               'bash training/kaggle/report.sh "$RUN_NAME" base\n'
               'bash training/kaggle/kaggle_ds.sh push thesis-results "$RUNS_DIR/predictions" "thesis results"', "03_eval")),
    ("code", sh("bash training/kaggle/push_results.sh 03_train", "03_push_results")),
    ("markdown", '## Seeds\n\nResults are reported over seeds 0, 1 and 2 where the GPU quota allows; otherwise seed 0 with its bootstrap interval.'),
]


def colab_first_cell():
    """The first cell for Google Colab: the same four secrets, read from
    Colab's own store, and the repo under /content."""
    lines = [
        f'REPO = "{GITHUB_REPO}"',
        "SESSION_HOURS = 11      # free sessions usually end sooner; the scripts save every 30 minutes",
        "",
        "import os, subprocess, time",
        "from google.colab import userdata",
        f"for name in {SECRETS}:",
        "    os.environ[name] = userdata.get(name)",
        'os.environ["GITHUB_REPO"] = REPO',
        'os.environ["SESSION_DEADLINE"] = str(int(time.time() + SESSION_HOURS * 3600))',
        "",
        'path = "/content/thesis"',
        'url = f"https://{os.environ[\'GITHUB_TOKEN\']}@github.com/{REPO}.git"',
        "if os.path.isdir(path):",
        '    subprocess.run(["git", "-C", path, "pull", "-q", "--rebase", url, "main"], check=True)',
        "else:",
        '    subprocess.run(["git", "clone", "-q", url, path], check=True)',
        '    subprocess.run(["git", "-C", path, "remote", "set-url", "origin", f"https://github.com/{REPO}.git"], check=True)',
        "os.chdir(path)",
        "",
        "def run(log, script):",
        '    """One shell step: stops the notebook if it fails, logs to scratch/logs/<log>.log."""',
        '    body = f"source training/kaggle/env.sh\\n{{ {script}\\n}} 2>&1 | tee -a $LOGS/{log}.log"',
        '    subprocess.run(["bash", "-eo", "pipefail", "-c", body], check=True)',
        "",
        'subprocess.run(["bash", "training/kaggle/setup.sh"], check=True)',
    ]
    return "\n".join(lines)


DATA_STEPS = "bash training/kaggle/restore_data.sh\nbash training/kaggle/prepare_data.sh\n"

NOTEBOOKS["04_colab"] = [
    ("markdown", '# 04. Training and evaluation on Colab\n\nThe same scripts as notebooks 02 and 03, for sessions on a free Colab T4 when the weekly Kaggle GPU quota is used up. State moves through the Kaggle datasets (`thesis-data`, `thesis-runs`, `thesis-results`), so a run started on Kaggle continues here from its newest checkpoint and the other way round.\n\nRequires a T4 runtime and the four secrets (`GITHUB_TOKEN`, `HF_TOKEN`, `KAGGLE_USERNAME`, `KAGGLE_KEY`) in the Colab secrets panel with notebook access switched on.'),
    ("code", colab_first_cell()),
    ("markdown", '## Training\n\nRestores the data and the run folder, then continues `seed0` from its newest checkpoint.'),
    ("code", sh(DATA_STEPS + "bash training/kaggle/install.sh --swift\n"
               'bash training/kaggle/timebox.sh --until "$SESSION_DEADLINE" bash training/kaggle/train.sh seed0 0', "03_train")),
    ("markdown", '## Evaluation\n\nPredictions of the finished adapter on the six test files and the report paired with the baseline. Resumable.'),
    ("code", sh(DATA_STEPS + "bash training/kaggle/install.sh\n"
               'bash training/kaggle/timebox.sh --until "$SESSION_DEADLINE" bash training/kaggle/evaluate.sh seed0', "03_eval")),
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
