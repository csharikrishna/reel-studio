"""Acting direction, emotion profiles, and spoken-text normalization for TTS."""
import re
import unicodedata

from .plan import TEMPO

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


def _short(style):
    """The first words of a direction, whole words only."""
    style = re.split(r"[.;:]", (style or "").strip())[0]
    return style if len(style) <= 110 else style[:110].rsplit(" ", 1)[0]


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
