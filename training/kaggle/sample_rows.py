#!/usr/bin/env python3
"""Write a seeded random subset of a JSONL, keeping file order.

usage: sample_rows.py IN OUT N [--seed 0]

The same input, N and seed always give the same rows, so a subset built in
one session is the subset every later run scores against, and the base and
LoRA predictions on it line up for the paired bootstrap. N larger than the
file copies it whole.
"""
import argparse
import random


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp")
    ap.add_argument("out")
    ap.add_argument("n", type=int)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    with open(args.inp, encoding="utf-8") as f:
        lines = [line for line in f if line.strip()]
    keep = range(len(lines))
    if args.n < len(lines):
        keep = sorted(random.Random(args.seed).sample(range(len(lines)), args.n))
    with open(args.out, "w", encoding="utf-8") as f:
        for i in keep:
            f.write(lines[i])
    print(f"wrote {len(keep):,} of {len(lines):,} rows to {args.out} (seed {args.seed})")


if __name__ == "__main__":
    main()
