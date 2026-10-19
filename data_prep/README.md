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
has no converter yet; its labels come from the teacher against the taxonomy
in `task_specs.md`, with Street Fashion Style tags as a check.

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
