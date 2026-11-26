#!/usr/bin/env python3
"""Draw rows from a processed JSONL into a CSV that can be checked in a spreadsheet.

usage: sample_for_review.py datasets/processed/sizefit/test.jsonl --n 50 --seed 0 --out evaluation/review/sizefit_test.csv

The id column follows the metric scripts: the record's own top-level id if it
has one, otherwise its 0-based line number. apply_review.py reads the filled
CSV back with the same rule, so the JSONL must not be regenerated in between.
"""
import argparse
import csv
import json
import random

COLUMNS = ["id", "user", "images", "answer", "ok", "fix", "note"]


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def record_id(record, line_no):
    return record["id"] if "id" in record else line_no


def context(record):
    # Everything the reviewer needs to judge the last assistant turn. The
    # system turn is left out because it is the same on every row of a task.
    # A multi-turn dialogue keeps its earlier assistant turns, labelled, so
    # the follow-up question makes sense on its own.
    turns = [t for t in record["messages"][:-1] if t["role"] != "system"]
    if len(turns) == 1:
        return turns[0]["content"]
    return "\n\n".join(f"[{t['role']}] {t['content']}" for t in turns)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl")
    ap.add_argument("--n", type=int, required=True, help="how many rows to draw")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", required=True, help="CSV to write")
    args = ap.parse_args()

    rows = read_jsonl(args.jsonl)
    picks = sorted(random.Random(args.seed).sample(range(len(rows)), args.n))

    # utf-8-sig so that Excel shows accents instead of mojibake; the reader
    # side strips the mark again.
    with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        for i in picks:
            record = rows[i]
            writer.writerow([
                record_id(record, i),
                context(record),
                ";".join(record.get("images", [])),
                record["messages"][-1]["content"],
                "", "", "",
            ])
    print(f"wrote {len(picks)} of {len(rows):,} rows to {args.out} (seed {args.seed})")


if __name__ == "__main__":
    main()
