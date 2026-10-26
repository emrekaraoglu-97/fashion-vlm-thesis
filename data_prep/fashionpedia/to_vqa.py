#!/usr/bin/env python3
"""Fashionpedia attribute annotations -> closed-form VQA JSONL.

usage: to_vqa.py --annotations instances_attributes_train2020.json \
                 --held-out instances_attributes_val2020.json \
                 --out datasets/processed/vqa [--seed 0] [--per-image 4]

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
# comparative questions use that order. "above-the-hip" is the commonest hem
# label of all (tops and jackets) and was not in the 2019 draft I wrote the
# first version against.
HEM_ORDER = ["above-the-hip (length)", "hip (length)", "micro (length)", "mini (length)",
             "above-the-knee (length)", "knee (length)", "below the knee (length)", "midi",
             "maxi (length)", "floor (length)"]
SLEEVE_ORDER = ["sleeveless", "short (length)", "elbow-length", "three quarter (length)", "wrist-length"]

# Two garments are only compared when their lengths are at least this many
# steps apart, so "maxi versus floor" and "micro versus mini" never come up.
MIN_LENGTH_GAP = 2

# A comparison is only worth asking when either garment can win. In the
# training file the pants are longer than the top in 4,096 pairs out of
# 4,096 and the skirt comes down lower than the jacket in 654 out of 654, so
# those would only teach the prior. A category pair is asked when the less
# common outcome is at least this share of its cases, counted over the whole
# annotation set before any question is written.
MIN_MINORITY_SHARE = 0.1

# JSON attribute supercategory -> question group. The release has no textile
# material family at all (the knit, woven and crochet attributes of the 2019
# draft are simply absent, ids 235 to 280 are unused), so "material" here
# means the non-textile things on a garment: metal, plastic, gems, fur, and
# the leather subtypes, which sit under their own level-2 supercategory. The
# animal prints are level 2 under textile pattern and fold into pattern.
GROUP_OF_SUPERCATEGORY = {
    "nickname": "nickname",
    "silhouette": "silhouette",
    "waistline": "waistline",
    "neckline type": "neckline",
    "opening type": "opening",
    "non-textile material type": "material",
    "leather": "material",
    "textile finishing, manufacturing techniques": "finishing",
    "textile pattern": "pattern",
    "animal": "pattern",
}

# The silhouette supercategory mixes three different things: whether the
# garment is symmetrical, how it fits, and its actual shape. Asked as one
# group the answer came out as "regular fit and symmetrical", and a negative
# drawn across the three ("does the dress have a symmetrical silhouette", "no,
# it is a-line") was often simply wrong, since an a-line dress is symmetrical
# too. So they are three groups. Symmetry gets yes/no questions only; with
# two labels a closed question would be the same thing in a worse form.
SYMMETRY = {"asymmetrical", "symmetrical"}
FIT = {"curved (fit)", "tight (fit)", "regular (fit)", "loose (fit)", "oversized", "baggy"}

# Four groups have an explicit "nothing here" label, and "symmetrical" is the
# same thing for symmetry: the absence of the one feature worth asking about.
# These are never asked about ("does the dress have no waistline" is not a
# question), but a garment that carries one is the safest possible source of
# a negative, because the annotator looked at the group and found nothing.
# The value is how the label reads as the true answer to such a negative.
NONE_LABELS = {
    "no waistline": ("has", "no waistline"),
    "no opening": ("has", "no visible opening"),
    "no non-textile material": ("is", "made of fabric only"),
    "no special manufacturing technique": ("has", "no special finishing"),
    "symmetrical": ("is", "symmetrical"),
}

# "plain (pattern)" is different: "what pattern does the dress have" with the
# answer "plain" is a fair question, so it is asked. But 790 garments carry
# plain next to a real pattern (the annotator marked the background and then
# the print), and there the real pattern wins.
BACKGROUND_LABELS = {"plain (pattern)"}

# Labels that are not asked about at all. A lining is inside the garment and
# only shows when a jacket hangs open, so "does the jacket have a lining" is
# unanswerable from most images, and the absence label on a closed jacket
# does not mean it is unlined.
NOT_ASKED = {"lining"}

# Nickname attributes on a part ("set-in sleeve", "peter pan (collar)")
# become a question about that part of the garment.
PART_NICKNAME_GROUP = {"sleeve": "sleeve_type", "collar": "collar_type",
                       "lapel": "lapel_type", "pocket": "pocket_type"}

# Shares from task_specs.md. Open (20) and why (15) are left to the teacher,
# so only these three are balanced here, against each other.
TARGET = {"closed": 30, "yesno": 20, "comparative": 15}

# Garment nouns that always take a plural verb.
PLURAL_ONLY = {"pants", "shorts", "tights", "glasses", "leggings", "jeans"}

# Attribute names the ontology spells differently from how an answer should
# read. "cheongsams" and "jodhpur" are the wrong number for their garment
# ("the dress is a cheongsam", "the pants are jodhpurs"), "letters, numbers"
# is one label and not two synonyms, so it must not be cut at the comma.
PRETTY_OVERRIDES = {
    "wrapping": "wrap opening", "basque (wasitline)": "basque waistline",
    "cheongsams": "cheongsam", "jodhpur": "jodhpurs", "hip-huggers (pants)": "hip-huggers",
    "lace up": "lace-up", "letters, numbers": "letters or numbers",
}

# How a pattern label reads as an answer: "stripes" rather than "stripe", and
# the animals are prints.
PATTERN_NOUNS = {"stripe": "stripes", "check": "checks", "dot": "dots", "cartoon": "cartoon print",
                 "leopard": "leopard print", "snakeskin": "snakeskin print", "cheetah": "cheetah print",
                 "peacock": "peacock print", "zebra": "zebra print", "giraffe": "giraffe print"}
# ... and how it reads after "the dress has a".
PATTERN_PHRASES = {"stripes": "striped pattern", "checks": "checked pattern", "dots": "dotted pattern"}
# "Is the shirt stripes" is not English either; patterns that have an adjective.
PATTERN_ADJECTIVES = {"stripes": "striped", "checks": "checked", "dots": "dotted", "floral": "floral",
                      "geometric": "geometric", "abstract": "abstract", "camouflage": "camouflaged",
                      "paisley": "paisley", "argyle": "argyle", "chevron": "chevron-patterned"}

# The finishing labels are a mix of adjectives ("ruched") and nouns ("pleat").
# Answers use one noun form each, and the statements add an article where
# one is needed ("the dress has a slit", "the dress has pleats").
FINISHING_NOUNS = {"distressed": "distressing", "washed": "washed finish", "embossed": "embossing",
                   "frayed": "fraying", "printed": "print", "ruched": "ruching", "quilted": "quilting",
                   "pleat": "pleats", "tiered": "tiers", "cutout": "cutouts", "perforated": "perforations",
                   "applique": "appliques", "bead": "beading", "rivet": "rivets", "sequin": "sequins"}
FINISHING_PHRASES = {"burnout": "a burnout finish", "washed finish": "a washed finish", "print": "a print",
                     "slit": "a slit"}

# Non-textile materials are things on the garment (metal rivets, plastic
# buttons, a fur collar), not what it is made of: "plastic" sits on 1,454
# dresses in the training file. So the questions ask what is on the garment.
MATERIAL_NOUNS = {"gem": "gems", "feather": "feathers", "crocodile": "crocodile leather"}
MATERIAL_PLURALS = {"gems", "feathers"}

CLOSED_QUESTIONS = {
    "nickname": ["What type of {noun} {is} {this}?", "What kind of {noun} {is} shown here?",
                 "Which style of {noun} {is} {this}?"],
    "silhouette": ["What is the silhouette of {cat}?", "How would you describe the cut of {cat}?",
                   "What silhouette {does} {cat} have?"],
    "fit": ["How {does} {cat} fit?", "What is the fit of {cat}?", "How tight or loose {is} {cat}?"],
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
    "material": ["What non-fabric material {does} {cat} have?",
                 "Which material other than fabric is used on {cat}?",
                 "What non-textile material is visible on {cat}?"],
    "finishing": ["What finishing or construction detail {does} {cat} have?",
                  "What fabric treatment or detailing {does} {cat} show?",
                  "Which finishing details {does} {cat} have?"],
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


def group_of(attr):
    name, super_ = attr["name"], attr["supercategory"]
    if name in NOT_ASKED:
        return None
    if super_ == "length":
        return "sleeve_length" if name in SLEEVE_ORDER else "hem_length" if name in HEM_ORDER else None
    if super_ == "silhouette":
        return "symmetry" if name in SYMMETRY else "fit" if name in FIT else "silhouette"
    return GROUP_OF_SUPERCATEGORY.get(super_)


def pretty(attr, group):
    name = PRETTY_OVERRIDES.get(attr["name"], attr["name"])
    name = name.split(", ")[0]
    # "applique(a)" is the finishing attribute, as opposed to the applique
    # part category of the same name.
    name = re.sub(r"\(a\)$", "", name)
    name = re.sub(r"\s*\(\s*(.*?)\s*\)", r" \1", name).strip()
    if group == "hem_length" and not name.endswith("length"):
        name += " length"
    if group == "sleeve_length":
        name = {"short length": "short", "three quarter length": "three-quarter"}.get(name, name)
    if group == "fit" and name.endswith(" fit"):
        name = name[: -len(" fit")]
    if group == "pattern":
        if name.endswith(" pattern"):
            name = name[: -len(" pattern")]
        name = PATTERN_NOUNS.get(name, name)
    if group == "finishing":
        name = FINISHING_NOUNS.get(name, name)
    if group == "material":
        name = MATERIAL_NOUNS.get(name, name)
    return name


def describe(group, name, f):
    """How a garment with this attribute is stated, as (verb, rest): ("has", "a v-neck")
    reads as "the dress has a v-neck" and "does the dress have a v-neck". f is the
    forms() dict, for "on it" against "on them"."""
    if name in NONE_LABELS:
        return NONE_LABELS[name]
    if group == "nickname":
        # "the pants are jeans" but "the dress is a tea dress", and two
        # merged dresses "are sheath dresses"
        if name.endswith("s") and not name.endswith("ss"):
            return "is", name
        return "is", plural(name) if f["merged"] else article(name)
    if group in ("sleeve_type", "pocket_type"):
        return "has", name + "s"
    if group in ("collar_type", "lapel_type", "waistline"):
        return "has", article(name)
    if group == "symmetry":
        return "is", name
    if group == "fit":
        return "has", article(name + " fit")
    if group == "silhouette":
        return "has", article(name + " silhouette")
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
        # "on it" is added by the caller, once, so two materials do not read
        # "metal on it and gems on it".
        return "has", name
    if group == "finishing":
        return "has", FINISHING_PHRASES.get(name, name)
    if group == "pattern":
        if name == "plain":
            return "is", "plain"
        if name == "letters or numbers":
            return "has", f"letters or numbers on {f['them']}"
        return "has", article(PATTERN_PHRASES.get(name, name if name.endswith(" print") else name + " pattern"))
    raise ValueError(f"no phrasing for group {group}")


def join(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def forms(many, merged=False):
    return {"is": "are" if many else "is", "Is": "Are" if many else "Is",
            "has": "have" if many else "has",
            "does": "do" if many else "does", "Does": "Do" if many else "Does",
            "this": "these" if many else "this", "them": "them" if many else "it",
            "merged": merged}


class Garment:
    def __init__(self, cat, annotation_ids, bbox):
        self.annotation_ids = annotation_ids
        self.cat = cat
        self.cat_id = cat["id"]
        self.bbox = bbox
        # Same-category instances in one image get merged into one Garment
        # when their labels agree, and then the question says "the dresses".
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
        self.group = {a["id"]: group_of(a) for a in data["attributes"]}
        self.unknown_supercategories = {a["supercategory"] for a in data["attributes"]
                                        if a["supercategory"] not in GROUP_OF_SUPERCATEGORY
                                        and a["supercategory"] != "length"}
        self.unplaced_lengths = [a["name"] for a in data["attributes"]
                                 if a["supercategory"] == "length" and self.group[a["id"]] is None]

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
        # Co-occurrence is counted within a category. Counted across all of
        # them, "maxi" rode in on its co-occurrence with "symmetrical" on
        # dresses and "is the top maxi length" was asked a hundred times
        # although one top in the whole file is labelled maxi.
        self.cooc = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
        self.pools = {}

    def add(self, ann):
        ids = ann["attribute_ids"]
        self.by_cat[ann["category_id"]].update(ids)
        cooc = self.cooc[ann["category_id"]]
        for a in ids:
            for b in ids:
                if a != b:
                    cooc[a][b] += 1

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
        # Two dresses with the same labels can be asked about as "the
        # dresses"; two with different necklines cannot be told apart in
        # text, so that group is dropped for this image.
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
    order = {"hem_length": HEM_ORDER, "sleeve_length": SLEEVE_ORDER}.get(group)
    for attr_id, n in counts.pool(slot["src_cat"], onto.group[slot["attrs"][0]["id"]]):
        if attr_id in true_ids or onto.attrs[attr_id]["name"] in NONE_LABELS:
            continue
        if order is not None and any(abs(order.index(onto.attrs[attr_id]["name"]) - order.index(a["name"])) < MIN_LENGTH_GAP
                                     for a in slot["attrs"]):
            # "Is the top above-the-hip length? No, it is hip length" is a
            # distinction the annotators themselves are not consistent on;
            # the same gap as the comparatives applies.
            continue
        if onto.group[attr_id] == "nickname":
            kind = part_kind_of_nickname(onto.attrs[attr_id]["name"])
            if PART_NICKNAME_GROUP.get(kind, "nickname") != group:
                continue
        pool.append(attr_id)
        # Frequent on this category, or often seen together with what the
        # garment actually has, so the negative is a plausible one.
        weights.append(1 + n + sum(counts.cooc[slot["src_cat"]][attr_id][t] for t in all_true))
    if not pool:
        return None
    return onto.attrs[rng.choices(pool, weights)[0]]


def statement(garment, group, attrs):
    f = forms(garment.many, garment.merged)
    by_verb = collections.OrderedDict()
    for a in attrs:
        verb, rest = describe(group, pretty(a, group), f)
        by_verb.setdefault(verb, []).append(rest)
    if group == "material" and "has" in by_verb:
        by_verb["has"] = [join(by_verb["has"]) + f" on {f['them']}"]
    return garment.phrase + " " + " and ".join(f"{f[verb]} {join(rests)}" for verb, rests in by_verb.items())


def yesno_question(garment, group, attr, rng):
    f = forms(garment.many, garment.merged)
    name = pretty(attr, group)
    cat = garment.phrase
    verb, rest = describe(group, name, f)
    if group == "material":
        rest += f" on {f['them']}"
    options = [f"{f['Does']} {cat} have {rest}?" if verb == "has" else f"{f['Is']} {cat} {rest}?"]
    if garment.merged:
        # "Is the neckline of the dresses a v-neck" is wrong and "are the
        # necklines of the dresses v-necks" is contorted; one phrasing is
        # enough for the few merged garments.
        return options[0]
    if group == "nickname":
        options.append(f"Would you describe {cat} as {rest}?")
    elif group == "silhouette":
        options.append(f"Is the cut of {cat} {name}?")
    elif group == "symmetry":
        options.append(f"{f['Is']} {cat} cut {name}ly?")
    elif group == "fit":
        options.append(f"Is the fit of {cat} {name}?")
    elif group == "waistline":
        options.append(f"Is the waistline of {cat} {name.replace(' waistline', '').replace(' waist', '')}?")
    elif group == "hem_length":
        options.append(f"Is the hem of {cat} {name}?")
    elif group == "sleeve_length":
        options.append(f"{f['Is']} {cat} without sleeves?" if name == "sleeveless" else f"Are the sleeves of {cat} {name}?")
    elif group == "neckline" and name != "collarless":
        options.append(f"Is the neckline of {cat} {rest}?")
    elif group == "material":
        options.append(f"{'Are' if name in MATERIAL_PLURALS else 'Is'} there any {name} on {cat}?")
    elif group == "pattern":
        if name == "plain":
            options.append(f"{f['Is']} {cat} plain, with no pattern?")
        elif name == "letters or numbers":
            options.append(f"{f['Is']} {cat} printed with letters or numbers?")
        elif name in PATTERN_ADJECTIVES:
            options.append(f"{f['Is']} {cat} {PATTERN_ADJECTIVES[name]}?")
        elif name.endswith(" print"):
            options.append(f"{f['Is']} {cat} {name}?")
        else:
            options.append(f"Is the pattern on {cat} {name}?")
    elif group == "sleeve_type":
        options.append(f"Are the sleeves of {cat} {name}s?")
    elif group in ("collar_type", "lapel_type"):
        options.append(f"Is the {group.split('_')[0]} of {cat} {rest}?")
    elif group == "pocket_type":
        options.append(f"Are the pockets on {cat} {rest}?")
    return rng.choice(options)


def closed_question(garment, group, rng):
    f = forms(garment.many, garment.merged)
    return rng.choice(CLOSED_QUESTIONS[group]).format(cat=garment.phrase, noun=garment.noun, **f)


def capitalise(text):
    return text[0].upper() + text[1:]


def base_meta(garment, group, slot, attrs):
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
        # A "no waistline" label next to a real one (161 annotations in the
        # training file) is annotator noise; the real label wins.
        real = [a for a in slot["attrs"] if a["name"] not in NONE_LABELS]
        if len(real) > 1:
            real = [a for a in real if a["name"] not in BACKGROUND_LABELS]
        attrs = real or slot["attrs"]
        if group in ("hem_length", "sleeve_length") and len(attrs) > 1:
            # Two sleeves of one dress labelled with different lengths: the
            # annotator disagreed with themselves, so nothing is asked.
            continue
        key = (tuple(garment.annotation_ids) or ("outfit",), group)

        if real and group in CLOSED_QUESTIONS:
            meta = base_meta(garment, group, slot, attrs)
            meta["question_type"] = "closed"
            meta["answer"] = join(pretty(a, group) for a in attrs)
            out.append(("closed", key, closed_question(garment, group, rng), capitalise(meta["answer"]) + ".", meta))

        if real:
            asked = rng.choice(real)
            meta = base_meta(garment, group, slot, attrs)
            meta["question_type"] = "yesno_pos"
            meta["answer"] = "yes"
            meta["asked_attribute_id"] = asked["id"]
            out.append(("yesno", key, yesno_question(garment, group, asked, rng),
                        "Yes, " + statement(garment, group, [asked]) + ".", meta))

        distractor = sample_negative(garment, group, slot, onto, counts, rng)
        if distractor is not None:
            meta = base_meta(garment, group, slot, attrs)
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


def length_pairs(garments):
    """Pairs of garments in one image whose lengths can be put in order, as
    (a, b, group, a's label, b's label, order)."""
    singles = [g for g in garments if g.cat is not None and not g.merged]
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
            yield a, b, group, la, lb, order


class PairWins:
    """Which category comes out longer in each comparable pair, counted over
    the whole annotation set, so comparatives_for can skip the pairs whose
    answer is fixed by the categories alone."""

    def __init__(self):
        self.wins = collections.defaultdict(collections.Counter)

    def add(self, garments):
        for a, b, group, la, lb, order in length_pairs(garments):
            longer = a if order.index(la["name"]) > order.index(lb["name"]) else b
            self.wins[(group, frozenset((a.cat_id, b.cat_id)))][longer.cat_id] += 1

    def worth_asking(self, group, a, b):
        c = self.wins[(group, frozenset((a.cat_id, b.cat_id)))]
        n = sum(c.values())
        return n > 0 and 1 - max(c.values()) / n >= MIN_MINORITY_SHARE

    def asked(self, onto):
        out = []
        for (group, cats), c in sorted(self.wins.items(), key=lambda kv: -sum(kv[1].values())):
            n = sum(c.values())
            if 1 - max(c.values()) / n >= MIN_MINORITY_SHARE:
                names = " v ".join(f"{noun(onto.cats[cat])} {c[cat]}" for cat in sorted(cats))
                out.append(f"{group.split('_')[0]}: {names}")
        return out


def comparatives_for(garments, pair_wins, rng):
    out = []
    for a, b, group, la, lb, order in length_pairs(garments):
        if not pair_wins.worth_asking(group, a, b):
            continue
        zones = {a.cat["supercategory"], b.cat["supercategory"]}
        longer, shorter = (a, b) if order.index(la["name"]) > order.index(lb["name"]) else (b, a)
        long_attr, short_attr = (la, lb) if longer is a else (lb, la)
        first, second = (a, b) if rng.random() < 0.5 else (b, a)
        fs = forms(shorter.many)
        if group == "hem_length":
            same_origin = zones <= {"upperbody", "wholebody"} or zones == {"lowerbody"}
            templates = HEM_QUESTIONS_SAME_ORIGIN if same_origin else HEM_QUESTIONS_MIXED_ORIGIN
            answer = (f"{capitalise(longer.phrase)}. {'They are' if longer.many else 'It is'} "
                      f"{pretty(long_attr, group)}, while {shorter.phrase} {fs['is']} {pretty(short_attr, group)}.")
        else:
            templates = SLEEVE_QUESTIONS
            _, short_rest = describe(group, pretty(short_attr, group), fs)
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


def images_of(data, onto):
    """Yield (image id, garments) for every annotated image, in id order."""
    anns_by_image = collections.defaultdict(list)
    for ann in data["annotations"]:
        anns_by_image[ann["image_id"]].append(ann)
    for image_id in sorted(anns_by_image):
        yield image_id, garments_of(sorted(anns_by_image[image_id], key=lambda a: a["id"]), onto)


def convert(data, onto, counts, pair_wins, image_root, rng, per_image, route):
    """Yield (split name, record) for every question built from one annotation file."""
    images = {im["id"]: im for im in data["images"]}
    picker = Picker(rng, per_image)

    for image_id, garments in images_of(data, onto):
        image = images[image_id]
        candidates = []
        for g in garments:
            candidates.extend(candidates_for(g, onto, counts, rng))
        candidates.extend(comparatives_for(garments, pair_wins, rng))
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
              + "; their attributes are not asked about")
    if onto.unplaced_lengths:
        print("WARNING length attributes not in HEM_ORDER or SLEEVE_ORDER, skipped: " + ", ".join(onto.unplaced_lengths))
    known = {a["name"] for a in onto.attrs.values()}
    missing = [n for n in HEM_ORDER + SLEEVE_ORDER + list(NONE_LABELS) + list(NOT_ASKED) if n not in known]
    if missing:
        print("WARNING names in this script's tables but not in the file: " + ", ".join(missing))

    pair_wins = PairWins()
    for data in loaded:
        for _, garments in images_of(data, onto):
            pair_wins.add(garments)
    print("comparatives asked for: " + "; ".join(pair_wins.asked(onto)))

    rng = random.Random(args.seed)
    os.makedirs(args.out, exist_ok=True)
    outputs = collections.defaultdict(list)
    for data in loaded[: len(args.annotations)]:
        for split, record in convert(data, onto, counts, pair_wins, args.image_root_name, rng, args.per_image, split_of):
            outputs[split].append(record)
    for data in loaded[len(args.annotations):]:
        for split, record in convert(data, onto, counts, pair_wins, args.held_out_image_root_name, rng, args.per_image,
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
