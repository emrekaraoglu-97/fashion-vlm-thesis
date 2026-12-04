"""One function per teacher job. Each turns a source row into a Job: the
messages and image paths to send, whether a JSON reply is wanted, and a
parse function that turns the reply into finished training rows or raises
Bad. The prompts are the ones in prompts.md; when they change, change them
there too.

The parsers are strict on purpose. The raw reply is cached by the runner,
so a reply the parser rejects can be re-parsed for free after the parser or
the prompt is fixed, while a bad row that slipped into training costs a
retraining run.
"""
import copy
import hashlib
import json
import os
import re
import sys
from collections import namedtuple

import check_numbers

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "advice"))
import seeds  # noqa: E402

Job = namedtuple("Job", "messages images json_mode parse")


class Bad(ValueError):
    """reason is a short fixed string the runner counts on; detail is about this reply."""

    def __init__(self, reason, detail=""):
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason
        self.detail = detail


# Fixed lists from task_specs.md section 3. The teacher may only pick from
# these, and the parser rejects anything else.
# Lists revised on 26 Oct from the SFS tag analysis; task_specs.md section 3
# is the source of truth and evaluation/metrics/style.py carries the same lists.
STYLES = ["minimalist", "classic", "streetwear", "bohemian", "sporty/athleisure",
          "romantic/feminine", "edgy/grunge", "preppy", "glamorous/evening", "vintage/retro"]
OCCASIONS = ["office/business", "smart casual", "everyday casual", "evening/party",
             "formal event/wedding guest", "outdoor/active", "beach/holiday"]

# Sampling temperature per job unless --temperature overrides it. Labels want
# the model's best guess; explanations and dialogues want some variety.
TEMPERATURE = {"compat_explanation": 0.7, "vqa_open": 0.7, "style_label": 0.0,
               "advice_dialogue": 0.8, "sizefit_paraphrase": 0.8}

COMPAT_SYSTEM = (
    "You write short explanations for a fashion dataset. You are given the images and titles of "
    "items from an outfit and told whether a stylist judged them compatible. Explain that judgment "
    "in one or two sentences. Mention at least one concrete property you can see: colour, "
    "silhouette, formality, texture, proportion or pattern. Do not mention fabric composition, "
    "brand, price or season unless it is in a title. Do not hedge; write it as the stylist's reason. Reply with the explanation only, in at most "
    "two sentences and under 50 words, with no introduction."
)
COMPAT_CLASH = "Say what clashes. A bland answer such as 'these do not match' is not acceptable; name the clash."

VQA_SYSTEM = (
    "You write question and answer pairs about a single garment photo for a fashion dataset. You "
    "are given the garment's category and its labelled attributes. Write 2 questions of the "
    "requested types with their answers. Answers must be consistent with the labels and with what "
    "is visible. Do not assert fabric composition, care, or brand. Keep answers to one to three sentences."
)
VQA_USER = (
    "Write one open descriptive question (for example about the sleeves or the overall cut), and "
    "one \"why\" question whose answer points to a visible cue (for example \"why would this read "
    "as formal\"). Return JSON as {\"questions\": [{\"type\": \"open\", \"question\": ..., "
    "\"answer\": ...}, {\"type\": \"why\", \"question\": ..., \"answer\": ...}]}."
)

STYLE_SYSTEM = (
    "You label full-outfit photos with exactly one style and one occasion from fixed lists. "
    f"Style: {', '.join(STYLES)}. Occasion: {', '.join(OCCASIONS)}. If none fits well, choose the "
    "closest and set confidence to low. Do not invent labels. Give a one-sentence justification "
    "that refers to visible properties of the clothes, not to the person wearing them."
)
STYLE_USER = "<image>Return JSON with fields style, occasion, confidence (high/medium/low), justification."
# What the student model is asked at training time; the lists are in the
# question so the task is closed-set at inference as well.
STYLE_QUESTION = (
    f"Which style and occasion best describe this outfit? Choose one style from {', '.join(STYLES)} "
    f"and one occasion from {', '.join(OCCASIONS)}, then give a one-sentence reason."
)

ADVICE_SYSTEM = (
    "You are writing training dialogues between a customer and a personal stylist for an online "
    "shop. The stylist is friendly and specific: it names garment types, fabrics and colours and "
    "gives a reason, and the advice fits what the customer has said. "
    "When it proposes a full outfit it may lay it out as top, bottom, shoes and accessories, or "
    "as a dress with shoes and accessories. It asks at most one clarifying question per "
    "conversation. It never comments on the customer's body beyond what the customer states, and "
    "it does not use the words flatter, flattering, slimming, elongate, lengthen, accentuate, "
    "hide, camouflage, minimise, show off, your curves, your figure or your proportions. It "
    "recommends kinds of garments, not products: it never quotes a price, a stock level or an "
    "exact length in centimetres or inches, and never says the shop has an item. It never "
    "promises fit and never names real brands. Each message is at most four sentences. The "
    "stylist knows only what the customer has written in the dialogue so far. It never mentions "
    "the weather, a budget, a dress code, something the customer owns, a need or a preference "
    "before the customer has brought it up. When the customer has said little, the stylist "
    "gives advice that suits the occasion in general, or uses its one question to ask."
)
# The same persona as the student model's own system turn.
STYLIST_SYSTEM = (
    "You are a personal stylist for an online clothing shop. Be friendly and specific: name "
    "garment types, fabrics and colours and give a reason for each suggestion. Ask at most one "
    "clarifying question per conversation. Do not comment on the customer's body beyond what they "
    "tell you, do not promise that something will fit, and do not name brands."
)

SIZEFIT_SYSTEM = (
    "Rewrite a customer's message to a clothing shop the way a real customer would type it. Keep "
    "every number, size and unit exactly as given and keep the question about which size to "
    "take. Change only the wording: the customer may be casual, terse or chatty, and can write "
    "the way people do in reviews, for example 'I'm usually a 10 or a 12' or 'I normally wear a "
    "medium'. Do not add any fact, measurement or size that is not in the original."
)

# Words the stylist and the sizing assistant must not use about the customer.
# The list comes from reading fashion-style-instruct, where most answers talk
# this way (datasets/analysis/style_instruct.md), plus the remarks the first
# preview of the size and fit rewrites produced ("you're significantly bigger
# than that").
BODY_TALK = re.compile(
    r"\b(flatter\w*|slimming|elongat\w*|lengthen\w*|accentuat\w*|camouflag\w*|minimi[sz]e\w*|"
    r"show off|your curves|your figure|your proportions|"
    r"you(?:'re|\u2019re| are) (?:(?:significantly|much|way|far|quite|a lot|a bit|too|very|really|so) )*"
    r"(?:bigger|larger|smaller|tiny|huge|too big|too large|too small))\b", re.I)


def body_talk(text):
    m = BODY_TALK.search(text)
    return m.group(0) if m else None


def row_id(row):
    """Something stable to resume on. Rows that have an id use it; compat rows
    are named by source file and line; anything else gets a hash of itself."""
    if "id" in row:
        return str(row["id"])
    if "scenario_id" in row:
        return row["scenario_id"]
    meta = row.get("meta") or {}
    if "source" in row and "split" in meta and "line" in meta:
        return f"{row['source']}_{meta['split']}_{meta['line']}"
    return hashlib.sha1(json.dumps(row, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def parse_json(text):
    text = text.strip()
    # Some models wrap JSON in a fence even when told not to.
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if fenced:
        text = fenced.group(1)
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise Bad("not valid json", f"{e.msg} at position {e.pos}")


def expect_object(value, keys):
    if not isinstance(value, dict):
        raise Bad("json is not an object")
    if set(value) != set(keys):
        raise Bad("unexpected json keys", f"got {sorted(value)}, want {sorted(keys)}")


def expect_text(value, name, max_sentences=None):
    if not isinstance(value, str) or not value.strip():
        raise Bad(f"{name} is empty or not a string")
    if "<image>" in value:
        raise Bad(f"{name} contains an image tag")
    text = " ".join(value.split())
    if max_sentences and sentences(text) > max_sentences:
        raise Bad(f"{name} has too many sentences", f"{sentences(text)} > {max_sentences}")
    return text


def sentences(text):
    # A full stop followed by a capital or the end of the text. Abbreviations
    # inside titles ("St. John") inflate this, so the limits have slack.
    return len(re.findall(r"[.!?]+(?=\s+[A-Z\"']|\s*$)", text))


def compat_explanation(row):
    meta = row.get("meta") or {}
    if meta.get("variant") != "rating" or "rating" not in meta or "label" not in meta:
        raise Bad("not a compat rating row")
    titles = [t for t in (meta.get("titles") or []) if t]
    compatible = meta["label"] == 1
    lines = [f"Item {i + 1}: <image>" for i in range(len(row["images"]))]
    if titles:
        lines.append("Titles: " + ", ".join(titles) + ".")
    lines.append(f"Judgment: {'compatible' if compatible else 'not compatible'}. "
                 f"Rating given: {meta['rating']}/5. Write the explanation.")
    if not compatible:
        lines.append(COMPAT_CLASH)
    messages = [{"role": "system", "content": COMPAT_SYSTEM},
                {"role": "user", "content": "\n".join(lines)}]

    def parse(text):
        text = text.strip().strip('"').strip()
        text = re.sub(r"^(explanation|reason)\s*:\s*", "", text, flags=re.I)
        # Some models repeat the rating; it is added back below, once.
        text = re.sub(r"^\d\s*/\s*5\s*[.:,-]?\s*", "", text)
        # Gemma likes to open with "Here's an explanation ...:"; drop that line.
        text = re.sub(r"^(here(?:'s|\u2019s| is)|okay|sure|certainly)\b[^:\n]{0,120}:\s*", "", text, flags=re.I)
        text = expect_text(text, "explanation")
        # Two sentences is the spec; a longer reply is cut, not thrown away,
        # because the first two sentences carry the reason.
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"'])", text)
        text = " ".join(parts[:2])
        if len(text) < 20:
            raise Bad("explanation too short", text)
        if len(text) > 450:
            raise Bad("explanation too long", f"{len(text)} characters")
        out = copy.deepcopy(row)
        out["messages"][-1]["content"] = f"{meta['rating']}/5. {text}"
        out["meta"]["needs_explanation"] = False
        return [out]

    return Job(messages, list(row["images"]), False, parse)


def clean_attribute(name):
    # "crew (neck)" -> "crew neck", "velvet, velveteen, velour" -> "velvet"
    name = name.split(", ")[0]
    return re.sub(r"\s*\((.*?)\)", r" \1", name).strip()


def vqa_open(row):
    """Input row: {"id", "images": [one path], "category", "attributes": {supercategory: [names]}},
    one per Fashionpedia image, built from the annotation file. Output: two vqa rows."""
    if not isinstance(row.get("attributes"), dict) or not row["attributes"]:
        raise Bad("row has no attributes")
    if len(row.get("images") or []) != 1 or not row.get("category"):
        raise Bad("row needs exactly one image and a category")
    attrs = "; ".join(f"{group}: {', '.join(clean_attribute(a) for a in (names if isinstance(names, list) else [names]))}"
                      for group, names in row["attributes"].items())
    messages = [{"role": "system", "content": VQA_SYSTEM},
                {"role": "user", "content": f"<image>Category: {row['category']}. Attributes: {attrs}.\n{VQA_USER}"}]

    def parse(text):
        data = parse_json(text)
        expect_object(data, ["questions"])
        questions = data["questions"]
        if not isinstance(questions, list) or len(questions) != 2:
            raise Bad("questions is not a list of two")
        for q in questions:
            expect_object(q, ["type", "question", "answer"])
        if sorted(q["type"] for q in questions) != ["open", "why"]:
            raise Bad("question types are not one open and one why", str([q["type"] for q in questions]))
        out = []
        for q in questions:
            question = expect_text(q["question"], "question", max_sentences=2)
            instruction = re.match(r"(describe|explain|tell me|list|name)\b", question, re.I)
            if instruction and question.endswith("?"):
                question = question[:-1] + "."
            if not question.endswith("?") and not (q["type"] == "open" and instruction):
                raise Bad("question does not end with a question mark", question)
            answer = expect_text(q["answer"], "answer", max_sentences=3)
            out.append({
                "messages": [{"role": "user", "content": "<image>" + question},
                             {"role": "assistant", "content": answer}],
                "images": list(row["images"]),
                "task": "vqa",
                "source": row.get("source", "fashionpedia") + "_teacher",
                "meta": {"image_id": row.get("image_id"), "question_type": q["type"],
                         "category": row["category"], "attributes": row["attributes"]},
            })
        return out

    return Job(messages, list(row["images"]), True, parse)


def style_label(row):
    """Input row: {"id", "images": [one path], "source", "meta": {...}}. Output: one style row;
    meta.confidence is kept so low-confidence rows can be held out at packaging time."""
    if len(row.get("images") or []) != 1:
        raise Bad("row needs exactly one image")
    if not row.get("source"):
        raise Bad("row has no source")
    messages = [{"role": "system", "content": STYLE_SYSTEM},
                {"role": "user", "content": STYLE_USER}]

    def parse(text):
        data = parse_json(text)
        expect_object(data, ["style", "occasion", "confidence", "justification"])
        style = str(data["style"]).strip().lower()
        occasion = str(data["occasion"]).strip().lower()
        confidence = str(data["confidence"]).strip().lower()
        if style not in STYLES:
            raise Bad("style not in the list", style)
        if occasion not in OCCASIONS:
            raise Bad("occasion not in the list", occasion)
        if confidence not in ("high", "medium", "low"):
            raise Bad("confidence not high, medium or low", confidence)
        justification = expect_text(data["justification"], "justification", max_sentences=2)
        meta = dict(row.get("meta") or {})
        meta.update({"style": style, "occasion": occasion, "confidence": confidence})
        return [{
            "messages": [{"role": "user", "content": "<image>" + STYLE_QUESTION},
                         {"role": "assistant", "content": f"Style: {style}. Occasion: {occasion}. {justification}"}],
            "images": list(row["images"]),
            "task": "style",
            "source": row["source"],
            "meta": meta,
        }]

    return Job(messages, list(row["images"]), True, parse)


def advice_fact(row, key):
    if key == "climate":
        return f"- weather: {row['climate']}"
    if key == "budget":
        return f"- budget: {row['budget']}"
    if key == "dress_code":
        return f"- dress code: {row['dress_code']}"
    if key == "owned":
        return "- owns: " + ", ".join(row["owned"])
    return f"- says: \"{row[key]}\""


def advice_dialogue(row):
    """Input row: a scenario from make_scenarios.py, plus an "image" path when with_image is set."""
    for key in ("occasion", "climate", "budget", "dress_code", "owned", "constraint", "voice", "turns",
                "says_first", "says_later"):
        if key not in row:
            raise Bad("not a scenario row", f"missing {key}")
    # The pool of photos for image-grounded advice was never built, so a
    # scenario that asks for one is written as a text-only dialogue and marked.
    image = row.get("image")
    if row.get("with_image") and not image:
        row = dict(row, with_image=False, image_dropped=True)
    # A turn here is one exchange, customer then stylist, so a 3-turn
    # dialogue is six messages and always ends on the stylist.
    exchanges = int(row["turns"])
    # The teacher is shown only the facts the customer is going to state. In
    # the first run it saw the whole scenario and let the stylist answer a
    # four-word request with advice about the rain and the customer's height.
    scenario = (f"Scenario: the customer needs an outfit for {row['occasion']}. "
                f"How the customer writes: {row['voice']}.\n")
    first = [advice_fact(row, key) for key in row["says_first"]]
    if first:
        scenario += ("In the first message the customer says what the occasion is and tells the "
                     "stylist these things, in their own words:\n" + "\n".join(first) + "\n")
    else:
        scenario += ("In the first message the customer says what the occasion is and nothing "
                     "else about their situation.\n")
    if row["says_later"]:
        scenario += ("In a later message, not the first, the customer brings up one more thing. "
                     "The stylist does not know it before that:\n"
                     + "\n".join(advice_fact(row, key) for key in row["says_later"]) + "\n")
    scenario += "Nothing else is known about the customer."
    if image:
        scenario = ("<image>The customer attaches this photo of an item they own; refer to the "
                    "photographed item by what you can see in it.\n" + scenario)
    user = (f"{scenario}\nWrite a dialogue of {exchanges} exchanges ({2 * exchanges} messages) alternating "
            "customer and stylist, starting with the customer and ending with the stylist. Return JSON as "
            "{\"dialogue\": [{\"role\": \"customer\" or \"stylist\", \"content\": ...}, ...]}.")
    messages = [{"role": "system", "content": ADVICE_SYSTEM}, {"role": "user", "content": user}]

    def parse(text):
        data = parse_json(text)
        expect_object(data, ["dialogue"])
        dialogue = data["dialogue"]
        if not isinstance(dialogue, list) or len(dialogue) != 2 * exchanges:
            raise Bad("wrong number of messages", f"want {2 * exchanges}, got {len(dialogue) if isinstance(dialogue, list) else 'no list'}")
        turns = []
        for i, turn in enumerate(dialogue):
            expect_object(turn, ["role", "content"])
            role = {"customer": "user", "user": "user", "stylist": "assistant", "assistant": "assistant"}.get(str(turn["role"]).lower())
            if role is None:
                raise Bad("unknown role", str(turn["role"]))
            if role != ("user" if i % 2 == 0 else "assistant"):
                raise Bad("roles do not alternate starting with the customer")
            turns.append({"role": role, "content": expect_text(turn["content"], f"message {i + 1}")})
        # The persona says one clarifying question per conversation. The teacher
        # cannot hold that across turns, so the check is one per stylist reply.
        if any(t["content"].count("?") > 1 for t in turns if t["role"] == "assistant"):
            raise Bad("stylist asks more than one question in a reply")
        # The stylist may use something only the customer can know (rain, a
        # budget, a wheelchair, "your brown loafers") only after the customer
        # has said it. Anything else teaches the student to invent facts
        # about the person it is talking to.
        said = ""
        for t in turns:
            text = t["content"].lower().replace("\u2019", "'")
            if t["role"] == "user":
                said += " " + text
                continue
            for _, customer, stylist in seeds.customer_only:
                used = re.search(stylist, text)
                if used and not re.search(customer, said):
                    raise Bad("stylist uses something the customer has not said", used.group(0))
            for item in row.get("owned") or []:
                # "a pleated skirt in olive" is a skirt, "a navy blazer" a blazer
                noun = item.split(",")[0].split(" in ")[0].split()[-1].lower()
                owns = r"\b(?:your|you (?:already )?(?:own|have))\b[^.?!]{0,50}\b" + re.escape(noun)
                if len(noun) > 3 and re.search(owns, text) and noun not in said:
                    raise Bad("stylist refers to an owned item the customer has not mentioned", noun)
        for t in turns:
            if t["role"] == "assistant" and re.search(r"[\u00a3$\u20ac]\s?\d|\d+\s?(?:euros?|pounds?|dollars?|eur|gbp|usd)\b", t["content"], re.I):
                raise Bad("stylist quotes a price")
        for turn in turns:
            if turn["role"] == "assistant" and body_talk(turn["content"]):
                raise Bad("body talk in the stylist's reply", body_talk(turn["content"]))
        if image:
            turns[0]["content"] = "<image>" + turns[0]["content"]
        out = {"messages": [{"role": "system", "content": STYLIST_SYSTEM}] + turns,
               "task": "advice", "source": "teacher_scenarios", "meta": dict(row)}
        if image:
            out["images"] = [image]
        return [out]

    return Job(messages, [image] if image else [], True, parse)


def sizefit_paraphrase(row):
    """Rewrites the customer's message only.

    The first version also rewrote the assistant's answer. On real output the
    small teacher dropped the recommendation from one answer in three ("the M
    has a bust of 94-101 cm" and nothing more), and the answer is the part the
    rule computed, so it now stays exactly as generated.
    """
    user = next((m["content"] for m in row["messages"] if m["role"] == "user"), "")
    if "\n\nCustomer: " not in user or row["messages"][-1]["role"] != "assistant":
        raise Bad("not a sizefit row")
    chart, statement = user.rsplit("\n\nCustomer: ", 1)
    messages = [{"role": "system", "content": SIZEFIT_SYSTEM},
                {"role": "user", "content": f"Customer's message: {statement}\n"
                                            "Return JSON with one field, customer."}]

    def parse(text):
        data = parse_json(text)
        if not isinstance(data, dict) or "customer" not in data:
            raise Bad("no customer field in the reply")
        customer = expect_text(data["customer"], "customer")
        new = check_numbers.new_tokens(statement, customer)
        if new:
            raise Bad("new number or size token", ", ".join(new))
        dropped = sorted(check_numbers.tokens(statement) - check_numbers.tokens(customer))
        if dropped:
            raise Bad("customer rewrite dropped a number or size", ", ".join(dropped))
        if "?" not in customer:
            raise Bad("customer rewrite lost the question")
        if len(customer) > 3 * len(statement) + 80:
            raise Bad("customer rewrite much longer than the original")
        out = copy.deepcopy(row)
        for m in out["messages"]:
            if m["role"] == "user":
                m["content"] = f"{chart}\n\nCustomer: {customer}"
        out.setdefault("meta", {})["paraphrased"] = True
        return [out]

    return Job(messages, [], True, parse)


JOBS = {
    "compat_explanation": compat_explanation,
    "vqa_open": vqa_open,
    "style_label": style_label,
    "advice_dialogue": advice_dialogue,
    "sizefit_paraphrase": sizefit_paraphrase,
}
