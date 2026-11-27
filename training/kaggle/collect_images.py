#!/usr/bin/env python3
"""Tar the images that a set of JSONL files refer to, with their paths
relative to the dataset root, so a training session can restore exactly the
pixels it needs and nothing else.

usage: collect_images.py --root datasets/processed --out images.tar FILE [FILE ...]

Uncompressed on purpose: the files are JPEGs already. Prints the count and
size, and lists missing files instead of writing an archive with holes.
"""
import argparse
import json
import os
import tarfile


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    paths = set()
    for path in args.files:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    paths.update(json.loads(line).get("images") or [])
    paths = sorted(paths)
    missing = [p for p in paths if not os.path.isfile(os.path.join(args.root, p))]
    if missing:
        for p in missing[:10]:
            print(f"missing {p}")
        raise SystemExit(f"{len(missing):,} of {len(paths):,} images are missing under {args.root}; no archive written")

    total = 0
    with tarfile.open(args.out, "w") as tar:
        for p in paths:
            full = os.path.join(args.root, p)
            total += os.path.getsize(full)
            tar.add(full, arcname=p, recursive=False)
    print(f"wrote {len(paths):,} images, {total / (1 << 30):.2f} GB, to {args.out}")


if __name__ == "__main__":
    main()
