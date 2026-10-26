# fashion-style-instruct rows

Run on 26 October 2026 with `python3 -I datasets/analysis/style_instruct.py
datasets/raw/fashion_style_instruct/data`. One parquet file, 3,193 rows,
three string columns: `input`, `completion`, `context`. The inventory
recorded it as GPT-3.5 written, MIT licensed. Nothing from this set is
used for training. The question here is whether the teacher prompt for the
advice task (prompts.md section 4) should borrow anything from it.

## How it is built

It is a grid of personas by events. `input` is a persona: 202 distinct
sentences, each reused on average 16 times, the most common 31 times.
`context` is an event: 31 distinct "I'm going to a ..." sentences with 81
to 96 rows each (job interview, sports event, bachelorette party, music
festival, city tour, gala, halloween party, winter vacation, night club,
fancy date, concert, play, graduation, business meeting, birthday party,
cocktail party, semi-casual event, nature retreat, conference, beach,
casual gathering, casual date, business lunch, wedding guest, tropical
vacation, cruise, bar, national park, camping, office event, picnic).

482 rows (15.1 percent) are broken: the persona's second sentence sits in
`context` instead of the event ("I enjoy balancing my proportions with
structured jackets and flared skirts"), and for 31 of them the event is
glued on after it without punctuation. Seven inputs are empty. It looks
like a split on the wrong full stop upstream. Those rows have no usable
event.

## The personas

92.2 percent of inputs contain a body descriptor. The commonest openers
are "I'm a tall," (13.6 percent), "I'm a short," (9.7), "I'm a plus-size"
(7.8), "I'm a medium-height" (4.9), "I'm a petite" (4.9), "I'm a
muscular," (3.9). Body words by count: tall 731, short 527, athletic 515,
plus-size 434, muscular 395, petite 339, slender 319, curvy 310, hourglass
283, thin 210, stocky 186, broad shoulders 180. 1,426 inputs say woman or
female, 1,109 man or male, 658 neither. A good share of the personas are
written as problems with the body: "I need masculine styles that
camouflage my midsection", "I need outfit ideas to elongate my torso and
slim my thick waist", "I want tops and jackets that skim over my large
stomach and hide my love handles", "I'm self-conscious about my stomach".
The persona is the body shape; there is no budget, climate, owned
wardrobe or practical constraint anywhere in the inputs.

## The completions

Median 345 words (p10 181, p90 529), median 2,004 characters, 29 lines.
96.5 percent use the same skeleton: five numbered outfits (2,703 rows have
exactly five), each a list of Top, Bottom, Shoes, Accessories. No
completion is duplicated. None contains a question mark. 0.9 percent name
a brand from my list of thirty-three (Converse 23 rows, Birkenstock 4),
so brand names are not a problem here.

They are specific about garments, colours and fabrics: 15.9 colour words
and 6.4 fabric words per completion ("black" 14,223 times, 4.5 per row;
"leather" 11,456 times, 3.6 per row, whatever the event). 73.4 percent
have some reason-giving phrase ("for a casual yet polished look", "to add
a touch of ruggedness"), and 46.9 percent mention weather or layering.
The "Top:" lines are varied (14,431 distinct of 15,209), with "a fitted
black turtleneck sweater" the single commonest at 32.

Two measurable faults. First, body talk: 58.0 percent of completions use
flatter, elongate, slimming, accentuate, "balance out your", "highlight
your" or "your curves/figure" (elongate 2,060 occurrences, accentuate
1,574, "your curves" 840, flattering 724, "balance out your" 701, slimming
447). This is the house style of the set, not an occasional slip. Second,
the event is often ignored: of the 2,761 rows with a recognisable event,
only 48.5 percent of completions use even one word related to it, with a
loose keyword test that counts "casual" for a casual date. In the ten
sampled rows, a cocktail party gets denim shorts with lace-up details and
gladiator sandals, a fancy date gets a graphic tee and ripped boyfriend
jeans, an office event gets a leather jacket with a wallet chain, and a
gala gets a list of five vintage dresses with no mention of the gala. The
persona drives the answer; the event is decoration.

The Top/Bottom template also breaks on dresses: 22.3 percent of
completions put a dress on the "Top:" line and then fill "Bottom:" anyway
("Pair the dress with an A-line skirt that flares out gently").

Tone is uniform: every row is upbeat, every item is "for a touch of" or
"to complete the look", there is no clarifying question, no trade-off, no
price, and no acknowledgement of what the person already owns.

## What the teacher prompt should take from it

Borrow the specificity target. The completions do what section 4 asks
for at the item level (garment type, colour, one fabric, a short reason),
and the Top, Bottom, Shoes, Accessories skeleton is a reasonable form for
a single "give me a full outfit" turn, as long as it is one of several
forms and a dress is allowed to be the whole outfit. The 31 events are
worth a pass against `seeds.py`: cruise, nightclub or bar, bachelorette
party and halloween party are not in my occasion list; the rest overlap
what is there (city tour is my weekend city break, sports event is my
match as a spectator).

Avoid the persona form. My scenarios are already built from occasion,
climate, budget, dress code, owned items and constraints, with body facts
limited to what the customer states, and this set is the demonstration of
why: when the persona is a body shape, the answer becomes a body
commentary. The stylist rule in prompts.md ("never comments on the
customer's body beyond what the customer states") does not catch "slim-fit
jeans to lengthen your legs" when the customer has said "I'm short". I
would add the vocabulary explicitly to the prompt and to the hallucination
check: flatter, flattering, slimming, elongate, lengthen, accentuate,
balance your proportions, hide, camouflage, minimise, show off, "your
curves", "your figure". A row using any of them goes to review.

Avoid the listicle. Five outfits with no question and no reference to the
event is the opposite of a two-to-four-turn dialogue with one clarifying
question. The teacher should be told to answer the event first and to
produce one or two outfits, not five.

The set could still earn its place as a negative example in evaluation: a
judge that cannot tell these rows from mine on the body-talk and
event-relevance criteria is not measuring what the thesis says it
measures.
