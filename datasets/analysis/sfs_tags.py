#!/usr/bin/env python3
"""Tag vocabulary of Street Fashion Style and how it maps onto my label lists.

usage: sfs_tags.py [path/to/SFS_metadata.csv]

Prints the columns, the number of posts, the style, occasion and season
vocabularies with counts, the top garment and brand words from the `tags`
column, and the coverage of data_prep/style/sfs_tag_map.py: how many posts
get a mapped style label, a mapped occasion label, and both, strictly and
with the ambiguous tags resolved. Nothing is written.
"""
import csv
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "data_prep", "style"))
import sfs_tag_map as tm

PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "raw", "sfs", "SFS_metadata.csv")

csv.field_size_limit(10 ** 8)


def pct(part, whole):
    return f"{100 * part / whole:5.1f}%"


def show(title, counter, total, limit=None):
    print(f"\n{title} ({len(counter)} distinct):")
    for tag, c in counter.most_common(limit):
        print(f"  {str(tag):32s} {c:8,}  {pct(c, total)}")


def main():
    with open(PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        print("columns:", reader.fieldnames)
        rows = list(reader)
    n = len(rows)
    print(f"posts: {n:,}")
    print(f"users: {len({r['user_name'] for r in rows}):,}")

    styles, occasions, seasons, raw_seasons = Counter(), Counter(), Counter(), Counter()
    shapes = Counter()
    for r in rows:
        parts = [p.strip() for p in r["styles"].split(",") if p.strip()]
        shapes[len(parts)] += 1
        style, occasion, season = tm.parse_styles(r["styles"])
        styles[style] += 1
        occasions[occasion] += 1
        seasons[season] += 1
        if len(parts) >= 3:
            raw_seasons[parts[-1]] += 1
    print(f"values per `styles` cell: {dict(sorted(shapes.items()))}")

    show("style tag (position 1)", styles, n)
    show("occasion tag (position 2)", occasions, n)
    print(f"\nseason as written: {raw_seasons.most_common()}")
    show("season (case folded)", seasons, n)

    # The `tags` column is garment, colour and brand words typed by the user
    # ("H&M jacket,Zara shirt,"); a quick look at the commonest words.
    words = Counter()
    brands = Counter()
    brand_words = {"h&m", "zara", "forever 21", "topshop", "urban outfitters", "american apparel", "asos",
                   "nike", "adidas", "converse", "vans", "gap", "target", "thrifted", "vintage", "diy",
                   "modcloth", "jeffrey campbell", "steve madden", "aldo", "mango", "uniqlo", "primark",
                   "levi's", "levis", "ray-ban", "ray ban", "chanel", "louis vuitton", "michael kors"}
    for r in rows:
        for tag in r["tags"].split(","):
            tag = tag.strip().lower()
            if not tag:
                continue
            words[tag.split()[-1]] += 1
            for b in brand_words:
                if tag.startswith(b + " ") or tag == b:
                    brands[b] += 1
    show("last word of each `tags` entry (garment or colour)", words, n, 25)
    show("brand prefixes in `tags`", brands, n, 15)
    with_brand = sum(1 for r in rows if any(t.strip().lower().startswith(tuple(b + " " for b in brand_words))
                                            for t in r["tags"].split(",")))
    print(f"posts with at least one of those brand names: {with_brand:,} ({pct(with_brand, n)})")

    print("\n" + "=" * 70 + "\nmapping coverage\n" + "=" * 70)
    for mode, kw in (("strict", {}), ("ambiguous resolved", {"loose": True}),
                     ("ambiguous resolved + style hints for occasion", {"loose": True, "hints": True})):
        style_hits, occ_hits, both = 0, 0, 0
        style_dist, occ_dist = Counter(), Counter()
        for r in rows:
            m = tm.map_post(r["styles"], **kw)
            if m["style"]:
                style_hits += 1
                style_dist[m["style"]] += 1
            if m["occasion"]:
                occ_hits += 1
                occ_dist[m["occasion"]] += 1
            if m["style"] and m["occasion"]:
                both += 1
        print(f"\n[{mode}] style mapped {style_hits:,} ({pct(style_hits, n)}), "
              f"occasion mapped {occ_hits:,} ({pct(occ_hits, n)}), both {both:,} ({pct(both, n)})")
        for label in tm.STYLE_LABELS:
            c = style_dist.get(label, 0)
            print(f"  style    {label:28s} {c:8,}  {pct(c, n)} of posts, {pct(c, max(style_hits, 1))} of mapped")
        for label in tm.OCCASION_LABELS:
            c = occ_dist.get(label, 0)
            print(f"  occasion {label:28s} {c:8,}  {pct(c, n)} of posts, {pct(c, max(occ_hits, 1))} of mapped")

    unmapped_style = Counter()
    unmapped_occ = Counter()
    for r in rows:
        m = tm.map_post(r["styles"], loose=True, hints=True)
        if not m["style"]:
            unmapped_style[m["style_tag"]] += 1
        if not m["occasion"]:
            unmapped_occ[m["occasion_tag"]] += 1
    show("unmapped style tags after resolving ambiguity", unmapped_style, n, 20)
    show("unmapped occasion tags after resolving ambiguity and hints", unmapped_occ, n, 10)

    vintage = sum(styles[t] for t in ("Vintage", "Retro", "70s", "80s", "60s", "50s", "90s", "Vintage Inspiration",
                                      "ModCloth Vintage Inspiration", "I Love 80s", "Grandma"))
    dates = sum(occasions[t] for t in ("Dinner Date", "Lunch Date", "First Date", "Blind Date", "Shopping Date",
                                       "Romantic Dinner", "Anniversary", "Valentine/s Day"))
    sport = sum(occasions[t] for t in ("Gym", "Yoga", "Hiking", "Game Day"))
    print(f"\nvintage and decade style tags together: {vintage:,} ({pct(vintage, n)})")
    print(f"date-type occasion tags together: {dates:,} ({pct(dates, n)})")
    print(f"gym, yoga, hiking, game day together: {sport:,} ({pct(sport, n)})")

    # Co-occurrence for the tags whose mapping I was unsure about: does the
    # occasion tag say which way they lean?
    print("\nocc. tag mix for a few style tags (top 5 occasion tags each):")
    pairs = Counter()
    for r in rows:
        s, o, _ = tm.parse_styles(r["styles"])
        pairs[(s, o)] += 1
    for tag in ("Elegant", "Chic", "Basic", "Formal", "Sexy", "Business Casual", "Outdoor"):
        top = sorted(((o, c) for (s, o), c in pairs.items() if s == tag), key=lambda x: -x[1])[:5]
        total = sum(c for (s, o), c in pairs.items() if s == tag)
        print(f"  {tag:16s} " + ", ".join(f"{o} {pct(c, total).strip()}" for o, c in top))


if __name__ == "__main__":
    main()
