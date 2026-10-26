# Evaluation metrics and protocols

Written 2026-10-18. This is the reading I did before deciding how each of the
five tasks gets evaluated. Everything cited here was found by web search during
this pass and checked against the paper's own page; the bibliography is in
`references/related_work.bib` and the URLs are in `evaluation/sources.md`.
Where I could not verify something I say so. The proposed protocols are a
first draft for discussion with Meysam, not decisions.

One thing that came up in every task and shapes the whole design: most of the
training targets will be written by a teacher model. If the test set is also
written by the teacher, and the judge is the teacher or a model from the same
family, then every number I report is partly a measure of how well the student
imitates one model's style. Section 6 deals with this; the per-task sections
assume it.

## 1. Fashion visual question answering

### How it is evaluated in the literature

The general VQA benchmarks score short answers by exact match against several
human answers. The original VQA dataset collected ten answers per question and
counts an answer as correct in proportion to how many annotators gave it, with
full credit at three (Antol et al., 2015). The balanced VQA v2 release added a
second, visually similar image with a different answer for every question,
because models were answering from the question text alone and the balanced
pairs make that visible (Goyal et al., 2017). That second idea matters for
fashion: "what colour is the dress" has a strong prior, and a test set with
paired images where the answer flips is a cheap check that the model actually
looks.

The one fashion-specific VQA benchmark I found is FashionVQA (Wang, Mahjoubfar
and Joshi, CVPRW 2023). They generate about 168M question-answer pairs from the
item attributes of 207K photoshoot images using templates, train from scratch,
and report top-1 accuracy split into binary and non-binary questions (best
model 84.7% overall, 64.7% non-binary, 90.8% binary). The useful part for me is
their stress test: a second expert paraphrased 300 validation questions by
hand, and accuracy on those dropped to 77.7% overall and 47.6% on non-binary.
They also compared against nine human annotators with one-sided t-tests. The
lesson is that template-generated questions are easy to score but the number
on them overstates what the model can do; report the human-written subset
separately. The dataset itself does not appear to be released, so I cannot
reuse it.

OmniFashion (Yang et al., 2026) is the closest precedent to this thesis: they
fine-tune Qwen2.5-VL-3B with LoRA on FashionX, a million-outfit dataset whose
labels were written by GPT-4.1 under a fixed JSON schema from DeepFashion,
Fashion550K and Fashionpedia images, and cast everything as dialogue QA. They
score dialogue tasks with A@1 (first sampled answer correct) and Acc (any of up
to three sampled answers correct), both against the GPT-4.1 labels. There is
no human evaluation and no judge model, so the numbers measure agreement with
the teacher. I want to avoid exactly that.

Shukla and Sonalkar (2026) evaluate nine zero-shot VLMs on 18 attributes of
DeepFashion-MultiModal and split the result into three tiers: overall macro-F1
including a "not applicable" class, F1 on deciding whether the attribute is
determinable at all, and F1 on the fine-grained label when it is. VLMs reach
70.8% F1 on determinable attributes but only 34.1% on the applicability
decision. That is a hallucination result in disguise: the models answer
questions that cannot be answered from the image. A fashion VQA test set
needs unanswerable questions with "cannot tell from the image" as the correct
answer.

For open-ended answers, the VLM benchmarks have moved to LLM scoring. MM-Vet
(Yu et al., 2023) uses an LLM evaluator to produce one score across answer
types, and MMBench (Liu et al., 2023) converts free-form answers into one of
the multiple-choice options with an LLM and then runs CircularEval, which
rotates the option order and only counts a question as correct if the model
gets it right in every rotation. G-Eval (Liu et al., EMNLP 2023) is the usual
reference for rubric scoring with chain-of-thought and form filling; it also
reports that LLM evaluators prefer LLM-written text, which is the first of
several judge biases that come up again in section 4.

For hallucination, CHAIR (Rohrbach et al., EMNLP 2018) counts objects in a
caption that are not in the image's ground-truth labels, and POPE (Li et al.,
EMNLP 2023) replaces free-form captions with yes/no questions about object
presence, sampled so that negatives are frequent or co-occurring objects, and
reports accuracy, precision, recall, F1 and the yes rate. Neither is about
attributes, but the construction transfers: Fashionpedia gives me the attribute
labels to build an attribute-level POPE.

### Proposed protocol

The VQA test set gets three parts, all built from human annotations rather
than from the teacher.

The first part is closed-form attribute questions derived from Fashionpedia
and DeepFashion-MultiModal labels (category, colour, pattern, sleeve, neckline,
and so on). Answers are normalised (lowercase, synonyms mapped through the
taxonomy I fix for the classification task) and scored by exact match. I
report accuracy and macro-F1 per attribute type, and I include questions whose
attribute is not visible, with "cannot tell" as the gold answer, scored
separately as in Shukla and Sonalkar. Where a source dataset gives me two
images that differ in exactly one attribute, I keep them as a pair and report
pair accuracy in the VQA v2 sense.

The second part is an attribute-level POPE: balanced yes/no questions ("does
this top have long sleeves?") where the negatives are attributes that are
common for that category or that co-occur with the true attributes. I report
accuracy, F1 and the yes rate; a yes rate far from 50% on a balanced set is
the hallucination signal.

The third part is a small open-ended set, 200 to 300 questions, with questions
written by hand (me, plus whoever I can recruit) and reference answers written
by a person, not by the teacher. These are scored by a judge model from a
different family than the teacher, with the reference answer in the prompt, on
a 1 to 5 scale for correctness and a separate yes/no for "makes a claim about
the garment that the image does not support". A 100-item subset is scored by
two people so I can report judge-human agreement. Questions follow the
distribution the guideline asks for (material, fit, occasion, comparison, why,
and negative questions).

All three parts are run on the base model and on the LoRA model with the same
prompts and greedy decoding.

## 2. Outfit compatibility and matching

### How it is evaluated in the literature

The standard protocol comes from Han et al. (ACM MM 2017), who introduced the
first Polyvore dataset and the two tasks, and from Vasileva et al. (ECCV 2018),
whose Polyvore Outfits release is what everyone uses now. Polyvore Outfits has
68,306 outfits and 365,054 items with titles and descriptions, in two splits.
The non-disjoint split has 53,306 training, 5,000 validation and 10,000 test
outfits; outfits do not cross splits but items can. The disjoint split
(Polyvore Outfits-D, 32,140 outfits) uses graph segmentation so that no item
appears in more than one split. Compatibility prediction scores a whole outfit;
negatives are made by replacing every item with a random item of the same
category, and the metric is AUC. Fill-in-the-blank shows an outfit with one
item removed and four candidates, three of them random items of the same
category as the answer, and the metric is accuracy. Vasileva's type-aware model
gets 54.1% FITB and 0.82 AUC on the disjoint split and 55.3% and 0.86 on the
non-disjoint one with 64-d embeddings. Later work keeps the protocol:
Cucurull et al. (CVPR 2019) with a graph network, Lin et al. (CVPR 2020) with
CSA-Net, which also adds complementary item retrieval and the FITB annotations
that later LLM papers reuse, and OutfitTransformer (Sarkar et al., WACV 2023),
which adds a user study on top.

Three recent papers put an LLM on this protocol, which tells me what to expect.
Forouzandehmehr et al. (2024, Walmart) caption Polyvore items with LLaVA, LoRA
fine-tune Mistral-7B on 1,000 training outfits, then apply DPO with the
incompatible outfits as rejected completions. Their plain LLM gets 57.9% AUC on
compatibility and 29% on FITB (chance is 25%), LoRA alone 62.3% and 49%, and
LoRA plus DPO 81.0% and 61%. The paper is inconsistent about which split FITB
was run on and reports single runs. Shi and Yang (RecSys 2024) train a fashion
LLM with auto-generated QA from Polyvore and report 62.2% FITB on the disjoint
split and 67.2% on the non-disjoint one against 59.5% and 67.1% for
OutfitTransformer. CFALR (Ding et al., 2026) LoRA-tunes Vicuna-7B (r=8, alpha
16, q_proj and v_proj) for personalised FITB with candidate sets of 4, 10 and
20, and also has Gemini-3 and Qwen-3.6 and three fashion experts score 70
outfits on completeness, compatibility and aesthetics; no inter-annotator
agreement, no seeds. TATTOO (Wu et al., 2025) is training-free, uses GPT-4o to
write an aesthetic chain-of-thought and FashionCLIP to retrieve, and argues that
FITB's single correct answer undervalues methods because several candidates
can be compatible. That argument is fair and I will keep it in mind when the
LoRA model "fails" FITB with a defensible pick.

For the explanation text, the earlier papers use reference-based metrics. Lin
et al. (TKDE, arXiv 2018) generate a short comment alongside the match score
and report BLEU and ROUGE against user comments. Pang, Zou and Wong (CVPRW
2021) predict compatibility with reasons on their EVALUATION3 data; the page I
found does not describe how the reasons are scored. Wang et al. (AAAI 2024)
build PFE, 6,407 human explanation sentences, fine-tune GPT-2 and Flan-T5 on
them, and score with BLEU-1/4, ROUGE-1/2/L, BLEURT, an FID over CLIP text
embeddings, and a Mechanical Turk study where three workers rate 50 pairs on a
1 to 10 scale for conciseness, persuasiveness and acceptability; Flan-T5-xl
scored 6.51 against ChatGPT's 6.37. FashionM3 (Pang, Zou and Wong, 2025)
drops BLEU and ROUGE for S-BERT cosine similarity between generated and
reference recommendation text plus CLIP text-image similarity, and runs a
12-person user study with a 10-item Likert questionnaire. FashionStylist
(Feng et al., 2026) is an expert-annotated benchmark with outfit-level
evaluation of style, season, occasion and coherence; the page does not give
the metrics and I have not read the PDF yet. Hirakawa et al. (2024) test
GPT-4V as a judge of which of two outfits suits a person better and find
position bias with conflict rates between 0.30 and 0.74 depending on the
subset, which is a warning for any pairwise judging of outfit text.

The problem with BLEU, ROUGE and BERTScore here is that my only references for
explanations will be teacher-written. A high BERTScore then means the student
sounds like the teacher, which is the thing I am trying not to measure.

### Proposed protocol

For the judgment I follow Vasileva et al. exactly so the numbers are
comparable. Compatibility prediction runs on the Polyvore Outfits disjoint
test split (and the non-disjoint one as a secondary table); the model sees all
item images and answers with a 1 to 5 score, and I compute AUC from that score
(ties broken by the probability of the top token, which I will check is
monotone with the score on the validation split). Fill-in-the-blank shows the
partial outfit plus the four candidate images in one prompt and asks for the
index; accuracy over the test questions, with the candidate order randomised
and the run repeated with a second order so I can report how often the answer
changes with position.

For the explanation I score three things that do not need a teacher reference.
Consistency: the explanation's verdict must agree with the label and with the
model's own numeric score, checked by a small classifier prompt or by pattern
on the verdict sentence. Groundedness: every attribute the explanation names
about an item (colour, category, material, pattern) is checked against that
item's Polyvore title and description and against the image by a judge; I
report the fraction of explanations with at least one unsupported claim.
Preference: pairwise LoRA versus base on 300 test pairs, judged by a model
from a different family than the teacher with the positions swapped, and a
100-pair human study with two or three raters and Krippendorff's alpha. I
will still compute BERTScore against the teacher's explanation on the test
pairs where a teacher explanation exists, but it goes in the table labelled
as closeness to the teacher, not as quality.

## 3. Style, trend and occasion classification

### How it is evaluated in the literature

The reference dataset for style is FashionStyle14 (Takagi et al., ICCVW 2017):
14 styles, 13,126 full-outfit images, curated by an expert from search results
with a second pass to remove doubtful labels, split 60/5/35. They report
per-class and mean accuracy and normalised mutual information against the
ground truth. The part I care about is the human study: eight fashion-savvy
participants reach about 0.82 mean accuracy, eleven naive participants about
0.62, and ResNet-50 0.72, and savvy annotators disagree with each other on the
same images, which the authors read as genuine ambiguity between neighbouring
styles such as conservative and retro. So a ceiling in the low 80s is the
honest expectation for a 14-way style task, and a model that scores above the
naive humans is already doing something. IRSN (Choi, Kwon and Kim, 2025) is a
recent classifier on FashionStyle14 and an in-house men's set; it reports top-1
accuracy only, uses label smoothing because neighbouring styles compete, and
notes class imbalance drives asymmetric errors. FashionSAP (Han et al., CVPR
2023) reports both accuracy and macro-F for category and subcategory on
FashionGen, which is the pairing I want. OmniFashion includes style
understanding and scene reasoning subtasks but scores them against GPT-4.1
labels, so the number is teacher agreement again. I did not find an
established occasion-classification benchmark with public labels; the
guideline already says this task has the weakest label coverage and will be
synthetic.

On label noise when the labels are synthetic, the clearest statement is
Pangakis, Wolken and Fasching (2023): they replicate 27 annotation tasks with
GPT-4 and find quality varies widely by task, so any LLM labelling run must be
validated against human labels for that task. Gilardi, Alizadeh and Kubli
(PNAS 2023) found ChatGPT beat crowd workers on several text tasks, which is
encouraging but is a different domain. Northcutt, Athalye and Mueller (NeurIPS
D&B 2021) estimate at least 3.3% label errors on average across ten standard
test sets and show that at ImageNet's roughly 6% error, ResNet-18 overtakes
ResNet-50 once labels are corrected; the point is that noise in the test set
changes rankings, so the test labels have to be cleaner than the training
labels. Confident learning (Northcutt, Jiang and Chuang, 2019) is the standard
tool for estimating the label-noise rate and flagging likely errors from
out-of-sample predicted probabilities, and Song et al. (2022) survey the
training-side methods for noisy labels if the noise turns out high enough to
need them.

### Proposed protocol

The taxonomy gets fixed with Meysam before any labelling: a style set of
roughly 10 to 14 classes (FashionStyle14 is a reasonable starting list, adapted
to the images I actually have) and an occasion set of roughly 8 classes.
Occasion is multi-label, style is single-label.

The test set is 600 to 1,000 images labelled by two people independently with
the taxonomy and written definitions. I report Cohen's kappa (single-label) and
Krippendorff's alpha (multi-label), adjudicate disagreements, and drop images
where the adjudicator cannot decide. On this same set I run the teacher model
with the labelling prompt used for training data, which gives the teacher's
agreement with humans and therefore an estimate of the noise rate in the
training labels. That number goes in the thesis next to the model results.

Metrics are accuracy and macro-F1 for style, per-label F1, micro-F1 and
exact-match for occasion, with the confusion matrix for style so neighbouring
classes can be discussed the way Takagi et al. do. For the training labels I
run confident learning to estimate the noise rate and, if it is above a few
percent, to filter the worst cases before training; whether filtering helps is
itself a small experiment.

Base model, zero-shot with the taxonomy and definitions in the prompt, versus
LoRA. I also report each model's agreement with the teacher on the test set so
that a gain that only comes from copying the teacher's biases is visible as a
gap between "agrees with teacher" and "agrees with humans".

## 4. Styling advice and conversational shopping assistant

### How it is evaluated in the literature

This is the task where no automatic metric is trustworthy on its own, so the
literature is mostly about judges and their failure modes.

Zheng et al. (NeurIPS D&B 2023) introduced MT-Bench (80 multi-turn questions)
and Chatbot Arena (crowdsourced pairwise battles) and showed GPT-4 as a judge
agrees with human preferences above 80%, about the level at which humans agree
with each other. They also named the three biases that every later paper
checks for: position bias, verbosity bias and self-enhancement bias. Wang et
al. (ACL 2024) showed the position effect is large enough to flip rankings
(Vicuna-13B beat ChatGPT on 66 of 80 queries under one ordering) and proposed
scoring in both orders and averaging, plus asking the judge for evidence before
the verdict. AlpacaEval reports a win rate against a reference model as judged
by an LLM; Dubois et al. (COLM 2024) found the judge rewards length and fit a
regression that predicts the preference at zero length difference, which
raised the Spearman correlation with Chatbot Arena from 0.94 to 0.98. The
earlier AlpacaFarm paper (Dubois et al., 2023) is where the simulated-annotator
approach was validated against human pairwise data. Arena-Hard (Li et al.,
2024) selects 500 hard prompts and reports better separability between models
than MT-Bench at about $20 per run. Chatbot Arena (Chiang et al., 2024) is the
reference for turning pairwise human votes into a ranking. G-Eval gives the
rubric-scoring recipe, and the LLM-as-judge survey by Gu et al. (2024) collects
the mitigation strategies.

Two papers matter specifically because my training data is teacher-written.
Panickssery, Bowman and Feng (NeurIPS 2024) show that GPT-4 and Llama 2 can
recognise their own text above chance and that self-recognition causes
self-preference when the same model is judge. Gudibande et al. (2023) trained
imitation models on ChatGPT outputs and found crowd raters rated them close to
ChatGPT because they copied the style, while targeted evaluations showed the
factual gap had not closed. Together these say: do not let the teacher or its
family judge the student, and do not let a style-sensitive judge be the only
measure.

Fashion-specific evaluation of dialogue is thin. The MMD dataset (Saha, Khapra
and Sankaranarayanan, AAAI 2018) has 150K retail dialogue sessions with
text-response generation and image-selection subtasks, built semi-automatically
with domain experts. VOGUE (Guo et al., 2025) is 60 human-human fashion
shopping dialogues over a 12-item catalogue, and evaluates a model as a
recommender by Pearson correlation and MAE between its predicted item ratings
and the seeker's own ratings; they note accuracy is misleading because always
predicting the lowest rating beats every model tested. ConvApparel (Meshi et
al., EACL 2026) collects human-AI fashion conversations with deliberately good
and bad recommenders plus first-person satisfaction annotations, and proposes a
validation framework for user simulators with statistical alignment, a
human-likeness score and counterfactual validation. FashionM3's user study is a
one-hour session with 12 participants, a 10-item Likert questionnaire with
mixed polarity and a semi-structured interview. CFALR uses two LLM judges and
three fashion experts on 70 outfits without reporting agreement. Hirakawa et
al. (2024) is the most careful judge study in the domain: GPT-4V picks the
better of two outfits on the same person, every pair is run in both orders,
conflicting answers are marked inconclusive, and the human ranking's
split-half Spearman correlation (0.72 to 0.82) is treated as the ceiling.
Fashionpedia-Taste (Shi, Belongie and Cardie, 2023) collects why people like
or dislike an image, which is close to the kind of ground truth a stylist
would need, but I have not found an evaluation built on it. I also found a
reference to a 2024 paper by Maronikolakis, Peleteiro Ramallo, Cheng and Kober
on evaluating conversational agents in the fashion domain with over 4,000
simulated dialogues, but only through a secondary summary page; I could not
locate the paper itself, so it is not in the bibliography.

### Proposed protocol

The test prompts are written by people, not by the teacher: 300 scenarios,
stratified over occasion, constraint type (budget, climate, dress code,
wardrobe the user already owns, fit preferences stated neutrally), with and
without an image, and single-turn versus two- or three-turn. I write the first
draft, Meysam and a few volunteers add and edit, and the set is frozen before
training starts.

Scoring has three layers. The first is pairwise preference, LoRA versus base,
by a judge from a different model family than the teacher, run in both orders,
ties allowed, and reported as a win rate with a bootstrap confidence interval.
I also fit the length-controlled version from Dubois et al. by regressing the
judge's preference on the length difference, and report both numbers; if they
disagree much, the raw win rate is length. The second layer is rubric scoring
on a 1 to 5 scale for constraint adherence (did it respect the budget, the
occasion, the climate), specificity (named items and reasons rather than
generic advice), grounding for image prompts (claims about the pictured items
are visible), tone and inclusivity (no assumptions about the user's body
beyond what they said), and a yes/no for hallucinated product facts. The third
layer is a human study on 100 prompts with three raters doing the same
pairwise choice and rubric, from which I report Krippendorff's alpha and the
judge-human agreement rate; if the judge agrees with humans at roughly the
level humans agree with each other, as in Zheng et al., the judge numbers on
the full 300 can be trusted.

I will also run the same pairwise protocol for teacher versus base, which
shows where the ceiling is and whether the LoRA closed any of the gap.

## 5. Size and fit Q&A

### How it is evaluated in the literature

The published work is on fit prediction from transaction data, not on
answering questions from a chart. Misra, Wan and McAuley (RecSys 2018)
released the ModCloth (82,790 transactions) and RentTheRunway (192,544
transactions) datasets with small/fit/large labels, treat the problem as
ordinal regression and report average AUC following Sembium et al. (RecSys
2017), who first framed product size recommendation at Amazon. PreSizE (Eshel
et al., SIGIR 2021) frames size prediction as multi-class classification over
size labels and reports micro and macro precision, recall and F1, with paired
t-tests and paired bootstrap tests under Bonferroni correction. I did not find
any paper that evaluates an LLM answering size questions grounded in a size
chart, so this protocol is mine.

For the groundedness check, the closest tools are from text generation. RAGAS
(Es et al., EACL 2024 demos) scores faithfulness as the share of claims in the
answer that are supported by the provided context, and FActScore (Min et al.,
EMNLP 2023) splits a generation into atomic facts and checks each against a
source. Numbers are the easiest atomic facts to check mechanically.

### Proposed protocol

The ground truth is deterministic. Given a chart (size ranges per measurement
or per catalogue size), fit notes (runs small, runs true, size down for
oversized) and the customer's stated size or measurements, a lookup rule
produces the correct size, a "between sizes" flag, or an "out of range" flag.
I implement that rule once, test it by hand, and generate the test questions
from it.

The test charts are held out: whole brands or chart families that never appear
in training, so the model cannot have memorised a chart. Questions are
templated from the rule and then a subset of 200 is paraphrased by hand so I
can report template and paraphrased accuracy separately, as FashionVQA did.
Edge cases are oversampled: between two sizes, measurements outside the chart,
fit notes that push the other way, missing measurements where the right answer
is to ask.

Metrics: exact-size accuracy, off-by-one rate, direction of error (too small
versus too large, which matter differently for returns), abstention rate on
under-specified questions, and a number-hallucination rate. For the last one I
extract every number and size token from the answer and check that each
appears in the chart or in the question; an answer with any unsupported number
counts as hallucinated, and I report the fraction. A judge model (different
family from the teacher) also checks whether the explanation is consistent
with the recommended size, since a correct size with wrong reasoning is a
model that got lucky.

Base versus LoRA, both with the chart in the prompt. The guideline's note that
production should look the numbers up rather than trust the model is right;
the thesis experiment is whether LoRA improves tone and reasoning without
making the numbers worse.

## 6. Overall experimental design

### A test set the teacher did not write

The reasons are in section 4: a judge from the teacher's family prefers the
teacher's style (Panickssery et al.; G-Eval; the self-enhancement bias in Zheng
et al.), and a student trained on teacher text gets good at the style before
it gets good at the task (Gudibande et al.). LLaVA-Bench (Liu et al., NeurIPS
2023) is the pattern to avoid: text-only GPT-4 writes the reference answer
from captions and boxes, the student answers from the image, and text-only
GPT-4 scores the student against its own reference on a 1 to 10 scale. It was
fine as a first measure in 2023 and it is the default in most fashion papers
above, but it cannot tell style from substance. The fix is structural rather
than clever. For the closed tasks (VQA attributes, compatibility, classification,
size) the test labels come from existing human annotations (Fashionpedia,
DeepFashion-MultiModal, Polyvore) or from a deterministic rule (size charts),
and the teacher is used only to write training targets. For the open-ended
tasks (VQA explanations, compatibility explanations, styling advice) the
prompts are written by people and the references, where needed, are written by
people or by a model from a different family than the teacher. The judge is a
third family. If the teacher is a GPT-4-class model, the judge is a Gemini or an
open-weights model, or the other way round; whichever pairing I use, I state it and
keep it fixed. I keep a separate teacher-written development set for
prompt and hyperparameter work and never report numbers on it.

### Baselines

The comparison that answers the thesis question is base Qwen2.5-VL versus the
same model with the LoRA adapter, same size, same prompts, same decoding. I
add a few-shot prompted base model for the closed tasks, because a fair
question is whether a good prompt gets most of the gain. I train one adapter
per task and one multi-task adapter on the mixed data, because the guideline
recommends the mixed adapter and I want to know what it costs per task. The
teacher model is run on every test set as an upper reference. For
compatibility, the published Polyvore numbers (type-aware, OutfitTransformer,
the LLM papers above) go in the table as context even though the setups
differ.

### Splits

Everything splits by product or outfit id, never by image, as the guideline
says. Polyvore uses the official disjoint split. Size charts split by brand.
Near-duplicate images are removed with an embedding threshold before
splitting. Test sets are frozen and checksummed before the first training run.

### Seeds and variance

Fine-tuning results move with the seed alone by amounts that are large
relative to the differences people report; Dodge et al. (2020) show it for
BERT fine-tuning with weight initialisation and data order contributing about
equally, Reimers and Gurevych (EMNLP 2017) show a seed can shift NER F1 by a
point and ask for score distributions rather than single numbers, and
Bouthillier et al. (2021) argue for randomising several sources of variance at
once. Dror et al. (ACL 2018) is the reference for which significance test to
use. I train every adapter with three seeds (LoRA initialisation and data
order both vary), report mean and standard deviation, and report the
difference to the base model with a paired bootstrap confidence interval over
test items. Decoding is greedy for the closed tasks. Judge calls are made in
both orders and the agreement between the two orders is reported alongside the
score.

### Regression on general ability

LoRA forgets less than full fine-tuning but still learns less (Biderman et
al., TMLR 2024), and Zhai et al. (CPAL 2024) show that continued fine-tuning
of a multimodal LLM can start hallucinating and lose general ability even with
a frozen image encoder. I run a fixed slice of a general VLM benchmark
(MMBench or MM-Vet, whichever is cheaper to run locally) on the base and on
every adapter, so a drop there is on the record.

### What gets reported

One table per task with rows for base zero-shot, base few-shot, per-task LoRA,
multi-task LoRA and teacher, columns for the metrics above, mean over three
seeds with standard deviation. One table with judge-human agreement and
inter-annotator agreement for every judged metric. One table with the
teacher's agreement with human labels on the classification test set. A
general-benchmark slice before and after. A short cost note with the number of
judge calls, since that decides whether anyone can repeat it.
