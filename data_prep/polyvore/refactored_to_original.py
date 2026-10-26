#!/usr/bin/env python3
"""Rewrite the owj0421/polyvore-outfits mirror into the original file layout.

usage: refactored_to_original.py --src datasets/raw/polyvore_splits \
           --out datasets/raw/polyvore_outfits

The mirror has one folder per (split type, task) with train/valid/test.json
inside; the original release has one folder per split type with
<split>.json, compatibility_<split>.txt and fill_in_blank_<split>.json. This
writes the latter so that to_jsonl.py only ever reads one input format.
The item metadata and the images are not in the mirror, so they are not
written here either.
"""
import argparse
import json
import os

SPLIT_TYPES = ("disjoint", "nondisjoint")
SPLITS = ("train", "valid", "test")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_outfits(outfits, path):
    # Same content as the mirror, only the key order follows FORMAT.md so a
    # diff against the official file later is readable.
    rows = [{"set_id": str(o["set_id"]),
             "items": [{"item_id": str(i["item_id"]), "index": int(i["index"])} for i in o["items"]]}
            for o in outfits]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f)
    return rows


def write_compat(rows, refs, path):
    # Every negative line in the mirror starts with an empty string, most
    # likely because the original txt has two spaces after a 0 label and the
    # mirror split on a single space. The original loader used split(), which
    # swallows that, so dropping empty tokens restores what it saw.
    empty = 0
    unresolved = []
    with open(path, "w", encoding="utf-8") as f:
        for n, row in enumerate(rows):
            label = str(row["label"])
            if label not in ("0", "1"):
                raise ValueError(f"{path} row {n}: label {row['label']!r}")
            tokens = [t for t in row["items"] if t]
            empty += len(row["items"]) - len(tokens)
            missing = [t for t in tokens if t not in refs]
            if missing:
                unresolved.append((row.get("example_id", n), missing))
            f.write(" ".join([label] + tokens) + "\n")
    return empty, unresolved


def write_fitb(rows, refs, path):
    """Write question/answers rows and check that the mirror's label agrees
    with the original rule (the correct answer is the one from the question's
    outfit). Returns the rows where it does not, so the caller can print them."""
    label_mismatch = []
    blank_mismatch = []
    unresolved = []
    out = []
    for n, row in enumerate(rows):
        shown = row["items"]
        candidates = row["candidates"]
        name = row.get("example_id", n)
        set_ids = {t.split("_")[0] for t in shown}
        if len(set_ids) != 1:
            label_mismatch.append((name, f"question items from {len(set_ids)} outfits"))
        else:
            set_id = set_ids.pop()
            by_prefix = [i for i, c in enumerate(candidates) if c.split("_")[0] == set_id]
            if by_prefix != [row["label"]]:
                label_mismatch.append((name, f"label {row['label']}, prefix rule gives {by_prefix}"))
            # blank_index is 0-based; the outfit's own numbering starts at 1,
            # so the blank sits at index blank_index + 1 and that should be
            # the correct candidate's index.
            if len(by_prefix) == 1:
                correct_index = int(candidates[by_prefix[0]].split("_")[1])
                if row["blank_index"] + 1 != correct_index:
                    blank_mismatch.append((name, row["blank_index"], correct_index))
        missing = [t for t in shown + candidates if t not in refs]
        if missing:
            unresolved.append((name, missing))
        out.append({"question": list(shown), "blank_position": int(row["blank_index"]) + 1,
                    "answers": list(candidates)})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f)
    return label_mismatch, blank_mismatch, unresolved


def show(problems, what, limit=10):
    if not problems:
        return
    print(f"  {len(problems):,} {what}:")
    for p in problems[:limit]:
        print(f"    {p}")
    if len(problems) > limit:
        print(f"    ... and {len(problems) - limit:,} more")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="folder with the <split_type>_<task>/ subfolders of the mirror")
    ap.add_argument("--out", required=True, help="where polyvore_outfits/<split_type>/ files are written")
    args = ap.parse_args()

    for split_type in SPLIT_TYPES:
        folder = os.path.join(args.out, split_type)
        os.makedirs(folder, exist_ok=True)
        for split in SPLITS:
            outfits = load(os.path.join(args.src, f"{split_type}_default", f"{split}.json"))
            outfits = write_outfits(outfits, os.path.join(folder, f"{split}.json"))
            refs = {f"{o['set_id']}_{i['index']}" for o in outfits for i in o["items"]}

            compat = load(os.path.join(args.src, f"{split_type}_compatibility", f"{split}.json"))
            empty, unresolved = write_compat(compat, refs, os.path.join(folder, f"compatibility_{split}.txt"))
            print(f"{split_type}/{split}: {len(outfits):,} outfits, {len(compat):,} compatibility lines"
                  f" ({empty:,} empty tokens dropped)")
            show(unresolved, "compatibility lines with references not in the outfit json")

            fitb = load(os.path.join(args.src, f"{split_type}_fill_in_the_blank", f"{split}.json"))
            label_mismatch, blank_mismatch, unresolved = write_fitb(
                fitb, refs, os.path.join(folder, f"fill_in_blank_{split}.json"))
            print(f"{split_type}/{split}: {len(fitb):,} fill-in-the-blank questions,"
                  f" label matches the prefix rule on {len(fitb) - len(label_mismatch):,}")
            show(label_mismatch, "questions where the label disagrees with the prefix rule")
            show(blank_mismatch, "questions where blank_index + 1 is not the correct candidate's index")
            show(unresolved, "questions with references not in the outfit json")


if __name__ == "__main__":
    main()
