#!/usr/bin/env python3
"""Run one teacher job over a JSONL file.

usage: run.py --job sizefit_paraphrase --in datasets/processed/sizefit/train.jsonl \
              --out datasets/processed/sizefit/train_paraphrased.jsonl \
              --backend openai_compatible --model gpt-4o-mini [--limit 20] [--dry-run]

Output rows are appended as they are made, and a restart skips every input
row whose id is already in the output. Raw replies go into a sqlite cache
keyed by the whole request, so running again with the same prompt, model
and settings costs nothing, and a parser fix can be applied to replies that
were already paid for.
"""
import argparse
import collections
import hashlib
import json
import os
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from client import make_client
from jobs import JOBS, TEMPERATURE, Bad, row_id


class Cache:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("create table if not exists replies (key text primary key, backend text, model text, "
                        "job text, reply text, created real)")
        self.db.commit()

    def get(self, key):
        row = self.db.execute("select reply from replies where key = ?", (key,)).fetchone()
        return row[0] if row else None

    def put(self, key, backend, model, job, reply):
        self.db.execute("insert or replace into replies values (?, ?, ?, ?, ?, ?)",
                        (key, backend, model, job, reply, time.time()))
        self.db.commit()


def request_key(settings, job, images):
    """Hash of everything that decides the reply. Image bytes rather than paths,
    so moving the dataset does not throw the cache away."""
    h = hashlib.sha256()
    h.update(json.dumps({**settings, "json_mode": job.json_mode, "messages": job.messages},
                        sort_keys=True, ensure_ascii=False).encode("utf-8"))
    for path in images:
        with open(path, "rb") as f:
            h.update(f.read())
    return h.hexdigest()


def resolve_images(paths, image_root):
    if paths and image_root is None:
        raise SystemExit("this job sends images; pass --image-root, the folder the rows' image paths are relative to")
    out = []
    for path in paths:
        full = os.path.join(image_root, path)
        if not os.path.isfile(full):
            raise Bad("image not found", full)
        out.append(full)
    return out


def read_rows(path, limit):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
            if limit and len(rows) >= limit:
                break
    return rows


def ids_in_output(path):
    done = set()
    if not os.path.exists(path):
        return done
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                done.add(json.loads(line).get("meta", {}).get("teacher", {}).get("source_id"))
    return done


def failures_path(out):
    base = out[:-len(".jsonl")] if out.endswith(".jsonl") else out
    return base + ".failures.jsonl"


def show_prompt(n, rid, job, images):
    print(f"--- prompt {n} (row {rid}) ---")
    for m in job.messages:
        print(f"[{m['role']}] {m['content']}")
    if images:
        print("images: " + ", ".join(images))
    print(f"json_mode: {job.json_mode}")


def chunks(items, size):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True, choices=sorted(JOBS))
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--backend", required=True, choices=["openai_compatible", "anthropic", "fake"])
    ap.add_argument("--model", required=True)
    ap.add_argument("--limit", type=int, default=0, help="read only the first N input rows")
    ap.add_argument("--dry-run", action="store_true", help="show three prompts and the call count, send nothing")
    ap.add_argument("--image-root", help="folder that the rows' image paths are relative to")
    ap.add_argument("--cache", help="sqlite file for raw replies; default teacher_cache.sqlite next to --out")
    ap.add_argument("--ignore-cache", action="store_true", help="call the model even when a reply is cached")
    ap.add_argument("--temperature", type=float, help="default depends on the job, see jobs.TEMPERATURE")
    ap.add_argument("--max-tokens", type=int, default=1024)
    ap.add_argument("--max-retries", type=int, default=6)
    ap.add_argument("--workers", type=int, default=1, help="parallel calls in flight")
    ap.add_argument("--no-response-format", action="store_true",
                    help="openai_compatible only: do not send response_format for JSON jobs")
    ap.add_argument("--fake-fail-every", type=int, default=0, help="fake backend only: every n-th reply is garbage")
    args = ap.parse_args()

    build = JOBS[args.job]
    temperature = args.temperature if args.temperature is not None else TEMPERATURE[args.job]
    settings = {"backend": args.backend, "model": args.model, "job": args.job,
                "temperature": temperature, "max_tokens": args.max_tokens}
    cache_path = args.cache or os.path.join(os.path.dirname(os.path.abspath(args.out)), "teacher_cache.sqlite")

    rows = read_rows(args.inp, args.limit)
    done = ids_in_output(args.out)
    todo, seen = [], set()
    skipped = collections.Counter()
    for row in rows:
        rid = row_id(row)
        if rid in done:
            skipped["already in output"] += 1
        elif rid in seen:
            skipped["duplicate id in input"] += 1
        else:
            seen.add(rid)
            todo.append((rid, row))
    print(f"{len(rows):,} input rows, {skipped['already in output']:,} already in {args.out}, "
          f"{skipped['duplicate id in input']:,} duplicate ids, {len(todo):,} to do")

    if args.dry_run:
        cache = Cache(cache_path) if os.path.exists(cache_path) else None
        shown = calls = cached = 0
        chars = images_total = 0
        failed = collections.Counter()
        for rid, row in todo:
            try:
                job = build(row)
                images = resolve_images(job.images, args.image_root)
            except Bad as e:
                failed[e.reason] += 1
                continue
            if shown < 3:
                shown += 1
                show_prompt(shown, rid, job, images)
            if cache is not None and cache.get(request_key(settings, job, images)) is not None:
                cached += 1
            else:
                calls += 1
            chars += sum(len(m["content"]) for m in job.messages)
            images_total += len(images)
        n = calls + cached
        print(f"dry run: {calls:,} calls to make, {cached:,} already cached, "
              f"{sum(failed.values()):,} rows that cannot be built")
        for reason, count in failed.most_common():
            print(f"  {count:,} x {reason}")
        if n:
            print(f"average prompt {chars / n:,.0f} characters (about {chars / n / 4:,.0f} tokens) "
                  f"and {images_total / n:.1f} images per call")
        return

    client = make_client(args.backend, args.model, job=args.job, fail_every=args.fake_fail_every,
                         send_response_format=not args.no_response_format, temperature=temperature,
                         max_tokens=args.max_tokens, max_retries=args.max_retries)
    cache = Cache(cache_path)
    failed = collections.Counter()
    counts = collections.Counter()
    started = time.time()

    with open(args.out, "a", encoding="utf-8") as out, \
            open(failures_path(args.out), "w", encoding="utf-8") as failures, \
            ThreadPoolExecutor(max_workers=args.workers) as pool:

        def fail(rid, e, reply=None):
            failed[e.reason] += 1
            failures.write(json.dumps({"id": rid, "reason": e.reason, "detail": e.detail, "reply": reply},
                                      ensure_ascii=False) + "\n")
            failures.flush()

        # Rows go through in small batches: build, send the uncached ones in
        # parallel, then parse and write in input order. Everything that
        # touches sqlite or the output file stays on this thread.
        for batch in chunks(todo, max(1, args.workers) * 4):
            prepared = []
            for rid, row in batch:
                counts["processed"] += 1
                try:
                    job = build(row)
                    images = resolve_images(job.images, args.image_root)
                except Bad as e:
                    fail(rid, e)
                    continue
                key = request_key(settings, job, images)
                reply = None if args.ignore_cache else cache.get(key)
                future = None
                if reply is None:
                    future = pool.submit(client.complete, job.messages, images, job.json_mode)
                prepared.append((rid, job, key, reply, future))

            for rid, job, key, reply, future in prepared:
                if future is not None:
                    reply = future.result()
                    cache.put(key, args.backend, args.model, args.job, reply)
                    counts["calls"] += 1
                else:
                    counts["cached"] += 1
                try:
                    new_rows = job.parse(reply)
                except Bad as e:
                    fail(rid, e, reply)
                    continue
                for new in new_rows:
                    new.setdefault("meta", {})["teacher"] = {"backend": args.backend, "model": args.model,
                                                             "job": args.job, "source_id": rid, "request": key}
                    out.write(json.dumps(new, ensure_ascii=False) + "\n")
                    counts["written"] += 1
                out.flush()

            if counts["processed"] % 100 < len(batch):
                print(f"{counts['processed']:,} rows: {counts['written']:,} written, {sum(failed.values()):,} failed, "
                      f"{counts['calls']:,} calls, {counts['cached']:,} from cache")

    if not failed:
        os.remove(failures_path(args.out))
    minutes = (time.time() - started) / 60
    print(f"done in {minutes:.1f} min: {counts['processed']:,} rows processed, {counts['written']:,} rows written to "
          f"{args.out}, {counts['calls']:,} calls, {counts['cached']:,} from cache")
    if client.tokens_in or client.tokens_out:
        print(f"tokens used by the calls: {client.tokens_in:,} in, {client.tokens_out:,} out")
    if failed:
        print(f"{sum(failed.values()):,} failures, written to {failures_path(args.out)}:")
        for reason, count in failed.most_common():
            print(f"  {count:,} x {reason}")


if __name__ == "__main__":
    main()
