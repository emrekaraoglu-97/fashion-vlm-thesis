#!/usr/bin/env python3
"""Look at the fashion-style-instruct rows (neuralwork/fashion-style-instruct on Hugging Face).

usage: style_instruct.py [path/to/data/*.parquet or the data folder] [--sample N] [--seed S]

Prints the columns, N rows in full, the distribution of the `context`
(event) column, completion lengths, how the inputs describe the person, and
counts of body talk, brand names and structural boilerplate in the
completions. Needs pyarrow for the parquet file; nothing is written.
"""
import argparse
import glob
import os
import random
import re
import statistics
from collections import Counter

import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))

parser = argparse.ArgumentParser()
parser.add_argument("path", nargs="?", default=os.path.join(HERE, "..", "raw", "fashion_style_instruct", "data"))
parser.add_argument("--sample", type=int, default=10)
parser.add_argument("--seed", type=int, default=0)
ARGS = parser.parse_args()
PATH, SAMPLE, SEED = ARGS.path, ARGS.sample, ARGS.seed

BRANDS = ["zara", "h&m", "nike", "adidas", "levi's", "levis", "gucci", "prada", "chanel", "uniqlo", "asos",
          "converse", "vans", "ralph lauren", "tommy hilfiger", "calvin klein", "lululemon", "patagonia",
          "the north face", "dr. martens", "doc martens", "birkenstock", "ray-ban", "rolex", "burberry",
          "louis vuitton", "dior", "versace", "topshop", "forever 21", "mango", "cos ", "everlane"]

# Words that describe the person's body rather than the clothes.
BODY_WORDS = r"\b(tall|short|petite|curvy|curves|plus[- ]size|slim|slender|athletic|broad shoulders|narrow waist|" \
             r"hourglass|pear[- ]shaped|apple[- ]shaped|round figure|busty|full[- ]figured|skinny|thin|chubby|" \
             r"overweight|stocky|muscular|lean|figure|physique|body type|frame|torso|hips|bust|belly|legs)\b"
# Phrases in the completion that comment on or promise something about the body.
BODY_ADVICE = r"\b(flatter(s|ing)?|slimming|elongate(s|d)?|accentuate(s|d)?|highlight(s|ing)? your|" \
              r"balance(s)? (out )?your|hide(s)?|conceal(s)?|minimi[sz]e(s)?|show(s)? off your|" \
              r"complement(s)? your (figure|shape|body|curves|frame)|your (figure|curves|shape|frame|body))\b"


def pct(part, whole):
    return f"{100 * part / whole:5.1f}%"


def summary(values):
    values = sorted(values)
    q = statistics.quantiles(values, n=10)
    return f"median={statistics.median(values):g} p10={q[0]:g} p90={q[8]:g} min={values[0]} max={values[-1]}"


def main():
    files = sorted(glob.glob(os.path.join(PATH, "*.parquet"))) if os.path.isdir(PATH) else [PATH]
    tables = [pq.read_table(f) for f in files]
    rows = [r for t in tables for r in t.to_pylist()]
    n = len(rows)
    print(f"files: {[os.path.basename(f) for f in files]}")
    print(f"columns: {tables[0].schema.names}")
    print(f"rows: {n:,}")

    rng = random.Random(SEED)
    print(f"\n{'=' * 70}\n{SAMPLE} rows in full (seed {SEED})\n{'=' * 70}")
    for i in sorted(rng.sample(range(n), SAMPLE)):
        r = rows[i]
        print(f"\n--- row {i} ---")
        for col in tables[0].schema.names:
            print(f"[{col}]\n{r[col]}")

    print(f"\n{'=' * 70}\ncontext (event)\n{'=' * 70}")
    contexts = Counter(r["context"].strip() for r in rows)
    print(f"{len(contexts)} distinct")
    for c, k in contexts.most_common():
        print(f"  {k:5,}  {pct(k, n)}  {c}")

    print(f"\n{'=' * 70}\ninputs (how the person is described)\n{'=' * 70}")
    inputs = Counter(r["input"].strip() for r in rows)
    print(f"{len(inputs)} distinct inputs; {sum(1 for c in inputs.values() if c > 1)} appear more than once; "
          f"most repeated appears {inputs.most_common(1)[0][1]} times")
    print(f"words per input: {summary([len(r['input'].split()) for r in rows])}")
    openers = Counter(" ".join(r["input"].split()[:3]) for r in rows)
    print("commonest three-word openers:")
    for o, k in openers.most_common(8):
        print(f"  {k:5,}  {pct(k, n)}  {o}")
    body_in = sum(1 for r in rows if re.search(BODY_WORDS, r["input"].lower()))
    print(f"inputs with a body descriptor: {body_in:,} ({pct(body_in, n)})")
    gender = Counter()
    for r in rows:
        t = r["input"].lower()
        gender["woman/female" if re.search(r"\b(woman|female|girl|lady)\b", t) else
               "man/male" if re.search(r"\b(man|male|guy)\b", t) else "neither"] += 1
    print(f"gender word in input: {dict(gender)}")
    print("commonest body words in inputs:")
    body_counts = Counter(m for r in rows for m in re.findall(BODY_WORDS, r["input"].lower()))
    print("  " + ", ".join(f"{w} {k:,}" for w, k in body_counts.most_common(15)))

    print(f"\n{'=' * 70}\ncompletions\n{'=' * 70}")
    comps = [r["completion"] for r in rows]
    print(f"characters: {summary([len(c) for c in comps])}")
    print(f"words: {summary([len(c.split()) for c in comps])}")
    print(f"lines: {summary([c.count(chr(10)) + 1 for c in comps])}")
    outfits = [len(re.findall(r"(?im)^\s*(outfit( combination)?|option|look)\s*\d+", c)) for c in comps]
    print(f"numbered outfits per completion: {Counter(outfits).most_common(6)}")
    structured = sum(1 for c in comps if re.search(r"(?im)^\s*-?\s*(top|bottom|shoes?|accessories)\s*:", c))
    print(f"completions in the Top/Bottom/Shoes/Accessories list form: {structured:,} ({pct(structured, n)})")
    dup = sum(1 for c, k in Counter(comps).items() if k > 1)
    print(f"completions appearing more than once: {dup}")

    body_adv = sum(1 for c in comps if re.search(BODY_ADVICE, c.lower()))
    print(f"completions with body-advice phrasing (flatter, elongate, your figure...): {body_adv:,} ({pct(body_adv, n)})")
    hits = Counter()
    for c in comps:
        for m in re.finditer(BODY_ADVICE, c.lower()):
            hits[m.group(0)] += 1
    print("  commonest: " + ", ".join(f"{w} {k:,}" for w, k in hits.most_common(10)))

    branded = Counter()
    for c in comps:
        low = c.lower()
        for b in BRANDS:
            if b in low:
                branded[b.strip()] += 1
    with_brand = sum(1 for c in comps if any(b in c.lower() for b in BRANDS))
    print(f"completions naming a brand from my list: {with_brand:,} ({pct(with_brand, n)}) {dict(branded.most_common(8))}")

    fabrics = Counter()
    for c in comps:
        for f in re.findall(r"\b(linen|cotton|silk|wool|denim|leather|suede|cashmere|chiffon|lace|velvet|satin|"
                            r"tweed|corduroy|chambray|jersey|knit|polyester|nylon|rayon)\b", c.lower()):
            fabrics[f] += 1
    print(f"fabric words per completion: {sum(fabrics.values()) / n:.1f}; top: {dict(fabrics.most_common(8))}")
    colours = Counter()
    for c in comps:
        for f in re.findall(r"\b(black|white|navy|beige|grey|gray|brown|tan|olive|cream|camel|burgundy|red|pink|blue|"
                            r"green|yellow|orange|purple|khaki|charcoal|ivory|mustard|rust|teal|coral|lavender)\b", c.lower()):
            colours[f] += 1
    print(f"colour words per completion: {sum(colours.values()) / n:.1f}; top: {dict(colours.most_common(8))}")

    # Does the answer engage with the event at all? One or two words per
    # context that an answer for that event would be expected to use.
    event_words = {
        "job interview": r"interview|professional|office", "sports event": r"sport|game|stadium|team",
        "bachelor": r"bachelor|party|night", "music festival": r"festival|music", "city tour": r"tour|walk|city|sightsee",
        "gala": r"gala|exhibition|opening|formal|elegant", "halloween": r"halloween|costume",
        "winter vacation": r"winter|snow|cold|warm|ski", "night club": r"club|night|dance",
        "fancy date": r"date|dinner|romantic|elegant", "concert": r"concert|music|show", "play": r"theat|play|concert|show",
        "graduation": r"graduat|ceremony", "business meeting": r"business|meeting|professional|office",
        "birthday": r"birthday|party|celebrat", "cocktail": r"cocktail|party|evening", "semi-casual": r"semi|casual|smart",
        "nature retreat": r"nature|retreat|outdoor|hik", "conference": r"conference|professional|business|office",
        "beach": r"beach|sand|swim|sun", "casual gathering": r"gathering|casual|relaxed", "casual date": r"date|casual",
        "business lunch": r"lunch|business|professional", "wedding": r"wedding|guest|ceremony|formal",
        "tropical": r"tropical|vacation|beach|sun|warm", "cruise": r"cruise|ship|deck|nautical|sea",
        "bar": r"\bbar\b|drinks|night", "national park": r"park|hik|trail|outdoor|nature",
        "camping": r"camp|hik|trail|outdoor", "office event": r"office|work|professional|business",
        "picnic": r"picnic|outdoor|park|sun",
    }
    matched, on_event = 0, 0
    for r in rows:
        ctx = r["context"].lower()
        for key, pattern in event_words.items():
            if key in ctx:
                matched += 1
                if re.search(pattern, r["completion"].lower()):
                    on_event += 1
                break
    print(f"rows with a recognised event in context: {matched:,}; completion uses an event word: {on_event:,} "
          f"({pct(on_event, max(matched, 1))})")
    dress_split = sum(1 for c in comps if re.search(r"(?im)^\s*-?\s*top:.*\bdress\b", c)
                      and re.search(r"(?im)^\s*-?\s*bottom:", c))
    print(f"completions with a dress on a 'Top:' line and a 'Bottom:' line too: {dress_split:,} ({pct(dress_split, n)})")

    reasons = sum(1 for c in comps if re.search(r"\b(because|since|so that|which (will|makes|keeps|adds)|to keep|for a)\b", c.lower()))
    print(f"completions with any reason-giving phrase: {reasons:,} ({pct(reasons, n)})")
    questions = sum(1 for c in comps if "?" in c)
    print(f"completions containing a question mark: {questions:,} ({pct(questions, n)})")
    weather = sum(1 for c in comps if re.search(r"\b(weather|warm|cold|chilly|hot|rain|layer)\w*\b", c.lower()))
    print(f"completions mentioning weather or layering: {weather:,} ({pct(weather, n)})")

    # Do the completions reuse the same items? Top garment phrases after "Top:" lines.
    tops = Counter()
    for c in comps:
        for m in re.findall(r"(?im)^\s*-?\s*top:\s*(.+)$", c):
            tops[re.sub(r"[^a-z ]", "", m.lower()).strip()] += 1
    print(f"\ndistinct 'Top:' lines: {len(tops):,} over {sum(tops.values()):,}; commonest:")
    for t, k in tops.most_common(10):
        print(f"  {k:4,}  {t}")


if __name__ == "__main__":
    main()
