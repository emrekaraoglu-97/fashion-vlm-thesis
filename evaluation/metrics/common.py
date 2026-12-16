"""Pieces every metric script needs: reading gold and prediction files,
joining the two, bootstrap intervals and plain-text tables."""
import json
import random
import re


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def user_turn(record):
    # The chart, the question or the candidate list all live in the user
    # turn. A multi-turn record joins its user turns so nothing is missed.
    return "\n".join(t["content"] for t in record["messages"] if t["role"] == "user")


def gold_answer(record):
    return record["messages"][-1]["content"]


class Prediction(str):
    """The answer text of one prediction. Anything else the prediction line
    carried (the option probabilities of a compatibility row) is in .extra,
    so the scorers that only need the text can keep treating it as a string."""
    extra = {}


def prediction(line):
    text = Prediction(line.get("prediction") or "")
    text.extra = {k: v for k, v in line.items() if k not in ("id", "prediction", "task")}
    return text


def load_predictions(gold, path):
    """One prediction text per gold record, "" where the run has none.

    A prediction line is {"id": ..., "prediction": "...", "task": "..."}.
    Without an id the k-th line goes with the k-th gold record. With an id it
    goes with the gold record whose own top-level "id" matches, or, when the
    gold file has no ids, with the record on that 0-based line. A file has to
    use one convention throughout.
    """
    preds = read_jsonl(path)
    with_id = sum("id" in p for p in preds)
    if with_id not in (0, len(preds)):
        raise ValueError(f"{path}: {with_id} of {len(preds)} predictions have an id, mix not allowed")

    task = {r.get("task") for r in gold} - {None}
    for p in preds:
        if "task" in p and task and p["task"] not in task:
            raise ValueError(f"{path}: prediction task {p['task']!r} but gold task is {sorted(task)}")

    texts = [""] * len(gold)
    if with_id == 0:
        if len(preds) > len(gold):
            raise ValueError(f"{path}: {len(preds)} predictions for {len(gold)} gold records")
        for i, p in enumerate(preds):
            texts[i] = prediction(p)
    else:
        index = {}
        for i, r in enumerate(gold):
            key = r.get("id", i)
            # Ids read back from JSON may be ints or strings; accept both.
            index[key] = i
            index[str(key)] = i
        seen = set()
        for p in preds:
            key = p["id"]
            if key not in index:
                raise ValueError(f"{path}: prediction id {key!r} matches no gold record")
            if index[key] in seen:
                raise ValueError(f"{path}: duplicate prediction id {key!r}")
            seen.add(index[key])
            texts[index[key]] = prediction(p)
    missing = len(gold) - min(len(preds), len(gold))
    return texts, missing


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else None


def bootstrap(items, metric, n, seed=0):
    rng = random.Random(seed)
    k = len(items)
    values = []
    for _ in range(n):
        sample = [items[rng.randrange(k)] for _ in range(k)]
        value = metric(sample)
        if value is not None:
            values.append(value)
    return interval(values)


def paired_bootstrap(items_a, items_b, metric, n, seed=0):
    """Interval for metric(b) - metric(a) with both runs resampled on the same items."""
    if len(items_a) != len(items_b):
        raise ValueError("paired bootstrap needs the same gold items in both runs")
    rng = random.Random(seed)
    k = len(items_a)
    diffs = []
    for _ in range(n):
        picks = [rng.randrange(k) for _ in range(k)]
        a = metric([items_a[i] for i in picks])
        b = metric([items_b[i] for i in picks])
        if a is not None and b is not None:
            diffs.append(b - a)
    return interval(diffs)


def interval(values):
    if not values:
        return None
    values = sorted(values)
    n = len(values)
    return values[int(round(0.025 * (n - 1)))], values[int(round(0.975 * (n - 1)))]


def pct(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def num(x, digits=3):
    return "-" if x is None else f"{x:.{digits}f}"


NUMERIC = re.compile(r"^[\d+\-.%\[\], ]*$")


def print_table(headers, rows):
    # Cells arrive formatted; a column whose cells all look numeric is right-aligned.
    cells = [[str(c) for c in row] for row in rows]
    widths = [len(h) for h in headers]
    for row in cells:
        for i, c in enumerate(row):
            widths[i] = max(widths[i], len(c))
    right = [all(NUMERIC.match(row[i]) for row in cells) for i in range(len(headers))]

    def line(row):
        return "  ".join(c.rjust(w) if right[i] else c.ljust(w) for i, (c, w) in enumerate(zip(row, widths)))

    print(line(headers))
    print("  ".join("-" * w for w in widths))
    for row in cells:
        print(line(row))


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"wrote {path}")


def add_common_args(ap):
    ap.add_argument("gold")
    ap.add_argument("pred", nargs="+", help="one prediction file, or two for a paired comparison")
    ap.add_argument("--json", help="write every number here as well")
    ap.add_argument("--bootstrap", type=int, default=0, help="resamples for a 95%% interval on the main metric")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--show-errors", type=int, default=0, help="print this many wrong rows")


def run(module, args):
    """The shared command line flow: score each prediction file, print, bootstrap, write JSON."""
    gold = read_jsonl(args.gold)
    results = []
    for path in args.pred:
        preds, missing = load_predictions(gold, path)
        result = module.score(gold, preds)
        result["gold"] = args.gold
        result["pred"] = path
        result["n"] = len(gold)
        result["missing_predictions"] = missing
        print(f"\n== {path} ({len(gold)} gold rows" + (f", {missing} without a prediction" if missing else "") + ")")
        module.print_report(result)
        if args.bootstrap:
            ci = bootstrap(result["items"], module.main_metric, args.bootstrap, args.seed)
            result["main"]["ci"] = ci
            print(f"{result['main']['name']}: {num(result['main']['value'])} "
                  f"95% CI [{num(ci[0])}, {num(ci[1])}] ({args.bootstrap} resamples)")
        if args.show_errors:
            module.show_errors(result, gold, preds, args.show_errors)
        results.append(result)

    comparison = None
    if len(results) == 2:
        a, b = results
        diff = b["main"]["value"] - a["main"]["value"]
        comparison = {"metric": a["main"]["name"], "a": a["pred"], "b": b["pred"], "diff": diff}
        line = f"\n{a['main']['name']}: {num(a['main']['value'])} -> {num(b['main']['value'])}, difference {diff:+.3f}"
        if args.bootstrap:
            ci = paired_bootstrap(a["items"], b["items"], module.main_metric, args.bootstrap, args.seed)
            comparison["ci"] = ci
            line += f" 95% CI [{ci[0]:+.3f}, {ci[1]:+.3f}] (paired bootstrap)"
        print(line)

    if args.json:
        out = {"runs": [{k: v for k, v in r.items() if k != "items"} for r in results]}
        if comparison:
            out["comparison"] = comparison
        write_json(args.json, out)
    return results
