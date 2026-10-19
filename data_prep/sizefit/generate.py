#!/usr/bin/env python3
"""Generate the size and fit JSONL from the hand-written charts and the rule.

usage: generate.py --out datasets/processed/sizefit [--train-rows 3000] [--val-rows 300]
                   [--test-rows 600] [--edge-rows 400] [--seed 0]

Writes train.jsonl, val.jsonl, test.jsonl, eval_edge_cases.jsonl and
brand_split.json into --out. Brands are split, not rows, so a test chart is
never seen in training.
"""
import argparse
import json
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import charts
from charts import BRANDS, FIT_NOTES, LETTER_ORDER, MEASUREMENT_NAMES, SYSTEMS
from rules import CODES, is_shoe, labels, ranges, recommend

SYSTEM_PROMPT = (
    "You are the sizing assistant for an online clothing shop. Recommend a size "
    "using only the size chart and fit note you are given, and ask for "
    "measurements when they are not enough to decide."
)

COLUMN = {"bust": "Bust", "waist": "Waist", "hips": "Hips", "chest": "Chest", "foot_length": "Foot length"}
UNIT_WORD = {"cm": "cm", "in": "inches"}

# How a size system is named in prose, as opposed to the chart header.
SYSTEM_PROSE = {
    "us": "US sizes",
    "uk": "UK sizes",
    "eu": "EU sizes",
    "letters": "letter sizes",
    "waist_in": "waist sizes in inches",
    "chest_cm": "chest sizes in cm",
    "shoe_eu": "EU shoe sizes",
    "shoe_us": "US shoe sizes",
    "shoe_uk": "UK shoe sizes",
}
EQUIVALENT_COLUMN = {
    "us": "US equivalent",
    "uk": "UK equivalent",
    "eu": "EU equivalent",
    "letters": "Letter size",
    "shoe_us": "US equivalent",
    "shoe_eu": "EU equivalent",
    "shoe_uk": "UK equivalent",
}

QUESTIONS = [
    "What size should I order?",
    "Which size would you recommend?",
    "Which size should I go for?",
    "Can you tell me what size to get?",
    "What size do you think I need?",
    "Which size is right for me?",
]

# Scenario weights for the train, val and test files. The edge file ignores
# them and balances by reason code instead. Roughly 40 percent of rows come
# out as edge cases (between sizes, out of range, missing information,
# conflicting information); the rest are plain lookups, some of which the
# fit note moves by one size.
SCENARIO_WEIGHTS = {
    "usual": 20,
    "measurements": 20,
    "alias": 8,
    "both_agree": 3,
    "fitted": 4,
    "between": 13,
    "half_size": 2,
    "out_of_range_measurements": 6,
    "out_of_range_usual": 5,
    "wrong_system": 6,
    "no_info": 5,
    "conflict": 8,
}

# Systems a customer might quote that a chart cannot convert, by garment kind.
WRONG_SYSTEMS = {
    "shoes": ["shoe_eu", "shoe_us", "shoe_uk"],
    "clothes": ["us", "uk", "eu", "letters"],
}
PLAUSIBLE_LABELS = {
    "us": ["2", "4", "6", "8", "10", "12", "14"],
    "uk": ["8", "10", "12", "14", "16"],
    "eu": ["36", "38", "40", "42", "44"],
    "letters": ["XS", "S", "M", "L", "XL"],
    "shoe_eu": ["37", "38", "39", "40", "41", "42", "43"],
    "shoe_us": ["6", "7", "7.5", "8", "8.5", "9", "10"],
    "shoe_uk": ["4", "5", "5.5", "6", "7", "8"],
}



def num(x, shoe):
    """Shoe charts keep one decimal (25.0), everything else is an integer."""
    return f"{x:.1f}" if shoe else str(int(round(x)))


def cap(text):
    return text[0].upper() + text[1:]


def join(parts):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def size_name(system, label):
    """How a size is written in prose: 'US 8', 'EU 40', 'M', 'size 30'."""
    if system in ("us", "uk", "eu"):
        return f"{system.upper()} {label}"
    if system.startswith("shoe_"):
        return f"{system[-2:].upper()} {label}"
    if system == "letters":
        return label
    return f"size {label}"


def a(name):
    """'a US 8', 'an EU 40', 'an M', 'a size 30', 'an 8', 'an 84', 'a 110'."""
    first = name.split()[0]
    if first == "EU" or (first in LETTER_ORDER and first != "3XL"):
        return "an " + name
    try:
        n = int(float(first))
    except ValueError:
        return "a " + name
    if n in (8, 11, 18) or 80 <= n < 90:
        return "an " + name
    return "a " + name


def chart_text(brand, chart):
    """The fixed chart format every user turn starts with."""
    shoe = is_shoe(chart)
    aliases = chart.get("aliases", {})
    header = ["Size"] + [COLUMN[m] for m in chart["measurements"]] + [EQUIVALENT_COLUMN[s] for s in aliases]
    lines = [
        f"Size chart for {brand} {chart['garment']}",
        f"Sizes: {SYSTEMS[chart['system']]}. Measurements in {UNIT_WORD[chart['unit']]}.",
        " | ".join(header),
    ]
    for i, row in enumerate(chart["sizes"]):
        cells = [row[0]] + [f"{num(lo, shoe)}-{num(hi, shoe)}" for lo, hi in row[1:]]
        cells += [aliases[s][i] for s in aliases]
        lines.append(" | ".join(cells))
    note = FIT_NOTES[chart["note"]] if chart["note"] else "None."
    lines.append("Fit note: " + note[0].lower() + note[1:])
    return "\n".join(lines)


def ask_text(chart):
    names = join([MEASUREMENT_NAMES[m] for m in chart["measurements"]])
    return f"your {names} in {UNIT_WORD[chart['unit']]}"



def usual_text(chart, system, label, rng):
    name = size_name(system, label)
    wear = chart["wear"]
    if system == "waist_in":
        options = [
            f"I usually wear {a(label)} waist in {wear}.",
            f"I'm {a(label)} in most {wear}.",
            f"My usual {wear} size is {a(label)} waist.",
            f"I normally buy {a(label)} waist.",
        ]
    elif system == "chest_cm":
        options = [
            f"I usually take {a(label)} in {wear}.",
            f"My usual {wear[:-1]} size is {label}.",
            f"I normally wear {a(label)}.",
        ]
    elif system == "letters":
        options = [
            f"I usually wear {a(name)}.",
            f"I'm normally {a(name)} in {wear}.",
            f"My usual size is {label}.",
            f"I take {a(name)} in most {wear}.",
        ]
    else:
        options = [
            f"I usually wear {a(name)} in {wear}.",
            f"I'm normally {a(name)}.",
            f"My usual size is {name}.",
            f"I take {a(name)} in most {wear}.",
            f"In other brands I wear {a(name)}.",
        ]
    return rng.choice(options)


def measurements_text(chart, measurements, rng):
    shoe = is_shoe(chart)
    unit = UNIT_WORD[chart["unit"]]
    if shoe:
        value = num(measurements["foot_length"], shoe)
        return rng.choice([
            f"My foot is {value} cm long.",
            f"My feet measure {value} cm from heel to toe.",
            f"Foot length: {value} cm.",
            f"I measured my foot at {value} cm.",
        ])
    pairs = [(MEASUREMENT_NAMES[m], num(v, shoe)) for m, v in measurements.items()]
    if len(pairs) == 1:
        name, value = pairs[0]
        verb = "are" if name == "hips" else "is"
        return rng.choice([
            f"My {name} {verb} {value} {unit}.",
            f"I measured my {name} at {value} {unit}.",
            f"{cap(name)}: {value} {unit}.",
        ])
    flat = join([f"{name} {value} {unit}" for name, value in pairs])
    verbs = join([f"my {name} {'are' if name == 'hips' else 'is'} {value} {unit}" for name, value in pairs])
    return rng.choice([
        f"My measurements are {flat}.",
        f"I measured myself: {flat}.",
        f"Measurements: {', '.join(f'{name} {value} {unit}' for name, value in pairs)}.",
        cap(verbs) + ".",
    ])


def statement_text(chart, statement, rng):
    sentences = []
    usual = statement.get("usual")
    measurements = statement.get("measurements")
    if usual and measurements:
        first = usual_text(chart, *usual, rng)
        second = measurements_text(chart, measurements, rng)
        if rng.random() < 0.5:
            # Join the two with "though"; the second sentence loses its capital
            # unless it starts with "I".
            if not second.startswith("I"):
                second = second[0].lower() + second[1:]
            sentences.append(first[:-1] + ", though " + second)
        elif rng.random() < 0.5:
            sentences += [first, second]
        else:
            sentences += [second, first]
    elif usual:
        sentences.append(usual_text(chart, *usual, rng))
    elif measurements:
        sentences.append(measurements_text(chart, measurements, rng))
    extra = statement.get("extra", {})
    if "height_cm" in extra and "weight_kg" in extra:
        sentences.append(rng.choice([
            f"I'm {extra['height_cm']} cm tall and weigh about {extra['weight_kg']} kg.",
            f"For reference I'm {extra['height_cm']} cm and {extra['weight_kg']} kg.",
        ]))
    elif "height_cm" in extra:
        sentences.append(f"I'm {extra['height_cm']} cm tall.")
    if statement.get("wants_fitted"):
        sentences.append(rng.choice([
            "I'd like it to fit close to the body rather than loose.",
            "I prefer a fitted look.",
            "I want it fitted, not baggy.",
        ]))
    sentences.append(rng.choice(QUESTIONS))
    return " ".join(sentences)



LEADS = [
    "Order the {size}.",
    "Go with the {size}.",
    "I'd recommend the {size}.",
    "{Size} is the right choice.",
    "Take the {size}.",
    "The {size} is the one to order.",
]
NO_FIT_LEADS = [
    "None of the sizes on this chart will fit well.",
    "I would not recommend this item in any of the listed sizes.",
    "This one is not a good fit in any size the chart offers.",
]


def cite_match(chart, measurements, label, rng):
    """Clause saying that every given measurement falls inside one size."""
    shoe = is_shoe(chart)
    unit = UNIT_WORD[chart["unit"]]
    size = size_name(chart["system"], label)
    index = labels(chart).index(label)
    spans = ranges(chart, index)
    names = list(measurements)
    with_values = join([f"{MEASUREMENT_NAMES[m]} ({num(measurements[m], shoe)} {unit})" for m in names])
    bare_ranges = join([f"{num(spans[m][0], shoe)}-{num(spans[m][1], shoe)}" for m in names])
    named_ranges = join([f"{MEASUREMENT_NAMES[m]} {num(spans[m][0], shoe)}-{num(spans[m][1], shoe)}" for m in names])
    values_only = join([num(measurements[m], shoe) for m in names])
    of_form = join([f"{MEASUREMENT_NAMES[m]} of {num(measurements[m], shoe)} {unit}" for m in names])
    if names[0] != "hips":
        of_form = "a " + of_form
    if len(names) == 1:
        verb, noun, all_ = "falls", "range", ""
    else:
        verb, noun, all_ = "fall", "ranges", ("both " if len(names) == 2 else "all ")
    return rng.choice([
        f"your {with_values} {all_}{verb} inside the {size} {noun} on the chart ({bare_ranges} {unit})",
        f"on the chart, {size} covers {named_ranges} {unit}, which matches your {values_only} {unit}",
        f"the chart puts {of_form} in {size} ({bare_ranges} {unit})",
    ])


def cite_split(chart, measurements, matched, rng):
    """Clause for the between-sizes case: which measurement landed in which size."""
    shoe = is_shoe(chart)
    unit = UNIT_WORD[chart["unit"]]
    groups = {}
    for m in chart["measurements"]:
        if m in matched:
            groups.setdefault(matched[m], []).append(m)
    parts = []
    for label, names in sorted(groups.items(), key=lambda kv: labels(chart).index(kv[0])):
        size = size_name(chart["system"], label)
        spans = ranges(chart, labels(chart).index(label))
        with_values = join([f"{MEASUREMENT_NAMES[m]} ({num(measurements[m], shoe)} {unit})" for m in names])
        if len(names) == 1:
            span = f"{num(spans[names[0]][0], shoe)}-{num(spans[names[0]][1], shoe)} {unit}"
        else:
            span = join([f"{MEASUREMENT_NAMES[m]} {num(spans[m][0], shoe)}-{num(spans[m][1], shoe)}" for m in names]) + f" {unit}"
        verb = "match" if len(names) > 1 or names[0] == "hips" else "matches"
        parts.append(f"your {with_values} {verb} {size} ({span})")
    return rng.choice([" while ", " but "]).join(parts)


def evidence_clause(chart, statement, result, label, rng):
    """Why the lookup lands on `label`, before any fit note is applied."""
    usual = statement.get("usual")
    size = size_name(chart["system"], label)
    if result.evidence == "measurements":
        return cite_match(chart, statement["measurements"], label, rng)
    stated = size_name(*usual)
    if result.evidence == "alias":
        column = chart["aliases"][usual[0]][labels(chart).index(label)]
        return rng.choice([
            f"the chart lists {usual[0][-2:].upper()} {column} as the equivalent of {size}",
            f"{stated} corresponds to {size} on this chart",
            f"on this chart {stated} is listed under {size}",
        ])
    return rng.choice([
        f"the chart lists {stated} as is",
        f"{stated} is right there on the chart",
        f"your usual {stated} appears on this chart unchanged",
    ])


def note_clause(chart, statement, size, rng):
    note = chart["note"]
    if note == "relaxed" and statement.get("wants_fitted"):
        # Only reachable at the smallest size, where the rule keeps the base.
        return f"and although you want it fitted, {size} is already the smallest size on the chart, so there is nothing below it"
    if note == "true":
        options = [
            "and the style runs true to size, so no adjustment is needed",
            "and the fit note says it runs true to size",
            "and with a true-to-size fit there is nothing to adjust",
        ]
    elif note is None:
        options = [
            "and there is no fit note that would change that",
            "and the chart gives no reason to size up or down",
        ]
    elif note == "stretch":
        options = [
            "and the stretch note only matters if you were between sizes, which you are not",
            "and since you are not between sizes the stretchy fabric does not change the pick",
        ]
    elif note == "relaxed":
        options = [
            f"and the cut is relaxed, so only go below the {size} if you want it fitted",
            "and the fit is relaxed by design, so size down only for a fitted look",
        ]
    else:
        raise ValueError(f"note {note!r} should have moved the size")
    return rng.choice(options)


def agreement_sentence(chart, statement, result, rng):
    """A second sentence when a usual size was given alongside measurements."""
    usual = statement.get("usual")
    if not usual or result.evidence != "measurements":
        return ""
    stated = size_name(*usual)
    if result.conflict:
        return " " + rng.choice([
            f"I'd go by the measurements rather than your usual {stated}, since sizes vary between brands.",
            f"Your usual {stated} does not match the chart here; the measurements are the better guide.",
            f"That differs from your usual {stated}, but the chart's ranges are what count for this brand.",
        ])
    if result.base and labels(chart).index(result.base) == usual_index(chart, usual):
        if result.code == "in_range":
            return " " + rng.choice([
                f"That also matches your usual {stated}.",
                f"It agrees with your usual {stated} too.",
            ])
        return f" Your usual {stated} points to the same size before the adjustment."
    return ""


def usual_index(chart, usual):
    system, label = usual
    if system == chart["system"]:
        return labels(chart).index(label) if label in labels(chart) else None
    for i, cell in enumerate(chart.get("aliases", {}).get(system, [])):
        if label in cell.split("/"):
            return i
    return None


def between_reason(chart, statement, result, rng):
    size = size_name(chart["system"], result.size)
    low, high = result.between
    adjacent = labels(chart).index(high) - labels(chart).index(low) == 1
    low_name, high_name = size_name(chart["system"], low), size_name(chart["system"], high)
    if result.evidence == "measurements":
        evidence = cite_split(chart, statement["measurements"], result.matched, rng)
    elif result.evidence == "alias":
        system, label = statement["usual"]
        stated = size_name(system, label)
        cells = chart["aliases"][system]
        below = size_name(system, cells[labels(chart).index(low)].split("/")[-1])
        above = size_name(system, cells[labels(chart).index(high)].split("/")[0])
        evidence = rng.choice([
            f"the chart's {system[-2:].upper()} column has no {stated}; it goes from {below} ({low_name}) to {above} ({high_name})",
            f"{stated} falls between the {below} listed under {low_name} and the {above} listed under {high_name}",
        ])
    else:
        stated = size_name(*statement["usual"])
        evidence = rng.choice([
            f"{stated} is not on the chart and sits between {low_name} and {high_name}",
            f"the chart has no {stated}, only {low_name} and {high_name} either side of it",
        ])
    note = chart["note"]
    if not adjacent:
        direction = [f"so the {size}, which covers your largest measurement, is the one that will fit"]
    elif result.code == "between_sizes_up" and note == "small":
        direction = [
            f"so you are between sizes, and since the style runs small the larger {size} is the one",
            f"which puts you between sizes; the chart says it runs small, so go up to the {size}",
        ]
    elif result.code == "between_sizes_up":
        direction = [
            f"so you are between sizes, and when in doubt the larger {size} is the safer choice",
            f"which puts you between sizes; with no note pointing the other way, go up to the {size}",
            f"so you are between sizes, and with nothing on the chart saying otherwise I'd take the {size}",
        ]
    elif note == "stretch":
        direction = [
            f"so you are between sizes, and the fabric has stretch, which is why the chart says to take the smaller {size}",
            f"which puts you between sizes; the chart says stretchy fabric, so go down to the {size}",
        ]
    elif note == "relaxed":
        direction = [
            f"so you are between sizes, and with a relaxed cut the smaller {size} is the better pick",
            f"which puts you between sizes; the cut is relaxed, so the {size} will not be tight",
        ]
    else:
        direction = [
            f"so you are between sizes, and since the style runs large the smaller {size} is the one to take",
            f"which puts you between sizes; the chart says it runs large, so go down to the {size}",
        ]
    return cap(evidence) + ", " + rng.choice(direction) + "."


def shifted_reason(chart, statement, result, rng):
    size = size_name(chart["system"], result.size)
    base = size_name(chart["system"], result.base)
    evidence = evidence_clause(chart, statement, result, result.base, rng)
    if result.code == "size_up_runs_small":
        tail = [
            f"but the fit note says this style runs small, so go one size up to the {size}",
            f"but the chart says it runs small, which means the {size} rather than the {base}",
            f"but because it runs small the {base} would be tight, so take the {size}",
        ]
    elif chart["note"] == "relaxed":
        tail = [
            f"but the cut is relaxed and you want a fitted look, so take the {size} instead of the {base}",
            f"but since the fit is relaxed and you want it fitted, the chart's advice is to go down to the {size}",
        ]
    else:
        tail = [
            f"but the fit note says this style runs large, so go one size down to the {size}",
            f"but the chart says it runs large, which means the {size} rather than the {base}",
            f"but because it runs large the {base} would be loose, so take the {size}",
        ]
    return cap(evidence) + ", " + rng.choice(tail) + "."


def out_of_range_reason(chart, statement, result, rng):
    shoe = is_shoe(chart)
    unit = UNIT_WORD[chart["unit"]]
    names = labels(chart)
    too_large = result.code == "out_of_range_too_large"
    edge = size_name(chart["system"], names[-1] if too_large else names[0])
    if result.base:
        base = size_name(chart["system"], result.base)
        if result.evidence == "measurements":
            lead = f"Your measurements put you at {base}"
        else:
            lead = f"Your usual size puts you at {base}"
        if too_large:
            return rng.choice([
                f"{lead}, but the chart says this style runs small and {base} is the largest size listed, so there is nothing to size up to.",
                f"{lead}, and since the chart says it runs small you would need one size up, which this chart does not have.",
            ])
        return rng.choice([
            f"{lead}, but the chart says this style runs large and {base} is the smallest size listed, so there is nothing to size down to.",
            f"{lead}, and since the chart says it runs large you would need one size down, which this chart does not have.",
        ])
    if result.evidence == "measurements":
        measurements = statement["measurements"]
        side = "above" if too_large else "below"
        outside = [m for m in chart["measurements"] if result.matched.get(m) == side]
        spans = ranges(chart, len(names) - 1 if too_large else 0)
        limits = join([
            f"{MEASUREMENT_NAMES[m]} {'up to' if too_large else 'from'} {num(spans[m][1] if too_large else spans[m][0], shoe)}"
            for m in outside
        ])
        yours = join([f"{MEASUREMENT_NAMES[m]} ({num(measurements[m], shoe)} {unit})" for m in outside])
        verb = "are" if len(outside) > 1 or outside[0] == "hips" else "is"
        which = "largest" if too_large else "smallest"
        return rng.choice([
            f"The {which} size on the chart is {edge}, with {limits} {unit}, and your {yours} {verb} {side} that.",
            f"Your {yours} {verb} {side} the {edge} range ({limits} {unit}), and {edge} is the {which} size the chart has.",
        ])
    usual = statement["usual"]
    stated = size_name(*usual)
    if result.evidence == "alias":
        cells = chart["aliases"][usual[0]]
        limit = (cells[-1].split("/")[-1] if too_large else cells[0].split("/")[0])
        limit = size_name(usual[0], limit)
        verb = "stop at" if too_large else "start at"
        return f"The chart's {usual[0][-2:].upper()} equivalents {verb} {limit}, and {stated} is {'above' if too_large else 'below'} that."
    if too_large:
        return rng.choice([
            f"The chart stops at {edge}, and {stated} is above that.",
            f"The largest size listed is {edge}, which is below your usual {stated}.",
        ])
    return rng.choice([
        f"The chart starts at {edge}, and {stated} is below that.",
        f"The smallest size listed is {edge}, which is above your usual {stated}.",
    ])


def need_more_info_text(chart, statement, rng):
    ask = ask_text(chart)
    system = SYSTEM_PROSE[chart["system"]]
    usual = statement.get("usual")
    measurements = statement.get("measurements") or {}
    extra = statement.get("extra", {})
    if usual:
        stated = size_name(*usual)
        return rng.choice([
            f"I can't place {a(stated)} on this chart: it uses {system} and lists no {SYSTEM_PROSE[usual[0]]}, and sizes vary too much between brands to guess. Could you give me {ask}?",
            f"This chart is in {system} and does not give {SYSTEM_PROSE[usual[0]]}, so {a(stated)} is not enough to go on. If you send {ask} I can match you to a size.",
            f"I'd rather not guess: {a(stated)} elsewhere does not translate to this chart, which is in {system}. Could you measure {ask}?",
        ])
    if measurements:
        given = join([MEASUREMENT_NAMES[m] for m in measurements])
        return rng.choice([
            f"This chart goes by {join([MEASUREMENT_NAMES[m] for m in chart['measurements']])}, so your {given} alone does not tell me the size. Could you give me {ask}?",
            f"The chart has no {given} column, so I can't place you from that. Please send {ask} and I'll check it against the chart.",
        ])
    if extra:
        return rng.choice([
            f"Height and weight don't map onto this chart, which goes by {join([MEASUREMENT_NAMES[m] for m in chart['measurements']])}. Could you give me {ask}, or your usual size in {system}?",
            f"I can't pick a size from height and weight. The chart needs {ask}, or failing that your usual size in {system}.",
        ])
    return rng.choice([
        f"I need a bit more to go on: either your usual size in {system}, or {ask}.",
        f"Could you tell me your usual size in {system}, or {ask}? Then I can check it against the chart.",
    ])


def answer_text(chart, statement, result, rng):
    if result.code == "need_more_info":
        return need_more_info_text(chart, statement, rng)
    if result.code.startswith("out_of_range"):
        return rng.choice(NO_FIT_LEADS) + " " + out_of_range_reason(chart, statement, result, rng)
    size = size_name(chart["system"], result.size)
    lead = rng.choice(LEADS).format(size=size, Size=cap(size))
    if result.code.startswith("between"):
        reason = between_reason(chart, statement, result, rng)
    elif result.code == "in_range":
        evidence = evidence_clause(chart, statement, result, result.size, rng)
        reason = cap(evidence) + ", " + note_clause(chart, statement, size, rng) + "."
    else:
        reason = shifted_reason(chart, statement, result, rng)
    return lead + " " + reason + agreement_sentence(chart, statement, result, rng)


# A scenario builds the customer's side of one row. Each returns a statement
# dict, or None when the chart cannot produce it (no aliases, one measurement
# only, and so on), in which case the sampler draws again.

def sample_in(span, shoe, rng):
    low, high = span
    if shoe:
        return round(low + 0.1 * rng.randint(0, round((high - low) / 0.1)), 1)
    return rng.randint(low, high)


def some_measurements(chart, rng):
    names = list(chart["measurements"])
    if len(names) > 1 and rng.random() < 0.35:
        rng.shuffle(names)
        names = sorted(names[: rng.randint(1, len(names) - 1)], key=chart["measurements"].index)
    return names


def measurements_for(chart, index, rng, names=None):
    spans = ranges(chart, index)
    return {m: sample_in(spans[m], is_shoe(chart), rng) for m in (names or some_measurements(chart, rng))}


def scenario_usual(chart, rng):
    return {"usual": (chart["system"], rng.choice(labels(chart)))}


def scenario_measurements(chart, rng):
    return {"measurements": measurements_for(chart, rng.randrange(len(chart["sizes"])), rng)}


def scenario_alias(chart, rng):
    aliases = chart.get("aliases")
    if not aliases:
        return None
    system = rng.choice(list(aliases))
    cell = rng.choice(aliases[system])
    return {"usual": (system, rng.choice(cell.split("/")))}


def scenario_both_agree(chart, rng):
    index = rng.randrange(len(chart["sizes"]))
    return {"usual": (chart["system"], labels(chart)[index]),
            "measurements": measurements_for(chart, index, rng)}


def scenario_fitted(chart, rng):
    if chart["note"] != "relaxed":
        return None
    statement = rng.choice([scenario_usual, scenario_measurements])(chart, rng)
    statement["wants_fitted"] = True
    return statement


def scenario_between(chart, rng):
    names = list(chart["measurements"])
    if len(names) < 2:
        return None
    i = rng.randrange(len(chart["sizes"]) - 1)
    rng.shuffle(names)
    where = {names[0]: i, names[1]: i + 1}
    for m in names[2:]:
        where[m] = rng.choice([i, i + 1])
    shoe = is_shoe(chart)
    return {"measurements": {m: sample_in(ranges(chart, where[m])[m], shoe, rng)
                             for m in chart["measurements"]}}


def scenario_half_size(chart, rng):
    """A shoe size the chart skips, e.g. EU 38.5 on a chart with 38 and 39."""
    if not is_shoe(chart):
        return None
    options = []
    columns = {chart["system"]: [[x] for x in labels(chart)]}
    columns.update({s: [c.split("/") for c in cells] for s, cells in chart.get("aliases", {}).items()})
    for system, groups in columns.items():
        for left, right in zip(groups, groups[1:]):
            if float(right[0]) - float(left[-1]) == 1:
                options.append((system, f"{float(left[-1]) + 0.5:g}"))
    return {"usual": rng.choice(options)} if options else None


def scenario_out_of_range_measurements(chart, rng):
    shoe = is_shoe(chart)
    above = rng.random() < 0.5
    edge = ranges(chart, len(chart["sizes"]) - 1 if above else 0)
    values = {}
    for m in some_measurements(chart, rng):
        # How far past the edge: up to 1 cm for shoes, 6 cm or 3 inches otherwise.
        if shoe:
            step = round(0.1 * rng.randint(1, 10), 1)
        else:
            step = rng.randint(1, 6 if chart["unit"] == "cm" else 3)
        values[m] = round(edge[m][1] + step, 1) if above else round(edge[m][0] - step, 1)
        if not shoe:
            values[m] = int(values[m])
    return {"measurements": values}


def scenario_out_of_range_usual(chart, rng):
    """A usual size beyond either end of the chart, in its system or an alias system."""
    columns = {chart["system"]: labels(chart)}
    columns.update({s: [x for c in cells for x in c.split("/")] for s, cells in chart.get("aliases", {}).items()})
    system, names = rng.choice(list(columns.items()))
    options = []
    if system == "letters":
        first, last = LETTER_ORDER.index(names[0]), LETTER_ORDER.index(names[-1])
        options += LETTER_ORDER[:first] + LETTER_ORDER[last + 1:]
    else:
        values = [float(x) for x in names]
        step = values[-1] - values[-2]
        for k in (1, 2):
            options.append(f"{values[-1] + k * step:g}")
            if values[0] - k * step > 0:
                options.append(f"{values[0] - k * step:g}")
    return {"usual": (system, rng.choice(options))} if options else None


def scenario_wrong_system(chart, rng):
    kind = "shoes" if is_shoe(chart) else "clothes"
    known = {chart["system"], *chart.get("aliases", {})}
    systems = [s for s in WRONG_SYSTEMS[kind] if s not in known]
    if not systems:
        return None
    system = rng.choice(systems)
    return {"usual": (system, rng.choice(PLAUSIBLE_LABELS[system]))}


def scenario_no_info(chart, rng):
    options = ["nothing", "height_weight"]
    # A measurement the chart does not use. Shoes get none, since nobody
    # quotes their waist when buying shoes.
    irrelevant = [m for m in ("bust", "chest", "hips") if m not in chart["measurements"]
                  and not is_shoe(chart) and not (m == "chest" and "bust" in chart["measurements"])
                  and not (m == "bust" and "chest" in chart["measurements"])]
    if irrelevant:
        options.append("irrelevant")
    choice = rng.choice(options)
    if choice == "nothing":
        return {}
    if choice == "height_weight":
        extra = {"height_cm": rng.randint(155, 190)}
        if rng.random() < 0.7:
            extra["weight_kg"] = rng.randint(50, 95)
        return {"extra": extra}
    m = rng.choice(irrelevant)
    unit = chart["unit"]
    value = rng.randint(84, 110) if unit == "cm" else rng.randint(33, 44)
    return {"measurements": {m: value}}


def scenario_conflict(chart, rng):
    n = len(chart["sizes"])
    i = rng.randrange(n)
    others = [j for j in (i - 2, i - 1, i + 1, i + 2) if 0 <= j < n]
    j = rng.choice(others)
    columns = [(chart["system"], labels(chart)[j])]
    for system, cells in chart.get("aliases", {}).items():
        columns.append((system, rng.choice(cells[j].split("/"))))
    return {"usual": rng.choice(columns), "measurements": measurements_for(chart, i, rng)}


SCENARIOS = {
    "usual": scenario_usual,
    "measurements": scenario_measurements,
    "alias": scenario_alias,
    "both_agree": scenario_both_agree,
    "fitted": scenario_fitted,
    "between": scenario_between,
    "half_size": scenario_half_size,
    "out_of_range_measurements": scenario_out_of_range_measurements,
    "out_of_range_usual": scenario_out_of_range_usual,
    "wrong_system": scenario_wrong_system,
    "no_info": scenario_no_info,
    "conflict": scenario_conflict,
}



def make_row(brand, chart, scenario, rng):
    statement = SCENARIOS[scenario](chart, rng)
    if statement is None:
        return None
    result = recommend(chart, statement)
    user = chart_text(brand, chart) + "\n\nCustomer: " + statement_text(chart, statement, rng)
    assistant = answer_text(chart, statement, result, rng)
    meta = {
        "brand": brand,
        "garment": chart["garment"],
        "system": chart["system"],
        "unit": chart["unit"],
        "fit_note": chart["note"],
        "scenario": scenario,
        "reason_code": result.code,
        "correct_size": result.size,
        "base_size": result.base,
        "conflict": result.conflict,
        "statement": statement,
    }
    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
            {"role": "assistant", "content": assistant},
        ],
        "task": "sizefit",
        "source": "synthetic_charts",
        "meta": meta,
    }


def draw(pairs, rng):
    names = list(SCENARIO_WEIGHTS)
    scenario = rng.choices(names, weights=[SCENARIO_WEIGHTS[s] for s in names])[0]
    brand, chart = rng.choice(pairs)
    return make_row(brand, chart, scenario, rng)


def sample_rows(pairs, n, rng):
    rows, seen = [], set()
    attempts = 0
    while len(rows) < n:
        attempts += 1
        if attempts > 100 * n:
            raise RuntimeError(f"could not find {n} distinct rows from {len(pairs)} charts")
        row = draw(pairs, rng)
        key = row["messages"][1]["content"] if row else None
        if row is None or key in seen:
            continue
        seen.add(key)
        rows.append(row)
    rng.shuffle(rows)
    return rows


def sample_balanced(pairs, per_code, rng):
    """Rows with every reason code equally represented."""
    buckets = {code: [] for code in CODES}
    seen = set()
    attempts = 0
    while any(len(b) < per_code for b in buckets.values()):
        attempts += 1
        if attempts > 2000 * per_code:
            short = [c for c, b in buckets.items() if len(b) < per_code]
            raise RuntimeError(f"could not fill {short} from {len(pairs)} charts")
        row = draw(pairs, rng)
        if row is None:
            continue
        key = row["messages"][1]["content"]
        code = row["meta"]["reason_code"]
        if key in seen or len(buckets[code]) >= per_code:
            continue
        seen.add(key)
        buckets[code].append(row)
    rows = [row for code in CODES for row in buckets[code]]
    rng.shuffle(rows)
    return rows


def notes_of(brands):
    return {c["note"] for b in BRANDS if b["brand"] in brands for c in b["charts"]}


def covers_every_code(brands):
    """Whether these brands' charts can produce all eight reason codes.

    That takes a runs-small chart, a runs-large chart (a relaxed one only
    sizes down when the customer asks for a fitted look, which is rare) and
    a chart whose note leaves a clean match in range. With two to four
    brands per split a random draw often misses one.
    """
    notes = notes_of(brands)
    return {"small", "large"} <= notes and notes & {"true", None, "stretch", "relaxed"}


def split_brands(rng):
    names = [b["brand"] for b in BRANDS]
    n_test = round(0.2 * len(names))
    n_val = max(1, round(0.1 * len(names)))
    for _ in range(500):
        rng.shuffle(names)
        test, val, train = names[:n_test], names[n_test:n_test + n_val], names[n_test + n_val:]
        if all(covers_every_code(g) for g in (train, val, test)) and notes_of(train) == set(FIT_NOTES) | {None}:
            return {"train": sorted(train), "val": sorted(val), "test": sorted(test)}
    raise RuntimeError("no brand split covers every fit note in every split; add charts")


def write(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows):,} rows to {path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--train-rows", type=int, default=3000)
    ap.add_argument("--val-rows", type=int, default=300)
    ap.add_argument("--test-rows", type=int, default=600)
    ap.add_argument("--edge-rows", type=int, default=400, help="total, split equally over the reason codes")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    charts.check_charts()
    rng = random.Random(args.seed)
    split = split_brands(rng)
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "brand_split.json"), "w", encoding="utf-8") as f:
        json.dump(split, f, indent=2)
    for name in ("train", "val", "test"):
        print(f"{name} brands: {', '.join(split[name])}")

    by_split = {name: [(b["brand"], c) for b in BRANDS if b["brand"] in split[name] for c in b["charts"]]
                for name in split}
    files = {
        "train.jsonl": sample_rows(by_split["train"], args.train_rows, rng),
        "val.jsonl": sample_rows(by_split["val"], args.val_rows, rng),
        "test.jsonl": sample_rows(by_split["test"], args.test_rows, rng),
        "eval_edge_cases.jsonl": sample_balanced(by_split["test"], args.edge_rows // len(CODES), rng),
    }
    for name, rows in files.items():
        write(os.path.join(args.out, name), rows)
        counts = Counter(r["meta"]["reason_code"] for r in rows)
        print("  " + ", ".join(f"{code} {counts[code]}" for code in CODES))


if __name__ == "__main__":
    main()
