# Polyvore Outfits to JSONL

`to_jsonl.py` reads the Polyvore Outfits release (Vasileva et al., ECCV 2018)
and writes the training and evaluation rows for the outfit compatibility task
(`compat` in `task_specs.md`, section 2). It produces two kinds of file per
split:

`compat_{train,valid,test}.jsonl` holds one row per line of
`compatibility_<split>.txt`. The user turn shows one image per item with the
item's title next to it and asks "Rate how well these items work together as
an outfit from 1 to 5." The assistant turn is the number only. The
explanation sentence the spec asks for is not here yet, see below.

`fitb_{train,valid,test}.jsonl` holds one row per question of
`fill_in_blank_<split>.json`. The user turn shows the partial outfit, then
four candidates labelled A to D, and asks which one completes the outfit. The
assistant turn is the letter.

The input formats, and what I could and could not confirm about them, are in
`FORMAT.md`.

## Running it

After the download in `datasets/inventory/download_notes.md`, the folder
`datasets/raw/polyvore_outfits/` should contain `polyvore_item_metadata.json`,
`disjoint/`, `nondisjoint/` and, once `parquet_to_images.py` has run,
`images/<item_id>.jpg`. Then:

```bash
python data_prep/polyvore/to_jsonl.py \
    --data-root datasets/raw/polyvore_outfits --split-type disjoint \
    --out datasets/processed/polyvore_disjoint --check-images
python data_prep/polyvore/to_jsonl.py \
    --data-root datasets/raw/polyvore_outfits --split-type nondisjoint \
    --out datasets/processed/polyvore_nondisjoint --check-images
```

The evaluation notes say the disjoint test split gives the headline numbers
and the nondisjoint one is the secondary table, with the nondisjoint train
split as training data, so both get built.

Image paths in the rows are `polyvore_outfits/images/<item_id>.jpg`, relative
to the parent of the data root, never absolute. That means the validator and
the trainer get `datasets/raw` as their root:

```bash
python data_prep/validate_jsonl.py --root datasets/raw --task-field \
    datasets/processed/polyvore_disjoint/*.jsonl
```

If one root for all processed data is wanted later, a symlink
`datasets/processed/polyvore_outfits -> ../raw/polyvore_outfits` does it
without rewriting anything. `--image-root-name` changes the prefix if the
folder is called something else.

The script never opens an image. With `--check-images` it checks that each
jpg exists and skips the question otherwise; without the flag it trusts the
split files, which is faster but the validator will then catch the holes
(GitHub issue #39 says the release has fewer images than the paper claims).
At the end it prints, per output file, how many rows it wrote and how many
questions it skipped and why.

Other options: `--max-items-per-outfit` (default 4) drops compatibility
questions with more items than that and fill-in-the-blank questions whose
shown items plus the blank exceed it, so by default a FITB prompt has at most
three shown items and four candidates, seven images. The real outfits go up
to 19 items; the printed skip count says how much the limit costs. `--seed`
(default 0) fixes the rating draw and the candidate shuffle. `--no-titles`
leaves the titles out of the prompt for an images-only run, which is the
cheap way to check whether the model is reading or looking.

## Label to rating

Polyvore gives a binary label: 1 for a real outfit, 0 for an assembly of
random items of the same categories. The spec says compatible outfits get 4
or 5 and incompatible ones 1 or 2, with 3 reserved for hard negatives. The
script draws one of the two numbers at random (seeded) for each row so the
model does not learn that "compatible" is spelled "5". The original label
stays in `meta.label` and the drawn number in `meta.rating`, so AUC at
evaluation time is computed from the label, not the rating.

This is an arbitrary choice and the teacher step may want to revisit it: if
the teacher judges an outfit clearly better than another, the rating could
follow the teacher within the pair instead of a coin flip. I have not done
that because it would put teacher judgement into the test split.

## What is in a row

A compatibility row:

```json
{"messages": [
   {"role": "user", "content": "These items are proposed as one outfit.\nItem 1: <image> Black silk blouse\nItem 2: <image> Pleated midi skirt\nItem 3: <image> pearl drop necklace\n\nRate how well these items work together as an outfit from 1 to 5."},
   {"role": "assistant", "content": "5"}],
 "images": ["polyvore_outfits/images/9000005.jpg", "polyvore_outfits/images/9000006.jpg", "polyvore_outfits/images/9000007.jpg"],
 "task": "compat",
 "source": "polyvore_outfits_nondisjoint",
 "meta": {"variant": "rating", "needs_explanation": true, "label": 1, "rating": 5,
          "set_id": "101", "item_refs": ["101_1", "101_2", "101_3"],
          "item_ids": ["9000005", "9000006", "9000007"],
          "titles": ["Black silk blouse", "Pleated midi skirt", "pearl drop necklace"],
          "categories": ["tops", "bottoms", "jewellery"], "split": "train", "line": 2}}
```

`set_id` is null for negatives, because their items come from several
outfits; `item_refs` keeps the raw `set_id_index` tokens from the text file
so any row can be traced back. Titles come from the metadata `title` field,
falling back to `url_name` with the hyphens turned into spaces, the way the
authors' own loader falls back. The titles are in the prompt because they
help the model and because the groundedness check in the evaluation protocol
compares the explanation against them. Descriptions are not copied into the
rows; the teacher step can look them up by item id.

A fill-in-the-blank row has `variant: "fitb"` and carries
`question_item_ids`, `candidates` (letter, item id, title, category and the
candidate's position in the original file, in the order shown),
`answer_item_id`, `answer_letter`, `file_order` and `seed`. The candidates
are shuffled with the seed, so running twice with different seeds and
comparing answers per `meta.index` gives the position-sensitivity number the
evaluation notes ask for. `blank_position` is copied through when the file
has it. Both variants use `task: "compat"`, since the task set in
`validate_jsonl.py` is fixed; `meta.variant` tells them apart.

No system turn is written. One can be added at training time if all tasks
share one.

## What the teacher step adds

Every compatibility row has `meta.needs_explanation: true`. A later script
will send the images, titles and the label to a teacher model and ask for
one or two sentences that explain the rating and name at least one concrete
property (colour, silhouette, formality, texture, proportion), as the spec
says. The assistant turn then becomes the rating followed by that sentence,
and the flag is set to false. The teacher sees the label so that it explains
rather than judges. Fill-in-the-blank rows stay as a letter.

Until that runs, the compat files train a model that only outputs a number,
which is fine for a first smoke test of the pipeline but not for the thesis
model.

## Images from the Hugging Face parquet shards

The official copy on Hugging Face (`mvasil/polyvore-outfits`) is gated with
automatic approval, and it has no image folder: the images are inside
`data/{disjoint,nondisjoint}/{train,validation,test}.parquet`.
`parquet_to_images.py` writes `images/<item_id>.jpg` out of those shards. It
needs pyarrow, which is not installed here, and Hugging Face is not reachable
from the sandbox, so the script is untested against the real files and the
column names in it are guesses. The intended order is

```bash
python data_prep/polyvore/parquet_to_images.py --inspect \
    datasets/raw/polyvore_outfits/data/nondisjoint/train.parquet
python data_prep/polyvore/parquet_to_images.py \
    --out datasets/raw/polyvore_outfits/images \
    datasets/raw/polyvore_outfits/data/*/*.parquet
```

`--inspect` prints the schema and the first row with bytes abbreviated; if
the id or image column is not one of the guessed names, pass `--id-column`
and `--image-column`, and if a row is an outfit holding a list of items, pass
`--items-column` as well. It skips files that already exist, so the
nondisjoint shards, where an item can appear several times, do not rewrite
anything, and a second run resumes. Non-JPEG bytes are re-encoded with PIL
rather than written under a `.jpg` name. After it runs, count the files
against the paper (251,008 nondisjoint items, 152,785 disjoint) and expect
fewer.

The licence on the card is CC BY 4.0 in one place and academic-only in the
access box; the write-up should quote the stricter one.

## Fixture

`fixture/polyvore_outfits/` is a tiny copy of the layout in the formats of
`FORMAT.md`: ten items in the metadata with 16 by 16 placeholder JPEGs made
with PIL, three train outfits, and two small valid and two small test
outfits that reuse the same items (allowed in the nondisjoint split, which is
why the fixture uses that folder name). The questions are arranged so that
every skip reason fires exactly once in train: item `9000010` has metadata
but no jpg, outfit 100 references `9000011`, which is in no metadata, one
compatibility line has five items, one FITB question has four shown items,
and one line references an outfit that is not in `train.json`.

```bash
python data_prep/polyvore/to_jsonl.py \
    --data-root data_prep/polyvore/fixture/polyvore_outfits \
    --split-type nondisjoint --out data_prep/polyvore/fixture/expected --check-images
python data_prep/validate_jsonl.py --root data_prep/polyvore/fixture --task-field \
    data_prep/polyvore/fixture/expected/*.jsonl
```

`fixture/expected/` is the output of exactly that command with seed 0, so a
change to the script shows up as a diff.
