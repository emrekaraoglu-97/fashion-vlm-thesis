"""Hand-written size charts for twenty-three fictional brands.

Every number here was typed by hand and is the ground truth for the size and
fit task, so if a chart looks wrong, fix it here and regenerate. Ranges are
inclusive and contiguous, so an integer measurement in cm or inches is either
inside exactly one size or outside the whole chart. Shoe charts use foot
length in cm with one decimal, in steps of 0.1, for the same reason.

The last three brands are plus-size lines (US 14 to 24, EU 42 to 54, S to
3XL). The ModCloth and RentTheRunway reviews have a fifth of customers at
size 18 and up, and without these every out-of-range row above a chart
looked the same.

A chart is a dict with:
  garment       what the chart is for, e.g. "wrap dress"
  wear          how a customer would name the category, e.g. "dresses"
  system        one of SYSTEMS, the size labels' system
  unit          "cm" or "in", the unit of every measurement range
  measurements  the measurement names in column order
  sizes         one tuple per size: the label, then one (low, high) range per
                measurement, in the order of `measurements`
  aliases       optional: {system: [label per size]} for equivalent sizes in
                another system. "4/6" means two labels map to this one size.
  note          one of FIT_NOTES or None
"""

SYSTEMS = {
    "us": "US numeric",
    "uk": "UK numeric",
    "eu": "EU numeric",
    "letters": "letter sizes",
    "waist_in": "waist in inches",
    "chest_cm": "chest in cm",
    "shoe_eu": "EU shoe sizes",
    "shoe_us": "US shoe sizes",
    "shoe_uk": "UK shoe sizes",
}

# Used to decide whether a letter size that is not on a chart is below or
# above it.
LETTER_ORDER = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL"]

FIT_NOTES = {
    "true": "Runs true to size.",
    "small": "Runs small, we recommend sizing up.",
    "large": "Runs large, we recommend sizing down.",
    "stretch": "Stretchy fabric, if you are between sizes go for the smaller one.",
    "relaxed": "Relaxed fit, size down if you want a fitted look.",
}

MEASUREMENT_NAMES = {
    "bust": "bust",
    "waist": "waist",
    "hips": "hips",
    "chest": "chest",
    "foot_length": "foot length",
}

BRANDS = [
    {
        "brand": "Ferrowick & Dale",
        "charts": [
            {
                "garment": "wrap dress",
                "wear": "dresses",
                "system": "us",
                "unit": "cm",
                "measurements": ["bust", "waist", "hips"],
                "sizes": [
                    ("0", (76, 79), (58, 61), (82, 85)),
                    ("2", (80, 83), (62, 65), (86, 89)),
                    ("4", (84, 87), (66, 69), (90, 93)),
                    ("6", (88, 91), (70, 73), (94, 97)),
                    ("8", (92, 95), (74, 77), (98, 101)),
                    ("10", (96, 99), (78, 81), (102, 105)),
                    ("12", (100, 104), (82, 86), (106, 110)),
                    ("14", (105, 109), (87, 91), (111, 115)),
                    ("16", (110, 114), (92, 96), (116, 120)),
                ],
                "aliases": {"uk": ["4", "6", "8", "10", "12", "14", "16", "18", "20"]},
                "note": "small",
            },
            {
                "garment": "midi skirt",
                "wear": "skirts",
                "system": "us",
                "unit": "cm",
                "measurements": ["waist", "hips"],
                "sizes": [
                    ("2", (62, 65), (86, 89)),
                    ("4", (66, 69), (90, 93)),
                    ("6", (70, 73), (94, 97)),
                    ("8", (74, 77), (98, 101)),
                    ("10", (78, 81), (102, 105)),
                    ("12", (82, 86), (106, 110)),
                    ("14", (87, 91), (111, 115)),
                ],
                "note": "true",
            },
        ],
    },
    {
        "brand": "Marlo Quince",
        "charts": [
            {
                "garment": "shirt dress",
                "wear": "dresses",
                "system": "uk",
                "unit": "cm",
                "measurements": ["bust", "waist", "hips"],
                "sizes": [
                    ("6", (78, 81), (60, 63), (84, 87)),
                    ("8", (82, 85), (64, 67), (88, 91)),
                    ("10", (86, 89), (68, 71), (92, 95)),
                    ("12", (90, 94), (72, 76), (96, 100)),
                    ("14", (95, 99), (77, 81), (101, 105)),
                    ("16", (100, 105), (82, 87), (106, 111)),
                    ("18", (106, 111), (88, 93), (112, 117)),
                ],
                "aliases": {"eu": ["34", "36", "38", "40", "42", "44", "46"]},
                "note": "true",
            },
        ],
    },
    {
        "brand": "Hollowbeck",
        "charts": [
            {
                "garment": "tailored jacket",
                "wear": "jackets",
                "system": "eu",
                "unit": "cm",
                "measurements": ["bust", "waist", "hips"],
                "sizes": [
                    ("34", (78, 81), (62, 65), (86, 89)),
                    ("36", (82, 85), (66, 69), (90, 93)),
                    ("38", (86, 89), (70, 73), (94, 97)),
                    ("40", (90, 93), (74, 77), (98, 101)),
                    ("42", (94, 98), (78, 82), (102, 106)),
                    ("44", (99, 103), (83, 87), (107, 111)),
                    ("46", (104, 108), (88, 92), (112, 116)),
                ],
                "note": "large",
            },
            {
                "garment": "pleated trousers",
                "wear": "trousers",
                "system": "eu",
                "unit": "cm",
                "measurements": ["waist", "hips"],
                "sizes": [
                    ("34", (62, 65), (86, 89)),
                    ("36", (66, 69), (90, 93)),
                    ("38", (70, 73), (94, 97)),
                    ("40", (74, 77), (98, 101)),
                    ("42", (78, 82), (102, 106)),
                    ("44", (83, 87), (107, 111)),
                ],
                "note": None,
            },
        ],
    },
    {
        "brand": "Tessaline",
        "charts": [
            {
                "garment": "knit dress",
                "wear": "dresses",
                "system": "letters",
                "unit": "cm",
                "measurements": ["bust", "waist", "hips"],
                "sizes": [
                    ("XS", (78, 83), (60, 65), (84, 89)),
                    ("S", (84, 89), (66, 71), (90, 95)),
                    ("M", (90, 95), (72, 77), (96, 101)),
                    ("L", (96, 102), (78, 84), (102, 108)),
                    ("XL", (103, 109), (85, 91), (109, 115)),
                ],
                "aliases": {"us": ["0/2", "4/6", "8/10", "12/14", "16/18"]},
                "note": "stretch",
            },
        ],
    },
    {
        "brand": "Ondra Studio",
        "charts": [
            {
                "garment": "boxy tee",
                "wear": "tops",
                "system": "letters",
                "unit": "cm",
                "measurements": ["chest", "waist"],
                "sizes": [
                    ("XS", (80, 85), (64, 69)),
                    ("S", (86, 91), (70, 75)),
                    ("M", (92, 97), (76, 81)),
                    ("L", (98, 104), (82, 88)),
                    ("XL", (105, 111), (89, 95)),
                    ("XXL", (112, 118), (96, 102)),
                ],
                "note": "relaxed",
            },
        ],
    },
    {
        "brand": "Birchmoor Denim",
        "charts": [
            {
                "garment": "straight-leg jeans",
                "wear": "jeans",
                "system": "waist_in",
                "unit": "in",
                "measurements": ["waist", "hips"],
                "sizes": [
                    ("24", (24, 25), (33, 34)),
                    ("26", (26, 27), (35, 36)),
                    ("28", (28, 29), (37, 38)),
                    ("30", (30, 31), (39, 40)),
                    ("32", (32, 33), (41, 42)),
                    ("34", (34, 35), (43, 44)),
                ],
                "note": "true",
            },
            {
                "garment": "denim jacket",
                "wear": "jackets",
                "system": "letters",
                "unit": "in",
                "measurements": ["chest", "waist"],
                "sizes": [
                    ("S", (34, 36), (28, 30)),
                    ("M", (37, 39), (31, 33)),
                    ("L", (40, 42), (34, 36)),
                    ("XL", (43, 46), (37, 40)),
                ],
                "note": "small",
            },
        ],
    },
    {
        "brand": "Kestrel Row",
        "charts": [
            {
                "garment": "oxford shirt",
                "wear": "shirts",
                "system": "chest_cm",
                "unit": "cm",
                "measurements": ["chest", "waist"],
                "sizes": [
                    ("92", (90, 93), (76, 79)),
                    ("96", (94, 97), (80, 83)),
                    ("100", (98, 101), (84, 87)),
                    ("104", (102, 105), (88, 91)),
                    ("108", (106, 109), (92, 95)),
                    ("112", (110, 113), (96, 99)),
                    ("116", (114, 117), (100, 103)),
                ],
                "note": "true",
            },
        ],
    },
    {
        "brand": "Pellam & Voss",
        "charts": [
            {
                "garment": "leather ankle boots",
                "wear": "shoes",
                "system": "shoe_eu",
                "unit": "cm",
                "measurements": ["foot_length"],
                "sizes": [
                    ("36", (22.5, 23.1)),
                    ("37", (23.2, 23.7)),
                    ("38", (23.8, 24.4)),
                    ("39", (24.5, 25.0)),
                    ("40", (25.1, 25.7)),
                    ("41", (25.8, 26.3)),
                    ("42", (26.4, 27.0)),
                ],
                "aliases": {"shoe_us": ["6", "6.5", "7.5", "8.5", "9", "10", "10.5"]},
                "note": "small",
            },
        ],
    },
    {
        "brand": "Lumen Thread",
        "charts": [
            {
                "garment": "slip dress",
                "wear": "dresses",
                "system": "us",
                "unit": "in",
                "measurements": ["bust", "waist", "hips"],
                "sizes": [
                    ("0", (31, 32), (23, 24), (33, 34)),
                    ("2", (33, 34), (25, 26), (35, 36)),
                    ("4", (35, 36), (27, 28), (37, 38)),
                    ("6", (37, 38), (29, 30), (39, 40)),
                    ("8", (39, 40), (31, 32), (41, 42)),
                    ("10", (41, 42), (33, 34), (43, 44)),
                    ("12", (43, 44), (35, 36), (45, 46)),
                    ("14", (45, 47), (37, 39), (47, 49)),
                ],
                "note": None,
            },
        ],
    },
    {
        "brand": "Saltgrass Co.",
        "charts": [
            {
                "garment": "linen shirt",
                "wear": "shirts",
                "system": "letters",
                "unit": "cm",
                "measurements": ["chest", "waist"],
                "sizes": [
                    ("S", (88, 93), (74, 79)),
                    ("M", (94, 99), (80, 85)),
                    ("L", (100, 106), (86, 92)),
                    ("XL", (107, 113), (93, 99)),
                ],
                "note": "relaxed",
            },
            {
                "garment": "chino shorts",
                "wear": "shorts",
                "system": "waist_in",
                "unit": "in",
                "measurements": ["waist", "hips"],
                "sizes": [
                    ("28", (28, 29), (36, 37)),
                    ("30", (30, 31), (38, 39)),
                    ("32", (32, 33), (40, 41)),
                    ("34", (34, 35), (42, 43)),
                    ("36", (36, 37), (44, 45)),
                    ("38", (38, 39), (46, 47)),
                ],
                "note": "large",
            },
        ],
    },
    {
        "brand": "Wrenfield",
        "charts": [
            {
                "garment": "blazer",
                "wear": "jackets",
                "system": "uk",
                "unit": "cm",
                "measurements": ["bust", "waist", "hips"],
                "sizes": [
                    ("6", (80, 83), (62, 65), (86, 89)),
                    ("8", (84, 87), (66, 69), (90, 93)),
                    ("10", (88, 91), (70, 73), (94, 97)),
                    ("12", (92, 96), (74, 78), (98, 102)),
                    ("14", (97, 101), (79, 83), (103, 107)),
                    ("16", (102, 107), (84, 89), (108, 113)),
                    ("18", (108, 113), (90, 95), (114, 119)),
                ],
                "aliases": {"us": ["2", "4", "6", "8", "10", "12", "14"]},
                "note": "large",
            },
        ],
    },
    {
        "brand": "Oriel Atelier",
        "charts": [
            {
                "garment": "evening gown",
                "wear": "dresses",
                "system": "eu",
                "unit": "cm",
                "measurements": ["bust", "waist", "hips"],
                "sizes": [
                    ("34", (80, 83), (60, 63), (86, 89)),
                    ("36", (84, 87), (64, 67), (90, 93)),
                    ("38", (88, 91), (68, 71), (94, 97)),
                    ("40", (92, 95), (72, 75), (98, 101)),
                    ("42", (96, 100), (76, 80), (102, 106)),
                    ("44", (101, 105), (81, 85), (107, 111)),
                    ("46", (106, 110), (86, 90), (112, 116)),
                ],
                "aliases": {"uk": ["6", "8", "10", "12", "14", "16", "18"]},
                "note": "small",
            },
        ],
    },
    {
        "brand": "Dunmore Street",
        "charts": [
            {
                "garment": "trail runners",
                "wear": "shoes",
                "system": "shoe_us",
                "unit": "cm",
                "measurements": ["foot_length"],
                "sizes": [
                    ("7", (25.0, 25.3)),
                    ("7.5", (25.4, 25.7)),
                    ("8", (25.8, 26.1)),
                    ("8.5", (26.2, 26.5)),
                    ("9", (26.6, 26.9)),
                    ("9.5", (27.0, 27.3)),
                    ("10", (27.4, 27.7)),
                    ("10.5", (27.8, 28.1)),
                    ("11", (28.2, 28.5)),
                    ("11.5", (28.6, 28.9)),
                    ("12", (29.0, 29.3)),
                ],
                "aliases": {
                    "shoe_eu": ["40", "40.5", "41", "42", "42.5", "43", "44", "44.5", "45", "45.5", "46"],
                },
                "note": "large",
            },
        ],
    },
    {
        "brand": "Thistle & Fen",
        "charts": [
            {
                "garment": "rib-knit cardigan",
                "wear": "cardigans",
                "system": "letters",
                "unit": "cm",
                "measurements": ["bust", "waist"],
                "sizes": [
                    ("XS", (78, 85), (60, 67)),
                    ("S", (86, 93), (68, 75)),
                    ("M", (94, 101), (76, 83)),
                    ("L", (102, 110), (84, 92)),
                    ("XL", (111, 119), (93, 101)),
                ],
                "aliases": {"uk": ["6/8", "10/12", "14/16", "18/20", "22/24"]},
                "note": "stretch",
            },
        ],
    },
    {
        "brand": "Calder Loom",
        "charts": [
            {
                "garment": "wool coat",
                "wear": "coats",
                "system": "us",
                "unit": "cm",
                "measurements": ["bust", "waist", "hips"],
                "sizes": [
                    ("2", (82, 85), (64, 67), (88, 91)),
                    ("4", (86, 89), (68, 71), (92, 95)),
                    ("6", (90, 93), (72, 75), (96, 99)),
                    ("8", (94, 97), (76, 79), (100, 103)),
                    ("10", (98, 101), (80, 83), (104, 107)),
                    ("12", (102, 106), (84, 88), (108, 112)),
                    ("14", (107, 111), (89, 93), (113, 117)),
                    ("16", (112, 116), (94, 98), (118, 122)),
                ],
                "note": "relaxed",
            },
        ],
    },
    {
        "brand": "Veyra",
        "charts": [
            {
                "garment": "bodycon dress",
                "wear": "dresses",
                "system": "uk",
                "unit": "cm",
                "measurements": ["bust", "waist", "hips"],
                "sizes": [
                    ("6", (78, 82), (60, 64), (84, 88)),
                    ("8", (83, 87), (65, 69), (89, 93)),
                    ("10", (88, 92), (70, 74), (94, 98)),
                    ("12", (93, 97), (75, 79), (99, 103)),
                    ("14", (98, 103), (80, 85), (104, 109)),
                    ("16", (104, 109), (86, 91), (110, 115)),
                ],
                "note": "stretch",
            },
        ],
    },
    {
        "brand": "Northgale",
        "charts": [
            {
                "garment": "rain jacket",
                "wear": "jackets",
                "system": "letters",
                "unit": "in",
                "measurements": ["chest", "waist"],
                "sizes": [
                    ("S", (35, 37), (29, 31)),
                    ("M", (38, 40), (32, 34)),
                    ("L", (41, 43), (35, 37)),
                    ("XL", (44, 47), (38, 41)),
                    ("XXL", (48, 51), (42, 45)),
                ],
                "note": "true",
            },
        ],
    },
    {
        "brand": "Pinrow Footwear",
        "charts": [
            {
                "garment": "loafers",
                "wear": "shoes",
                "system": "shoe_eu",
                "unit": "cm",
                "measurements": ["foot_length"],
                "sizes": [
                    ("35", (21.9, 22.4)),
                    ("36", (22.5, 23.0)),
                    ("37", (23.1, 23.6)),
                    ("38", (23.7, 24.3)),
                    ("39", (24.4, 24.9)),
                    ("40", (25.0, 25.6)),
                    ("41", (25.7, 26.2)),
                ],
                "note": "true",
            },
        ],
    },
    {
        "brand": "Ashcombe",
        "charts": [
            {
                "garment": "slim jeans",
                "wear": "jeans",
                "system": "waist_in",
                "unit": "in",
                "measurements": ["waist", "hips"],
                "sizes": [
                    ("26", (26, 27), (34, 35)),
                    ("28", (28, 29), (36, 37)),
                    ("30", (30, 31), (38, 39)),
                    ("32", (32, 33), (40, 41)),
                    ("34", (34, 35), (42, 43)),
                    ("36", (36, 37), (44, 45)),
                ],
                "note": "small",
            },
            {
                "garment": "a-line skirt",
                "wear": "skirts",
                "system": "eu",
                "unit": "cm",
                "measurements": ["waist", "hips"],
                "sizes": [
                    ("34", (60, 63), (84, 87)),
                    ("36", (64, 67), (88, 91)),
                    ("38", (68, 71), (92, 95)),
                    ("40", (72, 76), (96, 100)),
                    ("42", (77, 81), (101, 105)),
                    ("44", (82, 86), (106, 110)),
                ],
                "note": None,
            },
        ],
    },
    {
        "brand": "Quill & Harrow",
        "charts": [
            {
                "garment": "dress shirt",
                "wear": "shirts",
                "system": "chest_cm",
                "unit": "cm",
                "measurements": ["chest", "waist"],
                "sizes": [
                    ("96", (94, 97), (82, 85)),
                    ("100", (98, 101), (86, 89)),
                    ("104", (102, 105), (90, 93)),
                    ("108", (106, 109), (94, 97)),
                    ("112", (110, 114), (98, 102)),
                    ("116", (115, 119), (103, 107)),
                    ("120", (120, 124), (108, 112)),
                ],
                "note": "large",
            },
        ],
    },
    {
        "brand": "Hale & Marrow",
        "charts": [
            {
                "garment": "jersey wrap dress",
                "wear": "dresses",
                "system": "us",
                "unit": "cm",
                "measurements": ["bust", "waist", "hips"],
                "sizes": [
                    ("14", (105, 109), (87, 91), (111, 115)),
                    ("16", (110, 114), (92, 96), (116, 120)),
                    ("18", (115, 120), (97, 102), (121, 126)),
                    ("20", (121, 126), (103, 108), (127, 132)),
                    ("22", (127, 132), (109, 114), (133, 138)),
                    ("24", (133, 139), (115, 121), (139, 145)),
                ],
                "aliases": {"uk": ["18", "20", "22", "24", "26", "28"]},
                "note": "stretch",
            },
        ],
    },
    {
        "brand": "Bramblecote",
        "charts": [
            {
                "garment": "wide-leg trousers",
                "wear": "trousers",
                "system": "eu",
                "unit": "cm",
                "measurements": ["waist", "hips"],
                "sizes": [
                    ("42", (78, 82), (102, 106)),
                    ("44", (83, 87), (107, 111)),
                    ("46", (88, 92), (112, 116)),
                    ("48", (93, 98), (117, 122)),
                    ("50", (99, 104), (123, 128)),
                    ("52", (105, 110), (129, 134)),
                    ("54", (111, 116), (135, 140)),
                ],
                "aliases": {"uk": ["14", "16", "18", "20", "22", "24", "26"]},
                "note": "large",
            },
        ],
    },
    {
        "brand": "Oakhurst Supply",
        "charts": [
            {
                "garment": "crew sweatshirt",
                "wear": "sweatshirts",
                "system": "letters",
                "unit": "in",
                "measurements": ["chest", "waist"],
                "sizes": [
                    ("S", (34, 36), (28, 30)),
                    ("M", (37, 39), (31, 33)),
                    ("L", (40, 42), (34, 36)),
                    ("XL", (43, 46), (37, 40)),
                    ("XXL", (47, 50), (41, 44)),
                    ("3XL", (51, 54), (45, 48)),
                ],
                "note": "small",
            },
        ],
    },
]


def all_charts():
    """Flat list of (brand name, chart) pairs."""
    return [(b["brand"], c) for b in BRANDS for c in b["charts"]]


def check_charts():
    """Sanity checks on the hand-typed numbers. Called by the tests and by generate.py."""
    for brand, chart in all_charts():
        where = f"{brand} / {chart['garment']}"
        assert chart["system"] in SYSTEMS, where
        assert chart["unit"] in ("cm", "in"), where
        assert chart["note"] in FIT_NOTES or chart["note"] is None, where
        n = len(chart["measurements"])
        labels = [row[0] for row in chart["sizes"]]
        assert len(set(labels)) == len(labels), f"{where}: duplicate size label"
        for row in chart["sizes"]:
            assert len(row) == n + 1, f"{where}: size {row[0]} has the wrong number of ranges"
            for low, high in row[1:]:
                assert low < high, f"{where}: size {row[0]} has range {low}-{high}"
        # Ranges must be contiguous and increasing down the chart, otherwise a
        # measurement could fall in a gap or match two sizes.
        step = 0.1 if chart["measurements"] == ["foot_length"] else 1
        for k in range(n):
            for a, b in zip(chart["sizes"], chart["sizes"][1:]):
                gap = round(b[k + 1][0] - a[k + 1][1], 6)
                assert gap == step, f"{where}: {chart['measurements'][k]} jumps from {a[k + 1]} to {b[k + 1]}"
        for system, alias_labels in chart.get("aliases", {}).items():
            assert system in SYSTEMS and system != chart["system"], where
            assert len(alias_labels) == len(labels), f"{where}: aliases for {system} do not match the sizes"
            flat = [x for group in alias_labels for x in group.split("/")]
            assert len(set(flat)) == len(flat), f"{where}: an alias in {system} maps to two sizes"
