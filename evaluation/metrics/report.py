#!/usr/bin/env python3
"""Run every closed-form metric that matches the files given and print one table.

usage: report.py --run GOLD PRED [PRED2] [--run GOLD PRED ...]
                 [--json results.json] [--bootstrap N] [--details]

Each --run is a gold JSONL plus one prediction file, or two prediction files
for the same gold (base versus LoRA, say), in which case the difference gets
a paired bootstrap interval. The task is read from the gold records' "task"
field. The JSON holds every number the task scripts compute, so the thesis
tables can be built from it without rerunning anything.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common
import compat
import sizefit
import style
import vqa_closed

SCORERS = {"sizefit": sizefit, "vqa": vqa_closed, "compat": compat, "style": style}

# The numbers worth a column next to the main metric, per task.
HEADLINE = {
    "sizefit": [("exact size", "exact_size_accuracy"), ("abstain ok", "abstention_rate"),
                ("halluc.", "hallucination_rate"), ("unparsed", "unparsed_rate")],
    "vqa": [("closed", ("closed", "all_match")), ("closed any length", ("closed", "lenient")),
            ("closed too long", ("closed", "too_long")), ("yes/no F1", ("yes_no", "f1")),
            ("yes rate", ("yes_no", "yes_rate")), ("compar.", ("comparative", "accuracy"))],
    "compat": [("AUC from text", ("rating", "auc_text")), ("acc@3.5", ("rating", "accuracy_at_3.5")),
               ("unparsed", ("rating", "unparsed_rate")), ("from text", ("fitb", "accuracy_text")),
               ("unparsed", ("fitb", "unparsed_rate"))],
    "style": [("style F1", ("style", "macro_f1")), ("occasion acc", ("occasion", "accuracy")),
              ("occasion F1", ("occasion", "macro_f1"))],
}


def lookup(metrics, key):
    if isinstance(key, str):
        return metrics.get(key)
    node = metrics
    for part in key:
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def task_of(gold, path):
    tasks = {r.get("task") for r in gold}
    if len(tasks) != 1 or None in tasks:
        raise ValueError(f"{path}: every record needs the same task field, found {sorted(map(str, tasks))}")
    task = tasks.pop()
    if task not in SCORERS:
        raise ValueError(f"{path}: no closed-form metric for task {task!r}; the judge-based scoring is separate")
    return task


def fmt(value, name):
    if value is None:
        return "-"
    return common.num(value) if name == "auc" else common.pct(value)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", nargs="+", action="append", required=True, metavar="FILE",
                    help="GOLD PRED [PRED2]")
    ap.add_argument("--json", help="write all numbers here")
    ap.add_argument("--bootstrap", type=int, default=0, help="resamples for 95%% intervals on the main metric")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--details", action="store_true", help="also print each task's own tables")
    args = ap.parse_args()

    runs = []
    comparisons = []
    for files in args.run:
        if len(files) not in (2, 3):
            ap.error(f"--run takes a gold file and one or two prediction files, got {files}")
        gold_path, pred_paths = files[0], files[1:]
        gold = common.read_jsonl(gold_path)
        task = task_of(gold, gold_path)
        module = SCORERS[task]
        results = []
        for pred_path in pred_paths:
            preds, missing = common.load_predictions(gold, pred_path)
            result = module.score(gold, preds)
            result.update({"task": task, "gold": gold_path, "pred": pred_path, "n": len(gold),
                           "missing_predictions": missing})
            if args.bootstrap:
                result["main"]["ci"] = common.bootstrap(result["items"], module.main_metric, args.bootstrap, args.seed)
            if args.details:
                print(f"\n== {task}: {pred_path}")
                module.print_report(result)
            results.append(result)
            runs.append(result)
        if len(results) == 2:
            a, b = results
            comparison = {"task": task, "gold": gold_path, "a": a["pred"], "b": b["pred"],
                          "metric": a["main"]["name"], "diff": b["main"]["value"] - a["main"]["value"]}
            if args.bootstrap:
                comparison["ci"] = common.paired_bootstrap(a["items"], b["items"], module.main_metric,
                                                           args.bootstrap, args.seed)
            comparisons.append(comparison)

    if args.details:
        print()
    headers = ["task", "predictions", "n", "metric", "value", "95% CI", "also"]
    rows = []
    for r in runs:
        ci = r["main"].get("ci")
        also = ", ".join(f"{label} {fmt(lookup(r['metrics'], key), 'auc' if 'auc' in str(key) else '')}"
                         for label, key in HEADLINE[r["task"]]
                         if lookup(r["metrics"], key) is not None)
        rows.append([r["task"], os.path.basename(r["pred"]), r["n"], r["main"]["name"],
                     fmt(r["main"]["value"], r["main"]["name"]),
                     f"[{fmt(ci[0], r['main']['name'])}, {fmt(ci[1], r['main']['name'])}]" if ci else "-", also])
    for c in comparisons:
        ci = c.get("ci")
        rows.append([c["task"], f"{os.path.basename(c['b'])} - {os.path.basename(c['a'])}", "", c["metric"],
                     f"{c['diff']:+.3f}", f"[{ci[0]:+.3f}, {ci[1]:+.3f}]" if ci else "-", "paired"])
    common.print_table(headers, rows)

    if args.json:
        out = {"runs": [{k: v for k, v in r.items() if k != "items"} for r in runs], "comparisons": comparisons}
        if args.bootstrap:
            out["bootstrap"] = {"resamples": args.bootstrap, "seed": args.seed}
        common.write_json(args.json, out)


if __name__ == "__main__":
    main()
