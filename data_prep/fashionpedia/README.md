# Fashionpedia to VQA

`to_vqa.py` turns the Fashionpedia `instances_attributes_*.json` files into
the closed-form part of the VQA training and test data. Every answer is a
human label from the annotation file, so nothing in here depends on a
teacher model. `FORMAT.md` records the file format and the ontology as they
are in the 2020 release, which I now have; the section at the end of this
file is the log of the first run on it.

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
              {"role": "assistant", "content": "Scoop neck."}],
 "images": ["fashionpedia/train/345d147557194f1fbc44e0d823e2f4d8.jpg"],
 "task": "vqa", "source": "fashionpedia",
 "meta": {"image_id": 43853, "question_type": "closed", "group": "neckline",
          "supercategory": "neckline type", "category": "dress", "category_id": 10,
          "annotation_ids": [197948], "part_annotation_ids": [197947],
          "attribute_ids": [190], "attribute_names": ["scoop (neck)"], "answer": "scoop neck"}}
```

Image paths are `<image-root-name>/<file_name>`, relative to the dataset
root, so the validator and the training machine both resolve them from
`datasets/processed/`. File names in the release are md5-style hashes, not
COCO numbers.

## Question types

Three of the five types from `task_specs.md` can be built from labels alone.

Closed attribute questions ask for one attribute group of one garment and
answer with the label: "What is the neckline of the dress?" "Scoop neck."
Each group has three phrasings chosen at random. When a garment carries more
than one label in a group (finishing often does) the answer lists them all,
so scoring should compare sets, not strings.

Yes/no questions come in matched positive and negative halves. Positives ask
about a label the garment has and answer "Yes, the dress has a v-neck."
Negatives ask about a label from the same group that the garment does not
have and answer with the true label, "No, the dress has a crew neck." The
distractor is sampled with weights from the whole annotation set: how often
that attribute appears on this category, plus how often it co-occurs, on
this category, with the labels this garment actually has. This is POPE's
popular and adversarial sampling from the evaluation notes, moved from
objects to attributes, so that the negatives are plausible rather than
"does the hat have a v-neck". Negatives are only drawn for groups the
garment has at least one label in; a missing group might just be
unlabelled, and I do not want to teach "no" for things that are there. On
the two length scales a distractor has to be at least two steps from the
true label, the same gap the comparatives use, because "hip" against
"above-the-hip" is a distinction the annotators are not consistent on.

Four groups in the release carry an explicit absence label: `no waistline`,
`no opening`, `no non-textile material` and `no special manufacturing
technique`. These are never asked about ("does the dress have no waistline"
is not a question) and never appear in a closed answer, but a garment that
carries one is the safest source of a negative there is, because the
annotator looked at that group and found nothing. The answer then reads
"No, the top has no waistline", "No, the dress has no visible opening",
"No, the pants are made of fabric only", "No, the top has no special
finishing". `symmetrical` is handled the same way: the only symmetry
question is "Is the dress asymmetrical?", answered yes for the 2,201
asymmetrical garments and "No, the dress is symmetrical" otherwise. `plain
(pattern)` is a fair closed answer ("What pattern does the jacket have?"
"Plain.") so it is asked, but when it sits next to a real pattern label the
real pattern wins; the annotators mark the background and then the print.

Comparatives take two garments of different categories in the same image
and ask which is longer. The ontology orders hem lengths (above-the-hip,
hip, micro, mini, above-the-knee, knee, below the knee, midi, maxi, floor)
and sleeve lengths (sleeveless, short, elbow, three quarter, wrist) on one
scale down the body, so the ordering is clear. I only ask when the two
labels are at least two steps apart, so maxi versus floor is never asked.
"Which is longer" is used only when both garments hang from the same point
(two shoulder garments, or two waist garments); for a coat against a skirt
the question is "which comes down lower", because the coat is physically
longer and the skirt's hem is lower, and both answers are defensible. The
answer names the garment and gives both lengths.

A comparison is also only asked when either garment can win. Counted over
the whole annotation set, the pants are longer than the top in 4,096 pairs
out of 4,096, the skirt comes down lower than the jacket in 654 out of 654,
and the coat beats the top 608 times out of 610. Those questions have a
fixed answer and would only teach the prior. So the script counts, before
writing anything, which category wins each pair, and asks a pair only when
the less common outcome is at least 10% of its cases. What survives is
coat against dress (102 to 109), top against jacket (36 to 115), skirt
against coat (95 to 33), skirt against dress, shorts against coat, cape
against dress and a handful of rarer pairs; the script prints the list.
This leaves a few hundred comparatives in total, far below the 15 share
in `task_specs.md`. Sleeve comparatives barely exist at all, because when a
jacket is worn over a top both sleeves sit in both boxes and are not
attached to either garment.

The mix is kept at the `task_specs.md` ratio among these three: 30 closed to
20 yes/no to 15 comparative, so 46/31/23 of what this script produces, with
yes/no split evenly between positive and negative. The picker takes up to
`--per-image` questions per image, choosing whichever type is furthest below
its target share. With comparatives this rare the real mix is 58/42/0; the
printed distribution says exactly. Open and why questions (20 and 15 in the
spec) are not generated here.

## Groups

The question groups are not the attribute supercategories one to one. The
release has no textile material family at all (the knit, woven and crochet
attributes of the 2019 draft are absent, ids 235 to 280 are unused), so the
`material` group holds the non-textile materials and the leather subtypes.
Those labels are things on the garment, not what it is made of: `plastic`
sits on 1,454 dresses and `metal` on 574 jackets, meaning buttons, rivets
and sequins. The questions say so: "What non-fabric material does the
dress have?" "Gems." and "Is there any metal on the jacket?" "Yes, the
jacket has metal on it."

The `silhouette` supercategory mixes three things: whether the garment is
symmetrical, how it fits (tight, regular, loose, oversized, baggy, curved)
and its shape (a-line, pencil, fit and flare, wide leg). Asked as one group
the answer came out as "regular fit and symmetrical", and a negative drawn
across the three ("does the dress have a symmetrical silhouette", "no, it
is a-line") was often simply wrong, since an a-line dress is symmetrical
too. So they are three groups, `symmetry`, `fit` and `silhouette`.

The one `length` supercategory holds both hem lengths and sleeve lengths,
and a dress carries both. The script splits them by name into two groups,
so "what is the length of the dress" never gets "knee length and
wrist-length" as an answer. A garment with two labels in one length group
(the two sleeves of one dress labelled differently, 95 rows in the first
run) is not asked about that group at all.

`lining` is the one attribute I dropped on purpose. A lining is inside the
garment and only shows when a jacket hangs open, so "does the jacket have a
lining" cannot be answered from most images, and the absence label on a
closed jacket does not mean it is unlined. Everything else in the release
is asked about; the script warns if a file turns up with a supercategory it
has no phrasing for and skips those attributes.

Attribute names are cleaned for the text: the parenthesised noun is kept as
a word ("crew (neck)" becomes "crew neck"), merged synonyms are cut to the
first ("dolman (sleeve), batwing (sleeve)" becomes "dolman sleeve"), the
`(a)` that marks the finishing attributes `applique(a)`, `bead(a)`,
`rivet(a)` and `sequin(a)` as distinct from the decoration categories is
dropped, and the finishing and pattern labels get one noun form each
("pleat" becomes "pleats", "stripe" becomes "stripes", "leopard" becomes
"leopard print"). The raw name stays in `meta.attribute_names` for the
evaluation synonym table.

## What is a garment

Fashionpedia annotates garment parts (sleeve, neckline, collar, lapel,
pocket) as separate masks, and most of the neckline and sleeve-type labels
live on those parts rather than on the garment. The script attaches a part
to a garment when the garment's box contains the part's box (centre inside
and at least 80% overlap) and the garment is of a kind that can have that
part. If exactly one garment qualifies, the part's labels become that
garment's: neckline type, sleeve length, and the part nicknames as sleeve,
collar, lapel or pocket type. If several garments qualify, which happens
whenever a jacket is open over a shirt, the part is not attached. On the
real boxes 54,198 of 59,448 sleeves and 27,745 of 34,258 necklines attach to
exactly one garment; the rest sit inside two boxes, a jacket or coat over a
shirt, top or dress, and only 65 sleeves and 13 necklines are inside none.
For a neckline or collar, if it is the only one in the image, the question
is asked about "the outfit" instead, since there is only one neckline to
see (1,221 training rows).

When an image has several garments of the same category, a question about
"the dress" is ambiguous. If all instances carry the same labels in a group
the question is asked in the plural ("Are the pants jeans?", "Are the coats
parkas?") and `meta.annotation_ids` lists all of them. Otherwise the group
is skipped for that image. Comparatives never use a category that appears
twice.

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

## Inputs for the teacher

`make_teacher_inputs.py` writes the rows the two image jobs in
`teacher/jobs.py` read, from the same annotation files and with the same
flags as `to_vqa.py`:

```bash
python data_prep/fashionpedia/make_teacher_inputs.py \
    --annotations datasets/raw/fashionpedia/instances_attributes_train2020.json \
    --held-out datasets/raw/fashionpedia/instances_attributes_val2020.json \
    --out datasets/processed/teacher_inputs --seed 0 \
    --per-split 6000 1000 1000 --style-per-split 6000 1000 1000 --audit 300
```

It imports the garment building, the label cleaning and the split hash from
`to_vqa.py`, so a garment is the same thing here (parts attached by box
containment), a label reads the same way ("crew neck", "above-the-hip
length"), and an image is in the same split as its closed questions.

`vqa_open_{train,val,test,test_official}.jsonl` has one row per garment
with real labels in at least two groups, as `{"id", "image_id",
"annotation_id", "images", "category", "category_id", "attributes":
{group: [labels]}, "source", "split"}`. Absence labels are handled as in
`to_vqa.py`: a real label wins over one next to it, plain gives way to a
real pattern, a length group with two labels is dropped. An absence label
on its own stays in, as "made of fabric only" or "no special finishing",
because it tells the teacher what not to invent; it just does not count
towards the two groups. Merged same-category garments are skipped, since
"describe the sleeves of the dress" has no single referent when there are
two. The per-split cap is filled round robin over categories, one row per
category in turn, so a rare category is taken whole and the frequent ones
share the rest; on the held-out file that gives 124 dresses out of 1,000
instead of 25 percent. The split names and caps are the same as for the
style rows; `test_official` gets the test cap.

`style_label_{train,val,test,test_official}.jsonl` has one row per image
that shows a full outfit, meaning an upper-body garment (a coat or cape
counts) with a lower-body garment, or a dress or jumpsuit. The rows are
`{"id", "image_id", "images", "source": "fashionpedia_teacher", "split",
"audit", "meta": {"image_id", "split", "garments", "audit"}}`; 300 random
train rows carry `audit: true`, at the top level and in `meta`, which the
job keeps, so the hand check in `task_specs.md` section 3 has a fixed
sample to go through. Ids are built from the file name, not the image id,
because image ids repeat between the train and val files (`FORMAT.md`).

On the val file alone, used as both `--annotations` and `--held-out`: 1,980
garments qualify (22 have fewer than two labelled groups and 46 are merged),
giving 1,585 / 195 / 200 vqa_open rows in train, val and test and 1,000 of
1,980 in test_official; 1,077 of the 1,158 images show a full outfit,
giving 864 / 106 / 107 style rows and 1,000 in test_official. Twenty rows
of each went through `teacher/run.py` with the fake backend against
placeholder JPEGs and the 40 vqa and 20 style rows that came out passed
the validator with `--task-field`.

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

The fixture still carries the 2019 draft's `woven` attributes, so it prints
the "no phrasing" warning, and it is too small to produce a comparative now
that pairs have to recur before they are asked.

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
    --out datasets/processed/vqa --seed 0 --per-image 4
python data_prep/validate_jsonl.py --root datasets/processed --task-field \
    datasets/processed/vqa/*.jsonl
```

Add `--no-image-check` to the validator while the image zips are not
unpacked yet. The script prints the attribute supercategories it found,
warns about any it has no phrasing for, about `length` attributes it could
not place as hem or sleeve, and about names in its own tables that the file
does not have, then prints the comparative pairs it will ask. The train
file is 542 MB of mostly polygons; loading it peaks at 1.8 GB and the whole
run takes about 75 seconds.

## Real data run, 26 Oct 2026

First run on `instances_attributes_train2020.json` (45,623 images, 333,401
annotations) and `instances_attributes_val2020.json` (1,158 images, 8,781
annotations), 46 categories and 294 attributes in both, with the command
above. The ontology differed from the 2019 draft I had written against in
more ways than the one warning the script printed.

The only warning was `above-the-hip (length)` missing from the hem order
table. It turned out to be the single most frequent hem label (17,444
garments, nearly every top and jacket), so without it half the hem
questions and most comparatives involving a top were missing. It goes at
the top of the scale, before `hip`.

The script printed no "unknown supercategory" warning, but that was because
the release dropped a whole family rather than renaming one: the textile
materials (knit, woven, crochet, non-woven) are gone, ids 235 to 280 are
unused, and the `material` group was left with ten non-textile materials
plus four leather subtypes. Of the 71,858 material labels, 65,854 are `no
non-textile material`, so the first output answered "What material is the
dress made of?" with "No non-textile material." 8,758 times, and asked "Are
the pants no non-textile material?". The same kind of absence label is new
in three other groups: `no special manufacturing technique` (38,349 of
79,248 finishing labels), `no waistline` (18,942) and `no opening` (4,542),
producing "Does the dress have a no opening?" and "Is the waistline of the
dress no?". The handling in the Question types section above is the fix.
Four finishing labels gained a `(a)` suffix (`applique(a)`, `bead(a)`,
`rivet(a)`, `sequin(a)`) which the name cleaner turned into "applique a";
`washed`, `cartoon` and `letters, numbers` are new and the last one was
being cut to "letters" by the synonym rule. The `silhouette` group answered
"regular fit and symmetrical" in 2,086 closed rows, which led to the split
into symmetry, fit and shape. Category ids do start at 0 and `bbox` is on
every annotation; file names are hashes, not COCO numbers, which only
matters for FORMAT.md.

Quality pass: I read 60 random rows across the four types after the
ontology fixes, then every distinct yes/no question form per group (there
are about 670 once the garment noun is masked), then another 60 after the
changes. What I found and changed:

A top labelled both `plain` and `letters, numbers` answered "Is the dress
plain, with no pattern?" with "Yes" and the closed answer "Plain and cartoon
print", 790 rows. Plain now gives way to any other pattern label.

A dress whose two sleeves were labelled `three quarter` and `elbow-length`
answered "Are the sleeves of the dress elbow-length?" with "Yes", 95 rows;
a few garments had two hem labels too. Length groups with two labels are
now skipped.

Comparatives were 17,044 rows in train once `above-the-hip` was in the
table, and nearly all of them were a top or jacket against pants, where the
pants win every time. The pair-count rule above cut them to 573, which is
the honest number.

Hem negatives were mostly adjacent labels ("Is the top above-the-hip
length?" on a hip-length top, 179 rows), which is not clearly wrong on the
garment. Negatives on the length scales now keep two steps' distance.
Separately, "Is the top maxi length?" was asked 103 times although one top
in the file is maxi, because co-occurrence was counted across categories
and maxi rode in on its co-occurrence with `symmetrical` on dresses.
Co-occurrence is now counted per category, and the commonest hem negatives
are an above-the-hip top asked about micro, maxi pants asked about below
the knee, a floor-length dress asked about mini.

Grammar: merged garments read "Are the tops a classic t-shirt?" and "Would
you describe the dresses as a gown?" (now "classic t-shirts", "gowns"), the
"of the X" second phrasings do not work in the plural ("Is the neckline of
the dresses a v-neck?") so merged garments use the first phrasing only,
"What non-textile material are visible on the pants?" had the verb agreeing
with the wrong noun, "Are the sleeves of the dress cap?" now says "cap
sleeves", "Is the cut of the dress asymmetrical?" became "Is the dress cut
asymmetrically?", and `cheongsams`, `jodhpur` and `hip-huggers (pants)`
were the wrong number for their garment.

On the negatives in general: in the final sample I could not find a
distractor that was implausible for the category, and each one is a label
the garment does not carry. Where the true label is an absence label the
negative is as safe as the annotation (92% of material negatives, 75% of
pattern, 60% of finishing, all of symmetry). For the multi-label groups
without one (nickname, sleeve type, pocket type) the negative rests on the
annotator having listed everything, which is the same assumption the
protocol makes for POPE. The residual risk I can see is near-synonyms on
the neckline scale: "Does the dress have a round neck?" "No, the dress has
an oval neck." is a distinction the ontology defines and the eye may not.
The evaluation synonym table should treat round, oval, scoop and crew as
one family when scoring closed answers, and I would not weight neckline
negatives heavily in the hallucination score.

Counts after the fixes, four questions per image: train 145,417 rows on
36,380 images, val 18,383 on 4,600, test 18,364 on 4,592, test_official
4,632 on 1,158. 51 training images produce nothing because none of their
garments carries a label. Types in train: closed 83,640 (58%), yes/no
positive 30,610 (21%), yes/no negative 30,594 (21%), comparative 573; the
other splits are within a point of the same. Groups in train: pattern
20,358, hem length 18,754, nickname 13,788, waistline 13,037, opening
10,957, fit 10,566, finishing 10,026, neckline 9,950, silhouette 8,827,
sleeve length 7,777, sleeve type 7,548, material 5,196, symmetry 3,218,
pocket type 2,649, collar type 1,994, lapel type 772. No image id or file
name is shared between train and val, test or test_official. The validator
passes all 186,796 rows with `--no-image-check`; the image zips are not
unpacked yet.

Five records from `train.jsonl`, as written:

```json
{"messages": [{"role": "user", "content": "<image>What is the neckline of the dress?"}, {"role": "assistant", "content": "Scoop neck."}], "images": ["fashionpedia/train/345d147557194f1fbc44e0d823e2f4d8.jpg"], "task": "vqa", "source": "fashionpedia", "meta": {"image_id": 43853, "question_type": "closed", "group": "neckline", "supercategory": "neckline type", "category": "dress", "category_id": 10, "annotation_ids": [197948], "part_annotation_ids": [197947], "attribute_ids": [190], "attribute_names": ["scoop (neck)"], "answer": "scoop neck"}}
{"messages": [{"role": "user", "content": "<image>Do the pants have pleats?"}, {"role": "assistant", "content": "Yes, the pants have pleats."}], "images": ["fashionpedia/train/663a8ea1bc23a17025f24cabb0b9f7a8.jpg"], "task": "vqa", "source": "fashionpedia", "meta": {"image_id": 11941, "question_type": "yesno_pos", "group": "finishing", "supercategory": "textile finishing, manufacturing techniques", "category": "pants", "category_id": 6, "annotation_ids": [41757], "part_annotation_ids": [], "attribute_ids": [304], "attribute_names": ["pleat"], "answer": "yes", "asked_attribute_id": 304}}
{"messages": [{"role": "user", "content": "<image>Is there any plastic on the dress?"}, {"role": "assistant", "content": "No, the dress is made of fabric only."}], "images": ["fashionpedia/train/ccae7dfe3b4a060c028af56c65aee1d6.jpg"], "task": "vqa", "source": "fashionpedia", "meta": {"image_id": 38299, "question_type": "yesno_neg", "group": "material", "supercategory": "non-textile material type", "category": "dress", "category_id": 10, "annotation_ids": [234147], "part_annotation_ids": [], "attribute_ids": [295], "attribute_names": ["no non-textile material"], "answer": "no", "distractor_id": 281, "distractor_name": "plastic"}}
{"messages": [{"role": "user", "content": "<image>Does the dress have a round neck?"}, {"role": "assistant", "content": "No, the dress has an oval neck."}], "images": ["fashionpedia/train/75d25fc7410096300d88a7cb30069d74.jpg"], "task": "vqa", "source": "fashionpedia", "meta": {"image_id": 15752, "question_type": "yesno_neg", "group": "neckline", "supercategory": "neckline type", "category": "dress", "category_id": 10, "annotation_ids": [3265], "part_annotation_ids": [3266], "attribute_ids": [185], "attribute_names": ["oval (neck)"], "answer": "no", "distractor_id": 182, "distractor_name": "round (neck)"}}
{"messages": [{"role": "user", "content": "<image>Which of the two is longer, the coat or the dress?"}, {"role": "assistant", "content": "The dress. It is mini length, while the coat is above-the-hip length."}], "images": ["fashionpedia/train/8e3380a8ad82bdc45771a8679aec8a70.jpg"], "task": "vqa", "source": "fashionpedia", "meta": {"image_id": 23725, "question_type": "comparative", "group": "hem_length", "supercategory": "length", "category": "dress", "category_id": 10, "categories": ["coat", "dress"], "annotation_ids": [290274, 290268], "attribute_ids": [146, 149], "attribute_names": ["above-the-hip (length)", "mini (length)"], "answer": "dress"}}
```

Two things I have not done. The teacher paraphrase step has not run, so
all of this is still templated. And the test sets have the same label
priors as the training set (94% of symmetry questions answer no, 92% of
material negatives rest on "fabric only"), so a model that learns the prior
will score well on those groups without looking; the hallucination
evaluation should report per-group accuracy, not one number.
