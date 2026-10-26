# metrics

The closed-form half of the evaluation protocol in
`evaluation/evaluation_protocol_notes.md`: everything that can be scored by
matching the model's text against a label, a rule or a human annotation.
Standard library only. The judge-based scoring for open-ended answers
(the VQA open set, the compatibility explanations, the styling advice, the
reasoning check on size answers) is a separate piece that does not exist
yet; nothing here calls a model.

One script per task plus `report.py`, which runs whichever of them match
the files it is given and prints one table. `fake_predictions.py` is the
test: it builds prediction files with known flaws and checks the scripts
report exactly those flaws.

## Prediction format

One JSONL per run, one line per answered record:

```json
{"id": 12, "prediction": "Order the M. Your chest of 39 inches ...", "task": "sizefit"}
```

`prediction` is the model's text as decoded, nothing stripped. `task` is
optional and only checked against the gold file's `task` field. `id` is
optional too. Without it, the k-th line of the prediction file goes with the
k-th record of the gold file, so a run that answers every record in order
needs no ids at all. With it, the id is the gold record's own top-level
`id` if the gold file has one, and otherwise the record's 0-based line
number. A file uses one convention throughout; mixing lines with and without
ids is an error, as is an id that matches no record or appears twice. A gold
record with no prediction scores as an empty answer and the count of those
is printed and written to the JSON, because a run that silently dropped
rows should not look like a run that answered them.

The gold files are the processed JSONL (`messages` plus `meta`) that the
`data_prep` converters write. Every script reads what it needs from the user
turn and from `meta`, never from the assistant turn, except `style.py` when
`meta` has no labels (see below).

## Running

```bash
python evaluation/metrics/sizefit.py datasets/processed/sizefit/test.jsonl runs/lora_seed0/sizefit.jsonl
python evaluation/metrics/report.py \
    --run datasets/processed/sizefit/test.jsonl runs/base/sizefit.jsonl runs/lora/sizefit.jsonl \
    --run datasets/processed/fashionpedia_vqa/test.jsonl runs/base/vqa.jsonl runs/lora/vqa.jsonl \
    --bootstrap 1000 --json results/closed_form.json
python evaluation/metrics/fake_predictions.py
```

Every task script takes a gold file and one or two prediction files, with
`--json` to write all numbers, `--bootstrap N` for a 95 percent interval on
the main metric by resampling test items, and `--show-errors N` to print
the first N rows it scored wrong with what it parsed. Two prediction files
on the same gold give the difference with a paired bootstrap interval, the
same items resampled for both runs. `report.py` takes any number of `--run
GOLD PRED [PRED2]` groups, reads the task from the gold records, prints one
summary table (main metric, interval, a few headline numbers) and writes a
JSON with every number each script computes, so the thesis tables can be
generated from it without rerunning. `--details` also prints each task's
own tables.

## sizefit.py

Main metric: row accuracy. A row is right when the answer recommends the
`meta.correct_size`, or, on `out_of_range` rows, says nothing fits, or, on
`need_more_info` rows, asks for more. Everything is also broken down by
`meta.reason_code`.

The chart is parsed from the user turn: the ordered size labels are the
first cell of each table row, the system (US, UK, EU or none) comes from the
`Sizes:` line, and any `... equivalent` or `Letter size` column is kept as
an alias map. A size mention in the answer is an optional system prefix
plus a label (`EU 40`, `40`, `size 10`, `M`, `7.5`), with word forms
(`Medium`, `extra large`) accepted on letter charts. Numbers that are part
of a range (`38-40`) or followed by a unit (`25.0 cm`, `183 cm`) are not
size mentions. The recommended size is the first mention that sits in a
recommending clause: a verb before it (order, go with, take, recommend,
suggest, pick, go up to, size down to, `Recommended size:`) or a phrase
after it (`is the right choice`, `is the one to order`, `should fit`),
and not preceded by `not`, `rather than`, `instead of`, `under` and so
on in the same clause. A mention in an alias system (`UK 12` on a US chart)
is mapped through the equivalent column. If no mention has a cue, the
answer is checked for a nothing-fits phrase, then for an ask-for-more
phrase (or a question mark next to a measurement word), and only then does
the first bare chart label count, flagged as a fallback pick in the output.

From that come exact-size accuracy, the off-by-one rate with its direction
(too small or too large, as fractions of the rows that have a correct
size), the off-by-more rate, the abstention rate on `need_more_info` rows
and the false-abstention rate on all others, the decline rate on
`out_of_range` rows and the false-decline rate elsewhere, and the number
hallucination rate: every number and letter-size token in the answer is
normalised (`25.0` and `25` are the same) and checked against the set of
tokens in the user turn, which is the chart plus the customer statement; a
row with any unsupported token counts as hallucinated. The ten most common
unsupported tokens are printed, which is the quickest way to see whether
the model is inventing measurements or just writing "1" for "one size".

## vqa_closed.py

Main metric: accuracy over all rows. Closed attribute questions, yes/no
questions and comparatives are scored differently and each gets its own
block, plus breakdowns by `meta.question_type` and `meta.group`.

Closed questions. Text is normalised by lowercasing, turning punctuation,
hyphens and brackets into spaces and dropping `a`, `an`, `the`, so `Peter
pan (collar).`, `peter-pan collar` and `the peter pan collar` are one
string. The gold values come from `meta.attribute_names`, one accepted set
per value: every comma synonym of the raw name (`velvet, velveteen,
velour`), with and without the bracketed noun (`peter pan collar` and
`peter pan`), plus the pretty form from `meta.answer`. A prediction matches
a value when it equals one of the spellings, or when a spelling appears as
a whole-word sequence inside it and the prediction has at most 20 words
(`--max-words`). To stop `above the knee length` being credited as `knee
length`, every attribute spelling in the gold file is collected as a
vocabulary and a term found inside a longer term that is also found is
discarded. Multi-valued answers (`a-line and wide leg`) are scored as a
set: any-match (at least one value found), all-match (every value found,
the number that counts as correct) and strict (all found and no other
vocabulary term of the same group found, which is the nearest thing to set
equality the parser can see).

Yes/no questions, POPE style. The answer is `yes` or `no` if its first word
is one of them, otherwise whichever of the two appears as a word, and
unparsed if both or neither do. Accuracy, precision, recall and F1 with
`yes` as the positive class, the yes rate (unparsed counts as not yes), and
the unparsed count. On a balanced set a yes rate far from 50 percent is the
hallucination signal.

Comparatives. The two category nouns are in `meta.categories`; the one
named first in the answer (singular or plural) is the pick, and it is right
when it equals `meta.answer`. The gold answers name both garments but the
picked one first, so this rule scores them 100 percent.

## compat.py

Rating rows (`meta.variant == "rating"`). A 1 to 5 rating is read from the
answer, trying in order: a number at the very start, `4/5` or `4 out of 5`,
a number after `rate`, `rating`, `score` or `give it`, then a bare digit
that is not `Item 1` or part of `1 to 5`. Half steps (`4.5`) are kept. An
answer with no rating is scored as 3, a coin flip, and counted. AUC against
`meta.label` is computed by rank (Mann-Whitney with average ranks for ties,
no numpy), together with accuracy at a threshold of 3.5 (rating above 3.5
means compatible) and the rating distribution per label, which shows
whether the model uses the whole scale or sits on 3 and 4. Main metric: AUC.

Fill-in-the-blank rows (`meta.variant == "fitb"`). The letter is read from
the start of the answer (`B`, `C.`, `(D)`), after a cue (`option C`,
`candidate B`, `the answer is D`), or standing alone before punctuation;
`A` followed by a word is taken as the article unless nothing else turns
up. Accuracy against `meta.answer_letter`, the unparsed count, and how
often each letter was picked. Main metric: accuracy. A gold file with both
variants reports both and uses AUC as the main metric.

Position sensitivity. `--second GOLD PRED` takes a run on the same
questions with the candidates in another order (the converter's `--seed`
does that) and matches rows by `meta.index`. Each letter is mapped to the
item it stood for in that run, and the script reports how often the model
picked the same item, how often the same letter, and how often it was
right in both runs or in one only. Same item high and same letter low is a
model that reads the candidates; the reverse is a model with a favourite
letter.

## style.py

The answer is shaped `Style: X. Occasion: Y. <sentence>`. Each field is
read from its tag and matched against the fixed lists in `task_specs.md`
section 3 (the 26 October revision with vintage/retro and outdoor/active;
the lists are copied at the top of `style.py` and have to be kept in step
with the spec, and at the time of writing `data_prep/teacher/jobs.py`
still has the older lists): an exact match, either half of a slashed label
(`athleisure` for `sporty/athleisure`), a short alias table (`boho`,
`office`, `gym`, `wedding guest`), or the label inside a longer value. A
label from an older version of the list is unparsed, not mapped. The
optional season field the spec mentions is not scored. If the tag is
missing, the first list entry named anywhere in the answer is taken and
the row is counted under "no field tag". Gold labels come from
`meta.style` and `meta.occasion`; a gold file without them has its
assistant turn parsed by the same code. Accuracy and macro-F1 per field
(mean F1 over the labels that occur in gold or predictions, so an empty
class does not drag the mean down), both-fields accuracy, and a confusion
matrix per field with numbered columns and a `none` column for unparsed
answers. Main metric: style accuracy. Occasion is scored single-label
here, matching the current task spec; if the protocol's multi-label
occasion goes ahead the scorer needs a per-label F1 block.

## report.py and the JSON

The JSON has one entry per run with `task`, `gold`, `pred`, `n`,
`missing_predictions`, `main` (name, value, interval) and the task's full
`metrics` object, plus one `comparisons` entry per `--run` with two
prediction files (difference and paired interval). The bootstrap resamples
test items with replacement; the paired version draws one set of indices
and applies it to both runs. Intervals are the 2.5th and 97.5th
percentiles. The seed is fixed (`--seed`) and stored in the JSON.

## What fake_predictions.py checks

Sizefit against the real test file: a copy of the gold answers scores 100
percent on every metric with zero hallucination and zero unparsed rows;
then 20 percent of the rows that have a size are shifted one step (up
where the chart allows, else down) and 10 percent of all rows get a
sentence with an invented number, and the script asserts exact accuracy
80.0, off-by-one 20.0 with the up and down counts it produced, row accuracy
85.5 and hallucination 10.0. VQA against the Fashionpedia fixture output: a
gold copy scores 100 percent; flipping the negative yes/no rows to "yes",
giving up on three closed questions and naming the other garment in the
comparative gives the F1, yes rate and accuracies worked out by hand; and
thirteen normalisation cases cover brackets, hyphens, articles, synonyms,
the containment rule and the word cap. Compat against the Polyvore fixture
output: AUC 1.0 on the gold copy, 0.75 and 0.5 on two hand-built runs, the
rating distribution, letter parsing, and position sensitivity against a
reshuffled copy of the FITB file. Style against an eight-row fixture built
in the script. Finally `report.py` runs over all of it with a bootstrap and
the JSON is checked for intervals and comparisons. Prediction files go to a
temporary folder unless `--keep DIR` is given.

## Known limitations of the parsing

All of this is pattern matching on free text and it was tuned on the
templated gold answers plus a few dozen phrasings I made up. Things it
will get wrong:

The sizefit cue list is finite. An answer that recommends a size with a
verb not in the list ("I'd lean towards the M") falls through to the
fallback, which takes the first chart label in the text; the fallback
count is printed so a run where it fires often can be looked at by hand.
An answer that hedges between two sizes with a cue on each ("take the M,
or the L if you want it loose") scores the first. A bare number that
equals a chart label is read as that label even if the model meant another
system ("size 10" on a US chart when the customer gave UK 10). The
nothing-fits and ask-for-more phrase lists are the same kind of guess, and
an answer that both asks a question and recommends a size is scored as a
recommendation. The hallucination check is mechanical: "1" for "one size
up", a converted unit ("34 inches is about 86 cm") or a sum the model did
itself all count as unsupported numbers, which is the intended strictness
of the protocol but means the rate is an upper bound on invented
measurements. Lowercase single letters (`m`) are never sizes.

The VQA closed scorer credits a hedged answer that lists the right label
among others (all-match passes, strict fails), and negation is not
understood: "not plain, striped" matches `plain`. The containment rule
only knows spellings that occur in the gold file's own `meta`, so a
qualifier the gold file never uses cannot be caught. Answers longer than
the word cap only count when they equal the label exactly. Yes/no parsing
goes by the first word, so an answer that opens with "No" and then
concedes "yes" is a no; an answer with neither word, or with both and
neither first, is unparsed and scored wrong.

The rating parser takes the first number it can justify; an explanation
that mentions another digit before the rating ("the 3 items clash, so 1")
is read as 3. A letter answer that discusses the candidates by letter
before choosing ("B is too formal; go with C") is read as B. Position
sensitivity needs `meta.index` in both files.

Style matching is by label name and alias; a model that invents a label
outside the list is unparsed, not mapped to the nearest one, and a field
value naming two labels ("classic with preppy touches") takes the first.

None of these scripts judge whether an explanation is consistent with the
size, grounded in the image, or preferable to another answer. That is the
judge-model layer from the protocol notes, to be written separately with
its own agreement study.
