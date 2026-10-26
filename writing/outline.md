# Thesis outline, first draft

Working title: Adapting a vision-language model to fashion recommendation tasks
with LoRA: data construction, fine-tuning and evaluation of Qwen2.5-VL

This will change. The outline exists so that every note written from now on
has a place to go. The order follows the structure the FIB regulations
recommend (introduction and objectives, state of the art, design, development,
experiments and evaluation, sustainability and ethics, conclusions,
references, annexes), with the standard Racó cover and an abstract in front.
Everything in English.

## 1. Introduction

Why fashion recommendation needs models that can look at a garment and talk
about it. Why a general VLM is not enough out of the box (vocabulary, judgment
about what goes together, grounding in size charts). What the thesis does: five
tasks, one adapter, data built mostly from existing labels plus synthetic text,
and an honest evaluation. Contributions in one paragraph.

## 2. Background

Contrastive image-text pretraining (CLIP) and what it gave fashion (FashionCLIP).
Instruction-tuned VLMs and how Qwen2.5-VL puts images into the token stream.
Parameter-efficient tuning and LoRA. Synthetic instruction data: LLaVA and
ShareGPT4V as the pattern this thesis follows.

## 3. Related work

Fashion-specific vision-language models. Outfit compatibility models from
type-aware embeddings to transformers to LLM-based approaches. Conversational
and LLM-based fashion recommendation. Domain adaptation of VLMs with LoRA.
Evaluation of open-ended generation. Notes feeding this chapter are in
`references/related_work_notes.md`.

## 4. Tasks and data

One section per task: definition, source dataset, how labels became
question/answer pairs, what was synthetic, what was checked by hand, final
sizes and splits. Then the taxonomy decisions, the JSONL schema, the mixing
ratio, and the licensing table. This is the chapter the supervisor cares most
about and it will be the longest.

## 5. Method

Qwen2.5-VL architecture in enough detail to explain what LoRA is attached to.
Training setup, hyperparameters, hardware. Multi-task versus per-task adapters.

## 6. Evaluation protocol

Per-task metrics, how the held-out sets were built so the teacher's style is not
what gets measured, the judge setup for open-ended tasks, human rating setup,
seeds and reporting. Notes feeding this chapter are in
`evaluation/evaluation_protocol_notes.md`.

## 7. Results

Baseline (untuned model) versus LoRA per task. Ablations. Error analysis with
real examples, including failures.

## 8. Discussion and limitations

What the data construction choices did to the results. The size and fit task
and why retrieval might beat memorisation in practice. Licensing limits on
reuse.

## 9. Sustainability and ethical implications

Required by the regulations. Compute used (GPU hours, rough energy and cost),
and why LoRA on a 3B model rather than full fine-tuning of a larger one. Bias
and representation in the style and occasion labels, and in the teacher's
styling advice: what was audited, what was found, what was not checked.
Licensing of each dataset and what that allows. Synthetic data provenance.

## 10. Conclusions

## References, then annexes

Annexes: the full attribute to question-group mapping, the size chart format,
the teacher prompts, the label lists, and a link to the repository.
