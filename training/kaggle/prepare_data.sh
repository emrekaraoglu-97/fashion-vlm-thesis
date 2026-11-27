#!/usr/bin/env bash
# Download the raw datasets, put the images where the rows expect them and
# rebuild datasets/processed with the converters. Every step checks for its
# own output first, so running it again after a cut-off session only does
# what is left.
#
# usage: prepare_data.sh
# Needs HF_TOKEN in the environment for the gated Polyvore repo.
#
# Knobs for the Polyvore parquet shards, whose column names were never seen
# (data_prep/polyvore/parquet_to_images.py guesses them and stops with the
# real list if it guesses wrong): POLYVORE_ID_COLUMN, POLYVORE_IMAGE_COLUMN,
# POLYVORE_ITEMS_COLUMN.
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"
[ -n "${HF_TOKEN:-}" ] || die "HF_TOKEN is not set"

echo "== downloads ($(stamp))"
python3 datasets/download.py --all-small
if [ -f "$RAW/polyvore_official/polyvore_item_metadata.json" ]; then
    echo "have polyvore_official"
else
    python3 datasets/download.py polyvore_official
fi

# Fashionpedia: unzip once, move the folder that holds the jpgs to the path
# the rows use, then drop the zip to get the disk back. The annotation file
# names one image, which is how the folder inside the zip is found without
# assuming its name.
unpack_fashionpedia() {
    local zip=$1 annotations=$2 dest=$3
    [ -f "$dest/.unpacked" ] && { echo "have $dest"; return; }
    [ -f "$zip" ] || python3 datasets/download.py fashionpedia_images
    local tmp="$RAW/fashionpedia/unzip_$(basename "$zip" .zip)"
    mkdir -p "$tmp"
    unzip -q -n "$zip" -d "$tmp"
    local name
    name=$(grep -o -m1 '"file_name": *"[^"]*"' "$annotations" | sed 's/.*"\([^"]*\)"$/\1/' | xargs basename)
    local found
    found=$(find "$tmp" -name "$name" | head -1)
    [ -n "$found" ] || die "$name from $annotations is not inside $zip; look at $tmp and fix the paths by hand"
    mkdir -p "$(dirname "$dest")"
    rm -rf "$dest"
    mv "$(dirname "$found")" "$dest"
    touch "$dest/.unpacked"
    rm -rf "$tmp" "$zip"
    echo "unpacked $(ls "$dest" | wc -l) files into $dest, removed $zip"
}
echo "== fashionpedia images ($(stamp))"
unpack_fashionpedia "$RAW/fashionpedia/train2020.zip" "$RAW/fashionpedia/instances_attributes_train2020.json" "$PROC/fashionpedia/train"
unpack_fashionpedia "$RAW/fashionpedia/val_test2020.zip" "$RAW/fashionpedia/instances_attributes_val2020.json" "$PROC/fashionpedia/test"

echo "== polyvore images ($(stamp))"
images=$PROC/polyvore_outfits/images
if [ -f "$images/.done" ]; then
    echo "have $images"
else
    shards=("$RAW"/polyvore_official/data/*/*.parquet)
    [ -f "${shards[0]}" ] || die "no parquet shards under $RAW/polyvore_official/data"
    python3 data_prep/polyvore/parquet_to_images.py --inspect "${shards[0]}"
    columns=()
    [ -n "${POLYVORE_ID_COLUMN:-}" ] && columns+=(--id-column "$POLYVORE_ID_COLUMN")
    [ -n "${POLYVORE_IMAGE_COLUMN:-}" ] && columns+=(--image-column "$POLYVORE_IMAGE_COLUMN")
    [ -n "${POLYVORE_ITEMS_COLUMN:-}" ] && columns+=(--items-column "$POLYVORE_ITEMS_COLUMN")
    python3 data_prep/polyvore/parquet_to_images.py --out "$images" "${columns[@]}" "${shards[@]}"
    touch "$images/.done"
fi

echo "== converters ($(stamp))"
# The official repo already has the original split layout and the metadata
# with item titles, so the mirror's refactored layout is only rewritten when
# the gated copy is not there.
if [ -f "$RAW/polyvore_official/disjoint/compatibility_train.txt" ]; then
    polyvore_root=$RAW/polyvore_official
else
    [ -d "$RAW/polyvore_outfits/disjoint" ] || python3 data_prep/polyvore/refactored_to_original.py \
        --src "$RAW/polyvore_splits" --out "$RAW/polyvore_outfits"
    polyvore_root=$RAW/polyvore_outfits
fi
# --check-images looks under <data-root>/images, so that name points at the
# extracted files; questions whose jpg the release lacks are skipped rather
# than failing the validator later (the release has fewer images than items).
ln -sfn "$images" "$polyvore_root/images"
for split in disjoint nondisjoint; do
    if [ -f "$PROC/compat/$split/fitb_test.jsonl" ]; then
        echo "have compat/$split"
    else
        python3 data_prep/polyvore/to_jsonl.py --data-root "$polyvore_root" --split-type "$split" \
            --out "$PROC/compat/$split" --seed 0 --max-items-per-outfit 8 --check-images
    fi
done

if [ -f "$PROC/vqa/test_official.jsonl" ]; then
    echo "have vqa"
else
    python3 data_prep/fashionpedia/to_vqa.py \
        --annotations "$RAW/fashionpedia/instances_attributes_train2020.json" \
        --held-out "$RAW/fashionpedia/instances_attributes_val2020.json" \
        --image-root-name fashionpedia/train --held-out-image-root-name fashionpedia/test \
        --out "$PROC/vqa" --seed 0 --per-image 4
fi

if [ -f "$PROC/sizefit/test.jsonl" ]; then
    echo "have sizefit"
else
    python3 data_prep/sizefit/generate.py --out "$PROC/sizefit" --seed 0
fi

# Seed 1 is the training set of scenarios, seed 2 the development set
# (advice/README.md); the evaluation scenarios are written by hand.
mkdir -p "$PROC/advice"
if [ -f "$PROC/advice/scenarios_seed1.jsonl" ]; then
    echo "have advice scenarios"
else
    python3 data_prep/advice/make_scenarios.py --n 2000 --seed 1 --out "$PROC/advice/scenarios_seed1.jsonl"
    python3 data_prep/advice/make_scenarios.py --n 300 --seed 2 --out "$PROC/advice/scenarios_seed2.jsonl"
fi

if [ -f "$PROC/teacher_inputs/style_label_train.jsonl" ]; then
    echo "have teacher inputs"
else
    python3 "$MAKE_TEACHER_INPUTS" \
        --annotations "$RAW/fashionpedia/instances_attributes_train2020.json" \
        --held-out "$RAW/fashionpedia/instances_attributes_val2020.json" \
        --image-root-name fashionpedia/train --held-out-image-root-name fashionpedia/test \
        --out "$PROC/teacher_inputs" --seed 0 \
        --per-split 6000 1000 1000 --style-per-split 6000 1000 1000 --audit 300
fi

echo "== validation ($(stamp))"
# Every record file, now that the images are in place; the teacher's
# .failures.jsonl files are not records and are left out.
find "$PROC/compat" "$PROC/vqa" "$PROC/sizefit" -name '*.jsonl' ! -name '*.failures.jsonl' | sort \
    | xargs python3 data_prep/validate_jsonl.py --root "$PROC" --task-field
du -shL "$RAW" "$PROC" 2>/dev/null | sed 's/^/  /'
echo "data ready ($(stamp))"
