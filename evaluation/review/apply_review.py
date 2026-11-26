#!/usr/bin/env python3
"""Apply a filled review CSV to the JSONL it was sampled from.

usage: apply_review.py evaluation/review/done/sizefit_test.csv datasets/processed/sizefit/test.jsonl --out datasets/processed/sizefit/test_reviewed.jsonl

Writes only the reviewed rows, in file order: rows marked ok as they were,
rows marked fix with the last assistant turn replaced by the fix column, and
rows marked drop left out. Every kept row gets meta.review with the verdict,
the note and, for a fix, the answer it replaced.
"""
import argparse
import collections
import csv
import json
import os

VERDICTS = {"ok", "fix", "drop"}
COLUMNS = {"id", "user", "images", "answer", "ok", "fix", "note"}


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def normalise(text):
    # Spreadsheets turn newlines into \r\n and add or lose a trailing one.
    return text.replace("\r\n", "\n").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("jsonl")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    rows = read_jsonl(args.jsonl)
    index = {}
    for i, record in enumerate(rows):
        key = record["id"] if "id" in record else i
        # The CSV gives every id back as a string.
        index[str(key)] = i

    with open(args.csv, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{args.csv}: missing column(s) {sorted(missing)}")
        reviews = list(reader)

    decisions = {}
    for n, row in enumerate(reviews, 2):
        key = row["id"].strip()
        if key not in index:
            raise ValueError(f"{args.csv} line {n}: id {key!r} matches no record in {args.jsonl}")
        if key in decisions:
            raise ValueError(f"{args.csv} line {n}: id {key!r} appears twice")
        verdict = row["ok"].strip().lower()
        fix = normalise(row["fix"])
        if not verdict:
            raise ValueError(f"{args.csv} line {n} (id {key}): ok column is blank; fill ok, fix or drop")
        if verdict not in VERDICTS:
            raise ValueError(f"{args.csv} line {n} (id {key}): ok column is {row['ok']!r}, expected ok, fix or drop")
        if verdict == "fix" and not fix:
            raise ValueError(f"{args.csv} line {n} (id {key}): marked fix but the fix column is empty")
        if verdict != "fix" and fix:
            raise ValueError(f"{args.csv} line {n} (id {key}): marked {verdict} but the fix column has text; clear one of them")
        record = rows[index[key]]
        if normalise(row["answer"]) != normalise(record["messages"][-1]["content"]):
            raise ValueError(f"{args.csv} line {n} (id {key}): answer column differs from the JSONL; "
                             f"was the file regenerated after the sample was drawn?")
        decisions[key] = (verdict, fix, row["note"].strip())

    kept = []
    dropped = collections.Counter()
    corrected = 0
    for i, record in enumerate(rows):
        key = str(record["id"] if "id" in record else i)
        if key not in decisions:
            continue
        verdict, fix, note = decisions[key]
        if verdict == "drop":
            dropped[note or "(no note)"] += 1
            continue
        review = {"verdict": verdict, "note": note, "csv": os.path.basename(args.csv)}
        if verdict == "fix":
            review["original_answer"] = record["messages"][-1]["content"]
            record["messages"][-1]["content"] = fix
            corrected += 1
        record.setdefault("meta", {})["review"] = review
        kept.append(record)

    with open(args.out, "w", encoding="utf-8") as f:
        for record in kept:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    n_dropped = sum(dropped.values())
    print(f"{len(decisions)} reviewed: kept {len(kept)} ({corrected} corrected), dropped {n_dropped}")
    for note, count in dropped.most_common():
        print(f"  dropped {count}: {note}")
    print(f"wrote {len(kept)} rows to {args.out}")


if __name__ == "__main__":
    main()
