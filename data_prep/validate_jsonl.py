#!/usr/bin/env python3
"""Check training JSONL files against the schema in guideline section 2.

usage: validate_jsonl.py --root datasets/processed [--task-field] train.jsonl [val.jsonl ...]

Exits 1 if any record is bad, so it can sit in a shell script before training.
"""
import argparse
import json
import os
import sys

ROLES = {"system", "user", "assistant"}

# Task names must match what the conversion scripts write into the "task" key.
# The set is fixed in task_specs.md ("Common rules"); change it there first.
TASKS = {"vqa", "compat", "style", "advice", "sizefit"}


def check(record, root, want_task, check_files=True):
    problems = []
    messages = record.get("messages")
    if not isinstance(messages, list) or not messages:
        return ["messages missing or not a non-empty list"]

    tags = 0
    for i, turn in enumerate(messages):
        if not isinstance(turn, dict):
            problems.append(f"turn {i} is not an object")
            continue
        role = turn.get("role")
        content = turn.get("content")
        if role not in ROLES:
            problems.append(f"turn {i} has role {role!r}")
        if role == "system" and i != 0:
            problems.append(f"turn {i} is a system turn but not the first turn")
        if not isinstance(content, str) or not content.strip():
            problems.append(f"turn {i} has empty content")
            continue
        if role == "user":
            tags += content.count("<image>")
        elif "<image>" in content:
            problems.append(f"turn {i} ({role}) contains an <image> tag")

    last = messages[-1]
    if not isinstance(last, dict) or last.get("role") != "assistant":
        problems.append("last turn is not an assistant turn")

    # A text-only row simply has no images key. An explicit empty list is fine too.
    images = record.get("images", [])
    if not isinstance(images, list):
        problems.append("images is not a list")
        images = []
    if tags != len(images):
        problems.append(f"{tags} <image> tag(s) in user turns but {len(images)} image path(s)")

    for path in images:
        if not isinstance(path, str) or not path:
            problems.append("image path is not a non-empty string")
            continue
        if os.path.isabs(path):
            problems.append(f"absolute image path: {path}")
            continue
        full = os.path.realpath(os.path.join(root, path))
        # "../x.jpg" is relative but escapes the root, which breaks the moment
        # the dataset is copied to another machine.
        if os.path.commonpath([root, full]) != root:
            problems.append(f"image path escapes the dataset root: {path}")
        elif check_files and not os.path.isfile(full):
            problems.append(f"image not found under root: {path}")

    if want_task and "task" in record and record["task"] not in TASKS:
        problems.append(f"task {record['task']!r} is not one of {sorted(TASKS)}")

    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--root", required=True, help="dataset root that image paths are relative to")
    ap.add_argument("--task-field", action="store_true", help="also check the optional top-level task key")
    ap.add_argument("--show", type=int, default=10, help="how many errors to print")
    # Image zips arrive later than the annotation files, so the rows often
    # exist before the pixels do. This checks everything except file presence.
    ap.add_argument("--no-image-check", action="store_true", help="do not check that image files exist")
    args = ap.parse_args()

    root = os.path.realpath(args.root)
    good = bad = 0
    errors = []

    for path in args.paths:
        file_good = file_bad = 0
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                if not line.strip():
                    problems = ["blank line"]
                else:
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError as e:
                        problems = [f"invalid json: {e.msg} at column {e.colno}"]
                    else:
                        problems = check(record, root, args.task_field, not args.no_image_check) if isinstance(record, dict) else ["record is not an object"]
                if problems:
                    file_bad += 1
                    errors.extend(f"{path}:{n}: {p}" for p in problems)
                else:
                    file_good += 1
        print(f"{path}: {file_good:,} good, {file_bad:,} bad")
        good += file_good
        bad += file_bad

    if len(args.paths) > 1:
        print(f"total: {good:,} good, {bad:,} bad")
    for line in errors[: args.show]:
        print(line)
    if len(errors) > args.show:
        print(f"... and {len(errors) - args.show} more")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
