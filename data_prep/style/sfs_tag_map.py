"""Map Street Fashion Style user tags onto the label lists in task_specs.md section 3.

SFS_metadata.csv has a `styles` column that holds three comma-separated
values per post: a style tag, an occasion tag and a season, in that order
(292,687 of 293,105 rows; 404 are "null" and 13 carry a contest name with a
comma in it). The README calls these the style, occasion and season labels;
the column name is misleading. Tag spellings below are exactly as they
appear in the CSV, including "Farmer/s Market".

A value of None means I looked at the tag and it fits no label. A tag that
is not in the dict at all is a Chictopia contest name with fewer than 100
posts and is treated the same way. Tags that could reasonably go to two
labels are in AMBIGUOUS_STYLE and AMBIGUOUS_OCCASION with the candidates in
order of my preference; they are kept out of the strict dicts so coverage
can be reported with and without them. Counts in the comments are posts in
the full CSV, see datasets/analysis/sfs_tags.md.
"""

STYLE_LABELS = [
    "minimalist", "classic", "streetwear", "bohemian", "sporty/athleisure",
    "romantic/feminine", "edgy/grunge", "preppy", "glamorous/evening",
    "workwear/utility",
]

OCCASION_LABELS = [
    "office/business", "smart casual", "everyday casual", "evening/party",
    "formal event/wedding guest", "sport/active", "beach/holiday",
    "outdoor/cold weather",
]

STYLE_TAGS = {
    "Bohemian": "bohemian",                 # 12,917
    "Hippie": "bohemian",                   # 1,405
    "Classic": "classic",                   # 12,679
    "Romantic": "romantic/feminine",        # 12,175
    "Urban": "streetwear",                  # 9,059; Chictopia's word for street style
    "Karmaloop Street Style": "streetwear", # 110, a contest but the name says it
    "Rocker": "edgy/grunge",                # 6,063
    "Punk": "edgy/grunge",                  # 1,254
    "Goth": "edgy/grunge",                  # 966
    "Preppy": "preppy",                     # 3,784
    "Sports": "sporty/athleisure",          # 1,247
    "Sporty": "sporty/athleisure",          # 33
    # Register words, not aesthetics. "Chic" alone is 20 percent of posts and
    # means "put together"; forcing it onto classic would make classic the
    # biggest label by fiat.
    "Chic": None,                           # 58,560
    "Casual": None,                         # 47,452, see OCCASION_HINTS_FROM_STYLE
    "Trendy": None,                         # 17,481
    "Comfortable": None,                    # 14,729
    "Eclectic": None,                       # 8,147, by definition no single style
    "Modest": None,                         # 559
    # Vintage and decade tags: no label in the list absorbs them. Together
    # about 38,000 posts, see the note.
    "Vintage": None,                        # 10,820
    "Retro": None,                          # 3,148
    "70s": None,                            # 3,383
    "80s": None,                            # 2,589
    "60s": None,                            # 2,312
    "50s": None,                            # 1,862
    "90s": None,                            # 1,672
    "Vintage Inspiration": None,            # 156
    "ModCloth Vintage Inspiration": None,   # 101
    "I Love 80s": None,                     # 84
    "Grandma": None,                        # 381
    # Occasions mis-filed as styles; handled by OCCASION_HINTS_FROM_STYLE.
    "Business Casual": None,                # 5,616
    "Business": None,                       # 1,366
    # Co-occurs with Everyday, Beach and Picnic, so it means "outside", not
    # utility clothing. No style label fits.
    "Outdoor": None,                        # 3,024
    # Materials, gender presentation, maker tags, contests.
    "Denim": None,                          # 3,797
    "Cotton Look": None,                    # 707
    "True Denim": None,                     # 54
    "Androgynous": None,                    # 2,376
    "Menswear": None,                       # 2,284
    "DIY": None,                            # 1,344
    "Runway": None,                         # 597
    "Maternity": None,                      # 179
    "Halloween": None,                      # 47
    "Spring Bloom": None,                   # 888
    "Naughty or Nice": None,                # 595
    "Show Us Your Sole": None,              # 413
    "null": None,                           # 404, rows with no tags at all
    "Joie Girl": None,                      # 327
    "Chic City Girl": None,                 # 278
    "Summer Vision": None,                  # 272
    "Sweet Summer": None,                   # 214
    "Springtime": None,                     # 212
    "Wear Red Wear Hope": None,             # 204
    "Chictopia10": None,                    # 195
    "Chic in the City": None,               # 185
    "Dynamite Style Contest": None,         # 185
    "Magic Mirror": None,                   # 158
    "BD IT GIRL": None,                     # 144
    "Crossroads Trading": None,             # 127
    "Forever 21 Standout": None,            # 123
    "Stylish Sole": None,                   # 118
    "Winter Wonderland": None,              # 117
    "Revolve Spring Style": None,           # 116
    "Back to School": None,                 # 115
    "Hot Hot Summer": None,                 # 110
    "Blowfish Zine Style Queen": None,      # 109
    "I Die for DIY": None,                  # 104
}

AMBIGUOUS_STYLE = {
    # "Elegant" on Chictopia is mostly daytime polish, sometimes evening.
    "Elegant": ("classic", "glamorous/evening"),          # 8,771
    # Plain staples. Close to minimalist but may just mean "nothing special".
    "Basic": ("minimalist",),                             # 9,678
    "Sexy": ("glamorous/evening",),                       # 3,105
    "Formal": ("glamorous/evening", "classic"),           # 1,371
    # A material; most leather looks are edgy, not all.
    "Leather": ("edgy/grunge",),                          # 2,372
    "Sneaker": ("streetwear", "sporty/athleisure"),       # 606
    "Casual Sneaker": ("streetwear", "sporty/athleisure"),# 46
    # Earth tones and natural fabrics; sits between boho and minimal.
    "Natural": ("bohemian", "minimalist"),                # 2,174
    # Glasses, cardigans, collars: "geek chic" overlaps preppy.
    "Geek": ("preppy",),                                  # 1,012
}

OCCASION_TAGS = {
    "Everyday": "everyday casual",                  # 115,975
    "Shopping": "everyday casual",                  # 7,293
    "School": "everyday casual",                    # 5,455
    "Picnic": "everyday casual",                    # 4,144
    "Movie night": "everyday casual",               # 2,697
    "Amusement Park": "everyday casual",            # 2,628
    "Shopping Date": "everyday casual",             # 1,773
    "Farmer/s Market": "everyday casual",           # 1,299
    "Walking The Dog": "everyday casual",           # 1,010
    "The Fair": "everyday casual",                  # 532
    "Work": "office/business",                      # 12,778
    "Conference": "office/business",                # 773
    "Interview": "office/business",                 # 688
    "Internship": "office/business",                # 309
    "Wine Tasting": "smart casual",                 # 539
    "Baby Shower": "smart casual",                  # 530
    "Bridal Shower": "smart casual",                # 394
    "Going Out With Friends": "evening/party",      # 9,970
    "Cocktail": "evening/party",                    # 7,003
    "Girls Night Out": "evening/party",             # 5,056
    "Dinner Party": "evening/party",                # 4,670
    "Clubbing": "evening/party",                    # 3,735
    "Birthday": "evening/party",                    # 3,633
    "Music Concert": "evening/party",               # 3,538
    "Holiday Party": "evening/party",               # 3,116
    "Anniversary": "evening/party",                 # 1,986
    "Romantic Dinner": "evening/party",             # 1,445
    "Boys Night Out": "evening/party",              # 1,072
    "Work Happy Hour": "evening/party",             # 1,004
    "Valentine/s Day": "evening/party",             # 745
    "Bachelorette Party": "evening/party",          # 313
    "Rave": "evening/party",                        # 59
    "Wedding": "formal event/wedding guest",        # 1,613
    "Formal": "formal event/wedding guest",         # 1,328
    "Prom": "formal event/wedding guest",           # 508
    "Beach": "beach/holiday",                       # 4,255
    "Vacation": "beach/holiday",                    # 2,297
    "Gym": "sport/active",                          # 169
    "Yoga": "sport/active",                         # 90
    "Photo Shoot": None,                            # 4,759
    "Other": None,                                  # 4,630
    "Fashion Show": None,                           # 4,289
}

AMBIGUOUS_OCCASION = {
    # The date, brunch and casual-party cluster. Smart casual is the dress
    # code; evening/party the time. From a photo the register is what shows.
    "Casual Party": ("smart casual", "evening/party"),       # 11,428
    "Dinner Date": ("smart casual", "evening/party"),        # 11,336
    "Brunch": ("smart casual", "everyday casual"),           # 11,712
    "Lunch Date": ("smart casual", "everyday casual"),       # 7,482
    "Art Opening": ("smart casual", "evening/party"),        # 5,551
    "First Date": ("smart casual", "evening/party"),         # 1,810
    "Blind Date": ("smart casual", "evening/party"),         # 1,355
    "Company Event": ("office/business", "smart casual"),    # 2,023
    "Museum Outing": ("everyday casual", "smart casual"),    # 1,207
    "BBQ Party": ("everyday casual", "evening/party"),       # 2,667
    "Game Day": ("everyday casual", "sport/active"),         # 512
    "Theatre/Opera/Symphony": ("formal event/wedding guest", "evening/party"),  # 740
    "Graduation": ("formal event/wedding guest", "smart casual"),               # 345
    "Pool Party": ("beach/holiday", "evening/party"),        # 634
    "Traveling": ("beach/holiday", "everyday casual"),       # 2,760
    # The one tag that exposes "outdoor/cold weather" as two ideas in one label.
    "Hiking": ("outdoor/cold weather", "sport/active"),      # 1,025
}

# Style tags that actually name an occasion. Used only when the post's own
# occasion tag is unmapped (Other, Photo Shoot, Fashion Show).
OCCASION_HINTS_FROM_STYLE = {
    "Casual": "everyday casual",
    "Business Casual": "office/business",
    "Business": "office/business",
    "Formal": "formal event/wedding guest",
    "Sports": "sport/active",
    "Sporty": "sport/active",
    "Outdoor": "outdoor/cold weather",
    "Back to School": "everyday casual",
}

SEASONS = {"spring": "spring", "summer": "summer", "fall": "fall", "winter": "winter"}


def parse_styles(field):
    """Split the `styles` cell into (style, occasion, season); None where missing."""
    parts = [p.strip() for p in field.split(",") if p.strip()]
    if len(parts) == 4 and parts[0] == "Out with the Old":
        parts = [parts[0] + "," + parts[1]] + parts[2:]
    if len(parts) != 3:
        return None, None, None
    style, occasion, season = parts
    return style, occasion, SEASONS.get(season.lower())


def map_style(tag, loose=False):
    if tag in STYLE_TAGS:
        return STYLE_TAGS[tag]
    if loose and tag in AMBIGUOUS_STYLE:
        return AMBIGUOUS_STYLE[tag][0]
    return None


def map_occasion(tag, style_tag=None, loose=False, hints=False):
    label = OCCASION_TAGS.get(tag)
    if label is None and loose and tag in AMBIGUOUS_OCCASION:
        label = AMBIGUOUS_OCCASION[tag][0]
    if label is None and hints:
        label = OCCASION_HINTS_FROM_STYLE.get(style_tag)
    return label


def map_post(field, loose=False, hints=False):
    style_tag, occasion_tag, season = parse_styles(field)
    return {
        "style": map_style(style_tag, loose),
        "occasion": map_occasion(occasion_tag, style_tag, loose, hints),
        "season": season,
        "style_tag": style_tag,
        "occasion_tag": occasion_tag,
    }
