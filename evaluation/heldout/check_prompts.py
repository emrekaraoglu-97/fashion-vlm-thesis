#!/usr/bin/env python3
"""Check the hand-written held-out prompt files before they are frozen.

usage: check_prompts.py [--threshold 0.5] [advice_prompts.jsonl] [vqa_open_prompts.jsonl]

Exits 1 on any problem: a bad or missing field, turns that disagree with
the followup field, a repeated id, a repeated text, two texts that share
most of their content words, or body talk. With no paths it checks both
files next to it.
"""
import argparse
import collections
import itertools
import json
import os
import re
import sys

OCCASIONS = ["office/business", "smart casual", "everyday casual", "evening/party",
             "formal event/wedding guest", "outdoor/active", "beach/holiday"]
CONSTRAINTS = ["none", "practical", "budget", "dress code", "owns items", "climate"]
VQA_TYPES = ["open", "why", "describe", "compare-within-image", "cannot-tell"]
# The short names the Fashionpedia converter writes into meta.category.
CATEGORIES = ["shirt", "top", "sweater", "cardigan", "jacket", "vest", "pants", "shorts",
              "skirt", "coat", "dress", "jumpsuit", "cape"]

ADVICE_KEYS = {"id", "text", "occasion_group", "constraint_type", "with_image", "turns", "notes"}
VQA_KEYS = {"id", "question", "needs", "type", "category_hint"}

# Words that say something about the wearer's body rather than the clothes.
# The guideline bans them from training data and they do not belong in the
# test prompts either; a neutral fact (tall, pregnant, size 18) is fine.
BODY_TALK = ["flatter", "flattering", "unflattering", "slimming", "elongate", "chubby",
             "skinny", "curvy", "curves", "bulge", "hide my", "disguise my", "fat ", "fat."]

# Function words plus the question frames ("what makes", "why would someone
# say", "in the photo") that every prompt shares, so the overlap score is
# about the garment and attribute words.
STOPWORDS = set("""
a an the i im i'm ive i've my me we our is it its this that these those to for of on in at and or
with do does did what which how can could would should be am are was were have has had need want
so but if any some there here like got get go going really please thanks thank hi hello hey just
about from as by up out not no one something anything also too very kind bit lot than them they
you your will ill i'll dont don't cant can't wont won't wear wearing wore outfit look looks looking
help ideas idea suggestions tips think ok okay yeah well way thing things all more most
makes make rather say says suggest suggests tell tells someone call called photo image picture
why might even though made
""".split())


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if line.strip():
                rows.append((n, json.loads(line)))
    return rows


def words(text):
    text = re.sub(r"'s\b", "", text.lower())
    return set(re.findall(r"[a-z0-9']+", text)) - STOPWORDS


def normalise(text):
    return " ".join(re.findall(r"[a-z0-9']+", text.lower()))


def check_advice(path, problems, threshold):
    rows = read_jsonl(path)
    ids = collections.Counter()
    texts = {}
    followups = {}
    for n, r in rows:
        where = f"{path}:{n}"
        extra = set(r) - ADVICE_KEYS - {"followup"}
        missing = ADVICE_KEYS - set(r)
        if extra:
            problems.append(f"{where}: unknown field(s) {sorted(extra)}")
        if missing:
            problems.append(f"{where}: missing field(s) {sorted(missing)}")
            continue
        ids[r["id"]] += 1
        if not isinstance(r["text"], str) or not r["text"].strip():
            problems.append(f"{where}: empty text")
        if r["occasion_group"] not in OCCASIONS:
            problems.append(f"{where}: occasion_group {r['occasion_group']!r}")
        if r["constraint_type"] not in CONSTRAINTS:
            problems.append(f"{where}: constraint_type {r['constraint_type']!r}")
        if r["with_image"] is not False:
            problems.append(f"{where}: with_image must be false for now")
        if r["turns"] not in (1, 2):
            problems.append(f"{where}: turns is {r['turns']!r}, expected 1 or 2")
        has_followup = isinstance(r.get("followup"), str) and r["followup"].strip() != ""
        if r["turns"] == 2 and not has_followup:
            problems.append(f"{where}: turns is 2 but there is no followup")
        if r["turns"] == 1 and "followup" in r:
            problems.append(f"{where}: turns is 1 but a followup is present")
        if not isinstance(r["notes"], str) or not r["notes"].strip():
            problems.append(f"{where}: empty notes")
        for field in ("text", "followup"):
            value = r.get(field, "")
            low = " " + value.lower() + " "
            for word in BODY_TALK:
                if word in low:
                    problems.append(f"{where}: {field} has body talk ({word.strip()!r})")
        texts[r["id"]] = r["text"]
        if has_followup:
            followups[r["id"]] = r["followup"]

    dup_ids = [k for k, c in ids.items() if c > 1]
    if dup_ids:
        problems.append(f"{path}: repeated id(s) {dup_ids}")
    duplicates(path, "text", texts, problems)
    duplicates(path, "followup", followups, problems)
    near_duplicates(path, texts, problems, threshold)

    print(f"{path}: {len(rows)} prompts")
    table = collections.Counter((r["occasion_group"], r["constraint_type"]) for _, r in rows)
    print_table(table)
    turns = collections.Counter(r["turns"] for _, r in rows)
    print("  turns: " + ", ".join(f"{k}: {v}" for k, v in sorted(turns.items())))


def check_vqa(path, problems, threshold):
    rows = read_jsonl(path)
    ids = collections.Counter()
    texts = {}
    for n, r in rows:
        where = f"{path}:{n}"
        extra = set(r) - VQA_KEYS
        missing = VQA_KEYS - set(r)
        if extra:
            problems.append(f"{where}: unknown field(s) {sorted(extra)}")
        if missing:
            problems.append(f"{where}: missing field(s) {sorted(missing)}")
            continue
        ids[r["id"]] += 1
        if not isinstance(r["question"], str) or not r["question"].strip():
            problems.append(f"{where}: empty question")
        needs = r["needs"]
        if not isinstance(needs, list) or not needs or not all(isinstance(x, str) and x.strip() for x in needs):
            problems.append(f"{where}: needs must be a non-empty list of strings")
        if r["type"] not in VQA_TYPES:
            problems.append(f"{where}: type {r['type']!r}")
        hint = r["category_hint"]
        parts = hint.split("+") if isinstance(hint, str) else []
        if hint == "any":
            pass
        elif len(parts) == 1 and parts[0] in CATEGORIES:
            pass
        elif len(parts) == 2 and all(p in CATEGORIES for p in parts) and parts[0] != parts[1]:
            pass
        else:
            problems.append(f"{where}: category_hint {hint!r} is not a category, 'any' or 'a+b'")
        if (r["type"] == "compare-within-image") != (len(parts) == 2):
            problems.append(f"{where}: compare-within-image questions and only they take an 'a+b' hint")
        low = " " + r["question"].lower() + " "
        for word in BODY_TALK:
            if word in low:
                problems.append(f"{where}: question has body talk ({word.strip()!r})")
        texts[r["id"]] = r["question"]

    dup_ids = [k for k, c in ids.items() if c > 1]
    if dup_ids:
        problems.append(f"{path}: repeated id(s) {dup_ids}")
    duplicates(path, "question", texts, problems)
    near_duplicates(path, texts, problems, threshold)

    print(f"{path}: {len(rows)} questions")
    types = collections.Counter(r["type"] for _, r in rows)
    print("  by type: " + ", ".join(f"{t}: {types.get(t, 0)}" for t in VQA_TYPES))
    hints = collections.Counter(r["category_hint"] for _, r in rows)
    print("  by category_hint: " + ", ".join(f"{k}: {v}" for k, v in sorted(hints.items(), key=lambda kv: -kv[1])))


def duplicates(path, field, texts, problems):
    seen = {}
    for key, text in texts.items():
        norm = normalise(text)
        if norm in seen:
            problems.append(f"{path}: {field} of {key} repeats {seen[norm]}")
        else:
            seen[norm] = key


def near_duplicates(path, texts, problems, threshold):
    bags = {k: words(t) for k, t in texts.items()}
    for a, b in itertools.combinations(sorted(bags), 2):
        wa, wb = bags[a], bags[b]
        if not wa or not wb:
            continue
        score = len(wa & wb) / len(wa | wb)
        if score >= threshold:
            problems.append(f"{path}: {a} and {b} share {score:.2f} of their content words "
                            f"({', '.join(sorted(wa & wb))})")


def print_table(table):
    width = max(len(o) for o in OCCASIONS)
    print("  " + " " * width + "  " + "  ".join(f"{c[:8]:>8}" for c in CONSTRAINTS) + "     total")
    for o in OCCASIONS:
        counts = [table.get((o, c), 0) for c in CONSTRAINTS]
        print(f"  {o:<{width}}  " + "  ".join(f"{n:>8}" for n in counts) + f"  {sum(counts):>8}")
    totals = [sum(table.get((o, c), 0) for o in OCCASIONS) for c in CONSTRAINTS]
    print(f"  {'total':<{width}}  " + "  ".join(f"{n:>8}" for n in totals) + f"  {sum(totals):>8}")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*", default=[os.path.join(here, "advice_prompts.jsonl"),
                                                 os.path.join(here, "vqa_open_prompts.jsonl")])
    ap.add_argument("--threshold", type=float, default=0.5,
                    help="Jaccard overlap of content words at which two texts count as near-duplicates")
    args = ap.parse_args()

    problems = []
    for path in args.paths:
        if "vqa" in os.path.basename(path):
            check_vqa(path, problems, args.threshold)
        else:
            check_advice(path, problems, args.threshold)

    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems:
            print("  " + p)
        sys.exit(1)
    print("\nno problems")


if __name__ == "__main__":
    main()
