# Training on Kaggle

Everything that needs a GPU or the open internet runs on Kaggle's free
notebooks: the teacher generation, the baseline, the LoRA runs and their
evaluation. My job on the Kaggle side is to upload three notebooks, set
four secrets, and press Save and Run All, as many times as it takes. The
notebooks are short on purpose; every step is a script under
`training/kaggle/`, cloned from this repo at the start of each session, so
the logic is versioned here and a fix is a commit, not a notebook edit.

Written on 26 November 2026. The last section says which facts I checked
online that day and which I could not.

## What Kaggle gives

A free session gets a GPU (T4 x2, 2 x 15 GB, or one P100, 16 GB), 32 GB of
RAM, about 20 GB under `/kaggle/working` that a saved version keeps, more
scratch disk elsewhere, internet when the setting is on, and a cap of 12
hours per run. GPU time is capped at about 30 hours a week. The scratch
disk is wiped between sessions. So the plan is built around three facts:
nothing runs longer than one session, every long step resumes from where
it stopped, and state lives in Kaggle datasets and on GitHub, not in the
session.

## What to create once

1. A Kaggle account with the phone number verified; without that there is no GPU and no internet in notebooks.
2. A Kaggle API key: Settings, API, "Create New Token" (the legacy `kaggle.json`). Its two values go into the secrets as `KAGGLE_USERNAME` and `KAGGLE_KEY`.
3. A Hugging Face token (read) as the secret `HF_TOKEN`, from an account that has accepted the terms of `mvasil/polyvore-outfits` (open the page, tick the academic-use box; approval is automatic).
4. The private GitHub repo `emrekaraoglu-97/fashion-vlm-thesis` with this code on `main`, and a fine-grained personal access token with contents read and write on that one repo, as the secret `GITHUB_TOKEN`. The notebooks clone with it and push results with it.
5. The four secrets are set once under Add-ons, Secrets, and then switched on for each of the three notebooks; a secret that is not attached to a notebook does not exist for it.

Gemma 3 needs no account anywhere: the notebook pulls `gemma3:12b` and
`gemma3:4b` from the Ollama library, which is not gated. The copies on
Hugging Face are gated behind the Gemma terms (checked below), but nothing
here touches them. Keep the notebooks private: the data under academic
terms passes through them.

## The three notebooks, in order

Each notebook is created once (New Notebook, File, Import Notebook, pick the
`.ipynb` from `training/kaggle/`), with the accelerator set to GPU T4 x2,
internet on, and the secrets switched on. The first cell of every notebook
sets `REPO`, reads the secrets, clones the repo into `/kaggle/working/thesis`
and runs `setup.sh`, which links `datasets/raw` and `datasets/processed` to
the scratch disk and writes the Kaggle credentials. Nothing else needs
editing.

`01_data_and_teacher.ipynb`. Downloads the raw sets (`datasets/download.py`:
the small ones, the gated Polyvore copy, the Fashionpedia image zips),
writes the Polyvore images out of the parquet shards and unpacks the
Fashionpedia zips to the paths the rows use, runs every converter (Polyvore
with the 8-item cap for both split types, Fashionpedia VQA, size and fit,
advice scenarios for seeds 1 and 2, the teacher inputs), installs Ollama,
starts it on the GPU, pulls the three models, runs twenty rows of every
teacher job and prints them, then the full targets until the session
deadline, then the second-model check (once its script exists), then
`package.py --drop-leaks` with `training/mix_kaggle.json`, the fixed
evaluation files, and the image archive. The last cell pushes
`datasets/processed` without images as a new version of the Kaggle dataset
`thesis-data`, the image archive once as `thesis-images`, and the small
outputs to GitHub.

`02_baseline.ipynb`. Attach `thesis-data` and `thesis-images` as inputs.
Installs the inference stack, restores the evaluation files and images,
runs `predict.py` with the untuned 3B on all of size and fit (600 test
rows plus the 400 edge cases), all of the official Fashionpedia test
(4,632), and 2,000-row samples of the Fashionpedia test, the compatibility
test and the fill-in-the-blank test, then `report.py --bootstrap 500`.
Pushes the predictions and the report to the dataset `thesis-results` and
to GitHub.

`03_train.ipynb`. Attach `thesis-data`, `thesis-images` and, from the
second session on, `thesis-runs`. Installs ms-swift per `environment.md`,
restores data, checkpoints and the baseline predictions, runs the smoke
test the first time (30 steps on 200 rows, grad accumulation 1), then
`run_lora.sh seed0 0 full --qlora` until the session deadline, then pushes
the run folder to `thesis-runs`. Once the run has written `DONE`, the
evaluation cell runs `predict.py` with the newest checkpoint on the same
evaluation files and `report.py` paired with the baseline. `RUN_NAME` and
`SEED` in the first cell are the only things that change between seeds.

## The resume discipline

Run with Save and Run All, not interactively, so the session keeps going
with the browser closed and the saved version keeps `/kaggle/working`. The
first cell sets a deadline eleven hours ahead; the long steps (teacher
jobs, predictions, training) run under `timebox.sh --until` that deadline,
which stops them cleanly, and the cells after them, which save state, still
run. A step that is stopped is continued by running the notebook again:
`run.py` skips rows already in its output and keeps a reply cache,
`predict.py` skips ids already written, and `run_lora.sh` resumes from the
newest complete checkpoint (`checkpoint-N` with a `trainer_state.json`;
the trainer stages a checkpoint under a temporary name and renames it, so
a session cut mid-write leaves nothing half-done that looks whole). A
checkpoint is written every 100 optimiser steps; two are kept.

Never run two sessions of the same notebook at the same time. Each pushes
a new version of the same Kaggle dataset and the second would overwrite
the first. The GitHub pushes are safe to overlap, since each session
writes its own dated folder and pulls with rebase first.

Where state lives:

| Kaggle dataset | holds | written by | read by |
|---|---|---|---|
| `thesis-data` | `datasets/processed` minus the images: JSONL, teacher outputs, reply cache, `final/`, `eval/` | 01, every session | 01 (resume), 02, 03 |
| `thesis-images` | one tar of the images the final train, val and evaluation rows use | 01, once | 02, 03, attached as input |
| `thesis-runs` | run folders with their checkpoints | 03, every session | 03 |
| `thesis-results` | prediction JSONL and reports per model | 02, 03 | 03 (paired comparison) |

The images are a dataset of their own because they never change after the
first packaging while the JSONL changes every session, and every version
of a dataset counts against the private quota in full. Whether that quota
takes a tar of this size is one of the things I could not verify; the
archive prints its size, and if Kaggle refuses it the fallback is two
archives, one per source.

Results that I read come back through GitHub, since the workstation can
reach GitHub but not Kaggle. `push_results.sh` copies the small outputs of
a session into `results/<notebook>/<time>/` (logs, teacher previews,
failure files, `stats.json` and `test_manifest.json`, prediction JSONL,
`report.json` and `report.txt`, a run's training log, `args.json`,
`logging.jsonl` and the `trainer_state.json` of its newest checkpoint;
never checkpoints or images) and pushes a commit `results from kaggle
session <time>` to `main`.

## How long things take

Guesses, every one of them, until the first session prints real numbers;
the places to read them are named.

Notebook 01, first session: downloads 17 GB, about 10 to 20 minutes;
Polyvore images out of the parquet shards and the Fashionpedia unzip, 15 to
30 minutes; converters and validator, under 10 minutes; Ollama install and
three model pulls (8.2, 3.4 and 7.8 GB), about 10 minutes. Later sessions
repeat the downloads and unpacking (the scratch disk is wiped), so budget
45 minutes before the teacher jobs start each time. Pushing an image set of
roughly 10 to 15 GB as `thesis-images` could take half an hour.

The teacher jobs are the big unknown. Targets: 3,000 size and fit
paraphrases and 2,000 advice dialogues on `gemma3:4b`; 6,000 style labels,
8,000 compatibility explanations and 6,000 open-VQA calls on `gemma3:12b`;
plus small validation runs of 300 to 500 each. That is about 27,000 calls.
On a T4 with the 12B at 4-bit I expect something like 5 to 10 seconds per
image call and 10 to 30 seconds per dialogue, so 40 to 70 GPU hours in all,
which is two weeks of quota. The preview run prints the time per job for
twenty rows; multiply by the target and decide. `TARGET_<run>=N` in the
environment lowers any target, and `teacher_jobs.sh list` shows the names.
If the number is bad, the order of the runs is the order of importance:
size and fit, advice, style, compatibility, open VQA.

Notebook 02: about 11,600 rows. Text-only rows at a second or two each,
single-image rows at two to four, eight-image rows at five to ten, so 6 to
10 hours, which is why it runs under the deadline and resumes.

Notebook 03: `training/mix_kaggle.json` packages about 25,000 training
rows, which at an effective batch of 16 is about 1,560 steps an epoch,
3,100 for two. The smoke test prints seconds per step at grad accumulation
1, so one full step costs about sixteen times that plus the evaluation
every 100 steps on 300 val rows. If a smoke step takes 2 seconds, a full
step takes about 35 and the run takes 30 hours, three sessions; at 1
second, about 15 hours, two sessions. The adapter's evaluation is a
session of its own. Three seeds at those numbers are three to four weeks
of quota, which is why the notebook's last cell says what happens if that
does not fit: seed 0 with its bootstrap interval. The config inside
`package.py` (41,000 rows before any teacher entry is switched on) is for
an A100 if one turns up, not for a T4.

## Scripts

`run_lora.sh NAME SEED [smoke|full] [--qlora]` is the training command
with the first-run config from `setup_notes.md`: LoRA on the language
model only, rank 16, alpha 32, dropout 0.05, learning rate 1e-4 with
cosine schedule and 5 percent warmup, 2 epochs, batch 1 with gradient
accumulation 16, `MAX_PIXELS` 200704 (448 x 448, the image budget note)
and `max_length` 4096. `--qlora` loads the base in nf4 with fp16 compute,
because the T4 and the P100 have no bf16; without it the run is bf16 for a
card that has it. It reads `datasets/processed/final/{train,val}.jsonl`
with `ROOT_IMAGE_DIR` at `datasets/processed`, writes to `$RUNS_DIR/NAME`
with `--add_version false` so the folder name is stable, saves every
`SAVE_STEPS` (100), evaluates on `VAL_ROWS` (300) rows of val, resumes
from the newest complete checkpoint, and writes `DONE` when the trainer
exits normally. The argument handling and the resume logic were tested
with a stand-in `swift` that echoes its arguments; the command itself has
not run on a GPU yet.

`predict.py` runs the base model or the base plus a peft adapter over a
test JSONL with plain transformers and `qwen_vl_utils`, one row at a time,
greedy, every image capped at `--max-pixels`, and writes
`{"id": <line index>, "prediction": ..., "task": ...}` per line, appending
and resuming. `--dry-run N` prints the converted prompts without loading
torch; that is what was tested here, on the VQA, fill-in-the-blank (nine
images) and size and fit (text only, system turn) test files. The model
part has not run, since this machine has no GPU and no torch.

Under `training/kaggle/`: `env.sh` (paths, dataset names, helpers, sourced
by the rest), `setup.sh`, `prepare_data.sh`, `ollama.sh`,
`teacher_jobs.sh`, `hallucination_check.sh`, `package_data.sh`,
`eval_sets.sh`, `push_data.sh`, `restore_data.sh`, `install.sh`,
`predict_all.sh`, `report.sh`, `push_results.sh`, `kaggle_ds.sh` (push and
pull of the datasets), `timebox.sh`, `sample_rows.py` (seeded subsets),
`collect_images.py` (the image tar) and `make_notebooks.py`, which writes
the three `.ipynb` files; edit it and run it rather than the notebooks.
Each script says at the top what it does and takes. They were run here end
to end where that was possible: the teacher runner against a stand-in
server that answers like the fake backend (preview, full, cache reuse,
resume), packaging with a reduced mix on the fixtures, the evaluation
files, the report with gold copies, the dataset helper against a stand-in
`kaggle` command, and the results push against a local bare repository
with a concurrent commit to rebase over.

`training/mix_kaggle.json` is the `package.py` config with caps that fit a
T4: compat 5,000, FITB 3,000, closed VQA 6,000, open VQA 4,000, style
3,000, advice 1,500, size and fit 2,500. Drop the argument to
`package_data.sh` to use the config inside `package.py`.

## Things to know before the first run

The hallucination check script (`data_prep/teacher/hallucination_check.py`)
is not written. The notebook cell calls it and reports that it did not run
instead of stopping; the call it will make is in `hallucination_check.sh`.

Advice scenarios with `with_image: true` (one in six) have no image
attached yet, so `run.py` counts them as failures without a call. They are
retried free once the image pool is chosen and attached.

`parquet_to_images.py` guesses the column names of the Polyvore parquet
shards. If it guesses wrong it prints the real names and stops;
`POLYVORE_ID_COLUMN`, `POLYVORE_IMAGE_COLUMN` and `POLYVORE_ITEMS_COLUMN`
in the environment of `prepare_data.sh` fix that. The Fashionpedia zips
are unpacked without assuming the folder name inside: the script looks for
the first image the annotation file names.

Package versions in `install.sh` follow `environment.md` (transformers
5.12.1, ms-swift 4.6.0, trl 0.29.1, datasets 4.8.4, peft below 0.21) on
top of whatever torch Kaggle ships. If pip cannot resolve them, the pins
are variables at the top of that script. `pip check` runs at the end and
usually complains about Kaggle's own packages; that is noise unless an
import fails.

The ms-swift flags I could not confirm from the documentation page: that
`--val_dataset path#N` samples the validation file the way `--dataset`
does (the sampling syntax is documented for `--dataset`), and that
`--torch_dtype float16` turns on fp16 training by itself. If the first
smoke log shows the whole val file being evaluated or a dtype complaint,
those two lines in `run_lora.sh` are where to look.

bitsandbytes 4-bit on the P100 (compute capability 6.0) is unverified;
pick T4 x2, which also gives Ollama the second card.

The notebooks assume Kaggle keeps a `.tar` or `.tar.gz` uploaded to a
dataset as a file. If it unpacks archives on its side, `kaggle_ds.sh pull`
copies or links the unpacked tree instead; both paths were tested.

## What I checked online on 26 November and what I could not

Checked: Kaggle's own documentation pages are rendered by script and could
not be read, so the session and quota figures come from secondary sources
that agree with each other: 30 GPU hours a week, sessions of up to 12
hours (one older course page says 9 for interactive GPU sessions), T4 x2
and P100 with 15 to 16 GB each, 32 GB RAM, about 20 GB under
`/kaggle/working`, phone verification for GPU and internet. Ollama
installs and runs in a Kaggle notebook with `curl | sh` and `ollama serve`
in the background (a February 2025 write-up on a T4 x2 notebook); its
OpenAI-compatible endpoint supports base64 images, `response_format`,
`temperature` and `max_tokens`, which is what `client.py` sends; its FAQ
confirms `OLLAMA_MODELS`, `OLLAMA_HOST`, `OLLAMA_NUM_PARALLEL`,
`OLLAMA_MAX_LOADED_MODELS` and `OLLAMA_KEEP_ALIVE`, and that a model that
fits one GPU is loaded on one GPU. The Ollama library lists `gemma3:4b` at
3.4 GB and `gemma3:12b` at 8.2 GB, both with image input, and names the
Gemma terms without any gate on pulling. On Hugging Face
`google/gemma-3-12b-it` is gated with manual approval, which is why the
teacher goes through Ollama; `Qwen/Qwen2.5-VL-3B-Instruct` is not gated
(3.75B parameters, `Qwen2_5_VLForConditionalGeneration`);
`mvasil/polyvore-outfits` is gated with automatic approval, last changed
January 2026, and has `polyvore_item_metadata.json`,
`polyvore_outfit_titles.json`, the original `disjoint/` and `nondisjoint/`
split files and `data/{disjoint,nondisjoint}/{train,validation,test}.parquet`
(the disjoint shards are 0.68, 0.14 and 0.66 GB). The ms-swift
command-line page (4.7.0.dev0) documents `--tuner_type`, `--add_version`,
`--resume_from_checkpoint` (model, optimizer, seed and data position),
`--max_steps`, `--save_steps`, `--save_total_limit`, `--save_only_model`
(false by default, so the optimizer is saved), the `path#N` sampling
syntax for `--dataset`, `--quant_method bnb`, `--quant_bits`,
`--bnb_4bit_compute_dtype`, `--bnb_4bit_quant_type` (nf4 default),
`--bnb_4bit_use_double_quant`, `--use_hf`, `--truncation_strategy`
(delete by default), `MAX_PIXELS` (default 16384 x 28 x 28) and
`ROOT_IMAGE_DIR` for relative image paths. The transformers Qwen2.5-VL
page gives `AutoProcessor` plus the model class with `device_map="auto"`
and the chat-template path `predict.py` uses; `qwen_vl_utils` 0.0.14
(September 2025) reads `min_pixels` and `max_pixels` per image element in
`fetch_image`, which is how the per-image cap is applied. The Kaggle API
documentation on GitHub gives `kaggle datasets create -p`, `kaggle datasets
version -p -m`, `kaggle datasets download --unzip`, and the legacy
`~/.kaggle/kaggle.json` as a supported way to authenticate.

Could not check: the Kaggle dataset size limits (one announcement says the
private quota was doubled, without the number); whether Kaggle unpacks tar
archives in datasets; the exact scratch disk size; whether `%%bash`-style
cells stream output live (the scripts also write to
`/kaggle/working/logs/`, which the saved version keeps); that `gemma3:12b`
at 4-bit plus an 8k context fits a 15 GB T4 with two requests in flight
(if it does not, `OLLAMA_NUM_PARALLEL=1`); and every timing above.
