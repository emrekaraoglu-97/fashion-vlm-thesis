#!/usr/bin/env python3
"""Score a run on the closed-form VQA rows (Fashionpedia labels).

usage: vqa_closed.py gold.jsonl predictions.jsonl [predictions_b.jsonl]
                     [--json out.json] [--bootstrap N] [--show-errors N] [--max-words 20]

Closed attribute questions are scored by normalised match against the label,
yes/no questions POPE style (accuracy, F1, yes rate), comparatives by which
of the two garments the answer names first. Breakdowns by meta.question_type
and meta.group.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common

ARTICLES = {"a", "an", "the"}
YES_NO_TYPES = {"yesno_pos", "yesno_neg"}
MAX_WORDS = 20


def normalise(text):
    """Lowercase, punctuation and brackets to spaces, articles dropped: "Peter pan (collar)." -> "peter pan collar"."""
    text = re.sub(r"[^\w\s]", " ", text.lower())
    return " ".join(w for w in text.split() if w not in ARTICLES)


def contains(haystack, needle):
    return re.search(r"(?<!\S)" + re.escape(needle) + r"(?!\S)", haystack) is not None


def split_joined(answer):
    # The converter joins several labels as "a, b and c".
    parts = answer.split(", ")
    if " and " in parts[-1]:
        last = parts.pop()
        parts.extend(last.split(" and ", 1))
    return parts


def variants(raw):
    """Accepted spellings of one raw attribute name.

    "velvet, velveteen, velour" accepts all three; "peter pan (collar)"
    accepts "peter pan collar" and "peter pan"; "mini (length)" accepts
    "mini length" and "mini".
    """
    out = set()
    for synonym in raw.split(", "):
        out.add(normalise(synonym))
        out.add(normalise(re.sub(r"\(.*?\)", " ", synonym)))
    out.discard("")
    return out


def gold_values(meta):
    """One set of accepted spellings per gold value of a closed question."""
    names = meta.get("attribute_names") or []
    answer = meta.get("answer", "")
    if not names:
        return [{normalise(answer)}]
    pretty = split_joined(answer) if len(names) > 1 else [answer]
    if len(pretty) != len(names):
        pretty = [None] * len(names)
    values = []
    for raw, nice in zip(names, pretty):
        v = variants(raw)
        if nice:
            v.add(normalise(nice))
        values.append(v)
    return values


def build_vocabulary(gold):
    """Every attribute spelling in the gold file, with the groups it belongs to.

    Used so that a prediction saying "above the knee length" is not credited
    for "knee length": a term that sits inside a longer term also found in
    the prediction is discarded.
    """
    vocab = {}
    for record in gold:
        meta = record.get("meta", {})
        group = meta.get("group")
        terms = set()
        for raw in meta.get("attribute_names") or []:
            terms |= variants(raw)
        if meta.get("distractor_name"):
            terms |= variants(meta["distractor_name"])
        if meta.get("question_type") == "closed" and meta.get("answer"):
            terms.add(normalise(meta["answer"]))
        for term in terms:
            vocab.setdefault(term, set()).add(group)
    return vocab


def terms_in(text, vocab):
    """Vocabulary terms present in the text, keeping only the longest at each spot."""
    found = {term for term in vocab if contains(text, term)}
    return {t for t in found if not any(t != other and contains(other, t) for other in found)}


def score_closed(meta, prediction, vocab, max_words):
    text = normalise(prediction)
    values = gold_values(meta)
    short = len(text.split()) <= max_words
    found = terms_in(text, vocab) if short else set()
    hits = []
    for accepted in values:
        exact = text in accepted
        hits.append(exact or bool(found & accepted))
    same_group = {t for t in found if meta.get("group") in vocab.get(t, set())}
    extra = same_group - set().union(*values)
    # The same match with no limit on the length of the answer. An answer
    # that buries the right term in a paragraph is not usable as an
    # attribute, so it stays wrong in the main number, but the gap between
    # the two shows how much of a low score is format and how much is not
    # knowing.
    anywhere = terms_in(text, vocab)
    lenient = all(text in accepted or bool(anywhere & accepted) for accepted in values)
    return {
        "any_match": any(hits),
        "all_match": all(hits),
        "lenient": lenient,
        "too_long": not short,
        "strict": all(hits) and not extra,
        "correct": all(hits),
        "parsed": sorted(found) or (text if text in set().union(*values) else None),
    }


def parse_yes_no(prediction):
    words = normalise(prediction).split()
    if not words:
        return None
    if words[0] in ("yes", "no"):
        return words[0]
    has_yes, has_no = "yes" in words, "no" in words
    if has_yes != has_no:
        return "yes" if has_yes else "no"
    return None


def score_yes_no(meta, prediction):
    parsed = parse_yes_no(prediction)
    return {"parsed": parsed, "correct": parsed == meta["answer"], "unparsed": parsed is None}


def first_category(prediction, categories):
    text = prediction.lower()
    positions = []
    for cat in categories:
        m = re.search(r"\b" + re.escape(cat.lower()) + r"(?:es|s)?\b", text)
        if m:
            positions.append((m.start(), cat))
    return min(positions)[1] if positions else None


def score_comparative(meta, prediction):
    picked = first_category(prediction, meta["categories"])
    return {"parsed": picked, "correct": picked == meta["answer"], "unparsed": picked is None}


def f1_block(items):
    """POPE style numbers for yes/no rows, with "yes" as the positive class."""
    n = len(items)
    if not n:
        return {"n": 0}
    tp = sum(i["parsed"] == "yes" and i["gold"] == "yes" for i in items)
    fp = sum(i["parsed"] == "yes" and i["gold"] == "no" for i in items)
    fn = sum(i["parsed"] != "yes" and i["gold"] == "yes" for i in items)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * precision * recall / (precision + recall) if precision and recall else (0.0 if tp + fp + fn else None)
    return {
        "n": n,
        "accuracy": common.mean(i["correct"] for i in items),
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "yes_rate": common.mean(i["parsed"] == "yes" for i in items),
        "unparsed": sum(i["unparsed"] for i in items),
    }


def main_metric(items):
    return common.mean(i["correct"] for i in items)


def score(gold, preds, max_words=None):
    if max_words is None:
        max_words = MAX_WORDS
    vocab = build_vocabulary(gold)
    items = []
    for record, prediction in zip(gold, preds):
        meta = record["meta"]
        kind = meta["question_type"]
        if kind == "closed":
            item = score_closed(meta, prediction, vocab, max_words)
        elif kind in YES_NO_TYPES:
            item = score_yes_no(meta, prediction)
        elif kind == "comparative":
            item = score_comparative(meta, prediction)
        else:
            raise ValueError(f"no closed-form scoring for question_type {kind!r}")
        item.update({"type": kind, "group": meta.get("group"), "gold": meta.get("answer")})
        items.append(item)

    closed = [i for i in items if i["type"] == "closed"]
    yes_no = [i for i in items if i["type"] in YES_NO_TYPES]
    comparative = [i for i in items if i["type"] == "comparative"]
    metrics = {
        "n": len(items),
        "accuracy": common.mean(i["correct"] for i in items),
        "closed": {
            "n": len(closed),
            "any_match": common.mean(i["any_match"] for i in closed),
            "all_match": common.mean(i["all_match"] for i in closed),
            "strict": common.mean(i["strict"] for i in closed),
            "lenient": common.mean(i["lenient"] for i in closed),
            "too_long": common.mean(i["too_long"] for i in closed),
        },
        "yes_no": f1_block(yes_no),
        "comparative": {
            "n": len(comparative),
            "accuracy": common.mean(i["correct"] for i in comparative),
            "unparsed": sum(i["unparsed"] for i in comparative),
        },
        "by_question_type": {},
        "by_group": {},
    }
    for kind in sorted({i["type"] for i in items}):
        rows = [i for i in items if i["type"] == kind]
        metrics["by_question_type"][kind] = {"n": len(rows), "accuracy": common.mean(i["correct"] for i in rows)}
    for group in sorted({i["group"] for i in items}, key=str):
        rows = [i for i in items if i["group"] == group]
        entry = {"n": len(rows), "accuracy": common.mean(i["correct"] for i in rows)}
        yn = [i for i in rows if i["type"] in YES_NO_TYPES]
        if yn:
            entry["yes_no"] = f1_block(yn)
        metrics["by_group"][str(group)] = entry
    return {"metrics": metrics, "items": items, "main": {"name": "accuracy", "value": metrics["accuracy"]}}


def print_report(result):
    m = result["metrics"]
    rows = []
    for kind, s in m["by_question_type"].items():
        rows.append([kind, s["n"], common.pct(s["accuracy"])])
    rows.append(["all", m["n"], common.pct(m["accuracy"])])
    common.print_table(["question type", "n", "accuracy"], rows)
    c = m["closed"]
    if c["n"]:
        print(f"closed: any-match {common.pct(c['any_match'])}, all-match {common.pct(c['all_match'])}, "
              f"strict (all and nothing else from the group) {common.pct(c['strict'])}")
    y = m["yes_no"]
    if y["n"]:
        print(f"yes/no: accuracy {common.pct(y['accuracy'])}, precision {common.pct(y['precision'])}, "
              f"recall {common.pct(y['recall'])}, F1 {common.pct(y['f1'])}, yes rate {common.pct(y['yes_rate'])}, "
              f"unparsed {y['unparsed']}")
    if m["comparative"]["n"]:
        print(f"comparative: accuracy {common.pct(m['comparative']['accuracy'])}, unparsed {m['comparative']['unparsed']}")
    print()
    rows = []
    for group, s in m["by_group"].items():
        yn = s.get("yes_no")
        rows.append([group, s["n"], common.pct(s["accuracy"]),
                     common.pct(yn["f1"]) if yn else "-", common.pct(yn["yes_rate"]) if yn else "-"])
    common.print_table(["group", "n", "accuracy", "yes/no F1", "yes rate"], rows)


def show_errors(result, gold, preds, limit):
    shown = 0
    for i, (item, record, pred) in enumerate(zip(result["items"], gold, preds)):
        if item["correct"]:
            continue
        print(f"\n[{i}] {item['type']} {item['group']} gold={item['gold']!r} parsed={item.get('parsed')!r}")
        print("  Q: " + common.user_turn(record).replace("<image>", "").strip()[:150])
        print("  A: " + pred[:200].replace("\n", " "))
        shown += 1
        if shown >= limit:
            break


def main():
    ap = argparse.ArgumentParser()
    common.add_common_args(ap)
    ap.add_argument("--max-words", type=int, default=MAX_WORDS,
                    help="longer closed answers only count when they equal the label exactly")
    args = ap.parse_args()
    module = sys.modules[__name__]
    module.MAX_WORDS = args.max_words
    common.run(module, args)


if __name__ == "__main__":
    main()
