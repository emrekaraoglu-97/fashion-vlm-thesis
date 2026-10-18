# Master thesis: LoRA fine-tuning of Qwen2.5-VL for fashion recommendation tasks

Supervisor: Meysam Madadi. Started October 2026.

The thesis adapts Qwen2.5-VL with LoRA to five fashion tasks that matter for
recommendation:

1. Fashion visual question answering
2. Outfit compatibility and matching
3. Style, trend and occasion classification
4. Styling advice and conversational shopping assistance
5. Size and fit Q&A, text only, grounded in a size chart

Most of the work is in building the training and evaluation data for these
tasks. Training itself is a known recipe. The part that needs the most reading
is deciding how to evaluate each task honestly.

The supervisor's guideline document is in `references/guideline/`. Everything
written here follows `STYLE.md`.

## Layout

```
references/   guideline, downloaded papers, reading notes, bibliography.bib
datasets/     inventory of candidate datasets (raw and processed are gitignored)
data_prep/    scripts that turn raw datasets into training JSONL
training/     fine-tuning configs and run notes
evaluation/   metric code, eval sets, results
writing/      thesis chapters
planning/     milestones, meeting and email log
```
