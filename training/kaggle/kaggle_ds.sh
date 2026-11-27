#!/usr/bin/env bash
# Move folders between a session and private Kaggle datasets, which is how
# work survives the 12-hour cap.
#
# usage: kaggle_ds.sh push SLUG DIR [TITLE]      tar.gz DIR (minus PUSH_EXCLUDE entries) and upload it as a new version
#                                                of USER/SLUG, creating the dataset if needed
#        kaggle_ds.sh push_tar SLUG TAR [TITLE]  upload an existing tar as is (for the image archive)
#        kaggle_ds.sh pull SLUG DEST [--link]    restore USER/SLUG into DEST; the attached /kaggle/input copy
#                                                when the notebook has it, otherwise a download; exit 0 with a
#                                                message when the dataset does not exist yet
#        kaggle_ds.sh exists SLUG
#
# Each dataset holds one archive plus dataset-metadata.json, so nothing
# depends on how Kaggle treats nested folders. If Kaggle has unpacked the
# archive on its side, pull copies the tree instead (--link symlinks its
# top-level folders, which is what the read-only image set wants).
set -euo pipefail
source "$(dirname "$0")/env.sh"

USER=${KAGGLE_USERNAME:?set KAGGLE_USERNAME}
cmd=${1:-}; slug=${2:-}
[ -n "$cmd" ] && [ -n "$slug" ] || { sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
ref=$USER/$slug

exists() {
    kaggle datasets list -m --csv -s "$slug" 2>/dev/null | cut -d, -f1 | grep -qx "$ref"
}

upload() {
    local stage=$1 title=$2
    printf '{"title": "%s", "id": "%s", "licenses": [{"name": "other"}]}\n' "$title" "$ref" > "$stage/dataset-metadata.json"
    if exists; then
        kaggle datasets version -p "$stage" -m "session $(stamp)" --quiet
    else
        kaggle datasets create -p "$stage" --quiet
    fi
    echo "pushed $ref ($(du -sh "$stage" | cut -f1)) at $(stamp)"
}

case "$cmd" in
    exists)
        if exists; then echo "$ref exists"; else echo "$ref does not exist"; exit 1; fi ;;

    push)
        dir=${3:?folder to push}; title=${4:-$slug}
        [ -d "$dir" ] || die "no folder $dir"
        stage=$SCRATCH/stage/$slug; rm -rf "$stage"; mkdir -p "$stage"
        # PUSH_EXCLUDE names top-level entries of DIR to leave out, which is
        # how the image folders stay out of the data archive.
        excludes=()
        for name in ${PUSH_EXCLUDE:-}; do excludes+=(--exclude="./$name"); done
        tar -C "$dir" "${excludes[@]}" -czf "$stage/$slug.tar.gz" .
        upload "$stage" "$title" ;;

    push_tar)
        tarfile=${3:?tar file to push}; title=${4:-$slug}
        [ -f "$tarfile" ] || die "no file $tarfile"
        stage=$SCRATCH/stage/$slug; rm -rf "$stage"; mkdir -p "$stage"
        ln "$tarfile" "$stage/$slug.tar" 2>/dev/null || cp "$tarfile" "$stage/$slug.tar"
        upload "$stage" "$title" ;;

    pull)
        dest=${3:?folder to restore into}; link=${4:-}
        src=$INPUT/$slug
        if [ -d "$src" ]; then
            echo "restoring $ref from the attached $src"
        elif exists; then
            src=$SCRATCH/pull/$slug; rm -rf "$src"; mkdir -p "$src"
            kaggle datasets download "$ref" -p "$src" --unzip --quiet
            echo "downloaded $ref"
        else
            echo "$ref does not exist yet, nothing to restore"
            exit 0
        fi
        mkdir -p "$dest"
        found=0
        for archive in "$src"/*.tar "$src"/*.tar.gz; do
            [ -f "$archive" ] || continue
            tar -C "$dest" -xf "$archive"
            echo "extracted $(basename "$archive") into $dest"
            found=1
        done
        if [ "$found" = 0 ]; then
            # Kaggle unpacked the archive on its side; take the tree as is.
            for entry in "$src"/*; do
                name=$(basename "$entry")
                [ "$name" = dataset-metadata.json ] && continue
                if [ "$link" = --link ]; then
                    rm -rf "${dest:?}/$name"; ln -s "$entry" "$dest/$name"
                else
                    cp -a "$entry" "$dest/"
                fi
            done
            echo "copied the unpacked tree of $ref into $dest"
        fi ;;

    *) die "unknown command $cmd" ;;
esac
