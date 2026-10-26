#!/usr/bin/env python3
"""Fetch the raw datasets from datasets/inventory/ into datasets/raw/<name>/.

usage: download.py [--root datasets/raw] NAME [NAME ...]
       download.py --all-small

One function per dataset, listed at the bottom. Hugging Face repos go through
huggingface_hub (pip install huggingface_hub); everything else is a plain
HTTP download with the standard library. Each folder gets a PROVENANCE.md
with the date, the source, the license as the inventory records it and a
sha256 per file, which is the trail the guideline asks for.

The URLs and repo ids are copied from datasets/inventory/download_notes.md,
checked on 18 October 2026. This script was written on a machine that could
not reach Hugging Face, S3, UCSD or Zenodo, so the downloads themselves are
untested; if one fails, the fix is in that dataset's function.
"""
import argparse
import hashlib
import json
import os
import sys
import urllib.request
from datetime import date

INVENTORY = "datasets/inventory/README.md"
DEFAULT_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw")

# Hashing is cheap next to the download, but hashing a 10 GB zip is not,
# and a zip that size is not something we will ever re-download to compare.
HASH_LIMIT = 1 << 30


def human(n):
    if n >= 1 << 30:
        return f"{n / (1 << 30):.2f} GB"
    if n >= 1 << 20:
        return f"{n / (1 << 20):.1f} MB"
    if n >= 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n} B"


def digest(path, algo="sha256"):
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def fetch(url, dest, checksum=None):
    """Stream url to dest. An existing dest is left alone.

    The download goes to dest.part and is only renamed into place at the end
    (after the checksum matches, if one is given as "md5:<hex>"), so a file
    that is there is a file that arrived whole. A crashed download leaves a
    .part file behind, which this overwrites on the next run.
    """
    if os.path.exists(dest):
        print(f"have {os.path.basename(dest)}, skipping")
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    part = dest + ".part"
    print(f"fetching {url}")
    with urllib.request.urlopen(url, timeout=60) as response, open(part, "wb") as out:
        length = response.headers.get("Content-Length")
        total = f" of {human(int(length))}" if length else ""
        done = shown = 0
        while chunk := response.read(1 << 20):
            out.write(chunk)
            done += len(chunk)
            # One line per 256 MB is enough to see that a multi-GB zip is still moving.
            if done - shown >= 256 << 20:
                print(f"  {human(done)}{total}")
                shown = done
    if checksum:
        algo, _, want = checksum.partition(":")
        got = digest(part, algo)
        if got != want:
            raise ValueError(f"{part}: {algo} is {got} but the server says {want}; left as .part, not renamed into place")
    os.replace(part, dest)
    print(f"wrote {os.path.basename(dest)}, {human(done)}")


def hf_snapshot(repo, dest, allow=None, ignore=None):
    """Download a Hugging Face dataset repo, or the part matching allow/ignore, into dest.

    Lists the files first and prints what will come down, because for the big
    repos the patterns are the only thing standing between us and 43 GB.
    Returns a source string with the exact commit for PROVENANCE.md.
    """
    # Imported here so the direct downloads work without huggingface_hub installed.
    from huggingface_hub import HfApi, RepoFile, snapshot_download
    from huggingface_hub.utils import filter_repo_objects

    api = HfApi()
    sha = api.dataset_info(repo).sha
    tree = api.list_repo_tree(repo, repo_type="dataset", revision=sha, recursive=True)
    files = [entry for entry in tree if isinstance(entry, RepoFile)]
    wanted = list(filter_repo_objects(files, allow_patterns=allow, ignore_patterns=ignore, key=lambda f: f.path))
    print(f"{repo} at {sha[:10]}: {len(wanted)} of {len(files)} files, {human(sum(f.size or 0 for f in wanted))}")
    for f in wanted[:40]:
        print(f"  {f.path}  {human(f.size or 0)}")
    if len(wanted) > 40:
        print(f"  ... and {len(wanted) - 40} more")
    snapshot_download(repo, repo_type="dataset", revision=sha, local_dir=dest,
                      allow_patterns=allow, ignore_patterns=ignore)
    return f"https://huggingface.co/datasets/{repo} at commit {sha}"


def write_provenance(dest, source, license_note, notes=()):
    rows = []
    for folder, dirs, files in os.walk(dest):
        # snapshot_download keeps its own bookkeeping under .cache; it is not data.
        dirs[:] = [d for d in dirs if d != ".cache"]
        for name in files:
            if name == "PROVENANCE.md" or name.endswith(".part"):
                continue
            path = os.path.join(folder, name)
            size = os.path.getsize(path)
            rel = os.path.relpath(path, dest)
            rows.append((rel, size, digest(path) if size < HASH_LIMIT else "not hashed, over 1 GB"))
    rows.sort()

    lines = [
        f"# {os.path.basename(dest)}",
        "",
        f"Written {date.today().isoformat()} by datasets/download.py. Re-running the",
        "script rewrites this file from whatever is in the folder.",
        "",
        f"Source: {source}",
        "",
        f"License as recorded in {INVENTORY}: {license_note}",
        "",
    ]
    for note in notes:
        lines += [note, ""]
    lines.append(f"{len(rows)} files, {human(sum(size for _, size, _ in rows))}. sha256 per file:")
    lines.append("")
    lines += [f"    {rel}  {human(size)}  {hash_}" for rel, size, hash_ in rows]
    with open(os.path.join(dest, "PROVENANCE.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"wrote {os.path.join(os.path.basename(dest), 'PROVENANCE.md')}, {len(rows)} files")


# Polyvore Outfits, three routes to the same dataset. The ungated splits and the
# Marqo images together do not cover the full item set; the gated official copy
# does. See the inventory for the counts.

POLYVORE_PAGE = "https://huggingface.co/datasets/mvasil/polyvore-outfits"


def polyvore_splits(root):
    dest = os.path.join(root, "polyvore_splits")
    source = hf_snapshot("owj0421/polyvore-outfits", dest)
    write_provenance(dest, source,
                     '"other" on the card, which defers to the original Polyvore Outfits terms '
                     "(academic and non-profit research). Split files only, no images.")


def polyvore_images_marqo(root):
    dest = os.path.join(root, "polyvore_images_marqo")
    source = hf_snapshot("Marqo/polyvore", dest)
    write_provenance(dest, source,
                     "Apache-2.0 on the card, with no attribution to the original authors. "
                     "Images for about 94k of the 251k items and no outfit structure.")


def polyvore_official(root):
    from huggingface_hub import get_token
    from huggingface_hub.errors import GatedRepoError

    # Checking for a token first gives a clearer message than the 401 the Hub
    # sends back for an anonymous request to a gated repo.
    if get_token() is None:
        sys.exit("no Hugging Face token found. Run `hf auth login` (older installs: `huggingface-cli login`) "
                 f"or set HF_TOKEN, with an account that has accepted the terms at {POLYVORE_PAGE}")
    dest = os.path.join(root, "polyvore_official")
    try:
        source = hf_snapshot("mvasil/polyvore-outfits", dest)
    except GatedRepoError:
        print(f"the Hub refused access to mvasil/polyvore-outfits. Open {POLYVORE_PAGE} in a browser, "
              "logged in as the same account as the token, tick the conditions (academic and non-profit "
              "research use) and press the access button. Approval is automatic; then run this again.",
              file=sys.stderr)
        raise
    write_provenance(dest, source,
                     "Card says CC BY 4.0 but the access box says solely for academic and non-profit "
                     "research purposes; quote it as academic use. The images are not owned by the authors.",
                     notes=["First check: open one parquet shard, confirm the image column is bytes, and "
                            "count items against the paper (251,008 nondisjoint, 152,785 disjoint)."])


# Fashionpedia, official S3 release. Split in two because the annotation JSON
# is what task (a) needs first and the image zips are the big part.

FASHIONPEDIA_S3 = "https://s3.amazonaws.com/ifashionist-dataset"
FASHIONPEDIA_SOURCE = f"{FASHIONPEDIA_S3}/ (listed at https://github.com/cvdfoundation/fashionpedia)"
FASHIONPEDIA_LICENSE = ("Annotations and ontology CC BY 4.0 "
                        "(https://fashionpedia.github.io/home/data_license.html). Images come from "
                        "Flickr, Unsplash, Burst, Freestocks, Kaboompics and Pexels and are not owned "
                        "by Fashionpedia; the user takes responsibility.")


def fashionpedia_annotations(root):
    dest = os.path.join(root, "fashionpedia")
    # instances_attributes_* hold the per-garment attributes that the HF mirror
    # drops. The attributes_* files are listed on the same page; the notes do not
    # say how they differ, so look at one before using it.
    for name in ["instances_attributes_train2020.json", "instances_attributes_val2020.json",
                 "attributes_train2020.json", "attributes_val2020.json"]:
        fetch(f"{FASHIONPEDIA_S3}/annotations/{name}", os.path.join(dest, name))
    write_provenance(dest, FASHIONPEDIA_SOURCE, FASHIONPEDIA_LICENSE)


def fashionpedia_images(root):
    dest = os.path.join(root, "fashionpedia")
    # 46.8k images at up to 1024 px. The inventory could not read the zip sizes;
    # budget about 10 GB and check.
    for name in ["train2020.zip", "val_test2020.zip"]:
        fetch(f"{FASHIONPEDIA_S3}/images/{name}", os.path.join(dest, name))
    write_provenance(dest, FASHIONPEDIA_SOURCE, FASHIONPEDIA_LICENSE)


def deepfashion_multimodal_marqo(root):
    # The original DeepFashion-MultiModal lives on Google Drive under
    # non-commercial research terms with no redistribution. This Marqo mirror on
    # the Hub has no license field at all. Pulling it beats fighting gdown, but
    # the mirror does not change the terms, so the thesis cites the original
    # (github.com/yumingj/DeepFashion-MultiModal) and follows its restrictions.
    dest = os.path.join(root, "deepfashion_multimodal_marqo")
    source = hf_snapshot("Marqo/deepfashion-multimodal", dest)
    write_provenance(dest, source,
                     "No license field on the mirror. The original is non-commercial research only, "
                     "no redistribution (README of github.com/yumingj/DeepFashion-MultiModal); "
                     "those terms still apply to this copy.")


UCSD ="https://mcauleylab.ucsd.edu/public_datasets/data"
FIT_LICENSE = ("No license stated on https://cseweb.ucsd.edu/~jmcauley/datasets.html; "
               "the page asks to cite Misra, Wan and McAuley, RecSys 2018.")


def modcloth(root):
    dest = os.path.join(root, "modcloth")
    url = f"{UCSD}/modcloth/modcloth_final_data.json.gz"
    fetch(url, os.path.join(dest, "modcloth_final_data.json.gz"))
    write_provenance(dest, url, FIT_LICENSE)


def renttherunway(root):
    dest = os.path.join(root, "renttherunway")
    url = f"{UCSD}/renttherunway/renttherunway_final_data.json.gz"
    fetch(url, os.path.join(dest, "renttherunway_final_data.json.gz"))
    write_provenance(dest, url, FIT_LICENSE)


def fashion_style_instruct(root):
    dest = os.path.join(root, "fashion_style_instruct")
    source = hf_snapshot("neuralwork/fashion-style-instruct", dest)
    write_provenance(dest, source, "MIT. 3,193 rows, written by GPT-3.5.")


def fashionrec_tables(root):
    # FashionRec has no license anywhere (no card field, no LICENSE file) and sits
    # under an anonymised account, so it is for reading, analysis and prompt
    # design only, not for training, unless the authors add terms. The whole repo
    # is 43.5 GB, nearly all of it data/item_images.tar.gz plus the dialogue tar
    # shards; this pulls just the tables and the text around them.
    dest = os.path.join(root, "fashionrec_tables")
    source = hf_snapshot("Anony100/FashionRec", dest,
                         allow=["*.md", "*.txt", "*.json", "*.jsonl", "*.csv", "*.parquet", "prompts/*"],
                         ignore=["*.tar", "*.tar.gz", "*.tgz", "*.zip"])
    write_provenance(dest, source,
                     "None. No license on the card, in the README or as a file. Inherits whatever "
                     "terms iFashion, Polyvore-519 and Fashion32 have, which are also unstated. "
                     "Use for analysis and prompt design only.")


# Street Fashion Style on Zenodo. The record API lists every file with its size,
# download link and md5, so nothing about the file layout is hardcoded here.

ZENODO_SFS = "https://zenodo.org/api/records/833051"
SFS_SOURCE = "https://zenodo.org/records/833051 (Street Fashion Style, Gu et al. 2017)"
SFS_LICENSE = "CC BY-NC 4.0."


def zenodo_files():
    with urllib.request.urlopen(ZENODO_SFS, timeout=60) as response:
        record = json.load(response)
    files = {entry["key"]: entry for entry in record["files"]}
    print(f"zenodo record 833051 has {len(files)} files, {human(sum(f['size'] for f in files.values()))}:")
    for key in sorted(files):
        print(f"  {key}  {human(files[key]['size'])}")
    return files


def sfs_metadata(root):
    dest = os.path.join(root, "sfs")
    files = zenodo_files()
    # The README is here because the inventory could not read the column list
    # through the proxy I was behind. Decide about the 27 image parts after looking at
    # the occasion, style and season columns.
    for key in ["SFS_metadata.csv", "README.md"]:
        fetch(files[key]["links"]["self"], os.path.join(dest, key), checksum=files[key]["checksum"])
    write_provenance(dest, SFS_SOURCE, SFS_LICENSE)


def sfs_images(root):
    dest = os.path.join(root, "sfs")
    files = zenodo_files()
    parts = sorted(key for key in files if key.startswith("images-"))
    print(f"{len(parts)} image parts, {human(sum(files[key]['size'] for key in parts))} in all")
    for key in parts:
        fetch(files[key]["links"]["self"], os.path.join(dest, key), checksum=files[key]["checksum"])
    write_provenance(dest, SFS_SOURCE, SFS_LICENSE,
                     notes=["The record page says to join and extract the parts with `cat images-* | tar zx`."])


DATASETS = {
    "polyvore_splits": (polyvore_splits, "owj0421/polyvore-outfits, split files only, 160 MB"),
    "polyvore_images_marqo": (polyvore_images_marqo, "Marqo/polyvore, 94k item images, size not on the card"),
    "polyvore_official": (polyvore_official, "mvasil/polyvore-outfits, gated, needs a token, 6.7 GB"),
    "fashionpedia_annotations": (fashionpedia_annotations, "official S3 annotation JSON, sizes unknown"),
    "fashionpedia_images": (fashionpedia_images, "official S3 image zips, about 10 GB"),
    "deepfashion_multimodal_marqo": (deepfashion_multimodal_marqo, "Marqo/deepfashion-multimodal, 42.5k rows with images"),
    "modcloth": (modcloth, "UCSD fit data, 8.5 MB"),
    "renttherunway": (renttherunway, "UCSD fit data, 31 MB"),
    "fashion_style_instruct": (fashion_style_instruct, "neuralwork/fashion-style-instruct, 3,193 rows"),
    "fashionrec_tables": (fashionrec_tables, "Anony100/FashionRec tables and text only, no images"),
    "sfs_metadata": (sfs_metadata, "Street Fashion Style metadata CSV and README from Zenodo, 47.5 MB"),
    "sfs_images": (sfs_images, "Street Fashion Style image parts from Zenodo, 27.4 GB"),
}

SMALL = ["polyvore_splits", "modcloth", "renttherunway", "fashion_style_instruct",
         "fashionpedia_annotations", "sfs_metadata"]


def main():
    ap = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="datasets:\n" + "\n".join(f"  {name:28} {what}" for name, (_, what) in DATASETS.items()))
    ap.add_argument("names", nargs="*", metavar="NAME")
    ap.add_argument("--root", default=DEFAULT_ROOT, help="where to put things (default: datasets/raw next to this script)")
    ap.add_argument("--all-small", action="store_true", help="the quick ones: " + ", ".join(SMALL))
    args = ap.parse_args()

    names = list(dict.fromkeys((SMALL if args.all_small else []) + args.names))
    unknown = [name for name in names if name not in DATASETS]
    if unknown:
        ap.error(f"unknown dataset {', '.join(unknown)}; see --help for the names")
    if not names:
        ap.error("give at least one dataset name, or --all-small")

    for name in names:
        print(f"== {name}")
        DATASETS[name][0](args.root)


if __name__ == "__main__":
    main()
