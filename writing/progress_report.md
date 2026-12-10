# Progress review document (fita de seguiment)

Master thesis, Master in Artificial Intelligence, FIB (UPC).
Title: Adapting a vision-language model to fashion recommendation tasks with
LoRA: data construction, fine-tuning and evaluation of Qwen2.5-VL.
Student: Emre Karaoglu. Supervisor: Meysam Madadi.
Date: 10 December 2026. Planned defence: ordinary period, 26 to 29 January 2027.

## 1. Fulfilment of the plan and objectives

### 1.1 Objectives

The thesis studies how far a small open vision-language model can be adapted
to fashion recommendation with parameter-efficient fine-tuning. The model is
Qwen2.5-VL (3B), adapted with LoRA on the language model, on five tasks
agreed with the supervisor:

1. visual question answering about a garment;
2. outfit compatibility, including fill-in-the-blank;
3. style and occasion classification;
4. styling advice in dialogue form;
5. size and fit questions grounded in a size chart.

The work has three parts, weighted as the supervisor proposed at the start:
constructing the training data, which is the largest part; fine-tuning, which
follows an established recipe; and evaluation, which needs the most
methodological care.

### 1.2 Status

| Component | Status |
|---|---|
| Literature review and bibliography | Notes on the seven assigned papers and about 80 further references |
| Training data for the five tasks | Complete |
| Evaluation protocol and metric scripts | Complete for the closed tasks; judge-based scoring of the open tasks pending |
| Baseline evaluation of the untuned model | Complete (Section 1.5) |
| LoRA fine-tuning | First full run complete (Section 1.6) |
| Evaluation of the fine-tuned model | Pending, planned for 12 and 13 December |
| Written report | Outline complete; writing starts 21 December |

### 1.3 Data construction

Each task has a dataset with a fixed train, validation and test split, and
every file passes an automatic format check before use.

| Task | Source | How the rows are built | Training rows |
|---|---|---|---|
| Visual question answering | Fashionpedia (human attribute labels, 294 attributes) | Closed, yes/no and comparative questions derived from the labels; open questions written by a teacher model | 10,000 |
| Outfit compatibility | Polyvore Outfits, disjoint split | Compatibility ratings and fill-in-the-blank from the benchmark labels; short explanations written by a teacher model | 6,459 |
| Style and occasion | Fashionpedia full-outfit images | Labels assigned by a teacher model from fixed lists of ten styles and seven occasions | 2,024 |
| Size and fit | Synthetic, by design | 28 size charts for 23 invented brands; the correct answer is computed by a tested lookup rule | 2,500 |
| Styling advice | Synthetic | Dialogues written by a teacher model from sampled scenarios | 1,174 |

The packaged training file has 22,157 rows over 40,261 images, and the
validation file 1,789 rows. Rows that share an image with a test file were
removed.

Polyvore. The benchmark layout was reconstructed from the current public
mirror and verified against the published counts (16,995 / 3,000 / 15,145
outfits in the disjoint split, 152,785 items). Outfits of up to eight items
are kept, which retains 97 percent of the benchmark.

Fashionpedia. The converter was adapted to the 2020 release of the ontology,
which has no fabric labels, uses explicit absence labels in four attribute
groups and mixes symmetry, fit and shape in one group. Yes/no questions use
hard negatives chosen by co-occurrence, and the official validation set is
kept as a held-out test.

Size and fit. The customer statements were calibrated against 275,000 real
reviews from the ModCloth and RentTheRunway datasets, so that the questions
state the information real customers give (height and bra size more often
than full measurements). The split is by brand, so the test brands are never
seen in training.

Teacher-generated text. The style labels, open questions, compatibility
explanations and dialogues were generated with an open model (Gemma 3, 12B)
run on free GPUs, in place of a commercial API, so that the pipeline is
reproducible at no cost. The label lists were revised after mapping the
293,105 user tags of the Street Fashion Style dataset onto them. Every
generated reply passes through a parser that rejects wrong formats, invented
prices and comments on the customer's body. For the dialogues, the first
batch showed that the stylist often relied on facts the customer had not
stated. The prompt was redesigned so that the teacher sees only what the
customer says, and a check for this was added; the share of accepted
dialogues rose from 61 to 84 percent.

### 1.4 Evaluation protocol

| Task | Test data | Metric |
|---|---|---|
| Outfit compatibility | Polyvore disjoint test split | AUC; fill-in-the-blank accuracy |
| Visual question answering (closed) | Fashionpedia official validation set | Accuracy by question type, with a balanced yes/no set |
| Size and fit | Held-out brands and an edge-case set | Fully correct answers; rate of invented numbers |
| Style and occasion | Held-out images | Macro-F1, reported per label |
| Styling advice and open questions | Held-out prompts | Pairwise comparison by a judge model, with a human agreement check |

Two rules shape the protocol. The teacher, the judge and the fine-tuned model
come from three different model families. The held-out prompts for the open
tasks, 300 styling requests and 250 open questions, were prepared
independently of the teacher model, so that the fine-tuned model is not
scored on imitating the teacher's phrasing. The metric scripts were verified
on copies of the reference answers and on deliberately damaged copies. All
results are reported with 95 percent bootstrap confidence intervals.

### 1.5 Baseline results

The untuned Qwen2.5-VL-3B was evaluated on the six closed test files, 11,632
rows in total.

| Test set | Rows | Metric | Baseline | 95% interval |
|---|---|---|---|---|
| Size and fit, held-out brands | 600 | Fully correct answer | 36.3% | 32.7 to 39.8 |
| Size and fit, edge cases | 400 | Fully correct answer | 29.2% | 24.8 to 34.2 |
| Fashionpedia VQA, official test | 4,632 | Accuracy | 24.3% | 22.9 to 25.5 |
| Fashionpedia VQA, own test split (sample) | 2,000 | Accuracy | 28.3% | 26.0 to 30.2 |
| Polyvore compatibility, disjoint test | 2,000 | AUC | 0.551 | 0.528 to 0.572 |
| Polyvore fill-in-the-blank, disjoint test | 2,000 | Accuracy | 47.1% | 44.9 to 49.1 |

The untuned model is close to chance on compatibility, where it rates almost
every outfit 4 out of 5. On closed attribute questions it rarely uses the
Fashionpedia vocabulary, and in 7 percent of its size answers it states a
size or measurement that is not in the chart. These are the values the
fine-tuned model will be compared against on the same rows.

### 1.6 Fine-tuning

The first full run was completed on 7 December on free Kaggle T4 GPUs. The
configuration is LoRA on the language model only (rank 16, alpha 32, 29.9
million trainable parameters, 1.25 percent of the model), with the base model
loaded in 4-bit and the vision encoder frozen. The run made one pass over the
22,157 training rows (1,385 optimisation steps, about nine hours). The
validation loss fell from 1.13 to 0.44 and levelled off over the last 200
steps. The evaluation of this adapter on the six test files, paired with the
baseline, is the next step.

## 2. Adjustments and their justification

| Adjustment | Justification |
|---|---|
| Defence moved to the January period | To complete the degree this semester |
| Scope reduced to one multi-task adapter on the 3B model; the 7B model, per-task adapters and the vision-encoder ablation were removed | To fit the shorter calendar; the research question is unchanged |
| Free GPUs and an open teacher model in place of a rented GPU and a commercial API | Cost and reproducibility; the two closest prior works (FashionM3 and OmniFashion) rely on GPT-written labels and evaluate against them |
| One training pass in place of two | The weekly free GPU quota is 30 hours and one pass takes nine; the validation loss had levelled off by the end of the pass |
| Polyvore outfit size raised from four to eight items | Four items kept less than half of the benchmark |
| Style and occasion lists revised; training rows capped per label | The tag analysis changed the lists; 37 percent of the teacher's labels were one style, so each label is capped |
| Size and fit generator recalibrated | To match what real customers state in reviews |
| Advice prompt redesigned | To stop the stylist from using facts the customer had not stated |

None of these adjustments changes the objectives. They change the scale of
the experiments and how the data is built. The experimental work started
later than first planned, in December, and the reduction in scope absorbs
that delay.

## 3. Plan to finish

| Period | Work |
|---|---|
| 10 to 20 December | Evaluation of the fine-tuned model against the baseline; judge-based scoring of the advice and open-question sets; second-model check of the generated text; human agreement check on 100 items; a second seed if the GPU quota allows |
| 21 December to 8 January | Writing, in the order data, method, evaluation, results, state of the art, introduction, sustainability and ethics, conclusions |
| 8 January | Full draft to the supervisor |
| 9 to 19 January | Corrections, figures and error analysis; final report uploaded one week before the defence |
| 26 to 29 January | Defence |

Risks and how they are handled:

- GPU quota. If it limits further runs, the thesis reports one seed with
  bootstrap intervals in place of several seeds.
- Quality of the generated text. It is measured by the second-model check and
  the human review, and reported as a limitation.
- Styling advice. It is the most synthetic task and the hardest to score. If
  its evaluation is not convincing, it is presented as exploratory and the
  conclusions rest on the other four tasks.
