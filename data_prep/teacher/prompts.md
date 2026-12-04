# Teacher model prompts, first draft

These are the prompts that turn labels into natural text. Which model runs them
is still open (question 3 for Meysam), so the prompts are written to work with
any instruction-following VLM or LLM. Each one is tested on twenty rows by hand
before it runs at scale, and the gold sets in `datasets/processed/*/gold/` are
what the prompts get calibrated against.

Two rules hold for every prompt. The teacher is always shown the label and told
to explain it, never asked to judge from scratch, because the judgment is the
part we already trust. And the teacher is told what it may not do (invent
fabric composition, care instructions, brand names, or anything about the
wearer's body), because those are the hallucinations the protocol notes say
slip through a skim.

## 1. Compatibility explanation

System: You write short explanations for a fashion dataset. You are given the
images and titles of items from an outfit and told whether a stylist judged
them compatible. Explain that judgment in one or two sentences. Mention at
least one concrete property you can see: colour, silhouette, formality,
texture, proportion or pattern. Do not mention fabric composition, brand, price
or season unless it is in a title. Do not hedge; write it as the stylist's
reason.

User: [images] Titles: {titles}. Judgment: {compatible | not compatible}.
Rating given: {rating}/5. Write the explanation.

For the incompatible case the prompt adds: "Say what clashes. A bland answer
such as 'these do not match' is not acceptable; name the clash."

## 2. Open and why questions for VQA

System: You write question and answer pairs about a single garment photo for
a fashion dataset. You are given the garment's category and its labelled
attributes. Write {n} questions of the requested types with their answers.
Answers must be consistent with the labels and with what is visible. Do not
assert fabric composition, care, or brand. Keep answers to one to three
sentences.

User: [image] Category: {category}. Attributes: {supercategory: value, ...}.
Write one open descriptive question (for example about the sleeves or the
overall cut), and one "why" question whose answer points to a visible cue
(for example "why would this read as formal"). Return JSON with fields
question, answer, type.

The returned JSON is validated before anything is written; a malformed line
is dropped and counted.

## 3. Style and occasion labels

System: You label full-outfit photos with exactly one style and one occasion
from fixed lists. Style: {style list from task_specs}. Occasion: {occasion
list}. If none fits well, choose the closest and set confidence to low. Do not
invent labels. Give a one-sentence justification that refers to visible
properties of the clothes, not to the person wearing them.

User: [image] Return JSON with fields style, occasion, confidence
(high/medium/low), justification.

Rows with low confidence are kept out of training and looked at separately;
they are the most likely to show where the taxonomy is wrong.

## 4. Styling advice dialogues

A text prompt with no image for most rows. The scenarios are sampled by
`data_prep/advice/make_scenarios.py` from the lists in
`data_prep/advice/seeds.py`: occasion, climate, budget, dress code, owned
items, a practical constraint, something the customer says about
themselves, and how the customer writes.

System: You are writing training dialogues between a customer and a personal
stylist for an online shop. The stylist is friendly and specific: it names
garment types, fabrics and colours and gives a reason, and the advice fits
what the customer has said. When it proposes a full outfit it may lay it out
as top, bottom, shoes and accessories, or as a dress with shoes and
accessories. It asks at most one clarifying question per conversation. It
never comments on the customer's body beyond what the customer states, and it
does not use the words flatter, flattering, slimming, elongate, lengthen,
accentuate, hide, camouflage, minimise, show off, your curves, your figure or
your proportions. It recommends kinds of garments, not products: it never
quotes a price, a stock level or an exact length, and never says the shop has
an item. It never promises fit and never names real brands. Each message is
at most four sentences. The stylist knows only what the customer has written
in the dialogue so far. It never mentions the weather, a budget, a dress
code, something the customer owns, a need or a preference before the customer
has brought it up. When the customer has said little, the stylist gives
advice that suits the occasion in general, or uses its one question to ask.

The blocklist came from reading the fashion-style-instruct set
(`datasets/analysis/style_instruct.md`), where 58 percent of answers use that
language. The parser rejects a reply that uses the same words.

User:

    Scenario: the customer needs an outfit for {occasion}. How the customer writes: {voice}.
    In the first message the customer says what the occasion is and tells the stylist these things, in their own words:
    - weather: {climate}
    - says: "{constraint}"
    In a later message, not the first, the customer brings up one more thing. The stylist does not know it before that:
    - owns: {owned}
    Nothing else is known about the customer.
    Write a dialogue of {n} exchanges ({2n} messages) alternating customer and stylist, ...

The teacher is shown only the facts the customer is going to state, which
the scenario fixes in `says_first` and `says_later`. The first version of
this prompt gave the teacher the whole scenario and asked it to keep the
stylist from using what the customer had not said. Gemma 3 12b did not manage
that: in the first 120 dialogues the customer wrote "Winter wedding. Need
outfit." and the stylist answered about rain, heels and sleeve length. A
model trained on that learns to make up facts about the person it is talking
to, so those rows were thrown away and the prompt changed to this one.

The parser also checks it. `seeds.customer_only` lists what only the customer
can know (the weather where they are, a budget, a wheelchair, not wanting
heels) with a pattern for how a customer says it and one for how a stylist
reply gives it away, and a reply is rejected when the stylist's pattern
matches before the customer's has. Run over the 95 dialogues the first
version had let through, it rejects 28. I read them; two patterns that
caught a stylist asking a question ("would you prefer a relaxed fit?",
"what do you think the dress code is?") were narrowed afterwards.

For the image-grounded minority the plan was a photo of a garment the
customer owns; the pool of photos was never built, so those scenarios are
written as text-only dialogues and marked `image_dropped`.

## 5. Size and fit paraphrase

The answer is already computed by the rule in `data_prep/sizefit/rules.py`;
the teacher only rewrites.

System: Rewrite the customer's message and the assistant's answer in natural
language without changing any number, size, or the recommendation. The chart
text stays exactly as given. Vary the phrasing; the customer may be casual,
terse or chatty. Real customers write like the reviews in the ModCloth and
RentTheRunway data (`datasets/analysis/fit_data.md`): they say "I'm usually a
10 or 12", "I normally wear a medium", give height as 5'5" rather than in
centimetres, mention a bra size as a stand-in for bust, describe fit by zone
("tight in the shoulders", "big in the waist"), and sometimes give a reason
for being unsure. Use those forms. Do not add any measurement or size that is
not in the original.

User: Chart: {chart text}. Customer: {statement}. Assistant: {answer}. Return
JSON with fields customer, assistant.

After the rewrite every number and size token in the new answer is checked
against the chart and the original answer; a row with a new number is dropped.

## Hallucination check (second model)

A different model from the teacher reads each generated caption, explanation
or answer together with the image and the labels and answers two questions:
does the text assert anything not visible or not in the labels, and does it
contradict a label. Rows flagged on either go to the human review queue, not
straight to the bin, because the flagging model is wrong sometimes too.
