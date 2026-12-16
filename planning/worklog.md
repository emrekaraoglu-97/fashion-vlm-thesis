# Work log

Short dated entries. What was done, what was decided, what is stuck.

## 18 Oct 2026

Set up the repo. Read the seven papers and wrote notes. Built the dataset
inventory by checking every source live rather than trusting the guideline's
table. Wrote the evaluation protocol draft, the training setup notes, the
JSONL validator, the milestone plan and the email draft for Meysam.

Decisions: ms-swift for training; LoRA on the LLM only to start; teacher,
judge and student from three different model families; splits by product or
outfit id; the five task names are vqa, compat, style, advice, sizefit.

## 19 Oct 2026

Found that the network I was working from blocks Hugging Face, S3, UCSD or
Zenodo, only package registries and GitHub, so downloads have to run on my
Mac. The Mac is Apple Silicon, so training has to happen elsewhere.

Wrote the converters that do not need the real data to be present:

- `data_prep/sizefit/`: 25 hand-written charts for 20 invented brands, a
  lookup rule with eight reason codes and 43 unit tests, a generator. Ran it:
  3,000 train, 300 val, 600 test rows split by brand, plus 400 balanced edge
  cases from test brands. Every answer recomputed by the rule, no number in
  any answer that is not in the chart or question.
- `data_prep/polyvore/`: converter for compatibility (rating rows, explanation
  to be added by the teacher) and fill-in-the-blank rows. Formats confirmed
  from the original repo's loader code. Fixture passes the validator. The HF
  parquet schema is unknown until downloaded; `parquet_to_images.py` has an
  `--inspect` flag for that.
- `data_prep/fashionpedia/`: closed VQA from attribute labels. Parts (necklines,
  sleeves, collars) are separate annotations in Fashionpedia, so they are
  attached to their garment by box containment. Negatives are weighted by
  co-occurrence. The final 294-attribute list could not be fetched, so the
  script reads it at runtime and warns about anything it has no phrasing for.
- `data_prep/advice/`: seed lists and a scenario sampler; dress codes are tied
  to occasions after the first run produced "cocktail" for a day of errands.
- `data_prep/teacher/prompts.md`: the prompts for every step that needs a model.
- `datasets/download.py`: for the Mac, with provenance files per dataset.

Stuck on: folder access on the Mac (dialog timed out), the GPU question, and
which teacher model is allowed. None of today's work depended on those.

Next: run `datasets/download.py --all-small` on the Mac, then the Polyvore
and Fashionpedia converters on real data, look at a few hundred rows, and
build the gold sets.

## 26 Oct 2026

The Polyvore splits arrived from the ungated mirror `owj0421/polyvore-outfits`
in its refactored layout, no metadata, no images. Wrote
`data_prep/polyvore/refactored_to_original.py` to rewrite it into the
original layout so `to_jsonl.py` keeps one input format, and made
`to_jsonl.py` run without `polyvore_item_metadata.json` (prompts with images
only, `meta.titles_available: false`). Fixture output unchanged.

Checks on the real data: outfit counts and item counts match the paper
exactly (disjoint 16,995 / 3,000 / 15,145 outfits, 152,785 items;
nondisjoint 53,306 / 5,000 / 10,000, 251,008 items). FITB labels agree with
the prefix rule on all 103,446 questions. Every negative compatibility row
in the mirror has a stray empty token in front, dropped by the converter.
One negative in disjoint test is identical to a positive outfit.

Built `datasets/processed/compat/{disjoint,nondisjoint}/` with seed 0,
105,426 rows, all pass the validator with `--no-image-check`. The 4-item
cap keeps only 31 to 43 percent of questions because the median outfit has
five items; a cap of 8 would keep 97 percent at up to 11 images per FITB
prompt. Counts and the cap table are in the polyvore README.

Decision: cap raised to 8 items. Regenerated both split types with
`--max-items-per-outfit 8`; that keeps 97 to 98 percent of the questions
(disjoint test 29,538 compat and 14,769 FITB rows). The cost is up to 8
images in a compat prompt and 11 in a FITB prompt, so the per-image
resolution has to be kept low in training (product photos on white
backgrounds tolerate 256 visual tokens each; that is about 3k tokens for the
worst FITB prompt and fits a 4096 context). Recorded in training notes.
Still waiting on the gated repo for titles and the 251,008 images, which go
to `datasets/processed/polyvore_outfits/images/` (symlink) so the paths in
the rows resolve.

Looked at the three small raw sets that arrived with `--all-small`:
ModCloth and RentTheRunway fit data, the Street Fashion Style metadata CSV
and fashion-style-instruct. Scripts and notes in `datasets/analysis/`, the
tag mapping in `data_prep/style/sfs_tag_map.py`.

Fit data: 82,790 ModCloth and 192,544 RTR reviews, fit/small/large roughly
69/16/16 and 74/13/13. Real customers give height (99 percent), bra size
(90 percent), hips (68 percent on ModCloth), weight and body type (RTR);
only 704 ModCloth rows have bust, waist and hips together, while 47 percent
of my generated rows are measurements-only. A fifth of both files is size 18
or 20 and up and 12.5 percent of ModCloth hips are past the ceiling of most
of my charts. Proposed generator changes in `fit_data.md`: a usual-between
scenario ("between a 10 and a 12"), height and bra size as ride-along facts,
out-of-range skewed to the top, height range 150 to 183 cm.

SFS: 293,105 posts; `styles` column is really style, occasion, season. Chic
(20 percent) and Casual (16) top the style tags and fit no aesthetic;
Everyday is 40 percent of occasions. Strict mapping gives a style label to
21 percent of posts and an occasion label to 74 percent, both to 15 percent
(44,508 posts); minimalist, glamorous/evening and workwear/utility get
nothing, sport/active 259 posts. Proposals in `sfs_tags.md`: add
vintage/retro (9 percent of posts, nothing absorbs it), define smart casual
and evening/party by example in the teacher prompt (the date and brunch
cluster is 18 percent of posts and could go either way), rename
outdoor/cold weather to outdoor/active and treat cold weather as a season.

fashion-style-instruct: 202 body-shape personas times 31 events, five-outfit
listicles, 58 percent use flatter/elongate/slimming language, 48 percent
mention the event at all, 15 percent of rows have the event lost to a
column-split bug. Not for training. Worth taking: a body-talk blocklist for
the advice prompt and the hallucination check, four events for `seeds.py`.

Recalibrated the sizefit generator on the fit_data.md findings. New
`usual_between` scenario ("I'm a UK 10 or a UK 12"): the rule looks both
sizes up and treats them like measurements in two sizes, note decides the
direction, default up, and a pair straddling the end of the chart goes out
of range when the direction points off it. No new reason code; the
`usual_between` key in `meta.statement` is the flag. Height (feet and inches
or cm, 150 to 183 cm), weight and bra size now ride along on ordinary rows
and the rule ignores them; a bra size alone is need_more_info asking for
bust in the chart's unit. Three plus-size charts (US 14-24, EU 42-54,
S-3XL), out-of-range draws 75 percent above the chart, partial measurements
now the majority form. Found why the README's "about 40 percent edge cases"
was really 49: the sampler drew the chart first and redrew unsupported
scenarios into anything, which fed the edge side. Scenario is now drawn
first; weights set so train lands at 43 percent, which is what I want.
Regenerated 3000/300/600 plus 400 edge rows with seed 0: validator clean,
rule recomputed on all 4,300 rows with no disagreement, no number in any
answer that is not in the user turn, `fake_predictions.py` still passes on
the new test file. 67 rule tests. Read 25 random rows plus the new types;
fixed "between a 14 or a 16" and one clumsy straddle sentence on the way.

Ran the Fashionpedia converter on the real 2020 annotation files (train
45,623 images and 333,401 annotations, val 1,158 and 8,781; 46 categories,
294 attributes). Only one warning fired, `above-the-hip (length)` missing
from the hem table, but the ontology had moved more than that: no textile
material family at all (ids 235 to 280 unused), an explicit absence label
in four groups (`no non-textile material` is 92 percent of material
labels), `(a)` suffixes on four finishing names, `letters, numbers` as one
label, and `silhouette` mixing symmetry, fit and shape. First output
answered "What material is the dress made of?" with "No non-textile
material" 8,758 times. Fixed all of it in `to_vqa.py`: absence labels are
never asked but back the negatives, material asks what non-fabric material
is on the garment, silhouette is three groups, symmetry is yes/no only,
`lining` dropped as not visible, co-occurrence for hard negatives counted
per category, length negatives keep two steps' distance, and comparatives
are only asked for category pairs where either garment wins at least 10
percent of the time (pants beat the top in 4,096 of 4,096 pairs). Read 60
rows, then every distinct yes/no form, then 60 more; the grammar and
ambiguity fixes are in the README's run section with five example records.
FORMAT.md rewritten from the real files with the category and attribute
lists and counts.

Output in `datasets/processed/vqa/`, seed 0, four per image: train 145,417
rows on 36,380 images, val 18,383 on 4,600, test 18,364 on 4,592,
test_official 4,632 on 1,158. Types: closed 58 percent, yes/no 21 and 21,
comparative 573 rows in train (0.4 percent, far under the 15 share in the
spec; the honest number given how few pairs are real questions). No image
shared between train and the other three. Validator clean on all 186,796
rows with `--no-image-check`; the image zips are still to be unpacked. The
run takes 75 seconds and peaks at 1.8 GB.

Also today: label lists revised (vintage/retro in, workwear/utility out,
sport and cold-weather outdoor merged) and carried through the teacher jobs,
the SFS map and the metric scripts; the teacher pipeline written and tested
offline with a fake backend; metric scripts for all closed tasks written and
checked against gold copies and deliberately broken copies; sent Meysam the
update asking about GPU, teacher model and the January turn. Rewrote the
conventions file to be shorter.

State at the end of the day: every task has real or generated rows except
style (waiting on the teacher model) and the open-ended parts of VQA,
compatibility and advice (same). Images for Polyvore and Fashionpedia still
to download. No GPU yet.

## 26 Nov 2026

Wrote the two pieces between the converters and the trainer.

`data_prep/fashionpedia/make_teacher_inputs.py` builds the input rows for
the `vqa_open` and `style_label` teacher jobs from the Fashionpedia
annotation files, reusing `to_vqa.py` for the garments, the label cleaning
and the split hash so nothing crosses into test. One vqa row per garment
with real labels in at least two groups, caps filled round robin over
categories so dresses and tops do not take the whole budget; one style row
per full-outfit image, 300 train rows flagged `audit: true` for the hand
check. Only the official val file is on this machine, so it was run on that
as both `--annotations` and `--held-out`: 1,585 / 195 / 200 vqa rows and
1,000 held out, 864 / 106 / 107 style rows and 1,000 held out. Twenty rows
of each went through `teacher/run.py` with the fake backend and the output
passed the validator. The real run on the train file waits for the Mac.

`data_prep/package.py` assembles `datasets/processed/final/{train,val}.jsonl`
from a config at the top of the script: per entry the sources (with
alternatives, first existing wins, so compat and sizefit switch to the
teacher files by themselves), test files, caps, repeat weight and an
exclude on meta. Data files carry messages and images only; a `.meta.jsonl`
sidecar in the same order carries task, source, origin file and line, and
meta. Dedupe on (images, user turns), val rows also in train dropped. It
refuses if a train or val image is in any test file unless `--drop-leaks`,
and writes `stats.json` and `test_manifest.json` with sha256 per test file.
First mix: compat 12,000, FITB 6,000, closed VQA 20,000, sizefit 3,000,
teacher tasks 0; val caps 500 / 300 / 1,000 / 300. Tested with a temporary
config on the valid and test files here (the train files are on the other
machine): 316 leaked rows found, which are the items Polyvore's disjoint
split shares between its own splits, 10,000 train and 1,794 val rows
written with `--drop-leaks`, validator clean.

Decisions to confirm: round-robin stratification flattens the category
mix to near uniform, and a coat over trousers counts as a full outfit for
the style rows. Leaked rows from the standard Polyvore split get dropped
rather than kept; the published test set stays as it is.

Also today: the review tooling and the held-out prompt drafts.

`evaluation/review/`: `sample_for_review.py` draws rows from a processed
JSONL into a CSV for a spreadsheet (id follows the metric scripts, top-level
id or 0-based line), `apply_review.py` reads the filled CSV back, takes
ok / fix / drop, replaces the last assistant turn on a fix, drops with the
reason from the note column and writes `meta.review` on every kept row. It
refuses blank verdicts, a fix with no text, unknown or repeated ids and a
CSV whose answers no longer match the JSONL. Dry run on 20 sizefit test
rows and 20 vqa val rows: all 20 sizes right against their charts, one
sentence reworded, one row dropped because the ride-along height and weight
(5'1'', 195 lb) do not fit a 62 cm waist, which is worth a plausibility
check in the sizefit generator. VQA verdicts were not real, no images on
this machine. Both outputs pass the validator; the reworded row still scores
in `metrics/sizefit.py`. Filled CSVs will live in `review/done/`; on the
closed tasks a wrong label is a drop, since the scorer reads `meta`.

`evaluation/heldout/`: 300 styling-advice prompts, 7 occasions by 6
constraint types, 7 or 8 per cell, 60 with a follow-up turn, and 250 open
VQA questions (65 open, 50 why, 55 describe, 40 compare-within-image, 40
cannot-tell) with `needs` and a `category_hint` for the image-attaching
step. `check_prompts.py` validates fields, turns against followup, ids,
duplicates, near-duplicates by content-word Jaccard at 0.5 and body-talk
words; both files pass. These are drafts until read, edited and frozen with
a checksum, and nothing in that folder goes to the teacher.

Fixed the implausible height and weight pairs in the size and fit
generator: weight now comes from the height and a body mass index that
slides with where the customer's stated girth sits on the chart, instead of
an independent draw. Regenerated with the same seed; 4,300 rows, validator
clean, no row outside a BMI of 18 to 36, metric checks still pass.

Set up the Kaggle route, since there is no GPU and I will not pay for
one: `training/run_lora.sh` (the ms-swift command with the first-run
config, QLoRA switch for the T4, checkpoint every 100 steps, resume from
the newest complete checkpoint, `DONE` marker), `training/predict.py`
(base or adapter over a test file with plain transformers, resumable, one
`max_pixels` per image), the scripts under `training/kaggle/` and three
notebooks written by `make_notebooks.py`: data and teacher, baseline,
training. State lives in four private Kaggle datasets (`thesis-data`,
`thesis-images`, `thesis-runs`, `thesis-results`) and the small outputs of
every session go to `results/<notebook>/<time>/` on GitHub, pushed from
the notebook, because the workstation reaches GitHub and not Kaggle.
Every long step runs under a deadline set eleven hours into the session
and resumes on the next run. The teacher is Gemma 3 through Ollama inside
the notebook (`gemma3:12b` for the image jobs, `gemma3:4b` for text), with
a smaller training mix in `training/mix_kaggle.json`. Tested here with
stand-ins for `swift`, the Ollama server and the `kaggle` command, and a
local bare repository for the results push; nothing has touched a GPU.
`training/README.md` lists what I verified online and what I could not,
and the open items: the hallucination check script does not exist yet,
the advice scenarios with an image have no image attached, the Polyvore
parquet column names are guesses, and the teacher jobs look like 40 to 70
GPU hours against a quota of 30 a week, so the targets may have to drop.

## 4 Dec 2026

First real session on Kaggle, T4 x2, notebook 01. Downloads and converters
took about 25 minutes and gave the same row counts as before (251,008
Polyvore images, Fashionpedia unpacked). Things that broke on the way: the
Ollama installer needs zstd, which the image does not have; a committed
"Save & Run All" sat in the queue for an hour, so everything runs in an
interactive session instead; the session was reset once while idle and
took the model server with it. After the reset the data came back from the
`thesis-data` dataset, which is the first proof that the save and restore
works. The generation cell now restores, prepares and starts the server
itself, so it can be run cold.

Read the first 20-row preview of each job and changed four things before
the long run. Advice moved from gemma3:4b to 12b (the 4b broke the format
and invented prices). Compatibility explanations are capped at two
sentences and a "Here's an explanation:" opener is stripped. The open VQA
parser accepted only questions ending in a question mark and threw away 39
of 40 replies; "Describe ..." is a fine instruction, so it is accepted
now. The size and fit job used to rewrite both sides and the teacher
dropped the recommended size from the answer in some rows, so it now
rewrites the customer message only and the computed answer is never
touched.

The full run goes through every job twice: 60 rows of each first, saved
and pushed, then the rest in chunks of 500 with a save at most every 30
minutes. First pass, 14:20 to 15:07 UTC:

    job                 kept        seconds per call
    style, occasion     119 / 120   2.5 to 5
    open VQA            240 rows from 120 images, 4.5
    size and fit        117 / 120   0.9
    advice              73 / 120    9.4
    compat explanation  120 / 120   5.6

At these speeds the whole plan is about 17 GPU hours, so two sessions.
Style labels lean towards glamorous/evening and evening/party in the rows
I read (14 and 19 of 30); to check on the full file, and against the Street
Fashion Style tags, before believing it.

Advice is the problem. A third of the replies are rejected, mostly for
"your loafers" before the customer has mentioned loafers, and the ones
that pass still leak in ways that check cannot see: the customer writes
"Winter wedding. Need outfit." and the stylist answers "given the mild and
rainy climate, and your desire to stay away from heels". The teacher was
given the whole scenario and told to keep the stylist ignorant of it, and
it does not. Rows like that would teach the student to invent facts about
the user, so the advice rows from this run are not used.

Changed the design instead of adding another instruction. Each scenario
now fixes which facts the customer states in the first message and
whether one more comes later (`says_first`, `says_later`), and the
teacher is shown only those. The parser checks the result against a list
of things only the customer can know (`seeds.customer_only`): a stylist
reply may mention rain, a budget, a wheelchair or "your sleeves" only
after a customer message has. Run on the 95 dialogues the old check had
accepted, it rejects 28. Also fixed the climate sampling, which had
produced a winter wedding in hot weather. New scenario and output files
(`advice/scenarios_{train,val}.jsonl`, `dialogues_{train,val}.jsonl`); the
`_seed1` and `_seed2` files left in the Kaggle dataset are the discarded
run. `data_prep/teacher/test_advice.py` has 13 cases taken from the real
replies. None of this has seen the model yet; the first 60 rows of the
next session will show whether the yield survives.

Advice also goes last in the job order now, after the compatibility
explanations, because it is the one that may need another round.

Not solved and worth a paragraph in the thesis: some accepted dialogues
are simply bad advice ("wear the floral dress upside down" for a customer
who may only use what she owns). No regular expression catches that; the
human review sample has to measure it.

## 5 Dec 2026, after the first session

The session ran to its time limit at 01:07 UTC. Final counts, all saved to
`thesis-data` (last save 00:53):

    style, occasion     3,440 / 3,500 train, 197 / 200 val
    open VQA            5,000 rows from 2,500 images, 300 from 150; no reply rejected
    size and fit        2,841 / 3,000 train, 289 / 300 val

The jobs ran faster than the first pass suggested (style 2.4 s an image,
open VQA 4.3 s a call), so the last four hours went to the old advice job,
whose output is not used. I should have ordered the jobs so that could not
happen; advice is last now.

Two more changes to `teacher_jobs.sh` from watching it. The advice job
saves every 200 dialogues, not 500, which had been 70 to 80 minutes
between saves. And when the time box stops the script it saves once more
before exiting; last night the rows written after 00:53 went down with the
session. Tested with a stand-in server that takes 0.4 s a reply and a
40-second time box: the save runs and nothing is left running. Advice uses
all 2,000 training and 300 development scenarios.

Next session: compatibility explanations (3,440 left, about five hours),
then advice with the new prompt. The first 60 advice dialogues of each
file come early in the session; that is the first time the new prompt
meets the model.

## 6 Dec 2026

Second session (5 Dec) finished the compatibility explanations, 3,500
train and 250 val with no reply rejected, and wrote 1,178 advice dialogues
from the first 1,400 scenarios with the new prompt before the session
died around 22:20 UTC, the second time that day. Both times the last save
was under an hour old and the restart continued from it.

The new advice prompt on the real model: 105 of the first 120 replies
kept, against 73 of 120 with the old one, and 84 percent over the run. In
the forty or so I read the stylist uses only what the customer wrote, and
a customer who says little gets general advice or one question. What is
left is detail the teacher knows and the customer did not give: "loafers"
becomes "brown loafers".

Compatibility explanations read well but repeat themselves (clash,
jarring, cohesive) and some reasons are forced; the teacher is given the
label and argues for it. To say so in the data chapter.

Advice stops here: 1,178 train and 56 val dialogues are enough for the
first mix. The hallucination check with the second model is still to do.

For the baseline, `predict_all.sh` now runs one process per T4 and saves
the predictions every 30 minutes and when the time box stops it, after
two sessions lost to timeouts. The image archive is no longer built by
default; `prepare_data.sh` restores the images in half an hour at the
start of a session and that path has worked four times. Notebook 02
packages first and then predicts, in one session.

## 7 Dec 2026

Baseline finished overnight, 11,632 rows over six test files:

    size and fit, held-out brands   36.3% fully correct [32.7, 39.8]
    size and fit, edge cases        29.2% [24.8, 34.2]
    Fashionpedia official test      24.3% accuracy [22.9, 25.5]
    Fashionpedia own test sample    28.3% [26.0, 30.2]
    Polyvore compatibility          AUC 0.551 [0.528, 0.572]
    Polyvore fill-in-the-blank      47.1% [44.9, 49.1]

The base model gives almost every outfit 4 out of 5, and on closed
attribute questions it is right 7 to 9 percent of the time because it does
not use the Fashionpedia vocabulary. Numbers and the progress document
went to Meysam today.

Full count of the style labels: 37 percent glamorous/evening, 47 percent
evening/party, preppy 23 images. The mix now has `max_per` for the style
entry (450 per style, 700 per occasion).

Smoke test of the training on a T4, 4-bit: ran first time. 29.9M trainable
parameters of 2,397M, all in the language model. Validation loss 1.66,
1.53, 1.50 at steps 10, 20, 30. About 1.1 to 1.9 s a row, 5 GB of memory.
One step logged a nan gradient norm with a finite loss before and after;
to watch in the full run, fp16 with a 4-bit base is where that comes from.

At that speed one pass over the 23,000 rows is about ten hours, so the
first run is one epoch, not two, and `training/kaggle/train.sh` saves the
run folder every 30 minutes the way the prediction script does.

Evening. The full run (seed0, one epoch, 22,157 rows after the style
limits, 1,385 optimizer steps) is at step 920 after six hours, 23.9 s a
step. Validation loss on 100 rows: 1.13 at step 50, 0.60 at 200, 0.50 at
500, 0.45 at 900, still falling slowly. Three steps logged a nan gradient
norm (645, 865, 890) with ordinary losses around them; the clipped update
seems to be skipped, the loss curve shows nothing. Kaggle's weekly quota
runs out tonight at about step 1,150.

To not lose the days until the quota resets, `04_colab.ipynb` runs the
same scripts on a free Colab T4. Nothing in the scripts is specific to
Kaggle except the paths in `env.sh`, which already had a second branch,
and the secrets in the first cell. The run folder travels through the
`thesis-runs` dataset. `evaluate.sh` scores the finished adapter, and
`predict_all.sh` now restores `thesis-results` before it saves to it, so
one model's predictions cannot replace another's. Not tested on Colab yet.

## 16 Dec 2026

Nothing ran from 8 to 15 December (ill). Meysam read the progress document
and sent a review on the 14th. Its four main points are right:

1. The baseline loses most of its points to format. `vqa_closed.py` gives
   no credit to an answer over 20 words, and the untuned model answers
   "What is the waistline?" with a paragraph. 7 percent on closed questions
   is a parsing result, not a knowledge result, and a fine-tuned model that
   has seen the format 20,000 times would win on formatting alone.
2. AUC over 1 to 5 ratings is nearly all ties when the model says 4 to
   everything.
3. Style and occasion test labels come from the same teacher as the
   training labels.
4. The human agreement check on the judge is not defined.

Done today for 1 and 2. `predict.py --format-hint` adds the answer format
and one made-up example to each prompt, per task and question type; this
run is called base_hint and is the baseline the adapter is compared with.
The plain baseline stays in the tables as it is. The closed VQA scorer also
reports the match with no length limit and the share of answers over the
limit, and the report shows the unparsed rate for every task. For
compatibility, `predict.py` stores the probabilities of the tokens 1 to 5
(or of the candidate letters) at the first answer position; the scorer uses
the expected rating for AUC and the most probable letter for
fill-in-the-blank, and keeps the text-based numbers next to them.

Meysam also wants qualitative results: `evaluation/qualitative.py` writes
random rows with images, prompt, reference and each model's answer.

`evaluate.sh` runs base_hint, then the adapter, in one session. Points 3
and 4 need labelling by hand and are next.

