#!/usr/bin/env python3
"""Flag numbers and size tokens that a paraphrase introduced.

usage: check_numbers.py --original sizefit/val.jsonl --rewritten sizefit/val_paraphrased.jsonl

The sizefit job imports new_tokens() and drops a row on the spot; this
command line runs the same check over two finished files, pairing rows by
meta.teacher.source_id (or by position when that is missing). A token in the
rewrite that is not in the original user turn or answer is a hallucinated
number, and the row is not usable as training data.
"""
import argparse
import json
import re
import sys

LETTER_SIZE = re.compile(r"\b(?:XXS|XS|S|M|L|XL|XXL|2XL|3XL|4XL)\b")
SYSTEM_SIZE = re.compile(r"\b(US|UK|EU)\s?(\d+(?:\.\d+)?)\b")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
# "a medium" means M on a letter chart, so the words count as the letter.
# "runs small" in a fit note also maps to S, which is harmless: the note is
# in the original user turn, so the token is never new on its own.
WORD_SIZE = re.compile(r"\b(?:(extra)[ -])?(small|medium|large)\b", re.I)
WORD_LETTER = {"small": "S", "medium": "M", "large": "L"}


def tokens(text):
    found = set()
    for m in SYSTEM_SIZE.finditer(text):
        found.add(f"{m.group(1)} {m.group(2)}")
    for m in LETTER_SIZE.finditer(text):
        found.add(m.group(0))
    # Letter sizes go first and are blanked so the 3 of 3XL is not read as a number.
    for m in NUMBER.finditer(LETTER_SIZE.sub(" ", text)):
        found.add(m.group(0))
    for m in WORD_SIZE.finditer(text):
        found.add(("X" if m.group(1) else "") + WORD_LETTER[m.group(2).lower()])
    return found


def new_tokens(original, rewritten):
    return sorted(tokens(rewritten) - tokens(original))


def texts(row):
    user = next(m["content"] for m in reversed(row["messages"]) if m["role"] == "user")
    return user + "\n" + row["messages"][-1]["content"]


def check_rows(original_row, rewritten_row):
    return new_tokens(texts(original_row), texts(rewritten_row))


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main():
    # Imported here because jobs.py imports this module for the live check.
    from jobs import row_id

    ap = argparse.ArgumentParser()
    ap.add_argument("--original", required=True)
    ap.add_argument("--rewritten", required=True)
    args = ap.parse_args()

    originals = read(args.original)
    rewrites = read(args.rewritten)
    by_id = {row_id(r): r for r in originals}

    flagged = 0
    for i, rewrite in enumerate(rewrites):
        source_id = rewrite.get("meta", {}).get("teacher", {}).get("source_id")
        if source_id is None:
            if i >= len(originals):
                raise SystemExit(f"{args.rewritten} has more rows than {args.original} and no source ids to pair on")
            original, source_id = originals[i], f"line {i + 1}"
        elif source_id not in by_id:
            raise SystemExit(f"rewritten row {i + 1} points at {source_id}, which is not in {args.original}")
        else:
            original = by_id[source_id]
        new = check_rows(original, rewrite)
        if new:
            flagged += 1
            print(f"{source_id}: new tokens {', '.join(new)}")
    print(f"{flagged:,} of {len(rewrites):,} rewritten rows introduce a number or size token")
    sys.exit(1 if flagged else 0)


if __name__ == "__main__":
    main()
