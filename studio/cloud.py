"""Pictures, clips and voices from Gemini, NVIDIA and Sarvam.

Free services are used freely. Paid Gemini work runs only inside the budget the person set for one video."""
import base64
import json
import re
import threading

from .brains import key
from .common import settings, write_json
from .net import ServiceError, call, pause

GEMINI = "https://generativelanguage.googleapis.com"
NVIDIA_PICTURES = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/"
SARVAM = "https://api.sarvam.ai/text-to-speech"

PICTURE_MODELS = ("gemini-nano-banana-2.1", "gemini-3.1-flash-image")
CLIP_MODELS = ("gemini-omni-1.2-flash",)
SPEECH_MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
SEARCH_MODELS = ("gemini-3.8-flash", "gemini-3.5-flash")
PICTURE_PRICE, CLIP_PRICE = 0.05, 0.07  # US dollars: one 2K picture, one second of 720p video (December 2026)
SEARCH_PRICE = 0.05  # one question may lead to several searches. Google gives a monthly free amount, but only to paid accounts


class Budget:
    """Counts paid work for one video and stops before the limit, across several runs."""

    def __init__(self, folder, limit=None):
        self.file, self.lock = folder / "spent.json", threading.Lock()
        self.limit = float(settings()["budget"] or 0) if limit is None else limit
        try:
            self.spent = float(json.loads(self.file.read_text(encoding="utf-8"))["usd"])
        except (OSError, ValueError, KeyError, TypeError):
            self.spent = 0.0

    def left(self):
        return max(self.limit - self.spent, 0.0)

    def take(self, amount):
        with self.lock:
            if self.spent + amount > self.limit + 1e-9:
                raise ServiceError(f"The budget of ${self.limit:.2f} for this video is used up (about ${self.spent:.2f} spent).", "budget")
            self._set(self.spent + amount)

    def give_back(self, amount):
        with self.lock:
            self._set(max(self.spent - amount, 0.0))

    def _set(self, value):
        self.spent = value
        write_json(self.file, {"usd": round(value, 4), "note": "Estimated from list prices. Google's own bill is the truth."})


def _interact(models, payload, timeout, cancelled, repeat=False):
    """Ask Gemini. When a model was renamed or removed, the next name is tried."""
    problem = None
    for model in models:
        try:
            return call(f"{GEMINI}/v1beta/interactions", {"model": model, **payload}, {"x-goog-api-key": key("gemini"), "Api-Revision": "2026-05-20"}, "Gemini", timeout=timeout, gap=0.5, attempts=3, cancelled=cancelled, repeat=repeat)
        except ServiceError as exc:
            problem = exc
            if exc.kind not in ("model", "quota", "denied", "busy"):
                raise
    raise problem


def _output(reply, kind):
    """The last piece of the wanted kind in an answer."""
    found, words = None, []
    for step in reply.get("steps") or reply.get("outputs") or []:
        for item in step.get("content") or [] if isinstance(step, dict) else []:
            if item.get("type") == kind and (item.get("data") or item.get("uri")):
                found = item
            elif item.get("type") == "text":
                words.append(item.get("text", ""))
    if found is None:
        said = " ".join(" ".join(words).split())[:160]
        raise ServiceError(f"Gemini returned no {kind}." + (f" It said: {said}" if said else " The request may have been refused."), "refused")
    return found


def look_up(question, cancelled):
    """True facts with their sources, found with Google Search. Costs money outside Google's monthly free amount: ask for a budget first."""
    reply = _interact(SEARCH_MODELS, {"input": question, "tools": [{"type": "google_search"}]}, 180, cancelled)
    words, sources = [], []
    for step in reply.get("steps") or []:
        for item in step.get("content") or [] if isinstance(step, dict) else []:
            if item.get("type") == "text" and item.get("text"):
                words.append(item["text"])
                sources += [f"{a.get('title') or 'Source'}: {a['url']}" for a in item.get("annotations") or [] if isinstance(a, dict) and a.get("url")]
    text = "".join(words).strip()
    if not text:
        raise ServiceError("Google Search returned nothing.", "refused")
    return text[:5000] + ("\n\nSOURCES\n" + "\n".join(dict.fromkeys(sources)) if sources else "")


def _paid(price, budget, work):
    budget.take(price)
    try:
        return work()
    except ServiceError as exc:
        if exc.kind not in ("network", "slow"):  # after a lost connection the work may still have been charged
            budget.give_back(price)
        raise


def gemini_picture(prompt, references, shape, budget, cancelled):
    """references: JPEG bytes of real photos. Returns encoded picture bytes."""
    parts = [{"type": "text", "text": prompt}] + [{"type": "image", "mime_type": "image/jpeg", "data": base64.b64encode(r).decode()} for r in references]
    payload = {"input": parts, "response_format": {"type": "image", "mime_type": "image/jpeg", "aspect_ratio": shape, "image_size": "2K"}}
    item = _paid(PICTURE_PRICE, budget, lambda: _output(_interact(PICTURE_MODELS, payload, 180, cancelled), "image"))
    return base64.b64decode(item["data"]) if item.get("data") else _fetch(item["uri"], cancelled)


def gemini_clip(prompt, picture, shape, seconds, budget, cancelled):
    """Animate one picture (JPEG bytes). Returns MP4 bytes."""
    seconds = int(min(max(round(seconds + 0.49), 3), 8))
    parts = [{"type": "image", "mime_type": "image/jpeg", "data": base64.b64encode(picture).decode()}, {"type": "text", "text": prompt}]
    form = {"type": "video", "aspect_ratio": "9:16" if shape in ("9:16", "4:5", "1:1") else "16:9", "resolution": "720p", "duration": f"{seconds}s", "delivery": "uri"}
    payload = {"input": parts, "generation_config": {"video_config": {"task": "image_to_video"}}, "response_format": form}

    def work():
        try:
            return _output(_interact(CLIP_MODELS, payload, 900, cancelled), "video")
        except ServiceError as exc:
            if exc.kind != "other" or "duration" not in str(exc).lower():
                raise
            form["duration"] = str(seconds)  # the other way this field is written
            return _output(_interact(CLIP_MODELS, payload, 900, cancelled), "video")

    item = _paid(seconds * CLIP_PRICE, budget, work)
    return base64.b64decode(item["data"]) if item.get("data") else _fetch(item["uri"], cancelled)


def _fetch(uri, cancelled):
    """Wait until a file at Google is ready, then download it."""
    name = re.search(r"files/([A-Za-z0-9_-]+)", uri)
    if not name:
        raise ServiceError("Gemini gave a file address that is not understood.")
    head, address = {"x-goog-api-key": key("gemini")}, f"{GEMINI}/v1beta/files/{name[1]}"
    for _ in range(200):
        state = call(address, headers=head, service="Gemini files", timeout=60, cancelled=cancelled).get("state", "ACTIVE")
        if state == "ACTIVE":
            return call(f"{address}:download?alt=media", headers=head, service="Gemini files", timeout=300, cancelled=cancelled, raw=True)
        if state == "FAILED":
            raise ServiceError("Gemini could not finish the file.", "refused")
        pause(3, cancelled)
    raise ServiceError("Gemini took too long to finish the file.", "network")


NVIDIA_SIZES = {"9:16": (768, 1360), "16:9": (1360, 768), "4:5": (912, 1136), "1:1": (1024, 1024)}


def nvidia_picture(prompt, shape, seed, cancelled):
    width, height = NVIDIA_SIZES[shape]
    plans = [("flux-3-image-klein", {"prompt": prompt[:1990], "width": width, "height": height, "steps": 50, "cfg_scale": 3.5, "seed": seed}),
             ("flux.2-klein-4b", {"prompt": prompt[:790], "width": width, "height": height, "steps": 4, "cfg_scale": 1, "seed": seed})]
    problem = None
    for model, payload in plans:
        try:
            reply = call(NVIDIA_PICTURES + model, payload, {"Authorization": f"Bearer {key('nvidia')}"}, "NVIDIA pictures", timeout=180, gap=1.6, cancelled=cancelled)
        except ServiceError as exc:
            problem = exc
            if exc.kind in ("model", "other", "quota", "denied", "busy", "slow"):
                continue
            raise
        piece = (reply.get("artifacts") or [{}])[0]
        if piece.get("finishReason") == "CONTENT_FILTERED":
            raise ServiceError("NVIDIA's content filter refused this picture.", "refused")
        if piece.get("base64") and piece.get("finishReason", "SUCCESS") == "SUCCESS":
            return base64.b64decode(piece["base64"])
        problem = ServiceError("NVIDIA returned no picture.")
    raise problem


# ------------------------------------------------------------------- voices

def gemini_speech(lines, voice, cancelled=lambda: False):
    """One request for all lines, so the voice flows like one recording. `lines` are (text, how it is said).
    Returns WAV bytes."""
    content = [{"type": "text", "text": text, **({"annotations": [{"type": "speech_metadata", "style": style}]} if style else {})} for text, style in lines]
    payload = {"input": [{"type": "user_input", "content": content}],
               "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": voice}]}}
    item = _output(_interact(SPEECH_MODELS, payload, 240, cancelled, repeat=True), "audio")
    data = base64.b64decode(item["data"]) if item.get("data") else _fetch(item["uri"], cancelled)
    return data if data[:4] == b"RIFF" else _wav(data)


def _wav(samples, rate=24000):
    """Plain samples in a WAV envelope."""
    size = len(samples)
    return b"RIFF" + (size + 36).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little") + b"\x01\x00\x01\x00" + rate.to_bytes(4, "little") + (rate * 2).to_bytes(4, "little") + b"\x02\x00\x10\x00data" + size.to_bytes(4, "little") + samples


def sarvam_speech(text, voice, language, pace=1.0, cancelled=lambda: False):
    payload = {"text": text, "language_code": f"{language}-IN", "model": "bulbul:v3", "speaker": voice, "pace": pace, "speech_sample_rate": 48000, "output_audio_codec": "wav"}
    reply = call(SARVAM, payload, {"api-subscription-key": key("sarvam")}, "Sarvam", timeout=120, gap=0.3, cancelled=cancelled)
    if not reply.get("audios"):
        raise ServiceError("Sarvam returned no sound.")
    return base64.b64decode(reply["audios"][0])


def server_speech(text, language, cancelled=lambda: False, instructions=None, speed=None):
    """Any voice server that follows OpenAI's speech address, for example Maya 2 on a Linux computer.

    Sends optional ``instructions`` and ``speed`` when provided, falling back safely if
    the server rejects unsupported extra fields."""
    values = settings()
    address = values["speech_url"].rstrip("/")
    address += "/audio/speech" if address.endswith("/v1") else "/v1/audio/speech"
    head = {"Authorization": f"Bearer {values['speech_key']}"} if values["speech_key"] else {}
    payload = {"model": values["speech_model"] or "maya3", "input": text, "voice": values["speech_voice"] or "Ahana", "response_format": "wav"}
    extras = {}
    if instructions:
        extras["instructions"] = str(instructions)[:160]
    if speed is not None:
        extras["speed"] = round(float(speed), 3)
    try:
        return call(address, {**payload, "language": language, **extras}, head, "The voice server", timeout=300, attempts=2, cancelled=cancelled, raw=True)
    except ServiceError as exc:
        if exc.kind != "other":
            raise
        if extras:
            try:
                return call(address, {**payload, "language": language}, head, "The voice server", timeout=300, attempts=2, cancelled=cancelled, raw=True)
            except ServiceError as exc2:
                if exc2.kind != "other":
                    raise
        return call(address, payload, head, "The voice server", timeout=300, attempts=2, cancelled=cancelled, raw=True)  # servers without a language field
