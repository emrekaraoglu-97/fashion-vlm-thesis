#!/usr/bin/env python3
"""Build fake prediction files with known flaws and check the metrics report them.

usage: fake_predictions.py [--keep DIR] [--sizefit-gold datasets/processed/sizefit/test.jsonl]

For each task a copy of the gold answers has to score 100 percent, and a
version degraded in a known way has to come out at exactly the numbers the
degradation implies. Prediction files go to a temporary folder unless --keep
names one. Any mismatch raises, so a clean run ends with "all checks passed".
"""
import argparse
import json
import os
import random
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common
import compat
import sizefit
import style
import vqa_closed

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SIZEFIT_GOLD = os.path.join(REPO, "datasets", "processed", "sizefit", "test.jsonl")
VQA_FIXTURE = os.path.join(REPO, "data_prep", "fashionpedia", "fixture", "out")
POLYVORE_FIXTURE = os.path.join(REPO, "data_prep", "polyvore", "fixture", "expected")


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return path


def predictions(path, texts, task, with_ids=False):
    rows = [{"prediction": t, "task": task} for t in texts]
    if with_ids:
        for i, row in enumerate(rows):
            row["id"] = i
    return write_jsonl(path, rows)


def close(a, b):
    return a is not None and b is not None and abs(a - b) < 1e-9


def check(name, got, want):
    if not close(got, want):
        raise AssertionError(f"{name}: got {got!r}, wanted {want!r}")
    print(f"ok  {name} = {got:.4f}")


def check_sizefit(out, gold_path):
    gold = common.read_jsonl(gold_path)
    answers = [common.gold_answer(r) for r in gold]
    n = len(gold)

    copy = predictions(os.path.join(out, "sizefit_copy.jsonl"), answers, "sizefit")
    preds, _ = common.load_predictions(gold, copy)
    m = sizefit.score(gold, preds)["metrics"]
    check("sizefit copy: row accuracy", m["row_accuracy"], 1.0)
    check("sizefit copy: exact size accuracy", m["exact_size_accuracy"], 1.0)
    check("sizefit copy: abstention on need_more_info", m["abstention_rate"], 1.0)
    check("sizefit copy: false abstention", m["false_abstention_rate"], 0.0)
    check("sizefit copy: decline on out_of_range", m["decline_rate"], 1.0)
    check("sizefit copy: hallucination", m["hallucination_rate"], 0.0)
    check("sizefit copy: unparsed", m["unparsed_rate"], 0.0)

    # Shift 20 percent of the rows that have a size by one step (up where the
    # chart allows, else down) and add an invented number to 10 percent of
    # all rows. Both sets are chosen with a fixed seed so the run repeats.
    rng = random.Random(1)
    size_rows = [i for i, r in enumerate(gold) if r["meta"]["reason_code"] in sizefit.SIZE_CODES]
    shifted = set(rng.sample(size_rows, round(0.2 * len(size_rows))))
    invented = set(rng.sample(range(n), round(0.1 * n)))
    degraded = list(answers)
    ups = downs = 0
    for i in shifted:
        record = gold[i]
        chart = sizefit.parse_chart(common.user_turn(record))
        gold_index = chart["labels"].index(sizefit.normalise_label(record["meta"]["correct_size"]))
        new_index = gold_index + 1 if gold_index + 1 < len(chart["labels"]) else gold_index - 1
        ups += new_index > gold_index
        downs += new_index < gold_index
        text = degraded[i]
        # Replace the first mention of the gold size, which is the lead sentence.
        for start, end, system, label in sizefit.mentions(text, chart):
            if sizefit.row_index(chart, system, label) == gold_index:
                new_label = chart["labels"][new_index]
                degraded[i] = text[:start] + (f"{system} {new_label}" if system else new_label) + text[end:]
                break
        else:
            raise AssertionError(f"row {i}: could not find the gold size in {text!r}")
    for i in invented:
        used = sizefit.tokens(common.user_turn(gold[i]), sizefit.parse_chart(common.user_turn(gold[i])))
        number = next(x for x in ("777", "888", "999") if x not in used)
        degraded[i] += f" Most customers your size are around {number} cm tall."
    path = predictions(os.path.join(out, "sizefit_degraded.jsonl"), degraded, "sizefit", with_ids=True)
    preds, _ = common.load_predictions(gold, path)
    m = sizefit.score(gold, preds)["metrics"]
    check("sizefit degraded: exact size accuracy", m["exact_size_accuracy"], 1 - len(shifted) / len(size_rows))
    check("sizefit degraded: off by one", m["off_by_one_rate"], len(shifted) / len(size_rows))
    check("sizefit degraded: too large", m["too_large_rate"], ups / len(size_rows))
    check("sizefit degraded: too small", m["too_small_rate"], downs / len(size_rows))
    check("sizefit degraded: off by more", m["off_by_more_rate"], 0.0)
    check("sizefit degraded: row accuracy", m["row_accuracy"], 1 - len(shifted) / n)
    check("sizefit degraded: hallucination", m["hallucination_rate"], len(invented) / n)
    check("sizefit degraded: abstention on need_more_info", m["abstention_rate"], 1.0)
    check("sizefit degraded: decline on out_of_range", m["decline_rate"], 1.0)
    print(f"    ({len(shifted)} of {len(size_rows)} size rows shifted, {ups} up and {downs} down; "
          f"{len(invented)} of {n} rows given an invented number)")


def vqa_record(question, answer, meta):
    return {"messages": [{"role": "user", "content": "<image>" + question}, {"role": "assistant", "content": answer}],
            "images": ["x.jpg"], "task": "vqa", "source": "fashionpedia", "meta": meta}


def check_vqa(out):
    gold = common.read_jsonl(os.path.join(VQA_FIXTURE, "train.jsonl")) + common.read_jsonl(os.path.join(VQA_FIXTURE, "val.jsonl"))
    gold_path = write_jsonl(os.path.join(out, "vqa_gold.jsonl"), gold)
    answers = [common.gold_answer(r) for r in gold]
    copy = predictions(os.path.join(out, "vqa_copy.jsonl"), answers, "vqa")
    preds, _ = common.load_predictions(gold, copy)
    m = vqa_closed.score(gold, preds)["metrics"]
    check("vqa copy: accuracy", m["accuracy"], 1.0)
    check("vqa copy: closed strict", m["closed"]["strict"], 1.0)
    check("vqa copy: yes/no F1", m["yes_no"]["f1"], 1.0)
    # The fixture lost its comparative row when the converter started asking
    # comparatives only for category pairs that go both ways; the real test
    # files have them, so the check is skipped when the fixture has none.
    has_comparative = any(r["meta"]["question_type"] == "comparative" for r in gold)
    if has_comparative:
        check("vqa copy: comparative", m["comparative"]["accuracy"], 1.0)

    # Every negative yes/no answered "yes", three closed answers given up on,
    # the comparative answered with the other garment.
    degraded = list(answers)
    types = [r["meta"]["question_type"] for r in gold]
    for i, t in enumerate(types):
        if t == "yesno_neg":
            degraded[i] = "Yes, it is."
        elif t == "comparative":
            other = [c for c in gold[i]["meta"]["categories"] if c != gold[i]["meta"]["answer"]][0]
            degraded[i] = f"The {other}."
    closed_rows = [i for i, t in enumerate(types) if t == "closed"]
    for i in closed_rows[:3]:
        degraded[i] = "I cannot tell from the image."
    path = predictions(os.path.join(out, "vqa_degraded.jsonl"), degraded, "vqa")
    preds, _ = common.load_predictions(gold, path)
    m = vqa_closed.score(gold, preds)["metrics"]
    n_pos, n_neg = types.count("yesno_pos"), types.count("yesno_neg")
    n_cmp = types.count("comparative")
    check("vqa degraded: closed all-match", m["closed"]["all_match"], (len(closed_rows) - 3) / len(closed_rows))
    check("vqa degraded: yes/no accuracy", m["yes_no"]["accuracy"], n_pos / (n_pos + n_neg))
    check("vqa degraded: yes rate", m["yes_no"]["yes_rate"], 1.0)
    check("vqa degraded: yes/no precision", m["yes_no"]["precision"], n_pos / (n_pos + n_neg))
    check("vqa degraded: yes/no recall", m["yes_no"]["recall"], 1.0)
    p = n_pos / (n_pos + n_neg)
    check("vqa degraded: yes/no F1", m["yes_no"]["f1"], 2 * p / (1 + p))
    if has_comparative:
        check("vqa degraded: comparative", m["comparative"]["accuracy"], 0.0)
    check("vqa degraded: accuracy", m["accuracy"], (len(closed_rows) - 3 + n_pos) / len(gold))

    # Normalisation and the containment rule, on a tiny gold set of its own.
    tiny = [
        vqa_record("What type of collar does the shirt have?", "Peter pan collar.",
                   {"question_type": "closed", "group": "collar_type", "attribute_names": ["peter pan (collar)"], "answer": "peter pan collar"}),
        vqa_record("How long is the dress?", "Knee length.",
                   {"question_type": "closed", "group": "hem_length", "attribute_names": ["knee (length)"], "answer": "knee length"}),
        vqa_record("How long is the skirt?", "Above-the-knee length.",
                   {"question_type": "closed", "group": "hem_length", "attribute_names": ["above-the-knee (length)"], "answer": "above-the-knee length"}),
        vqa_record("What is the silhouette of the pants?", "A-line and wide leg.",
                   {"question_type": "closed", "group": "silhouette", "attribute_names": ["a-line", "wide leg"], "answer": "a-line and wide leg"}),
        vqa_record("What pattern does the dress have?", "Plain.",
                   {"question_type": "closed", "group": "pattern", "attribute_names": ["plain (pattern)"], "answer": "plain"}),
        vqa_record("What pattern does the top have?", "Striped.",
                   {"question_type": "closed", "group": "pattern", "attribute_names": ["stripe"], "answer": "striped"}),
        vqa_record("What material is the coat made of?", "Velvet.",
                   {"question_type": "closed", "group": "material", "attribute_names": ["velvet, velveteen, velour"], "answer": "velvet"}),
    ]
    cases = [
        (0, "Peter pan (collar)", True, True, True),
        (0, "The collar is a peter-pan collar", True, True, True),
        (0, "peter pan", True, True, True),
        (0, "Mandarin collar.", False, False, False),
        (1, "Knee-length.", True, True, True),
        (1, "It falls at the knee.", True, True, True),
        (1, "above the knee length", False, False, False),
        (2, "Above the knee.", True, True, True),
        (3, "wide leg", True, False, False),
        (3, "Wide leg, A-line.", True, True, True),
        (4, "Plain, though it could also be read as striped.", True, True, False),
        (4, "Looking closely at the fabric of this dress I would say that the pattern is most likely plain and not printed at all here.", False, False, False),
        (6, "Velour.", True, True, True),
    ]
    vocab = vqa_closed.build_vocabulary(tiny)
    for row, text, any_want, all_want, strict_want in cases:
        got = vqa_closed.score_closed(tiny[row]["meta"], text, vocab, vqa_closed.MAX_WORDS)
        if (got["any_match"], got["all_match"], got["strict"]) != (any_want, all_want, strict_want):
            raise AssertionError(f"vqa case {text!r}: got {got}, wanted any={any_want} all={all_want} strict={strict_want}")
    print(f"ok  vqa normalisation cases ({len(cases)})")
    return gold_path


def check_compat(out):
    gold_path = os.path.join(POLYVORE_FIXTURE, "compat_test.jsonl")
    gold = common.read_jsonl(gold_path)
    labels = [r["meta"]["label"] for r in gold]
    if labels != [1, 1, 0, 0]:
        raise AssertionError(f"the fixture labels changed: {labels}")
    answers = [common.gold_answer(r) for r in gold]
    copy = predictions(os.path.join(out, "compat_copy.jsonl"), answers, "compat")
    preds, _ = common.load_predictions(gold, copy)
    m = compat.score(gold, preds)["metrics"]["rating"]
    check("compat copy: AUC", m["auc"], 1.0)
    check("compat copy: accuracy at 3.5", m["accuracy_at_3.5"], 1.0)

    # Positives rated 2 and 5, negatives 1 and 4: three of the four
    # positive-negative pairs are ordered right.
    texts = ["I would rate this a 2 out of 5. Item 1 and Item 2 clash.", "Rating: 5. The palette is coherent.",
             "1", "These go well together, 4/5."]
    path = predictions(os.path.join(out, "compat_degraded.jsonl"), texts, "compat")
    preds, _ = common.load_predictions(gold, path)
    m = compat.score(gold, preds)["metrics"]["rating"]
    check("compat degraded: AUC", m["auc"], 0.75)
    check("compat degraded: accuracy at 3.5", m["accuracy_at_3.5"], 0.5)
    if m["distribution_by_label"] != {"0": {"1": 1, "2": 0, "3": 0, "4": 1, "5": 0, "unparsed": 0},
                                      "1": {"1": 0, "2": 1, "3": 0, "4": 0, "5": 1, "unparsed": 0}}:
        raise AssertionError(f"compat degraded: distribution {m['distribution_by_label']}")
    print("ok  compat degraded: rating distribution")

    # All ties, one of them unparsed, is a coin flip.
    path = predictions(os.path.join(out, "compat_ties.jsonl"), ["3", "no idea", "3", "3"], "compat")
    preds, _ = common.load_predictions(gold, path)
    m = compat.score(gold, preds)["metrics"]["rating"]
    check("compat ties: AUC", m["auc"], 0.5)
    check("compat ties: unparsed count", m["unparsed"], 1)

    fitb_path = os.path.join(POLYVORE_FIXTURE, "fitb_test.jsonl")
    fitb = common.read_jsonl(fitb_path)
    answers = [common.gold_answer(r) for r in fitb]
    copy = predictions(os.path.join(out, "fitb_copy.jsonl"), answers, "compat")
    preds, _ = common.load_predictions(fitb, copy)
    check("fitb copy: accuracy", compat.score(fitb, preds)["metrics"]["fitb"]["accuracy"], 1.0)
    wrong = ["Candidate B completes the outfit." if a == "A" else "A" for a in answers]
    path = predictions(os.path.join(out, "fitb_wrong.jsonl"), wrong, "compat")
    preds, _ = common.load_predictions(fitb, path)
    check("fitb wrong: accuracy", compat.score(fitb, preds)["metrics"]["fitb"]["accuracy"], 0.0)

    # The same questions with the candidates in another order, as a second
    # seed of the converter would write them. A run that picks the same item
    # in both orders is position-insensitive whatever letter that item has.
    rng = random.Random(3)
    reordered = []
    for r in fitb:
        r = json.loads(json.dumps(r))
        cands = r["meta"]["candidates"]
        rng.shuffle(cands)
        for letter, c in zip("ABCD", cands):
            c["letter"] = letter
        r["meta"]["answer_letter"] = next(c["letter"] for c in cands if c["item_id"] == r["meta"]["answer_item_id"])
        reordered.append(r)
    other_gold = write_jsonl(os.path.join(out, "fitb_reordered_gold.jsonl"), reordered)
    letters_a = [r["meta"]["answer_letter"] for r in fitb]
    letters_b = [r["meta"]["answer_letter"] for r in reordered]
    same_letter_want = sum(a == b for a, b in zip(letters_a, letters_b)) / len(fitb)
    path_a = predictions(os.path.join(out, "fitb_order_a.jsonl"), letters_a, "compat")
    path_b = predictions(os.path.join(out, "fitb_order_b.jsonl"), letters_b, "compat")
    preds_a, _ = common.load_predictions(fitb, path_a)
    preds_b, _ = common.load_predictions(reordered, path_b)
    p = compat.position_sensitivity(compat.score(fitb, preds_a)["items"], compat.score(reordered, preds_b)["items"])
    check("fitb position: same item when the pick follows the item", p["same_item"], 1.0)
    check("fitb position: same letter in that case", p["same_letter"], same_letter_want)
    # A model that always answers "A" picks the same letter and (here) never the same item.
    path_b = predictions(os.path.join(out, "fitb_always_a.jsonl"), ["A"] * len(fitb), "compat")
    preds_b, _ = common.load_predictions(reordered, path_b)
    p = compat.position_sensitivity(compat.score(fitb, ["A"] * len(fitb))["items"], compat.score(reordered, preds_b)["items"])
    items_same = sum(fitb[i]["meta"]["candidates"][0]["item_id"] == reordered[i]["meta"]["candidates"][0]["item_id"] for i in range(len(fitb)))
    check("fitb position: same item when always answering A", p["same_item"], items_same / len(fitb))
    check("fitb position: same letter when always answering A", p["same_letter"], 1.0)
    return gold_path, fitb_path, other_gold


def style_record(style_label, occasion, sentence):
    answer = f"Style: {style_label}. Occasion: {occasion}. {sentence}"
    return {"messages": [{"role": "user", "content": "<image>Classify the style and occasion of this outfit."},
                         {"role": "assistant", "content": answer}],
            "images": ["x.jpg"], "task": "style", "source": "fixture",
            "meta": {"style": style_label, "occasion": occasion}}


def check_style(out):
    gold = [
        style_record("minimalist", "office/business", "Neutral tailoring with no visible logos."),
        style_record("classic", "smart casual", "A navy blazer over a white shirt."),
        style_record("classic", "smart casual", "Trench coat and loafers."),
        style_record("streetwear", "everyday casual", "Oversized hoodie and chunky trainers."),
        style_record("bohemian", "beach/holiday", "Flowing printed maxi dress."),
        style_record("preppy", "office/business", "Pleated skirt with a cable knit."),
        style_record("preppy", "smart casual", "Polo shirt and chinos."),
        style_record("edgy/grunge", "evening/party", "Leather jacket and ripped jeans."),
    ]
    gold_path = write_jsonl(os.path.join(out, "style_gold.jsonl"), gold)
    answers = [common.gold_answer(r) for r in gold]
    copy = predictions(os.path.join(out, "style_copy.jsonl"), answers, "style")
    preds, _ = common.load_predictions(gold, copy)
    m = style.score(gold, preds)["metrics"]
    check("style copy: style accuracy", m["style"]["accuracy"], 1.0)
    check("style copy: style macro-F1", m["style"]["macro_f1"], 1.0)
    check("style copy: occasion accuracy", m["occasion"]["accuracy"], 1.0)
    check("style copy: occasion macro-F1", m["occasion"]["macro_f1"], 1.0)

    # Row 0 style wrong (classic), row 7 style off the list, row 1 occasion
    # wrong, and a few spellings the parser has to cope with.
    degraded = [
        "Style: classic. Occasion: office/business. Neutral tailoring.",
        "**Style:** Classic\n**Occasion:** everyday casual\nBlazer and shirt.",
        "Style: classic. Occasion: smart casual. Trench coat.",
        "Style: street style. Occasion: casual. Hoodie.",
        "Style: boho. Occasion: holiday. Maxi dress.",
        "Style: preppy. Occasion: office. Pleated skirt.",
        "Style: Preppy. Occasion: Smart Casual. Polo and chinos.",
        "Style: cottagecore. Occasion: evening/party. Leather jacket.",
    ]
    path = predictions(os.path.join(out, "style_degraded.jsonl"), degraded, "style")
    preds, _ = common.load_predictions(gold, path)
    m = style.score(gold, preds)["metrics"]
    check("style degraded: style accuracy", m["style"]["accuracy"], 6 / 8)
    # minimalist 0, classic 0.8, streetwear 1, bohemian 1, preppy 1, edgy/grunge 0.
    check("style degraded: style macro-F1", m["style"]["macro_f1"], (0 + 0.8 + 1 + 1 + 1 + 0) / 6)
    check("style degraded: style unparsed", m["style"]["unparsed"], 1)
    check("style degraded: occasion accuracy", m["occasion"]["accuracy"], 7 / 8)
    # office 1, smart casual 0.8, everyday casual 2/3, beach 1, evening 1.
    check("style degraded: occasion macro-F1", m["occasion"]["macro_f1"], (1 + 0.8 + 2 / 3 + 1 + 1) / 5)
    if m["style"]["confusion"]["minimalist"]["classic"] != 1 or m["style"]["confusion"]["edgy/grunge"]["none"] != 1:
        raise AssertionError(f"style degraded: confusion matrix {m['style']['confusion']}")
    print("ok  style degraded: confusion matrix cells")
    return gold_path


def check_report(out, sizefit_gold, vqa_gold, compat_gold, fitb_gold, style_gold):
    json_path = os.path.join(out, "report.json")
    cmd = [sys.executable, os.path.join(HERE, "report.py"),
           "--run", sizefit_gold, os.path.join(out, "sizefit_copy.jsonl"), os.path.join(out, "sizefit_degraded.jsonl"),
           "--run", vqa_gold, os.path.join(out, "vqa_degraded.jsonl"),
           "--run", compat_gold, os.path.join(out, "compat_copy.jsonl"), os.path.join(out, "compat_degraded.jsonl"),
           "--run", fitb_gold, os.path.join(out, "fitb_copy.jsonl"),
           "--run", style_gold, os.path.join(out, "style_degraded.jsonl"),
           "--bootstrap", "200", "--json", json_path]
    print("\nrunning report.py over all five gold files with --bootstrap 200")
    subprocess.run(cmd, check=True)
    with open(json_path, encoding="utf-8") as f:
        report = json.load(f)
    tasks = [r["task"] for r in report["runs"]]
    if tasks != ["sizefit", "sizefit", "vqa", "compat", "compat", "compat", "style"]:
        raise AssertionError(f"report.json runs: {tasks}")
    if len(report["comparisons"]) != 2 or "ci" not in report["comparisons"][0]:
        raise AssertionError(f"report.json comparisons: {report['comparisons']}")
    for r in report["runs"]:
        if "ci" not in r["main"] or "metrics" not in r:
            raise AssertionError(f"report.json run without interval or metrics: {r['pred']}")
    print("ok  report.py wrote intervals and metrics for every run")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", help="write the fake prediction files here instead of a temporary folder")
    ap.add_argument("--sizefit-gold", default=SIZEFIT_GOLD)
    args = ap.parse_args()

    out = args.keep or tempfile.mkdtemp(prefix="fake_predictions_")
    os.makedirs(out, exist_ok=True)
    check_sizefit(out, args.sizefit_gold)
    vqa_gold = check_vqa(out)
    compat_gold, fitb_gold, _ = check_compat(out)
    style_gold = check_style(out)
    check_report(out, args.sizefit_gold, vqa_gold, compat_gold, fitb_gold, style_gold)
    print(f"\nall checks passed; prediction files in {out}")


if __name__ == "__main__":
    main()
