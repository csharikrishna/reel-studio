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

import numpy as np

from . import cloud, storyteller
from .brains import key as service_key
from .common import MODELS, RATE, Cancelled, StudioError, fingerprint, run_ffmpeg, settings
from .net import ServiceError
from .plan import TEMPO
from . import voice_align as _voice_align
from .voice_acting import (
    _ABBR_EN,
    _EMOTION_PATTERNS,
    _EMOTION_PROFILES,
    _INDIC_RANGE,
    _LANG_TAG,
    _SCRIPT_JOIN_LR,
    _SCRIPT_JOIN_RL,
    _mood,
    _short,
    map_performance,
    performance_for,
    prepare_spoken_text,
)
from .voice_align import (
    _at,
    _ends,
    _envelope,
    _length,
    _pauses,
    _place,
    _plain,
    _spread,
    _trim,
    match_words,
    sounds,
    split,
)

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


def _ended(line):
    return line if re.search(r"[.?!।…]$", line) else line + "."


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
        words += [(w, position + a, position + b) for w, a, b in _spread(sentence, audio, rate, language, phonemize=_phonemes)]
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


def time_words(text, audio):
    """Word times for speech that came without them, routing English phonemes through ``voice._phonemes``."""
    return _voice_align.time_words(text, audio, phonemize=_phonemes)


def _phonemes(text, language):
    """The sounds of a text. Marks for a change of language, such as (en), must not be read aloud."""
    return re.sub(r"\([a-z-]{2,7}\)", "", _reader().phonemize(text, language)).strip()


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
