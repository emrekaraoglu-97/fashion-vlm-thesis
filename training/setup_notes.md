# Training setup notes

Checked on 18 October 2026 against the live docs, the GitHub main branches
(shallow clones of ms-swift and LLaMA-Factory from that day) and PyPI. Every
URL is listed in `sources.md`. Where I could not verify a number I say so.

The question this note answers: which of the three common routes for LoRA
fine-tuning Qwen2.5-VL should the thesis start with, given that the training
set mixes image+text rows and text-only rows in one file, and whether one
24 GB or 48 GB card is enough for the 3B and the 7B.

## Which checkpoints exist right now

Under the `Qwen` organisation on Hugging Face there are exactly eight
Qwen2.5-VL repos: `Qwen2.5-VL-{3B,7B,32B,72B}-Instruct` and an `-AWQ` copy of
each. The 3B has 3.75B parameters and the 7B has 8.29B (safetensors counts
from the Hub API), all stored in bf16. Both were last modified in April 2025
and nothing has been added to the family since.

Qwen3-VL exists and is a year old by now. Dense `Qwen3-VL-{2B,4B,8B,32B}` in
Instruct and Thinking variants, MoE `30B-A3B` and `235B-A22B`, plus FP8 and
GGUF copies and, since January 2026, `Qwen3-VL-Embedding` and
`Qwen3-VL-Reranker`. Qwen3-VL spends one visual token per 32x32 pixels
instead of 28x28, so the pixel limits are expressed differently (ms-swift
uses `IMAGE_MAX_TOKEN_NUM` for it and `MAX_PIXELS` for Qwen2.5-VL). On top
of that, the Qwen3.5 series from February 2026 (0.8B, 2B, 4B, 9B, 27B,
35B-A3B and larger) is natively multimodal; every Qwen3.5 repo carries the
`image-text-to-text` pipeline tag.

All three routes below support Qwen3-VL as well, and LLaMA-Factory's current
example config is actually written for `Qwen3-VL-4B-Instruct`. Whether to
switch models is a decision for the supervisor meeting, not this note. The
thesis title says Qwen2.5-VL and the guideline was written for it, so I write
everything below for Qwen2.5-VL and point out where the switch would matter.

## Route 1: ms-swift

Latest release is 4.6.0 (PyPI, 13 October 2026); the main branch reports
4.7.0.dev0. It is the route the guideline recommends for mixed data, and
after reading the code and docs I agree.

Data format. The standard format is exactly the flat style in guideline
section 2: a `messages` list with `role`/`content` strings, `<image>` tags in
the content, and an `images` list. Copied from the custom dataset doc:

```jsonl
{"messages": [{"role": "user", "content": "Where is the capital of Zhejiang?"}, {"role": "assistant", "content": "The capital of Zhejiang is Hangzhou."}]}
{"messages": [{"role": "user", "content": "<image><image>What is the difference between the two images?"}, {"role": "assistant", "content": "The first one is a kitten, and the second one is a puppy."}], "images": ["/xxx/x.jpg", "/xxx/x.png"]}
```

Those two lines come from the same code block in the docs, so a text-only
row and a two-image row in one file is the documented case, not a hack. The
Qwen3-VL best-practice page goes further and trains one LoRA on a text
dataset, an OCR image dataset and a video dataset at once. The only thing
to watch is that the doc says image paths are "preferably absolute". We want
relative paths (guideline section 2), and ms-swift supports that through the
`ROOT_IMAGE_DIR` environment variable: relative paths resolve against it,
and without it they resolve against the current working directory. So every
training command sets `ROOT_IMAGE_DIR` to the dataset root that
`data_prep/validate_jsonl.py --root` was run with.

LoRA targets. `--tuner_type lora` is the default (older tutorials say
`--train_type`; that flag was renamed). `--target_modules` defaults to
`all-linear`, and the docs are explicit that for multimodal models this
attaches LoRA to the LLM only. `--freeze_vit` and `--freeze_aligner` default
to true and `--freeze_llm` to false; flipping them is how you extend LoRA to
the vision tower or the merger. Defaults are `lora_rank 8`, `lora_alpha 32`,
`lora_dropout 0.05`. There is also `--tuner_type lora_llm`, which is LoRA on
the LLM plus full training of ViT and merger, with separate `--vit_lr` and
`--aligner_lr`.

Launch command. This is `examples/train/multimodal/caption.sh` from the
repo with the model swapped to 3B, `--use_hf true` so it pulls from Hugging
Face instead of ModelScope, and our own JSONL:

```bash
CUDA_VISIBLE_DEVICES=0 \
MAX_PIXELS=1003520 \
ROOT_IMAGE_DIR=$PWD/datasets/processed \
swift sft \
    --model Qwen/Qwen2.5-VL-3B-Instruct \
    --use_hf true \
    --dataset datasets/processed/train.jsonl \
    --val_dataset datasets/processed/val.jsonl \
    --tuner_type lora \
    --torch_dtype bfloat16 \
    --num_train_epochs 2 \
    --per_device_train_batch_size 1 \
    --per_device_eval_batch_size 1 \
    --learning_rate 1e-4 \
    --lora_rank 16 \
    --lora_alpha 32 \
    --lora_dropout 0.05 \
    --target_modules all-linear \
    --freeze_vit true \
    --freeze_aligner true \
    --gradient_accumulation_steps 16 \
    --eval_steps 100 \
    --save_steps 100 \
    --save_total_limit 2 \
    --logging_steps 5 \
    --max_length 2048 \
    --output_dir output/qwen25vl3b_lora \
    --warmup_ratio 0.05 \
    --dataloader_num_workers 4
```

`MAX_PIXELS=1003520` is 1280 x 28 x 28, the value every ms-swift Qwen2.5-VL
example uses. The library default is 16384 x 28 x 28, which is far too many
tokens per image for a 24GB card. QLoRA is the same command plus
`--quant_method bnb --quant_bits 4 --bnb_4bit_compute_dtype bfloat16
--bnb_4bit_quant_type nf4 --bnb_4bit_use_double_quant true` (from
`examples/train/qlora/bnb/train.sh`).

Things people hit with Qwen2.5-VL on this route. The FAQ says the warning
`none of the inputs have requires_grad=True` is normal when the ViT is
frozen. The default `--truncation_strategy` is `delete`, so rows longer
than `--max_length` are dropped rather than truncated, and if too many are
dropped you get the confusing "Failed to retrieve the dataset" error (FAQ
Q59). Issue #5580 reports `eval_loss` that is always nan when LoRA-tuning
the 3B; the reporter traced it to a few bad rows in the validation split.
Issues #5280 and #3698 are people trying to LoRA the AWQ checkpoint and
getting broken outputs or no training; the maintainers' answer is to tune
the bf16 Instruct checkpoint instead, which is what we do anyway.

## Route 2: LLaMA-Factory

Latest release is 0.9.5 (PyPI, 30 May 2026); main is 0.9.6.dev0 with a
commit from 10 October 2026. The README's version table still says
transformers 4.49 minimum and torch 2.6 recommended, but `pyproject.toml` on
main pins `transformers>=4.55.0,<=5.8.0`, `peft>=0.18.0,<=0.18.1`,
`trl>=0.18.0,<=0.24.0` and `datasets<=4.0.0`. The table is stale; the
pyproject is what pip will enforce.

Data format. The record format is the same idea but the file has to be
registered in `data/dataset_info.json` before `--dataset` will find it. The
shipped `mllm_demo.json` already uses `role`/`content` keys:

```json
{
  "messages": [
    {"content": "<image>Who are they?", "role": "user"},
    {"content": "They're Kane and Gretzka from Bayern Munich.", "role": "assistant"}
  ],
  "images": ["mllm_demo_data/1.jpg"]
}
```

registered as

```json
"mllm_demo": {
  "file_name": "mllm_demo.json",
  "formatting": "sharegpt",
  "columns": {"messages": "messages", "images": "images"},
  "tags": {"role_tag": "role", "content_tag": "content", "user_tag": "user", "assistant_tag": "assistant"}
}
```

The data README states the rule "The number of images should be identical
to the `<image>` tokens in the conversations". A `.jsonl` file works
(`FILEEXT2TYPE` maps it to json). Relative image paths are joined with
`media_dir`, which defaults to `dataset_dir`, which defaults to `./data`,
so the dataset root is passed as `media_dir`.

Mixed rows. The data README says nothing about rows without images. The
code handles it: the converter turns a missing or empty `images` into
`None`, and the collator injects a 64x64 white dummy image into any batch
that has no images at all, with a comment that this avoids hangs under
ZeRO-3 and FSDP. The shipped example config trains `mllm_demo` together
with the text-only `identity` and `alpaca_en_demo` datasets. Issue #5648
(Qwen2-VL, mixed image and text datasets hanging under ZeRO-3) looks like
the bug that dummy image was added for; a commenter there says PR #6233
fixed it in 0.9.2, and the maintainer's first advice was to use ZeRO-2. So
mixing works, but it arrived as a fix rather than a design, and a small
mixed batch should be tested before a long run.

LoRA targets. `finetuning_type: lora` with `lora_target: all` (the
default). For composite models `all` is expanded to full module names and
the vision blocks, the patch embedding and the merger are excluded as long
as `freeze_vision_tower` and `freeze_multi_modal_projector` stay at their
default true. Defaults: `lora_rank 8`, `lora_alpha` = 2 x rank,
`lora_dropout 0.0`.

Launch. There is no Qwen2.5-VL yaml on main any more; the multimodal
example is `examples/train_lora/qwen3vl_lora_sft.yaml`. For Qwen2.5-VL you
change two lines, `model_name_or_path: Qwen/Qwen2.5-VL-3B-Instruct` and
`template: qwen2_vl` (the template still exists and is what the model table
lists for Qwen2-VL/Qwen2.5-VL/QVQ), then
`llamafactory-cli train examples/train_lora/qwen3vl_lora_sft.yaml`. The
example sets `image_max_pixels: 262144` (the argument default is
768 x 768 = 589,824), `lora_rank: 8`, `learning_rate: 1.0e-4`,
`num_train_epochs: 3.0`, cosine schedule with `warmup_ratio: 0.1`, batch 1
with `gradient_accumulation_steps: 8`, `bf16: true`, `cutoff_len: 2048`.
QLoRA is `quantization_bit: 4` plus `quantization_method: bnb` in the yaml
(the `train_qlora` examples show the pattern).

Things people hit. Issue #6938 (Qwen2.5-VL LoRA failing with
`Target module Conv3d(...) is not supported`) came from an old peft and
from LoRA landing on the vision patch embedding (a `Conv3d`). The thread
has no confirmed fix, but today `patch_embed` sits on the
`lora_conflict_keys` list for `qwen2_5_vl`, so `lora_target: all` skips it;
I take that to be the fix. Issue #7963 is LoRA on the AWQ checkpoint
across several GPUs failing. Qwen2.5-VL repo issue #1299 is an IndexError
with batch size above 1 through LLaMA-Factory; I could not load the page
to see if it is resolved.

## Route 3: transformers + peft + trl

The versions are the moving part here: transformers 5.20.1, peft 0.21.2
and trl 1.16.0 are all from the last three weeks. The Hugging Face
cookbook notebook "Fine-Tuning a Vision Language Model (Qwen2-VL-7B) with
TRL" is still on Qwen2-VL and says it was tested with `trl==0.22.0.dev0`,
`peft==0.17.1`, `bitsandbytes==0.47.0`, `qwen-vl-utils==0.0.11`, so it is
about a year behind the libraries.

Data format. The TRL style from guideline section 2: content is a list of
typed parts and `images` holds PIL images, not paths. From the cookbook:

```python
{"images": [sample["image"]],
 "messages": [
   {"role": "user", "content": [{"type": "image", "image": sample["image"]},
                                {"type": "text", "text": sample["query"]}]},
   {"role": "assistant", "content": [{"type": "text", "text": sample["label"][0]}]}]}
```

The TRL dataset-format doc has a note that mixing text-only and vision rows
"is possible, but it requires transformers version 4.57.0 or later", with a
text-only row written as `"images": []`. In the collator source the
`images` key must be present on every row (it is indexed directly), and
only when every row in a batch has an empty list are images dropped
entirely. So this route also does mixed data, provided every record carries
an `images` list, empty or not. Our flat JSONL would need a small
conversion step into this shape (split `<image>` tags into typed parts,
open the files as PIL images), which is easy but is one more place to get
the tag count wrong.

LoRA targets. There is no default. peft's built-in target map has entries
for `qwen2` and `qwen3` but none for `qwen2_5_vl`, so `LoraConfig` without
`target_modules` raises. The cookbook uses `["q_proj", "v_proj"]`. Passing
`"all-linear"` to plain peft is not the same as in ms-swift or
LLaMA-Factory: peft's helper walks every `nn.Linear` in the model and only
excludes the output head, so it would put LoRA on the vision tower's
attention and MLP and on the merger as well. To get LLM-only LoRA you pass
an explicit list or a regex anchored on the language model's module path.
Print `model.named_modules()` first: the LLM lives under `language_model`
and the ViT under `visual` in current transformers (that is what
LLaMA-Factory's registration for `qwen2_5_vl` keys on), but the prefix has
changed across transformers versions, so a regex copied from an old blog
post may silently match nothing.

Launch. The minimum from the TRL docs, copied verbatim:

```python
from trl import SFTConfig, SFTTrainer
from datasets import load_dataset

trainer = SFTTrainer(
    model="Qwen/Qwen2.5-VL-3B-Instruct",
    args=SFTConfig(max_length=None),
    train_dataset=load_dataset("trl-lib/llava-instruct-mix", split="train"),
)
trainer.train()
```

With LoRA you add `peft_config=LoraConfig(r=16, lora_alpha=32,
lora_dropout=0.05, target_modules=[...], task_type="CAUSAL_LM")` and the
cookbook's `SFTConfig` values (`learning_rate=2e-4`, `bf16=True`,
`gradient_checkpointing_kwargs={"use_reentrant": False}`,
`optim="adamw_torch_fused"`, `max_grad_norm=0.3`, `warmup_ratio=0.03`).
`max_length=None` is not optional: the doc says truncation can remove image
tokens and the trainer refuses `truncation_mode="keep_end"` on vision data
for that reason. Pixel limits are set on the processor
(`AutoProcessor.from_pretrained(..., min_pixels=256*28*28,
max_pixels=1024*28*28)` is the transformers doc's "save memory" example).

Things people hit. peft issue #2880: LoRA on the Qwen2.5-VL ViT `qkv`
layers gets zero gradients under reentrant gradient checkpointing because
`enable_input_require_grads` only touches the text embeddings; the
workaround is `use_reentrant: False`, which the cookbook already sets.
transformers issue #40444: streaming `IterableDataset` with several
images per row breaks because accelerate slices `pixel_values` by batch
size; the workaround is `dispatch_batches=False`. unsloth issue #3271 is a
report of unstable loss when training Qwen2.5-VL-3B on text-only rows
with the same settings that work on plain Qwen2.5-3B, with no resolution
in the thread; I note it because our size-and-fit task is text-only. The
model card still tells you to `pip install git+.../transformers` to avoid
`KeyError: 'qwen2_5_vl'`; that advice predates transformers 4.49.0
(February 2025), which is the release that added the model, and is not
needed any more.

## GPU memory

The only measured numbers I found are the comments at the top of the
ms-swift example scripts, which the maintainers write from their runs:

| What | Setting | Memory |
|---|---|---|
| Qwen2.5-VL-7B, LoRA on LLM only, rank 8, bf16 | batch 1, `MAX_PIXELS` 1003520, `max_length` 2048, gradient checkpointing on, 1 GPU | 22 GiB (`caption.sh`) |
| same, `max_length` 4096 | 1 GPU | 20 GB (`ocr.sh`) |
| Qwen2.5-VL-7B, LoRA on LLM + full ViT and merger | `max_length` 8192, ZeRO-2 on 4 GPUs | 22 GiB per GPU |
| Qwen2.5-VL-7B, LoRA, packing, flash-attn | ZeRO-2 on 4 GPUs | 36 GB per GPU |
| Qwen3-VL-4B, LoRA, mixed text + image + video, packing | ZeRO-2 on 2 GPUs | 21 GiB per GPU |
| Qwen2.5-7B-Instruct (text model), QLoRA bnb nf4, rank 8 | batch 1, `max_length` 2048 | 10 GB |

LLaMA-Factory's README table gives estimates for text models that line up:
16 GB for 7B LoRA in 16-bit, 10 GB for 8-bit QLoRA, 6 GB for 4-bit QLoRA.
The one third-party number I found for the 3B is from a blog post that says
anything below 18 GB led to frequent OOM with LoRA active and image grids
at full size, with no settings given, so I treat it as weak evidence. For
the 3B the arithmetic is the better guide: 3.75B parameters in bf16 is
about 7.5 GB of weights against 16.6 GB for the 7B, and the activation side
depends on `MAX_PIXELS` and `max_length` far more than on the model size.

So, with the ms-swift defaults above (ViT frozen, `MAX_PIXELS` 1003520,
`max_length` 2048, batch 1, gradient checkpointing): the 3B in bf16 LoRA
fits a 24 GB card with room; the 7B in bf16 LoRA is right at the edge of
24 GB (20 to 22 GB measured, before any eval batch or a long multi-image
row) and comfortable on 48 GB; the 7B in 4-bit QLoRA fits 24 GB easily.
Multi-image rows for the compatibility task push the sequence length up,
so for the 7B on 24 GB I would plan on QLoRA or a lower `MAX_PIXELS`, and
keep bf16 LoRA for the 48 GB card. The guideline's warning about not
combining quantisation with vision-tower LoRA does not bite here since the
ViT stays frozen.

## Recommendation

Start with ms-swift. The reasons, in order of weight: the mixed text-only
and image file is the documented standard format rather than something the
collator patches around; the LoRA-on-LLM-only default is exactly what
guideline section 8 recommends and needs no target list; `ROOT_IMAGE_DIR`
gives us relative paths without changing the data; the Qwen2.5-VL examples
come with measured memory numbers; and the release is days old and accepts
transformers 5.x, where LLaMA-Factory's last release is five months old and
pins older libraries. The pure transformers route is the right
tool later for anything the wrappers cannot express (custom loss masking,
odd evaluation hooks), and worth keeping warm because its data shape is
the one the Hugging Face ecosystem is converging on, but for the first
runs it costs a data conversion and a hand-written target-module list for
no benefit.

LLaMA-Factory is a fine second choice and I would switch to it only if
ms-swift breaks on something specific; its data format is close enough
that the same JSONL plus a `dataset_info.json` entry would work.

## First run config

Taken from guideline section 8 and the ms-swift defaults, for
Qwen2.5-VL-3B-Instruct on one 24 GB card:

| Setting | Value | Why |
|---|---|---|
| tuner | `lora`, `target_modules all-linear`, ViT and merger frozen | guideline 8: tasks are vocabulary and judgment, not new perception |
| rank / alpha | 16 / 32 | guideline suggests rank 16 alpha 16; ms-swift examples use alpha = 2 x rank, and LLaMA-Factory defaults to the same, so I take 32 |
| dropout | 0.05 | guideline middle ground, also the ms-swift default |
| learning rate | 1e-4, cosine, warmup 0.05 | every ms-swift multimodal example; cookbook uses 2e-4 with a smaller rank |
| epochs | 2 | examples use 1 to 3; our set is small, so start at 2 and look at the eval curve |
| batch | 1 per device, grad accumulation 16 | effective batch 16, same as the examples |
| `MAX_PIXELS` | 1003520 (1280 x 28 x 28) | the ms-swift example value; drop to 802816 (1024 x 28 x 28) if the 7B OOMs |
| `max_length` | 2048 for single-image tasks, 4096 when the compatibility rows are in the mix | at `MAX_PIXELS` 1003520 one image is up to 1280 visual tokens, so two images can exceed 2048 before any text, and over-long rows are silently deleted |
| dtype | bf16 | every example in all three routes uses it |

The 7B run reuses the config with `--quant_method bnb --quant_bits 4` on
24 GB, or unchanged on 48 GB. Vision-tower LoRA (`--freeze_vit false`)
stays off until an evaluation shows the base model's visual features are
the bottleneck, which is the guideline's own rule.

One thing I have not settled: ms-swift sets one `MAX_PIXELS` for the whole
run, while the per-sample `chat_template_kwargs` field in the dataset can
override `max_pixels` row by row (needs ms-swift 4.3 or newer). That would
let the two-image compatibility rows use a smaller resolution than the
single-image VQA rows. Worth trying once the first run is stable.


## Image budget for the multi-image rows (added 26 Oct)

Polyvore rows carry up to 8 item images (compatibility) or 11 (fill in the
blank with four candidates). Qwen2.5-VL spends roughly one token per 28x28
patch after merging, so an image capped at 448x448 costs about 256 tokens and
the worst FITB prompt about 2,800 visual tokens plus text. The product photos
are small items on white backgrounds, so 448 pixels loses nothing that
matters. Set MAX_PIXELS to 448*448 (200704) for the compat and fitb rows and
keep max_length at 4096; the single-image VQA rows can use the default
higher resolution if they are trained in a separate pass, otherwise the same
cap applies to everything in the mixed file, which is acceptable for a first
run.
