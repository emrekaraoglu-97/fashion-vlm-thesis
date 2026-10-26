#!/usr/bin/env python3
"""Turn Polyvore Outfits (Vasileva et al. 2018) into compat and fitb JSONL.

usage: to_jsonl.py --data-root datasets/raw/polyvore_outfits --split-type disjoint \
           --out datasets/processed/polyvore_disjoint [--check-images] [--seed 0]

Writes compat_{train,valid,test}.jsonl and fitb_{train,valid,test}.jsonl into
--out. Input formats are in FORMAT.md, output records in README.md.
"""
import argparse
import collections
import json
import os
import random

SPLITS = ("train", "valid", "test")
LETTERS = "ABCD"

COMPAT_QUESTION = "Rate how well these items work together as an outfit from 1 to 5."
FITB_QUESTION = "Which candidate completes the outfit? Answer with the letter."

# Label 1 is a real outfit, 0 is a random assembly. Two ratings per label so the
# model cannot learn that compatible always means exactly 5. The spec keeps 3
# for hard negatives, which this dataset does not have.
RATINGS = {1: (4, 5), 0: (1, 2)}


def load_refs(path):
    """Map "<set_id>_<index>" to item_id, the way the authors' loader does.

    Questions never name items directly, only by their position in an outfit
    of this split, so every split needs its own map."""
    with open(path, encoding="utf-8") as f:
        outfits = json.load(f)
    refs = {}
    for outfit in outfits:
        for item in outfit["items"]:
            refs[f"{outfit['set_id']}_{item['index']}"] = str(item["item_id"])
    return refs


def title_of(entry):
    # The authors fall back to url_name when the title is empty; so do we.
    # Titles can contain newlines and runs of spaces, which would end up in
    # the prompt, so collapse whitespace. url_name is a slug, hence the hyphens.
    text = " ".join(str(entry.get("title") or "").split())
    if not text:
        text = " ".join(str(entry.get("url_name") or "").replace("-", " ").split())
    return text


class Split:
    """Everything needed to resolve references for one split.

    meta is None when polyvore_item_metadata.json is not there (the split
    mirror ships without it); then nothing is checked against it and the
    rows carry no titles or categories."""

    def __init__(self, folder, name, meta, image_dir, check_images):
        self.name = name
        self.refs = load_refs(os.path.join(folder, f"{name}.json"))
        self.meta = meta
        self.image_dir = image_dir
        self.check_images = check_images

    def resolve(self, tokens, skipped):
        """Return the item ids for a list of references, or None after
        counting the reason in skipped."""
        items = []
        for token in tokens:
            item_id = self.refs.get(token)
            if item_id is None:
                skipped["item not in outfit json"] += 1
                return None
            if self.meta is not None and item_id not in self.meta:
                skipped["missing metadata"] += 1
                return None
            if self.check_images and not os.path.isfile(os.path.join(self.image_dir, item_id + ".jpg")):
                skipped["missing image"] += 1
                return None
            items.append(item_id)
        return items

    def describe(self, item_ids):
        if self.meta is None:
            return None, None
        titles = [title_of(self.meta[i]) for i in item_ids]
        categories = [self.meta[i].get("semantic_category") for i in item_ids]
        return titles, categories


def item_lines(names, titles, with_titles):
    lines = []
    for i, name in enumerate(names):
        title = titles[i] if titles else ""
        if with_titles and title:
            lines.append(f"{name}: <image> {title}")
        else:
            lines.append(f"{name}: <image>")
    return lines


def count_untitled(*title_lists):
    return sum(titles.count("") for titles in title_lists if titles)


def write_compat(split, path, out_path, args, source):
    rng = random.Random(f"{args.seed}/{split.name}/compat")
    skipped = collections.Counter()
    untitled = 0
    written = 0
    with open(path, encoding="utf-8") as f, open(out_path, "w", encoding="utf-8") as out:
        for n, line in enumerate(f, 1):
            fields = line.split()
            if not fields:
                continue
            if fields[0] not in ("0", "1"):
                raise ValueError(f"{path}:{n}: label {fields[0]!r}, expected 0 or 1")
            label = int(fields[0])
            tokens = fields[1:]
            if len(tokens) < 2:
                skipped["fewer than 2 items"] += 1
                continue
            if len(tokens) > args.max_items_per_outfit:
                skipped["too many items"] += 1
                continue
            items = split.resolve(tokens, skipped)
            if items is None:
                continue

            titles, categories = split.describe(items)
            untitled += count_untitled(titles)
            rating = rng.choice(RATINGS[label])

            names = [f"Item {i + 1}" for i in range(len(items))]
            text = "\n".join(
                ["These items are proposed as one outfit."]
                + item_lines(names, titles, not args.no_titles)
                + ["", COMPAT_QUESTION]
            )
            # Negatives mix items from several outfits, so there is no single
            # outfit id for them; the raw references keep the full trace.
            set_ids = {t.split("_")[0] for t in tokens}
            meta = {
                "variant": "rating",
                "needs_explanation": True,
                "label": label,
                "rating": rating,
                "set_id": set_ids.pop() if len(set_ids) == 1 else None,
                "item_refs": tokens,
                "item_ids": items,
                "titles": titles,
                "categories": categories,
                "split": split.name,
                "line": n,
            }
            if split.meta is None:
                meta["titles_available"] = False
            record = {
                "messages": [
                    {"role": "user", "content": text},
                    {"role": "assistant", "content": str(rating)},
                ],
                "images": [f"{args.image_root_name}/{i}.jpg" for i in items],
                "task": "compat",
                "source": source,
                "meta": meta,
            }
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            written += 1
    report(out_path, written, skipped, untitled)


def write_fitb(split, path, out_path, args, source):
    rng = random.Random(f"{args.seed}/{split.name}/fitb")
    skipped = collections.Counter()
    untitled = 0
    written = 0
    with open(path, encoding="utf-8") as f:
        questions = json.load(f)
    with open(out_path, "w", encoding="utf-8") as out:
        for n, q in enumerate(questions):
            shown = q["question"]
            answers = q["answers"]
            if len(answers) != 4:
                skipped["not 4 candidates"] += 1
                continue
            if not shown:
                skipped["empty question"] += 1
                continue
            # The blank counts as an item of the outfit, so three shown items
            # plus the blank is the default limit of four.
            if len(shown) + 1 > args.max_items_per_outfit:
                skipped["too many items"] += 1
                continue
            set_ids = {t.split("_")[0] for t in shown}
            if len(set_ids) != 1:
                skipped["question items from different outfits"] += 1
                continue
            set_id = set_ids.pop()
            correct = [a for a in answers if a.split("_")[0] == set_id]
            if len(correct) != 1:
                skipped["no single correct candidate"] += 1
                continue

            shown_items = split.resolve(shown, skipped)
            if shown_items is None:
                continue
            answer_items = split.resolve(answers, skipped)
            if answer_items is None:
                continue

            # Shuffle the candidates and keep where each came from in the
            # file, so a second run with another seed measures position bias.
            order = list(range(4))
            rng.shuffle(order)
            ordered_items = [answer_items[pos] for pos in order]
            candidate_titles, candidate_categories = split.describe(ordered_items)
            candidates = []
            for i, pos in enumerate(order):
                candidates.append({
                    "letter": LETTERS[i],
                    "ref": answers[pos],
                    "item_id": ordered_items[i],
                    "title": candidate_titles[i] if candidate_titles else None,
                    "category": candidate_categories[i] if candidate_categories else None,
                    "file_position": pos,
                })
            answer_letter = LETTERS[order.index(answers.index(correct[0]))]
            answer_item_id = answer_items[answers.index(correct[0])]

            shown_titles, shown_categories = split.describe(shown_items)
            untitled += count_untitled(shown_titles, candidate_titles)

            names = [f"Item {i + 1}" for i in range(len(shown_items))]
            text = "\n".join(
                ["Here is a partial outfit."]
                + item_lines(names, shown_titles, not args.no_titles)
                + ["", "Four candidates for the missing item:"]
                + item_lines(list(LETTERS), candidate_titles, not args.no_titles)
                + ["", FITB_QUESTION]
            )
            meta = {
                "variant": "fitb",
                "set_id": set_id,
                "question_refs": shown,
                "question_item_ids": shown_items,
                "question_titles": shown_titles,
                "question_categories": shown_categories,
                "candidates": candidates,
                "answer_item_id": answer_item_id,
                "answer_letter": answer_letter,
                "file_order": answers,
                "seed": args.seed,
                "split": split.name,
                "index": n,
            }
            if "blank_position" in q:
                meta["blank_position"] = q["blank_position"]
            if split.meta is None:
                meta["titles_available"] = False
            record = {
                "messages": [
                    {"role": "user", "content": text},
                    {"role": "assistant", "content": answer_letter},
                ],
                "images": [f"{args.image_root_name}/{i}.jpg" for i in shown_items + [c["item_id"] for c in candidates]],
                "task": "compat",
                "source": source,
                "meta": meta,
            }
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            written += 1
    report(out_path, written, skipped, untitled)


def report(out_path, written, skipped, untitled):
    line = f"{os.path.basename(out_path)}: wrote {written:,} records"
    if skipped:
        reasons = ", ".join(f"{why} {count:,}" for why, count in sorted(skipped.items()))
        line += f", skipped {sum(skipped.values()):,} ({reasons})"
    if untitled:
        line += f"; {untitled:,} item slots had no title or url_name"
    print(line)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True, help="folder with images/, polyvore_item_metadata.json and the split folders")
    ap.add_argument("--split-type", choices=("disjoint", "nondisjoint"), required=True)
    ap.add_argument("--out", required=True, help="output folder")
    ap.add_argument("--max-items-per-outfit", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--image-root-name", default="polyvore_outfits/images",
                    help="prefix written in front of <item_id>.jpg in the records")
    ap.add_argument("--check-images", action="store_true", help="skip questions whose jpg is missing under data-root/images")
    ap.add_argument("--no-titles", action="store_true", help="leave item titles out of the prompt")
    args = ap.parse_args()

    meta_path = os.path.join(args.data_root, "polyvore_item_metadata.json")
    if os.path.isfile(meta_path):
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
        print(f"{len(meta):,} items in metadata")
    else:
        # The ungated split mirror has no metadata. Rows are still worth
        # building (the images and labels are the task), so run without
        # titles and say so in every row's meta.
        meta = None
        args.no_titles = True
        print("polyvore_item_metadata.json not found, prompts get no titles and meta.titles_available is false")
    if not args.check_images:
        print("not checking that image files exist (pass --check-images)")

    folder = os.path.join(args.data_root, args.split_type)
    image_dir = os.path.join(args.data_root, "images")
    source = f"polyvore_outfits_{args.split_type}"
    os.makedirs(args.out, exist_ok=True)

    for name in SPLITS:
        split = Split(folder, name, meta, image_dir, args.check_images)
        for kind, filename, writer in (
            ("compat", f"compatibility_{name}.txt", write_compat),
            ("fitb", f"fill_in_blank_{name}.json", write_fitb),
        ):
            path = os.path.join(folder, filename)
            if not os.path.isfile(path):
                print(f"{filename} not found, no {kind}_{name}.jsonl")
                continue
            writer(split, path, os.path.join(args.out, f"{kind}_{name}.jsonl"), args, source)


if __name__ == "__main__":
    main()
