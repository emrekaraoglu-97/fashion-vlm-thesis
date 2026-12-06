#!/usr/bin/env python3
"""Run the base Qwen2.5-VL model, or the base plus a LoRA checkpoint, over a
test JSONL and write one prediction per line in the format
evaluation/metrics/README.md expects.

usage: predict.py --test datasets/processed/sizefit/test.jsonl --out runs/base/sizefit.jsonl \
                  [--adapter runs/seed0/checkpoint-1200] [--image-root datasets/processed] \
                  [--model Qwen/Qwen2.5-VL-3B-Instruct] [--max-pixels 200704] \
                  [--max-new-tokens 256] [--dtype float16] [--load-4bit] [--limit N] [--dry-run N]

Each output line is {"id": <0-based line index in --test>, "prediction": <text>,
"task": <task>}. The file is appended to and rows whose id is already there
are skipped, so a run that was cut off is continued by the same command.
Everything before the last assistant turn is the prompt, so a multi-turn
advice row asks the model for the final stylist reply. `<image>` tags are
replaced by the row's images in order and every image is capped at
--max-pixels through qwen_vl_utils, the same cap the training run uses.

--dry-run N prints the converted prompts for the first N rows and exits
without loading torch, which is how the conversion is checked on a machine
with no GPU.
"""
import argparse
import json
import os
import re
import sys
import time


def read_rows(path, limit=0):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
            if limit and len(rows) >= limit:
                break
    return rows


def ids_done(path):
    done = set()
    if os.path.exists(path):
        # A copy saved while the file was being written can end in half a
        # line. Cut it off, or the next row would be glued onto it.
        with open(path, "rb+") as f:
            data = f.read()
            if data and not data.endswith(b"\n"):
                f.truncate(data.rfind(b"\n") + 1)
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    done.add(json.loads(line)["id"])
    return done


def to_chat(record, image_root, max_pixels):
    """The row's turns up to the gold answer, in the typed-content form the
    processor's chat template and qwen_vl_utils read."""
    turns = record["messages"]
    if turns[-1]["role"] != "assistant":
        raise ValueError("last turn is not an assistant turn")
    prompt_turns = turns[:-1]
    paths = list(record.get("images") or [])
    tags = sum(t["content"].count("<image>") for t in prompt_turns if t["role"] == "user")
    if tags != len(paths):
        raise ValueError(f"{tags} <image> tags but {len(paths)} images")
    queue = list(paths)
    chat = []
    for turn in prompt_turns:
        if turn["role"] != "user" or "<image>" not in turn["content"]:
            chat.append({"role": turn["role"], "content": [{"type": "text", "text": turn["content"]}]})
            continue
        parts = []
        for i, piece in enumerate(re.split(r"<image>", turn["content"])):
            if i:
                parts.append({"type": "image", "image": os.path.join(image_root, queue.pop(0)),
                              "max_pixels": max_pixels})
            if piece:
                parts.append({"type": "text", "text": piece})
        chat.append({"role": "user", "content": parts})
    return chat


def show(idx, chat):
    print(f"--- row {idx} ---")
    for turn in chat:
        for part in turn["content"]:
            if part["type"] == "image":
                print(f"[{turn['role']}] <image {part['image']} max_pixels={part['max_pixels']}>")
            else:
                print(f"[{turn['role']}] {part['text']}")


def load_model(args):
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor

    dtype = {"float16": torch.float16, "bfloat16": torch.bfloat16}[args.dtype]
    kwargs = {"dtype": dtype, "device_map": "auto"}
    if args.load_4bit:
        from transformers import BitsAndBytesConfig
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=dtype)
    model = AutoModelForImageTextToText.from_pretrained(args.model, **kwargs)
    processor = AutoProcessor.from_pretrained(args.model)
    if args.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, args.adapter)
        # Merging makes generation as fast as the base model; a 4-bit base
        # cannot be merged into, so the adapter stays attached there.
        if not args.load_4bit:
            model = model.merge_and_unload()
    model.eval()
    print(f"loaded {args.model}" + (f" + {args.adapter}" if args.adapter else "")
          + f" on {model.device}, {args.dtype}" + (", 4-bit base" if args.load_4bit else ""))
    return model, processor


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", required=True, help="gold JSONL; the assistant turn is never read")
    ap.add_argument("--out", required=True, help="prediction JSONL, appended to")
    ap.add_argument("--adapter", help="peft adapter folder, for example an ms-swift checkpoint-N")
    ap.add_argument("--image-root", default="datasets/processed", help="folder the rows' image paths are relative to")
    ap.add_argument("--model", default="Qwen/Qwen2.5-VL-3B-Instruct")
    ap.add_argument("--max-pixels", type=int, default=200704, help="per-image cap, 448 x 448 by default")
    ap.add_argument("--max-new-tokens", type=int, default=256)
    ap.add_argument("--dtype", choices=["float16", "bfloat16"], default="float16", help="float16 on T4 and P100")
    ap.add_argument("--load-4bit", action="store_true", help="nf4 base through bitsandbytes")
    ap.add_argument("--limit", type=int, default=0, help="only the first N rows")
    ap.add_argument("--dry-run", type=int, default=0, metavar="N", help="print N converted prompts and exit")
    args = ap.parse_args()

    rows = read_rows(args.test, args.limit)
    if args.dry_run:
        for idx, record in enumerate(rows[: args.dry_run]):
            show(idx, to_chat(record, args.image_root, args.max_pixels))
        print(f"{len(rows):,} rows in {args.test}; nothing written")
        return

    done = ids_done(args.out)
    todo = [(idx, r) for idx, r in enumerate(rows) if idx not in done]
    print(f"{len(rows):,} rows, {len(done):,} already in {args.out}, {len(todo):,} to do")
    if not todo:
        return

    import torch
    from qwen_vl_utils import process_vision_info

    model, processor = load_model(args)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    started = time.time()
    with open(args.out, "a", encoding="utf-8") as out:
        for n, (idx, record) in enumerate(todo, 1):
            chat = to_chat(record, args.image_root, args.max_pixels)
            text = processor.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)
            images, videos = process_vision_info(chat)
            inputs = processor(text=[text], images=images, videos=videos, padding=True,
                               return_tensors="pt").to(model.device)
            with torch.inference_mode():
                generated = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False)
            new_tokens = generated[0, inputs["input_ids"].shape[1]:]
            prediction = processor.batch_decode([new_tokens], skip_special_tokens=True,
                                                clean_up_tokenization_spaces=False)[0].strip()
            out.write(json.dumps({"id": idx, "prediction": prediction, "task": record.get("task")},
                                 ensure_ascii=False) + "\n")
            out.flush()
            if n % 50 == 0 or n == len(todo):
                rate = (time.time() - started) / n
                print(f"{n:,}/{len(todo):,} rows, {rate:.1f} s/row, about {rate * (len(todo) - n) / 60:.0f} min left")
    print(f"wrote {len(todo):,} predictions to {args.out}")


if __name__ == "__main__":
    main()
