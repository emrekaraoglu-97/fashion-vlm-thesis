#!/usr/bin/env python3
"""Fashionpedia attribute annotations -> closed-form VQA JSONL.

usage: to_vqa.py --annotations instances_attributes_train2020.json \
                 --held-out instances_attributes_val2020.json \
                 --out datasets/processed/fashionpedia_vqa [--seed 0] [--per-image 4]

Every answer here is a human label, so no teacher model is involved. The open
and "why" questions from task_specs.md are the teacher's job later; see the
README in this folder.
"""
import argparse
import collections
import hashlib
import itertools
import json
import os
import random
import re

# Category supercategories that are parts of a garment rather than garments.
# Parts are never asked about on their own; their attributes are attached to
# the garment whose box contains them.
PART_SUPERCATEGORIES = {"garment parts", "closures", "decorations"}

# Which main garments a part can belong to, by the garment's supercategory.
PART_HOSTS = {
    "neckline": {"upperbody", "wholebody"},
    "collar": {"upperbody", "wholebody"},
    "lapel": {"upperbody", "wholebody"},
    "sleeve": {"upperbody", "wholebody"},
    "pocket": {"upperbody", "lowerbody", "wholebody"},
}

# The JSON has one "length" supercategory for both hem lengths and sleeve
# lengths (a dress carries "knee (length)" and "wrist-length" side by side),
# so it is split by name. Both lists run from shortest to longest and the
# comparative questions use that order.
HEM_ORDER = ["hip (length)", "micro (length)", "mini (length)", "above-the-knee (length)",
             "knee (length)", "below the knee (length)", "midi", "maxi (length)", "floor (length)"]
SLEEVE_ORDER = ["sleeveless", "short (length)", "elbow-length", "three quarter (length)", "wrist-length"]

# Two garments are only compared when their lengths are at least this many
# steps apart, so "maxi versus floor" and "micro versus mini" never come up.
MIN_LENGTH_GAP = 2

# JSON attribute supercategory -> question group. The level-2 material and
# pattern families are folded into one group each because "what is the
# jacket made of" is one question whether the answer is denim or suede.
GROUP_OF_SUPERCATEGORY = {
    "nickname": "nickname",
    "silhouette": "silhouette",
    "waistline": "waistline",
    "neckline type": "neckline",
    "opening type": "opening",
    "knit": "material",
    "crochet": "material",
    "woven": "material",
    "non-woven": "material",
    "non-textile material type": "material",
    "leather": "material",
    "textile finishing, manufacturing techniques": "finishing",
    "textile pattern": "pattern",
    "animal": "pattern",
}

# Nickname attributes on a part ("set-in sleeve", "peter pan (collar)")
# become a question about that part of the garment.
PART_NICKNAME_GROUP = {"sleeve": "sleeve_type", "collar": "collar_type",
                       "lapel": "lapel_type", "pocket": "pocket_type"}

# Shares from task_specs.md. Open (20) and why (15) are left to the teacher,
# so only these three are balanced here, against each other.
TARGET = {"closed": 30, "yesno": 20, "comparative": 15}

# Garment nouns that always take a plural verb.
PLURAL_ONLY = {"pants", "shorts", "tights", "glasses", "leggings", "jeans"}

# Attribute names the ontology spells differently from how an answer should read.
PRETTY_OVERRIDES = {"wrapping": "wrap opening", "basque (wasitline)": "basque waistline"}

# "Is the shirt stripe" is not English either; patterns that have an adjective.
PATTERN_ADJECTIVES = {"stripe": "striped", "check": "checked", "dot": "dotted", "floral": "floral",
                      "geometric": "geometric", "abstract": "abstract", "camouflage": "camouflaged",
                      "paisley": "paisley", "argyle": "argyle", "chevron": "chevron-patterned"}

# "the skirt has pleat" is not English; these are the noun forms used in the
# yes/no statements for the finishing group.
FINISHING_PHRASES = {
    "pleat": "pleats", "slit": "a slit", "cutout": "cutouts", "lining": "a lining",
    "cut-off": "a cut-off edge", "cropped": "a cropped cut", "distressed": "distressing",
    "frayed": "fraying", "embossed": "embossing", "printed": "a print", "ruched": "ruching",
    "quilted": "quilting", "perforated": "perforations", "tiered": "tiers",
    "burnout": "a burnout finish",
}

CLOSED_QUESTIONS = {
    "nickname": ["What type of {noun} {is} {this}?", "What kind of {noun} {is} shown here?",
                 "Which style of {noun} {is} {this}?"],
    "silhouette": ["What is the silhouette of {cat}?", "How would you describe the cut of {cat}?",
                   "What silhouette {does} {cat} have?"],
    "waistline": ["Where does the waistline of {cat} sit?", "What is the waistline of {cat}?",
                  "What kind of waist {does} {cat} have?"],
    "hem_length": ["What is the length of {cat}?", "How long {is} {cat}?",
                   "Where does the hem of {cat} fall?"],
    "sleeve_length": ["How long are the sleeves of {cat}?", "What is the sleeve length of {cat}?",
                      "What length are the sleeves on {cat}?"],
    "neckline": ["What is the neckline of {cat}?", "What kind of neckline {does} {cat} have?",
                 "What neckline type {does} {cat} have?"],
    "opening": ["How {does} {cat} fasten?", "What is the opening type of {cat}?",
                "What kind of closure {does} {cat} have?"],
    "material": ["What material {is} {cat} made of?", "What fabric or material {is} {cat}?",
                 "What {is} {cat} made from?"],
    "finishing": ["What finishing or construction detail {does} {cat} have?",
                  "Which textile finishing technique is used on {cat}?",
                  "What detailing {does} {cat} show?"],
    "pattern": ["What pattern {does} {cat} have?", "What is the pattern on {cat}?",
                "How is the fabric of {cat} patterned?"],
    "sleeve_type": ["What type of sleeves {does} {cat} have?", "What kind of sleeve is on {cat}?",
                    "How are the sleeves of {cat} cut?"],
    "collar_type": ["What type of collar {does} {cat} have?", "What kind of collar is on {cat}?",
                    "How would you describe the collar of {cat}?"],
    "lapel_type": ["What type of lapel {does} {cat} have?", "What kind of lapel is on {cat}?",
                   "How would you describe the lapels of {cat}?"],
    "pocket_type": ["What type of pockets {does} {cat} have?", "What kind of pocket is on {cat}?",
                    "How would you describe the pockets of {cat}?"],
}

HEM_QUESTIONS_SAME_ORIGIN = ["Which is longer, {a} or {b}?", "Which of the two is longer, {a} or {b}?",
                             "Which comes down lower, {a} or {b}?"]
# A jacket and a skirt start at different points on the body, so "longer" is
# ambiguous for them; only hem position is asked.
HEM_QUESTIONS_MIXED_ORIGIN = ["Which comes down lower, {a} or {b}?", "Which has the lower hemline, {a} or {b}?",
                              "Which reaches further down the body, {a} or {b}?"]
SLEEVE_QUESTIONS = ["Which has longer sleeves, {a} or {b}?", "Which of the two has the longer sleeves, {a} or {b}?",
                    "Which garment has longer sleeves, {a} or {b}?"]


def noun(cat):
    # "shirt, blouse" -> "shirt"; the first name is the common one.
    return cat["name"].split(", ")[0]


def plural(word):
    return word + ("es" if word.endswith(("s", "x", "ch", "sh")) else "s")


def article(phrase):
    # "an a-line", "a u-neck", "a one shoulder neckline"
    first = phrase.split()[0]
    if first[0] in "aeiou" and not first.startswith(("u-", "one", "uni")):
        return "an " + phrase
    return "a " + phrase


def part_kind_of_nickname(name):
    """A part nickname sitting directly on a garment annotation ("puff (sleeve)" on
    a dress) is still a question about the sleeves, not about the dress."""
    for kind in PART_NICKNAME_GROUP:
        if f"({kind})" in name or name.endswith(" " + kind):
            return kind
    return None


def pretty(attr, group):
    name = PRETTY_OVERRIDES.get(attr["name"], attr["name"])
    name = name.split(", ")[0]
    name = re.sub(r"\s*\(\s*(.*?)\s*\)", r" \1", name).strip()
    if group == "hem_length" and not name.endswith("length"):
        name += " length"
    if group == "sleeve_length":
        name = {"short length": "short", "three quarter length": "three-quarter"}.get(name, name)
    if group == "pattern" and name.endswith(" pattern"):
        name = name[: -len(" pattern")]
    return name


def describe(group, name):
    """How a garment with this attribute is stated, as (verb, rest): ("has", "a v-neck")
    reads as "the dress has a v-neck" and "does the dress have a v-neck"."""
    if group == "nickname":
        # "the pants are jeans" but "the dress is a tea dress"
        return "is", name if name.endswith("s") and not name.endswith("ss") else article(name)
    if group in ("sleeve_type", "pocket_type"):
        return "has", name + "s"
    if group in ("collar_type", "lapel_type", "waistline"):
        return "has", article(name)
    if group == "silhouette":
        return "has", article(name if name.endswith(" fit") else name + " silhouette")
    if group == "hem_length":
        return "is", name
    if group == "sleeve_length":
        return ("is", "sleeveless") if name == "sleeveless" else ("has", name + " sleeves")
    if group == "neckline":
        if name == "collarless":
            return "is", "collarless"
        return "has", article(name if "neck" in name else name + " neckline")
    if group == "opening":
        return ("has", article(name)) if name.endswith(" opening") else ("is", name)
    if group == "material":
        return "is", "made of " + name
    if group == "finishing":
        return "has", FINISHING_PHRASES.get(name, name)
    if group == "pattern":
        return ("is", "plain") if name == "plain" else ("has", article(name + " pattern"))
    return "is", name


def join(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def forms(many):
    return {"is": "are" if many else "is", "Is": "Are" if many else "Is",
            "has": "have" if many else "has",
            "does": "do" if many else "does", "Does": "Do" if many else "Does",
            "this": "these" if many else "this"}


class Garment:
    def __init__(self, cat, annotation_ids, bbox):
        self.annotation_ids = annotation_ids
        self.cat = cat
        self.cat_id = cat["id"]
        self.bbox = bbox
        # Same-category instances in one image get merged into one Garment
        # when their labels agree, and then the question says "the shoes".
        self.merged = False
        # group -> {"attrs": [attribute dicts], "src_cat": id, "part_ids": [...]}
        self.groups = {}

    @property
    def many(self):
        return self.merged or noun(self.cat) in PLURAL_ONLY

    @property
    def phrase(self):
        word = noun(self.cat)
        if self.merged and word not in PLURAL_ONLY:
            word = plural(word)
        return "the " + word

    @property
    def noun(self):
        word = noun(self.cat)
        return plural(word) if self.merged and word not in PLURAL_ONLY else word

    def add(self, group, attr, src_cat, part_id=None):
        slot = self.groups.setdefault(group, {"attrs": [], "src_cat": src_cat, "part_ids": []})
        if attr["id"] not in [a["id"] for a in slot["attrs"]]:
            slot["attrs"].append(attr)
        if part_id is not None and part_id not in slot["part_ids"]:
            slot["part_ids"].append(part_id)


class Outfit(Garment):
    """Stand-in for an unattached neckline or collar: when a jacket is worn over a
    dress, the box test cannot say which garment the neckline belongs to, but
    with only one such part in the image the question is still answerable."""

    def __init__(self):
        self.annotation_ids = []
        self.cat = None
        self.cat_id = None
        self.bbox = None
        self.merged = False
        self.groups = {}

    many = False
    phrase = "the outfit"
    noun = "outfit"


class Ontology:
    def __init__(self, data):
        self.cats = {c["id"]: c for c in data["categories"]}
        self.attrs = {a["id"]: a for a in data["attributes"]}
        self.group = {}
        self.unknown_supercategories = set()
        self.unplaced_lengths = []
        for attr in data["attributes"]:
            super_ = attr["supercategory"]
            if super_ == "length":
                if attr["name"] in SLEEVE_ORDER:
                    self.group[attr["id"]] = "sleeve_length"
                elif attr["name"] in HEM_ORDER:
                    self.group[attr["id"]] = "hem_length"
                else:
                    self.group[attr["id"]] = None
                    self.unplaced_lengths.append(attr["name"])
            else:
                if super_ not in GROUP_OF_SUPERCATEGORY:
                    self.unknown_supercategories.add(super_)
                self.group[attr["id"]] = GROUP_OF_SUPERCATEGORY.get(super_, super_)

    def is_part(self, cat_id):
        return self.cats[cat_id]["supercategory"] in PART_SUPERCATEGORIES

    def same_as(self, data):
        return ({c["id"]: c["name"] for c in data["categories"]} == {k: v["name"] for k, v in self.cats.items()}
                and {a["id"]: a["name"] for a in data["attributes"]} == {k: v["name"] for k, v in self.attrs.items()})


class Counts:
    """Attribute frequencies used to pick hard negatives: how often each attribute
    occurs on each category, and how often two attributes occur on the same
    annotation. This is the POPE idea from the evaluation notes, applied to
    attributes instead of objects."""

    def __init__(self, onto):
        self.onto = onto
        self.by_cat = collections.defaultdict(collections.Counter)
        self.cooc = collections.defaultdict(collections.Counter)
        self.pools = {}

    def add(self, ann):
        ids = ann["attribute_ids"]
        self.by_cat[ann["category_id"]].update(ids)
        for a in ids:
            for b in ids:
                if a != b:
                    self.cooc[a][b] += 1

    def pool(self, cat_id, group):
        """Attributes of this group ever seen on this category, with their counts."""
        if (cat_id, group) not in self.pools:
            self.pools[(cat_id, group)] = [(attr_id, n) for attr_id, n in sorted(self.by_cat[cat_id].items())
                                           if self.onto.group[attr_id] == group]
        return self.pools[(cat_id, group)]


def bbox_from_polygons(seg):
    if not isinstance(seg, list) or not seg or not isinstance(seg[0], list):
        return None
    xs = [v for poly in seg for v in poly[0::2]]
    ys = [v for poly in seg for v in poly[1::2]]
    return [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)]


def contains(host, part):
    if host is None or part is None or part[2] <= 0 or part[3] <= 0:
        return False
    hx, hy, hw, hh = host
    px, py, pw, ph = part
    cx, cy = px + pw / 2, py + ph / 2
    if not (hx <= cx <= hx + hw and hy <= cy <= hy + hh):
        return False
    overlap_w = max(0, min(hx + hw, px + pw) - max(hx, px))
    overlap_h = max(0, min(hy + hh, py + ph) - max(hy, py))
    return overlap_w * overlap_h >= 0.8 * pw * ph


def load(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    # Polygons are most of the file and only needed when bbox is missing.
    for ann in data["annotations"]:
        if "bbox" not in ann:
            ann["bbox"] = bbox_from_polygons(ann.get("segmentation"))
        ann.pop("segmentation", None)
    return data


def garments_of(image_anns, onto):
    mains, parts = [], []
    for ann in image_anns:
        if ann.get("iscrowd"):
            continue
        cat = onto.cats[ann["category_id"]]
        if onto.is_part(cat["id"]):
            if noun(cat) in PART_HOSTS:
                parts.append(ann)
            continue
        garment = Garment(cat, [ann["id"]], ann["bbox"])
        for attr_id in ann["attribute_ids"]:
            attr = onto.attrs[attr_id]
            group = onto.group[attr_id]
            if group == "nickname" and part_kind_of_nickname(attr["name"]):
                group = PART_NICKNAME_GROUP[part_kind_of_nickname(attr["name"])]
            if group is not None:
                garment.add(group, attr, cat["id"])
        mains.append(garment)

    loose = collections.defaultdict(list)
    for part in parts:
        kind = noun(onto.cats[part["category_id"]])
        hosts = [g for g in mains
                 if g.cat["supercategory"] in PART_HOSTS[kind] and contains(g.bbox, part["bbox"])]
        if len(hosts) == 1:
            attach(hosts[0], part, kind, onto)
        elif len(hosts) > 1 and kind in ("neckline", "collar"):
            loose[kind].append(part)

    outfit = Outfit()
    for kind, kind_parts in loose.items():
        # Only safe when the image has exactly one part of this kind at all.
        if len(kind_parts) == 1 and sum(noun(onto.cats[p["category_id"]]) == kind for p in parts) == 1:
            attach(outfit, kind_parts[0], kind, onto)

    return merge_same_category(mains) + ([outfit] if outfit.groups else [])


def attach(garment, part, kind, onto):
    for attr_id in part["attribute_ids"]:
        attr = onto.attrs[attr_id]
        group = onto.group[attr_id]
        if group == "nickname":
            group = PART_NICKNAME_GROUP.get(kind)
        elif group == "sleeve_length" and kind != "sleeve":
            group = None
        elif group not in ("neckline", "sleeve_length"):
            # A fur collar or a pleated pocket is a question about the part,
            # not the garment; not asked.
            group = None
        if group is not None:
            garment.add(group, attr, part["category_id"], part["id"])


def merge_same_category(garments):
    by_cat = collections.defaultdict(list)
    for g in garments:
        by_cat[g.cat_id].append(g)
    out = []
    for cat_id, group in by_cat.items():
        if len(group) == 1:
            out.append(group[0])
            continue
        # Two shoes with the same labels can be asked about as "the shoes";
        # two dresses with different necklines cannot be told apart in text,
        # so that category is dropped for this image.
        merged = Garment(group[0].cat, [a for g in group for a in g.annotation_ids], None)
        merged.merged = True
        for name in group[0].groups:
            ids = [sorted(a["id"] for a in g.groups[name]["attrs"]) if name in g.groups else None for g in group]
            if all(x == ids[0] for x in ids):
                merged.groups[name] = {"attrs": list(group[0].groups[name]["attrs"]),
                                       "src_cat": group[0].groups[name]["src_cat"],
                                       "part_ids": [p for g in group for p in g.groups[name]["part_ids"]]}
        if merged.groups:
            out.append(merged)
    return out


def sample_negative(garment, group, slot, onto, counts, rng):
    true_ids = {a["id"] for a in slot["attrs"]}
    all_true = {a["id"] for s in garment.groups.values() for a in s["attrs"]}
    pool, weights = [], []
    # The pool is keyed by the attribute's own group (sleeve nicknames are
    # still "nickname" there) and by the annotation the label sat on, so
    # sleeve types are drawn from what sleeves get labelled with.
    for attr_id, n in counts.pool(slot["src_cat"], onto.group[slot["attrs"][0]["id"]]):
        if attr_id in true_ids:
            continue
        if onto.group[attr_id] == "nickname":
            kind = part_kind_of_nickname(onto.attrs[attr_id]["name"])
            if PART_NICKNAME_GROUP.get(kind, "nickname") != group:
                continue
        pool.append(attr_id)
        # Frequent on this category, or often seen together with what the
        # garment actually has, so the negative is a plausible one.
        weights.append(1 + n + sum(counts.cooc[attr_id][t] for t in all_true))
    if not pool:
        return None
    return onto.attrs[rng.choices(pool, weights)[0]]


def statement(garment, group, attrs):
    f = forms(garment.many)
    if group not in CLOSED_QUESTIONS:
        return f"the {group} of {garment.phrase} {f['is']} {join(pretty(a, group) for a in attrs)}"
    if group == "material":
        return f"{garment.phrase} {f['is']} made of {join(pretty(a, group) for a in attrs)}"
    by_verb = collections.OrderedDict()
    for a in attrs:
        verb, rest = describe(group, pretty(a, group))
        by_verb.setdefault(verb, []).append(rest)
    return garment.phrase + " " + " and ".join(f"{f[verb]} {join(rests)}" for verb, rests in by_verb.items())


def yesno_question(garment, group, attr, rng):
    f = forms(garment.many)
    name = pretty(attr, group)
    cat = garment.phrase
    if group not in CLOSED_QUESTIONS:
        return f"{f['Is']} the {group} of {cat} {name}?"
    verb, rest = describe(group, name)
    options = [f"{f['Does']} {cat} have {rest}?" if verb == "has" else f"{f['Is']} {cat} {rest}?"]
    if group == "nickname":
        options.append(f"Would you describe {cat} as {rest}?")
    elif group == "silhouette" and not name.endswith(" fit"):
        options.append(f"Is the cut of {cat} {name}?")
    elif group == "waistline":
        options.append(f"Is the waistline of {cat} {name.replace(' waistline', '').replace(' waist', '')}?")
    elif group == "hem_length":
        options.append(f"Is the hem of {cat} {name}?")
    elif group == "sleeve_length":
        options.append(f"{f['Is']} {cat} without sleeves?" if name == "sleeveless" else f"Are the sleeves of {cat} {name}?")
    elif group == "neckline" and name != "collarless":
        options.append(f"Is the neckline of {cat} {rest}?")
    elif group == "material":
        options.append(f"{f['Is']} {cat} {name}?")
    elif group == "pattern":
        if name == "plain":
            options.append(f"{f['Is']} {cat} plain, with no pattern?")
        elif name in PATTERN_ADJECTIVES:
            options.append(f"{f['Is']} {cat} {PATTERN_ADJECTIVES[name]}?")
        else:
            options.append(f"Is the pattern on {cat} {name}?")
    elif group == "sleeve_type":
        options.append(f"Are the sleeves of {cat} {name.replace(' sleeve', '')}?")
    elif group in ("collar_type", "lapel_type"):
        options.append(f"Is the {group.split('_')[0]} of {cat} {rest}?")
    elif group == "pocket_type":
        options.append(f"Are the pockets on {cat} {rest}?")
    return rng.choice(options)


def closed_question(garment, group, rng):
    f = forms(garment.many)
    templates = CLOSED_QUESTIONS.get(group, ["What is the {group} of {cat}?"])
    return rng.choice(templates).format(cat=garment.phrase, noun=garment.noun, group=group, **f)


def capitalise(text):
    return text[0].upper() + text[1:]


def base_meta(garment, group, slot):
    attrs = slot["attrs"]
    return {
        "image_id": None,
        "question_type": None,
        "group": group,
        "supercategory": "|".join(sorted({a["supercategory"] for a in attrs})),
        "category": noun(garment.cat) if garment.cat else None,
        "category_id": garment.cat_id,
        "annotation_ids": list(garment.annotation_ids),
        "part_annotation_ids": list(slot["part_ids"]),
        "attribute_ids": [a["id"] for a in attrs],
        "attribute_names": [a["name"] for a in attrs],
    }


def candidates_for(garment, onto, counts, rng):
    out = []
    for group, slot in sorted(garment.groups.items()):
        attrs = slot["attrs"]
        key = (tuple(garment.annotation_ids) or ("outfit",), group)

        meta = base_meta(garment, group, slot)
        meta["question_type"] = "closed"
        meta["answer"] = join(pretty(a, group) for a in attrs)
        out.append(("closed", key, closed_question(garment, group, rng), capitalise(meta["answer"]) + ".", meta))

        asked = rng.choice(attrs)
        meta = base_meta(garment, group, slot)
        meta["question_type"] = "yesno_pos"
        meta["answer"] = "yes"
        meta["asked_attribute_id"] = asked["id"]
        out.append(("yesno", key, yesno_question(garment, group, asked, rng),
                    "Yes, " + statement(garment, group, [asked]) + ".", meta))

        distractor = sample_negative(garment, group, slot, onto, counts, rng)
        if distractor is not None:
            meta = base_meta(garment, group, slot)
            meta["question_type"] = "yesno_neg"
            meta["answer"] = "no"
            meta["distractor_id"] = distractor["id"]
            meta["distractor_name"] = distractor["name"]
            out.append(("yesno", key, yesno_question(garment, group, distractor, rng),
                        "No, " + statement(garment, group, attrs) + ".", meta))
    return out


def single_ordered(garment, group, order):
    slot = garment.groups.get(group)
    if slot is None or len(slot["attrs"]) != 1 or slot["attrs"][0]["name"] not in order:
        return None
    return slot["attrs"][0]


def comparatives_for(garments, rng):
    singles = [g for g in garments if g.cat is not None and not g.merged]
    out = []
    for a, b in itertools.combinations(singles, 2):
        if a.cat_id == b.cat_id:
            continue
        for group, order in (("hem_length", HEM_ORDER), ("sleeve_length", SLEEVE_ORDER)):
            la, lb = single_ordered(a, group, order), single_ordered(b, group, order)
            if la is None or lb is None:
                continue
            if abs(order.index(la["name"]) - order.index(lb["name"])) < MIN_LENGTH_GAP:
                continue
            zones = {a.cat["supercategory"], b.cat["supercategory"]}
            if group == "sleeve_length" and not zones <= {"upperbody", "wholebody"}:
                continue
            if group == "hem_length" and not zones <= {"upperbody", "wholebody", "lowerbody"}:
                continue
            longer, shorter = (a, b) if order.index(la["name"]) > order.index(lb["name"]) else (b, a)
            long_attr, short_attr = (la, lb) if longer is a else (lb, la)
            first, second = (a, b) if rng.random() < 0.5 else (b, a)
            if group == "hem_length":
                same_origin = zones <= {"upperbody", "wholebody"} or zones == {"lowerbody"}
                templates = HEM_QUESTIONS_SAME_ORIGIN if same_origin else HEM_QUESTIONS_MIXED_ORIGIN
                fs = forms(shorter.many)
                answer = (f"{capitalise(longer.phrase)}. {'They are' if longer.many else 'It is'} "
                          f"{pretty(long_attr, group)}, while {shorter.phrase} {fs['is']} {pretty(short_attr, group)}.")
            else:
                templates = SLEEVE_QUESTIONS
                _, short_rest = describe(group, pretty(short_attr, group))
                fs = forms(shorter.many)
                tail = f"{shorter.phrase} {fs['is']} sleeveless" if short_attr["name"] == "sleeveless" \
                    else f"{shorter.phrase} {fs['has']} {short_rest}"
                answer = (f"{capitalise(longer.phrase)}. Its sleeves are {pretty(long_attr, group)}, while {tail}.")
            question = rng.choice(templates).format(a=first.phrase, b=second.phrase)
            meta = {
                "image_id": None,
                "question_type": "comparative",
                "group": group,
                "supercategory": la["supercategory"],
                "category": noun(longer.cat),
                "category_id": longer.cat_id,
                "categories": [noun(first.cat), noun(second.cat)],
                "annotation_ids": [first.annotation_ids[0], second.annotation_ids[0]],
                "attribute_ids": [la["id"] if first is a else lb["id"], lb["id"] if first is a else la["id"]],
                "attribute_names": [la["name"] if first is a else lb["name"], lb["name"] if first is a else la["name"]],
                "answer": noun(longer.cat),
            }
            key = ("cmp", tuple(sorted(a.annotation_ids + b.annotation_ids)), group)
            out.append(("comparative", key, question, answer, meta))
    return out


class Picker:
    """Keeps the running mix of question types close to TARGET. Each image offers
    its candidates; the type furthest below its target share goes first."""

    def __init__(self, rng, per_image):
        self.rng = rng
        self.per_image = per_image
        self.count = collections.Counter()
        self.subtype = collections.Counter()

    def pick(self, candidates):
        self.rng.shuffle(candidates)
        chosen = []
        while len(chosen) < self.per_image and candidates:
            total = sum(self.count.values()) or 1
            available = {c[0] for c in candidates}
            share = sum(TARGET.values())
            kind = max(available, key=lambda t: (TARGET[t] / share - self.count[t] / total, t))
            pool = [c for c in candidates if c[0] == kind]
            if kind == "yesno":
                # Keep positives and negatives balanced, as POPE does.
                want = "yesno_pos" if self.subtype["yesno_pos"] <= self.subtype["yesno_neg"] else "yesno_neg"
                preferred = [c for c in pool if c[4]["question_type"] == want]
                pool = preferred or pool
            pick = pool[0]
            chosen.append(pick)
            self.count[kind] += 1
            self.subtype[pick[4]["question_type"]] += 1
            # One question per garment and attribute group per image, so a
            # closed question and its yes/no twin never both appear.
            candidates = [c for c in candidates if c[1] != pick[1]]
        return chosen


def split_of(image_id):
    # Hash of the image id, not of the file name, so the split survives any
    # renaming of the images. Fashionpedia has no product ids to split on.
    bucket = int(hashlib.sha1(str(image_id).encode()).hexdigest(), 16) % 100
    return "train" if bucket < 80 else "val" if bucket < 90 else "test"


def convert(data, onto, counts, image_root, rng, per_image, route):
    """Yield (split name, record) for every question built from one annotation file."""
    anns_by_image = collections.defaultdict(list)
    for ann in data["annotations"]:
        anns_by_image[ann["image_id"]].append(ann)
    images = {im["id"]: im for im in data["images"]}
    picker = Picker(rng, per_image)

    for image_id in sorted(anns_by_image):
        image = images[image_id]
        garments = garments_of(sorted(anns_by_image[image_id], key=lambda a: a["id"]), onto)
        candidates = []
        for g in garments:
            candidates.extend(candidates_for(g, onto, counts, rng))
        candidates.extend(comparatives_for(garments, rng))
        for kind, key, question, answer, meta in picker.pick(candidates):
            meta["image_id"] = image_id
            record = {
                "messages": [{"role": "user", "content": "<image>" + question},
                             {"role": "assistant", "content": answer}],
                "images": [f"{image_root}/{image['file_name']}"],
                "task": "vqa",
                "source": "fashionpedia",
                "meta": meta,
            }
            yield route(image_id), record


def report(name, records):
    types = collections.Counter(r["meta"]["question_type"] for r in records)
    groups = collections.Counter(r["meta"]["group"] for r in records)
    n = len(records)
    print(f"wrote {n:,} rows to {name}")
    if n:
        print("  types:  " + ", ".join(f"{t} {c:,} ({100 * c / n:.0f}%)" for t, c in sorted(types.items())))
        print("  groups: " + ", ".join(f"{g} {c:,}" for g, c in groups.most_common()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--annotations", nargs="*", default=[], help="instances_attributes json files, split 80/10/10 by image id")
    ap.add_argument("--held-out", nargs="*", default=[], help="instances_attributes json files kept whole as test_official")
    ap.add_argument("--image-root-name", default="fashionpedia/train")
    ap.add_argument("--held-out-image-root-name", default="fashionpedia/test")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-image", type=int, default=4)
    args = ap.parse_args()
    if not args.annotations and not args.held_out:
        ap.error("give --annotations and/or --held-out")

    loaded = []
    onto = counts = None
    for path in args.annotations + args.held_out:
        data = load(path)
        print(f"read {path}: {len(data['images']):,} images, {len(data['annotations']):,} annotations, "
              f"{len(data['categories'])} categories, {len(data['attributes'])} attributes")
        if onto is None:
            onto = Ontology(data)
            counts = Counts(onto)
        elif not onto.same_as(data):
            raise SystemExit(f"{path} has a different category or attribute list than the first file")
        for ann in data["annotations"]:
            counts.add(ann)
        loaded.append(data)

    supers = collections.Counter(a["supercategory"] for a in onto.attrs.values())
    print("attribute supercategories: " + ", ".join(f"{s} ({n})" for s, n in supers.most_common()))
    if onto.unknown_supercategories:
        print("WARNING no phrasing for supercategories " + ", ".join(sorted(onto.unknown_supercategories))
              + "; they get a generic 'What is the X of the Y' question")
    if onto.unplaced_lengths:
        print("WARNING length attributes not in HEM_ORDER or SLEEVE_ORDER, skipped: " + ", ".join(onto.unplaced_lengths))
    known = {a["name"] for a in onto.attrs.values()}
    missing = [n for n in HEM_ORDER + SLEEVE_ORDER if n not in known]
    if missing:
        print("WARNING length names in the order tables but not in the file: " + ", ".join(missing))

    rng = random.Random(args.seed)
    os.makedirs(args.out, exist_ok=True)
    outputs = collections.defaultdict(list)
    for data in loaded[: len(args.annotations)]:
        for split, record in convert(data, onto, counts, args.image_root_name, rng, args.per_image, split_of):
            outputs[split].append(record)
    for data in loaded[len(args.annotations):]:
        for split, record in convert(data, onto, counts, args.held_out_image_root_name, rng, args.per_image,
                                     lambda image_id: "test_official"):
            outputs[split].append(record)

    names = ["train", "val", "test"] if args.annotations else []
    if args.held_out:
        names.append("test_official")
    for name in names:
        path = os.path.join(args.out, name + ".jsonl")
        with open(path, "w", encoding="utf-8") as f:
            for record in outputs[name]:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        report(path, outputs[name])


if __name__ == "__main__":
    main()
