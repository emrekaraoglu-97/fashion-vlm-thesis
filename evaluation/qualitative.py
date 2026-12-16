#!/usr/bin/env python3
"""Put a sample of test rows next to each model's answer, with the images.

usage: qualitative.py --eval-dir datasets/processed/eval --image-root datasets/processed
           --predictions runs/predictions --models base base_hint seed0
           --out runs/qualitative [--per-set 12] [--seed 0]

Writes one Markdown page per test file, with the input images scaled down
and copied next to it, the prompt, the reference answer and what each model
answered. The rows are drawn at random with a fixed seed, not picked, so the
pages show typical behaviour and can be quoted in the thesis as such. Rows
that a model has no prediction for yet are left out.
"""
import argparse
import json
import os
import random

from PIL import Image

SETS = ["sizefit_test", "sizefit_edge", "vqa_test_official", "vqa_test_2000", "compat_test_2000", "fitb_test_2000"]


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def predictions(path):
    return {p["id"]: p for p in read(path)} if os.path.exists(path) else {}


def quote(text):
    return "\n".join("> " + line for line in text.strip().splitlines()) or "> (empty)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-dir", required=True)
    ap.add_argument("--image-root", required=True)
    ap.add_argument("--predictions", required=True)
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-set", type=int, default=12)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--image-size", type=int, default=320)
    args = ap.parse_args()

    os.makedirs(os.path.join(args.out, "images"), exist_ok=True)
    for name in SETS:
        gold_path = os.path.join(args.eval_dir, name + ".jsonl")
        if not os.path.exists(gold_path):
            continue
        gold = read(gold_path)
        preds = {m: predictions(os.path.join(args.predictions, m, name + ".jsonl")) for m in args.models}
        models = [m for m in args.models if preds[m]]
        answered = [i for i in range(len(gold)) if all(i in preds[m] for m in models)]
        if not models or not answered:
            print(f"{name}: no predictions yet, skipped")
            continue
        rng = random.Random(args.seed)
        chosen = sorted(rng.sample(answered, min(args.per_set, len(answered))))
        lines = [f"# {name}", "",
                 f"{len(chosen)} rows drawn at random (seed {args.seed}) from the {len(answered):,} rows that "
                 f"every model has answered. Models: {', '.join(models)}.", ""]
        for i in chosen:
            row = gold[i]
            lines += [f"## Row {i}", ""]
            for k, rel in enumerate(row.get("images") or []):
                small = f"images/{name}_{i}_{k}.jpg"
                image = Image.open(os.path.join(args.image_root, rel)).convert("RGB")
                image.thumbnail((args.image_size, args.image_size))
                image.save(os.path.join(args.out, small), quality=80)
                lines.append(f"![{name} row {i} image {k + 1}]({small})")
            if row.get("images"):
                lines.append("")
            for turn in row["messages"][:-1]:
                lines += [f"**{turn['role']}**", "", quote(turn["content"].replace("<image>", "[image]")), ""]
            lines += ["**reference**", "", quote(row["messages"][-1]["content"]), ""]
            for m in models:
                p = preds[m][i]
                lines += [f"**{m}**", "", quote(p["prediction"])]
                if p.get("option_probs"):
                    lines.append("> ")
                    lines.append("> option probabilities: " + ", ".join(f"{k} {v:.2f}" for k, v in p["option_probs"].items()))
                lines.append("")
        with open(os.path.join(args.out, name + ".md"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        print(f"{name}: {len(chosen)} rows written")


if __name__ == "__main__":
    main()
