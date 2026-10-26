#!/usr/bin/env python3
"""Look at the ModCloth and RentTheRunway fit data (Misra et al. 2018).

usage: fit_data.py [raw_dir] [--sample N] [--seed S]

Prints field presence, fit label distribution overall and by category, what
body information customers gave, the RentTheRunway "rented for" occasions,
a sample of review texts, and how often reviews use a handful of phrasings
(between sizes, sized up, height, usual size). Nothing is written; the note
next to this script was filled from the printed output.
"""
import argparse
import gzip
import json
import os
import random
import re
import statistics
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))

parser = argparse.ArgumentParser()
parser.add_argument("raw", nargs="?", default=os.path.join(HERE, "..", "raw"))
parser.add_argument("--sample", type=int, default=30)
parser.add_argument("--seed", type=int, default=0)
ARGS = parser.parse_args()
SAMPLE, SEED = ARGS.sample, ARGS.seed

FILES = {
    "modcloth": os.path.join(ARGS.raw, "modcloth", "modcloth_final_data.json.gz"),
    "renttherunway": os.path.join(ARGS.raw, "renttherunway", "renttherunway_final_data.json.gz"),
}

BODY_FIELDS = ["bust", "bust size", "cup size", "bra size", "waist", "hips", "height",
               "weight", "body type", "shoe size", "shoe width", "size", "age"]

# Phrasings worth imitating in the synthetic customer statements. Each is a
# regex over the lower-cased review text.
PHRASES = {
    "between sizes": r"between (a |sizes|size|the )",
    "sized up / went up": r"(siz(e|ed|ing) up|went up|go up|ordered up|order(ed)? (a|one) size (up|larger|bigger)|went with the larger)",
    "sized down / went down": r"(siz(e|ed|ing) down|went down|go down|ordered down|order(ed)? (a|one) size (down|smaller)|went with the smaller)",
    "true to size": r"true to size|tts\b",
    "runs small / tight": r"runs? (a (bit|little) )?(small|tight|narrow)|ran (a (bit|little) )?(small|tight)",
    "runs large / big": r"runs? (a (bit|little) )?(large|big|loose)|ran (a (bit|little) )?(large|big)",
    "usually / normally wear": r"(usually|normally|typically|generally|always) (wear|am|take|order|buy|get|a size|size)",
    "quotes a size they took": r"\b(ordered|rented|got|took|went with|wore)( the| a| an| my)? ((size )?(x?xs|xs|s|m|l|xl|xxl|small|medium|large)|\d{1,2})\b",
    "mentions height (ft/in or cm)": r"\d\s?'\s?\d|\d\s?(ft|feet)|\d{3}\s?cm|\bi'?m (tall|short|petite)|tall\b|petite\b",
    "mentions weight": r"\d{2,3}\s?(lbs?|pounds|kg)",
    "mentions bust / chest / cup": r"\b(bust|chest|cup|34[a-d]|36[a-d]|32[a-d])\b",
    "mentions waist or hips": r"\b(waist|hips?)\b",
    "mentions pregnancy / postpartum": r"pregnan|postpartum|post-partum|bump",
    "mentions length / tall or short for them": r"too (long|short)|(hem|length) (was|is|hit)",
}


def rows_of(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def pct(part, whole):
    return f"{100 * part / whole:5.1f}%"


def inches(text):
    """Height as inches from the two formats the files use: 5ft 6in and 5' 6"."""
    m = re.match(r"(\d+)\s*(?:ft|')\s*(\d+)?", text or "")
    if not m:
        return None
    return 12 * int(m.group(1)) + int(m.group(2) or 0)


def summary(values):
    values = sorted(values)
    if not values:
        return "none"
    q = statistics.quantiles(values, n=10)
    return f"n={len(values):,} median={statistics.median(values):g} p10={q[0]:g} p90={q[8]:g} min={values[0]:g} max={values[-1]:g}"


def fit_table(counter, total):
    return "  ".join(f"{label} {pct(counter.get(label, 0), total)}" for label in ("small", "fit", "large"))


def report(name, rows):
    n = len(rows)
    print(f"\n{'=' * 70}\n{name}: {n:,} rows\n{'=' * 70}")

    present = Counter(k for r in rows for k in r if r[k] not in (None, ""))
    print("\nfields (present, non-empty):")
    for k, c in sorted(present.items(), key=lambda kv: -kv[1]):
        print(f"  {k:16s} {c:8,}  {pct(c, n)}")

    fit = Counter(r.get("fit") for r in rows)
    print(f"\nfit label: {dict(fit)}")
    print(f"  as share: {fit_table(fit, n)}")

    by_cat = defaultdict(Counter)
    for r in rows:
        by_cat[r.get("category")][r.get("fit")] += 1
    print("\nfit by category (categories with at least 500 rows):")
    for cat, c in sorted(by_cat.items(), key=lambda kv: -sum(kv[1].values())):
        t = sum(c.values())
        if t < 500:
            continue
        print(f"  {str(cat):14s} {t:7,}  {fit_table(c, t)}")

    print("\nbody information:")
    for k in BODY_FIELDS:
        if k not in present:
            continue
        values = [r[k] for r in rows if r.get(k) not in (None, "")]
        print(f"  {k:10s} present in {pct(len(values), n)}  ", end="")
        if k == "height":
            print(summary([h for h in map(inches, values) if h]) + " (inches)")
        elif k == "weight":
            print(summary([int(re.sub(r'\D', '', v)) for v in values if re.sub(r'\D', '', v)]) + " (lbs)")
        elif k in ("bust", "waist", "hips", "size", "age"):
            nums = []
            for v in values:
                try:
                    nums.append(float(v))
                except ValueError:
                    pass
            print(summary(nums) + (" (inches)" if k in ("bust", "waist", "hips") else ""))
        else:
            top = Counter(values).most_common(8)
            print(", ".join(f"{v} {c:,}" for v, c in top) + f"  ({len(set(values))} distinct)")

    if "body type" in present:
        bt = defaultdict(Counter)
        for r in rows:
            if r.get("body type"):
                bt[r["body type"]][r.get("fit")] += 1
        print("\nfit by body type:")
        for b, c in sorted(bt.items(), key=lambda kv: -sum(kv[1].values())):
            t = sum(c.values())
            print(f"  {b:18s} {t:7,}  {fit_table(c, t)}")

    if "rented for" in present:
        rf = Counter(r.get("rented for") for r in rows)
        print("\nrented for:")
        for v, c in rf.most_common():
            print(f"  {str(v):16s} {c:8,}  {pct(c, n)}")
        by_rf = defaultdict(Counter)
        for r in rows:
            by_rf[r.get("rented for")][r.get("fit")] += 1
        print("\nfit by rented for:")
        for v, c in sorted(by_rf.items(), key=lambda kv: -sum(kv[1].values())):
            t = sum(c.values())
            print(f"  {str(v):16s} {t:7,}  {fit_table(c, t)}")

    if "length" in present:
        print(f"\nlength (modcloth): {Counter(r.get('length') for r in rows).most_common()}")

    # How customers who used tape measurements compare with those who did not:
    # ModCloth's form asks for bust, waist and hips in inches, so presence of
    # those is a proxy for "gave measurements" versus "gave a size only".
    if "bust" in present and "waist" in present:
        with_m = [r for r in rows if r.get("bust") or r.get("waist") or r.get("hips")]
        print(f"\nrows with at least one of bust/waist/hips: {len(with_m):,} ({pct(len(with_m), n)}); "
              f"all three: {sum(1 for r in rows if r.get('bust') and r.get('waist') and r.get('hips')):,}")
        # The hand-written charts in data_prep/sizefit/charts.py stop around
        # hips 47 in, bust 45 in, waist 38 in; how many real customers sit
        # above that tells us how often "out of range, too large" happens.
        for field, top in (("hips", 47), ("bust", 45), ("waist", 38)):
            # One row has bust "37-39"; non-numeric values are skipped.
            values = [float(r[field]) for r in rows if re.fullmatch(r"[\d.]+", str(r.get(field) or ""))]
            above = sum(1 for v in values if v > top)
            print(f"  {field} above {top} in: {above:,} of {len(values):,} ({pct(above, len(values))})")
        big = sum(1 for r in rows if int(r["size"]) >= 18)
        print(f"  modcloth size 18 or above: {big:,} ({pct(big, n)})")

    texts = [r for r in rows if r.get("review_text")]
    print(f"\nrows with review text: {len(texts):,} ({pct(len(texts), n)})")
    if texts:
        lengths = [len(r["review_text"].split()) for r in texts]
        print(f"  words per review: {summary(lengths)}")
        print("\nphrasings in review text (share of rows with text):")
        hits = {}
        for label, pattern in PHRASES.items():
            rx = re.compile(pattern)
            hits[label] = sum(1 for r in texts if rx.search(r["review_text"].lower()))
            print(f"  {label:38s} {hits[label]:7,}  {pct(hits[label], len(texts))}")
        # Phrasing by fit label: do people who got the size wrong say so?
        print("\n'between sizes' and 'sized up/down' by fit label:")
        for label in ("small", "fit", "large"):
            sub = [r for r in texts if r.get("fit") == label]
            if not sub:
                continue
            b = sum(1 for r in sub if re.search(PHRASES["between sizes"], r["review_text"].lower()))
            u = sum(1 for r in sub if re.search(PHRASES["sized up / went up"], r["review_text"].lower()))
            d = sum(1 for r in sub if re.search(PHRASES["sized down / went down"], r["review_text"].lower()))
            print(f"  {label:6s} n={len(sub):7,}  between {pct(b, len(sub))}  up {pct(u, len(sub))}  down {pct(d, len(sub))}")
    return texts


def print_sample(name, texts, k, rng):
    print(f"\n{'-' * 70}\n{name}: {k} sampled reviews (seed {SEED})\n{'-' * 70}")
    for r in rng.sample(texts, k):
        who = ", ".join(f"{f}={r[f]}" for f in ("size", "height", "weight", "bust size", "bust", "waist", "hips",
                                               "body type", "cup size", "bra size", "rented for", "category")
                        if r.get(f) not in (None, ""))
        print(f"\n[fit={r.get('fit')}] {who}")
        print("  " + re.sub(r"\s+", " ", r["review_text"]).strip()[:700])


def main():
    rng = random.Random(SEED)
    samples = {}
    for name, path in FILES.items():
        rows = list(rows_of(path))
        samples[name] = report(name, rows)
    # Two thirds of the sample from RentTheRunway, which has text on every row.
    k_rtr = (2 * SAMPLE) // 3
    print_sample("renttherunway", samples["renttherunway"], k_rtr, rng)
    print_sample("modcloth", samples["modcloth"], SAMPLE - k_rtr, rng)


if __name__ == "__main__":
    main()
