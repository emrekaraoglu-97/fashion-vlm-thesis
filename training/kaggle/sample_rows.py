#!/usr/bin/env python3
"""Write a seeded random subset of a JSONL, in file order or shuffled.

usage: sample_rows.py IN OUT N [--seed 0] [--shuffle]

The same input, N and seed always give the same rows, so a subset built in
one session is the subset every later run scores against, and the base and
LoRA predictions on it line up for the paired bootstrap. N larger than the
file copies it whole. --shuffle also mixes the order of the subset, which
the teacher runs need: the Polyvore file lists every compatible outfit
before the incompatible ones, and a run that works through its input in
chunks should see both from the first chunk on.
"""
import argparse
import random


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp")
    ap.add_argument("out")
    ap.add_argument("n", type=int)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--shuffle", action="store_true")
    args = ap.parse_args()

    with open(args.inp, encoding="utf-8") as f:
        lines = [line for line in f if line.strip()]
    rng = random.Random(args.seed)
    keep = list(range(len(lines)))
    if args.n < len(lines):
        keep = sorted(rng.sample(range(len(lines)), args.n))
    if args.shuffle:
        rng.shuffle(keep)
    with open(args.out, "w", encoding="utf-8") as f:
        for i in keep:
            f.write(lines[i])
    print(f"wrote {len(keep):,} of {len(lines):,} rows to {args.out} (seed {args.seed})")


if __name__ == "__main__":
    main()
