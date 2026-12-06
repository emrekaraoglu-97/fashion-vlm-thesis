#!/usr/bin/env python3
"""Count the style, occasion and confidence labels in a teacher-labelled file.

usage: label_counts.py datasets/processed/style/train.jsonl
"""
import json
import sys
from collections import Counter

for path in sys.argv[1:]:
    rows = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
    print(f"{path}: {len(rows):,} rows")
    for key in ("style", "occasion", "confidence"):
        counts = Counter(str(r.get("meta", {}).get(key)) for r in rows)
        print(f"  {key}:")
        for label, n in counts.most_common():
            print(f"    {n:6,}  {100 * n / len(rows):5.1f}%  {label}")
