# Environment for the ms-swift route

Versions below are the ones the ms-swift README (main branch, read on
18 October 2026) lists as recommended, or the ones its PyPI metadata for
4.6.0 pins. Where the docs give a range but no recommendation I write
"check current" rather than guess. `pip install ms-swift` with no pins
would also work today, because the package itself carries the upper
bounds, but a `requirements.txt` with explicit pins is what makes a run
reproducible six months from now.

## Python and CUDA

The README says Python 3.10 or newer and recommends 3.12; the comment at
the top of `requirements/install_all.sh` says 3.10 or 3.11. I use 3.11 as
the overlap. CUDA 12.8 or 13.0 recommended.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
```

## torch

Install torch first, from the PyTorch index for the CUDA on the machine.
The README recommends 2.8.0 or 2.11.0 (range is anything from 2.0).

```bash
pip install torch==2.8.0 torchvision --index-url https://download.pytorch.org/whl/cu128
```

Adjust the index URL to the installed CUDA. Check with
`python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.version.cuda)"`.

## ms-swift and the libraries it pins

```bash
pip install "ms-swift==4.6.0" \
            "transformers==5.12.1" \
            "trl==0.29.1" \
            "datasets==4.8.4" \
            "peft<0.21"
pip install qwen_vl_utils
```

Why these. `ms-swift 4.6.0` is the latest release (13 October 2026). Its
metadata requires `transformers>=4.33,<5.20.0`, `peft>=0.11,<0.21`,
`trl>=0.15,<1.0` and `datasets>=4.0,<4.8.5`. The README recommends
transformers 4.57.6 or 5.12.1, trl 0.29.1 and datasets 4.8.4. It gives no
recommended peft version, so I only pass the upper bound (pip resolves it
to 0.20.0 today; check current). `qwen_vl_utils` is installed unpinned in
the project's own `install_all.sh`, and the FAQ says ms-swift works with
any version of it for Qwen2.5-VL and Qwen3-VL; latest on PyPI is 0.0.14.

Optional pieces, only when needed:

```bash
pip install bitsandbytes            # QLoRA; the ms-swift example installs it unpinned, check current
pip install "deepspeed==0.18.9"     # multi-GPU only; README recommendation
pip install "flash-attn==2.8.3" --no-build-isolation   # pinned in install_all.sh; needs a matching torch/CUDA wheel
```

Without flash-attn, leave `--attn_impl` unset; the docs say ms-swift then
reads it from the model's `config.json`, which for Qwen2.5-VL means the
transformers default (sdpa). `--padding_free` and `--packing` want
flash-attn, so those stay off on a machine where it does not build.

Finish with `pip check` and `pip freeze > training/requirements.lock.txt`
so the exact set is recorded next to the run notes.

## Smoke test

Three steps, each one cheap, each one catching a different kind of
mistake.

First, the imports and versions.

```bash
python -c "import swift, transformers, peft, trl, datasets; print(swift.__version__, transformers.__version__, peft.__version__, trl.__version__, datasets.__version__)"
```

Second, the data. Make a 20-row JSONL (a few text-only rows, a few
single-image rows, one two-image row) under `datasets/processed/smoke/`
with the images beside it, and run the validator:

```bash
python data_prep/validate_jsonl.py --root datasets/processed/smoke --task-field datasets/processed/smoke/smoke.jsonl
```

It must say `20 good, 0 bad` and exit 0.

Third, ten training steps on that file. This downloads the 3B weights
from Hugging Face (`--use_hf true`), about 7.5 GB.

```bash
CUDA_VISIBLE_DEVICES=0 \
MAX_PIXELS=1003520 \
ROOT_IMAGE_DIR=$PWD/datasets/processed/smoke \
swift sft \
    --model Qwen/Qwen2.5-VL-3B-Instruct \
    --use_hf true \
    --dataset datasets/processed/smoke/smoke.jsonl \
    --split_dataset_ratio 0.2 \
    --tuner_type lora \
    --torch_dtype bfloat16 \
    --max_steps 10 \
    --per_device_train_batch_size 1 \
    --per_device_eval_batch_size 1 \
    --gradient_accumulation_steps 1 \
    --learning_rate 1e-4 \
    --lora_rank 8 \
    --lora_alpha 32 \
    --target_modules all-linear \
    --freeze_vit true \
    --freeze_aligner true \
    --max_length 2048 \
    --eval_steps 5 \
    --save_steps 10 \
    --logging_steps 1 \
    --output_dir output/smoke
```

What to look at in the log. Before training starts ms-swift logs the whole
module tree (`model: ...`) and then `model_parameter_info` with the
trainable count. The `lora_A`/`lora_B` wrappers should appear under the
language model only, nothing under `visual`, and the trainable count for
rank 8 on the 3B should be a few million out of 3.75 billion. (For
multimodal models ms-swift turns `all-linear` into a regex, so
`adapter_config.json` in the checkpoint shows a pattern rather than a
list; that is normal.) The warning `none of the inputs have
requires_grad=True` is expected with the ViT frozen (FAQ Q7). The loss
should be a finite number from step 1 and drift down over ten steps. If
rows get dropped with a "truncation" message, `--max_length` is too small
for the two-image row. `nvidia-smi` in another terminal should stay well
under 24 GB for the 3B.

Then check the adapter loads and answers on the held-out rows:

```bash
CUDA_VISIBLE_DEVICES=0 \
MAX_PIXELS=1003520 \
ROOT_IMAGE_DIR=$PWD/datasets/processed/smoke \
swift infer \
    --adapters output/smoke/v0-xxx/checkpoint-10 \
    --load_data_args true \
    --stream true \
    --max_new_tokens 256
```

`--load_data_args true` reuses the dataset arguments saved in the
checkpoint's `args.json`, so it runs on the validation split from the
training command. The answers will be nonsense after ten steps; the point
is that the adapter loads, the images are found, and the output is text.

Once this passes the same three steps are repeated for the 7B with
`--quant_method bnb --quant_bits 4` on a 24 GB card.
