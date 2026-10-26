#!/usr/bin/env python3
"""Score a run on the style and occasion classification task.

usage: style.py gold.jsonl predictions.jsonl [predictions_b.jsonl]
                [--json out.json] [--bootstrap N] [--show-errors N]

The answer is shaped "Style: X. Occasion: Y. <one sentence>" and X and Y
come from the fixed lists in task_specs.md section 3. Gold labels are read
from meta.style and meta.occasion when the record has them, otherwise from
the assistant turn with the same parser. Accuracy and macro-F1 per field,
and a confusion matrix for each.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common

# The lists in task_specs.md section 3 as revised on 26 October 2026. They
# have to match that file; a label the teacher wrote under an older list
# (workwear/utility, sport/active, outdoor/cold weather) is off-list here
# and comes out as unparsed rather than being quietly mapped.
STYLES = ["minimalist", "classic", "streetwear", "bohemian", "sporty/athleisure", "romantic/feminine",
          "edgy/grunge", "preppy", "glamorous/evening", "vintage/retro"]
OCCASIONS = ["office/business", "smart casual", "everyday casual", "evening/party",
             "formal event/wedding guest", "outdoor/active", "beach/holiday"]
FIELDS = {"style": STYLES, "occasion": OCCASIONS}

# A few spellings a model is likely to use for a list entry.
ALIASES = {
    "athleisure": "sporty/athleisure", "sporty": "sporty/athleisure", "sportswear": "sporty/athleisure",
    "romantic": "romantic/feminine", "feminine": "romantic/feminine",
    "edgy": "edgy/grunge", "grunge": "edgy/grunge",
    "glamorous": "glamorous/evening", "glam": "glamorous/evening", "evening wear": "glamorous/evening",
    "vintage": "vintage/retro", "retro": "vintage/retro",
    "boho": "bohemian", "minimal": "minimalist", "street": "streetwear", "street style": "streetwear",
    "office": "office/business", "business": "office/business", "work": "office/business",
    "business casual": "smart casual",
    "casual": "everyday casual", "everyday": "everyday casual",
    "party": "evening/party", "evening": "evening/party", "night out": "evening/party",
    "formal": "formal event/wedding guest", "formal event": "formal event/wedding guest",
    "wedding": "formal event/wedding guest", "wedding guest": "formal event/wedding guest",
    "outdoor": "outdoor/active", "active": "outdoor/active", "sport": "outdoor/active", "sports": "outdoor/active",
    "gym": "outdoor/active", "hiking": "outdoor/active",
    "beach": "beach/holiday", "holiday": "beach/holiday", "vacation": "beach/holiday", "resort": "beach/holiday",
}


def clean(text):
    text = text.lower().strip()
    text = re.sub(r"\s*/\s*", "/", text)
    text = re.sub(r"[*_\"'`]", "", text)
    return re.sub(r"\s+", " ", text).strip(" .,;:!")


def match_label(value, labels):
    """The list entry a field value means, or None. Exact first, then one half of a slashed label, then an alias."""
    value = clean(value)
    if value in labels:
        return value
    # "athleisure", "retro/vintage": each slash part of the value against
    # each slash part of a label, then the alias table.
    for part in value.split("/"):
        for label in labels:
            if part in label.split("/"):
                return label
        if part in ALIASES and ALIASES[part] in labels:
            return ALIASES[part]
    # "sporty / athleisure look" or "a classic style": the label inside a longer value.
    candidates = []
    for label in labels:
        for form in [label] + label.split("/") + [k for k, v in ALIASES.items() if v == label]:
            m = re.search(r"(?<!\S)" + re.escape(form) + r"(?!\S)", value)
            if m:
                candidates.append((m.start(), -len(form), label))
    return min(candidates)[2] if candidates else None


def parse_field(text, field):
    labels = FIELDS[field]
    m = re.search(field + r"\s*[:\-]\s*([^.\n;]+)", text, re.I)
    if m:
        label = match_label(m.group(1), labels)
        if label is not None:
            return label, "field"
    # No "Style:" field, so take the first list entry named anywhere in the text.
    label = match_label(text, labels)
    return label, ("free" if label is not None else None)


def gold_label(record, field):
    meta = record.get("meta", {})
    if meta.get(field):
        label = match_label(meta[field], FIELDS[field])
        if label is None:
            raise ValueError(f"meta.{field} {meta[field]!r} is not in the label list")
        return label
    label, _ = parse_field(common.gold_answer(record), field)
    if label is None:
        raise ValueError(f"no {field} label in meta or in the assistant turn: {common.gold_answer(record)[:80]!r}")
    return label


def macro_f1(pairs, labels):
    """Mean F1 over the labels that occur in gold or prediction; absent labels are left out rather than counted as 0."""
    scores = []
    for label in labels:
        tp = sum(g == label and p == label for g, p in pairs)
        fp = sum(g != label and p == label for g, p in pairs)
        fn = sum(g == label and p != label for g, p in pairs)
        if tp + fp + fn == 0:
            continue
        scores.append(2 * tp / (2 * tp + fp + fn))
    return common.mean(scores)


def confusion(pairs, labels):
    columns = labels + ["none"]
    matrix = {g: {p: 0 for p in columns} for g in labels}
    for g, p in pairs:
        matrix[g][p if p in labels else "none"] += 1
    return matrix


def main_metric(items):
    return common.mean(i["style_correct"] for i in items)


def score(gold, preds):
    items = []
    for record, prediction in zip(gold, preds):
        item = {}
        for field in FIELDS:
            g = gold_label(record, field)
            p, how = parse_field(prediction, field)
            item[f"{field}_gold"] = g
            item[f"{field}_pred"] = p
            item[f"{field}_how"] = how
            item[f"{field}_correct"] = p == g
        item["correct"] = item["style_correct"] and item["occasion_correct"]
        items.append(item)

    metrics = {"n": len(items), "both_correct": common.mean(i["correct"] for i in items)}
    for field, labels in FIELDS.items():
        pairs = [(i[f"{field}_gold"], i[f"{field}_pred"]) for i in items]
        metrics[field] = {
            "accuracy": common.mean(g == p for g, p in pairs),
            "macro_f1": macro_f1(pairs, labels),
            "unparsed": sum(p is None for g, p in pairs),
            "found_without_field": sum(i[f"{field}_how"] == "free" for i in items),
            "confusion": confusion(pairs, labels),
        }
    return {"metrics": metrics, "items": items, "main": {"name": "style_accuracy", "value": metrics["style"]["accuracy"]}}


def print_confusion(matrix, labels):
    # Numbered columns keep a 10 by 11 matrix readable in a terminal.
    columns = labels + ["none"]
    headers = ["gold \\ predicted"] + [str(k + 1) for k in range(len(labels))] + ["none"]
    rows = [[f"{k + 1} {g}"] + [matrix[g][p] for p in columns] for k, g in enumerate(labels)]
    common.print_table(headers, rows)


def print_report(result):
    m = result["metrics"]
    rows = [[field, common.pct(m[field]["accuracy"]), common.pct(m[field]["macro_f1"]),
             m[field]["unparsed"], m[field]["found_without_field"]] for field in FIELDS]
    common.print_table(["field", "accuracy", "macro-F1", "unparsed", "no field tag"], rows)
    print(f"both fields correct: {common.pct(m['both_correct'])}")
    for field, labels in FIELDS.items():
        print(f"\n{field} confusion matrix")
        print_confusion(m[field]["confusion"], labels)


def show_errors(result, gold, preds, limit):
    shown = 0
    for i, (item, record, pred) in enumerate(zip(result["items"], gold, preds)):
        if item["correct"]:
            continue
        print(f"\n[{i}] style {item['style_gold']} -> {item['style_pred']}, occasion {item['occasion_gold']} -> {item['occasion_pred']}")
        print("  " + pred[:200].replace("\n", " "))
        shown += 1
        if shown >= limit:
            break


def main():
    ap = argparse.ArgumentParser()
    common.add_common_args(ap)
    args = ap.parse_args()
    common.run(sys.modules[__name__], args)


if __name__ == "__main__":
    main()
