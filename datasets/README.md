# datasets

Three things live here. `inventory/` is the survey of candidate datasets
(`README.md` is the table and the per-task picks, `download_notes.md` has the
URLs and the quirks, `sources.md` lists every page I checked). `download.py`
fetches the ones we decided to use. `raw/` and `processed/` are where the data
goes; both are gitignored, so a fresh clone has them empty.

`raw/<name>/` holds each dataset exactly as it came from the source, one folder
per dataset name as `download.py` knows it, plus a `PROVENANCE.md` the script
writes with the date, the source URL or Hugging Face commit, the license as the
inventory recorded it, and a sha256 per file. That file is the licensing trail
the guideline asks for, so leave it alone and do not hand-edit anything in
`raw/`. The Fashionpedia halves and the two Street Fashion Style downloads
share a folder (`raw/fashionpedia/`, `raw/sfs/`).

`processed/` holds the training and evaluation JSONL that the scripts in
`data_prep/` produce from `raw/`, in the record format described in
`data_prep/README.md`. Nothing goes in there without passing
`data_prep/validate_jsonl.py`.

## Getting the data

The script needs Python 3.8 or newer and, for the Hugging Face repos,
`huggingface_hub`:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install huggingface_hub
python3 datasets/download.py --help
```

Homebrew's Python on the Mac refuses global pip installs, hence the venv.
Activate it again in every new terminal before running anything here.

Run it from the repo root. It takes dataset names, or `--all-small` for the
quick ones, and puts everything under `datasets/raw/` (override with `--root`).
A file that is already there is skipped, so re-running after a dropped
connection just picks up what is missing; a half-finished file is left as
`.part` and overwritten next time. Errors are not caught, so a dead URL or a
refused login shows up as a traceback and the script stops there.

Order to download in:

1. `python3 datasets/download.py --all-small`. That is the Polyvore split files, ModCloth, RentTheRunway, fashion-style-instruct, the Fashionpedia annotation JSON and the Street Fashion Style metadata CSV. Well under a gigabyte apart from the Fashionpedia JSON, whose size the inventory could not read.
2. `python3 datasets/download.py polyvore_official`, after the manual step below. 6.7 GB.
3. `python3 datasets/download.py fashionpedia_images`. Two zips, about 10 GB.
4. `python3 datasets/download.py polyvore_images_marqo deepfashion_multimodal_marqo fashionrec_tables` when the tasks that need them come up. The script prints the file list and total size for a Hugging Face repo before it starts pulling, so you can stop it if the number looks wrong.

The one manual step is Polyvore Outfits. The official copy
`mvasil/polyvore-outfits` is gated with automatic approval: open
https://huggingface.co/datasets/mvasil/polyvore-outfits in a browser while
logged in to Hugging Face, tick the conditions (academic and non-profit
research use) and press the access button. Then `hf auth login` once on the
Mac (`huggingface-cli login` on older installs, or set `HF_TOKEN`). The
script checks for a token before it starts and, if the Hub still refuses,
prints the same instruction and stops.

## Disk space

From the inventory, where it states a size. The small set is about 250 MB plus
the Fashionpedia JSON. The official Polyvore repo is 6.7 GB and the Fashionpedia
image zips are probably around 10 GB, so the core of the thesis fits in 20 GB.
The two Marqo mirrors (Polyvore images, DeepFashion-MultiModal) do not state a
size on their cards; the original DeepFashion-MultiModal images are 5.4 GB, so
expect that order for each. FashionRec is 43.5 GB in full but `fashionrec_tables`
takes only the parquet, JSON and text files and skips `item_images.tar.gz` and
the dialogue tar shards, so it should be small; the printed listing will say.
Street Fashion Style images are 27.4 GB on top of all that. Plan for 30 GB
without the optional archives and about 100 GB with everything.

## Optional later downloads

Street Fashion Style images: `python3 datasets/download.py sfs_images` pulls
the 27 parts (`images-00` to `images-26`, 27.4 GB) from the Zenodo record,
checking each against the md5 Zenodo publishes, and the record page says to
join and extract them with `cat images-* | tar zx`. Look at the occasion, style
and season columns of `SFS_metadata.csv` first and decide whether all of it is
needed.

The rest are not in the script because they need a browser login or a Drive
client: the original DeepFashion-MultiModal from Google Drive (`gdown`), the
FashionRec image tarball, Amazon Reviews 2023 Amazon_Fashion, the H&M and
Fashion Product Images sets on Kaggle, and SIMMC 2.1 via git lfs. The commands
and the terms for each are in `inventory/download_notes.md`.

## Caveat

`download.py` was written in a sandbox that could not reach Hugging Face, S3,
UCSD or Zenodo, so the downloads themselves have not been run. What was tested:
argument handling, the token check, the gated-repo message, the direct
download and checksum code against a local HTTP server, and the Hugging Face
listing and pattern filter against a fake repo tree. The ids and URLs are
copied from `inventory/download_notes.md`, which were checked on 18 October
2026. If something has moved since, the fix is in that dataset's function in
the script; each one is a few lines.
