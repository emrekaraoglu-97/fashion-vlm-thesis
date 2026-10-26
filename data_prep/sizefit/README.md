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
is the only thing we are allowed to trust. A customer who names two usual
sizes ("I'm a 10 or a 12") is looked up the same way and then treated like
measurements that land in two sizes, so the note picks the direction and the
default is up; if the pair straddles the end of the chart and the direction
points off it, the customer is out of range. A clean match is then moved one
size by the note (up for runs small, down for runs large, down for a relaxed
fit when the customer wants it fitted), and if that step falls off the chart
the customer is out of range. When a usual size and measurements are both
given and disagree, the measurements win and the row is flagged
`conflict: true`. Height, weight and bra size are not chart measurements and
the rule ignores them, so a customer who gives only those gets
`need_more_info`.

The reason codes are `in_range`, `between_sizes_up`, `between_sizes_down`,
`size_up_runs_small`, `size_down_runs_large`, `out_of_range_too_small`,
`out_of_range_too_large` and `need_more_info`. Two usual sizes did not need a
code of their own: the answer is a between-sizes code, and `meta.scenario`
plus the `usual_between` key in `meta.statement` say where it came from.
`test_rules.py` (67 tests) covers each code plus the conflict flag and the
awkward cases (half sizes the chart skips, measurements two sizes apart, a
fit note that would push past the end of the chart, a pair of usual sizes
with one past the end, two usual sizes that share one alias cell).

Three deliberate simplifications. Customer measurements are always in the
chart's unit, because a converted number ("34 inches is about 86 cm") would
be flagged by the number-hallucination check even though it is correct; unit
conversion can be added once the metric knows how to allow it. A partial
set of measurements is enough for a lookup (hips alone on a dress chart), so
`need_more_info` only fires when there is nothing usable at all. And a bra
size is never converted to a bust circumference, since band plus cup maps to
inches differently from one brand to the next; the answer asks for the tape
measure instead.

## Calibration against real data

The customer side was recalibrated on 26 October against the ModCloth and
RentTheRunway review data (`datasets/analysis/fit_data.md`). That note says
what real customers write: nearly all give height, in feet and inches; nine
in ten give a bra size; two thirds on ModCloth give hips alone and under one
percent give bust, waist and hips together; "between sizes" is said by naming
both sizes; and a fifth of customers are size 18 and up while both files
bottom out at size 0. The changes that came out of it: a `usual_between`
scenario, height and weight riding along on ordinary statements (not only on
the no-information rows) with the height range moved to 150 to 183 cm, bra
size as a statement element, three plus-size charts, out-of-range draws
skewed above the chart, and partial measurements made the majority form.
Nothing from the two datasets is copied into any row.

## Charts

`charts.py` has twenty-three invented brands and twenty-eight charts, typed
by hand. Size systems: US numeric, UK numeric, EU numeric, letters, waist in
inches for jeans and shorts, chest in cm for shirts, EU and US shoe sizes.
Units are cm or inches; shoe charts use foot length in cm with one decimal.
Some charts list equivalents in a second system (a UK column on a US chart),
which is the only way a usual size in another system gets converted. Fit
notes are runs true, runs small, runs large, stretchy fabric (size down if
between), relaxed fit (size down for a fitted look), or none. The last three
brands are plus-size lines: a US 14 to 24 dress with UK equivalents to 28, EU
42 to 54 trousers, and an S to 3XL sweatshirt. They exist so that a size 18
customer is sometimes inside a chart and so that out-of-range rows above a
chart are not all at US 16. `check_charts()` enforces that ranges are
contiguous and increasing, so a value is inside exactly one size or outside
the chart; the generator calls it before writing anything.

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
(16/2/5 with the current twenty-three), and all rows of a brand go to one split.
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
sampled with scenario weights, and the generator prints the realised
scenario counts and the share of rows on edge scenarios (between sizes, two
usual sizes, half sizes, out of range, a system the chart cannot read,
missing information, conflicting information).

The first version of this README said about 40 percent of rows were edge
cases; the measured share in the train file was 49. The cause was the
sampler: it drew a chart and then a scenario, and a scenario the chart could
not produce (alias on a chart with no equivalents, fitted on a chart that is
not relaxed, half sizes off a shoe chart) was redrawn into any scenario,
which quietly moved weight from the plain scenarios to the edge ones. The
sampler now draws the scenario first and then a chart that supports it, so
the realised shares track the weights. I set the weights so the train file
lands at 43 percent, which is where I wanted it: real purchases come back
not fitting 26 to 31 percent of the time (fit_data.md), so anything above
that is an oversampling choice for teaching the rule, and 40 to 45 is enough
of one with the edge file balancing the codes on top. The val and test files
come out at 45 and 39 percent on their smaller draws.

## Scenarios and statement elements

A scenario builds the customer's side of one row. `usual` and
`measurements` are the plain lookups; `alias` is a usual size in a system
the chart gives equivalents for; `both_agree` gives a usual size and
measurements that agree; `fitted` adds a fitted-look preference on a
relaxed chart; `between` draws measurements in two neighbouring sizes;
`usual_between` names two neighbouring usual sizes, in the chart's system or
an alias system, and one time in seven a pair that straddles the end of the
chart ("a 16 or an 18" on a chart that stops at 16); `half_size` is a shoe
size the chart skips; `out_of_range_measurements` and `out_of_range_usual`
draw past the chart, above it three times in four; `wrong_system` is a usual
size (one in five times a pair) in a system the chart cannot read;
`no_info` gives nothing, or only height and weight, or only a bra size, or a
measurement the chart does not use; `conflict` gives a usual size and
measurements that disagree.

On top of whatever the scenario built, height rides along on one row in
five, weight on about a third of those, and a bra size on one row in ten on
charts with a bust column (only when bust was not measured). Height is in
feet and inches on every inch chart and on half the metric ones, with the
loose punctuation real reviews use (5'5", 5'5, 5 ft 5 in); the range is 150
to 183 cm against a real p10 to p90 of 157 to 175. Weight is 45 to 110 kg or
100 to 240 lbs. Bra sizes are band 30 to 40 with cups A to DD. The rule
ignores all three, and the point of having them is that the model sees them
next to usable input and learns that height is not a reason to ask for more.

Realised distribution in the train file (3,000 rows, seed 0). Scenarios:
measurements 22.7 percent, usual 21.1, between 10.7, alias 6.1,
out_of_range_measurements 5.8, usual_between 5.6, no_info 5.2, wrong_system
4.7, conflict 4.7, out_of_range_usual 4.5, both_agree 4.2, fitted 2.7,
half_size 2.1. Reason codes: in_range 38.0 percent, size_down_runs_large
11.1, between_sizes_up 10.9, out_of_range_too_large 10.0, need_more_info
9.9, size_up_runs_small 9.6, between_sizes_down 6.9, out_of_range_too_small
3.5. Statement forms: measurements only 41.5 percent, usual size only 38.6,
both 8.9, two usual sizes 6.7, neither 4.3. Height is on 21.3 percent of
rows (403 of 639 in feet and inches), weight on 7.1, a bra size on 3.6. On
charts with more than one column, 66 percent of the plain measurement rows
give a subset of the columns and 55 percent of all measurement rows do.
Out-of-range rows that are not caused by a fit-note shift fall above the
chart 78 percent of the time. The `usual_between` rows resolve to
between_sizes_up 89 times, between_sizes_down 65, out_of_range_too_large 11
and in_range 4 (two labels in one alias cell).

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
statement                                the structured customer input: usual, usual_between,
                                         measurements, wants_fitted, extra
```

`statement.usual` is `[system, label]`, `statement.usual_between` is
`[system, label, label]` (never both), `measurements` is `{name: value}` in
the chart's unit, and `extra` holds what the rule ignores: `height_cm` or
`height_ft_in` as `[feet, inches]`, `weight_kg` or `weight_lb`, and
`bra_size` as a string like `34D`. `statement` is there so evaluation can
recompute the answer with `rules.recommend` without parsing the prose; after
every regeneration I rerun the rule on all 4,300 rows and check that every
number token in every answer appears in the user turn, which is the same
check `evaluation/metrics/sizefit.py` applies to model output.

## Running it

```bash
python data_prep/sizefit/test_rules.py
python data_prep/sizefit/generate.py --out datasets/processed/sizefit \
    --train-rows 3000 --val-rows 300 --test-rows 600 --edge-rows 400 --seed 0
python data_prep/validate_jsonl.py --root datasets/processed --task-field \
    datasets/processed/sizefit/*.jsonl
```

The generator prints the brand split and, per file, the reason-code counts,
the scenario counts and the edge share.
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
