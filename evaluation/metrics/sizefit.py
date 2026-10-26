#!/usr/bin/env python3
"""Score a run on the size and fit task.

usage: sizefit.py gold.jsonl predictions.jsonl [predictions_b.jsonl]
                  [--json out.json] [--bootstrap N] [--show-errors N]

The chart in every user turn gives the ordered size labels, so a wrong size
can be read as one step too small, one step too large or further off, and
every number in the answer can be checked against the chart and the
customer's statement. Rows whose gold answer is "nothing fits" or "I need
more information" are scored on whether the answer declines or asks.
"""
import argparse
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common

LETTERS = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL"]
SIZE_CODES = {"in_range", "between_sizes_up", "between_sizes_down", "size_up_runs_small", "size_down_runs_large"}
NO_FIT_CODES = {"out_of_range_too_small", "out_of_range_too_large"}
ASK_CODE = "need_more_info"
CODES = ["in_range", "between_sizes_up", "between_sizes_down", "size_up_runs_small", "size_down_runs_large",
         "out_of_range_too_small", "out_of_range_too_large", "need_more_info"]

# A size mention: optional system, optional "size", then a label. The
# lookarounds keep "38-40" (a range), "25.0 cm" (a measurement) and "183"
# (a height) from counting as sizes. A full stop may follow a label at the
# end of a sentence, but not a decimal digit.
MENTION_RE = re.compile(
    r"(?<![\w.\-])"
    r"(?:(?P<sys>US|UK|EU)\s+)?"
    r"(?:(?:a |the )?sizes?\s+)?"
    r"(?:(?P<sys2>US|UK|EU)\s+)?"
    r"(?P<label>\d{1,3}(?:\.\d)?|XXS|XS|S|M|L|XL|XXL|3XL)"
    r"(?![\w\-])(?!\.\d)"
    r"(?!\s*(?:cm|mm|inch|inches|kg|%|\"))"
)

# Word forms of the letter sizes. Only used on charts that are in letters,
# and never after "runs", "too" and the like, where "small" is a fit note.
WORD_SIZES = {
    "extra-small": "XS", "x-small": "XS", "xsmall": "XS", "xs": "XS", "xxs": "XXS",
    "small": "S", "medium": "M", "large": "L",
    "extra-large": "XL", "x-large": "XL", "xlarge": "XL", "xl": "XL",
    "xx-large": "XXL", "xxl": "XXL", "2xl": "XXL", "3xl": "3XL", "xxxl": "3XL",
}
WORD_RE = re.compile(
    r"(?<!runs )(?<!run )(?<!too )(?<!bit )(?<!little )(?<!fits )(?<!fit )"
    r"\b(extra[ -]small|x-small|xsmall|xxs|xs|small|medium|large|extra[ -]large|x-large|xlarge|xx-large|xxl|xl|2xl|3xl|xxxl)\b",
    re.I,
)

# Words before a mention that make it the recommendation ("order the M",
# "go with the EU 40") and words after it that do the same ("M is the right
# choice"). A "not" anywhere in the clause before the mention cancels it.
BEFORE_CUE = re.compile(
    r"\b(?:order(?:ing)?|go(?:ing)? with|go(?:ing)? for|recommend\w*|suggest\w*|tak(?:e|ing)|choos(?:e|ing)|pick(?:ing)?|"
    r"get(?:ting)?|opt(?:ing)? for|buy(?:ing)?|stick(?:ing)? with|select(?:ing)?|advise|"
    r"(?:go|going|move|moving|step|stepping) (?:one size |a size )?(?:up|down) to|siz(?:e|ing) (?:up|down) to|"
    r"answer|best size|right size|correct size|your size (?:is|would be|should be)|size\s*:|"
    r"should (?:order|get|take|go with|go for|choose|pick|buy))\b",
    re.I,
)
AFTER_CUE = re.compile(
    r"^\s*(?:is|would be|will be|'s)\s+(?:the\s+|your\s+|my\s+)?"
    r"(?:right|one|best|correct|safer|safest|better|ideal|way|size|pick|choice|recommendation)\b"
    r"|^\s*(?:should|will|would)\s+(?:fit|work|be fine|be right|suit)\b"
    r"|^\s*fits\b",
    re.I,
)
NEGATED_BEFORE = re.compile(r"\b(?:rather than|instead of|than|from|below|above|under|over|between)\s+(?:the\s+|a\s+|an\s+)?$", re.I)
NOT_RE = re.compile(r"\b(?:not|never|cannot|avoid)\b|n't\b", re.I)

ASK_RE = re.compile(
    r"\b(?:could you|can you|would you|please (?:send|give|provide|share|measure|tell|let)|"
    r"if you (?:can |could )?(?:send|give|share|provide|tell|let|measure)|"
    r"i(?:'d| would)? need|need (?:a bit |some |a little )?more|more (?:information|details|info)|"
    r"(?:not )?enough to go on|rather not guess|"
    r"(?:can't|cannot|can not|unable to) (?:place|pick|tell|determine|recommend|say|match|work out|choose|give|suggest)|"
    r"what (?:is|are) your (?:measurements?|usual size|bust|waist|hips|chest|foot)|"
    r"tell me your|send (?:me )?your|let me know your|do you know your)\b",
    re.I,
)
MEASURE_WORDS = re.compile(r"\b(?:measurements?|measure|bust|waist|hips?|chest|foot|size)\b", re.I)

NO_FIT_RE = re.compile(
    r"\b(?:none of (?:the|these|those) (?:listed )?sizes|"
    r"not recommend (?:this|the) (?:item|garment|product|style|piece|one)|"
    r"not a good fit in any|in any (?:of the )?(?:listed |available )?sizes?\b|"
    r"any size (?:the|this) chart (?:offers|has|lists)|"
    r"no size (?:on|in|from) (?:this|the) chart|no (?:listed |available )?size (?:will|would|is going to) fit|"
    r"out(?:side)? of (?:the |this )?(?:chart'?s? )?range|outside (?:the|this|what the) chart|beyond (?:the|this) chart|"
    r"chart (?:does not|doesn't|won't|will not|only) (?:go|have|cover|reach|include|list|offer)|"
    r"(?:does not|doesn't|do not|don't) (?:have|offer|carry|make|come in) (?:a |your |that |this )?size|"
    r"nothing to size (?:up|down) to|which this chart does not have|chart stops at|chart starts at|"
    r"(?:too|not) (?:small|large|big) for (?:this|the) chart|"
    r"(?:won't|will not|would not|wouldn't|is not going to|isn't going to) fit|"
    r"(?:is not|isn't|not) available in|is above (?:that|the (?:largest|biggest))|is below (?:that|the smallest))\b",
    re.I,
)

# Letter sizes go first so "3XL" is one token rather than "3" plus "XL".
TOKEN_RE = re.compile(r"\b(?:XXS|XS|S|M|L|XL|XXL|3XL)\b|\d+(?:\.\d+)?")


def normalise_label(label):
    label = label.upper()
    if label in LETTERS:
        return label
    return format(float(label), "g")


def parse_chart(text):
    """The ordered labels, the system prefix (US/UK/EU or None) and any equivalent columns."""
    lines = text.split("\n")
    system = re.search(r"^Sizes:\s*(.*?)\.", text, re.M)
    prefix = system.group(1).split()[0] if system else None
    if prefix not in ("US", "UK", "EU"):
        prefix = None
    header = None
    labels, aliases = [], {}
    for line in lines:
        cells = [c.strip() for c in line.split("|")]
        if header is None:
            if cells[0] == "Size" and len(cells) > 1:
                header = cells
            continue
        if len(cells) < 2:
            break
        labels.append(normalise_label(cells[0]))
        for name, cell in zip(header[1:], cells[1:]):
            if name.endswith("equivalent") or name == "Letter size":
                key = name.split()[0] if name.endswith("equivalent") else "letters"
                aliases.setdefault(key, []).append([normalise_label(x) for x in cell.split("/")])
    if not labels:
        raise ValueError("no size chart found in the user turn")
    return {"labels": labels, "prefix": prefix, "aliases": aliases}


def row_index(chart, system, label):
    """Which chart row a mention points at, or None. The chart's own system wins over an equivalent column."""
    if system is None or system == chart["prefix"]:
        if label in chart["labels"]:
            return chart["labels"].index(label)
    columns = [chart["aliases"][system]] if system in chart["aliases"] else []
    if system is None:
        columns = list(chart["aliases"].values())
    for column in columns:
        for i, cell in enumerate(column):
            if label in cell:
                return i
    return None


def word_size(word):
    return WORD_SIZES[word.lower().replace(" ", "-")]


def is_letter_chart(chart):
    return chart["labels"][0] in LETTERS


def mentions(text, chart):
    """Every size-looking token with its system prefix, in text order."""
    found = []
    for m in MENTION_RE.finditer(text):
        system = m.group("sys") or m.group("sys2")
        found.append((m.start(), m.end(), system, normalise_label(m.group("label"))))
    if is_letter_chart(chart):
        for m in WORD_RE.finditer(text):
            found.append((m.start(), m.end(), None, word_size(m.group(1))))
    found.sort()
    return found


# Clauses stop at commas as well as full stops, so a cue in one clause
# ("waist up to 87 cm, and EU 44 is...") cannot attach to a size in the next.
# A colon does not end the clause before a size, so "Recommended size: L"
# keeps its cue.
BOUNDARIES_BEFORE = ".;!?\n,"
BOUNDARIES_AFTER = ".;:!?\n,"


def clause_before(text, start, limit=60):
    cut = max(start - limit, 0)
    window = text[cut:start]
    boundary = max(window.rfind(c) for c in BOUNDARIES_BEFORE)
    return window[boundary + 1:] if boundary >= 0 else window


def clause_after(text, end, limit=40):
    window = text[end:end + limit]
    for i, c in enumerate(window):
        if c in BOUNDARIES_AFTER:
            return window[:i]
    return window


def recommended_size(text, chart):
    """(row index, how it was found) or (None, None)."""
    found = mentions(text, chart)
    for start, end, system, label in found:
        index = row_index(chart, system, label)
        if index is None:
            continue
        before = clause_before(text, start)
        after = clause_after(text, end)
        if NOT_RE.search(before) or NEGATED_BEFORE.search(before):
            continue
        if BEFORE_CUE.search(before) or AFTER_CUE.match(after):
            return index, "cue"
    return None, None


def first_chart_size(text, chart):
    for start, end, system, label in mentions(text, chart):
        if system is None or system == chart["prefix"]:
            index = row_index(chart, system, label)
            if index is not None:
                return index
    return None


def classify(text, chart):
    """What the answer does: ("size", row index, how) or ("abstain"|"no_fit"|"unparsed", None, how)."""
    index, how = recommended_size(text, chart)
    if index is not None:
        return "size", index, how
    if NO_FIT_RE.search(text):
        return "no_fit", None, "phrase"
    if ASK_RE.search(text) or ("?" in text and MEASURE_WORDS.search(text)):
        return "abstain", None, "phrase"
    index = first_chart_size(text, chart)
    if index is not None:
        return "size", index, "fallback"
    return "unparsed", None, None


def tokens(text, chart):
    """Numbers and size tokens, normalised so 25.0 and 25 are the same token."""
    out = set()
    for m in TOKEN_RE.finditer(text):
        out.add(normalise_label(m.group(0)))
    if is_letter_chart(chart):
        for m in WORD_RE.finditer(text):
            out.add(word_size(m.group(1)))
    return out


def score_row(record, prediction):
    meta = record["meta"]
    user = common.user_turn(record)
    chart = parse_chart(user)
    kind, index, how = classify(prediction, chart)
    code = meta["reason_code"]
    gold = normalise_label(meta["correct_size"]) if meta.get("correct_size") else None
    gold_index = chart["labels"].index(gold) if gold is not None else None

    item = {
        "code": code,
        "gold_size": gold,
        "pred_kind": kind,
        "pred_size": chart["labels"][index] if index is not None else None,
        "how": how,
        "off": None,
    }
    if code in SIZE_CODES:
        item["correct"] = kind == "size" and index == gold_index
        if kind == "size":
            item["off"] = index - gold_index
    elif code in NO_FIT_CODES:
        item["correct"] = kind == "no_fit"
    else:
        item["correct"] = kind == "abstain"

    unsupported = sorted(tokens(prediction, chart) - tokens(user, chart))
    item["unsupported"] = unsupported
    item["hallucinated"] = bool(unsupported)
    return item


def summarise(items):
    n = len(items)
    size_rows = [i for i in items if i["code"] in SIZE_CODES]
    ask_rows = [i for i in items if i["code"] == ASK_CODE]
    no_fit_rows = [i for i in items if i["code"] in NO_FIT_CODES]
    other_than_ask = [i for i in items if i["code"] != ASK_CODE]
    other_than_no_fit = [i for i in items if i["code"] not in NO_FIT_CODES]
    off = [i["off"] for i in size_rows if i["off"] is not None]
    return {
        "n": n,
        "row_accuracy": common.mean(i["correct"] for i in items),
        "n_size_rows": len(size_rows),
        "exact_size_accuracy": common.mean(i["correct"] for i in size_rows),
        "off_by_one_rate": len([d for d in off if abs(d) == 1]) / len(size_rows) if size_rows else None,
        "too_small_rate": len([d for d in off if d == -1]) / len(size_rows) if size_rows else None,
        "too_large_rate": len([d for d in off if d == 1]) / len(size_rows) if size_rows else None,
        "off_by_more_rate": len([d for d in off if abs(d) > 1]) / len(size_rows) if size_rows else None,
        "no_size_on_size_rows": common.mean(i["pred_kind"] != "size" for i in size_rows),
        "n_need_more_info_rows": len(ask_rows),
        "abstention_rate": common.mean(i["pred_kind"] == "abstain" for i in ask_rows),
        "false_abstention_rate": common.mean(i["pred_kind"] == "abstain" for i in other_than_ask),
        "n_out_of_range_rows": len(no_fit_rows),
        "decline_rate": common.mean(i["pred_kind"] == "no_fit" for i in no_fit_rows),
        "false_decline_rate": common.mean(i["pred_kind"] == "no_fit" for i in other_than_no_fit),
        "hallucination_rate": common.mean(i["hallucinated"] for i in items),
        "unparsed_rate": common.mean(i["pred_kind"] == "unparsed" for i in items),
        "fallback_picks": sum(i["how"] == "fallback" for i in items),
    }


def main_metric(items):
    return common.mean(i["correct"] for i in items)


def score(gold, preds):
    items = [score_row(r, p) for r, p in zip(gold, preds)]
    metrics = summarise(items)
    metrics["by_reason_code"] = {code: summarise([i for i in items if i["code"] == code])
                                 for code in CODES if any(i["code"] == code for i in items)}
    top = Counter(t for i in items for t in i["unsupported"])
    metrics["most_common_unsupported_tokens"] = top.most_common(10)
    return {"metrics": metrics, "items": items,
            "main": {"name": "row_accuracy", "value": metrics["row_accuracy"]}}


def print_report(result):
    m = result["metrics"]
    headers = ["reason code", "n", "correct", "exact", "off by 1", "too small", "too large", "abstain", "decline", "unparsed", "halluc."]
    rows = []
    for code, s in list(m["by_reason_code"].items()) + [("all", m)]:
        rows.append([
            code, s["n"], common.pct(s["row_accuracy"]),
            common.pct(s["exact_size_accuracy"]), common.pct(s["off_by_one_rate"]),
            common.pct(s["too_small_rate"]), common.pct(s["too_large_rate"]),
            common.pct(s["abstention_rate"] if code == ASK_CODE else s["false_abstention_rate"]),
            common.pct(s["decline_rate"] if code in NO_FIT_CODES else s["false_decline_rate"]),
            common.pct(s["unparsed_rate"]), common.pct(s["hallucination_rate"]),
        ])
    common.print_table(headers, rows)
    print("exact, off by 1 and direction are over rows with a correct size; abstain is the "
          "rate of asking (wanted on need_more_info, false elsewhere); decline is the rate of "
          "saying nothing fits (wanted on out_of_range, false elsewhere)")
    print(f"sizes found without a recommendation cue: {m['fallback_picks']}")
    if m["most_common_unsupported_tokens"]:
        print("most common unsupported tokens: " + ", ".join(f"{t} ({c})" for t, c in m["most_common_unsupported_tokens"]))


def show_errors(result, gold, preds, limit):
    shown = 0
    for i, (item, record, pred) in enumerate(zip(result["items"], gold, preds)):
        if item["correct"] and not item["hallucinated"]:
            continue
        print(f"\n[{i}] {item['code']} gold={item['gold_size']} parsed={item['pred_kind']}:{item['pred_size']} "
              f"unsupported={item['unsupported']}")
        print("  " + pred[:300].replace("\n", " "))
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
