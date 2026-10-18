# Reading notes

One file per paper. Each note says what the paper does, what it showed, and
what to cite it for. Bib keys are in `../bibliography.bib`. None of the PDFs
are in `../papers/` yet because the proxy blocks arxiv.org and the CVF site;
the notes were written from the full text read through WebFetch, not from the
abstracts alone. Downloading the PDFs from a machine with normal network access
is still worth doing.

Background on vision-language models

- `2103.00020_clip.md` (clip2021). CLIP. Contrastive image-text pretraining and zero-shot classification by prompting. The vision side of most VLMs descends from this, and FashionCLIP and the CLIP-score metrics in FashionM3 are built on it.
- `2304.00685_vlm_survey.md` (vlmsurvey2024). TPAMI survey of CLIP-style VLMs: pretraining objectives, prompt tuning and adapters for frozen VLMs, open-vocabulary distillation. Vocabulary and one comparison table for the related-work chapter. Does not cover generative VLMs or LoRA.
- `sameni2024_sf_clip.md` (sfclip2024). SF-CLIP, CVPR 2024. Masked distillation from frozen unimodal teachers to fix the fine-detail and compositionality weaknesses of contrastive training. Useful for describing why fashion attributes are hard for CLIP-style encoders.

The LoRA method

- `2106.09685_lora.md` (lora2021). The method the thesis uses. Low-rank update on frozen weights, no inference latency, rank matters less than which modules get adapted.
- `2308.06721_ip_adapter.md` (ipadapter2023). IP-Adapter. A different kind of adapter (image conditioning for a frozen diffusion model). Loosely relevant; a second example of small trainable add-ons on a frozen base, and background if image generation or try-on comes up.

Fashion-specific prior work

- `2504.17826_fashionm3.md` (fashionm3_2025). FashionM3. A fine-tuned unified VLM as a multi-round fashion assistant, with the FashionRec dataset of 331k LLM-written dialogues built from iFashion, Polyvore-519 and Fashion32. The closest prior work and the main comparison point for the styling-advice and compatibility tasks.

Evaluation and efficiency

- FashionM3 (above) is also the reference for how fashion dialogue has been evaluated so far (S-BERT, CLIP text and image similarity, a small user study) and for what I want to do better.
- `2511.20439_oc_vtp.md` (ocvtp2025). OC-VTP. Training-free vision token pruning, with results on Qwen2.5-VL. Not about fine-tuning or fashion; relevant only if inference cost becomes a concern.
