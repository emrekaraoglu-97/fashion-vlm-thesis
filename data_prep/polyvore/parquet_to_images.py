#!/usr/bin/env python3
"""Write images/<item_id>.jpg out of the parquet shards in the Hugging Face copy.

usage: parquet_to_images.py --inspect datasets/raw/polyvore_outfits/data/nondisjoint/train.parquet
       parquet_to_images.py --out datasets/raw/polyvore_outfits/images \
           datasets/raw/polyvore_outfits/data/*/*.parquet

Needs pyarrow. Untested against the real shards: Hugging Face is not reachable
from where this was written, so the column names below are guesses. Run
--inspect first and pass --id-column / --image-column / --items-column to
match what it prints.
"""
import argparse
import collections
import io
import os

import pyarrow.parquet as pq

ID_GUESSES = ("item_id", "id", "image_id", "item")
IMAGE_GUESSES = ("image", "img", "jpg", "images")


def pick(names, guesses, what, given):
    if given:
        if given not in names:
            raise SystemExit(f"no column {given!r}; columns are {names}")
        return given
    for guess in guesses:
        if guess in names:
            return guess
    raise SystemExit(f"could not find the {what} column in {names}; pass it explicitly")


def inspect(path):
    pf = pq.ParquetFile(path)
    print(path)
    print(f"  {pf.metadata.num_rows:,} rows, {pf.metadata.num_row_groups} row groups")
    print("  schema:")
    for line in str(pf.schema_arrow).splitlines():
        print("    " + line)
    first = next(pf.iter_batches(batch_size=1)).to_pylist()[0]
    print("  first row:")
    for key, value in first.items():
        print(f"    {key}: {describe(value)}")


def describe(value):
    """A one-line view of a value with any bytes replaced by their length."""
    if isinstance(value, (bytes, bytearray)):
        return f"<{len(value)} bytes, starts {bytes(value[:4])!r}>"
    if isinstance(value, dict):
        inner = ", ".join(f"{k}: {describe(v)}" for k, v in value.items())
        return "{" + inner + "}"
    if isinstance(value, list):
        if not value:
            return "[]"
        return f"[{len(value)} items, first {describe(value[0])}]"
    text = repr(value)
    return text if len(text) < 80 else text[:77] + "..."


def image_bytes(value):
    # The datasets library stores an Image feature as {"bytes": ..., "path": ...};
    # a plain binary column is just bytes. Anything else we do not understand.
    if isinstance(value, dict):
        return value.get("bytes")
    if isinstance(value, (bytes, bytearray)):
        return bytes(value)
    return None


def write_image(out_dir, item_id, data, overwrite, counts):
    path = os.path.join(out_dir, f"{item_id}.jpg")
    if not overwrite and os.path.exists(path):
        counts["already there"] += 1
        return
    if not data.startswith(b"\xff\xd8"):
        # Not a JPEG. Re-encode rather than write a mislabelled file; PIL is
        # imported here so the script still runs without it when all is JPEG.
        from PIL import Image
        buf = io.BytesIO()
        Image.open(io.BytesIO(data)).convert("RGB").save(buf, "JPEG", quality=95)
        data = buf.getvalue()
        counts["re-encoded to jpeg"] += 1
    with open(path, "wb") as f:
        f.write(data)
    counts["written"] += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+", help="parquet shards")
    ap.add_argument("--inspect", action="store_true", help="print schema and first row, write nothing")
    ap.add_argument("--out", help="images folder to write into")
    ap.add_argument("--id-column")
    ap.add_argument("--image-column")
    ap.add_argument("--items-column", help="if a row is an outfit holding a list of item structs, the list column")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--batch-size", type=int, default=256)
    args = ap.parse_args()

    if args.inspect:
        for path in args.paths:
            inspect(path)
        return
    if not args.out:
        raise SystemExit("--out is required unless --inspect")
    os.makedirs(args.out, exist_ok=True)

    total = collections.Counter()
    for path in args.paths:
        pf = pq.ParquetFile(path)
        names = pf.schema_arrow.names
        counts = collections.Counter()
        if args.items_column:
            # One row per outfit; the item id and image live inside each struct.
            if args.items_column not in names:
                raise SystemExit(f"no column {args.items_column!r}; columns are {names}")
            inner = [f.name for f in pf.schema_arrow.field(args.items_column).type.value_type]
            id_col = pick(inner, ID_GUESSES, "item id", args.id_column)
            image_col = pick(inner, IMAGE_GUESSES, "image", args.image_column)
            columns = [args.items_column]
        else:
            id_col = pick(names, ID_GUESSES, "item id", args.id_column)
            image_col = pick(names, IMAGE_GUESSES, "image", args.image_column)
            columns = [id_col, image_col]

        for batch in pf.iter_batches(batch_size=args.batch_size, columns=columns):
            for row in batch.to_pylist():
                items = row[args.items_column] if args.items_column else [row]
                for item in items:
                    data = image_bytes(item[image_col])
                    if not data:
                        counts["no image bytes"] += 1
                        continue
                    write_image(args.out, str(item[id_col]), data, args.overwrite, counts)
        print(f"{path}: " + ", ".join(f"{k} {v:,}" for k, v in sorted(counts.items())))
        total.update(counts)
    if len(args.paths) > 1:
        print("total: " + ", ".join(f"{k} {v:,}" for k, v in sorted(total.items())))
    print(f"{len(os.listdir(args.out)):,} files in {args.out}")


if __name__ == "__main__":
    main()
