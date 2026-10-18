# Draft email to Meysam (not sent)

Subject: Thesis plan and a few questions

Hi Meysam,

Thanks for the guideline document, it was a good starting point. I went
through it and the readings you sent and have set up the project. Here is
where things stand and a few questions I need your input on.

I kept the five tasks you listed: VQA, outfit compatibility, style and
occasion classification, styling advice dialogue, and size and fit Q&A.

On data, I checked which datasets are actually downloadable this month rather
than going by the table in the guide. Polyvore Outfits moved to a gated
Hugging Face repo in December 2025 after the UIUC link died, but access is
automatic on accepting the terms, so compatibility is covered. For VQA there
is no public dataset with human questions, so I will generate questions from
Fashionpedia attributes (CC BY 4.0) and the DeepFashion-MultiModal labels and
descriptions. For style and occasion I found Street Fashion Style (Gu et al.
2017, Zenodo, CC BY-NC), 293k street photos with user tags for occasion and
style; the tags are noisy but it is the only large source with real labels, so
I will use it as a check on teacher-labelled data rather than the only source.
Styling advice will be synthetic from seed scenarios. Size and fit will be
templated from hand-written charts with a rule computing the correct answer,
with ModCloth and RentTheRunway informing the fit patterns.

Two papers are close to what we are doing and I think the thesis should
position itself against them: FashionM3 (Pang et al. 2025, from your reading
list), which builds 331k LLM-written fashion dialogues and fine-tunes Show-o,
and OmniFashion (Yang et al. 2026), which does Qwen2.5-VL-3B with LoRA on
GPT-labelled data across 13 subtasks. Both evaluate against the teacher's own
labels or with embedding similarity. My plan is to make the evaluation the
distinguishing part: closed tasks scored against human labels or a
deterministic rule, open-ended tasks judged by a model from a different family
than the teacher, with a small human study for agreement. I have a draft
protocol per task and would like your view on it before I build the test sets.

For training I plan to use ms-swift with LoRA on the language model only
(rank 16, vision tower frozen), starting with the 3B model.

Questions:

1. What is the submission deadline? I have planned for late March with the
   last month for writing, but I need the real date.
2. What GPU can I use? A 24 GB card is enough for the 3B model; the 7B model
   in bf16 is at the limit of 24 GB and comfortable on 48 GB.
3. Can I use a commercial API (Claude, GPT or Gemini) as the teacher model for
   writing synthetic answers, or should the teacher be an open model such as
   Qwen2.5-VL-72B? This affects cost and what I can say in the method chapter.
4. The FashionRec dataset from FashionM3 is public on Hugging Face but has no
   license. I intend to use it for prompt design and as a comparison point, not
   for training, unless you think I should email the authors.
5. Do you prefer one multi-task adapter, as the guide suggests, or one per
   task? I plan to train both and compare, if time allows.

I would suggest a short meeting once you have looked at the task definitions
and the evaluation protocol, since those two decisions shape everything after.

Best,
Emre
