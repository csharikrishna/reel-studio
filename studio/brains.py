"""The language models that can direct a video: Gemini, NVIDIA, any OpenAI-compatible service, or local Ollama.

They are tried in order. If one has reached its limit or no longer offers a model, the next takes over."""
import base64
import json
import os
import re
import time

from .common import settings
from .net import ServiceError, call

GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai"
NVIDIA = "https://integrate.api.nvidia.com/v1"
OLLAMA = "http://127.0.0.1:11434/v1"

# Ordered by latency, free-tier reliability, and JSON quality. Names change often, so each list is compared with what the service offers today.
# For small jobs: fast and with a large free allowance.
GEMINI_MODELS = ("gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3-flash-preview", "gemini-3.5-flash", "gemini-flash-lite-latest")
# For inventing and writing the story, where a better model is heard in every line. The free allowance is small (some 20
# requests a day), so nothing else uses them; when it is used up, the fast models take over.
GEMINI_WRITERS = ("gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash")
NVIDIA_MODELS = ("moonshotai/kimi-k3.1-pro", "z-ai/glm-5.3-flash", "minimaxai/minimax-m3.1-flash", "nvidia/nemotron-3.5-super-vl-120b-a12b", "deepseek-ai/deepseek-v4.1-flash", "nvidia/nemotron-3-ultra-550b-a55b")
SEES = re.compile(r"gemini|kimi-k3|glm-5|minimax-m3|-vl|vision|gemma-?[34]|qwen3\.?\d*-?(vl|omni)|gpt-[45]|claude|llava|pixtral", re.I)
DAILY_COOLDOWN = 1800   # 30 minutes when a daily quota is exhausted
BUSY_COOLDOWN = 60      # at most 60 seconds on HTTP 503 / overload / timeout so we fall back fast
_OVERLOAD = re.compile(r"\b503\b|unavailable|overload|temporarily|rate.?limit|timeout|timed out", re.I)


def key(name):
    """A saved key, or the usual environment variable."""
    return settings().get(f"{name}_key") or os.environ.get({"gemini": "GEMINI_API_KEY", "nvidia": "NVIDIA_API_KEY", "sarvam": "SARVAM_API_KEY"}[name], "")


class Brain:
    def __init__(self, name, url, secret, models, gap=0.0):
        self.name, self.url, self.secret, self.models, self.gap = name, url, secret, models, gap

    def headers(self):
        return {"Authorization": f"Bearer {self.secret}"} if self.secret else {}

    def offered(self, timeout=20):
        reply = call(f"{self.url}/models", headers=self.headers(), service=self.name, timeout=timeout, attempts=2)
        return [str(m.get("id", "")).removeprefix("models/") for m in reply.get("data") or []]


def available(quick=False):
    values = settings()
    brains = []
    if values["writer_url"]:
        brains.append(Brain("Your script service", values["writer_url"].rstrip("/"), values["writer_key"], (values["writer_model"],) if values["writer_model"] else ()))
    if key("gemini"):
        brains.append(Brain("Gemini", GEMINI, key("gemini"), GEMINI_MODELS, gap=0.5))
    if key("nvidia"):
        brains.append(Brain("NVIDIA", NVIDIA, key("nvidia"), NVIDIA_MODELS, gap=1.6))
    if not quick:
        try:
            local = Brain("Ollama", OLLAMA, "", ())
            names = [m for m in local.offered(timeout=1.5) if "embed" not in m]
            if names:
                local.models = tuple(names)
                brains.append(local)
        except ServiceError:
            pass  # Ollama is simply not running
    first = values.get("brain") or "auto"
    return sorted(brains, key=lambda b: b.name.lower() != first) if first != "auto" else brains


BLIND = "\n\nThe pictures cannot be shown to you. Use only what the text says about them and do not guess details of a photo."


def ask(system, user, images=(), tell=lambda text: None, cancelled=lambda: False, need="scenes", must_see=False, craft=False):
    """One question, answered as a JSON object that has the field `need`. Returns (answer, who answered).

    `images` are (label, JPEG bytes) pairs. With must_see only models that can look at pictures are asked.
    With craft the answer is worth waiting for: the best writers are asked first."""
    brains = available()
    if not brains:
        raise ServiceError("To plan a reel from an idea, the studio needs a language model. Add a free Gemini or NVIDIA key in Settings.", "key")
    problems, line, backup, daily_backup = [], [], [], []
    now = time.monotonic()
    for brain in brains:
        models = list(brain.models)
        if craft and brain.name == "Gemini":
            models = list(dict.fromkeys((*GEMINI_WRITERS, *models)))
        if len(models) != 1:
            try:
                offered = brain.offered()
                models = [m for m in models if m in offered] or models or offered[:1]
            except ServiceError as exc:
                if exc.kind in ("key", "network"):
                    problems.append(_scrub(str(exc), brain.secret))
                    continue
        if images:  # a model that can see goes first
            models.sort(key=lambda m: not SEES.search(m))
        allowed = [m for m in models[:7 if craft else 5] if SEES.search(m) or not must_see]
        for m in allowed:
            if _tired.get(m, 0) <= now:
                _daily_locked.discard(m)
                line.append((brain, m))
            elif m in _daily_locked:
                daily_backup.append((brain, m))
            else:
                backup.append((brain, m))
    if images and not must_see:  # any model that can see is better than a blind one
        line.sort(key=lambda pair: not SEES.search(pair[1]))
    # Put non-daily locked models at the end of the line, soonest free first.
    if backup:
        line += sorted(backup, key=lambda pair: _tired.get(pair[1], 0))
    elif not line and daily_backup:
        line = sorted(daily_backup, key=lambda pair: _tired.get(pair[1], 0))
    lost = set()
    for number, (brain, model) in enumerate(line):
        if brain.name in lost:
            continue
        sees = bool(SEES.search(model))
        tell(f"{brain.name} is thinking ({model.split('/')[-1]})")
        last = not any(other.name not in lost for other, _ in line[number + 1:])
        started = time.monotonic()
        _counts["attempts"] += 1
        try:
            answer = _chat(brain, model, system, user + (BLIND if images and not sees else ""), images if sees else (), cancelled, last, craft)
            if need not in answer:
                raise ServiceError(f"{brain.name} gave an incomplete answer.", "incomplete")
            _counts["ok"] += 1
            _record_health(brain.name, model, ok=True, latency_s=time.monotonic() - started)
            _daily_locked.discard(model)
            return answer, f"{brain.name}, {model}"
        except ServiceError as exc:
            _counts["failed"] += 1
            safe_msg = _scrub(str(exc), brain.secret)
            problems.append(f"{model.split('/')[-1]}: {safe_msg}")
            wait = cooldown_for(exc)
            until = time.monotonic() + wait if wait else 0.0
            if wait:
                _tired[model] = until
                if getattr(exc, "daily", False):
                    _daily_locked.add(model)
            _record_health(brain.name, model, ok=False, latency_s=time.monotonic() - started, error=safe_msg, kind=getattr(exc, "kind", ""), cooldown_until=until)
            if exc.kind in ("key", "network"):
                lost.add(brain.name)
    if not problems:
        raise ServiceError("No connected language model can look at pictures.", "model")
    raise ServiceError("No language model could answer. " + " | ".join(dict.fromkeys(problems[-3:])), "quota")


_tired = {}
_daily_locked = set()
_health = {}
_counts = {"ok": 0, "failed": 0, "attempts": 0}


def reset_counts():
    """Reset per-video LLM request counters."""
    _counts.update(ok=0, failed=0, attempts=0)


def counts():
    """Return a copy of the current LLM request counters: {ok, failed, attempts}."""
    return dict(_counts)


def _scrub(text, secret=""):
    """Never let a secret key leak into errors, logs or health snapshots."""
    text = str(text or "")
    if secret:
        text = text.replace(secret, "[key]")
    return text


def cooldown_for(exc, busy_cooldown=BUSY_COOLDOWN, daily_cooldown=DAILY_COOLDOWN):
    """How many seconds to cool a model down after `exc` (0 means do not cool down)."""
    if getattr(exc, "daily", False):
        return daily_cooldown
    kind = getattr(exc, "kind", "")
    if kind == "incomplete":
        return 0
    if kind in ("busy", "slow") or _OVERLOAD.search(str(exc)):
        return busy_cooldown
    return 0


def _record_health(provider, model, ok=True, latency_s=None, error=None, kind="", cooldown_until=0.0):
    now_wall = time.time()
    entry = _health.setdefault(model, {
        "provider": provider,
        "ok": 0,
        "errors": 0,
        "last_ok": None,
        "last_error": "",
        "last_error_kind": "",
        "last_latency_s": None,
        "cooldown_until": 0.0,
    })
    entry["provider"] = provider
    if latency_s is not None:
        entry["last_latency_s"] = round(max(0.0, float(latency_s)), 3)
    if ok:
        entry["ok"] += 1
        entry["last_ok"] = now_wall
        entry["cooldown_until"] = 0.0
    else:
        entry["errors"] += 1
        entry["last_error"] = str(error or "")[:240]
        entry["last_error_kind"] = str(kind or "")
        if cooldown_until:
            entry["cooldown_until"] = cooldown_until


def health():
    """Structured snapshot of provider/model health (never contains keys)."""
    now = time.monotonic()
    out = {}
    for model, entry in _health.items():
        remaining = max(0.0, round(_tired.get(model, entry.get("cooldown_until", 0.0)) - now, 1))
        out[model] = {
            "provider": entry["provider"],
            "ok": entry["ok"],
            "errors": entry["errors"],
            "last_ok": entry["last_ok"],
            "last_error": entry["last_error"],
            "last_error_kind": entry["last_error_kind"],
            "last_latency_s": entry["last_latency_s"],
            "cooling_down": remaining > 0,
            "remaining_cooldown_s": remaining,
        }
    return out


def reset_health():
    """Clear in-memory cooldowns and health counters."""
    _tired.clear()
    _daily_locked.clear()
    _health.clear()
    reset_counts()


def _chat(brain, model, system, user, images, cancelled, patient, craft=False):
    content = user
    if images:
        content = [{"type": "text", "text": user}]
        for label, data in images:
            content += [{"type": "text", "text": label}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(data).decode()}}]
    payload = {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}], "max_tokens": 32000, "response_format": {"type": "json_object"}}
    timeout = 180 if patient or brain.name == "Ollama" else 90 if craft else 60
    attempts = 3 if patient else 2
    for option in ("response_format", "max_tokens", None):  # some models do not know an option: leave it out and ask again
        try:
            reply = call(f"{brain.url}/chat/completions", payload, brain.headers(), brain.name, timeout=timeout, gap=brain.gap, attempts=attempts, cancelled=cancelled, patient=patient)
            break
        except ServiceError as exc:
            if exc.kind != "other" or option is None:
                raise
            payload.pop(option)
    try:
        choice = reply["choices"][0]
        text = choice["message"]["content"] or ""
        if isinstance(text, list):
            text = "".join(part.get("text", "") for part in text)
    except (KeyError, IndexError, TypeError) as exc:
        raise ServiceError(f"{brain.name} sent an empty answer.", "incomplete") from exc
    if choice.get("finish_reason") == "length":
        raise ServiceError(f"The answer of {brain.name} was cut off.", "incomplete")
    return parse(text, brain.name)


def parse(text, name="The model"):
    """Find the JSON object in an answer, whatever is written around it."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    decoder = json.JSONDecoder(strict=False)
    best = None
    for start in (m.start() for m in re.finditer(r"\{", text)):
        try:
            value, end = decoder.raw_decode(text, start)
        except ValueError:
            continue
        if isinstance(value, dict) and (best is None or end - start > best[1]):
            best = (value, end - start)
            if end >= len(text.rstrip()) - 4:
                break
    if best is None:
        raise ServiceError(f"{name} did not answer in the expected form.")
    return best[0]


def test(name, secret):
    """Check a key with as little quota as possible."""
    if name == "sarvam":
        return "Saved. It is checked with the first voice."
    url = {"gemini": GEMINI, "nvidia": NVIDIA}[name]
    title, known = {"gemini": ("Gemini", GEMINI_MODELS), "nvidia": ("NVIDIA", NVIDIA_MODELS)}[name]
    brain = Brain(title, url, secret, ())
    offered = brain.offered()
    if name == "nvidia":  # its list of models is public, so only a real question proves the key
        problem = None
        for model in [m for m in known if m in offered][:3] or offered[:1]:
            try:
                call(f"{url}/chat/completions", {"model": model, "messages": [{"role": "user", "content": "Hi"}], "max_tokens": 1}, brain.headers(), title, timeout=60, attempts=1)
                break
            except ServiceError as exc:
                problem = exc
                if exc.kind == "key":
                    raise
        else:
            raise problem or ServiceError("NVIDIA offers no language model right now.")
    return f"{title} works. {len(offered)} models available."
