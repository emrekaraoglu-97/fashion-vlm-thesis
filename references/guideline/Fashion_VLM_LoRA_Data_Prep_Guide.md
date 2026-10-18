A step-by-step guide to sourcing, generating, and formatting training
data for LoRA fine-tuning of Qwen2-VL / Qwen2.5-VL on fashion tasks ·
prepared September 2026

## 0. Scope and how to use this guide

This guide covers ten fashion tasks — attribute tagging, captioning,
VQA, outfit compatibility, style/occasion classification, structured
extraction, styling-advice dialogue, product copywriting, review
summarization, and size/fit Q&A — and walks through: the exact JSON
format Qwen-VL fine-tuning frameworks expect, which special tokens
matter, real datasets you can pull from today, which parts of data prep
can be automated, where a human absolutely has to look, and a curated
set of official docs, tutorials, and papers. Every link below was
verified by live search rather than pulled from memory; a few sections
flag genuine gaps in public documentation rather than papering over
them.

One framing choice up front: **you almost certainly want several narrow
LoRA adapters (or one multi-task adapter trained on a deliberately mixed
dataset), not one adapter per dataset.** The dataset-to-task mapping in
§4 and the JSON schema in §2 are built around that.

## 1. How Qwen-VL actually consumes data

Qwen2-VL and Qwen2.5-VL are a ViT vision encoder + a merger/projector +
a Qwen2 decoder-only LLM. An image is never a separate input channel —
it is converted into a run of embeddings spliced into the token sequence
between two special tokens, inside an otherwise ordinary ChatML-style
turn. Concretely, per the Hugging Face model docs:

| **Token**                         | **Role**                                                                                                                                |
|-----------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------|
| \<\|im_start\|\> / \<\|im_end\|\> | ChatML turn boundaries (system, user, assistant) — unchanged from text-only Qwen2                                                       |
| \<\|vision_start\|\>              | Opens an image/video region                                                                                                             |
| \<\|image_pad\|\>                 | Placeholder repeated once per visual token the processor computes for that image (count depends on resolution — **not** a fixed number) |
| \<\|video_pad\|\>                 | Same idea for video frames                                                                                                              |
| \<\|vision_end\|\>                | Closes the image/video region                                                                                                           |

Source: Qwen2-VL — Transformers docs, Qwen2.5-VL — Transformers docs,
Qwen2.5-VL-7B-Instruct model card.

**You will not hand-write these tokens.** Every fine-tuning framework
exposes a simpler authoring-level placeholder — usually the literal
string \<image\> — and expands it into the correct run of
\<\|vision_start\|\>\<\|image_pad\|\>...\<\|vision_end\|\> tokens at
tokenization time, based on the image's actual resolution and the
model's dynamic-resolution settings (min_pixels/max_pixels, default
range roughly 56×56 to 28×28×1280 per the HF docs). The one rule that
matters for your JSON: **the number of \<image\> placeholders in a
sample's text must exactly equal the length of that sample's image
list**, or you get a shape-mismatch error at training time — this is the
single most common Qwen-VL data bug (see the real troubleshooting thread
Qwen2-VL-2B-Instruct discussion \#22).

Dynamic resolution and M-RoPE (a rotary position embedding split into
temporal/height/width components) are what let Qwen-VL take arbitrary
image sizes without a fixed patch grid — see the official Qwen2-VL blog
and Qwen2.5-VL blog for the architecture story, and the paper if you
need to cite it.

### Framework choice matters — data format, LoRA targets, and mixed-modality support all differ

| **Framework**                 | **Format**                          | **LoRA targets by default**                      | **Mixed text+image in one file** |
|-------------------------------|-------------------------------------|--------------------------------------------------|----------------------------------|
| **ms-swift**                  | messages + images                   | LLM linear layers                                | Yes — documented                 |
| **LLaMA-Factory**             | conversations (from/value) + images | Configurable lora_target                         | Likely, untested                 |
| **Unsloth**                   | OpenAI-style content list           | LLM layers (4 booleans control ViT/LLM/attn/MLP) | Rough — needs custom collator    |
| **Axolotl**                   | OpenAI-style messages               | LLM only, by regex example                       | Undocumented                     |
| **Official qwen-vl-finetune** | conversations + image/video         | Independent --tune_mm_vision/mlp/llm flags       | Yes — documented                 |

Docs: ms-swift · LLaMA-Factory · Unsloth · Axolotl · official repo and
its popular fork 2U1/Qwen-VL-Series-Finetune (adds a --vision_lora
flag).

A few things the table can't show: ms-swift's mixed-modality support is
confirmed with a working example in its docs and needs no special flag —
just omit images on a text-only row. The official Qwen repo and its
community fork explicitly support "mixed-modality" training files and
recommend --tune_mm_vision False specifically when mixing image and
video data; both also advise a vision-tower/projector learning rate
5–10× smaller than the LLM's whenever the vision tower is trained at
all. Unsloth's docs describe concatenating general Q&A data with niche
datasets, but a real user attempting true text/image interleaving needed
a custom collate_fn (issue \#2026) — treat it as workable, not
push-button. LLaMA-Factory and Axolotl don't explicitly document
same-file mixing; since images is an optional per-record field in both,
it should work in practice, but validate a small mixed batch before
committing to it.

**Recommendation:** for the mixed text-only / image+text training set
this project needs, **ms-swift** has the cleanest, most explicitly
documented support. LLaMA-Factory is the most popular overall and very
likely fine — just validate first. Unsloth is the easiest for a
single-GPU/Colab first experiment but expect friction once your data
stops being uniformly single-image.

## 2. The canonical JSON schema this guide uses

Every task section below uses one schema, in JSON Lines (.jsonl — one
record per line, no wrapping array). Pick the flavor matching your
chosen framework; both are shown once here and assumed after this point.

**ms-swift / LLaMA-Factory style (flat placeholder tag):**

{"messages": \[

{"role": "system", "content": "You are a fashion product analyst."},

{"role": "user", "content": "\<image\>Identify the category, fabric,
pattern, and primary color of this garment."},

{"role": "assistant", "content": "Category: midi wrap dress. Fabric:
crepe. Pattern: solid. Color: burgundy."}

\], "images": \["images/dress_00231.jpg"\]}

**Text-only row in the same file — no images key, no \<image\> tag:**

{"messages": \[

{"role": "user", "content": "A customer is 5'6\\ and usually wears a US
8 in fitted dresses. Our Wrap Midi runs true to size. What should I
recommend?"},

{"role": "assistant", "content": "A US 8 should be your starting point —
this style runs true to size. If she's between sizes or prefers a looser
drape through the waist, size up to a 10."}

\]}

**Multi-image row (e.g. outfit compatibility):**

{"messages": \[

{"role": "user", "content": "\<image\>\<image\>Do this top and skirt
work as an outfit? Why or why not."},

{"role": "assistant", "content": "Yes — the cropped ivory blouse and the
high-waisted olive midi skirt share a matte, muted palette and the
cropped silhouette balances the skirt's volume."}

\], "images": \["images/top_0091.jpg", "images/skirt_0342.jpg"\]}

**HF Transformers / TRL style (structured content list — used if you
fine-tune directly with transformers/trl rather than a wrapper
framework):**

{"images": \["images/dress_00231.jpg"\], "messages": \[

{"role": "user", "content": \[

{"type": "image", "image": "images/dress_00231.jpg"},

{"type": "text", "text": "Identify the category, fabric, pattern, and
primary color of this garment."}

\]},

{"role": "assistant", "content": \[

{"type": "text", "text": "Category: midi wrap dress. Fabric: crepe.
Pattern: solid. Color: burgundy."}

\]}

\]}

Rules that apply regardless of which flavor you pick: image paths are
relative to a fixed dataset root (never hardcode absolute paths — they
won't survive a move to a training cluster); every \<image\> tag count
must equal len(images); keep a system turn only where it actually
changes behavior (a styling-advice adapter benefits from one, an
attribute-tagging adapter usually doesn't need one at all); and never
mix ground-truth attribute values with free-text hedging like "it looks
like" in the assistant turn — write it as the confident, correct answer
you want the model to imitate.

## 3. Task-by-task data specifications

Each task below gives the goal in one line, a ready JSON example, which
datasets in §4 to start from, how to automate most of the work, and the
one thing a human must still check.

### 3.1 Garment attribute tagging

Goal: given a product photo, output structured attributes (category,
fabric, pattern, color, silhouette, neckline, sleeve, closure).

{"messages": \[

{"role": "user", "content": "\<image\>List the category, silhouette,
neckline, sleeve type, and pattern of this item."},

{"role": "assistant", "content": "Category: blouse. Silhouette: relaxed
fit. Neckline: V-neck. Sleeve: three-quarter, cuffed. Pattern: floral
print."}

\], "images": \["images/blouse_1187.jpg"\]}

Start from: DeepFashion / DeepFashion2 (category + 1,000 attributes +
landmarks), Fashionpedia (27 categories, 294 fine-grained attributes
with segmentation, CC BY 4.0 annotations), the iMaterialist Fashion
attribute dataset (228 attribute classes). Automate with: a
fashion-tuned tagger like FashionCLIP or the pretrained
clothes-segmentation SegFormer for a first-pass label, then have a
teacher VLM (GPT-4V/Claude/Gemini, or a larger Qwen-VL checkpoint) turn
the raw attribute list into the natural-language assistant response.
Human checkpoint: attribute vocabularies from different source datasets
don't line up (one calls it "midi," another "below-knee") — a person has
to define and enforce one canonical attribute taxonomy before any
auto-labeling starts, or your LoRA learns inconsistent vocabulary.

### 3.2 Fashion captioning / product description generation

Goal: given a photo, produce a natural, sales-ready description rather
than a bare attribute list.

{"messages": \[

{"role": "user", "content": "\<image\>Write a one-sentence product
description for this listing."},

{"role": "assistant", "content": "A fluid crepe wrap dress in deep
burgundy, cut for an easy midi length with a self-tie waist that
flatters every body type."}

\], "images": \["images/dress_00231.jpg"\]}

Start from: FACAD (Fashion Captioning Dataset, ~500K images / ~1M
captions, "no commercial use" license — research only),
DeepFashion-MultiModal (text descriptions per image, non-commercial),
H&M or Kaggle Fashion Product Images (title + description fields you can
rewrite in-style). Automate with the ShareGPT4V pattern: generate a
small, fully human-verified gold set with your strongest available
model, then use that gold set either to fine-tune a cheap captioner or
as a rubric/reference for scaling with a cheaper teacher model
(ShareGPT4V, paper). Human checkpoint: brand-voice consistency and
hallucination — a teacher model will confidently invent fabric or fit
claims that aren't visually verifiable; spot-check a statistically
meaningful sample per batch, not just the first few.

### 3.3 Fashion visual question answering (VQA)

Goal: answer a specific question about a garment photo.

{"messages": \[

{"role": "user", "content": "\<image\>What fabric does this dress appear
to be made of, and how can you tell?"},

{"role": "assistant", "content": "It appears to be crepe — the fabric
has a matte, slightly textured surface with a soft drape rather than a
sheen or stiffness."}

\], "images": \["images/dress_00231.jpg"\]}

Start from: same visual sources as attribute tagging (DeepFashion2,
Fashionpedia), reformatted as Q&A rather than flat tags. Automate with a
teacher-VLM prompted to generate diverse question types (material, fit,
occasion, comparison) per image — this is exactly the LLaVA-style
visual-instruction-generation pattern, just applied per-image instead of
from symbolic COCO annotations (LLaVA paper). Human checkpoint: question
diversity — auto-generated VQA collapses into a handful of question
templates unless you explicitly enforce variety (open-ended,
comparative, "why," negative — "is this NOT appropriate for X") in your
generation prompt and check the resulting question-type distribution.

### 3.4 Outfit compatibility / matching

Goal: given two or more garment images, judge whether they work together
and explain why.

{"messages": \[

{"role": "user", "content": "\<image\>\<image\>Rate how well these two
pieces work together as an outfit (1-5) and explain."},

{"role": "assistant", "content": "4/5. The cropped ivory blouse and
olive high-waisted skirt share a muted, neutral palette, and the cropped
hem balances the skirt's volume — though a slimmer shoe would sharpen
the silhouette further."}

\], "images": \["images/top_0091.jpg", "images/skirt_0342.jpg"\]}

Start from: Polyvore Outfits (68K outfits / 261K items, compatible and
incompatible pairings built in — the standard benchmark for this task),
the original smaller Polyvore dataset, Complete-the-Look / STL-Dataset
(Pinterest scene-based complementary-item pairs, contact author for
images). Automate with: Polyvore's existing compatible/incompatible
labels give you the *judgment* for free — you only need a teacher model
to generate the *explanation* text for each labeled pair. Human
checkpoint: negative examples ("why this doesn't work") are the
highest-value and hardest-to-generate-well data — budget
disproportionate human review time there, since a wrong or bland "why
not" teaches the model nothing useful.

### 3.5 Style, trend & occasion classification

Goal: classify overall aesthetic (streetwear, minimalist, bohemian) and
appropriate context (business casual, wedding guest, athleisure).

{"messages": \[

{"role": "user", "content": "\<image\>What style category and occasion
best fit this outfit?"},

{"role": "assistant", "content": "Style: minimalist. Occasion:
smart-casual office wear — the tailored silhouette and neutral palette
read as polished without being formal enough for a black-tie event."}

\], "images": \["images/outfit_0455.jpg"\]}

Start from: full-outfit sources (Polyvore Outfits, H&M catalog with
category/occasion metadata, StreetStyle27K for real-world street style
if you can arrange access via the original authors). This task has the
weakest ready-made label coverage of the ten — most datasets label
garment attributes, not aesthetic/occasion, so plan on synthetic
labeling. Automate with: a teacher VLM prompted against a fixed,
human-defined taxonomy (don't let it invent style names freely, or your
classes won't be consistent across thousands of images). Human
checkpoint: style and occasion labels are culturally and demographically
loaded — have more than one person define the taxonomy, and audit for
skew (e.g. "business casual" examples skewing toward one body type, skin
tone, or gender presentation) before training.

### 3.6 Structured attribute extraction (image → JSON for a PIM system)

Goal: given a photo (and optionally loose text), emit a
machine-parseable JSON object rather than prose — for catalog ingestion
pipelines.

{"messages": \[

{"role": "user", "content": "\<image\>Extract this garment's attributes
as JSON with keys: category, color, pattern, fabric, sleeve_length,
fit."},

{"role": "assistant", "content": "{\\category\\: \\blouse\\, \\color\\:
\\ivory\\, \\pattern\\: \\solid\\, \\fabric\\: \\silk\\,
\\sleeve_length\\: \\three-quarter\\, \\fit\\: \\relaxed\\}"}

\], "images": \["images/blouse_1187.jpg"\]}

Start from: any of the attribute datasets in §3.1, reshaped into a fixed
JSON schema instead of prose. The Roboflow tutorial on this exact
pattern is worth working from directly: How to Fine-Tune Qwen2.5-VL for
JSON Data Extraction (notebook). Automate almost entirely — this is the
most mechanical task on the list once your attribute taxonomy is fixed.
Human checkpoint: schema discipline — validate every generated training
record against a JSON Schema before it goes into the training file;
malformed assistant-turn JSON silently teaches the model to produce
malformed JSON.

### 3.7 Styling advice & conversational shopping assistant

Goal: multi-turn dialogue giving styling recommendations, optionally
grounded in a photo the user uploaded, optionally purely text-described.

{"messages": \[

{"role": "system", "content": "You are a friendly personal stylist for
an online fashion retailer."},

{"role": "user", "content": "I have a work trip and only room for one
dress that can go from meetings to dinner. What should I look for?"},

{"role": "assistant", "content": "Look for a midi-length wrap or sheath
dress in a fabric that resists wrinkling, like crepe or a ponte knit, in
a neutral like navy or burgundy — it reads professional with a blazer
during the day and dressed up with statement earrings and heels at
night."}

\]}

This is the clearest case for **text-only** samples — no image required,
and most of your dialogue variety should come from this route since it's
cheap to generate at scale. Start from: nothing off-the-shelf fits
directly; this is synthetic-first. Automate with: an LLM (not
necessarily a VLM) generating diverse styling scenarios from a seed list
of contexts (occasions, body concerns stated by the user in neutral
terms, budget, climate) — this is squarely what tools like distilabel or
LangChain's synthetic-data generators are built for. Human checkpoint:
this is the task most likely to produce advice that reads as
presumptuous or insensitive about the user's body — have a person review
tone and inclusivity explicitly, not just factual correctness.

### 3.8 Product copywriting / SEO generation (text-only)

Goal: turn structured attributes or a spec sheet into marketing copy or
an SEO title/meta description.

{"messages": \[

{"role": "user", "content": "Write an SEO title (under 60 characters)
and meta description (under 155 characters) for: burgundy crepe wrap
midi dress, V-neck, three-quarter sleeve, self-tie waist."},

{"role": "assistant", "content": "Title: Burgundy Crepe Wrap Midi Dress
\| V-Neck, Tie Waist\nMeta: Flattering burgundy wrap dress in fluid
crepe — V-neck, 3/4 sleeves, self-tie waist. Midi length, easy
day-to-night styling."}

\]}

Start from: your own product catalog's existing structured attributes
(or the attribute JSON your §3.6 adapter now produces) as the input
side; existing well-performing listing copy as the output side if you
have it. Automate almost entirely with an LLM data-generation pipeline
(spec → copy), following the pattern in the OpenAI cookbook's
tag/caption pipeline even though that example is image-driven — the
text-generation half transfers directly. Human checkpoint: brand voice
and legal claims (never let generated copy assert care instructions,
certifications, or sizing guarantees the product doesn't actually have).

### 3.9 Customer review summarization (text-only)

Goal: condense multiple reviews into a short, balanced summary with
sentiment.

{"messages": \[

{"role": "user", "content": "Summarize these reviews in two sentences,
noting the dominant sentiment: \\Runs a full size small, had to
exchange.\\ \\Gorgeous color in person.\\ \\Fabric feels cheap for the
price.\\ \\Perfect for a summer wedding, got so many compliments.\\"},

{"role": "assistant", "content": "Reviewers love the color and say it's
a standout piece for events, but multiple people note it runs small and
question the fabric quality for the price. Overall sentiment: positive
with reservations about sizing and fabric feel."}

\]}

Start from: Amazon Reviews 2023 (Fashion category — 2.5M reviews, 825.9K
items with images, dataset), or your own retailer's review data if
available. Automate almost entirely — summarization from real review
text is one of the more mechanical generation tasks, well-suited to a
teacher LLM with no image involved at all. Human checkpoint: don't let
generated summaries smooth over safety-relevant complaints (allergic
reactions, defects, mislabeled materials) into generic positive-sounding
text — spot-check that negative signal survives summarization.

### 3.10 Size & fit Q&A (text-only, grounded in a size chart)

Goal: answer sizing questions accurately against a specific brand's
actual size chart and fit notes — this is a groundedness task, not a
creativity task.

{"messages": \[

{"role": "user", "content": "Size chart for Wrap Midi Dress: XS(0-2),
S(4-6), M(8-10), L(12-14). Runs true to size, order down one size for an
oversized fit. Customer usually wears a size 10 in fitted dresses. What
size should they order?"},

{"role": "assistant", "content": "Order a Medium — a size 10 falls
within the M range (8-10), and this style runs true to size, so no
adjustment is needed unless they want it oversized, in which case a
Small."}

\]}

Start from: RentTheRunway and ModCloth fit datasets (fit label + body
measurements + catalog size, Kaggle mirror) for realistic fit-outcome
patterns; your own brand's actual size charts for the grounding text
itself — this cannot be sourced from a public dataset since it's
brand-specific. Automate the arithmetic/lookup logic by templating (size
chart + stated measurement → correct size), then have a teacher LLM vary
the phrasing. Human checkpoint: this is the one task on this list with
real downside if wrong (customer orders the wrong size, return costs,
trust damage) — every synthetic size chart or fit claim needs
verification against the actual current chart, and this is a poor
candidate for a model that free-associates instead of looking up
grounded numbers; consider retrieval-augmented answering over
LoRA-memorized numbers for production, and use the LoRA mainly for
tone/phrasing.

## 4. Fashion dataset reference table

| **Dataset**                              | **Content**                                                         | **Size**                    | **License**                                                                 | **Best for**                                   | **Link**                           |
|------------------------------------------|---------------------------------------------------------------------|-----------------------------|-----------------------------------------------------------------------------|------------------------------------------------|------------------------------------|
| DeepFashion                              | Categories, 1,000 attributes, landmarks, retrieval pairs            | ~800K images                | Non-commercial research only, gated                                         | Attribute tagging, VQA                         | mmlab.ie.cuhk.edu.hk               |
| DeepFashion2                             | 13 categories, dense landmarks, segmentation masks, retrieval pairs | ~492K images / 800K items   | Non-commercial research, gated                                              | Attribute tagging, structured extraction       | GitHub                             |
| DeepFashion-MultiModal                   | Parsing masks, keypoints, DensePose, **text descriptions**          | 44K images                  | Non-commercial research                                                     | Captioning                                     | GitHub                             |
| Fashionpedia                             | 27 categories, 294 fine-grained attributes, segmentation            | 46.8K images                | Annotations CC BY 4.0 (images: mixed stock-photo sources, check per-source) | Attribute tagging, structured extraction       | fashionpedia.github.io · HF mirror |
| iMaterialist Fashion (attributes)        | 228 fine-grained attribute classes                                  | ~1M train images (URL-only) | Unstated, cite paper                                                        | Attribute tagging                              | GitHub                             |
| Fashion-IQ                               | Natural-language relative-feedback captions for retrieval           | —                           | CDLA                                                                        | Conversational search / VQA style              | GitHub                             |
| Polyvore Outfits                         | Outfit compatibility labels, item images + text                     | 68.3K outfits / 261K items  | CC BY 4.0 per HF mirror (access may be gated)                               | Outfit compatibility, style classification     | HF                                 |
| FACAD                                    | Fine-grained fashion captions                                       | ~500K images / ~1M captions | **No commercial use**                                                       | Captioning                                     | GitHub                             |
| Fashion200k                              | Product images + description text, detections                       | ~200K images                | Apache-2.0                                                                  | Captioning, attribute tagging                  | GitHub                             |
| Kaggle Fashion Product Images            | Category labels, product descriptions, images                       | ~44K products               | Unstated — verify before commercial use                                     | Attribute tagging, copywriting                 | Kaggle                             |
| H&M Personalized Fashion Recommendations | Product images, 24 attributes/article, purchase history             | 105.5K articles             | Kaggle competition rules                                                    | Attribute tagging, style/occasion, copywriting | Kaggle                             |
| ModaNet                                  | Street-fashion polygon segmentation, 13 categories                  | —                           | CC BY-NC 4.0                                                                | Attribute tagging (real-world/street photos)   | GitHub                             |
| RentTheRunway / ModCloth fit data        | Fit outcome label, body measurements, catalog size                  | 192.5K / 82.8K transactions | Unstated, cite paper                                                        | Size & fit Q&A                                 | Kaggle mirror                      |
| Amazon Reviews 2023 (Fashion)            | Reviews + product images/metadata                                   | 2.5M reviews / 825.9K items | Academic use expected, check repo                                           | Review summarization                           | HF                                 |
| LAION-RVS-Fashion                        | Multi-retailer image + text pairs                                   | 2.95M pairs                 | CC BY-NC 4.0                                                                | Captioning, retrieval                          | HF                                 |
| Complete-the-Look / STL-Dataset          | Scene + complementary product pairs (Pinterest)                     | —                           | Unstated, contact author                                                    | Outfit compatibility                           | GitHub                             |

Read the license column carefully before any commercial use — several of
the most useful datasets (DeepFashion, DeepFashion2,
DeepFashion-MultiModal, FACAD, ModaNet, LAION-RVS-Fashion) are
explicitly non-commercial or share-alike, which is fine for a research
LoRA but not for a production model without separate licensing or a
switch to a commercially-licensed substitute (Fashionpedia's CC BY 4.0
annotations, Polyvore Outfits, Fashion200k's Apache-2.0 license, or your
own catalog data).

## 5. The conversion pipeline: raw data to training JSONL

**Step 1 — source and license triage.** Before touching any dataset, log
its license against your intended use (research LoRA vs. production
model) using the table in §4. This is the cheapest step to skip and the
most expensive to discover you skipped.

**Step 2 — automated visual pre-processing.** For anything that needs
garment localization or a first-pass tag before a teacher model writes
prose: Grounding DINO for open-vocabulary detection (prompt it with
"dress," "collar," "sleeve" — no fashion-specific training needed),
chained with SAM2 for pixel-accurate masks — together this is the
"Grounded-SAM" pattern. For a fast attribute/tag first-pass, FashionCLIP
(CLIP fine-tuned on fashion image-text pairs) does zero-shot tagging
against a candidate vocabulary. For garment-region segmentation
specifically, the pretrained SegFormer clothes model is ready to use
without any training.

**Step 3 — teacher-model instruction generation.** This is where most of
your prose (captions, VQA answers, styling advice, compatibility
explanations) gets written. The established pattern — from LLaVA through
ShareGPT4V — is: prompt the strongest available model (GPT-4V/GPT-4o,
Claude, Gemini, or a larger open Qwen-VL checkpoint) with the image plus
whatever structured signal you already have (attributes, bounding boxes,
existing captions), and have it write the target response in your
desired style and length. The OpenAI cookbook's tag/caption pipeline is
a concrete, runnable three-stage version of this (zero-shot tag → longer
description → condensed caption) worth adapting directly.

**Step 4 — text-only structured-to-natural-language generation.** For
the text-only tasks (styling advice, copywriting, review summarization,
size/fit Q&A), you're turning structured inputs (spec sheets, size
charts, review batches) into natural dialogue. distilabel (Apache-2.0,
from the Argilla team) and LangChain's tabular synthetic-data generator
are the closest things to purpose-built tools here — be aware there is
no mature, dedicated open-source library for the
image-plus-attributes-to-instruction-JSON step in §3, so expect to write
glue code around a model API call rather than finding a turnkey tool.

**Step 5 — dedup, format, and hallucination filtering.** Deduplicate
near-identical generated captions/answers (embedding-similarity
threshold is a common approach). Run every record through a JSON-Schema
validator before it's allowed into the training file — malformed records
fail silently otherwise. For hallucination filtering, a second model as
an automatic judge (does this caption assert anything not visually
verifiable?) catches a meaningful fraction before human review, per the
pattern described in recent VLM hallucination-reduction work ("Generate,
but Verify").

**Step 6 — human review.** Not 100% review of everything — that isn't
affordable at scale and isn't necessary. The defensible pattern (again
following ShareGPT4V): fully human-verify a small gold seed set per task
first, use that to calibrate your generation prompts and/or fine-tune a
cheaper captioner, then do statistical spot-checking (a fixed percentage
per batch/source, higher for higher-stakes tasks) rather than full
review of the bulk-generated data. See §7 for exactly which checkpoints
cannot be skipped regardless of budget.

**Step 7 — split and package.** Train/validation/test split per task
(don't let the same product image appear in both train and val — split
by product ID, not by image). Decide your text-only vs. image+text
mixing ratio deliberately rather than by accident of how much of each
you happened to generate — a healthy minority of general (non-fashion)
text-only instruction data mixed in is also worth considering, since it
helps preserve general language quality (a pattern reported in the
LLaVA-1.5 and Qwen-VL training recipes). Package as JSONL per the schema
in §2, one file per task or one combined file with a task metadata field
if you're training one multi-task adapter.

## 6. Tools that minimize human effort

| **Category**                    | **Tool**                                                      | **Notes**                                                                                                                   |
|---------------------------------|---------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------|
| Annotation platform             | Label Studio                                                  | Open source, ML-assisted labeling, good general-purpose review UI                                                           |
| Annotation platform             | CVAT                                                          | Open source, strong for bounding box/polygon + SAM-assisted labeling                                                        |
| Annotation platform             | Argilla                                                       | Purpose-built for reviewing/correcting LLM-generated instruction data, pulls in model suggestions for humans to accept/edit |
| Annotation platform             | Roboflow Annotate                                             | Model-assisted bounding box/polygon labeling, integrates with Roboflow's Qwen2.5-VL fine-tuning path                        |
| Auto-detection                  | Grounding DINO                                                | Open-vocabulary garment/part detection from text prompts, no fashion-specific training needed                               |
| Auto-segmentation               | SAM2 + Grounded-SAM                                           | Text-prompted pixel masks for garments                                                                                      |
| Auto-tagging                    | FashionCLIP                                                   | Zero-shot fashion attribute/tag classification                                                                              |
| Auto-segmentation (ready model) | SegFormer clothes                                             | Pretrained garment parsing, no training needed                                                                              |
| Teacher-model captioning        | GPT-4V/GPT-4o, Claude, Gemini, or a larger Qwen-VL checkpoint | Generates the prose your smaller LoRA adapter learns to imitate — see §5 Step 3                                             |
| Synthetic text generation       | distilabel                                                    | Pipelines for LLM-generated + filtered synthetic data, text/tabular-oriented                                                |
| Synthetic text generation       | LangChain tabular data generator                              | Structured record → natural-language example generation                                                                     |

## 7. Where human review is non-negotiable

No amount of tooling should skip these:

**Taxonomy definition.** Before any auto-labeling, a person defines the
canonical attribute/style/occasion vocabulary. Every downstream
automation is only as consistent as this one decision, and it's the
cheapest point to fix inconsistency — before generation, not after.

**Size and fit claims.** Wrong sizing advice has real cost (returns,
damaged trust) — every synthetic size-chart example must be checked
against the brand's actual, current chart, not left to model
free-association.

**Bias and representation.** Style, occasion, and styling-advice data
can encode narrow assumptions about body types, skin tones, gender
presentation, and cultural dress norms if the source imagery or
teacher-model outputs skew that way. Audit the *distribution* of your
generated examples, not just individual-item correctness.

**Hallucination in high-confidence prose.** Captions and VQA answers
that assert unverifiable claims (fabric composition, care instructions,
certifications) read as confident and are easy to miss in a skim — this
is exactly what a second-model judge plus targeted human spot-checks (§5
Step 5-6) exist to catch.

**Licensing compliance.** Re-verify at packaging time (Step 7), not just
at sourcing time (Step 1) — it's easy for a non-commercial dataset to
end up mixed into a "production" file after several rounds of processing
if provenance metadata isn't carried through the pipeline.

**Brand voice for generated copy.** Automated copywriting output needs a
final human pass for tone match and to catch any claims (guarantees,
certifications) the product doesn't actually have.

## 8. LoRA hyperparameter starting points

Synthesized from official docs, framework defaults, and real user
configurations found in GitHub issues — treat as starting points to
sweep from, not fixed answers:

| **Setting**                   | **Typical value**                                                                                               | **Notes**                                                                                                                 |
|-------------------------------|-----------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------|
| Rank (r)                      | 8–16 for a light adapter; 128–256 seen in production configs targeting more components                          | Official qwen-vl-finetune default is 8; community forks and larger fine-tunes go up to 128-256                            |
| Alpha                         | Equal to rank, or 2× rank                                                                                       | Common convention across Unsloth, LLaMA-Factory examples                                                                  |
| Dropout                       | 0.0–0.1                                                                                                         | 0.05 is a common middle ground                                                                                            |
| Target modules (default)      | LLM q_proj, k_proj, v_proj, o_proj (+ MLP projections)                                                          | Vision tower and merger left frozen in most framework defaults                                                            |
| Target modules (vision-aware) | Add the ViT/merger via a framework-specific flag (--vision_lora, --tune_mm_vision, finetune_vision_layers=True) | Only worth it if the task needs new *visual* concepts (unusual fabric textures, prints) rather than just new *vocabulary* |
| Vision-tower learning rate    | 5–10× smaller than the LLM's LR                                                                                 | Consistent guidance across the official repo and its community fork whenever the vision tower is trained at all           |
| Quantization + vision LoRA    | Avoid combining                                                                                                 | Explicit warning from 2U1/Qwen-VL-Series-Finetune: use --bits 16 when --vision_lora is enabled                            |

For most of the ten tasks above — which are about teaching correct
*vocabulary and judgment*, not new *visual perception* — starting with
LLM-only LoRA (rank 16, alpha 16, dropout 0.05) and leaving the vision
tower frozen is the sensible default; only add vision-tower LoRA if
evaluation shows the base model's visual features themselves (not its
language output) are the bottleneck.

## 9. Data QA checklist before you start training

- Every \<image\> tag count matches its record's images list length.

- No absolute file paths; all image references resolve from one dataset
  root.

- Attribute/style/occasion vocabulary is consistent across every source
  dataset you pulled from — not just internally consistent within each
  source.

- Train/val/test split by product ID, not by image, so no product leaks
  across splits.

- License noted per source dataset and re-checked at packaging time, not
  just at sourcing time.

- A random spot-check sample (not just the first N records) passes human
  review for hallucination and tone.

- Text-only and image+text ratio was chosen deliberately, and a small
  amount of general (non-fashion) instruction data is mixed in if
  catastrophic forgetting of general ability is a concern.

- JSON-Schema validation run on 100% of records (this step is cheap to
  automate fully — no reason to skip it).

## 10. Curated resources

**Official Qwen-VL docs and architecture** Qwen2-VL — Transformers docs
· Qwen2.5-VL — Transformers docs · Qwen2.5-VL-7B-Instruct model card ·
Qwen2-VL blog · Qwen2.5-VL blog · Qwen2-VL paper · Official
qwen-vl-finetune repo

**Fine-tuning frameworks** LLaMA-Factory (data format) · ms-swift
(dataset docs) · Unsloth vision fine-tuning · Axolotl multimodal docs ·
2U1/Qwen-VL-Series-Finetune · Roboflow maestro

**End-to-end tutorials** Hugging Face Cookbook: Fine-tuning Qwen2-VL-7B
with TRL · philschmid: Fine-tune multimodal LLMs with TRL · Roboflow:
Fine-tune Qwen2.5-VL with a custom dataset · Roboflow: JSON extraction
notebook · Hugging Face: Vision Language Models Explained · Hugging
Face: VLMs 2025 survey

**Synthetic-data / distillation pattern** LLaVA paper · LLaVA GitHub ·
ShareGPT4V · OpenAI Cookbook: tag & caption images with GPT-4V

**Auto-annotation tooling** Grounding DINO · SAM2 · Grounded-SAM ·
FashionCLIP · SegFormer clothes model · distilabel

## 11. Common pitfalls

**Image-tag/image-count mismatch.** The single most common Qwen-VL
training crash — one \<image\> tag per image, no exceptions, checked
programmatically before training, not by eye.

**Assuming one dataset's attribute vocabulary matches another's.**
DeepFashion, Fashionpedia, and iMaterialist all define categories and
attributes slightly differently — merging them without a mapping layer
trains inconsistent vocabulary into the model.

**Treating a teacher-model caption as ground truth without a
verification pass.** Even strong models hallucinate confidently on
fabric, care instructions, and fit claims for fashion imagery
specifically, since these aren't always visually determinable.

**Quantizing while also LoRA-tuning the vision tower.** Multiple sources
flag this as unstable — keep full precision (or at least 16-bit) if the
vision encoder is in the LoRA target set.

**Skipping the license re-check at packaging time.** Non-commercial-only
datasets (DeepFashion family, FACAD, ModaNet, LAION-RVS-Fashion) are
common in this domain — provenance has to survive every processing step,
not just the initial download.

## 12. Minimal path to a first working dataset

If the goal is a first end-to-end result rather than a complete
production pipeline: pick one task (attribute tagging is the easiest to
bootstrap — Fashionpedia's CC BY 4.0 annotations remove the licensing
question), reformat ~2,000–5,000 of its existing annotations into the
ms-swift JSONL schema in §2, add a few hundred text-only samples if the
task has an obvious text-only variant, LoRA-tune with the official
qwen-vl-finetune repo's defaults (rank 8, LLM-only target modules)
following the Hugging Face Cookbook notebook, and only then decide
whether the result justifies investing in the fuller
synthetic-generation pipeline in §5 for the other nine tasks.
