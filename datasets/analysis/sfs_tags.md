# Street Fashion Style tags against the task_specs label lists

Run on 26 October 2026 with `python3 -I datasets/analysis/sfs_tags.py
datasets/raw/sfs/SFS_metadata.csv`. The mapping it tests is
`data_prep/style/sfs_tag_map.py`. Images are not downloaded; this is the
metadata only.

## What the CSV holds

293,105 posts from 5,014 Chictopia users. Columns: `user_name`, `pic_name`,
`styles`, `tags`, `location`, `time`. The README describes season, style,
garment, occasion and colour labels; in the file they are packed into two
cells. `styles` is three comma-separated values, always in the order style
tag, occasion tag, season (292,687 rows; 405 rows are "null" and 13 carry a
contest name with a comma in it). `tags` is the user's free-text item list,
"H&M jacket, Zara shirt, black boots", which is where garment, colour and
brand words live.

Style tags: 117 distinct. The big ones are Chic 20.0 percent, Casual 16.2,
Trendy 6.0, Comfortable 5.0, Bohemian 4.4, Classic 4.3, Romantic 4.2,
Vintage 3.7, Basic 3.3, Urban 3.1, Elegant 3.0, Eclectic 2.8, Rocker 2.1,
Business Casual 1.9, Denim 1.3, Preppy 1.3, 70s 1.2, Retro 1.1, Sexy 1.1,
Outdoor 1.0, 80s 0.9, Androgynous 0.8, Leather 0.8, 60s 0.8, Menswear 0.8,
Natural 0.7, 50s 0.6, 90s 0.6, Hippie 0.5, Formal 0.5, Business 0.5, DIY
0.5, Punk 0.4, Sports 0.4, Geek 0.3, Goth 0.3. About sixty of the 117 are
Chictopia contest names ("Show Us Your Sole", "Forever 21 Standout") with
under 1,000 posts each.

Occasion tags: 59 distinct. Everyday 39.6 percent, Work 4.4, Brunch 4.0,
Casual Party 3.9, Dinner Date 3.9, Going Out With Friends 3.4, Lunch Date
2.6, Shopping 2.5, Cocktail 2.4, Art Opening 1.9, School 1.9, Girls Night
Out 1.7, Photo Shoot 1.6, Dinner Party 1.6, Other 1.6, Fashion Show 1.5,
Beach 1.5, Picnic 1.4, Clubbing 1.3, Birthday 1.2, Music Concert 1.2,
Holiday Party 1.1, Traveling 0.9, Movie night 0.9, BBQ Party 0.9, Amusement
Park 0.9, Vacation 0.8, Company Event 0.7, Anniversary 0.7, First Date 0.6,
Shopping Date 0.6, Wedding 0.6, Romantic Dinner 0.5, Blind Date 0.5, Formal
0.5, then a tail down to Gym 169 posts, Yoga 90 and Rave 59.

Season: summer 38.0 percent (written both "summer" and "Summer"), spring
24.9, fall 24.6, winter 12.4.

The `tags` column names one of the thirty brands I checked on 55.8 percent
of posts. Counting item entries rather than posts: Zara 55,589, H&M 53,467,
"vintage" as the maker 38,673, Forever 21 29,404, thrifted 17,323, Topshop
14,102, ASOS 12,246, Mango 8,522, Primark 7,259. The commonest last words
of an entry are black (157,184 entries), dress 75,067, bag 65,978, white
51,087, skirt 49,774, boots 47,072.

## Coverage of the mapping

Strict mapping (one clear label per tag, everything doubtful left out):
style label for 21.0 percent of posts, occasion label for 73.8 percent, both
for 15.2 percent (44,508 posts). With the ambiguous tags resolved to my
first candidate: style 31.0, occasion 95.2, both 29.4 percent (86,081
posts). Adding the style-tag hints for occasion (a post tagged style
"Business Casual" and occasion "Other" gets office/business) moves occasion
to 95.8.

Where the strict style labels come from: bohemian 14,322 posts (Bohemian,
Hippie), classic 12,679, romantic/feminine 12,175, streetwear 9,169 (Urban
plus one contest), edgy/grunge 8,283 (Rocker, Punk, Goth), preppy 3,784,
sporty/athleisure 1,280 (Sports, Sporty). Three labels get nothing:
minimalist, glamorous/evening and workwear/utility. Resolving ambiguity
gives minimalist 9,678 (all from "Basic"), glamorous/evening 4,476 (Sexy
and Formal), and classic 21,450 (adds Elegant). Workwear/utility stays at
zero; "Outdoor" was the only candidate and it co-occurs with Everyday,
Beach and Picnic, so it means being outside, not utility clothing.

Strict occasion labels: everyday casual 142,806 posts (66 percent of what
is mapped), evening/party 47,347 (22 percent), office/business 14,548,
beach/holiday 6,552, formal event/wedding guest 3,449, smart casual 1,463,
sport/active 259, outdoor/cold weather 0. With ambiguity resolved, smart
casual jumps to 52,137 (18 percent of posts) because the whole date, brunch
and casual-party cluster lands there, and outdoor/cold weather gets Hiking,
1,025 posts.

## The ambiguities

Chic (20 percent of posts) and Casual (16 percent) are the two commonest
style tags and neither is an aesthetic. Chic means "put together", Casual
is a register. Mapping Chic onto classic would make classic the largest
label by my decision rather than by what users meant, so it stays
unmapped. The co-occurrence check agrees: Chic goes with Everyday 36
percent of the time, and otherwise spreads over Dinner Date, Brunch, Work
and Casual Party.

Elegant (8,771) could be classic or glamorous/evening. Its occasions lean
dressier than Chic's (Dinner Date, Cocktail, Dinner Party and Wedding
together 31 percent, Everyday 14 percent) but not enough to settle it. I
would not use Elegant to check either label.

Basic (9,678) is the only route to minimalist and it is a weak one: the
tag means plain staples, which is close to minimalist but may just mean
"nothing special". Half of Basic posts are tagged Everyday.

Formal (1,371) and Sexy (3,105) as style tags are the only route to
glamorous/evening. Their occasions support it (Formal: Formal, Wedding,
Cocktail; Sexy: Clubbing, Girls Night Out, Dinner Date), and I think both
are usable, but the label would rest on 4,476 posts.

Leather (2,372) and Denim (3,797) are materials; most leather looks are
edgy but not all, and Denim fits nothing.

On the occasion side the big ambiguity is the date, brunch and
casual-party cluster: Dinner Date, Brunch, Casual Party, Lunch Date, Art
Opening, First Date, Blind Date, Company Event, together 52,697 posts (18
percent). The taxonomy's "smart casual" is a dress code and
"evening/party" is a time of day; a dinner date is both. From a photo the
register is what shows, so I put the cluster under smart casual first,
but anything built on it should be labelled as my reading, not the
user's. Date-type tags alone (Dinner Date, Lunch Date, First Date, Blind
Date, Shopping Date, Romantic Dinner, Anniversary, Valentine's Day) are
27,932 posts, 9.5 percent.

Hiking (1,025) could be outdoor/cold weather or sport/active, and is the
one tag that shows the "outdoor/cold weather" label is two ideas in one.
Gym, Yoga, Hiking and Game Day together are 1,796 posts, 0.6 percent.

Photo Shoot, Fashion Show and Other (13,700 posts, 4.7 percent) are not
occasions a shopper would name and stay unmapped.

## Does the label list need to change

Three things stand out from what users actually tag.

Vintage and the decade tags (Vintage, Retro, 70s, 80s, 60s, 50s, 90s,
Grandma and two contests) are 26,508 posts, 9.0 percent, and "vintage" or
"thrifted" is the maker on 56,000 item entries. No label in the list takes
them. Romantic/feminine and classic each absorb a part of what a vintage
look is, but a 70s or rocker-era look is neither. I would add
"vintage/retro" as an eleventh style label. It is also the one label a
real shop assistant is asked for by name.

Minimalist, glamorous/evening and workwear/utility have no clean tag in
293k street-style posts, and sporty/athleisure has 0.4 percent. That does
not mean they are wrong, since Chictopia is a dressed-up street-style
site and not a sportswear site, but it means SFS cannot check the teacher
on those four labels and the audit will have to be by hand. Workwear/
utility is the weakest: nothing in the user vocabulary comes near it. I
would keep it only if the Fashionpedia or DeepFashion images turn out to
have enough chore jackets and cargo trousers to fill it; otherwise fold it
into streetwear.

On the occasion side the list is a mix of dress codes (office/business,
smart casual) and events (wedding, beach), while users tag events. The
practical fix is to define the labels by example in the teacher prompt
rather than to change them: smart casual covers brunch, lunch and dinner
dates, casual parties, gallery openings and company events; evening/party
covers nights out, cocktails, clubs, concerts and birthdays; formal
event/wedding guest covers weddings, prom, black tie and graduation. The
RentTheRunway "rented for" field (wedding 30 percent, formal affair 21,
party 18.5, everyday 9, work 8, date 4, vacation 2, see `fit_data.md`)
backs the same groups from the renting side.

Sport/active and outdoor/cold weather together cover 0.4 percent of
occasion tags. "Cold weather" is not an occasion; it is a season, and SFS
carries a clean season tag on every post (winter 12.4 percent). I would
rename the label to "outdoor/active" and merge sport/active into it, and
if cold weather matters for the shop, add an optional season field to the
style task output. The season field would be the one axis SFS can check
on all 293k posts without any mapping.

With the strict mapping as it stands, the usable check set is the 44,508
posts with both a clean style and a clean occasion label; it covers seven
of the ten style labels and, in any useful number, five of the eight
occasion labels (smart casual has 1,463 posts, sport/active 259, outdoor
none), and is skewed (everyday casual 66 percent of mapped occasions, bohemian, classic
and romantic/feminine 64 percent of mapped styles). The teacher-labelled
distribution should be compared against it per label, not in aggregate.


## Update after the taxonomy change (26 Oct, later the same day)

The label lists in task_specs were revised along the lines proposed above:
vintage/retro added, workwear/utility dropped, sport/active and outdoor/cold
weather merged into outdoor/active. With the map updated to match, strict
style coverage goes from 21.0 to 30.0 percent of posts (87,819) and posts
with both a strict style and a strict occasion from 15.2 to 21.8 percent
(63,875). Occasion coverage is unchanged at 73.8 percent. Minimalist,
glamorous/evening and sporty remain almost uncheckable with SFS tags; the
teacher labels for those will be checked by hand instead.
