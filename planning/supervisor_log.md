# Supervisor contact log

Meysam Madadi. Communication is by email from now on; he cancelled the standing
meetings and said we would set two or three meetings when needed.

## October 2026, email from Meysam (received before 18 Oct)

He attached a guideline document, "Fashion VLM LoRA Data Prep Guide", which he
made with Claude Code and found useful. It covers ten fashion tasks. He said to
keep the ones that relate to fashion recommendation and drop the rest:

- 3.3 fashion VQA
- 3.4 outfit compatibility / matching
- 3.5 style, trend and occasion classification
- 3.7 styling advice and conversational shopping assistant
- 3.10 size and fit Q&A, text only, grounded in a size chart

His framing: most of the effort goes into preparing the datasets. Training a
Qwen2.5-VL LoRA on these tasks is a good fit for a master thesis and is
realistic to finish. The one area that needs more reading is evaluation
metrics and protocols.

Readings he sent:

- arXiv 2304.00685
- arXiv 2511.20439
- arXiv 2106.09685 (LoRA)
- arXiv 2103.00020 (CLIP)
- arXiv 2308.06721
- Sameni et al., CVPR 2024, masked distillation for VLMs
- arXiv 2504.17826

Reading notes for each are in `references/notes/`.

## Open questions to raise with him in the next email

- The thesis deadline and whether there is a fixed submission date (the
  milestone plan assumes a date; it needs confirming).
- What GPU is available: the university cluster, a single workstation card,
  or cloud credits. This decides 3B vs 7B and whether QLoRA is needed.
- Whether a teacher model API (Claude, GPT, Gemini) can be used to write
  synthetic answers, or if the synthetic data must come from an open model
  such as a larger Qwen-VL. This affects both cost and what can be written in
  the method chapter.
- Whether one multi-task adapter or one adapter per task is preferred. The
  guideline leans toward one multi-task adapter on a mixed dataset; I plan
  to start there and compare against per-task adapters if time allows.

## 19 October 2026, note to self

Checked the machine situation. My laptop is an Apple Silicon Mac, so there is
no CUDA card locally. ms-swift and the LoRA recipe in `training/` assume an
NVIDIA GPU, which means training needs the university cluster or a rented
card. This is question 2 for Meysam and it is more urgent than I thought; the
3B model could run on the Mac through MLX for a smoke test, but the real runs
cannot.

## 26 October 2026

Got the FIB thesis regulations. I want to graduate this term, which means
the January defence turn: follow-up report mid-December, final report a week
before the defence in the last week of January. Rewrote the milestone plan
for that; cut the 7B runs, the per-task adapter comparison and the vision
ablation. Sending Meysam a short update asking for the GPU, the teacher model
decision and his agreement on the January turn.
