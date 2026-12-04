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
    ruled_out = [c for key, cs in seeds.climates_ruled_out.items() if key in occasion for c in cs]
    row = {
        "occasion": occasion,
        "climate": rng.choice([c for c in seeds.climates if c not in ruled_out]),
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
    row["says_first"], row["says_later"] = what_the_customer_says(row, rng)
    return row


def what_the_customer_says(row, rng):
    """Which facts the customer states, and when. The teacher is shown these
    and nothing else from the scenario, so the stylist it writes cannot know
    more than the customer has said. The occasion is always in the first
    message and is not listed."""
    facts = ["climate", "budget", "owned"]
    if row["dress_code"] != "none":
        facts.append("dress_code")
    if row["constraint"] != "no constraints":
        facts.append("constraint")
    if row["self_statement"]:
        facts.append("self_statement")
    low, high = seeds.facts_in_first_message[row["voice"]]
    first = set(rng.sample(facts, k=min(len(facts), rng.randint(low, high))))
    # Half the dialogues have the customer add one more thing later on, which
    # the stylist then has to work in. Only facts the leak check can see are
    # eligible, so a stylist that uses one too early is caught.
    eligible = [f for f in facts if f not in first and
                (f in ("budget", "owned") or
                 (f in ("constraint", "self_statement") and seeds.is_customer_only(row[f])))]
    later = [rng.choice(eligible)] if eligible and rng.random() < 0.5 else []
    return [f for f in facts if f in first], later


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
    stated = Counter(len(r["says_first"]) for r in rows)
    print("facts in the first message:", ", ".join(f"{k}: {stated[k]}" for k in sorted(stated)))
    print(f"one more fact later: {sum(bool(r['says_later']) for r in rows)}")


if __name__ == "__main__":
    main()
