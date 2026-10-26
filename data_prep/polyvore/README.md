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

`to_jsonl.py` reads the original layout: `datasets/raw/polyvore_outfits/`
with `disjoint/`, `nondisjoint/`, and when they exist
`polyvore_item_metadata.json` and `images/<item_id>.jpg`. The split files
we have right now come from the ungated mirror in the refactored layout
(next section), so the first step is to rewrite them:

```bash
python data_prep/polyvore/refactored_to_original.py \
    --src datasets/raw/polyvore_splits --out datasets/raw/polyvore_outfits
python data_prep/polyvore/to_jsonl.py \
    --data-root datasets/raw/polyvore_outfits --split-type disjoint \
    --out datasets/processed/compat/disjoint --seed 0
python data_prep/polyvore/to_jsonl.py \
    --data-root datasets/raw/polyvore_outfits --split-type nondisjoint \
    --out datasets/processed/compat/nondisjoint --seed 0
python data_prep/validate_jsonl.py --root datasets/processed --task-field \
    --no-image-check datasets/processed/compat/*/*.jsonl
```

The evaluation notes say the disjoint test split gives the headline numbers
and the nondisjoint one is the secondary table, with the nondisjoint train
split as training data, so both get built.

Image paths in the rows are `polyvore_outfits/images/<item_id>.jpg`, relative
to `datasets/processed` like every other converter's output, never absolute.
So the images have to end up at `datasets/processed/polyvore_outfits/images/`;
once `parquet_to_images.py` has written them under `datasets/raw`, a symlink
`datasets/processed/polyvore_outfits -> ../raw/polyvore_outfits` does it
without rewriting anything, and the validator can then run without
`--no-image-check`. `--image-root-name` changes the prefix if the folder is
called something else.

When `polyvore_item_metadata.json` is missing the script says so and runs
without titles: the prompt is the images and the question only, and every
row gets `meta.titles_available: false` with `titles` and `categories` set
to null. Nothing is skipped for lack of metadata in that mode. With the
file present the behaviour is as before, and the fixture output is unchanged.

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
to 19 items and most have more than four, so the default drops most of the
data; the numbers are in the counts section below. `--seed` (default 0)
fixes the rating draw and the candidate shuffle. `--no-titles` leaves the
titles out of the prompt for an images-only run, which is the cheap way to
check whether the model is reading or looking.

## The refactored mirror as input

The ungated Hugging Face copy `owj0421/polyvore-outfits` has the same
outfits, questions and labels as the official release, but in one folder per
split type and task: `{disjoint,nondisjoint}_{default,compatibility,fill_in_the_blank}/{train,valid,test}.json`.
`default` is the outfit list in the original shape (`set_id`, `items` with
`item_id` and `index`, 1-based and contiguous). A compatibility row is
`{"example_id", "items": [refs], "label": "1"}` with the label as a string,
and a fill-in-the-blank row is `{"example_id", "items", "blank_index",
"candidates", "label"}` where `label` is the integer position of the correct
candidate. No metadata and no images. `refactored_to_original.py` rewrites
all of it into the original layout so `to_jsonl.py` keeps one input format.

Two things I found while doing that. Every negative compatibility row in the
mirror starts with an empty string (`["", "219667463_4", ...]`), on all
103,446 negatives and never on a positive; it looks like the original text
file has two spaces after a `0` label and the mirror split on one space. The
converter drops empty tokens and prints how many, and after that every
reference in every file resolves against its split's outfit list. And the
FITB `label` agrees with the rule the authors' loader uses (the correct
answer is the one whose set id is the question's set id) on all 103,446
questions, with exactly one such candidate each time; the converter checks
this on every row and prints the ones that fail. `blank_index` is 0-based
and `blank_index + 1` is the outfit index of the correct candidate on every
row, so the converter writes it as `blank_position` in that 1-based form,
which is also what the fixture uses. I could not compare against an original
`fill_in_blank_*.json`, so whether the official file's `blank_position` has
the same base is still unconfirmed; nothing reads it.

The mirror's `example_id` numbers map onto the output: compatibility
`..._000123` is `meta.line` 124 and FITB `..._000123` is `meta.index` 123.
In the nondisjoint FITB files the correct candidate is always first in the
file (`label` 0 on all 68,306 rows) while in the disjoint files it is spread
evenly over the four positions. `to_jsonl.py` shuffles with the seed either
way and the answer letters come out balanced.

One row is odd in the data itself: line 20,112 of
`disjoint/compatibility_test.txt` is `0 223229260_1 223229260_2`, a negative
that is the complete outfit 223229260, which also appears as a positive on
line 4,967. The random replacement must have drawn the same two items. It
goes through unchanged with `meta.set_id` set and label 0.

## Counts on the real data

Run on 26 October 2026 with the commands above (seed 0, no image check, no
metadata). Outfit counts match the paper and the inventory exactly: disjoint
16,995 / 3,000 / 15,145 and nondisjoint 53,306 / 5,000 / 10,000. Each outfit
gives one positive compatibility line, one negative and one FITB question.
Unique item ids are 152,785 for disjoint and 251,008 for nondisjoint, again
the paper's numbers, and every disjoint item is also a nondisjoint item, so
251,008 images cover both. The "disjoint" split is not quite disjoint in
items: 3,781 items are shared between its train and valid outfits, 84
between train and test, 34 between valid and test.

With the default cap of four items:

| file | questions | written | skipped (too many items) |
|---|---|---|---|
| disjoint compat_train | 33,990 | 12,732 | 21,258 |
| disjoint compat_valid | 6,000 | 2,180 | 3,820 |
| disjoint compat_test | 30,290 | 13,112 | 17,178 |
| disjoint fitb_train | 16,995 | 6,366 | 10,629 |
| disjoint fitb_valid | 3,000 | 1,090 | 1,910 |
| disjoint fitb_test | 15,145 | 6,556 | 8,589 |
| nondisjoint compat_train | 106,612 | 32,906 | 73,706 |
| nondisjoint compat_valid | 10,000 | 3,100 | 6,900 |
| nondisjoint compat_test | 20,000 | 6,254 | 13,746 |
| nondisjoint fitb_train | 53,306 | 16,453 | 36,853 |
| nondisjoint fitb_valid | 5,000 | 1,550 | 3,450 |
| nondisjoint fitb_test | 10,000 | 3,127 | 6,873 |

All 105,426 rows pass the validator. The written compat rows stay balanced
(the negatives have the same size distribution as the positives, so the cap
removes equal numbers of each) and the ratings and answer letters are
spread evenly.

The cap is the problem. The median outfit has five items; 57 to 69 percent
of outfits have more than four, so the default keeps 31 to 43 percent of the
questions, and the ones it keeps are the small outfits, which is a biased
sample of the benchmark. Raising it buys a lot quickly:

| cap | outfits over the cap (disjoint / nondisjoint train) | compat and FITB kept | images per prompt at most (compat / FITB) | distinct items used, all splits (disjoint / nondisjoint) |
|---|---|---|---|---|
| 4 | 62.5% / 69.1% | 37.5% / 30.9% | 4 / 7 | 90,584 / 130,369 |
| 5 | 34.0% / 42.4% | 66.0% / 57.6% | 5 / 8 | 130,497 / 202,104 |
| 6 | 15.1% / 21.2% | 84.9% / 78.8% | 6 / 9 | 146,677 / 236,661 |
| 7 | 5.8% / 9.0% | 94.2% / 91.0% | 7 / 10 | 151,459 / 247,587 |
| 8 | 2.1% / 3.4% | 97.9% / 96.6% | 8 / 11 | 152,547 / 250,329 |
| none | 0 | 100% | 16 / 22 | 152,785 / 251,008 |

I think the cap should go to at least 6, probably 8, once we know how many
image tokens a prompt can afford: at 8 a FITB prompt has up to 11 images,
which at a few hundred tokens each is still well under the context length,
and it keeps 97 percent of the test set so the headline numbers are
comparable to the published ones. I have left the default at 4 for now so
the fixture and the files in `datasets/processed/compat/` match this README;
the decision belongs with the training setup.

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
from where I was working, so the script is untested against the real files and the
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
