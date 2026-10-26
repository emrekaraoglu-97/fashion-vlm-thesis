# Download notes

How to actually get the datasets recommended in `README.md`. Everything lands
under `datasets/raw/<name>/`, which is gitignored. Sizes are given only where a
page states them; "unknown" means I could not read the file size from the
machine I checked from (its proxy blocked HEAD requests to S3 and the UCSD server).

Hugging Face downloads below use the `hf` CLI (`pip install -U huggingface_hub`).
Gated repos need `hf auth login` with a token first.

## Polyvore Outfits (task b, c)

Official copy, gated with auto approval. Go to
https://huggingface.co/datasets/mvasil/polyvore-outfits while logged in,
tick the conditions (academic and non-profit research use, institutional or
research email requested) and press the access button. Approval is automatic
("gated: auto" in the API), then:

```
hf download mvasil/polyvore-outfits --repo-type dataset \
  --local-dir datasets/raw/polyvore_outfits
```

Storage reported by the API is 6.67 GB. The repo contains
`data/{disjoint,nondisjoint}/{train,validation,test}.parquet` (which must be
where the images live, there is no image folder), the original split files
`disjoint/` and `nondisjoint/` (`compatibility_{train,valid,test}.txt`,
`fill_in_blank_{train,valid,test}.json`, `{train,valid,test}.json`,
`typespaces.p`), a `maryland_polyvore_hardneg/` folder, and at the root
`polyvore_item_metadata.json`, `polyvore_outfit_titles.json`, `categories.csv`.
First thing to do after download: open one parquet shard and confirm the image
column is bytes, and count items against the paper (251,008 nondisjoint,
152,785 disjoint). Issue #39 on the GitHub repo says the released images are
fewer than the paper claims, so expect some missing.

If the gate ever becomes a problem, `owj0421/polyvore-outfits` (ungated, 160 MB)
has the same six split files as JSON, and `Marqo/polyvore` (Apache-2.0) has
images for about 94k items, but the two do not cover the whole item set.

## Fashionpedia (task a)

No login. Official files are on S3, listed at
https://github.com/cvdfoundation/fashionpedia:

```
mkdir -p datasets/raw/fashionpedia && cd datasets/raw/fashionpedia
wget https://s3.amazonaws.com/ifashionist-dataset/images/train2020.zip
wget https://s3.amazonaws.com/ifashionist-dataset/images/val_test2020.zip
wget https://s3.amazonaws.com/ifashionist-dataset/annotations/instances_attributes_train2020.json
wget https://s3.amazonaws.com/ifashionist-dataset/annotations/instances_attributes_val2020.json
wget https://s3.amazonaws.com/ifashionist-dataset/annotations/attributes_train2020.json
wget https://s3.amazonaws.com/ifashionist-dataset/annotations/attributes_val2020.json
```

Sizes unknown from here; 46.8k images at up to 1024 px, so budget something
like 10 GB and check. The `attributes_val2020.json` link resolved when I fetched
it, so the bucket is alive. The HF mirror `detection-datasets/fashionpedia` is
only useful if we just want images plus boxes; it has no attributes or masks.
Terms: https://fashionpedia.github.io/home/data_license.html (annotations
CC BY 4.0, images belong to their Flickr/Unsplash/Pexels etc. uploaders).

## DeepFashion-MultiModal (task a)

No form. Google Drive links are in the README at
https://github.com/yumingj/DeepFashion-MultiModal. Download the images
(~5.4 GB, 44,096 JPG at 750x1101), the `labels` folder (575 KB, three text
files for shape, fabric, colour), and the text descriptions JSON (~11 MB). Skip
parsing and DensePose (~5.7 GB) unless needed. Whole folder is ~12 GB. Drive
folders usually need a browser; `gdown --folder <url>` works for most of them.
Terms on the same README: non-commercial research only, no redistribution.
Put it in `datasets/raw/deepfashion_multimodal/`.

## Street Fashion Style, SFS (task c)

Zenodo, open, CC BY-NC 4.0. Record page https://zenodo.org/records/833051.
Files are `images-00` to `images-26` (about 1.0 GB each, the last one 733 MB,
27.4 GB in all), `SFS_metadata.csv` (47.5 MB), `README.md`, `qual_data.zip`.
Each file has a direct link of the form
`https://zenodo.org/records/833051/files/<name>?download=1`. Get the metadata
CSV and README first, look at the occasion / style / season columns, and only
then decide whether all 27 image parts are needed or a filtered subset. The
page says to join and extract with `cat images-* | tar zx`. Target folder
`datasets/raw/sfs/`.

## FashionRec (task d, b; also carries Fashion32)

Public and ungated on HF under the still-anonymised account, no license file.
43.5 GB in total, most of it `data/item_images.tar.gz`. For a first look pull
only the small parts:

```
hf download Anony100/FashionRec --repo-type dataset \
  --include "README.md" "meta/*" "prompts/*" "data/basic_recommendation/valid/*" \
  --local-dir datasets/raw/fashionrec
```

`meta/items_lite.parquet`, `meta/outfits_lite.parquet` and `meta/users_lite.parquet`
hold the item, outfit and user tables with a `source` column (iFashion,
Polyvore-519, Fashion32). The Fashion32 rows carry the 32 theme labels. The
dialogue tars are webdataset-style shards under `data/<task>/<split>/`.
Decide about the full image tarball after reading the README and a shard.
Because there is no license, note in the thesis that it was used for analysis
and prompt design, or email the authors (FashionM3, arXiv 2504.17826) for
terms before training on it.

## neuralwork/fashion-style-instruct (task d)

Open, MIT, one parquet file, 3,193 rows:

```
hf download neuralwork/fashion-style-instruct --repo-type dataset \
  --local-dir datasets/raw/fashion_style_instruct
```

## ModCloth and RentTheRunway fit data (task e)

Open, no login, from Julian McAuley's dataset page
(https://cseweb.ucsd.edu/~jmcauley/datasets.html, section "Clothing Fit Data"):

```
mkdir -p datasets/raw/fit && cd datasets/raw/fit
wget https://mcauleylab.ucsd.edu/public_datasets/data/modcloth/modcloth_final_data.json.gz
wget https://mcauleylab.ucsd.edu/public_datasets/data/renttherunway/renttherunway_final_data.json.gz
```

8.5 MB and 31 MB, one JSON object per line. Cite Misra, Wan, McAuley, RecSys
2018. The ModCloth URL resolved when I fetched it. The page shows no license,
only the citation request.

## Optional sources

Amazon Reviews 2023, Amazon_Fashion (task e phrasing, task d product text).
Direct links from https://amazon-reviews-2023.github.io/:
`https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/review_categories/Amazon_Fashion.jsonl.gz`
and `.../meta_categories/meta_Amazon_Fashion.jsonl.gz`. Sizes unknown from
here. The HF route is
`load_dataset("McAuley-Lab/Amazon-Reviews-2023", "raw_review_Amazon_Fashion", trust_remote_code=True)`.
No license stated anywhere.

H&M Personalized Fashion Recommendations (task c labels, task d grounding).
Needs a Kaggle account and acceptance of the competition rules at
https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/rules.
I could not read the rules text from outside Kaggle; read the "Data Access and
Use" section before using the data for the thesis and copy the wording into
the notes. Then `kaggle competitions download -c h-and-m-personalized-fashion-recommendations`.
Image count and archive size not verifiable from here. `articles.csv` alone is
small and also mirrored on HF (`einrafh/hnm-fashion-recommendations-data`).

Kaggle Fashion Product Images (task c `usage` labels). Kaggle login, then
`kaggle datasets download -d paramaggarwal/fashion-product-images-dataset`
(the `-small` variant is 80x60 px and useless for a VLM). License field not
readable from here; check it on the page.

SIMMC 2.1 (task d structure reference). `git lfs install && git clone
https://github.com/facebookresearch/simmc2.git`, CC BY-NC-SA 4.0, archived
repo. Only the fashion half is relevant.
