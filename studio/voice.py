"""Speech with word timings.

Best first: your own recording, Gemini or Sarvam (online, very natural, need a key), a voice server
of your own, the storyteller voices (offline, English and Hindi), Microsoft's online voices, and Kokoro (offline).
Gemini, Sarvam and voice servers read all lines in one go, so the voice flows like one recording;
the studio then finds the pauses between the lines."""
import asyncio
import json
import logging
import re
import threading
import time
import unicodedata

import numpy as np

from . import cloud, storyteller
from .brains import key as service_key
from .common import MODELS, RATE, Cancelled, StudioError, fingerprint, run_ffmpeg, settings
from .net import ServiceError
from .plan import TEMPO

logger = logging.getLogger(__name__)

GEMINI = [("gemini:Sulafat", "Sulafat, warm female", "female"), ("gemini:Aoede", "Aoede, light female", "female"), ("gemini:Kore", "Kore, firm female", "female"), ("gemini:Vindemiatrix", "Vindemiatrix, gentle female", "female"), ("gemini:Achernar", "Achernar, soft female", "female"),
          ("gemini:Achird", "Achird, friendly male", "male"), ("gemini:Charon", "Charon, informative male", "male"), ("gemini:Puck", "Puck, upbeat male", "male"), ("gemini:Algieba", "Algieba, smooth male", "male"), ("gemini:Enceladus", "Enceladus, breathy male", "male")]
SARVAM = [("sarvam:neha", "Neha, female", "female"), ("sarvam:priya", "Priya, female", "female"), ("sarvam:ishita", "Ishita, female", "female"), ("sarvam:ritu", "Ritu, female", "female"), ("sarvam:suhani", "Suhani, female", "female"),
          ("sarvam:shubh", "Shubh, male", "male"), ("sarvam:ratan", "Ratan, male", "male"), ("sarvam:rohan", "Rohan, male", "male"), ("sarvam:ashutosh", "Ashutosh, male", "male"), ("sarvam:aditya", "Aditya, male", "male"), ("sarvam:rahul", "Rahul, male", "male")]
SARVAM_FIRST = {"te": ("neha", "shubh"), "hi": ("priya", "shubh"), "ta": ("ishita", "ratan"), "en": ("ishita", "ratan")}  # recommended by Sarvam for each language
SIMPLE = {
    "en": [("af_heart", "Heart, female", "female"), ("am_michael", "Michael, male", "male"), ("bf_emma", "Emma, British female", "female"),
           ("en-IN-NeerjaNeural", "Neerja, Indian female", "female"), ("en-IN-PrabhatNeural", "Prabhat, Indian male", "male"),
           ("story:2", "Storyteller, warm female", "female"), ("story:0", "Storyteller, soft female", "female"), ("story:5", "Storyteller, male", "male"), ("story:8", "Storyteller, deep male", "male"), ("story:1", "Storyteller 1, female", "female"), ("story:3", "Storyteller 3, female", "female"), ("story:4", "Storyteller 4, female", "female"), ("story:6", "Storyteller 6, male", "male"), ("story:7", "Storyteller 7, male", "male"), ("story:9", "Storyteller 9, male", "male")],
    "hi": [("hf_alpha", "Alpha, female", "female"), ("hm_omega", "Omega, male", "male"), ("story:2", "Storyteller, warm female", "female"), ("story:5", "Storyteller, male", "male"), ("story:1", "Storyteller 1, female", "female"), ("story:3", "Storyteller 3, female", "female"), ("story:4", "Storyteller 4, female", "female"), ("story:6", "Storyteller 6, male", "male"), ("story:7", "Storyteller 7, male", "male"), ("story:9", "Storyteller 9, male", "male"), ("hi-IN-SwaraNeural", "Swara, female", "female"), ("hi-IN-MadhurNeural", "Madhur, male", "male")],
    "te": [("te-IN-ShrutiNeural", "Shruti, female", "female"), ("te-IN-MohanNeural", "Mohan, male", "male")],
    "ta": [("ta-IN-PallaviNeural", "Pallavi, female", "female"), ("ta-IN-ValluvarNeural", "Valluvar, male", "male")],
}
KOKORO_LANGUAGE = {"a": "en-us", "b": "en-gb", "h": "hi"}
MAKER = {"gemini": "Gemini", "sarvam": "Sarvam", "server": "your voice server", "story": "offline", "edge": "Microsoft, online", "kokoro": "offline"}
_kokoro = None
_tokens = None

_DAILY_QUOTA = re.compile(r"PerDay|per\s+day|requests\s+per\s+day|limit:\s*0\b", re.I)
_RPM_QUOTA = re.compile(r"PerMinute|per\s+minute|requests\s+per\s+minute|rate\s+limit|429", re.I)
_MODEL_NAME = re.compile(r"model\s+([a-zA-Z0-9._-]+)", re.I)
_RETRY_HMS = re.compile(r"retry\s+in\s+(?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s)?", re.I)
_DAILY_COOLDOWN = 3600.0
_RPM_COOLDOWN = 25.0
_cooldowns = {}
_cooldown_lock = threading.Lock()


def is_daily_quota_error(exc):
    """True when an error indicates a daily quota exhaustion (not a transient RPM cap)."""
    if getattr(exc, "daily", False):
        return True
    text = str(exc)
    if _DAILY_QUOTA.search(text):
        return True
    # Messages like "Please retry in 14h35m29s" also indicate daily exhaustion.
    match = _RETRY_HMS.search(text)
    return bool(match and match.group(1))


def is_rpm_quota_error(exc):
    """True when an error indicates a temporary per-minute rate limit."""
    if is_daily_quota_error(exc):
        return False
    return getattr(exc, "kind", "") == "quota" or bool(_RPM_QUOTA.search(str(exc)))


def _retry_delay(exc, default):
    match = _RETRY_HMS.search(str(exc))
    if not match or not any(match.groups()):
        return default
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = float(match.group(3) or 0)
    total = hours * 3600 + minutes * 60 + seconds
    return total if total > 0 else default


def cooldown_remaining(name):
    """Seconds remaining on cooldown for a provider or TTS model key (0.0 if ready)."""
    with _cooldown_lock:
        entry = _cooldowns.get(name)
        if not entry:
            return 0.0
        until, _ = entry
        left = until - time.monotonic()
        if left <= 0:
            _cooldowns.pop(name, None)
            return 0.0
        return left


def mark_cooldown(name, seconds, reason="quota"):
    """Put a provider or TTS model key on in-memory cooldown."""
    until = time.monotonic() + max(float(seconds), 0.0)
    with _cooldown_lock:
        _cooldowns[name] = (until, reason)


def clear_cooldowns():
    """Clear all in-memory TTS cooldowns."""
    with _cooldown_lock:
        _cooldowns.clear()


def provider_status():
    """Inspect active in-memory TTS cooldowns (safe: never contains keys)."""
    now = time.monotonic()
    with _cooldown_lock:
        active = {}
        for name, (until, reason) in list(_cooldowns.items()):
            left = until - now
            if left <= 0:
                _cooldowns.pop(name, None)
            else:
                active[name] = {"seconds_left": round(left, 1), "reason": reason}
        return active


def _record_quota_cooldown(who, exc):
    """Distinguish daily vs temporary RPM 429s and cool down dead TTS models/providers."""
    text = str(exc)
    if is_daily_quota_error(exc):
        wait = min(_retry_delay(exc, _DAILY_COOLDOWN), 24 * 3600.0)
        model_match = _MODEL_NAME.search(text)
        if model_match:
            model = model_match.group(1).rstrip(".,")
            mark_cooldown(f"{who}:{model}", wait, "daily_quota")
        # If the provider is Gemini and the daily limit hit its TTS pool, cool down
        # the provider key when no specific model was named or all speech models are dead.
        if who == "gemini":
            all_dead = model_match and all(cooldown_remaining(f"gemini:{m}") > 0 for m in cloud.SPEECH_MODELS)
            # Note: _interact tries every model in SPEECH_MODELS before raising, so a
            # daily quota error surfacing here means the last fallback model is exhausted too.
            if not model_match or all_dead or model_match.group(1).rstrip(".,") == cloud.SPEECH_MODELS[-1]:
                mark_cooldown(who, wait, "daily_quota")
        else:
            mark_cooldown(who, wait, "daily_quota")
        return "daily", wait
    if is_rpm_quota_error(exc):
        wait = min(_retry_delay(exc, _RPM_COOLDOWN), 65.0)
        return "rpm", wait
    return None, 0.0


def maker(voice):
    return voice.split(":")[0] if ":" in voice else "edge" if voice.endswith("Neural") else "kokoro"


def catalog(language):
    """Every voice that can be used now for a language: (id, name, female or male, who makes it)."""
    voices = []
    if service_key("gemini"):
        voices += GEMINI
    if service_key("sarvam"):
        voices += sorted(SARVAM, key=lambda v: v[0].split(":")[1] not in SARVAM_FIRST[language])
    if settings()["speech_url"]:
        voices.append(("server:default", settings()["speech_voice"] or "Default voice", "female"))
    return [(*v, MAKER[maker(v[0])]) for v in voices + SIMPLE[language]]


def candidates(voice, language):
    """The wanted voice first, then others that can stand in for it."""
    every = catalog(language)
    known = {v[0] for group in SIMPLE.values() for v in group} | {v[0] for v in GEMINI + SARVAM} | {"server:default"}
    if voice in ("auto", "auto-male", ""):
        kind = "male" if voice == "auto-male" else "female"
        first = settings()["speech_url"] and "server:default"
        order = [v[0] for v in every if v[2] == kind]
        order = ([first] if first else []) + [v for v in order if v != first]
    else:
        if voice not in known:
            raise StudioError(f"Unknown voice {voice!r}. Voices for this language: {', '.join(v[0] for v in every)}.")
        kind = next((v[2] for group in [GEMINI, SARVAM, *SIMPLE.values()] for v in group if v[0] == voice), "female")
        usable = maker(voice) in ("gemini", "sarvam", "server") or any(v[0] == voice for v in SIMPLE[language])
        order = ([voice] if usable else []) + [v[0] for v in every if v[2] == kind and v[0] != voice]
    # One voice per maker is enough: if Gemini cannot answer, another Gemini voice cannot either.
    result = []
    for name in order:
        if maker(name) not in [maker(r) for r in result]:
            result.append(name)
    return result


def record(lines, voice, language, style, cache, acting=(), tempo="natural", tell=lambda text, part=0: None, cancelled=lambda: False, slower=1.0):
    """Speak all lines with one voice. Returns ([(samples, words), ...], voice used, notes).

    `acting` says for every line how it is said, `tempo` is one of plan.TEMPO. `slower` is for simple voices only:
    dialogue.higher() then gives the voice another height at the usual pace."""
    notes, problem = [], None
    acting = [*acting, *[""] * len(lines)][:len(lines)]
    for name in candidates(voice, language):
        who = maker(name)
        left = cooldown_remaining(who)
        if left > 0:
            mins = max(1, round(left / 60))
            msg = f"Skipped {MAKER[who]} TTS ({name.split(':')[-1]}): daily quota cooldown ({mins}m left)."
            logger.info(msg)
            notes.append(msg)
            problem = problem or StudioError(msg)
            continue
        try:
            logger.info("Voice provider selected: %s (%s)", name, MAKER[who])
            if who in ("gemini", "sarvam", "server"):
                tell(f"Recording the voice with {MAKER[who]}")
                return _together(lines, name, language, style, cache, acting, tempo, cancelled), name, notes
            spoken = []
            for number, (line, feeling) in enumerate(zip(lines, acting)):
                if cancelled():
                    raise Cancelled()
                tell(f"Recording the voice ({number + 1} of {len(lines)})", number / len(lines))
                spoken.append(speak(line, name, cache, language, tempo, feeling, slower))
            return spoken, name, notes
        except StudioError as exc:
            problem = exc
            kind, wait = _record_quota_cooldown(who, exc)
            label = "Storyteller" if name.startswith("story:") else name.split(":")[-1]
            if kind == "daily":
                mins = max(1, round(wait / 60))
                note = f"The voice {label} ({MAKER[who]}) hit its daily quota limit and is on cooldown ({mins}m): {exc}"
            elif kind == "rpm":
                note = f"The voice {label} ({MAKER[who]}) hit a temporary per-minute rate limit: {exc}"
            else:
                note = f"The voice {label} ({MAKER[who]}) was not available: {exc}"
            logger.warning("Voice fallback after %s (%s): %s", label, MAKER[who], kind or "error")
            notes.append(note)
    raise StudioError(str(problem))


def speak(text, voice, cache, language="en", tempo="natural", feeling="", slower=1.0):
    """One line with a simple voice. Return (mono samples at 48 kHz, [(word, start, end), ...])."""
    prepared = prepare_spoken_text(text, language)
    perf = performance_for({"acting": feeling}, tempo=tempo)
    speed, breath = TEMPO[tempo]["speed"] * perf["pace"] / slower, TEMPO[tempo]["breath"] + perf["breath"]
    who = maker(voice)
    mapped = map_performance(perf, who, tempo=tempo)
    work = {
        "edge": lambda: _edge(prepared, voice, mapped["speed"], pitch=mapped.get("pitch"), volume=mapped.get("volume")),
        "story": lambda: _story(prepared, voice, language, speed, breath),
        "kokoro": lambda: _offline(prepared, voice, speed, breath),
    }[who]
    return _stored(("voice-6", text, voice, language, round(speed, 3), breath), cache, work)


_EMOTION_PATTERNS = (
    ("whisper", r"whisper|hush|barely|last breath|secret|murmur"),
    ("sad", r"\bsad\b|hurt|grief|tear|mourn|cry|heavy|lonely|broken|sorrow"),
    ("tender", r"tender|soft|gentle|warm|loving|kind|comfort|fond"),
    ("fear", r"afraid|scared|fear|nervous|trembl|anxious|dread"),
    ("anger", r"angry|furious|shout|stern|harsh|sharp|bitter|cold"),
    ("urgent", r"urgent|panic|rush|desperate|alarm|quick|fast|hurry"),
    ("excited", r"excite|thrill|joy|cheer|laugh|eager|bright|happy"),
    ("playful", r"playful|teas|smil|grin|wink|amused|mischiev|cheeky"),
    ("proud", r"proud|confident|firm|bold|triumph|steady|strong"),
    ("curious", r"curious|wonder|puzzle|question|intrig|mystery|suspense"),
    ("awe", r"\bawe\b|amaze|stunned|wonder|hushed awe|breathtaking"),
    ("tired", r"tired|sleepy|exhaust|weary|faint|slow"),
    ("calm", r"calm|peace|quiet|still|reflective|thoughtful|unhurried|gentle"),
)

_EMOTION_PROFILES = {
    # emotion: (pace_scale, intensity, volume_db, pitch_direction, breath_add, default_delivery)
    "whisper": (0.94, 0.30, -2.5, "down", 0.08, "almost a whisper, hushed and close"),
    "sad": (0.94, 0.45, -1.5, "down", 0.10, "soft, heavy and restrained"),
    "tender": (0.96, 0.50, -1.0, "down", 0.06, "warm, gentle and intimate"),
    "fear": (0.98, 0.65, -0.5, "up", 0.06, "tense, shaky and quiet"),
    "anger": (1.03, 0.90, 1.0, "down", 0.0, "sharp, firm and intense"),
    "urgent": (1.06, 0.90, 1.0, "up", 0.0, "urgent, brisk and breathless"),
    "excited": (1.05, 0.85, 0.8, "up", 0.0, "bright, lively and energetic"),
    "playful": (1.04, 0.72, 0.3, "up", 0.0, "light, playful and smiling"),
    "proud": (1.01, 0.75, 0.5, "flat", 0.04, "steady, proud and clear"),
    "curious": (0.99, 0.60, 0.0, "rise_end", 0.04, "curious, leaning in"),
    "awe": (0.95, 0.62, -0.5, "rise_end", 0.08, "quiet wonder, unhurried"),
    "tired": (0.92, 0.38, -1.8, "down", 0.10, "weary, slow and low"),
    "calm": (0.96, 0.48, -0.8, "flat", 0.06, "calm, clear and unhurried"),
    "neutral": (1.00, 0.55, 0.0, "flat", 0.0, "natural and clear"),
}


def performance_for(scene, default_mood="", tempo="natural"):
    """Parse and normalize acting/performance metadata for one scene.

    Accepts either a scene ``dict`` or a plain ``acting`` string.
    Returns a safe normalized dict covering emotion, delivery style, pace (0.90..1.08),
    intensity (0..1), volume_db (-3..+2), pitch_direction, emphasis words, pauses, and breath.
    """
    if isinstance(scene, str):
        data = {"acting": scene}
    elif isinstance(scene, dict):
        data = scene
    else:
        data = {}

    raw_acting = re.sub(r"\s+", " ", str(data.get("acting") or "")).strip()
    explicit_mood = re.sub(r"\s+", " ", str(data.get("mood") or data.get("emotion") or "")).strip()
    say = str(data.get("say") or "")
    strong = str(data.get("strong") or "").strip()
    effect = str(data.get("effect") or "").strip().lower()
    probe = " ".join(p for p in (explicit_mood, raw_acting, default_mood) if p).lower()

    emotion = "neutral"
    for name, pattern in _EMOTION_PATTERNS:
        if re.search(pattern, probe):
            emotion = name
            break
    if emotion == "neutral" and effect == "silence":
        emotion = "calm"

    pace, intensity, volume_db, pitch_dir, breath_add, default_delivery = _EMOTION_PROFILES[emotion]

    # Respect explicit pace words even if emotion wasn't matched.
    if re.search(r"\b(very\s+slow|slower|drag|linger)\b", probe):
        pace -= 0.03
    elif re.search(r"\b(fast|rapid|brisk|snappy)\b", probe):
        pace += 0.03

    # Clamp strictly to preserve natural speech quality.
    pace = round(min(max(pace, 0.90), 1.08), 3)
    volume_db = round(min(max(volume_db, -3.0), 2.0), 2)
    intensity = round(min(max(intensity, 0.0), 1.0), 2)

    if pitch_dir == "flat" and say.strip().endswith("?"):
        pitch_dir = "rise_end"

    emphasis = [w.strip(".,!?;:\"'“”‘’") for w in strong.split() if w.strip(".,!?;:\"'“”‘’")] if strong else []

    try:
        pause_before = float(data.get("pause") or 0.0)
    except (TypeError, ValueError):
        pause_before = 0.0
    pause_before = round(min(max(pause_before, 0.0), 2.0), 3)

    pause_after = 0.0
    if say.strip().endswith(("…", "...")):
        pause_after = 0.25
    elif emotion in ("sad", "whisper", "awe"):
        pause_after = 0.18
    elif effect in ("hit", "punch"):
        pause_after = 0.12

    delivery = raw_acting or (default_mood.strip() if default_mood else default_delivery)
    if tempo == "calm":
        pace_hint = "speaking slowly and softly"
    elif tempo == "brisk":
        pace_hint = "lively pace"
    else:
        pace_hint = ""
    hint_parts = [delivery]
    if emphasis:
        hint_parts.append(f"emphasize '{' '.join(emphasis)}'")
    if pace_hint and pace_hint not in delivery.lower():
        hint_parts.append(pace_hint)
    scene_hint = ", ".join(p for p in hint_parts if p)[:160]

    return {
        "emotion": emotion,
        "delivery": delivery,
        "pace": pace,
        "intensity": intensity,
        "volume_db": volume_db,
        "pitch_direction": pitch_dir,
        "emphasis": emphasis,
        "pause_before": pause_before,
        "pause_after": pause_after,
        "breath": round(breath_add if tempo == "calm" else breath_add * 0.5, 3),
        "raw_acting": raw_acting,
        "scene_hint": scene_hint,
    }


def map_performance(perf, provider, base_style="", tempo="natural"):
    """Map a normalized ``performance_for()`` dict cleanly to a provider's controls.

    Unsupported controls are safely omitted so no provider ever crashes or drops a line.
    """
    if isinstance(perf, str) or not isinstance(perf, dict) or "pace" not in perf:
        perf = performance_for(perf, default_mood=base_style, tempo=tempo)
    who = (provider or "").lower()
    base_speed = TEMPO.get(tempo, TEMPO["natural"])["speed"]
    combined_speed = round(min(max(base_speed * float(perf["pace"]), 0.78), 1.25), 3)

    if who == "gemini":
        direction = _short(perf.get("scene_hint") or perf.get("delivery") or base_style) or "warm, close and unhurried, like talking to one person"
        pace_tag = {"calm": ", speaking slowly and softly", "natural": "", "brisk": ", lively"}.get(tempo, "")
        if pace_tag and pace_tag.strip(", ") not in direction.lower():
            direction = f"{direction}{pace_tag}"
        pause_tag = "<long pause>" if tempo == "calm" or perf.get("pause_before", 0.0) >= 0.6 else "<short pause>"
        return {
            "style": direction[:160],
            "pause_before_tag": pause_tag,
            "emphasis": list(perf.get("emphasis") or ()),
            "supported": ["style", "pauses", "emphasis", "emotion"],
        }

    if who == "edge":
        rate_pct = round((combined_speed - 1.0) * 100)
        pitch_hz = {"up": "+4Hz", "rise_end": "+2Hz", "down": "-4Hz", "flat": "+0Hz"}.get(perf.get("pitch_direction", "flat"), "+0Hz")
        vol_pct = round((10.0 ** (float(perf.get("volume_db", 0.0)) / 20.0) - 1.0) * 100)
        vol_pct = min(max(vol_pct, -25), 15)
        return {
            "speed": combined_speed,
            "rate": f"{rate_pct:+d}%",
            "pitch": pitch_hz,
            "volume": f"{vol_pct:+d}%",
            "pause_before": perf.get("pause_before", 0.0),
            "pause_after": perf.get("pause_after", 0.0),
            "supported": ["rate", "pitch", "volume", "pauses"],
        }

    if who == "sarvam":
        sarvam_base = {"calm": 0.85, "natural": 0.95, "brisk": 1.05}.get(tempo, 0.95)
        pace = round(min(max(sarvam_base * float(perf["pace"]), 0.80), 1.15), 2)
        return {
            "pace": pace,
            "pause_before": perf.get("pause_before", 0.0),
            "pause_after": perf.get("pause_after", 0.0),
            "supported": ["pace", "pauses"],
        }

    if who == "server":
        return {
            "instructions": (perf.get("scene_hint") or _short(base_style))[:160],
            "speed": combined_speed,
            "pause_before": perf.get("pause_before", 0.0),
            "pause_after": perf.get("pause_after", 0.0),
            "supported": ["instructions", "speed", "pauses"],
        }

    # Offline voices (kokoro / story) support speed, breath, and pauses only.
    return {
        "speed": combined_speed,
        "breath": round(TEMPO.get(tempo, TEMPO["natural"])["breath"] + float(perf.get("breath", 0.0)), 3),
        "pause_before": perf.get("pause_before", 0.0),
        "pause_after": perf.get("pause_after", 0.0),
        "supported": ["speed", "breath", "pauses"],
    }


_INDIC_RANGE = r"\u0900-\u0DFF"
_SCRIPT_JOIN_LR = re.compile(rf"([A-Za-z0-9])([{_INDIC_RANGE}])")
_SCRIPT_JOIN_RL = re.compile(rf"([{_INDIC_RANGE}])([A-Za-z])")
_LANG_TAG = re.compile(r"\((?:en|te|hi|ta|en-[a-z]{2})\)", re.I)
_ABBR_EN = (
    (re.compile(r"\bDr\.\s*", re.I), "Doctor "),
    (re.compile(r"\bMr\.\s*", re.I), "Mister "),
    (re.compile(r"\bMrs\.\s*", re.I), "Misses "),
    (re.compile(r"\betc\.", re.I), "etcetera"),
)


def prepare_spoken_text(text, language="en"):
    """Prepare text for TTS synthesis without mutating the display caption.

    Handles Telugu, Hindi, Tamil, and English code-switching by separating
    glued Latin/Indic script boundaries, normalizing Unicode NFC, stripping
    accidental language tags, and tidying punctuation pauses.
    """
    if not text:
        return ""
    out = unicodedata.normalize("NFC", str(text))
    # Strip invisible bidi/BOM marks, keep ZWNJ/ZWJ which matter for Indic conjuncts.
    out = re.sub(r"[\ufeff\u200b\u2060]", "", out)
    out = _LANG_TAG.sub("", out)
    out = out.replace("“", "").replace("”", "").replace("„", "").replace("«", "").replace("»", "")
    # Normalize mixed-script boundaries (e.g. "chairమీద" -> "chair మీద").
    if language in ("te", "hi", "ta") or re.search(rf"[{_INDIC_RANGE}]", out):
        out = _SCRIPT_JOIN_LR.sub(r"\1 \2", out)
        out = _SCRIPT_JOIN_RL.sub(r"\1 \2", out)
        out = out.replace("॥", "।")
    # Expand common English abbreviations cleanly only when safe.
    if language == "en":
        for pat, repl in _ABBR_EN:
            out = pat.sub(repl, out)
        out = re.sub(r"(\d)\s*%", r"\1 percent", out)
    # Collapse duplicate sentence-ending punctuation without flattening ellipsis.
    out = re.sub(r"([?!।])\1+", r"\1", out)
    out = re.sub(r"\s+([,.?!;:।…])", r"\1", out)
    out = re.sub(r"\s+", " ", out).strip()
    return out


def _mood(feeling):
    """Simple voices cannot act, but they can take their time where the line asks for it.
    Clamped cleanly to 0.90..1.08 so emotional delivery never sounds rushed or robotic."""
    feeling = (feeling or "").lower()
    if re.search(r"whisper|slow|sad|hurt|tender|soft|quiet|gentle|tired|sleepy|heavy|tear|barely|last breath", feeling):
        scale = 0.95
    elif re.search(r"quick|fast|excite|playful|cheer|laugh|proud|eager|panic|urgent", feeling):
        scale = 1.05
    else:
        scale = 1.0
    return min(max(scale, 0.90), 1.08)


def _story(text, voice, language, speed, breath):
    audio, rate = storyteller.speak(text, int(voice.split(":")[1]), language, speed)
    audio = _breathe(_clean(_trim(_resample(audio, rate), RATE)), breath)
    return audio, time_words(text, audio)


def _breathe(audio, extra):
    """Longer pauses where the voice already pauses between sentences: room to feel what was just said."""
    if extra <= 0:
        return audio
    step, parts, last = RATE // 100, [], 0
    for a, b in _pauses(_envelope(audio, RATE), 20):
        middle = (a + b) // 2 * step
        parts += [audio[last:middle], np.zeros(int(extra * RATE), np.float32)]
        last = middle
    return np.concatenate(parts + [audio[last:]]).astype(np.float32)


def _stored(parts, cache, work):
    key = fingerprint(*parts)
    audio_file, words_file = cache / f"{key}.npy", cache / f"{key}.json"
    if audio_file.is_file() and words_file.is_file():
        return np.load(audio_file), [tuple(w) for w in json.loads(words_file.read_text(encoding="utf-8"))]
    audio, words = work()
    np.save(audio_file, audio)
    words_file.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    return audio, words


# ---------------------------------------------------- all lines in one go

def _request(lines, voice, language, tempo, cancelled):
    """`lines` are (text, control) where `control` is a direction string (Gemini) or provider mapping dict.
    Returns one recording of all of them."""
    who, name = voice.split(":")
    if who == "gemini":
        between = {"calm": " <long pause>", "natural": " <short pause>", "brisk": " <short pause>"}[tempo]
        inside = " <short pause> " if tempo == "calm" else " "
        items = []
        for n, (text, ctrl) in enumerate(lines, 1):
            feeling = ctrl.get("style", "") if isinstance(ctrl, dict) else str(ctrl or "")
            items.append((re.sub(r"(?<=[.?!।…])\s+", inside, _ended(text)) + (between if n < len(lines) else ""), feeling))
        data = cloud.gemini_speech(items, name, cancelled)
    elif who == "sarvam":
        paces = [float(ctrl.get("pace")) for _, ctrl in lines if isinstance(ctrl, dict) and ctrl.get("pace") is not None]
        pace = round(sum(paces) / len(paces), 2) if paces else {"calm": 0.85, "natural": 0.95, "brisk": 1.05}[tempo]
        pace = min(max(pace, 0.80), 1.15)
        data = cloud.sarvam_speech("\n\n".join(_ended(text) for text, _ in lines), name, language, pace, cancelled)
    else:
        insts = [str(ctrl.get("instructions") or "").strip() for _, ctrl in lines if isinstance(ctrl, dict) and ctrl.get("instructions")]
        speeds = [float(ctrl.get("speed")) for _, ctrl in lines if isinstance(ctrl, dict) and ctrl.get("speed") is not None]
        instructions = insts[0] if insts else None
        speed = round(sum(speeds) / len(speeds), 3) if speeds else None
        data = cloud.server_speech("\n\n".join(_ended(text) for text, _ in lines), language, cancelled, instructions=instructions, speed=speed)
    return _clean(_decode(data))


def _together(lines, voice, language, style, cache, acting, tempo, cancelled):
    who = maker(voice)
    # Google advises short directions: the feeling of the line, or else the manner of the whole story.
    manner = _short(style) or "warm, close and unhurried, like talking to one person"
    prepared = [prepare_spoken_text(line, language) for line in lines]
    said = []
    cache_controls = []
    for p_line, feeling in zip(prepared, acting):
        perf = performance_for({"acting": feeling}, default_mood=manner, tempo=tempo)
        mapped = map_performance(perf, who, base_style=manner, tempo=tempo)
        if who == "gemini":
            ctrl = mapped["style"]
            cache_controls.append(ctrl)
        elif who == "sarvam":
            ctrl = {"pace": mapped["pace"], "pause_before": mapped.get("pause_before", 0.0), "pause_after": mapped.get("pause_after", 0.0)}
            cache_controls.append(json.dumps(ctrl, sort_keys=True))
        elif who == "server":
            ctrl = {"instructions": mapped.get("instructions", ""), "speed": mapped.get("speed", 1.0), "pause_before": mapped.get("pause_before", 0.0), "pause_after": mapped.get("pause_after", 0.0)}
            cache_controls.append(json.dumps(ctrl, sort_keys=True))
        else:
            ctrl = ""
            cache_controls.append("")
        said.append((p_line, ctrl))
    same = [who, voice, language, tempo, settings()["speech_url"] if who == "server" else "", settings()["speech_voice"] if who == "server" else ""]
    keys = [cache / f"{fingerprint('line-2', line, ctrl_key, *same)}.npy" for (line, _), ctrl_key in zip(said, cache_controls)]
    if not all(k.is_file() for k in keys):
        missing = [i for i, k in enumerate(keys) if not k.is_file()]
        # After a small edit only the changed lines are spoken again. A new script is read in one go.
        batch = missing if len(missing) <= len(lines) // 2 else list(range(len(lines)))
        # Preserve distinct per-line acting for Sarvam/server providers (which only accept one pace/instructions per call).
        distinct_controls = False
        if who in ("sarvam", "server") and len(batch) > 1:
            sigs = set()
            for i in batch:
                ctrl = said[i][1]
                if isinstance(ctrl, dict):
                    sigs.add((ctrl.get("pace"), ctrl.get("speed"), ctrl.get("instructions")))
            distinct_controls = len(sigs) > 1
        if distinct_controls:
            parts = [_request([said[i]], voice, language, tempo, cancelled) for i in batch]
        else:
            whole = _request([said[i] for i in batch], voice, language, tempo, cancelled)
            parts = split(whole, [lines[i] for i in batch])
            if parts is None:  # the pauses were not clear: one request for each line is slower but certain
                parts = [_request([said[i]], voice, language, tempo, cancelled) for i in batch]
        level = np.sqrt(np.mean(np.concatenate(parts) ** 2)) or 1
        for i, part in zip(batch, parts):
            audio = (part * min(0.1 / level, 6)).astype(np.float32)
            # Apply client-side pause padding for providers (Sarvam/server) that lack native pause tags.
            ctrl = said[i][1]
            if who in ("sarvam", "server") and isinstance(ctrl, dict):
                pre = float(ctrl.get("pause_before") or 0.0)
                post = float(ctrl.get("pause_after") or 0.0)
                if pre > 0.0 or post > 0.0:
                    audio = np.concatenate([
                        np.zeros(int(pre * RATE), dtype=np.float32),
                        audio,
                        np.zeros(int(post * RATE), dtype=np.float32),
                    ]).astype(np.float32)
            np.save(keys[i], audio)
    return [(audio, time_words(line, audio)) for line, audio in ((line, np.load(k)) for line, k in zip(lines, keys))]


def _short(style):
    """The first words of a direction, whole words only."""
    style = re.split(r"[.;:]", (style or "").strip())[0]
    return style if len(style) <= 110 else style[:110].rsplit(" ", 1)[0]


def _ended(line):
    return line if re.search(r"[.?!।…]$", line) else line + "."


def split(audio, lines):
    """Cut one recording into its lines. Returns None when the cuts would be a guess.

    Every pause is a possible cut. The best set has long pauses near the places where the
    amount of text says a line, or a sentence inside a line, should end."""
    if len(lines) == 1:
        return [_trim(audio, RATE)]
    level = _envelope(audio, RATE)
    pauses = _pauses(level, 14)
    need = len(lines) - 1
    if len(pauses) < need:
        return None
    speech = np.ones(len(level) + 1)
    for a, b in pauses:
        speech[a:b] = 0
    spoken = np.concatenate([[0], np.cumsum(speech[:len(level)])])
    ranked = sorted((b - a for a, b in pauses), reverse=True)
    clear = len(ranked) > need and ranked[need - 1] > 1.35 * ranked[need]  # the pauses between lines stand out
    if clear:
        pauses = [p for p in pauses if p[1] - p[0] >= ranked[need - 1]]
    pieces = [[t for t in re.split(r"(?<=[.?!।])\s+", line) if re.search(r"\w", t)] or [line] for line in lines]
    if clear or len(pauses) < sum(map(len, pieces)) - 1:
        pieces = [[line] for line in lines]
    units = [t for group in pieces for t in group]
    line_ends = set(np.cumsum([len(group) for group in pieces]) - 1)
    weight = [sounds(t) + 4 for t in units]  # every sentence, however short, takes a moment to start and end
    wanted = np.cumsum(weight) / sum(weight) * spoken[-1]
    scale = 0.30 * spoken[-1] / len(lines)
    longest = max(b - a for a, b in pauses)
    cost = [[((spoken[a] - want) / scale) ** 2 - (2.2 if n in line_ends else 1.1) * (b - a) / longest for a, b in pauses] for n, want in enumerate(wanted[:-1])]
    best, back = cost[0], []
    for row in cost[1:]:
        now, link, lowest, where = [], [], np.inf, -1
        for column, value in enumerate(row):
            now.append(lowest + value)
            link.append(where)
            if best[column] < lowest:
                lowest, where = best[column], column
        best = now
        back.append(link)
    column = int(np.argmin(best))
    if not np.isfinite(best[column]):
        return None
    chosen = [column]
    for link in reversed(back):
        column = link[column]
        chosen.append(column)
    chosen = [pauses[c] for n, c in enumerate(reversed(chosen)) if n in line_ends]
    step = RATE // 100
    edges = [0] + [(a + b) // 2 * step for a, b in chosen] + [len(audio)]
    parts = [_trim(audio[a:b], RATE) for a, b in zip(edges, edges[1:])]
    speed = [len(part) / RATE / (sounds(line) + 4) for part, line in zip(parts, lines)]
    middle = float(np.median(speed))
    return parts if all(0.55 < s / middle < 1.7 for s in speed) else None


def _pauses(level, shortest):
    """Quiet stretches inside a recording as (start, end) in hundredths of a second."""
    silent = level < 0.045 * np.percentile(level, 95)
    result, start = [], None
    for index, value in enumerate(np.append(silent, False)):
        if value and start is None:
            start = index
        elif not value and start is not None:
            if index - start >= shortest and start > 5 and index < len(level) - 5:
                result.append((start, index))
            start = None
    return result


def sounds(text):
    """About how long a text takes to say, counted in letters that are heard."""
    total = 0.0
    for ch in unicodedata.normalize("NFC", text):
        kind = unicodedata.category(ch)
        if kind == "Nd":
            total += 4
        elif kind[0] == "L":
            total += 1.0 if ord(ch) < 0x0900 else 1.6
        elif kind[0] == "M":
            total += 0.5 if ch not in "\u094d\u0c4d\u0bcd" else -0.4  # a joined consonant is shorter
        elif ch in ".,?!;:।":
            total += 0.6
    return max(total, 1.0)


def time_words(text, audio):
    """Word times for speech that came without them."""
    words = text.split()
    if words and not re.search(r"[\u0900-\u0dff]", text):  # English: count what is really pronounced
        return _spread(text, audio, RATE, "en-us")
    return _place(words, [sounds(w) + 0.8 + 0.8 * _ends(w, n == len(words) - 1) for n, w in enumerate(words)], audio, RATE)


def recording(file, text, cache):
    """A line recorded by the person: cleaned, levelled and timed."""
    def work():
        audio = _trim(_decode(file.read_bytes(), "highpass=f=70,afftdn=nr=10:nf=-45,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120"), RATE)
        if len(audio) < 0.3 * RATE:
            raise StudioError("The recording is too short.")
        audio = _clean(audio)
        return audio, time_words(text, audio) if text else []
    return _stored(("own-3", file, text), cache, work)


def _decode(data, effects=None):
    done = run_ffmpeg("-i", "pipe:0", "-vn", *(["-af", effects] if effects else []), "-ar", RATE, "-ac", 1, "-f", "f32le", "pipe:1", data=data)
    audio = np.frombuffer(done.stdout, "<f4").copy()
    if not len(audio) or float(np.abs(audio).max()) < 1e-3:
        raise ServiceError("The voice came back silent.")
    return audio


def _clean(audio):
    """The same loudness for every voice."""
    level = _envelope(audio, RATE)
    loud = level[level > 0.1 * level.max()]
    return np.clip(audio * min(0.11 / max(float(np.sqrt(np.mean(loud ** 2))), 1e-6), 12), -0.98, 0.98).astype(np.float32)


# ----------------------------------------------------------------- offline

def _offline(text, voice, speed=1.0, breath=0.0):
    global _kokoro
    model, voices = MODELS / "kokoro-v1.0.onnx", MODELS / "voices-v1.0.bin"
    if not (model.is_file() and voices.is_file()):
        raise StudioError("The offline voice is not installed yet. Run setup again.")
    if _kokoro is None:
        import onnxruntime
        from kokoro_onnx import Kokoro
        onnxruntime.disable_telemetry_events()
        _kokoro = Kokoro(str(model), str(voices))
    language = KOKORO_LANGUAGE[voice[0]]
    pieces, words, position = [], [], 0.0
    for sentence in re.findall(r"[^.!?।]+[.!?।]*\s*", text):
        sentence = sentence.strip()
        if not re.search(r"\w", sentence):
            continue
        audio, rate = _kokoro.create(_phonemes(sentence, language), voice=voice, speed=speed, lang=language, is_phonemes=True)
        audio = _trim(np.asarray(audio, dtype=np.float32).ravel(), rate)
        words += [(w, position + a, position + b) for w, a, b in _spread(sentence, audio, rate, language)]
        gap = np.zeros(int((0.24 + breath) * rate), np.float32)
        pieces += [audio, gap]
        position += (len(audio) + len(gap)) / rate
    if not pieces:
        raise StudioError(f"There is nothing to say in: {text!r}")
    return _resample(np.concatenate(pieces[:-1]), rate), words


def _reader():
    """Turns words into sounds. It works without a loaded voice."""
    global _tokens
    if _kokoro is not None:
        return _kokoro.tokenizer
    if _tokens is None:
        from kokoro_onnx.tokenizer import Tokenizer
        _tokens = Tokenizer()
    return _tokens


def _phonemes(text, language):
    """The sounds of a text. Marks for a change of language, such as (en), must not be read aloud."""
    return re.sub(r"\([a-z-]{2,7}\)", "", _reader().phonemize(text, language)).strip()


def _trim(audio, rate):
    level = _envelope(audio, rate)
    loud = np.flatnonzero(level > 0.02 * max(level.max(), 1e-6))
    if not len(loud):
        return audio
    step = rate // 100
    return audio[max(0, (loud[0] - 3) * step):(loud[-1] + 6) * step]


def _envelope(audio, rate):
    step = rate // 100
    count = max(1, len(audio) // step)
    return np.sqrt(np.mean(np.pad(audio, (0, step))[:count * step].reshape(count, step) ** 2, axis=1))


def _ends(word, last=False):
    return last or bool(re.search(r"[,;:.?!।…]$", word))


def _length(sounds_, ends):
    """How long a word takes, from its sounds. Fitted to 480 words of three voices and checked on other lines:
    stressed and long vowels take longer, and every speaker slows down before a pause."""
    vowels = len(re.findall("[aeiouæɑɒɔəɛɜɪʊʌɐᵻɚɝ]", sounds_))
    others = len(re.sub(r"[^\w]|[aeiouæɑɒɔəɛɜɪʊʌɐᵻɚɝːˈˌ]", "", sounds_))
    return max(1.05 * vowels + others + 0.3 * sounds_.count("ː") + 0.8 * sounds_.count("ˈ") + 0.8 * ends, 0.6)


def _spread(sentence, audio, rate, language):
    """Place each word in time by the sounds the offline voice makes for it."""
    words, weights = sentence.split(), []
    for n, word in enumerate(words):
        ends = _ends(word, n == len(words) - 1)
        try:
            weights.append(_length(_phonemes(word, language), ends))
        except Exception:  # an odd symbol: its length is a fair estimate
            weights.append(len(word) + 0.8 * ends)
    return _place(words, weights, audio, rate)


def _place(words, weights, audio, rate):
    """Share the time between words by weight, then snap to the real pauses."""
    level = _envelope(audio, rate)
    pauses = [(a / 100, b / 100) for a, b in _pauses(level, 12)]
    total = len(audio) / rate
    quiet = sum(b - a for a, b in pauses)
    breaks = [i for i, word in enumerate(words[:-1]) if re.search(r"[,;:.?!।–—-]$", word)]
    anchors = [(0, 0.0, 0.0)]
    share = np.cumsum([0] + weights) / sum(weights)

    def expected(part):  # the moment when this share of the speech, without its pauses, has been said
        moment = part * (total - quiet)
        for a, b in pauses:
            if moment < a - 1e-6:
                break
            moment += b - a
        return moment

    for index in breaks:
        guess = expected(share[index + 1])
        near = [p for p in pauses if abs((p[0] + p[1]) / 2 - guess) < 0.7 and p[0] > anchors[-1][2]]
        if near:
            best = min(near, key=lambda p: abs((p[0] + p[1]) / 2 - guess))
            anchors.append((index + 1, best[0], best[1]))
    anchors.append((len(words), total, total))
    result = []
    for (first, _, begin), (last, finish, _) in zip(anchors, anchors[1:]):
        edges = begin + np.cumsum([0] + weights[first:last]) / sum(weights[first:last]) * (finish - begin)
        result += [(words[first + i], float(edges[i]), float(edges[i + 1])) for i in range(last - first)]
    return result


def _resample(audio, rate):
    done = run_ffmpeg("-f", "f32le", "-ar", rate, "-ac", 1, "-i", "pipe:0", "-ar", RATE, "-f", "f32le", "pipe:1", data=audio.astype("<f4").tobytes())
    return np.frombuffer(done.stdout, "<f4").copy()


# ------------------------------------------------------------------ online

def _edge(text, voice, speed=1.0, pitch=None, volume=None):
    import edge_tts

    kwargs = {"rate": f"{round((speed - 1) * 100):+d}%", "boundary": "WordBoundary"}
    if pitch and pitch != "+0Hz":
        kwargs["pitch"] = pitch
    if volume and volume != "+0%":
        kwargs["volume"] = volume

    async def fetch(opts):
        audio, marks = bytearray(), []
        async for part in edge_tts.Communicate(text, voice, **opts).stream():
            if part["type"] == "audio":
                audio += part["data"]
            elif part["type"] == "WordBoundary":
                marks.append((part["text"], part["offset"] / 1e7, (part["offset"] + part["duration"]) / 1e7))
        return bytes(audio), marks

    problem = None
    for attempt in range(3):
        try:
            data, marks = asyncio.run(asyncio.wait_for(fetch(kwargs), 60))
            break
        except TypeError:
            # Older edge_tts without pitch/volume kwargs: fall back cleanly.
            kwargs.pop("pitch", None)
            kwargs.pop("volume", None)
            try:
                data, marks = asyncio.run(asyncio.wait_for(fetch(kwargs), 60))
                break
            except Exception as exc:
                problem = exc
        except Exception as exc:  # the service fails in many ways; all of them mean "no voice right now"
            problem = exc
            if attempt == 0 and ("pitch" in kwargs or "volume" in kwargs):
                kwargs.pop("pitch", None)
                kwargs.pop("volume", None)
    else:
        raise StudioError(f"The online voice could not be reached ({type(problem).__name__}). Check the internet connection, or choose an offline voice.")
    if not data:
        raise StudioError("The online voice returned no sound. Try again, or choose another voice.")
    done = run_ffmpeg("-i", "pipe:0", "-ar", RATE, "-ac", 1, "-f", "f32le", "pipe:1", data=data)
    audio = np.frombuffer(done.stdout, "<f4").copy()
    return audio, match_words(text, marks, len(audio) / RATE)


def _plain(text):
    return "".join(c for c in unicodedata.normalize("NFC", text).lower() if unicodedata.category(c)[0] in "LMN")


def match_words(text, marks, total):
    """Give the words as written the times of the words as spoken."""
    words = text.split()
    spoken = [(_plain(t), a, b) for t, a, b in marks if _plain(t)]
    if not spoken:
        edges = np.linspace(0, total, len(words) + 1)
        return [(w, float(edges[i]), float(edges[i + 1])) for i, w in enumerate(words)]
    # Walk both texts by their share of characters: this survives numbers and joined words.
    lengths = np.cumsum([0] + [max(len(t), 1) for t, _, _ in spoken]) / sum(max(len(t), 1) for t, _, _ in spoken)
    plain = [max(len(_plain(w)), 0) for w in words]
    share = np.cumsum([0] + plain) / max(sum(plain), 1)
    exact = len(spoken) == sum(1 for p in plain if p)
    result, index = [], 0
    for position, word in enumerate(words):
        if not plain[position]:
            time = result[-1][2] if result else spoken[0][1]
            result.append((word, time, time))
        elif exact:
            result.append((word, spoken[index][1], spoken[index][2]))
            index += 1
        else:
            result.append((word, _at(share[position], lengths, spoken), _at(share[position + 1], lengths, spoken, True)))
    return result


def _at(share, lengths, spoken, ending=False):
    index = int(np.clip(np.searchsorted(lengths, share, side="left" if ending else "right") - 1, 0, len(spoken) - 1))
    inside = (share - lengths[index]) / max(lengths[index + 1] - lengths[index], 1e-9)
    return float(spoken[index][1] + np.clip(inside, 0, 1) * (spoken[index][2] - spoken[index][1]))
