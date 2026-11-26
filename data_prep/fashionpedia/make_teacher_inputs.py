#!/usr/bin/env python3
"""Fashionpedia annotations -> input rows for the two image teacher jobs.

usage: make_teacher_inputs.py --annotations instances_attributes_train2020.json \
           --held-out instances_attributes_val2020.json \
           --out datasets/processed/teacher_inputs [--seed 0] \
           [--per-split 6000 1000 1000] [--style-per-split 6000 1000 1000] [--audit 300]

vqa_open gets one row per garment that carries labels in at least two
attribute groups, so the teacher has something to write an open question
about. style_label gets one row per image that shows a full outfit. Both
use the split rule and the label cleaning of to_vqa.py, so an image that
trains the closed VQA rows trains these too and nothing crosses into test.
"""
import argparse
import collections
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from to_vqa import BACKGROUND_LABELS, NONE_LABELS, Ontology, images_of, load, noun, pretty, split_of

# to_vqa's question groups as they should read in a prompt. "nickname" is the
# ontology's word for the garment type ("tank top", "blazer"); the teacher
# would not know what it means.
GROUP_NAMES = {"nickname": "type", "hem_length": "hem length", "sleeve_length": "sleeve length",
               "sleeve_type": "sleeve type", "collar_type": "collar type", "lapel_type": "lapel type",
               "pocket_type": "pocket type"}

GARMENT_SUPERCATEGORIES = {"upperbody", "lowerbody", "wholebody"}

# A coat or cape covers the upper body even though the ontology files it
# under wholebody, so a coat over trousers counts as a full outfit.
UPPER_WHOLEBODY = {"coat", "cape"}
WHOLE_OUTFIT = {"dress", "jumpsuit"}

SPLITS = ["train", "val", "test"]


def labels_of(garment):
    """Readable labels per group, with to_vqa's absence handling: a real label
    beats an absence label next to it, plain gives way to a real pattern, and
    a length group with two labels is dropped. Returns the labels and how
    many groups hold a real label, since "symmetrical" and "no waistline"
    alone give the teacher nothing to describe."""
    labels = {}
    real_groups = 0
    for group, slot in sorted(garment.groups.items()):
        real = [a for a in slot["attrs"] if a["name"] not in NONE_LABELS]
        if len(real) > 1:
            real = [a for a in real if a["name"] not in BACKGROUND_LABELS]
        if group in ("hem_length", "sleeve_length") and len(real) > 1:
            continue
        if real:
            names = [pretty(a, group) for a in real]
            real_groups += 1
        else:
            # The absence label stays in: "made of fabric only" tells the
            # teacher there is no metal or gem detail to invent.
            names = [NONE_LABELS[a["name"]][1] for a in slot["attrs"]]
        labels[GROUP_NAMES.get(group, group)] = names
    return labels, real_groups


def is_full_outfit(garments):
    kinds = set()
    for g in garments:
        if g.cat is None:
            continue
        name = noun(g.cat)
        if g.cat["supercategory"] == "upperbody" or name in UPPER_WHOLEBODY:
            kinds.add("upper")
        elif g.cat["supercategory"] == "lowerbody":
            kinds.add("lower")
        elif name in WHOLE_OUTFIT:
            kinds.add("whole")
    return "whole" in kinds or {"upper", "lower"} <= kinds


def rows_of(data, onto, image_root, route, skipped):
    """Yield (split, vqa rows, style row or None) per image."""
    images = {im["id"]: im for im in data["images"]}
    for image_id, garments in images_of(data, onto):
        image = images[image_id]
        # File names are unique across the release while image ids are not
        # (FORMAT.md), so ids are built from the file name.
        stem = os.path.splitext(image["file_name"])[0]
        path = f"{image_root}/{image['file_name']}"
        split = route(image_id)
        vqa_rows = []
        for g in garments:
            if g.cat is None or g.cat["supercategory"] not in GARMENT_SUPERCATEGORIES:
                continue
            if g.merged:
                # Two dresses with the same labels: "describe the sleeves of
                # the dress" has no single referent, so nothing is asked.
                skipped["merged garment"] += 1
                continue
            labels, real_groups = labels_of(g)
            if real_groups < 2:
                skipped["fewer than two labelled groups"] += 1
                continue
            vqa_rows.append({
                "id": f"{stem}_{g.annotation_ids[0]}",
                "image_id": image_id,
                "annotation_id": g.annotation_ids[0],
                "images": [path],
                "category": noun(g.cat),
                "category_id": g.cat_id,
                "attributes": labels,
                "source": "fashionpedia",
                "split": split,
            })
        style_row = None
        if is_full_outfit(garments):
            garment_names = sorted(noun(g.cat) for g in garments
                                   if g.cat is not None and g.cat["supercategory"] in GARMENT_SUPERCATEGORIES)
            style_row = {
                "id": stem,
                "image_id": image_id,
                "images": [path],
                "source": "fashionpedia_teacher",
                "split": split,
                "audit": False,
                "meta": {"image_id": image_id, "split": split, "garments": garment_names, "audit": False},
            }
        else:
            skipped["image without a full outfit"] += 1
        yield split, vqa_rows, style_row


def balanced_sample(rows, cap, rng):
    """Round robin over categories: each category gives one row in turn until
    the cap is reached. A rare category (cape, 157 garments in the whole
    release) is taken whole and the frequent ones share what is left, so
    dresses and tops cannot fill the cap between them."""
    if cap is None or len(rows) <= cap:
        rows = list(rows)
        rng.shuffle(rows)
        return rows
    by_cat = collections.defaultdict(list)
    for row in rows:
        by_cat[row["category"]].append(row)
    for pool in by_cat.values():
        rng.shuffle(pool)
    out = []
    while len(out) < cap:
        for cat in sorted(by_cat):
            if by_cat[cat]:
                out.append(by_cat[cat].pop())
                if len(out) == cap:
                    break
        by_cat = {c: p for c, p in by_cat.items() if p}
        if not by_cat:
            break
    rng.shuffle(out)
    return out


def write(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--annotations", nargs="*", default=[], help="instances_attributes json files, split 80/10/10 by image id")
    ap.add_argument("--held-out", nargs="*", default=[], help="instances_attributes json files kept whole as test_official")
    ap.add_argument("--image-root-name", default="fashionpedia/train")
    ap.add_argument("--held-out-image-root-name", default="fashionpedia/test")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-split", type=int, nargs=3, default=[6000, 1000, 1000], metavar=("TRAIN", "VAL", "TEST"),
                    help="vqa_open rows per split; test_official gets the test cap")
    ap.add_argument("--style-per-split", type=int, nargs=3, default=[6000, 1000, 1000], metavar=("TRAIN", "VAL", "TEST"),
                    help="style_label rows per split; test_official gets the test cap")
    ap.add_argument("--audit", type=int, default=300, help="style_label train rows flagged for the hand check")
    args = ap.parse_args()
    if not args.annotations and not args.held_out:
        ap.error("give --annotations and/or --held-out")

    loaded = []
    onto = None
    for path in args.annotations + args.held_out:
        data = load(path)
        print(f"read {path}: {len(data['images']):,} images, {len(data['annotations']):,} annotations")
        if onto is None:
            onto = Ontology(data)
        elif not onto.same_as(data):
            raise SystemExit(f"{path} has a different category or attribute list than the first file")
        loaded.append(data)

    vqa = collections.defaultdict(list)
    style = collections.defaultdict(list)
    skipped = collections.Counter()
    jobs = [(data, args.image_root_name, split_of) for data in loaded[: len(args.annotations)]]
    jobs += [(data, args.held_out_image_root_name, lambda image_id: "test_official") for data in loaded[len(args.annotations):]]
    for data, image_root, route in jobs:
        for split, vqa_rows, style_row in rows_of(data, onto, image_root, route, skipped):
            vqa[split].extend(vqa_rows)
            if style_row is not None:
                style[split].append(style_row)
    for reason, n in skipped.most_common():
        print(f"skipped {n:,} x {reason}")

    names = SPLITS if args.annotations else []
    if args.held_out:
        names = names + ["test_official"]
    vqa_caps = dict(zip(SPLITS, args.per_split), test_official=args.per_split[2])
    style_caps = dict(zip(SPLITS, args.style_per_split), test_official=args.style_per_split[2])

    rng = random.Random(args.seed)
    os.makedirs(args.out, exist_ok=True)
    for name in names:
        rows = balanced_sample(vqa[name], vqa_caps[name], rng)
        path = os.path.join(args.out, f"vqa_open_{name}.jsonl")
        write(path, rows)
        cats = collections.Counter(r["category"] for r in rows)
        print(f"wrote {len(rows):,} of {len(vqa[name]):,} garments to {path} on {len({r['image_id'] for r in rows}):,} images")
        if rows:
            print("  categories: " + ", ".join(f"{c} {n:,}" for c, n in cats.most_common()))

    for name in names:
        rows = list(style[name])
        rng.shuffle(rows)
        rows = rows[: style_caps[name]]
        if name == "train" and args.audit:
            for row in rng.sample(rows, min(args.audit, len(rows))):
                row["audit"] = row["meta"]["audit"] = True
        path = os.path.join(args.out, f"style_label_{name}.jsonl")
        write(path, rows)
        flagged = sum(r["audit"] for r in rows)
        print(f"wrote {len(rows):,} of {len(style[name]):,} full-outfit images to {path}"
              + (f", {flagged} flagged for audit" if flagged else ""))


if __name__ == "__main__":
    main()
