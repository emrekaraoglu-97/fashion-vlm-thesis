# teacher

Scripts that send the prompts in `prompts.md` to a teacher model and turn
the replies into training rows. Which model is the teacher is still open
(question 3 for Meysam), so the model sits behind a small interface and
nothing here needs a particular vendor's SDK. Nothing was run against a real
API from the machine I wrote it on; the pipeline was tested end to end with a fake backend
and the HTTP backends were checked against a local mock server.

`client.py` has the backends. `jobs.py` has one function per job that turns
a source row into the messages to send and a parser for the reply.
`run.py` runs one job over a JSONL file with caching and resume.
`check_numbers.py` is the number and size guard for the sizefit paraphrases.

## Running a job

```bash
python data_prep/teacher/run.py --job sizefit_paraphrase \
    --in datasets/processed/sizefit/train.jsonl \
    --out datasets/processed/sizefit/train_paraphrased.jsonl \
    --backend openai_compatible --model gpt-4o-mini --limit 20 --dry-run
```

`--dry-run` prints the first three prompts in full, the number of calls the
run would make (after subtracting rows already in the output and replies
already in the cache), the rows that cannot even be built, and the average
prompt size. Drop the flag to run; drop `--limit` to run the whole file.
Jobs that send images need `--image-root`, the folder the rows' image paths
are relative to, the same folder the validator gets as `--root`.

The jobs, with what goes in and what comes out:

`compat_explanation` reads the compatibility rating rows from
`polyvore/to_jsonl.py` (`meta.variant: "rating"`). The teacher sees the item
images, the titles when the row has them, the label and the drawn rating,
and writes the explanation. The assistant turn becomes `5/5. <explanation>`
and `meta.needs_explanation` flips to false. Image root is `datasets/raw`.

```bash
python data_prep/teacher/run.py --job compat_explanation \
    --in datasets/processed/polyvore_nondisjoint/compat_train.jsonl \
    --out datasets/processed/polyvore_nondisjoint/compat_train_explained.jsonl \
    --image-root datasets/raw --backend openai_compatible --model <name>
```

`vqa_open` reads one row per Fashionpedia garment, written by
`fashionpedia/make_teacher_inputs.py` to
`datasets/processed/teacher_inputs/vqa_open_<split>.jsonl`. The format is
`{"id", "image_id", "images": [path], "category", "attributes": {group:
[attribute names]}, "source", "split"}`. Each call returns one open and one
why question, so one input row becomes two vqa rows with `source:
"fashionpedia_teacher"` and `meta.question_type` open or why. The job does
not copy the input's `split`, so run it once per input file and write to
`datasets/processed/vqa_open/<split>.jsonl`, which is where `package.py`
looks. Image root is `datasets/processed`.

```bash
python data_prep/teacher/run.py --job vqa_open \
    --in datasets/processed/teacher_inputs/vqa_open_train.jsonl \
    --out datasets/processed/vqa_open/train.jsonl \
    --image-root datasets/processed --backend openai_compatible --model <name>
```

`style_label` reads `{"id", "images": [path], "source", "meta": {...}}`, one
per full-outfit photo, from the same script's
`style_label_<split>.jsonl`, and writes a style row whose assistant turn is
`Style: x. Occasion: y. <justification>`. `meta` is carried through, so the
split and the `audit` flag on the 300 hand-check rows survive.
`meta.confidence` is kept; the packaging step holds the low ones out of
training, as `prompts.md` says, so nothing is dropped here. Output goes to
`datasets/processed/style/<split>.jsonl`, the same command with the job and
paths changed.

`advice_dialogue` reads the scenarios from `advice/make_scenarios.py`. A
scenario's `turns` is read as the number of exchanges, customer then
stylist, so a 3-turn dialogue is six messages and always ends on the
stylist, which the validator requires. The prompt contains only the facts
in the scenario's `says_first` and `says_later`, and the parser rejects a
dialogue in which the stylist uses something only the customer can know
before the customer has said it (`prompts.md` section 4;
`test_advice.py` has the cases). Scenarios with `with_image: true` and no
`image` path are written as text-only dialogues and marked
`image_dropped`, since the pool of photos was never built. The output row
carries the stylist persona as its system turn and the whole scenario in
`meta`.

`sizefit_paraphrase` reads the sizefit rows and rewrites the customer
statement and the answer. The chart text is never sent back by the model;
the original chart is kept and only the two texts are replaced. Every
number and size token in the rewrite must already be in the original user
turn or answer, and the `meta.correct_size` label must still be in the
rewritten answer; otherwise the row is a failure.

## Backends and environment variables

`openai_compatible` posts to `{TEACHER_BASE_URL}/chat/completions` with
`Authorization: Bearer {TEACHER_API_KEY}` (falls back to `OPENAI_API_KEY`).
The default base URL is OpenAI's; for a local vLLM server it is something
like `http://localhost:8000/v1`, for Ollama `http://localhost:11434/v1`,
and most hosted providers document their own. JSON jobs send
`response_format: {"type": "json_object"}`; if a server rejects that, pass
`--no-response-format` and the prompt alone has to do the work (the
parsers strip code fences either way).

`fake` makes no network calls. It answers from the prompt text, which is
enough for the parsers to accept the reply and for the number check to
pass, so the whole pipeline can be run here. `--fake-fail-every 7` makes
every seventh reply garbage to see the failure counting work.

All backends use urllib and read keys from the environment, so the
training machine needs nothing installed beyond Python. Retries happen on
429 and 5xx (and on dropped connections) with backoff doubling from one
second up to a minute, honouring `Retry-After`, `--max-retries` times
(default 6); after that the run crashes, and restarting resumes.
`--temperature` defaults per job (`jobs.TEMPERATURE`: 0 for labels, 0.7 to
0.8 for text); `--max-tokens` defaults to 1024. `--workers N` keeps N
calls in flight; the output and the cache are only touched from the main
thread.

## Cost

The planned sizes and the calls they take. The vqa job gets two questions
per call, so 30k questions are 15k calls.

```
job                  rows     calls   images/call
compat_explanation   20,000   20,000  3.5
vqa_open             30,000   15,000  1
style_label          10,000   10,000  1
advice_dialogue       2,000    2,000  1/6
sizefit_paraphrase    4,000    4,000  0
total                        51,000
```

Cost is calls times tokens per call times price per token, summed over
jobs:

```
cost = sum over jobs of  calls x (tokens_in x P_in + tokens_out x P_out) / 1e6
tokens_in = prompt text tokens (about prompt characters / 4) + images x tokens per image
```

where P_in and P_out are the model's prices per million tokens. The text
part of `tokens_in` comes from `--dry-run`, which prints the average prompt
size: about 220 tokens for sizefit, 250 for advice, 150 to 200 for the
image jobs. Tokens per image depend on the model and the resolution sent;
a 512 by 512 image is a few hundred tokens on the current APIs and the
pricing page of the chosen model has the formula. `tokens_out` is a guess
until the twenty-row calibration run, after which the real number is
printed at the end of every run (the summary adds up the usage fields the
APIs return).

With 350 tokens per image and output lengths of 80 (compat), 120 (vqa), 60
(style), 600 (advice) and 150 (sizefit) tokens, the whole plan is roughly
42 million input tokens and 6 million output tokens, so

```
cost  ~  42 x P_in + 6 x P_out
```

in whatever currency P is quoted in. A model priced at 0.15 and 0.60 per
million comes to about 10; one at 3 and 15 comes to about 215. Images are
most of the input bill, and the compat job alone is two thirds of it, so
sending the item images downscaled is the first thing to try if the number
is too high. At three seconds a call the full plan is about 43 hours
sequential or five to six with `--workers 8`.

## Resuming and caching

`run.py` appends one line to `--out` per finished row and flushes it at
once, so a crash or a Ctrl-C loses at most the calls in flight. On
start it reads the output, collects `meta.teacher.source_id`, and skips
every input row whose id is already there. The id is the row's `id` or
`scenario_id`, the source file and line for compat rows, and a hash of the
row for anything else (sizefit rows have no id). A second input row with
the same id is skipped and counted.

Every raw reply goes into a sqlite file, `teacher_cache.sqlite` next to the
output unless `--cache` says otherwise, keyed by a hash of the backend,
model, job, temperature, max tokens, the messages and the bytes of the
images. A rerun with the same prompt and settings therefore makes no calls,
and the same cache serves every job and output file in that folder. The
key is on image bytes rather than paths so a moved dataset still hits. Any
change to a prompt or a setting is a new key and a new call, which is the
right thing, since the reply would differ.

Failures are not written to the output, so they are retried on the next
run. A reply the parser rejected is still cached, so after a parser fix the
retry is free; to get a fresh reply instead, run again with
`--ignore-cache`, which, after the resume skip, only hits the rows that
failed. Each run writes its failures to `<out>.failures.jsonl` (id, reason,
detail and the raw reply) and prints a count per reason at the end:

```
done in 0.0 min: 20 rows processed, 18 rows written to .../sizefit_val_paraphrased.jsonl, 20 calls, 0 from cache
2 failures, written to .../sizefit_val_paraphrased.failures.jsonl:
  2 x not valid json
```

The parsers are strict: exactly the expected JSON keys, labels from the
fixed lists only, the right number of dialogue messages with alternating
roles, questions ending in a question mark, at most one question from the
stylist, no new numbers in a sizefit rewrite. Strict is cheap here because
the reply is already paid for and cached, while a bad row that gets into
training costs a retraining run.

Every output row has `meta.teacher` with the backend, model, job, the
source row's id and the request hash, so a row can be traced to its cached
reply and the model that wrote it survives into the packaged data.

## Checking the sizefit rewrites again

```bash
python data_prep/teacher/check_numbers.py \
    --original datasets/processed/sizefit/train.jsonl \
    --rewritten datasets/processed/sizefit/train_paraphrased.jsonl
```

pairs rows by `meta.teacher.source_id` and prints every rewrite that
introduced a number or size token, exit code 1 if any did. The sizefit job
runs the same check per row before writing, so this is a second look, for
example after editing rows by hand. Tokens are numbers (a range `28-29`
counts as 28 and 29), letter sizes from XXS to 4XL, `US 10`-style
system-plus-number pairs, and the words small, medium and large, which
count as S, M and L. What it cannot see is "take the M" turning into "take
the L" when both are on the chart; that is why the job also checks the
label itself.

## What was tested

With the fake backend: 20 rows of `sizefit/val.jsonl` (run three times,
with two forced failures, resume, then `--ignore-cache` to regenerate the
two), 20 rows of `advice/scenarios_train.jsonl` (two scenarios wanted an
image and failed as they should; a second run with an image path attached
produced the two image rows), the three compat fixture rows, and small
vqa_open and style_label inputs built from the Fashionpedia fixture. Every
output passed `validate_jsonl.py --task-field`, and `check_numbers.py`
found nothing in the paraphrases. The HTTP backend was run against a
local mock that returned 429 twice before answering, which checked the
request rendering with base64 images, the retry wait and the token totals.
