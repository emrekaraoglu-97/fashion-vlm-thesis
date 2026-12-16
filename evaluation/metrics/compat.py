#!/usr/bin/env python3
"""Score a run on the outfit compatibility rows (Polyvore Outfits).

usage: compat.py gold.jsonl predictions.jsonl [predictions_b.jsonl]
                 [--second gold_other_order.jsonl predictions_other_order.jsonl]
                 [--json out.json] [--bootstrap N] [--show-errors N]

Rating rows (meta.variant "rating") get AUC against meta.label, accuracy at
a 3.5 threshold and the rating distribution per label. Fill-in-the-blank
rows get letter accuracy.

When the prediction lines carry option_probs (predict.py writes the
probabilities of the tokens 1 to 5, or of the candidate letters, at the
first answer position), the score of a rating row is the expected rating
under those probabilities and the pick of a fill-in-the-blank row is the
most probable letter. An untuned model rates nearly every outfit 4, and
AUC over a score with that many ties says little; the expected rating has
none. The numbers read from the answer text are reported next to these, as
auc_text and accuracy_text, together with how many answers could not be
read. With
--second, a run on the same questions with the candidates in another order
gives the position sensitivity: how often the model picks the same item.
"""
import argparse
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common

THRESHOLD = 3.5
UNPARSED_RATING = 3  # an answer with no rating counts as a coin flip, not as a free pass

# A rating is 1 to 5, a half step allowed ("4.5"). The digit may end a
# sentence ("Rating: 5.") but a bare digit is not taken out of "Item 1",
# "1 to 5" or the fraction of another number.
NUMBER = r"([1-5](?:\.\d)?)(?!\d)"
RATING_AT_START = re.compile(r"^\W*" + NUMBER)
RATING_OUT_OF = re.compile(r"\b" + NUMBER + r"\s*(?:/|out of)\s*5\b")
RATING_AFTER_CUE = re.compile(r"(?:rat(?:e|ing|ed)|score|give (?:it|this|them|these))\D{0,20}?\b" + NUMBER, re.I)
RATING_BARE = re.compile(r"(?<![Ii]tem )(?<!to )(?<![\d./])\b" + NUMBER + r"(?!\s*to\s*5)")

# A letter on its own at the start ("B", "C.", "(D)") is the answer. "A"
# followed by a word is usually the article, so it only counts when no cue
# ("option C", "so D.") turns up later in the text.
LETTER_AT_START = re.compile(r"^\W*([A-D])(?=[.,:;)!]|$)|^\W*([B-D])(?=\s)")
LETTER_AFTER_CUE = re.compile(r"(?:option|candidate|answer|choice|letter|pick|choose|select|is|go with)\s*[:\-]?\s*\(?([A-D])(?![A-Za-z])", re.I)
LETTER_BARE = re.compile(r"\b([A-D])(?=[.,:;)!]|$)")
LETTER_A_THEN_WORD = re.compile(r"^\W*(A)(?=\s)")


def parse_rating(text):
    text = text.strip()
    for pattern in (RATING_AT_START, RATING_OUT_OF, RATING_AFTER_CUE, RATING_BARE):
        m = pattern.search(text)
        if m:
            return float(m.group(1))
    return None


def parse_letter(text, letters="ABCD"):
    text = text.strip()
    if len(text) == 1 and text.upper() in letters:
        return text.upper()
    for pattern in (LETTER_AT_START, LETTER_AFTER_CUE, LETTER_BARE, LETTER_A_THEN_WORD):
        m = pattern.search(text)
        if m:
            letter = next(g for g in m.groups() if g).upper()
            if letter in letters:
                return letter
    return None


def average_ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        # Tied scores share the mean of the ranks they would have taken.
        rank = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = rank
        i = j + 1
    return ranks


def auc(labels, scores):
    """Mann-Whitney AUC: P(score of a positive > score of a negative), ties at half."""
    n_pos = sum(labels)
    n_neg = len(labels) - n_pos
    if not n_pos or not n_neg:
        return None
    ranks = average_ranks(scores)
    pos_rank_sum = sum(r for r, l in zip(ranks, labels) if l == 1)
    return (pos_rank_sum - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)


def rating_items(items):
    return [i for i in items if i["variant"] == "rating"]


def fitb_items(items):
    return [i for i in items if i["variant"] == "fitb"]


def main_metric(items):
    ratings = rating_items(items)
    if ratings:
        return auc([i["label"] for i in ratings], [i["score"] for i in ratings])
    return common.mean(i["correct"] for i in fitb_items(items))


def score_row(record, prediction):
    meta = record["meta"]
    probs = getattr(prediction, "extra", {}).get("option_probs")
    if meta["variant"] == "rating":
        rating = parse_rating(prediction)
        text_score = rating if rating is not None else UNPARSED_RATING
        score = sum(int(k) * p for k, p in probs.items()) if probs else text_score
        return {"variant": "rating", "label": meta["label"], "rating": rating, "score": score,
                "text_score": text_score, "from_probs": bool(probs),
                "correct": (score > THRESHOLD) == (meta["label"] == 1), "unparsed": rating is None}
    letters = "".join(c["letter"] for c in meta["candidates"])
    text_letter = parse_letter(prediction, letters)
    letter = max(probs, key=probs.get) if probs else text_letter
    chosen = next((c["item_id"] for c in meta["candidates"] if c["letter"] == letter), None)
    return {"variant": "fitb", "index": meta.get("index"), "gold": meta["answer_letter"], "letter": letter,
            "item": chosen, "correct": letter == meta["answer_letter"], "from_probs": bool(probs),
            "text_correct": text_letter == meta["answer_letter"], "unparsed": text_letter is None}


def score(gold, preds):
    items = [score_row(r, p) for r, p in zip(gold, preds)]
    ratings = rating_items(items)
    fitb = fitb_items(items)
    metrics = {"n": len(items)}
    if ratings:
        distribution = {}
        for label in (0, 1):
            # Half ratings go to the next integer up for the table only; AUC uses them as given.
            counts = Counter(str(int(i["rating"] + 0.5)) if i["rating"] else "unparsed" for i in ratings if i["label"] == label)
            distribution[str(label)] = {k: counts.get(k, 0) for k in ["1", "2", "3", "4", "5", "unparsed"]}
        metrics["rating"] = {
            "n": len(ratings),
            "auc": auc([i["label"] for i in ratings], [i["score"] for i in ratings]),
            "auc_text": auc([i["label"] for i in ratings], [i["text_score"] for i in ratings]),
            "scored_from_probabilities": common.mean(i["from_probs"] for i in ratings),
            "accuracy_at_3.5": common.mean(i["correct"] for i in ratings),
            "unparsed": sum(i["unparsed"] for i in ratings),
            "unparsed_rate": common.mean(i["unparsed"] for i in ratings),
            "distribution_by_label": distribution,
        }
    if fitb:
        metrics["fitb"] = {
            "n": len(fitb),
            "accuracy": common.mean(i["correct"] for i in fitb),
            "accuracy_text": common.mean(i["text_correct"] for i in fitb),
            "scored_from_probabilities": common.mean(i["from_probs"] for i in fitb),
            "unparsed": sum(i["unparsed"] for i in fitb),
            "unparsed_rate": common.mean(i["unparsed"] for i in fitb),
            "letter_distribution": dict(Counter(i["letter"] or "unparsed" for i in fitb)),
        }
    name = "auc" if ratings else "fitb_accuracy"
    return {"metrics": metrics, "items": items, "main": {"name": name, "value": main_metric(items)}}


def position_sensitivity(items_a, items_b):
    """How often two runs with different candidate orders pick the same item."""
    by_index = {i["index"]: i for i in fitb_items(items_b)}
    pairs = [(a, by_index[a["index"]]) for a in fitb_items(items_a) if a["index"] in by_index]
    if not pairs:
        raise ValueError("no fill-in-the-blank rows with matching meta.index in the two files")
    return {
        "n_pairs": len(pairs),
        "same_item": common.mean(a["item"] is not None and a["item"] == b["item"] for a, b in pairs),
        "same_letter": common.mean(a["letter"] is not None and a["letter"] == b["letter"] for a, b in pairs),
        "correct_in_both": common.mean(a["correct"] and b["correct"] for a, b in pairs),
        "correct_in_one": common.mean(a["correct"] != b["correct"] for a, b in pairs),
    }


def print_report(result):
    m = result["metrics"]
    if "rating" in m:
        r = m["rating"]
        print(f"rating rows: {r['n']}, AUC {common.num(r['auc'])}"
              + (" from option probabilities" if r["scored_from_probabilities"] else "")
              + f", AUC from the answer text {common.num(r['auc_text'])}, "
              f"accuracy at 3.5 {common.pct(r['accuracy_at_3.5'])}, "
              f"unparsed {r['unparsed']} (scored as {UNPARSED_RATING})")
        rows = [[f"label {label}"] + [d[k] for k in ["1", "2", "3", "4", "5", "unparsed"]]
                for label, d in r["distribution_by_label"].items()]
        common.print_table(["rating", "1", "2", "3", "4", "5", "unparsed"], rows)
    if "fitb" in m:
        f = m["fitb"]
        print(f"fill-in-the-blank rows: {f['n']}, accuracy {common.pct(f['accuracy'])}, "
              f"from the answer text {common.pct(f['accuracy_text'])}, unparsed {f['unparsed']}, "
              "letters picked: " + ", ".join(f"{k} {v}" for k, v in sorted(f["letter_distribution"].items())))
    if "position" in m:
        p = m["position"]
        print(f"position sensitivity over {p['n_pairs']} questions: same item {common.pct(p['same_item'])}, "
              f"same letter {common.pct(p['same_letter'])}, correct in both {common.pct(p['correct_in_both'])}, "
              f"correct in one only {common.pct(p['correct_in_one'])}")


def show_errors(result, gold, preds, limit):
    shown = 0
    for i, (item, record, pred) in enumerate(zip(result["items"], gold, preds)):
        if item["correct"]:
            continue
        if item["variant"] == "rating":
            print(f"\n[{i}] rating label={item['label']} parsed={item['rating']}")
        else:
            print(f"\n[{i}] fitb gold={item['gold']} parsed={item['letter']}")
        print("  " + pred[:200].replace("\n", " "))
        shown += 1
        if shown >= limit:
            break


def main():
    ap = argparse.ArgumentParser()
    common.add_common_args(ap)
    ap.add_argument("--second", nargs=2, metavar=("GOLD", "PRED"),
                    help="the same questions with the candidates in another order")
    args = ap.parse_args()
    json_path = args.json
    if args.second:
        # The JSON is written after the position numbers are in, not by run().
        args.json = None
    results = common.run(sys.modules[__name__], args)
    if args.second:
        gold_b = common.read_jsonl(args.second[0])
        preds_b, _ = common.load_predictions(gold_b, args.second[1])
        other = score(gold_b, preds_b)
        sensitivity = position_sensitivity(results[0]["items"], other["items"])
        results[0]["metrics"]["position"] = sensitivity
        print()
        print_report({"metrics": {"position": sensitivity}})
        if json_path:
            common.write_json(json_path, {"runs": [{k: v for k, v in r.items() if k != "items"} for r in results]})


if __name__ == "__main__":
    main()
