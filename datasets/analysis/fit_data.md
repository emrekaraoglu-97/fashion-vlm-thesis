# ModCloth and RentTheRunway fit data

Run on 26 October 2026 with `python3 -I datasets/analysis/fit_data.py
datasets/raw`. Both files are from Misra, Wan and McAuley (RecSys 2018), one
JSON object per line. Nothing from them goes into training; this is to
calibrate the synthetic size and fit generator in `data_prep/sizefit/`.

## What is in the files

ModCloth has 82,790 reviews. Every row has `item_id`, `size` (ModCloth's own
numeric size, 0 to 38, median 12), `category` (new, tops, dresses, bottoms,
outerwear, sale, wedding), `fit` and a `length` label (just right 75 percent,
slightly long 14, slightly short 8). Body fields come from the review form:
height 98.7 percent of rows (as "5ft 6in"), bra band size 92.7 percent, cup
size 92.4, hips 67.7, shoe size 33.7, shoe width 22.5, bust 14.3, waist 3.5.
Only 704 rows (0.9 percent) have bust, waist and hips together. Review text
is on 91.9 percent of rows, median 31 words.

RentTheRunway has 192,544 reviews, all dresses and gowns in effect (dress
48 percent, gown 23, sheath 10, then shift, jumpsuit, top, maxi, romper,
jacket, each under 3 percent). Every row has `size` (RTR numeric, 0 to 58,
median 12), `rented for`, `rating`, `review_text` (median 50 words) and
`review_date`. Body fields: height 99.6 percent (as 5' 8"), age 99.5, body
type 92.4 (hourglass 31 percent, athletic 25, pear 12, petite 12, full bust
8, straight and narrow 8, apple 3), bra size 90.4 (as "34b", 106 distinct
values), weight 84.4 (as "137lbs"). No bust, waist or hip measurements at
all.

So the two files describe customers in different vocabularies. ModCloth asks
for hips in inches and a bra size; RentTheRunway asks for height, weight,
bra size and a body-type word. Neither has the full tape-measure set that my
generator treats as the normal case.

## Fit label

ModCloth: small 15.7 percent, fit 68.6, large 15.8. RentTheRunway: small
13.4, fit 73.8, large 12.8. Both are close to symmetric. By category the
spread is modest, with two exceptions: RTR coats come back "large" 36.7
percent of the time (980 rows), and RTR items rented for everyday wear are
"large" 21.2 percent against 10.7 for weddings. ModCloth tops run large
more often (20.5 percent) than bottoms (13.5). Fit by body type on RTR is
flat (small 12.6 to 14.9 percent across all seven types), which says the
label is about the garment, not the customer.

Real customer sizes run well past my charts. ModCloth size 18 or above is
22.7 percent of rows; RTR size 20 or above is 21.6 percent. ModCloth hips
median is 39 inches, p90 49, and 12.5 percent of the rows with hips are
above 47 inches, which is past the top of twelve of the fifteen charts in
`charts.py` that list hips (the other three stop at 47.2, 48 and 49). Bust
p90 is 44 inches, waist p90 39.

Heights: median 65 inches (165 cm) in both files, p10 62 (157 cm), p90 69
(175 cm), RTR max 78. RTR weight median 135 lbs (61 kg), p10 115 (52 kg),
p90 165 (75 kg), max 300.

## Rented for (RentTheRunway)

wedding 30.0 percent, formal affair 21.0, party 18.5, everyday 8.7, other
8.0, work 7.8, date 3.8, vacation 2.1. This is a rental service for
dresses, so it is skewed to formal occasions and says nothing about sport,
beach or outdoor wear. It is still a real signal that "date" is a category
customers reach for (see `sfs_tags.md`, where date-type tags are 9.5
percent of posts),
and that wedding guest and formal affair are worth separate treatment from
party.

## What people write

Phrase counts are regex hits over lower-cased review text and are rough;
they undercount paraphrases and catch the odd false positive. Share of
RentTheRunway reviews (ModCloth in brackets): mentions height 16.9 percent
(6.1), quotes a size they took 9.5 (3.6), "true to size" 8.8 (1.1),
"usually/normally wear" 7.0 (4.0), sized up 6.7 (5.7), sized down 3.1
(3.1), runs small 3.0 (1.4), runs large 3.2 (1.2), "between sizes" 2.0
(1.3), names two sizes as "12 or 14" 1.5, mentions weight 2.0 (0.8),
pregnancy or postpartum 1.5 (0.7). Mentions of a named body zone (bust,
chest, cup, waist, hips) are 15 and 13 percent on RTR.

The phrasing tracks the label: among RTR reviews labelled "small", 24.9
percent say they sized up, against 4.2 percent of "fit" reviews; among
"large", 15.6 percent say they sized down. ModCloth: 18.2 and 12.1 percent.

From the 30 sampled reviews (20 RTR, 10 ModCloth, seed 0), the things worth
imitating in the synthetic customer statements:

People state a usual size with a context word, not a bare number: "I
normally wear a size 4, and the 4 fit well", "my typical size", "I am size
0 but it was really small and I ended wearing my back size 2". Being
between sizes is said by naming both sizes: "hard to gauge whether I'm a 12
or 14 these days", "like many of you who are between a ModCloth L and a
ModCloth 1X". Height is always feet and inches with loose punctuation (5'5'',
5'4, 5ft 2in), never centimetres in these two US datasets, and is often tied
to length or heels rather than girth ("I am 5'4 and wore 3 inch heels").
Fit complaints are by zone: "tight in the rib cage", "a little big in the
waist area but fit my bust and hips perfectly", "loose up top", "my waist is
a lot smaller in comparison to people who normally wear my size". Bra size
is written as 32D or 34b and used as a stand-in for bust. People mention a
reason for uncertainty (recent weight loss, pregnancy). Nobody writes "my
measurements are bust 88 cm, waist 70 cm, hips 96 cm", which is the
generator's commonest form.

## What this means for the generator

The label split in the generated train file is in_range 41 percent, fit-note
shifts 16, between sizes 14, out of range 15.5, need_more_info 12.7, with
49 percent of rows on edge scenarios (the README says about 40; the extra
comes from scenarios that return None for a chart being redrawn). Real
purchases end up not fitting 26 to 31 percent of the time, and that is after
the customer chose a size, so the edge weight is an oversampling decision
rather than a mirror of reality. I think it is a reasonable one for
teaching the rule, but the edge file already balances codes, and the train
file could drop to the stated 40 percent by fixing the redraw.

The statement mix is where the data disagrees with the generator. Train rows
are 47 percent measurements only, 36 percent usual size only, 13 percent
both, 4 percent neither. Real customers almost never have a full set of
girth measurements (0.9 percent of ModCloth rows, none on RTR), but nearly
all give height, nine in ten give a bra size, two thirds on ModCloth give
hips alone, and RTR customers give weight and a body-type word. Four changes
I would make:

Add a `usual_between` scenario where the customer names two adjacent usual
sizes ("I'm between a 10 and a 12 in most brands"). The rule can treat it
like the measurement between-sizes case: fit note decides the direction,
default up. It is the one "between" phrasing that appears in the real text
and the generator has no form for it.

Let height ride along on ordinary rows, not only on `no_info`, and in feet
and inches as well as centimetres. 17 percent of real reviews mention it and
nearly every form collects it, so the model should learn that height is
usually irrelevant to a girth chart rather than a trigger for
`need_more_info`. Weight the same way, at a lower rate. The current ranges
(155 to 190 cm, 50 to 95 kg) skew tall against the real p10 to p90 of 157 to
175 cm; 150 to 183 cm and 45 to 110 kg would match the files better.

Add bra size as a customer input ("I'm a 34D") that the rule treats as not a
chart measurement, so the answer asks for a bust measurement or falls back
to the usual size. It is the single most common body fact customers
volunteer and the generator has no form for it. Converting band plus cup to
a bust circumference is a brand-dependent conversion, so the README's rule
of not converting applies.

Skew out of range towards the top. The generator draws above and below
50/50; in the real data, 12.5 percent of ModCloth customers are above the
hips ceiling of most charts and a fifth of both files are at size 18 or 20
and up, while both files bottom out at size 0. Either draw above 70 to 80
percent of the time, or add two or three charts that run to US 24 or 3XL so
the out-of-range rows are not all the same shape.

Partial measurements (hips alone on a dress chart) are already allowed and
should stay the commonest measurement form, since that is what ModCloth
customers actually give. The teacher paraphrase step (prompts.md section 5)
should be pointed at the phrasings above: zone words, "or" between two
sizes, a reason for the uncertainty, feet and inches for height.
