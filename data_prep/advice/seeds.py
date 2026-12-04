# Seed lists for the styling advice dialogues. The teacher model gets one
# combination of these per dialogue, so the variety of the data is bounded by
# the variety here. Add to the lists rather than letting the model invent
# scenarios; that keeps the distribution auditable.

# Each occasion carries the dress codes that make sense for it, so a sampled
# scenario never asks for black tie at the supermarket. "none" means the
# customer was not told a dress code and has to guess.
occasions = {
    "a job interview at a bank": ["business formal", "none"],
    "a job interview at a design studio": ["smart casual", "none"],
    "first day at a new office job": ["smart casual", "the office is jeans and t-shirts", "none"],
    "a work trip with meetings and a team dinner": ["smart casual", "business formal", "none"],
    "a conference where I am giving a talk": ["smart casual", "business formal", "none"],
    "a summer wedding as a guest, outdoors": ["cocktail", "the invitation says garden party", "none"],
    "a winter wedding as a guest, indoors": ["cocktail", "black tie", "none"],
    "a courthouse wedding, my own": ["none"],
    "a graduation ceremony": ["smart casual", "none"],
    "a first date at a casual restaurant": ["none"],
    "a birthday dinner at a nice restaurant": ["smart casual", "cocktail", "none"],
    "a music festival, three days": ["festival casual", "none"],
    "a weekend city break": ["none"],
    "a beach holiday": ["none"],
    "a hiking trip with an evening in town": ["none"],
    "a family gathering for a religious holiday": ["smart casual", "none"],
    "a funeral": ["none"],
    "a parents' evening at school": ["none"],
    "a day of errands and a coffee with a friend": ["none"],
    "a gallery opening": ["smart casual", "cocktail", "none"],
    "a sports match as a spectator": ["none"],
    "a long flight": ["none"],
    "a job that is mostly standing all day in a shop": ["the shop wants plain dark clothes", "none"],
    "a video call interview, only the top half shows": ["smart casual", "business formal", "none"],
    "moving house, but there are people to meet afterwards": ["none"],
}


climates = [
    "hot and humid",
    "hot and dry",
    "mild and rainy",
    "cold with snow",
    "cold and windy",
    "changeable, warm days and cool evenings",
    "air-conditioned indoors, hot outside",
]

# Climates that cannot go with an occasion whose name contains the key. The
# first run sampled them independently and produced a winter wedding in hot
# and humid weather.
climates_ruled_out = {
    "winter": ["hot and humid", "hot and dry", "air-conditioned indoors, hot outside",
               "changeable, warm days and cool evenings"],
    "summer": ["cold with snow", "cold and windy"],
    "beach": ["cold with snow", "cold and windy"],
    "festival": ["cold with snow"],
}

budgets = [
    "under 50 in total",
    "around 100 for one piece",
    "around 300 for the whole outfit",
    "no fixed budget but I do not want to overspend on something I wear once",
    "only what I already own, nothing new",
]


owned_items = [
    "a navy blazer",
    "black straight-leg trousers",
    "a white linen shirt",
    "dark blue jeans",
    "a grey wool coat",
    "white trainers",
    "black ankle boots",
    "a floral midi dress",
    "a black slip dress",
    "a camel trench coat",
    "a chunky cream knit",
    "brown leather loafers",
    "a denim jacket",
    "a pleated skirt in olive",
    "nothing that fits the occasion, starting from scratch",
]

constraints = [
    "I need pockets",
    "it has to pack flat in hand luggage",
    "I cannot wear heels",
    "I want to avoid anything that needs ironing",
    "I prefer covered shoulders",
    "I get cold easily",
    "I want to wear flat shoes",
    "I would rather not wear black",
    "I want something I can wear again for work",
    "it must be machine washable",
    "I prefer natural fibres",
    "I will be carrying a baby",
    "I will be cycling there",
    "I need to be able to kneel and move",
    "no constraints",
]

# How the customer tends to write. Mixed in so the model does not learn one
# register for every user.
voices = [
    "terse, a few words per message",
    "chatty, gives a lot of context",
    "unsure, asks a lot of questions",
    "decisive, knows what they like",
]

# Things the user states about themselves that the stylist may use. Kept
# deliberately neutral; the stylist is told not to comment beyond these.
self_statements = [
    "I usually wear a size medium",
    "I like a loose fit",
    "I like a fitted look",
    "I am tall and sleeves are often short on me",
    "I am short and dresses tend to run long on me",
    "I wear hijab",
    "I use a wheelchair, so I care about how things sit when seated",
    "",
    "",
    "",
]


# How many of the scenario's facts the customer puts in the first message,
# lowest and highest, by voice. The teacher is shown only the facts the
# customer is going to state (make_scenarios.py picks them), so a terse
# customer gets a stylist who works from little or asks.
facts_in_first_message = {
    "terse, a few words per message": (1, 2),
    "chatty, gives a lot of context": (3, 6),
    "unsure, asks a lot of questions": (2, 4),
    "decisive, knows what they like": (2, 4),
}

# What only the customer can know about their own situation. The teacher
# writes both sides of a dialogue, and in the first run the stylist answered
# "Winter wedding. Need outfit." with advice about rain and avoiding heels,
# because both were in the scenario it had been given. Each entry lists the
# seed values it covers, how a customer who has brought the subject up words
# it, and what in a stylist reply shows the stylist is relying on it. A
# stylist reply may match the third pattern only after a customer message
# has matched the second. Both are matched on lowercased text.
#
# Some patterns only match a claim about the customer ("you prefer natural
# fibres"), because the thing itself is something a stylist suggests
# unprompted. Values with no entry (hot and dry weather, wearing it again for
# work) are like that throughout. Owned items are checked by their noun in
# the teacher job.
_you = r"\byou\w*\b[^.?!]{0,40}\b"
# "You like" and "your preference for", but not "would you prefer", which is
# the stylist asking and not the stylist knowing.
_likes = (r"(?:(?<!would )(?<!do )\byou (?:like|prefer|love)|\byour (?:preference|liking|love) for)"
          r"\b[^.?!]{0,20}\b")
customer_only = [
    (["mild and rainy"], r"rain|drizzl|wet|shower", r"\brain\w*|\bdrizzl\w*"),
    (["cold with snow"], r"snow|\bic[ey]\b", r"\bsnow\w*"),
    (["cold and windy"], r"wind", r"\bwind[sy]?\b"),
    (["hot and humid"], r"humid|muggy|sticky", r"\bhumid\w*|\bmuggy\b"),
    (["air-conditioned indoors, hot outside"], r"air[- ]?con|\ba/?c\b", r"\bair[- ]?con\w*"),
    (budgets,
     r"budget|spend|cheap|afford|cost|price|expensive|[\u00a3$\u20ac]|\b\d{2,4}\b|nothing new|already (?:own|have)|not buy",
     r"\byour budget\b|\b(?:under|around|about)\s+(?:50|100|300)\b"),
    ([code for codes in occasions.values() for code in codes if code != "none"],
     r"dress code|cocktail|black[- ]tie|formal|smart|casual|garden party|invitation|jeans|dark",
     r"\b(?:smart casual|business formal|cocktail|festival casual) dress code\b|\bblack[- ]tie\b|\bgarden party\b"),
    (["I need pockets"], r"pocket", r"\bpockets?\b"),
    (["it has to pack flat in hand luggage"], r"luggage|carry[- ]on|suitcase|pack",
     r"\bluggage\b|\bcarry[- ]on\b|\bsuitcase\b"),
    (["I cannot wear heels"], r"heel",
     _you + r"(?:avoid\w*|away from|rather not|without|not|can'?t|cannot)\b[^.?!]{0,25}\bheels\b|\bavoiding heels\b|\bno heels\b"),
    (["I want to avoid anything that needs ironing"], r"\biron", r"\b(?:non-)?iron(?:ing|ed)?\b"),
    (["I prefer covered shoulders"], r"shoulder",
     r"\bcover\w*[^.?!]{0,20}\bshoulders?\b|\bshoulders?[^.?!]{0,20}\bcover\w*"),
    (["I get cold easily"], r"cold|chill|freez|warm",
     r"\b(?:get|gets|feel|feels|run|runs)\s+(?:the\s+)?cold\b|\bcold easily\b"),
    (["I would rather not wear black"], r"\bblack\b",
     _you + r"(?:avoid\w*|rather not|against|without|not)\b[^.?!]{0,25}\bblack\b|\bavoiding black\b"),
    (["it must be machine washable"], r"wash", r"\bmachine[- ]wash\w*|\bwashable\b"),
    (["I will be carrying a baby"], r"baby|infant|newborn|little one|child|my (?:son|daughter)", r"\bbaby\b|\binfant\b"),
    (["I will be cycling there"], r"cycl|bik|bicycle", r"\bcycl\w+|\bbik(?:e|ing)\b|\bbicycle\b"),
    (["I need to be able to kneel and move"], r"kneel|crouch|bend", r"\bkneel\w*"),
    (["I want to wear flat shoes"], r"\bflats?\b",
     _likes + r"flats?\b|\byou (?:want|need)\b[^.?!]{0,20}\bflats?\b"),
    (["I prefer natural fibres"], r"natural|synthetic|fib(?:re|er)", _likes + r"natural\b"),
    (["I usually wear a size medium"], r"medium|\bsize m\b", r"\bsize medium\b|\byour medium\b"),
    (["I like a loose fit"], r"loose|relaxed|baggy|oversized|roomy",
     _likes + r"loose\b"),
    (["I like a fitted look"], r"fitted|tailored|close",
     _likes + r"fitted\b"),
    (["I am tall and sleeves are often short on me"], r"\btall\b|sleeve",
     r"\byou(?:'re| are)\b[^.?!]{0,20}\btall\b|\byour height\b|\byour sleeve"),
    (["I am short and dresses tend to run long on me"], r"\bshort\b|petite|too long|run long",
     r"\byou(?:'re| are)\b[^.?!]{0,20}\b(?:short|petite)\b|\byour height\b"),
    (["I wear hijab"], r"hijab|head ?scarf|cover my hair", r"\bhijabs?\b|\bheadscarf\b"),
    (["I use a wheelchair, so I care about how things sit when seated"], r"wheelchair|seated|sitting", r"\bwheelchair\b"),
]


def is_customer_only(value):
    return any(value in values for values, _, _ in customer_only)
