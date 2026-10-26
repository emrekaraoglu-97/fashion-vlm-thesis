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

## Weeks 2 and 3, 2 Nov to 15 Nov. All training data

Teacher-generated text for every task: compatibility explanations, open VQA
questions, style and occasion labels, advice dialogues, size and fit
paraphrases. Gold set of about a hundred hand-checked rows per task.
Hallucination check with a second model. Combined training file validated.

## Weeks 4 and 5, 16 Nov to 29 Nov. Evaluation sets and baseline

Held-out test sets that the teacher did not write. Metric scripts per task.
Base model numbers. First real LoRA run on the full data to see that it
learns anything.

## Weeks 6 and 7, 30 Nov to 13 Dec. Main runs and follow-up report

Multi-task LoRA, three seeds, one rank sweep if there is time. Results table.
Write the follow-up report from the notes already in the repo and send it to
Meysam before 15 December. The regulations say it should show roughly half
the work done; by then it will be more than that.

## Weeks 8 to 10, 14 Dec to 3 Jan. Writing, with runs in the background

Chapters in this order: data, method, evaluation, results, state of the art,
introduction, sustainability and ethics, conclusions. Any remaining ablation
runs happen while writing.

## Weeks 11 and 12, 4 Jan to 17 Jan. Full draft and corrections

Full draft to Meysam by 8 January. His corrections in the following week.
Error analysis examples and figures finalised.

## Week 13, 18 Jan to 20 Jan. Deliver

Report accepted by Meysam and uploaded a week before the defence. Slides.

## Meetings

Three: this week or next (agree on scope and task definitions), around 10
December (follow-up milestone, required by the regulations), and after the
full draft in January.
