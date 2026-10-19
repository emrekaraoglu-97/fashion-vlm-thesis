#!/usr/bin/env python3
"""Sample styling-advice scenarios into a JSONL of teacher prompts.

usage: make_scenarios.py --n 2000 --seed 1 --out scenarios.jsonl

Each line is one scenario the teacher turns into a dialogue later. Nothing
here calls a model; this just fixes the distribution so it can be audited
before any generation money is spent.
"""
import argparse
import json
import random
from collections import Counter

import seeds


def one(rng):
    occasion = rng.choice(list(seeds.occasions))
    turns = rng.choice([2, 3, 3, 4])
    owned = rng.sample(seeds.owned_items, k=rng.choice([1, 2, 2, 3]))
    budget = rng.choice(seeds.budgets)
    # "Starting from scratch" cannot sit next to other owned items, and a
    # customer with nothing suitable cannot also have a no-purchase budget.
    if seeds.owned_items[-1] in owned:
        owned = [seeds.owned_items[-1]]
        while budget == seeds.budgets[-1]:
            budget = rng.choice(seeds.budgets)
    return {
        "occasion": occasion,
        "climate": rng.choice(seeds.climates),
        "budget": budget,
        "dress_code": rng.choice(seeds.occasions[occasion]),
        "owned": owned,
        "constraint": rng.choice(seeds.constraints),
        "voice": rng.choice(seeds.voices),
        "self_statement": rng.choice(seeds.self_statements),
        "turns": turns,
        # Roughly one in six dialogues is grounded in a photo of an owned item.
        # The image itself is attached at generation time from the Polyvore or
        # DeepFashion-MultiModal pool; here we only mark that it is wanted.
        "with_image": rng.random() < 1 / 6,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    rng = random.Random(args.seed)
    rows = [one(rng) for _ in range(args.n)]

    with open(args.out, "w", encoding="utf-8") as f:
        for i, row in enumerate(rows):
            row["scenario_id"] = f"adv{args.seed}_{i:05d}"
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"wrote {len(rows):,} scenarios to {args.out}")
    for key in ("occasion", "constraint", "turns", "with_image"):
        counts = Counter(str(r[key]) for r in rows)
        least = counts.most_common()[-1]
        print(f"{key}: {len(counts)} values, rarest is {least[0]!r} with {least[1]}")


if __name__ == "__main__":
    main()
