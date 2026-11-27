# Sources for setup_notes.md and environment.md

Everything was read on 18 October 2026. "clone" means I read the file in a
shallow clone of the repo's main branch made that day rather than through
the web page (GitHub tree and issue-list pages refuse automated fetches).
ms-swift clone was at commit 77f26d5 (4.7.0.dev0); LLaMA-Factory clone at
1fded91 (0.9.6.dev0).

## ms-swift

- https://swift.readthedocs.io/en/latest/Customization/Custom-dataset.html (data format; the SFT example block with a text row and image rows)
- https://swift.readthedocs.io/en/latest/Instruction/Command-line-parameters.html (tuner defaults, freeze flags, MAX_PIXELS, ROOT_IMAGE_DIR, truncation_strategy, use_hf)
- https://swift.readthedocs.io/en/latest/Instruction/Pre-training-and-Fine-tuning.html
- https://github.com/modelscope/ms-swift (README: install section, version table, quick start; clone)
- https://github.com/modelscope/ms-swift/blob/main/requirements/install_all.sh (clone)
- https://github.com/modelscope/ms-swift/blob/main/requirements/framework.txt (clone)
- https://github.com/modelscope/ms-swift/blob/main/examples/train/multimodal/caption.sh (22GiB comment; clone)
- https://github.com/modelscope/ms-swift/blob/main/examples/train/multimodal/ocr.sh (20GB comment; clone)
- https://github.com/modelscope/ms-swift/blob/main/examples/train/multimodal/lora_llm_full_vit/sft.sh (4 x 22GiB; also fetched raw)
- https://github.com/modelscope/ms-swift/blob/main/examples/train/multimodal/vit_gradient_checkpointing.sh (clone)
- https://github.com/modelscope/ms-swift/blob/main/examples/train/packing/qwen2_5_vl.sh (4 x 36GB; clone)
- https://github.com/modelscope/ms-swift/blob/main/examples/train/qlora/bnb/train.sh (10GB; clone)
- https://github.com/modelscope/ms-swift/blob/main/docs/source_en/BestPractices/Qwen3-VL-Best-Practice.md (mixed-modality LoRA run, 2 x 21GiB; clone)
- https://github.com/modelscope/ms-swift/blob/main/docs/source_en/Instruction/Frequently-asked-questions.md (Q7, Q16, Q59; clone)
- https://github.com/modelscope/ms-swift/blob/main/swift/pipelines/train/tuner.py (all-linear to regex for multimodal; clone)
- https://github.com/modelscope/ms-swift/blob/main/swift/pipelines/train/sft.py (model and parameter info logging; clone)
- https://github.com/modelscope/ms-swift/issues/5580 (eval_loss nan on Qwen2.5-VL-3B LoRA)
- https://github.com/modelscope/ms-swift/issues/5280 (LoRA on the AWQ checkpoint gives malformed output)
- https://github.com/modelscope/ms-swift/issues/3698 (title only, from search: no training with AWQ QLoRA)
- https://pypi.org/pypi/ms-swift/json and https://pypi.org/pypi/ms-swift/4.6.0/json (release date, requires_dist)

## LLaMA-Factory

- https://github.com/hiyouga/LLaMA-Factory (README: model table, hardware table, version table, install; clone)
- https://raw.githubusercontent.com/hiyouga/LLaMA-Factory/main/data/README.md (multimodal format, image-count rule, dataset_info columns)
- https://github.com/hiyouga/LLaMA-Factory/blob/main/data/mllm_demo.json (clone)
- https://github.com/hiyouga/LLaMA-Factory/blob/main/data/dataset_info.json (clone)
- https://github.com/hiyouga/LLaMA-Factory/blob/main/examples/train_lora/qwen3vl_lora_sft.yaml (clone)
- https://github.com/hiyouga/LLaMA-Factory/blob/main/examples/train_qlora/qwen3_lora_sft_otfq.yaml (clone)
- https://github.com/hiyouga/LLaMA-Factory/blob/main/examples/README.md (clone)
- https://github.com/hiyouga/LLaMA-Factory/blob/main/pyproject.toml (dependency pins; clone)
- https://github.com/hiyouga/LLaMA-Factory/blob/main/src/llamafactory/data/converter.py (media_dir resolution, missing images; clone)
- https://github.com/hiyouga/LLaMA-Factory/blob/main/src/llamafactory/data/collator.py (dummy image for image-free batches; clone)
- https://github.com/hiyouga/LLaMA-Factory/blob/main/src/llamafactory/hparams/finetuning_args.py (lora defaults, freeze flags; clone)
- https://github.com/hiyouga/LLaMA-Factory/blob/main/src/llamafactory/hparams/data_args.py and model_args.py (media_dir, image_max_pixels; clone)
- https://github.com/hiyouga/LLaMA-Factory/blob/main/src/llamafactory/model/model_utils/misc.py and visual.py (find_all_linear_modules, patch_target_modules, qwen2_5_vl composite entry; clone)
- https://github.com/hiyouga/LLaMA-Factory/blob/main/src/llamafactory/data/template.py (qwen2_vl template; clone)
- https://github.com/hiyouga/LlamaFactory/issues/5648 (mixed image and text datasets hang under ZeRO-3)
- https://github.com/hiyouga/LlamaFactory/issues/6938 (Qwen2.5-VL LoRA Conv3d target error)
- https://github.com/hiyouga/LlamaFactory/issues/7963 (title only, from search: AWQ LoRA on multiple GPUs)
- https://github.com/QwenLM/Qwen2.5-VL/issues/1299 (title only; page did not load: IndexError with batch size above 1)
- https://pypi.org/pypi/llamafactory/0.9.5/json (release date, requires_dist)

## transformers, peft, trl

- https://huggingface.co/learn/cookbook/fine_tuning_vlm_trl and the notebook source https://raw.githubusercontent.com/huggingface/cookbook/main/notebooks/en/fine_tuning_vlm_trl.ipynb (format_data, LoraConfig, SFTConfig, tested versions)
- https://huggingface.co/docs/trl/main/en/sft_trainer (VLM example with Qwen2.5-VL-3B, max_length=None note, default collator)
- https://huggingface.co/docs/trl/main/en/dataset_formats and https://raw.githubusercontent.com/huggingface/trl/main/docs/source/dataset_formats.md (vision dataset section, mixed text and vision note)
- https://raw.githubusercontent.com/huggingface/trl/main/trl/trainer/sft_trainer.py (DataCollatorForVisionLanguageModeling, images handling, keep_end refusal, assistant_only_loss requirement)
- https://raw.githubusercontent.com/huggingface/trl/main/examples/scripts/sft_vlm.py
- https://raw.githubusercontent.com/huggingface/peft/main/src/peft/utils/constants.py (default target module map)
- https://raw.githubusercontent.com/huggingface/peft/main/src/peft/tuners/tuners_utils.py (all-linear helper)
- https://huggingface.co/docs/transformers/main/en/model_doc/qwen2_5_vl (min_pixels/max_pixels examples)
- https://github.com/huggingface/transformers/releases/tag/v4.49.0 (release that added Qwen2.5-VL)
- https://github.com/huggingface/peft/issues/2880 (zero gradients on ViT qkv LoRA with reentrant checkpointing)
- https://github.com/huggingface/transformers/issues/40444 (IterableDataset with several images per row)
- https://github.com/unslothai/unsloth/issues/3271 (unstable training on Qwen2.5-VL text-only data)
- https://pypi.org/pypi/transformers/json, https://pypi.org/pypi/peft/json, https://pypi.org/pypi/trl/json, https://pypi.org/pypi/qwen-vl-utils/json, https://pypi.org/pypi/bitsandbytes/json, https://pypi.org/pypi/torch/json, https://pypi.org/pypi/datasets/json, https://pypi.org/pypi/accelerate/json (current versions and dates)

## Models

- https://huggingface.co/api/models?author=Qwen&search=Qwen2.5-VL (the eight repos)
- https://huggingface.co/api/models?author=Qwen&search=Qwen3-VL
- https://huggingface.co/api/models?author=Qwen&search=Qwen3.5
- https://huggingface.co/api/models/Qwen/Qwen2.5-VL-3B-Instruct and https://huggingface.co/api/models/Qwen/Qwen2.5-VL-7B-Instruct (parameter counts, last modified)
- https://huggingface.co/Qwen/Qwen2.5-VL-3B-Instruct (model card: pixel range, flash-attention advice, KeyError note)

## Other

- https://raw.githubusercontent.com/QwenLM/Qwen2.5-VL/main/qwen-vl-finetune/README.md (official finetune repo: tune_mm_* flags, LoRA defaults r 8 alpha 16, pixel limits)
- https://raw.githubusercontent.com/2U1/Qwen-VL-Series-Finetune/master/README.md (vision_lora, quantisation warning, mixed-modality with zero3)
- https://unsloth.ai/docs/basics/vision-fine-tuning (LoRA defaults, image size advice; no Qwen VRAM numbers)
- https://unsloth.ai/blog/vision (no Qwen VRAM numbers)
- https://www.f22labs.com/blogs/complete-guide-to-fine-tuning-qwen2-5-vl-model (the "below 18GB OOM" claim for the 3B)
- https://rocm.docs.amd.com/projects/ai-developer-hub/en/latest/notebooks/fine_tune/fine_tuning_lora_qwen2vl.html (Qwen2-VL-7B LoRA config on MI300X; no memory numbers)
- https://discuss.huggingface.co/t/valueerror-image-features-and-image-tokens-do-not-match/150302 (the token/feature mismatch error, LLaVA case)

## Kaggle plan (26 November 2026)

Read for training/README.md and the scripts under training/kaggle/. Kaggle's
own documentation pages (https://www.kaggle.com/docs/notebooks,
https://www.kaggle.com/docs/datasets) are rendered by script and returned
nothing to a plain fetch, so the limits come from secondary pages.

- https://academicweb.nd.edu/~dchiang/teaching/nlp/2023/kaggle.html (30 GPU hours a week, 9-hour interactive and 12-hour batch sessions, P100 and T4 x2)
- https://huggingface.co/datasets/John6666/knowledge_base_md_for_rag_1/raw/main/kaggle_20251121.md (a November 2025 summary of the same limits: 12-hour sessions, 32 GB RAM, about 20 GB under /kaggle/working, phone verification)
- https://llcuda.github.io/guides/kaggle-setup (T4 x2 as 2 x 15 GB, 12-hour sessions, internet toggle)
- https://github.com/Kaggle/docker-python/issues/1506 (/kaggle/working about 20 GB, October 2025)
- https://www.kaggle.com/product-announcements/512322 (private dataset quota doubled; the number was not readable)
- https://dev.to/ifeanyi_idiaye_3f6d81ed8a/run-deepseek-r-1-thinking-model-in-kaggle-notebook-using-ollama-5195 (Ollama installed with the install script and started in the background in a T4 x2 notebook, February 2025)
- https://dev.to/tahsine/free-35b-multimodal-llm-server-on-kaggle-gpu-accessible-from-any-openai-compatible-client-4m2h (llama.cpp on T4 x2; 12-hour sessions and 30 hours a week; a comment about an account ban for serving external clients)
- https://docs.ollama.com/api/openai-compatibility (vision with base64 images, response_format, temperature, max_tokens)
- https://docs.ollama.com/faq (OLLAMA_MODELS, OLLAMA_HOST, OLLAMA_NUM_PARALLEL, OLLAMA_MAX_LOADED_MODELS, OLLAMA_KEEP_ALIVE, one model on one GPU when it fits)
- https://ollama.com/library/gemma3 (tags and sizes, image input, Gemma terms)
- https://huggingface.co/api/models/google/gemma-3-12b-it (gated: manual)
- https://huggingface.co/api/models/Qwen/Qwen2.5-VL-3B-Instruct (not gated, 3.75B parameters)
- https://huggingface.co/api/datasets/mvasil/polyvore-outfits, .../tree/main, .../tree/main/disjoint, .../tree/main/data/disjoint (gated: auto, file layout and parquet sizes)
- https://swift.readthedocs.io/en/latest/Instruction/Command-line-parameters.html (4.7.0.dev0: tuner_type, add_version, resume_from_checkpoint, save_only_model, dataset#N, quant flags, use_hf, MAX_PIXELS, ROOT_IMAGE_DIR)
- https://huggingface.co/docs/transformers/main/en/model_doc/qwen2_5_vl (usage example)
- https://pypi.org/project/qwen-vl-utils/ and https://raw.githubusercontent.com/QwenLM/Qwen2.5-VL/main/qwen-vl-utils/src/qwen_vl_utils/vision_process.py (0.0.14; per-element min_pixels and max_pixels in fetch_image)
- https://raw.githubusercontent.com/Kaggle/kaggle-api/main/docs/datasets.md and .../docs/README.md (dataset create, version, download; authentication options including the legacy kaggle.json)
