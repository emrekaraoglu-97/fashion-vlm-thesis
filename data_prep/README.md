# data_prep

Scripts that turn the raw datasets in `datasets/raw/` into training and
evaluation JSONL under `datasets/processed/`. One script per source
dataset, plus `validate_jsonl.py`, which every output has to pass before it
goes anywhere near a GPU. Each converter sits in its own folder with a
README, a note on the input formats and a small fixture it is tested on.

`polyvore/` builds the compatibility and fill-in-the-blank rows from Polyvore
Outfits. `fashionpedia/` builds the closed-form VQA rows (attribute, yes/no
with hard negatives, comparative) from Fashionpedia's human labels.
`sizefit/` generates the size and fit rows from hand-written charts and a
lookup rule; it needs no download. `advice/` samples the styling-advice
scenarios the teacher will turn into dialogues. `teacher/` holds the prompts
for every step that needs a model to write text. The style and occasion task
has no converter of its own; `fashionpedia/make_teacher_inputs.py` picks the
full-outfit images and the teacher labels them against the taxonomy in
`task_specs.md`, with Street Fashion Style tags as a check. `package.py`
assembles the per-task files into the one training file, see the last
section.

## The record format

One JSON object per line, no wrapping array. This is the flat ms-swift /
LLaMA-Factory style from guideline section 2; the same file also trains
with the plain transformers route after a small conversion. An image row:

```json
{"messages": [
   {"role": "system", "content": "You are a fashion product analyst."},
   {"role": "user", "content": "<image>Identify the category, fabric, pattern, and primary color of this garment."},
   {"role": "assistant", "content": "Category: midi wrap dress. Fabric: crepe. Pattern: solid. Color: burgundy."}
 ],
 "images": ["images/dress_00231.jpg"],
 "task": "vqa"}
```

A text-only row is the same with no `images` key and no `<image>` tag. A
two-image row has `<image><image>` in the user turn and two paths. The
rules the validator enforces:

- `messages` is a non-empty list of `{"role", "content"}` with string content; roles are only `system`, `user`, `assistant`; a system turn can only be the first turn; the last turn is an assistant turn.
- The number of `<image>` tags across the user turns equals `len(images)`. Tags in assistant turns are an error.
- Image paths are relative to one dataset root (the folder passed as `--root`), stay inside it, and point at files that exist. Absolute paths are rejected because they break the moment the data moves to the training machine.
- No empty or whitespace-only content.
- `task`, if present and `--task-field` is given, is one of `vqa`, `compat`, `style`, `advice`, `sizefit`, the names fixed in `task_specs.md`. The set lives at the top of the script.

The `task` key, and the `source` key that `task_specs.md` asks for, are
ours; the frameworks ignore extra top-level keys. `task` is there so one
mixed file can be split or weighted per task later and so eval can group
results; `source` is there so a license can be traced at packaging time.

## Running the validator

```bash
python data_prep/validate_jsonl.py --root datasets/processed --task-field \
    datasets/processed/train.jsonl datasets/processed/val.jsonl
```

It prints one line per file (`train.jsonl: 4,810 good, 2 bad`), a total if
there was more than one file, and the first ten problems with
`file:line:` prefixes (`--show 50` for more). Exit code is 1 if anything
failed, so it can guard a training script:

```bash
python data_prep/validate_jsonl.py --root datasets/processed datasets/processed/train.jsonl && swift sft ...
```

Standard library only, so it runs anywhere without the training
environment.

## Packaging the training files

`package.py` turns the per-task files into the two files the trainer reads.
Which files, how many rows and in what proportion is the `CONFIG` at the
top of the script; `--config mix.json` replaces it with a JSON of the same
shape, which is how a second mix gets run without editing the first one.

```bash
python data_prep/package.py
python data_prep/validate_jsonl.py --root datasets/processed \
    datasets/processed/final/train.jsonl datasets/processed/final/val.jsonl
```

Each entry in the config is one part of the mix: the task name, the train
and val sources, the test files, a row cap for train (`cap`) and for val
(`val_cap`), a repeat factor (`weight`) and an optional `exclude` on `meta`
(`{"confidence": "low"}` drops every row whose `meta.confidence` is low; a
list of values works too). A source is a path or a list of alternatives,
and the first alternative that exists wins. That is how compat moves from
the rating-only rows to `compat_train_explained.jsonl` the day the teacher
has written it, and sizefit to the paraphrased file, without anyone
touching the config. Paths are relative to `root`, the same folder the
image paths are relative to. An entry with cap 0 reads nothing, but its
test files still count for the leak check and the manifest.

The output goes to `datasets/processed/final/`. `train.jsonl` and
`val.jsonl` carry `messages` and `images` only, nothing else, and a
text-only row has no `images` key. `train.meta.jsonl` and `val.meta.jsonl`
have one line per data line in the same order, with the task, the entry
name, the row's `source` (the dataset the images or labels came from, for
the license check at the end), the origin file and line number, and the
row's `meta`, so any training row can be traced back to the converter that
wrote it and the teacher reply behind it. `stats.json` records the config,
the counts at every step per entry and split, the task mix, and the image
counts. `test_manifest.json` lists every test file that exists with its
row count, image count and sha256, and names the ones that were listed but
are not there yet, so the results tables can say exactly which files they
were computed on.

Per entry the rows go through, in this order: the exclude rule, the leak
check, dedupe on (images, user turns), a seeded shuffle, the cap, and the
repeat. Then val rows that are also in train are dropped, and train and val
are each shuffled across entries so the tasks are mixed rather than
blocked. The leak check collects every image path in every test file and
refuses to write anything if a train or val row uses one of them, printing
the count per entry; `--drop-leaks` drops those rows instead and records
the counts in `stats.json`. Expect some from Polyvore: the standard
disjoint split shares 84 items between its train and test outfits (see
`polyvore/README.md`), and I would rather drop the few hundred rows that
touch them than move away from the published split. Images shared between
train and val are only counted and printed, because the same split shares
3,781 items there and val is not what the numbers are reported on.

The first mix, as `CONFIG` stands: compat 12,000 rows from the disjoint
split (rating only until the explanations exist), fill-in-the-blank 6,000,
closed VQA 20,000, size and fit 3,000, and open VQA, style and advice at 0
until the teacher has run; val caps 500, 300, 1,000 and 300. The three
teacher entries point at `vqa_open/`, `style/` and `advice/dialogues_{train,val}.jsonl`,
which is where the teacher runs should write (`teacher/README.md` has the
commands), and style excludes low-confidence labels as `prompts.md` says.
All weights are 1; the point of the field is a later mix, not this one.

Since `compat_train.jsonl` and `vqa/train.jsonl` are on the other machine,
the script was tested here with a temporary config that uses the valid
files as training sources, the same file as val for compat and FITB, a
weight of 2 and an exclude rule on sizefit, and a missing alternative in
front of a real one. It refused on 316 leaked rows (89 compat and 69 FITB
rows in each of train and val, the shared items above), wrote 10,000 train
and 1,794 val rows with `--drop-leaks`, dropped 285 val rows that were also
in train, and both files passed the validator. The sidecar lines were
checked against the source files line by line on a sample.
