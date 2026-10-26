# Polyvore Outfits file formats

Checked on 19 October 2026 against the authors' loader,
`polyvore_outfits.py` and `main.py` in `github.com/mvasil/fashion-compatibility`
(fetched from raw.githubusercontent.com; the GitHub web pages and Hugging Face
were blocked on the network I used). I do not have the data files themselves, so
every "looks like" example below is reconstructed from what the loader reads,
not copied from a real file. Where the loader does not fix something, the
section says so and `to_jsonl.py` is written to not depend on it.

## Layout the loader expects

`main.py` reads `<datadir>/polyvore_outfits/polyvore_item_metadata.json`, and
the dataset class reads `<datadir>/polyvore_outfits/<split_type>/<split>.json`
with `split_type` in `disjoint`, `nondisjoint` and `split` in `train`,
`valid`, `test`. Images are `<datadir>/polyvore_outfits/images/<item_id>.jpg`
(`'%s.jpg' % image_id`). The HF repo listed in `datasets/inventory/download_notes.md`
has the same `disjoint/` and `nondisjoint/` folders with the same file names,
plus `data/<split_type>/{train,validation,test}.parquet`, which the original
code never touches.

So the layout `to_jsonl.py` works on is

```
polyvore_outfits/
  polyvore_item_metadata.json
  images/<item_id>.jpg
  disjoint/      train.json valid.json test.json
                 compatibility_{train,valid,test}.txt
                 fill_in_blank_{train,valid,test}.json
                 typespaces.p
  nondisjoint/   same files
```

## `<split>.json` (outfits)

A JSON list of outfits. The loader uses exactly three keys:

```python
for outfit in outfit_data:
    outfit_id = outfit['set_id']
    for item in outfit['items']:
        im = item['item_id']
        category = meta_data[im]['semantic_category']
        id2im['%s_%i' % (outfit_id, item['index'])] = im
```

So an outfit looks like

```json
{"set_id": "123456789", "items": [{"item_id": "190414037", "index": 1}, {"item_id": "187621123", "index": 2}]}
```

`item_id` must be a string, because it is used directly as a key into the
metadata JSON (JSON keys are always strings). `index` must be an integer
(`%i`). `set_id` can be a string or a number as far as `%s` is concerned; it
is compared later as the string before the underscore, so the script
stringifies it. Whether `index` starts at 0 or 1 is not fixed anywhere in the
code; the script never assumes a base, it only joins `set_id` and `index`
with an underscore the way the loader does. Any other keys in an outfit or
item are ignored.

## `polyvore_item_metadata.json`

A JSON object keyed by item id. The loader reads three fields:

```python
category = meta_data[im]['semantic_category']
desc = meta_data[im]['title']
if not desc:
    desc = meta_data[im]['url_name']
```

So an entry looks at least like

```json
"190414037": {"title": "Striped cotton t-shirt", "url_name": "striped-cotton-t-shirt", "semantic_category": "tops"}
```

`title` can be empty, in which case the authors fall back to `url_name`, and
the script does the same. The real file very likely has more fields
(descriptions, category ids, related items) but the loader does not read
them and I could not open the file, so the script does not depend on any.
The set of `semantic_category` values is not listed in the code either; it
is only used as a dictionary key, so the script copies the string through
without interpreting it.

## `compatibility_<split>.txt`

One question per line, whitespace separated. First token is the label, the
rest are item references of the form `<set_id>_<index>`:

```python
data = line.strip().split()
compat_question, _, _ = parse_iminfo(data[1:], im2index, id2im)
compatibility_questions.append((compat_question, int(data[0])))
```

and in `test_compatibility` the labels go into `roc_auc_score(labels, 1 - scores)`
where `scores` are distances, so label `1` is compatible (a real outfit) and
`0` is not. A line looks like

```
1 123456789_1 123456789_2 123456789_3 123456789_4
0 123456789_1 234567890_2 345678901_3 456789012_1
```

Positive lines reference one `set_id`; negative lines are assembled from
several outfits (the paper replaces each item with a random item of the same
category). The references are resolved through the `id2im` map built from
`<split>.json` of the same split, so a reference to an outfit that is not in
that split's JSON would be a `KeyError` in the original code. The number of
items per line is whatever the outfit had (the paper says up to 19), which is
why `to_jsonl.py` has `--max-items-per-outfit`.

## `fill_in_blank_<split>.json`

A JSON list of questions. The loader reads two keys:

```python
for item in data:
    question = item['question']
    q_index, _, gt = parse_iminfo(question, im2index, id2im)
    answer = item['answers']
    a_index, is_correct, _ = parse_iminfo(answer, im2index, id2im, gt)
```

`parse_iminfo` takes the `set_id` of the first question reference as the
ground truth outfit, and marks an answer correct when its own `set_id` prefix
equals that outfit:

```python
set_id = im_id.split('_')[0]
if gt is None:
    gt = set_id
is_correct[index] = set_id == gt
```

So a question looks like

```json
{"question": ["123456789_1", "123456789_2", "123456789_3"],
 "answers": ["123456789_4", "234567890_2", "345678901_1", "456789012_3"]}
```

with the correct answer being the one whose prefix matches the question's
outfit. Nothing in the code says the correct answer is first, so the script
finds it by prefix and refuses the question if there is not exactly one. I
have seen a `blank_position` key described for these files elsewhere but
cannot confirm it from the repo; the script copies it into `meta` when
present and does not need it. The code does not assert four answers, but the
paper and every later use of the benchmark have four, and the A to D prompt
assumes it, so the script skips and counts questions with a different number.

Added 26 October: the ungated mirror (see the README) carries a 0-based
`blank_index` that on every one of its 103,446 questions equals the correct
candidate's outfit index minus one, and the prefix rule above picks exactly
one candidate on every question, so the reconstruction holds on real data.
Every question there has four answers.

## Files the script does not use

`typespaces.p` is a pickle of `(category, category)` pairs used to pick an
embedding space (`load_typespaces`). `train_hglmm_pca6000.txt` holds text
features for training the original model; the inventory does not list it in
the HF repo. `polyvore_outfit_titles.json` and `categories.csv` are in the HF
listing but are not read anywhere in the repo, so I do not know their
format. None of them matter for building the JSONL.

## What I could not determine

The parquet shards under `data/` in the HF repo. The card says "Formats:
parquet", "Total file size: 4.3 GB", modalities text and image, 261,058
items, and nothing about columns or whether a row is an item or an outfit.
GitHub issue #39 reports roughly 260k images against the paper's 365k, which
matches the card's item count, so the parquet files probably hold one row
per item with the image bytes, but that is a guess. `parquet_to_images.py`
has an `--inspect` mode to print the schema before anything is written, and
the column names are arguments.
