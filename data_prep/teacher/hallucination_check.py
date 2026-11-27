#!/usr/bin/env python3
"""Second-model check on generated image rows.

usage: hallucination_check.py --root datasets/processed --sample 300 --seed 0
           --backend openai_compatible --model llama3.2-vision --out flags.jsonl FILES...

A model from a different family than the teacher reads the image, the labels
the teacher was given, and the text the teacher wrote, and answers two
questions: does the text assert anything not visible, and does it contradict
a label. Flagged rows go to the human review queue, not straight to the bin,
because the checking model is wrong sometimes too.
"""
import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from client import make_client  # noqa: E402

SYSTEM = ("You check fashion training data. You see a garment photo, the labels a "
          "person gave it, and a text another model wrote about it. Answer in JSON "
          "with two fields: unsupported (true if the text asserts something not "
          "visible in the photo and not in the labels) and contradiction (true if "
          "the text contradicts a label). Add a one-sentence reason.")


def generated_text(row):
    turns = [m["content"] for m in row["messages"] if m["role"] == "assistant"]
    return "\n".join(turns)


def labels_of(row):
    meta = row.get("meta", {})
    for key in ("attribute_names", "attributes", "labels", "titles", "style", "occasion"):
        if key in meta:
            return json.dumps(meta[key], ensure_ascii=False)
    return "none given"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--root", required=True)
    ap.add_argument("--sample", type=int, default=300)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--backend", default="openai_compatible")
    ap.add_argument("--model", required=True)
    ap.add_argument("--cache", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    rows = []
    for path in args.files:
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f):
                row = json.loads(line)
                if row.get("images"):
                    rows.append((path, i, row))
    rng = random.Random(args.seed)
    rng.shuffle(rows)
    rows = rows[: args.sample]

    done = set()
    if os.path.exists(args.out):
        with open(args.out, encoding="utf-8") as f:
            done = {(json.loads(l)["file"], json.loads(l)["line"]) for l in f}

    client = make_client(args.backend, args.model, job="hallucination_check")
    flagged = 0
    with open(args.out, "a", encoding="utf-8") as out:
        for path, i, row in rows:
            if (path, i) in done:
                continue
            images = [os.path.join(args.root, p) for p in row["images"]]
            user = ("<image>" * len(images) + f"\nLabels: {labels_of(row)}\n"
                    f"Generated text: {generated_text(row)}\nAnswer in JSON.")
            messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
            reply = client.complete(messages, images=images, json_mode=True)
            try:
                verdict = json.loads(reply.strip().strip("`").removeprefix("json"))
            except json.JSONDecodeError:
                verdict = {"unsupported": None, "contradiction": None, "reason": "unparsable: " + reply[:200]}
            hit = bool(verdict.get("unsupported")) or bool(verdict.get("contradiction"))
            flagged += hit
            out.write(json.dumps({"file": path, "line": i, "flagged": hit, "verdict": verdict}, ensure_ascii=False) + "\n")
            out.flush()
    print(f"checked {len(rows)} rows, {flagged} flagged, written to {args.out}")


if __name__ == "__main__":
    main()
