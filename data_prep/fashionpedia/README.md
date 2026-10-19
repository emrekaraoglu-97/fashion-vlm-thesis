# Fashionpedia to VQA

`to_vqa.py` turns the Fashionpedia `instances_attributes_*.json` files into
the closed-form part of the VQA training and test data. Every answer is a
human label from the annotation file, so nothing in here depends on a
teacher model. `FORMAT.md` records what I could confirm about the file
format and the ontology without having the real file yet.

## What comes out

JSONL in the repo's record format (see `data_prep/README.md`): a user turn
with one `<image>` tag and the question, an assistant turn with the answer,
`task: "vqa"`, `source: "fashionpedia"`, and a `meta` object with the image
id, question type, question group, the raw attribute supercategory, the
category, the annotation ids, the correct attribute ids and names, and for
negatives the distractor id and name. The `answer` field in `meta` is the
bare label, so exact-match scoring does not have to parse the sentence.

```json
{"messages": [{"role": "user", "content": "<image>What is the neckline of the dress?"},
              {"role": "assistant", "content": "V-neck."}],
 "images": ["fashionpedia/train/000000009813.jpg"],
 "task": "vqa", "source": "fashionpedia",
 "meta": {"image_id": 9813, "question_type": "closed", "group": "neckline",
          "supercategory": "neckline type", "category": "dress", "category_id": 10,
          "annotation_ids": [18], "part_annotation_ids": [21],
          "attribute_ids": [177], "attribute_names": ["v-neck"], "answer": "v-neck"}}
```

Image paths are `<image-root-name>/<file_name>`, relative to the dataset
root, so the validator and the training machine both resolve them from
`datasets/processed/`.

## Question types

Three of the five types from `task_specs.md` can be built from labels alone.

Closed attribute questions ask for one attribute group of one garment and
answer with the label: "What is the neckline of the dress?" "V-neck." Each
group has three phrasings chosen at random. When a garment carries more than
one label in a group (silhouette often does) the answer lists them all, so
scoring should compare sets, not strings.

Yes/no questions come in matched positive and negative halves. Positives ask
about a label the garment has and answer "Yes, the dress has a v-neck."
Negatives ask about a label from the same group that the garment does not
have and answer with the true label, "No, the dress has a crew neck." The
distractor is sampled with weights from the whole annotation set: how often
that attribute appears on this category, plus how often it co-occurs with
the labels this garment actually has. This is POPE's popular and adversarial
sampling from the evaluation notes, moved from objects to attributes, so
that the negatives are plausible rather than "does the hat have a v-neck".
Negatives are only drawn for groups the garment has at least one label in;
a missing group might just be unlabelled, and I do not want to teach "no"
for things that are there.

Comparatives take two garments of different categories in the same image
and ask which is longer. The ontology orders hem lengths (hip, micro, mini,
above-the-knee, knee, below the knee, midi, maxi, floor) and sleeve lengths
(sleeveless, short, elbow, three quarter, wrist), so the ordering is clear.
I only ask when the two labels are at least two steps apart, so maxi versus
floor is never asked. "Which is longer" is used only when both garments hang
from the same point (two shoulder garments, or two waist garments); for a
jacket against a skirt the question is "which comes down lower", because the
jacket is physically longer and the skirt's hem is lower, and both answers
are defensible. The answer names the garment and gives both lengths.

The mix is kept at the `task_specs.md` ratio among these three: 30 closed to
20 yes/no to 15 comparative, so 46/31/23 of what this script produces, with
yes/no split evenly between positive and negative. The picker takes up to
`--per-image` questions per image, choosing whichever type is furthest below
its target share. Comparatives need two labelled garments with lengths far
apart, so they will come in under target on the real data; the printed
distribution says by how much. Open and why questions (20 and 15 in the
spec) are not generated here.

## What is a garment

Fashionpedia annotates garment parts (sleeve, neckline, collar, lapel,
pocket) as separate masks, and most of the neckline and sleeve-type labels
live on those parts rather than on the garment. The script attaches a part
to a garment when the garment's box contains the part's box (centre inside
and at least 80% overlap) and the garment is of a kind that can have that
part. If exactly one garment qualifies, the part's labels become that
garment's: neckline type, sleeve length, and the part nicknames as sleeve,
collar, lapel or pocket type. If several garments qualify, which happens
whenever a jacket is open over a dress, the part is not attached. For a
neckline or collar, if it is the only one in the image, the question is
asked about "the outfit" instead, since there is only one neckline to see.

When an image has several garments of the same category, a question about
"the dress" is ambiguous. If all instances carry the same labels in a group
the question is asked in the plural ("What material are the shoes made of?")
and `meta.annotation_ids` lists all of them. Otherwise the group is skipped
for that image. Comparatives never use a category that appears twice.

The one `length` supercategory holds both hem lengths and sleeve lengths,
and a dress carries both. The script splits them by name into two groups,
so "what is the length of the dress" never gets "knee length and
wrist-length" as an answer.

Attribute names are cleaned for the text: the parenthesised noun is kept as
a word ("crew (neck)" becomes "crew neck"), merged synonyms are cut to the
first ("velvet, velveteen, velour" becomes "velvet"), and the raw name stays
in `meta.attribute_names` for the evaluation synonym table.

## Split

There are no product or outfit ids in Fashionpedia, so the split is by
image: SHA-1 of the image id, modulo 100, under 80 is train, under 90 is
val, the rest is test. It is a hash, not a random draw, so the split is the
same on every run and on every machine. The official validation file is not
split; `--held-out` writes it whole to `test_official.jsonl` so there is one
test set whose images were held out by the dataset authors rather than by
me. Near-duplicate removal, which the evaluation notes ask for, is not done
here; it belongs in a pass over the images before this script runs.

## What the teacher adds later

The protocol notes quote FashionVQA's finding that accuracy on templated
questions overstates what a model can do: their non-binary accuracy fell
from 64.7% to 47.6% on 300 hand-paraphrased questions. So the training
questions here should not stay templated. The plan is that the teacher
rewrites the user turn of each record as a natural question with the same
meaning, keeping the answer and the meta untouched, so the label is still
the ground truth. The teacher also writes the two types this script cannot:
open descriptive questions ("describe the sleeves") and why questions where
the answer must name a visible cue. Those get their own source tag so they
can be weighted or held out separately. The test sets stay as this script
writes them, plus a hand-paraphrased subset, so template and paraphrased
accuracy can be reported side by side.

## Running it

On the fixture, which is a five-image annotation file in the real format
with blank placeholder JPEGs:

```bash
python data_prep/fashionpedia/to_vqa.py \
    --annotations data_prep/fashionpedia/fixture/instances_attributes_fixture.json \
    --out data_prep/fashionpedia/fixture/out --seed 0 --per-image 4
python data_prep/validate_jsonl.py --root data_prep/fashionpedia/fixture --task-field \
    data_prep/fashionpedia/fixture/out/{train,val,test}.jsonl
```

On the real files, after the download in `datasets/inventory/download_notes.md`
has put the JSON under `datasets/raw/fashionpedia/` and the images under
`datasets/processed/fashionpedia/train/` and `.../test/` (check what
`val_test2020.zip` actually unpacks to and pass `--held-out-image-root-name`
to match):

```bash
python data_prep/fashionpedia/to_vqa.py \
    --annotations datasets/raw/fashionpedia/instances_attributes_train2020.json \
    --held-out datasets/raw/fashionpedia/instances_attributes_val2020.json \
    --image-root-name fashionpedia/train --held-out-image-root-name fashionpedia/test \
    --out datasets/processed/fashionpedia_vqa --seed 0 --per-image 4
python data_prep/validate_jsonl.py --root datasets/processed --task-field \
    datasets/processed/fashionpedia_vqa/*.jsonl
```

The script prints the attribute supercategories it found and warns about
any it has no phrasing for, about `length` attributes it could not place as
hem or sleeve, and about names in its length order tables that the file
does not have. The ontology I worked from is the 2019 draft (320 attributes
against 294 in the release), so those warnings are the first thing to read
on the real file. The synthetic 20k-image run I used for timing took about
30 seconds; the real training file is about twice that size.
