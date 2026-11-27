#!/usr/bin/env bash
# Save the session's data to the private Kaggle datasets: the JSONL, teacher
# outputs and reply cache as a new version of thesis-data, and the image
# archive from package_data.sh as thesis-images, once.
#
# usage: push_data.sh
#
# Two datasets rather than one because the images never change after the
# first packaging while the JSONL changes every session, and each version
# of a dataset counts against the private quota in full. FORCE_IMAGES=1
# pushes a new image archive anyway.
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$REPO"

PUSH_EXCLUDE="fashionpedia polyvore_outfits" bash training/kaggle/kaggle_ds.sh push "$DS_DATA" "$PROC" "thesis data"

tar=$SCRATCH/$DS_IMAGES.tar
if [ ! -f "$tar" ]; then
    echo "no $tar yet (package_data.sh writes it); images not pushed"
elif bash training/kaggle/kaggle_ds.sh exists "$DS_IMAGES" >/dev/null && [ "${FORCE_IMAGES:-0}" != 1 ]; then
    echo "$DS_IMAGES already exists; set FORCE_IMAGES=1 to replace it"
else
    bash training/kaggle/kaggle_ds.sh push_tar "$DS_IMAGES" "$tar" "thesis images"
fi
