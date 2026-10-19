# Milestones

Written 18 October 2026. The end date is a guess until Meysam confirms the
submission deadline; I have planned for roughly five months of work ending in
late March 2027, with the last month reserved for writing. If the real deadline
is earlier, the first things to cut are the per-task adapter comparison
(milestone 6) and the 7B runs.

The plan follows the supervisor's framing: data preparation is the bulk of the
work, training is a known recipe, evaluation needs the most reading.

## Milestone 0. Setup and reading (19 Oct to 1 Nov)

Read the seven papers he sent and write a note on each. Build the dataset
inventory and confirm which datasets can actually be downloaded today and under
what terms. Pin the fine-tuning route (ms-swift, LLaMA-Factory or plain
transformers/peft) and get a smoke-test LoRA run working on Qwen2.5-VL-3B with a
few hundred rows of any data, just to prove the environment works. Send Meysam
the first email with the plan and the open questions.

Done when: reading notes exist, inventory exists, one LoRA run has completed end
to end on whatever GPU I have, and the plan has been sent.

Status on 19 Oct: reading notes, bibliography, dataset inventory, tooling notes
and the evaluation protocol draft are done. The converters for milestones 2
and 3 that do not need the real data are also done early (size and fit data
generated in full; Polyvore, Fashionpedia and advice-scenario scripts written
and tested on fixtures). See `worklog.md`. ms-swift is the fine-tuning route
(mixed text and image rows are its standard format; LoRA goes on the LLM only
by default). Still open: the smoke test run, which needs a GPU, and the email.

Two findings from the reading change the framing slightly. OmniFashion (Yang
et al. 2026) already does Qwen2.5-VL-3B plus LoRA on GPT-labelled fashion
dialogue data across 13 subtasks, and FashionM3 (Pang et al. 2025) builds 331k
LLM-written fashion dialogues from Polyvore and iFashion. Both score their
models against the teacher's own labels or with embedding similarity. So the
thesis is not the first to LoRA-tune a VLM on fashion; what it can add is
honest data construction and evaluation that does not grade the student on
the teacher's style. That should be in the introduction from the start.

## Milestone 1. Task definitions and taxonomies (2 Nov to 8 Nov)

Before any data is generated, write down exactly what each task asks and what a
correct answer looks like. For style and occasion classification this means a
fixed label list that I define myself (the guideline is clear that letting a
teacher model invent labels makes the classes inconsistent). For VQA this means
a list of question types to enforce diversity. For compatibility it means the
rating scale and what an explanation must mention. For size and fit it means the
size chart format and the rule for mapping a measurement to a size. Also decide
the JSONL schema and the train/val/test splitting rule (by product or outfit id,
never by image).

Done when: `data_prep/task_specs.md` exists and Meysam has seen it.

## Milestone 2. Data for the two tasks with real labels (9 Nov to 29 Nov)

Outfit compatibility and VQA come first because they can be built mostly from
existing labels. Polyvore Outfits gives compatible and incompatible outfits and
fill-in-the-blank questions for free; the only generated part is the
explanation text. VQA is built from Fashionpedia (CC BY 4.0 annotations), where
the attribute labels become the ground truth behind each question and answer.
Write the conversion scripts, generate a small gold set per task that I check by
hand, then scale up with a teacher model and a second-model hallucination check.

Done when: train/val/test JSONL for both tasks pass the validator, a gold set of
a few hundred hand-checked rows per task exists, and a note records how many
rows were generated, filtered and kept.

## Milestone 3. Data for the three synthetic-first tasks (30 Nov to 20 Dec)

Style and occasion classification (teacher model against my fixed taxonomy, with
an audit of the label distribution for skew), styling advice dialogue (text-only,
generated from seed lists of occasions, climates, budgets and constraints, with a
tone review), and size and fit Q&A (templated from the ModCloth and RentTheRunway
fit data plus hand-written size charts, then paraphrased). The size and fit set
is the one where a wrong answer has a real cost, so every chart gets checked.

Done when: all five tasks have JSONL splits, a mixing ratio has been decided and
written down, and the combined training file passes the validator.

## Milestone 4. Evaluation sets and metrics (4 Jan to 17 Jan)

Build a held-out test set per task that the teacher model did not write, so the
student is not graded on imitating the teacher's style. The rule from the
protocol notes: teacher, judge and student come from three different model
families, closed-task labels come from human annotations or a deterministic
rule, and open-ended prompts are written by hand (about 300 for styling advice,
200 to 300 for open VQA, 200 paraphrased size questions). Implement the metrics:
compatibility AUC and fill-in-the-blank accuracy on the standard Polyvore test
split, VQA accuracy on closed questions plus a judged score on open ones,
macro-F1 for style and occasion, size recommendation accuracy against the chart
with a check for invented numbers, and a pairwise judge plus a small human rating
for styling advice. Run the base model through all of it to get the baseline.

Done when: `evaluation/` has a script per task, baseline numbers for the
untuned 3B model are in a table, and the protocol is written up.

## Milestone 5. Main training runs (18 Jan to 7 Feb)

Train the multi-task LoRA on the combined set. Three seeds. Sweep rank (8, 16,
32) and the text-only to image ratio if time allows. Evaluate everything.
Decide whether a 7B run is affordable; if so, one run with the best config.

Done when: a results table with mean and spread across seeds exists for every
task, and a run log describes each experiment.

## Milestone 6. Ablations and analysis (8 Feb to 21 Feb)

Whatever the results suggest: per-task adapters against the multi-task one,
with and without the general instruction data mix, vision tower frozen versus
LoRA on the vision tower for the tasks that look perception-bound. Error
analysis with real examples for the chapter.

## Milestone 7. Writing (22 Feb to 27 Mar)

Chapters in this order: method and data (mostly already written in the notes),
evaluation, results, related work, introduction, conclusion. Send Meysam a
full draft by mid March and keep two weeks for his comments.

## Meetings

Meysam wants two or three meetings in total. The natural points are after
milestone 1 (agree on task definitions before generating data), after milestone
4 (agree on the evaluation protocol before the main runs), and after the first
full draft.
