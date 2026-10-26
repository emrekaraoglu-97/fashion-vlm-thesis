"""Thin clients for the teacher model.

Every backend exposes complete(messages, images=None, json_mode=False) -> str.
messages is a list of {"role", "content"} with plain string content; images
is a list of local file paths that replace the <image> markers in the user
turns, in order. Base64 encoding happens here and nowhere else, so the jobs
and the cache only ever see paths.

Which model will be the teacher is not decided, so there is one backend for
anything that speaks the OpenAI chat format (OpenAI itself, a local vLLM or
Ollama server, most hosted providers), one for the Anthropic API, and a fake
one that answers from the prompt without a network so the pipeline can be
run end to end here.
"""
import base64
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

MEDIA_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
               ".webp": "image/webp", ".gif": "image/gif"}

# Only these status codes are worth waiting for. A 400 or a 401 will not get
# better by itself, so it raises straight away.
RETRY_STATUS = {429, 500, 502, 503, 504}


def read_image(path):
    ext = os.path.splitext(path)[1].lower()
    if ext not in MEDIA_TYPES:
        raise ValueError(f"unsupported image type {ext!r}: {path}")
    with open(path, "rb") as f:
        return MEDIA_TYPES[ext], base64.b64encode(f.read()).decode("ascii")


def split_on_markers(text):
    """"Item 1: <image> blouse" -> ["Item 1: ", None, " blouse"], None where an image goes."""
    parts = []
    for i, piece in enumerate(re.split(r"<image>", text)):
        if i:
            parts.append(None)
        if piece:
            parts.append(piece)
    return parts


def check_marker_count(messages, images):
    n = sum(m["content"].count("<image>") for m in messages if m["role"] == "user")
    if n != len(images):
        raise ValueError(f"{n} <image> markers but {len(images)} images")


class HttpClient:
    """Shared retry loop. Subclasses build the request and pick the text out of the reply."""

    def __init__(self, model, temperature=0.7, max_tokens=1024, max_retries=6, timeout=120):
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.max_retries = max_retries
        self.timeout = timeout
        # Running token totals from the API's usage field, so the real cost
        # of a run is known rather than guessed. The runner calls complete()
        # from a few threads, hence the lock.
        self.tokens_in = 0
        self.tokens_out = 0
        self.lock = threading.Lock()

    def count(self, usage, in_key, out_key):
        with self.lock:
            self.tokens_in += usage.get(in_key) or 0
            self.tokens_out += usage.get(out_key) or 0

    def post(self, url, headers, body):
        data = json.dumps(body).encode("utf-8")
        for attempt in range(self.max_retries + 1):
            request = urllib.request.Request(url, data=data, method="POST",
                                             headers={"Content-Type": "application/json", **headers})
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code not in RETRY_STATUS or attempt == self.max_retries:
                    detail = e.read().decode("utf-8", "replace")[:500]
                    raise RuntimeError(f"HTTP {e.code} from {url}: {detail}") from e
                wait = retry_after(e.headers, attempt)
                print(f"HTTP {e.code}, retry {attempt + 1}/{self.max_retries} in {wait:.0f}s")
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                # Dropped connections and proxy hiccups; same treatment as a 503.
                if attempt == self.max_retries:
                    raise
                wait = retry_after(None, attempt)
                print(f"{e.__class__.__name__}: {e}, retry {attempt + 1}/{self.max_retries} in {wait:.0f}s")
            time.sleep(wait)


def retry_after(headers, attempt):
    if headers is not None and headers.get("Retry-After", "").strip().isdigit():
        return min(float(headers["Retry-After"]), 120)
    return min(2 ** attempt, 60)


class OpenAICompatible(HttpClient):
    def __init__(self, model, base_url=None, api_key=None, send_response_format=True, **kw):
        super().__init__(model, **kw)
        self.base_url = (base_url or os.environ.get("TEACHER_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        self.api_key = api_key or os.environ.get("TEACHER_API_KEY") or os.environ.get("OPENAI_API_KEY") or ""
        # A local server does not always implement response_format, and some
        # reject the request outright when it is present.
        self.send_response_format = send_response_format

    def complete(self, messages, images=None, json_mode=False):
        images = images or []
        check_marker_count(messages, images)
        queue = list(images)
        rendered = []
        for m in messages:
            if m["role"] != "user" or "<image>" not in m["content"]:
                rendered.append({"role": m["role"], "content": m["content"]})
                continue
            parts = []
            for piece in split_on_markers(m["content"]):
                if piece is None:
                    media, data = read_image(queue.pop(0))
                    parts.append({"type": "image_url", "image_url": {"url": f"data:{media};base64,{data}"}})
                else:
                    parts.append({"type": "text", "text": piece})
            rendered.append({"role": "user", "content": parts})

        body = {"model": self.model, "messages": rendered,
                "temperature": self.temperature, "max_tokens": self.max_tokens}
        if json_mode and self.send_response_format:
            body["response_format"] = {"type": "json_object"}
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        reply = self.post(self.base_url + "/chat/completions", headers, body)
        self.count(reply.get("usage") or {}, "prompt_tokens", "completion_tokens")
        return reply["choices"][0]["message"]["content"]


class Anthropic(HttpClient):
    def __init__(self, model, api_key=None, **kw):
        super().__init__(model, **kw)
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise SystemExit("ANTHROPIC_API_KEY is not set")

    def complete(self, messages, images=None, json_mode=False):
        images = images or []
        check_marker_count(messages, images)
        queue = list(images)
        system = []
        rendered = []
        for m in messages:
            if m["role"] == "system":
                system.append(m["content"])
                continue
            parts = []
            for piece in split_on_markers(m["content"]) if m["role"] == "user" else [m["content"]]:
                if piece is None:
                    media, data = read_image(queue.pop(0))
                    parts.append({"type": "image", "source": {"type": "base64", "media_type": media, "data": data}})
                else:
                    parts.append({"type": "text", "text": piece})
            rendered.append({"role": m["role"], "content": parts})
        # The Messages API has no plain json_object switch, so the instruction
        # goes in the system prompt and the parsers strip code fences.
        if json_mode:
            system.append("Respond with JSON only, no prose before or after it and no code fences.")

        body = {"model": self.model, "messages": rendered,
                "temperature": self.temperature, "max_tokens": self.max_tokens}
        if system:
            body["system"] = "\n\n".join(system)
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"}
        reply = self.post("https://api.anthropic.com/v1/messages", headers, body)
        self.count(reply.get("usage") or {}, "input_tokens", "output_tokens")
        return "".join(block["text"] for block in reply["content"] if block.get("type") == "text")


class Fake:
    """Answers from the prompt text alone, no network. The replies are shaped
    so the parsers accept them and the number check in the sizefit job passes,
    which is what makes an end-to-end run possible in the sandbox. fail_every
    makes every n-th reply malformed to see the failure counting work."""

    def __init__(self, model, job, fail_every=0):
        self.model = model
        self.job = job
        self.fail_every = fail_every
        self.calls = 0
        self.tokens_in = 0
        self.tokens_out = 0
        self.lock = threading.Lock()

    def complete(self, messages, images=None, json_mode=False):
        check_marker_count(messages, images or [])
        with self.lock:
            self.calls += 1
            calls = self.calls
        user = next(m["content"] for m in reversed(messages) if m["role"] == "user")
        if self.fail_every and calls % self.fail_every == 0:
            return "Sorry, I cannot help with that."
        reply = getattr(self, "reply_" + self.job)(user)
        return reply if isinstance(reply, str) else json.dumps(reply)

    def reply_compat_explanation(self, user):
        titles = re.search(r"Titles: (.*?)\.\nJudgment", user, re.S)
        first = titles.group(1).split(", ")[0].lower() if titles else "first item"
        if "Judgment: not compatible" in user:
            return f"The {first} sits oddly against the rest: its colour and formality pull in a different direction from the other pieces."
        return f"The {first} shares a colour family and level of formality with the other pieces, so the set reads as one outfit."

    def reply_vqa_open(self, user):
        category = re.search(r"Category: (.*?)\.", user)
        noun = category.group(1) if category else "garment"
        return {"questions": [
            {"type": "open", "question": f"How would you describe the overall cut of the {noun}?",
             "answer": f"The {noun} has a straight, unfitted cut that falls in a clean line."},
            {"type": "why", "question": f"Why might this {noun} read as casual?",
             "answer": "The relaxed shape and the plain, unstructured fabric give it a casual look."}]}

    def reply_style_label(self, user):
        return {"style": "classic", "occasion": "smart casual", "confidence": "medium",
                "justification": "Plain tailored pieces in muted colours with no sportswear or evening details."}

    def reply_advice_dialogue(self, user):
        n = int(re.search(r"(\d+) exchanges", user).group(1))
        turns = []
        for i in range(n):
            turns.append({"role": "customer", "content": "I need something for the occasion I described." if i == 0
                          else "That sounds good, anything else?"})
            turns.append({"role": "stylist", "content":
                          "A navy wool blazer over a white cotton shirt would suit it, because the dark colour reads smart and the cotton breathes."
                          if i == 0 else "Add brown leather loafers; the warm tone softens the navy."})
        return {"dialogue": turns}

    def reply_sizefit_paraphrase(self, user):
        customer = re.search(r"Customer: (.*?)\nAssistant: ", user, re.S).group(1)
        assistant = re.search(r"\nAssistant: (.*?)\nReturn JSON", user, re.S).group(1)
        return {"customer": "Hi! " + customer, "assistant": "Sure. " + assistant}


def make_client(backend, model, job=None, fail_every=0, send_response_format=True, **kw):
    """kw is temperature, max_tokens, max_retries; the other two only matter to one backend each."""
    if backend == "openai_compatible":
        return OpenAICompatible(model, send_response_format=send_response_format, **kw)
    if backend == "anthropic":
        return Anthropic(model, **kw)
    if backend == "fake":
        return Fake(model, job, fail_every=fail_every)
    raise SystemExit(f"unknown backend {backend!r}; use openai_compatible, anthropic or fake")
