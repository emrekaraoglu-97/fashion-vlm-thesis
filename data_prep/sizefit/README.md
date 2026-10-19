# sizefit

Generator for the size and fit Q&A task (task 5 in `task_specs.md`). The
task is text only and fully synthetic, so this folder has no download step.

## Why a rule writes the answer

Every row's answer is computed by `rules.py`, not by a model. The customer
says a usual size or gives measurements, the chart maps sizes to measurement
ranges, and a short deterministic rule produces the size plus a reason code.
That makes every row checkable: evaluation can rerun the rule on the
structured statement stored in `meta` and compare, extract every number in
the model's answer and check it appears in the chart or the question, and
count abstentions on the rows where the right answer is to ask. None of that
works if a teacher model decides the answer, because then the "gold" size is
one model's opinion.

The rule in one paragraph. Measurements beat a usual size, since a usual size
from another brand is a guess about this chart. Measurements all in one size
give that size. Measurements in two sizes mean between sizes, and the fit
note decides the direction: stretchy, relaxed and runs-large charts go down,
everything else goes up. A measurement above the chart means nothing fits;
below the chart, same. With no usable measurements, a usual size is looked up
directly if it is in the chart's own system or in a system the chart lists
equivalents for; otherwise the rule asks for measurements rather than
converting, because conversions between systems vary by brand and the chart
is the only thing we are allowed to trust. A clean match is then moved one
size by the note (up for runs small, down for runs large, down for a relaxed
fit when the customer wants it fitted), and if that step falls off the chart
the customer is out of range. When a usual size and measurements are both
given and disagree, the measurements win and the row is flagged
`conflict: true`.

The reason codes are `in_range`, `between_sizes_up`, `between_sizes_down`,
`size_up_runs_small`, `size_down_runs_large`, `out_of_range_too_small`,
`out_of_range_too_large` and `need_more_info`. `test_rules.py` covers each
one plus the conflict flag and the awkward cases (half sizes the chart skips,
measurements two sizes apart, a fit note that would push past the end of the
chart).

Two deliberate simplifications. Customer measurements are always in the
chart's unit, because a converted number ("34 inches is about 86 cm") would
be flagged by the number-hallucination check even though it is correct; unit
conversion can be added once the metric knows how to allow it. And a partial
set of measurements is enough for a lookup (hips alone on a dress chart), so
`need_more_info` only fires when there is nothing usable at all.

## Charts

`charts.py` has twenty invented brands and twenty-five charts, typed by hand.
Size systems: US numeric, UK numeric, EU numeric, letters, waist in inches
for jeans and shorts, chest in cm for shirts, EU and US shoe sizes. Units are
cm or inches; shoe charts use foot length in cm with one decimal. Some charts
list equivalents in a second system (a UK column on a US chart), which is the
only way a usual size in another system gets converted. Fit notes are runs
true, runs small, runs large, stretchy fabric (size down if between), relaxed
fit (size down for a fitted look), or none. `check_charts()` enforces that
ranges are contiguous and increasing, so a value is inside exactly one size
or outside the chart; the generator calls it before writing anything.

The chart appears in the user turn in one fixed format:

```
Size chart for Marlo Quince shirt dress
Sizes: UK numeric. Measurements in cm.
Size | Bust | Waist | Hips | EU equivalent
6 | 78-81 | 60-63 | 84-87 | 34
8 | 82-85 | 64-67 | 88-91 | 36
...
Fit note: runs true to size.

Customer: I usually wear a UK 12 in dresses. What size should I order?
```

## Why the split is by brand

Brands are shuffled into train, val and test at roughly 70/10/20 of brands
(14/2/4 with the current twenty), and all rows of a brand go to one split.
Rows split at random would put the same chart in train and test, and a model
that memorised the chart would score well without reading it. With whole
brands held out, a test chart has never been seen, which is the thing the
protocol in `evaluation/evaluation_protocol_notes.md` section 5 asks for.
The shuffle is retried until every split contains a runs-small chart, a
runs-large chart and a chart whose note leaves a clean match alone, because
with two to four brands per split a random draw often misses a code
entirely. The assignment is written to `brand_split.json`.

`eval_edge_cases.jsonl` is drawn from the test brands only, with the eight
reason codes equally represented (50 each by default). The main files are
sampled with scenario weights that put about 40 percent of rows on edge
cases: between sizes, out of range, missing information, conflicting
information.

## What a record looks like

Each record is the usual three-turn `messages` list (system, user,
assistant) with `task: "sizefit"`, `source: "synthetic_charts"` and a
`meta` object:

```
brand, garment, system, unit, fit_note   which chart
scenario                                 which sampler produced the row
reason_code                              one of the eight codes
correct_size                             the label, or null for out of range and need_more_info
base_size                                the size before the fit note moved it, if any
conflict                                 usual size disagreed with measurements
statement                                the structured customer input: usual, measurements, wants_fitted, extra
```

`statement` is there so evaluation can recompute the answer with
`rules.recommend` without parsing the prose.

## Running it

```bash
python data_prep/sizefit/test_rules.py
python data_prep/sizefit/generate.py --out datasets/processed/sizefit \
    --train-rows 3000 --val-rows 300 --test-rows 600 --edge-rows 400 --seed 0
python data_prep/validate_jsonl.py --root datasets/processed --task-field \
    datasets/processed/sizefit/*.jsonl
```

The generator prints the brand split and the reason-code counts per file.
`datasets/processed/` is gitignored, so only the code is committed and the
files are regenerated from the seed.

## What is still templated

The customer statements and the answers come from a handful of phrasings per
reason code, picked at random. That is enough for the rule to be learnable
and for every number to be traceable, but a student trained on this alone
will learn the templates, and the FashionVQA result (accuracy drops a lot on
hand-paraphrased questions) says that is exactly what to expect. The next
milestone has a teacher model paraphrase both the customer statement and the
answer while keeping every number and size label unchanged, with a check
that reruns the rule and the number extraction on the paraphrased text. A
200-row subset of the test file is to be paraphrased by hand so template and
paraphrased accuracy can be reported separately. Neither step is done here.
