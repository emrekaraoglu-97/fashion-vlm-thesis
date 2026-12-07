#!/usr/bin/env python3
"""Assemble the training files from the per-task JSONL under datasets/processed.

usage: package.py [--config mix.json] [--out datasets/processed/final] [--root datasets/processed]
                  [--seed 0] [--drop-leaks]

CONFIG below says which files feed each part of the mix, how many rows to
take, how often to repeat them and what to leave out. The output is
train.jsonl and val.jsonl with messages and images only, a .meta.jsonl
sidecar next to each in the same line order (task, source, origin file and
line, and the row's meta), stats.json with every count, and
test_manifest.json naming the test files the numbers will be reported on.

A source in "train" or "val" is one path or a list of alternatives, and the
first alternative that exists wins. That is how compat switches from the
rating-only rows to the teacher-explained file the day it exists, with no
edit here. Paths are relative to root, like the image paths in the rows.
"""
import argparse
import collections
import hashlib
import json
import os
import random

CONFIG = {
    "root": "datasets/processed",
    "out": "datasets/processed/final",
    "seed": 0,
    "entries": {
        "compat": {
            "task": "compat",
            "train": [["compat/disjoint/compat_train_explained.jsonl", "compat/disjoint/compat_train.jsonl"]],
            "val": [["compat/disjoint/compat_valid_explained.jsonl", "compat/disjoint/compat_valid.jsonl"]],
            "test": ["compat/disjoint/compat_test.jsonl"],
            "cap": 12000, "val_cap": 500, "weight": 1,
        },
        "fitb": {
            "task": "compat",
            "train": ["compat/disjoint/fitb_train.jsonl"],
            "val": ["compat/disjoint/fitb_valid.jsonl"],
            "test": ["compat/disjoint/fitb_test.jsonl"],
            "cap": 6000, "val_cap": 300, "weight": 1,
        },
        "vqa_closed": {
            "task": "vqa",
            "train": ["vqa/train.jsonl"],
            "val": ["vqa/val.jsonl"],
            "test": ["vqa/test.jsonl", "vqa/test_official.jsonl"],
            "cap": 20000, "val_cap": 1000, "weight": 1,
        },
        # The next three are teacher output that does not exist yet; the caps
        # go up when it does. The file names are the ones the teacher README
        # gives for each job's --out.
        "vqa_open": {
            "task": "vqa",
            "train": ["vqa_open/train.jsonl"],
            "val": ["vqa_open/val.jsonl"],
            "test": ["vqa_open/test.jsonl", "vqa_open/test_official.jsonl"],
            "cap": 0, "val_cap": 0, "weight": 1,
        },
        "style": {
            "task": "style",
            "train": ["style/train.jsonl"],
            "val": ["style/val.jsonl"],
            "test": ["style/test.jsonl", "style/test_official.jsonl"],
            "cap": 0, "val_cap": 0, "weight": 1,
            # prompts.md: low-confidence labels are looked at, not trained on.
            "exclude": {"confidence": "low"},
        },
        "advice": {
            "task": "advice",
            "train": ["advice/dialogues_train.jsonl"],
            "val": ["advice/dialogues_val.jsonl"],
            "test": [],
            "cap": 0, "val_cap": 0, "weight": 1,
        },
        "sizefit": {
            "task": "sizefit",
            "train": [["sizefit/train_paraphrased.jsonl", "sizefit/train.jsonl"]],
            "val": [["sizefit/val_paraphrased.jsonl", "sizefit/val.jsonl"]],
            "test": ["sizefit/test.jsonl", "sizefit/eval_edge_cases.jsonl"],
            "cap": 3000, "val_cap": 300, "weight": 1,
        },
    },
}


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if line.strip():
                yield n, json.loads(line)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve(source, root):
    """A source is one path or a list of alternatives; the first that exists wins."""
    options = [source] if isinstance(source, str) else list(source)
    for path in options:
        if os.path.isfile(os.path.join(root, path)):
            return path, options
    return None, options


def excluded(row, rule):
    meta = row.get("meta") or {}
    for key, values in rule.items():
        values = values if isinstance(values, list) else [values]
        if meta.get(key) in values:
            return True
    return False


def dedupe_key(row):
    return (tuple(row.get("images") or []),
            tuple(m["content"] for m in row["messages"] if m["role"] == "user"))


def test_images_of(config, root):
    """Every image path in every test file that exists, and the manifest of
    those files. A test file listed for an entry with cap 0 still counts: the
    model is evaluated on it whether or not that task is trained."""
    images = set()
    manifest = {"root": root, "files": [], "missing": []}
    for name, entry in config["entries"].items():
        for path in entry.get("test") or []:
            full = os.path.join(root, path)
            if not os.path.isfile(full):
                manifest["missing"].append({"entry": name, "path": path})
                continue
            rows = 0
            file_images = set()
            for _, row in read_jsonl(full):
                rows += 1
                file_images.update(row.get("images") or [])
            images |= file_images
            manifest["files"].append({"entry": name, "task": entry["task"], "path": path, "rows": rows,
                                      "images": len(file_images), "sha256": sha256(full)})
    return images, manifest


def collect(name, entry, split, root, test_images, drop_leaks, rng):
    """Rows of one entry for one split after the exclude rule, the leak check,
    dedupe and the cap. Returns (rows as (path, line, row), counts)."""
    cap = entry.get("cap" if split == "train" else "val_cap", 0) or 0
    counts = {"files": [], "read": 0, "excluded": 0, "leaked": 0, "duplicates": 0, "kept": 0}
    if cap <= 0:
        return [], counts
    sources = entry.get(split) or []
    if isinstance(sources, str):
        sources = [sources]
    rule = entry.get("exclude") or {}
    rows, seen = [], set()
    for source in sources:
        path, options = resolve(source, root)
        if path is None:
            raise SystemExit(f"{name} {split}: none of {options} exists under {root}")
        counts["files"].append(path)
        for n, row in read_jsonl(os.path.join(root, path)):
            counts["read"] += 1
            if row.get("task", entry["task"]) != entry["task"]:
                raise SystemExit(f"{path}:{n}: task {row['task']!r} but the entry {name} is {entry['task']!r}")
            if excluded(row, rule):
                counts["excluded"] += 1
                continue
            if any(img in test_images for img in row.get("images") or []):
                counts["leaked"] += 1
                if drop_leaks:
                    continue
            key = dedupe_key(row)
            if key in seen:
                counts["duplicates"] += 1
                continue
            seen.add(key)
            rows.append((path, n, row))
    rng.shuffle(rows)
    # "max_per": {"style": 450} keeps at most 450 rows for any one value of
    # meta.style. The teacher labelled 37 percent of the images
    # glamorous/evening, and without a ceiling the easiest thing for the
    # student to learn is to say that.
    limits = entry.get("max_per") or {} if split == "train" else {}
    if limits:
        seen_values = {key: {} for key in limits}
        under = []
        for item in rows:
            meta = item[2].get("meta") or {}
            if all(seen_values[key].get(meta.get(key), 0) < limit for key, limit in limits.items()):
                under.append(item)
                for key in limits:
                    seen_values[key][meta.get(key)] = seen_values[key].get(meta.get(key), 0) + 1
        counts["over_label_limit"] = len(rows) - len(under)
        rows = under
    rows = rows[:cap]
    counts["kept"] = len(rows)
    return rows, counts


def write_split(out, split, items):
    """items are (entry name, task, path, line, row). The data file carries only
    what the trainer reads; everything else goes to the sidecar, same order."""
    data_path = os.path.join(out, f"{split}.jsonl")
    meta_path = os.path.join(out, f"{split}.meta.jsonl")
    with open(data_path, "w", encoding="utf-8") as data, open(meta_path, "w", encoding="utf-8") as meta:
        for name, task, path, line, row in items:
            record = {"messages": row["messages"]}
            if row.get("images"):
                record["images"] = row["images"]
            data.write(json.dumps(record, ensure_ascii=False) + "\n")
            meta.write(json.dumps({"task": task, "entry": name, "source": row.get("source"), "file": path,
                                   "line": line, "meta": row.get("meta")}, ensure_ascii=False) + "\n")
    print(f"wrote {len(items):,} rows to {data_path}")
    return data_path


def summary(items):
    images = set()
    for _, _, _, _, row in items:
        images.update(row.get("images") or [])
    return {
        "rows": len(items),
        "by_task": dict(collections.Counter(task for _, task, _, _, _ in items)),
        "by_entry": dict(collections.Counter(name for name, _, _, _, _ in items)),
        "with_images": sum(1 for *_, row in items if row.get("images")),
        "text_only": sum(1 for *_, row in items if not row.get("images")),
        "distinct_images": len(images),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", help="JSON with the same shape as CONFIG; replaces it")
    ap.add_argument("--root", help="folder the source paths and image paths are relative to")
    ap.add_argument("--out")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--drop-leaks", action="store_true",
                    help="drop train and val rows whose image is in a test file instead of refusing")
    args = ap.parse_args()

    config = CONFIG
    if args.config:
        with open(args.config, encoding="utf-8") as f:
            config = json.load(f)
    root = args.root or config["root"]
    out = args.out or config["out"]
    seed = args.seed if args.seed is not None else config.get("seed", 0)
    rng = random.Random(seed)

    test_images, manifest = test_images_of(config, root)
    print(f"{len(manifest['files'])} test files, {len(test_images):,} test images"
          + (f", {len(manifest['missing'])} listed test files missing" if manifest["missing"] else ""))

    stats = {"seed": seed, "root": root, "drop_leaks": args.drop_leaks, "config": config, "entries": {}}
    train, val = [], []
    leaked = 0
    for name, entry in config["entries"].items():
        if int(entry.get("weight", 1)) != entry.get("weight", 1) or entry.get("weight", 1) < 1:
            raise SystemExit(f"{name}: weight must be a whole number of 1 or more")
        stats["entries"][name] = {}
        for split, bucket in (("train", train), ("val", val)):
            rows, counts = collect(name, entry, split, root, test_images, args.drop_leaks, rng)
            weight = int(entry.get("weight", 1)) if split == "train" else 1
            counts["weight"] = weight
            counts["written"] = len(rows) * weight
            stats["entries"][name][split] = counts
            leaked += counts["leaked"]
            if not counts["files"]:
                continue
            print(f"{name} {split}: {', '.join(counts['files'])}: {counts['read']:,} read, "
                  f"{counts['excluded']:,} excluded, {counts['leaked']:,} in a test file, "
                  f"{counts['duplicates']:,} duplicates, "
                  + (f"{counts['over_label_limit']:,} over a label limit, " if "over_label_limit" in counts else "")
                  + f"{counts['kept']:,} kept"
                  + (f" x{weight}" if weight > 1 else ""))
            for _ in range(weight):
                bucket.extend((name, entry["task"], path, n, row) for path, n, row in rows)

    if leaked and not args.drop_leaks:
        raise SystemExit(f"{leaked:,} train or val rows use an image that is in a test file; "
                         "fix the split or pass --drop-leaks to drop them")

    # A val row that is also a train row measures nothing.
    train_keys = {dedupe_key(row) for *_, row in train}
    before = len(val)
    val = [item for item in val if dedupe_key(item[4]) not in train_keys]
    stats["val_rows_also_in_train"] = before - len(val)
    if before - len(val):
        print(f"dropped {before - len(val):,} val rows that are also in train")

    rng.shuffle(train)
    rng.shuffle(val)
    os.makedirs(out, exist_ok=True)
    write_split(out, "train", train)
    write_split(out, "val", val)

    stats["train"] = summary(train)
    stats["val"] = summary(val)
    train_images = {img for *_, row in train for img in row.get("images") or []}
    val_images = {img for *_, row in val for img in row.get("images") or []}
    # Polyvore's standard split shares items between train and valid, so this
    # is reported rather than refused; the test files are what has to be clean.
    stats["train_val_shared_images"] = len(train_images & val_images)
    stats["test_images"] = len(test_images)
    stats["leaked_rows"] = leaked
    print(f"train: {stats['train']['rows']:,} rows, {stats['train']['distinct_images']:,} images, "
          "by task " + ", ".join(f"{t} {n:,}" for t, n in sorted(stats["train"]["by_task"].items())))
    print(f"val: {stats['val']['rows']:,} rows, {stats['val']['distinct_images']:,} images, "
          "by task " + ", ".join(f"{t} {n:,}" for t, n in sorted(stats["val"]["by_task"].items())))
    print(f"{stats['train_val_shared_images']:,} images shared between train and val")

    with open(os.path.join(out, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=1, ensure_ascii=False)
    with open(os.path.join(out, "test_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
    print(f"wrote stats.json and test_manifest.json to {out}")


if __name__ == "__main__":
    main()
