"""The lookup rule that decides the correct answer for every size and fit row.

A customer statement is a dict with up to three keys:
  usual         (system, label) or None, the size the customer usually wears
  measurements  {name: value} or None, body measurements in the chart's unit
  wants_fitted  True when the customer said they want a fitted look; it only
                matters on charts with the relaxed-fit note

The rule in words. Measurements beat a usual size, because a usual size from
another brand is a guess about this chart and measurements are not. If every
measurement lands in the same size, that is the base size. If they land in two
sizes the customer is between sizes and the fit note decides the direction:
stretchy, relaxed or runs-large charts go down, everything else goes up. If a
measurement is above the chart nothing will fit; below the chart, same. With
no usable measurements the usual size is looked up directly when it is in the
chart's own system or in a system the chart gives equivalents for, and
otherwise the rule asks for measurements. A clean base size is then moved one
step by the fit note: up for runs small, down for runs large, down for a
relaxed fit when the customer wants it fitted. If that step falls off the
chart the customer is effectively out of range.
"""
from dataclasses import dataclass, field

from charts import LETTER_ORDER

CODES = [
    "in_range",
    "between_sizes_up",
    "between_sizes_down",
    "size_up_runs_small",
    "size_down_runs_large",
    "out_of_range_too_small",
    "out_of_range_too_large",
    "need_more_info",
]

# Notes that resolve a between-sizes case downwards. Everything else goes up.
SIZE_DOWN_NOTES = {"stretch", "relaxed", "large"}


@dataclass
class Result:
    code: str
    size: str | None = None        # recommended label; None when nothing fits or the rule abstains
    base: str | None = None        # the size the lookup found before the fit note moved it
    evidence: str | None = None    # "usual", "alias" or "measurements"
    matched: dict = field(default_factory=dict)  # measurement -> label it fell in, or "below"/"above"
    between: tuple | None = None   # (smaller label, larger label) when between sizes
    conflict: bool = False         # the usual size disagreed with the measurements
    ask_for: list = field(default_factory=list)  # measurements to ask for on need_more_info


def labels(chart):
    return [row[0] for row in chart["sizes"]]


def ranges(chart, index):
    row = chart["sizes"][index]
    return dict(zip(chart["measurements"], row[1:]))


def is_shoe(chart):
    return chart["system"].startswith("shoe_")


def _ordinal(system, label):
    """Turn a size label into a number so labels can be compared and ordered."""
    if system == "letters":
        return LETTER_ORDER.index(label.upper()) if label.upper() in LETTER_ORDER else None
    try:
        return float(label)
    except ValueError:
        return None


def position(system, groups, label):
    """Where a label sits relative to the chart's labels for one system.

    groups is one list of labels per chart size (an alias column can list two
    labels for one size, e.g. "4/6"). Returns ("index", i), ("below",),
    ("above",), ("between", i, i + 1) or ("unknown",).
    """
    value = _ordinal(system, label)
    if value is None:
        return ("unknown",)
    numbers = []
    for group in groups:
        values = [_ordinal(system, x) for x in group]
        if any(v is None for v in values):
            return ("unknown",)
        numbers.append(values)
    for i, values in enumerate(numbers):
        if value in values:
            return ("index", i)
    if value < min(numbers[0]):
        return ("below",)
    if value > max(numbers[-1]):
        return ("above",)
    for i in range(len(numbers) - 1):
        if max(numbers[i]) < value < min(numbers[i + 1]):
            return ("between", i, i + 1)
    return ("unknown",)


def locate_usual(chart, usual):
    system, label = usual
    if system == chart["system"]:
        return position(system, [[x] for x in labels(chart)], label), "usual"
    aliases = chart.get("aliases", {})
    if system in aliases:
        return position(system, [x.split("/") for x in aliases[system]], label), "alias"
    return ("unknown",), None


def locate_measurements(chart, measurements):
    """Map each usable measurement to the chart size it falls in, or below/above."""
    hits = {}
    for name, value in measurements.items():
        if name not in chart["measurements"]:
            continue
        k = chart["measurements"].index(name)
        lows = [row[k + 1][0] for row in chart["sizes"]]
        highs = [row[k + 1][1] for row in chart["sizes"]]
        if value < lows[0]:
            hits[name] = "below"
        elif value > highs[-1]:
            hits[name] = "above"
        else:
            # Ranges are contiguous and inclusive (check_charts enforces it),
            # so exactly one size matches a value inside the chart. Comparing
            # rounded values keeps 24.4 from missing a range that ends at 24.4
            # because of float noise.
            for i, (low, high) in enumerate(zip(lows, highs)):
                if round(low, 6) <= round(value, 6) <= round(high, 6):
                    hits[name] = i
                    break
    return hits


def resolve_between(chart, low, high):
    note = chart["note"]
    if note in SIZE_DOWN_NOTES and high - low == 1:
        return low, "between_sizes_down"
    # Measurements two or more sizes apart happen when a body does not match
    # the chart's proportions; the larger size is the one that will go on.
    return high, "between_sizes_up"


def recommend(chart, statement):
    names = labels(chart)
    usual = statement.get("usual")
    measurements = statement.get("measurements") or {}
    hits = locate_measurements(chart, measurements)
    matched = {k: (names[v] if isinstance(v, int) else v) for k, v in hits.items()}

    usual_pos, usual_evidence = locate_usual(chart, usual) if usual else (("unknown",), None)

    between = None
    base = None
    evidence = None
    conflict = False

    if hits:
        evidence = "measurements"
        if "above" in hits.values():
            return Result("out_of_range_too_large", evidence=evidence, matched=matched)
        if "below" in hits.values():
            return Result("out_of_range_too_small", evidence=evidence, matched=matched)
        found = sorted(set(hits.values()))
        if len(found) > 1:
            between = (found[0], found[-1])
        else:
            base = found[0]
        if usual_pos[0] != "unknown":
            conflict = not (usual_pos[0] == "index" and usual_pos[1] in found)
    elif usual_pos[0] == "index":
        base = usual_pos[1]
        evidence = usual_evidence
    elif usual_pos[0] == "between":
        between = (usual_pos[1], usual_pos[2])
        evidence = usual_evidence
    elif usual_pos[0] == "below":
        return Result("out_of_range_too_small", evidence=usual_evidence)
    elif usual_pos[0] == "above":
        return Result("out_of_range_too_large", evidence=usual_evidence)
    else:
        return Result("need_more_info", ask_for=list(chart["measurements"]))

    if between is not None:
        pick, code = resolve_between(chart, *between)
        return Result(code, size=names[pick], evidence=evidence, matched=matched,
                      between=(names[between[0]], names[between[1]]), conflict=conflict)

    note = chart["note"]
    shift = 0
    if note == "small":
        shift = 1
    elif note == "large" or (note == "relaxed" and statement.get("wants_fitted")):
        shift = -1
    target = base + shift
    if note == "relaxed" and target < 0:
        # Wanting a fitted look cannot take anyone below the chart; the
        # smallest size is still the right answer, it will just be relaxed.
        target, shift = base, 0
    common = dict(base=names[base], evidence=evidence, matched=matched, conflict=conflict)
    if target < 0:
        return Result("out_of_range_too_small", **common)
    if target >= len(names):
        return Result("out_of_range_too_large", **common)
    if shift > 0:
        return Result("size_up_runs_small", size=names[target], **common)
    if shift < 0:
        return Result("size_down_runs_large", size=names[target], **common)
    return Result("in_range", size=names[target], **common)
