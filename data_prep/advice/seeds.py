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
