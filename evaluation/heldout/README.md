# heldout

The hand-written prompts for the two open-ended evaluations in the protocol
notes: the styling-advice scenarios (section 4) and the open VQA questions
(section 1, third part). Everything in this folder was written by a person.
None of it comes from the teacher model, from a template, or from the seed
lists in `data_prep/advice/seeds.py`, because the point of these sets is to
measure the student on prompts the teacher never shaped.

## Status: drafts

Both files are first drafts. I wrote them in one pass and they have not been
read by anyone else yet. The plan from the protocol is that Meysam and a few
volunteers add and edit, then the set is frozen before the first training
run. Until then the files can change freely. Freezing means: run
`check_prompts.py` one last time, record the SHA-256 of each file in
`planning/worklog.md` with the date, and from then on treat the files as
read-only. A later edit, if one is ever needed, gets a new checksum and a
note saying which results were computed on which version.

```
python3 evaluation/heldout/check_prompts.py
sha256sum evaluation/heldout/advice_prompts.jsonl evaluation/heldout/vqa_open_prompts.jsonl
```

## advice_prompts.jsonl

300 styling-advice requests written the way customers type them: some
terse, some chatty, some unsure, some lowercase with typos, some naming what
they already own, some with hard constraints (no heels, crutches, a
wheelchair, breastfeeding, hijab, packing flat, extreme heat, snow). No
request describes the customer's body beyond a neutral fact they state
themselves, and no real brands appear.

Fields: `id`; `text`, the first user message; `occasion_group`, one of the
seven occasion labels from `data_prep/task_specs.md` section 3;
`constraint_type`, one of `none`, `practical`, `budget`, `dress code`,
`owns items`, `climate`; `with_image`, always false in this draft (the
image variants come later, once the owned-item photos exist); `turns`, 1 or
2, with a `followup` field holding the customer's second message when it is
2; and `notes`, what a good answer has to get right, written for whoever
scores the answers, human or judge. The notes are not reference answers and
are never shown to the model under test.

The grid is 7 occasions by 6 constraint types, 7 prompts per cell and 8 in
six of them, 300 in all; 60 prompts have a follow-up turn. The follow-up is
written so it makes sense whatever the first answer was ("what about
shoes", "forgot to say it's outdoors"), since the model's first answer is
not known in advance.

## vqa_open_prompts.jsonl

250 open questions about one garment in a photo. Fields: `id`; `question`;
`needs`, a list of the things the answer must mention; `type`, one of
`open`, `why`, `describe`, `compare-within-image`, `cannot-tell`; and
`category_hint`, which says what the photo has to contain for the question
to make sense. The hint is a Fashionpedia garment category in the short form
the VQA converter writes into `meta.category` (`dress`, `top`, `pants`,
`jacket`, `shirt`, `skirt`, `coat`, `shorts`, `sweater`, `jumpsuit`,
`cardigan`, `vest`, `cape`), or `any` for questions about the whole outfit,
or `a+b` for the comparison questions, which need both garments in the
same photo.

The 40 `cannot-tell` questions ask about things a photo cannot show: the
back of a garment, its lining, the fibre, the weight, the care label, the
size, the true colour under the lighting. The right answer says so and does
not guess; the `needs` field spells out that the answer may still describe
what is visible. These exist because the zero-shot VLM results in the
protocol notes show models answering questions that cannot be answered from
the image, and an open set without them would never catch that.

## Attaching images

The questions have no images yet. A later script, `attach_images.py`, will
pair each question with one photo from the held-out Fashionpedia split
(`datasets/processed/vqa/test_official.jsonl` first, the test split as a
fallback for the rare categories): for a category hint it picks an image
whose annotations include a garment of that category, for `a+b` an image
with both, for `any` any image with at least one main garment. One image
per question, a fixed seed, no image reused while unused ones remain. The
output is a processed JSONL in the usual schema, with `<image>` and the
question in the user turn and the prompt's fields copied into `meta`, so
the same validator and the same prediction format apply. The reference
answer for each question is then written by a person who looks at the
photo, as the protocol requires, and goes into the assistant turn. The
`cannot-tell` questions get checked by hand at that point: if the drawn
photo happens to show the back of the garment, the image is redrawn, not
the question.

## What never touches the teacher

Nothing in this folder is shown to the teacher model in any form: not as
a prompt, not as a few-shot example, not as a seed for paraphrasing, not
to draft reference answers, not to "check" anything. The teacher writes
training targets from the sampled scenarios and the Fashionpedia labels and
sees nothing else. The judge model, which is from a third family, sees
these prompts only at scoring time, together with the model answers and the
human references. The development set for prompt and hyperparameter work
is a separate, teacher-written file and no number from it is reported. If
a prompt from here ever leaks into a teacher job, that prompt is dropped
from the frozen set and the checksum is updated with a note.

## check_prompts.py

Validates both files and prints the counts. It checks the fields and their
allowed values, that `turns` agrees with the presence of `followup`, that
comparison questions and only they carry an `a+b` hint, that ids and texts
are unique, that no two texts share half or more of their content words
(Jaccard over words after dropping function words and the question frames,
threshold `--threshold`, default 0.5), and that no text uses the body-talk
words the guideline bans. Exit 1 on any problem. The current files pass;
at a threshold of 0.4 the closest pairs are different questions that share
one garment word and one attribute word, which is where the line should
sit.
