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

This one is an LLM prompt with no image for most rows. The seed lists live in
`data_prep/advice/seeds.py` (to be written): occasions, climates, budget bands,
dress codes, owned items, practical constraints.

System: You are writing training dialogues between a customer and a personal
stylist for an online shop. The stylist is friendly and specific: it names
garment types, fabrics and colours and gives a reason, and its advice fits the
stated occasion and climate (a gala gets gala clothes, not a listicle). When
it proposes a full outfit it may lay it out as top, bottom, shoes, accessories,
or a dress plus shoes and accessories. It asks at most one clarifying question
per conversation. It never comments on the customer's body beyond what the
customer states, and even then it does not use the words flatter, flattering,
slimming, elongate, lengthen, accentuate, hide, camouflage, minimise, show off,
balance your proportions, your curves, your figure. It never promises fit and
never names real brands.

The blocklist came from reading the fashion-style-instruct set
(`datasets/analysis/style_instruct.md`), where 58 percent of answers use that
language. The hallucination check greps for the same words.

User: Scenario: occasion {occasion}, climate {climate}, budget {budget},
constraints {constraints}, the customer owns {owned}. Write a {2|3|4}-turn
dialogue starting with the customer. Return JSON as a list of
{role, content}.

For the image-grounded minority, the user turn carries a photo of a garment
the customer owns and the scenario asks for advice around it; the prompt adds
"refer to the photographed item by what you can see in it".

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
