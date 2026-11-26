# Progress review document (fita de seguiment)

Master thesis, Master in Artificial Intelligence, FIB.
Title: Adapting a vision-language model to fashion recommendation tasks with
LoRA: data construction, fine-tuning and evaluation of Qwen2.5-VL.
Student: Emre Karaoglu. Supervisor: Meysam Madadi.
Date: December 2026. Planned defence: ordinary period, 26 to 29 January 2027.

## 1. Objectives and how far the plan has been met

The thesis adapts Qwen2.5-VL, an open vision-language model, to five fashion
tasks that matter for recommendation: visual question answering about a
garment, outfit compatibility and fill-in-the-blank, style and occasion
classification, styling advice in dialogue form, and size and fit questions
grounded in a size chart. The adaptation is done with LoRA on the language
model of the 3B variant. The supervisor's framing from the start was that
most of the work is building the data, training is a known recipe, and the
part that needs the most care is evaluation. The work so far follows that.

Data. Every task has a dataset with a defined split and a validator that
every file passes.

Outfit compatibility comes from Polyvore Outfits, the standard benchmark. I
reconstructed the original layout from the current public mirror, checked
that outfit and item counts match the paper exactly (disjoint split 16,995 /
3,000 / 15,145 outfits, 152,785 items), and produced 300,861 rows across
compatibility ratings and fill-in-the-blank questions, keeping outfits of up
to eight items so that 97 percent of the benchmark is retained.

Visual question answering comes from Fashionpedia's human attribute labels
(45,623 training images, 294 attributes). I wrote a converter that turns the
labels into closed questions, yes/no questions with hard negatives chosen by
co-occurrence, and comparative questions, with the official validation set
kept as a held-out test. It produced 186,796 rows. Adapting the converter to
the 2020 release of the ontology took real work: the release has no fabric
labels, has explicit absence labels in four groups, and mixes symmetry, fit
and shape in one group; each of these produced wrong questions in the first
run and is handled now.

Size and fit is synthetic by design: 28 hand-written size charts for 23
invented brands across US, UK, EU, letter, inch and shoe systems, a lookup
rule that computes the correct answer with eight reason codes and 67 unit
tests, and a generator that produced 4,300 rows split by brand so that test
brands are never seen in training. The customer statements were calibrated
against the ModCloth and RentTheRunway fit datasets (275,000 real reviews):
real customers give height and bra size far more often than full
measurements, and a fifth are size 18 and up, so the generator now does the
same.

Style and occasion labels, open-ended VQA questions, compatibility
explanations and styling dialogues are produced by a teacher model from
fixed label lists and seed scenarios. The label lists were revised after
mapping the 293,105 user tags of the Street Fashion Style dataset onto them
(vintage/retro added, two labels merged, one dropped). The generation
pipeline is written, tested end to end with a stand-in backend, resumable,
and runs with an open model (Gemma 3) rather than a paid API, so the whole
pipeline is reproducible with no commercial dependency.

Evaluation. The protocol is written per task: compatibility AUC and
fill-in-the-blank accuracy on the standard Polyvore test split, closed VQA
accuracy by question type with a balanced yes/no set in the POPE style, size
accuracy with a hallucinated-number check, macro-F1 for style and occasion,
and judge-based pairwise comparison for the open-ended tasks with a human
agreement check. The rule that shapes it is that teacher, judge and student
come from three different model families and that the held-out prompts for
open-ended tasks are written by hand, never by the teacher, so the student is
not graded on imitating the teacher's phrasing. The metric scripts for every
closed task exist and are checked against copies of the gold answers (100
percent) and deliberately damaged copies (exactly the damage introduced).
I wrote 300 styling requests and 250 open questions by hand as the held-out
set.

Training. The fine-tuning route is ms-swift with LoRA on the language model
only, rank 16, 4-bit on the free Kaggle GPUs and bf16 where an A100 is
available, with checkpoint-and-resume because free sessions are capped. The
run scripts and notebooks exist. The runs themselves are the part of the
plan that is behind: as of this document the teacher generation and the
first training run are in progress on Kaggle, and the baseline numbers for
the untuned model are the first results to be reported.

Reading. Notes on the seven papers the supervisor assigned and on 80 further
references for the state of the art, with a bibliography that compiles.

## 2. Adjustments made and why

The defence moved from a late-March assumption to the January turn, because
I want to graduate this term. To fit thirteen weeks I cut the 7B model, the
per-task-adapter comparison and the vision-tower ablation. One multi-task
adapter on the 3B model is the thesis.

Compute moved from a planned rented GPU and a commercial teacher API to free
tiers and an open teacher model. The reasons are cost, reproducibility, and
that an open pipeline is a clearer contribution next to the two closest
prior works (FashionM3 and OmniFashion), which both rely on GPT-written
labels and evaluate against them.

The Polyvore item cap moved from four to eight items per outfit after I
measured that four kept under half of the benchmark. The style and occasion
label lists changed after the tag analysis described above. The size and fit
generator was recalibrated after reading real reviews. The Fashionpedia
converter was rewritten around the 2020 ontology. None of these changed the
objectives; they changed how the data is built.

The timeline slipped in November. Two weeks went to waiting for decisions on
compute and the teacher model that I then made myself, and the first runs
start later than planned. The scope cut above is what absorbs it.

## 3. Plan to finish

Until 7 December: teacher generation and packaging of the training file,
baseline evaluation of the untuned model on every closed test set, smoke
test and first full LoRA run.

8 to 20 December: remaining seeds as free GPU quota allows, metrics for every
run, the judge pass on the held-out advice and open VQA sets, and the human
agreement check on 100 items.

21 December to 8 January: writing, in the order data, method, evaluation,
results, state of the art, introduction, sustainability and ethics,
conclusions. Full draft to the supervisor on 8 January.

9 to 19 January: corrections, figures and error analysis, report uploaded a
week before the defence.

Risks. The free GPU quota is the main one; if it limits the runs, the thesis
reports one seed with a bootstrap interval instead of three seeds. If the
teacher generation runs late, the styling advice task is dropped and the
thesis stands on the other four.
