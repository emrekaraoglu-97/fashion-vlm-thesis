# review

Hand checks of generated rows. The protocol says a sample of every generated
set gets read by a person before it is used, and this folder is where that
happens and where the record of it is kept.

## How a review is done

`sample_for_review.py` draws rows from a processed JSONL into a CSV. The
seed is fixed so the same sample can be drawn again, and the rows are written
in file order. The id column is the record's own top-level `id` when it has
one, otherwise the 0-based line number, which is the same rule the metric
scripts use.

```
python3 evaluation/review/sample_for_review.py datasets/processed/sizefit/test.jsonl --n 50 --seed 0 --out evaluation/review/sizefit_test.csv
```

The CSV opens in a spreadsheet. The first four columns are read-only context:
`id`, `user` (the user turns, with earlier assistant turns labelled in a
multi-turn dialogue), `images` (paths, separated by semicolons) and `answer`
(the last assistant turn, the thing being judged). The reviewer fills the
last three:

`ok` takes one of `ok`, `fix` or `drop`. `fix` holds the replacement answer
when the verdict is fix, and stays empty otherwise. `note` says why a row was
dropped or fixed, in a few words; it is also where to record anything odd
about a row that was kept.

Then the file goes back through `apply_review.py`:

```
python3 evaluation/review/apply_review.py evaluation/review/done/sizefit_test.csv datasets/processed/sizefit/test.jsonl --out datasets/processed/sizefit/test_reviewed.jsonl
```

That writes only the reviewed rows: ok rows unchanged, fix rows with the
last assistant turn replaced, drop rows left out. Every kept row gets
`meta.review` with the verdict, the note, the CSV it came from and, for a
fix, the answer that was replaced, so nothing is lost. It prints how many
were kept, dropped and corrected and lists the drop reasons from the note
column. A blank verdict, a verdict other than the three words, a fix with no
text, an ok or drop with fix text, an unknown or repeated id, or an answer
column that no longer matches the JSONL all stop the script with an error
rather than being skipped. The last one catches the case where the JSONL was
regenerated after the sample was drawn, since the line numbers would then
point at different rows.

Spreadsheets save CSV in various ways; the scripts read and write UTF-8 with
or without a byte-order mark and treat `\r\n` the same as `\n`, so saving as
"CSV UTF-8" from any of the usual programs is fine. Keep the four context
columns as they are.

## Filled CSVs are part of the record

A finished CSV is committed under `evaluation/review/done/`, named after the
file and date it came from (`sizefit_test_2026-11-30.csv`). The numbers in
the thesis (how many rows were read, how many were wrong and why) come from
these files, so they are not thrown away after the fix is applied.

## Closed tasks: a wrong label is a drop, not a fix

On vqa, compat, style and sizefit the metric scripts score against the
label in `meta` (`meta.answer`, `meta.attribute_names`, `meta.label`,
`meta.correct_size`, and so on), not against the assistant text. If a row's
label is wrong, rewriting the answer text leaves the label wrong and the
row would still score a correct prediction as a miss. So on those tasks
`fix` is only for wording (a clumsy sentence, a grammar slip) where the
label and the answer agree, and anything where the label itself is wrong is
a `drop` with the reason in the note. A pattern in the drop reasons is a bug
in the converter and gets fixed there, after which the sample is drawn
again. On advice, where the answer text is the target, fix means fix.

## Dry run

`dry_run/` holds the two CSVs used to test the scripts on 20 rows of
`sizefit/test.jsonl` and 20 of `vqa/val.jsonl` (seed 0). The sizefit
verdicts are real: I checked every recommendation against its chart, all 20
sizes are right, one sentence was reworded (id 497) and one row was dropped
because the ride-along height and weight do not fit its measurements (id
597; a 62 cm waist next to 5'1'' and 195 pounds). The VQA verdicts are not
a review, because the Fashionpedia images were not on disk when the run
was made; the notes say so. Both outputs pass `validate_jsonl.py` and the
reworded sizefit row still scores correctly in `metrics/sizefit.py`.
