# Milestones

Rewritten 26 October 2026 for a January defence. The FIB regulations
(`references/normativa-tfe-fib-ca.pdf`) set two formal milestones for the MAI
master thesis: a follow-up report the supervisor must approve, due in
mid-December for the first-semester turn (15 Dec last year), and the final
report delivered one week before the defence, which is in the last week of
January (27 to 30 Jan last year). Exact 2026-27 dates to be confirmed on Racó.
Working assumptions: follow-up report 15 Dec 2026, report delivered 20 Jan
2027, defence 26 to 29 Jan 2027. Thirteen weeks from today.

The regulations also fix: everything in English; free format, but the report
needs the standard cover from Racó, an abstract, and a section on
sustainability and ethical implications; the recommended structure is
introduction and objectives, state of the art, design, development,
experiments and evaluation, sustainability and ethics, conclusions,
references, annexes. The outline in `writing/outline.md` follows this.

What got cut to fit: the 7B runs, the per-task versus multi-task adapter
comparison (one multi-task adapter only), the vision-tower ablation, and the
human study shrinks to a small agreement check. If a task has to go, styling
advice is the first candidate, because it is the most synthetic and the
hardest to evaluate; that is a question for Meysam.

## Week 1, 26 Oct to 1 Nov. Unblock

Send Meysam the update and get answers on GPU, teacher model and the January
defence. Run the Polyvore and Fashionpedia converters on the real data and
look at a few hundred rows. Smoke-test a LoRA run the day a GPU is available.

Status 26 Oct: email sent. Converters run on the real data (Polyvore 300k
rows, Fashionpedia 187k rows, size and fit 4,300 rows regenerated after
calibration against real fit data). Metric scripts and the teacher pipeline
are written and tested offline. Remaining this week: the gated Polyvore
images and titles, the Fashionpedia image zips, Meysam's answers, the smoke
test.

## Replanned on 26 November

The first three weeks of November produced no runs: the compute and teacher
decisions waited on answers that did not come, and the Kaggle-first setup
written on 10 November never made it onto the laptop, so it is being
rebuilt today. From here the calendar is fixed by Racó (see
`fib_deadlines.md`): progress document to Meysam by 8 December, milestone
closed 17 December 13:00, full draft 8 January, report uploaded about 19
January, defence 26 to 29 January.

Everything that needs a GPU or the open internet now runs on Kaggle through
three notebooks in `training/kaggle/`: data and teacher generation,
baseline, training. Each is resumable because sessions are capped at twelve
hours.

26 Nov to 1 Dec. Notebook 1 running: image downloads, teacher generation
(sizefit paraphrases, advice dialogues, style labels, compatibility
explanations, open VQA), packaging of the first training file. Read the
twenty-row samples of every job before the full runs.

2 to 7 Dec. Notebook 2: baseline numbers for the untuned 3B model on every
closed test set. Notebook 3: smoke test, then the first full run (one seed,
4-bit on a T4). Write the progress document with whatever numbers exist by
the 7th.

8 Dec. Progress document to Meysam, deadline stated. 17 Dec 13:00 it must be
accepted on Racó.

8 to 20 Dec. Remaining seeds as Kaggle quota allows (one 10-hour session
each), predictions and metrics for every run, the judge pass on the
held-out advice and open VQA prompts, the human agreement check on 100
items.

21 Dec to 8 Jan. Writing, in this order: data, method, evaluation, results,
state of the art, introduction, sustainability and ethics, conclusions.
Full draft to Meysam on 8 January.

9 to 19 Jan. Corrections, figures, error analysis examples, report uploaded
and accepted a week before the defence. Slides.

26 to 29 Jan. Defence.

What is cut for good: the 7B model, per-task adapters, the vision-tower
ablation, the second split type of Polyvore. If the teacher generation runs
late, the styling advice task is the first to go; the thesis stands on the
other four.

