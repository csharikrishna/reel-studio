"""Procedural foley & scene SFX generator for Reel Studio.

Everything here is synthesised in memory (no external licensing restrictions, works 100% offline).
Triggered automatically inside pipeline.py when `scene_sounds` is enabled."""
import numpy as np

from . import parts, stage as studio
from .common import RATE


def _lowpass(signal, cutoff):
    spectrum = np.fft.rfft(signal)
    freq = np.fft.rfftfreq(len(signal), 1 / RATE)
    return np.fft.irfft(spectrum / (1 + (freq / cutoff) ** 4), len(signal))


def _bandpass(signal, low, high):
    return _lowpass(signal, high) - _lowpass(signal, low)


def _stereo(mono, pan=0.0):
    left = mono * np.cos((pan + 1) * np.pi / 4)
    right = mono * np.sin((pan + 1) * np.pi / 4)
    return np.stack([left, right]).astype(np.float32)


def pop():
    """Soft playful clay pop for timed `then` changes."""
    n = int(0.14 * RATE)
    t = np.arange(n) / RATE
    freq = 280 + 520 * np.exp(-t * 36)
    phase = 2 * np.pi * np.cumsum(freq) / RATE
    env = np.minimum(1, t / 0.004) * np.exp(-t * 28)
    return _stereo(np.sin(phase) * env * 0.22)


def boing():
    """Cute bouncy spring sound when a character jumps or bounces."""
    n = int(0.36 * RATE)
    t = np.arange(n) / RATE
    freq = 190 + 180 * (1 - np.exp(-t * 14)) + 42 * np.sin(2 * np.pi * 16 * t) * np.exp(-t * 5)
    phase = 2 * np.pi * np.cumsum(freq) / RATE
    env = np.minimum(1, t / 0.008) * np.exp(-t * 6.5)
    return _stereo(np.sin(phase) * env * 0.16)


def click():
    """Quiet tactile switch click for lights turning off."""
    n = int(0.06 * RATE)
    t = np.arange(n) / RATE
    noise = np.random.default_rng(11).standard_normal(n)
    body = _bandpass(noise, 700, 4200) * np.exp(-t * 130)
    tick = np.sin(2 * np.pi * 1450 * t) * np.exp(-t * 190) * 0.45
    return _stereo((body * 0.7 + tick) * 0.25)


def shutter():
    """A short, dry mechanical camera shutter with a bright click and tiny release."""
    n = int(0.105 * RATE)
    t = np.arange(n) / RATE
    noise = np.random.default_rng(23).standard_normal(n)
    snap = _bandpass(noise, 950, 8500) * np.exp(-t * 95)
    spring = np.sin(2 * np.pi * (1750 - 420 * t) * t) * np.exp(-t * 48)
    return _stereo((snap * 0.18 + spring * 0.12) * np.minimum(1, t / 0.0015), pan=0.05)


def crunch():
    """Layered, deterministic crisp-food bite: dry crackle, a low snap and a short airy tail."""
    n = int(0.34 * RATE)
    t = np.arange(n) / RATE
    rng = np.random.default_rng(711)
    noise = rng.standard_normal(n)
    crackle = _bandpass(noise, 900, 9500) * np.exp(-t * 18)
    low_noise = _bandpass(noise, 120, 850) * np.exp(-t * 42)
    snap = np.sin(2 * np.pi * (210 - 95 * t) * t) * np.exp(-t * 27)
    tail = _bandpass(rng.standard_normal(n), 1800, 7200) * np.exp(-t * 32)
    envelope = np.minimum(1, t / 0.002)
    return _stereo((crackle * 0.105 + low_noise * 0.075 + snap * 0.22 + tail * 0.035) * envelope, pan=-0.04)


def sparkle():
    """Warm gentle chime when a lamp, diya, or candle glows on."""
    n = int(0.75 * RATE)
    t = np.arange(n) / RATE
    mono = np.zeros(n, np.float32)
    for delay, hz, amp in ((0.0, 1046.5, 0.35), (0.06, 1318.5, 0.30), (0.12, 1568.0, 0.28), (0.20, 2093.0, 0.20)):
        i0 = int(delay * RATE)
        dt = t[:n - i0]
        tone = (np.sin(2 * np.pi * hz * dt) + 0.25 * np.sin(2 * np.pi * hz * 2 * dt)) * np.minimum(1, dt / 0.006) * np.exp(-dt * 6.5)
        mono[i0:] += tone * amp
    return _stereo(mono * 0.14, pan=0.15)


def sizzle(seconds=1.1):
    """Quiet hot-food crackle under a fresh dosa delivery."""
    n = max(int(seconds * RATE), RATE // 4)
    t = np.arange(n) / RATE
    noise = np.random.default_rng(91).standard_normal(n)
    hiss = _bandpass(noise, 1500, 9000)
    envelope = np.minimum(1, t / 0.08) * np.minimum(1, (seconds - t) / 0.18)
    rms = float(np.sqrt(np.mean(hiss ** 2))) + 1e-6
    return _stereo(hiss * (0.012 / rms) * envelope)


def rain(seconds):
    """Gentle stereo rain ambience bed for `weather: 'rain'` scenes."""
    n = max(int(seconds * RATE), RATE // 2)
    rng = np.random.default_rng(42)
    left = _bandpass(rng.standard_normal(n), 350, 3800)
    right = _bandpass(rng.standard_normal(n), 350, 3800)
    fade = min(int(0.25 * RATE), n // 4)
    env = np.ones(n, np.float32)
    env[:fade] = np.linspace(0, 1, fade)
    env[-fade:] = np.linspace(1, 0, fade)
    bed = np.stack([left, right]).astype(np.float32)
    rms = float(np.sqrt(np.mean(bed ** 2))) + 1e-6
    return (bed * (0.018 / rms) * env).astype(np.float32)


def step(number=0, heavy=1.0):
    """One soft footstep on the studio floor."""
    n = int(0.11 * RATE)
    t = np.arange(n) / RATE
    noise = np.random.default_rng(40 + number % 4).standard_normal(n)
    sole = _bandpass(noise, 180, 1500) * np.exp(-t * 62)
    body = np.sin(2 * np.pi * (78 + 6 * (number % 3)) * t) * np.exp(-t * 48) * 0.6
    return _stereo((sole * 0.55 + body) * np.minimum(1, t / 0.003) * 0.17 * heavy)


def _word_times(scene):
    """Timed word starts for a scene, normalised to lowercase ASCII words."""
    out = []
    for item in scene.get("words") or []:
        if not isinstance(item, (tuple, list)) or len(item) < 3:
            continue
        token = "".join(ch for ch in str(item[0]).lower() if ch.isalnum())
        try:
            at = float(item[1])
        except (TypeError, ValueError):
            continue
        if token:
            out.append((token, at))
    return out


def _word_time(scene, word, fallback):
    return next((at for token, at in _word_times(scene) if token == word), fallback)


def _render_cue(sound, number, cue, length):
    if sound == "step":
        return step(number, float(cue.get("heavy", 1.0)))
    if sound == "sizzle":
        secs = float(cue.get("seconds", 1.1))
        return sizzle(min(secs, length))
    return _CUE_MAKERS[sound]()


_CUE_MAKERS = {
    "pop": pop,
    "boing": boing,
    "click": click,
    "shutter": shutter,
    "crunch": crunch,
    "sparkle": sparkle,
    "sizzle": sizzle,
    "step": step,
}


def _film_cues(cues_spec, scene, start, length):
    """Expand declarative plain-data film CUES into (stereo_audio, absolute_start_seconds)."""
    out = []
    for cue in cues_spec or ():
        if not isinstance(cue, dict):
            continue
        sound = cue.get("sound")
        if sound not in _CUE_MAKERS:
            continue
        if "fractions" in cue:
            for n, frac in enumerate(cue["fractions"]):
                out.append((_render_cue(sound, n, cue, length), start + length * float(frac)))
            continue
        fallback = float(cue.get("at", 0.0))
        if "max_fraction" in cue:
            fallback = min(fallback, length * float(cue["max_fraction"]))
        anchor = _word_time(scene, str(cue["word"]).strip().lower(), fallback) if cue.get("word") else fallback
        if "offsets" in cue:
            for n, offset in enumerate(cue["offsets"]):
                out.append((_render_cue(sound, n, cue, length), start + anchor + float(offset)))
        elif "count" in cue:
            every = float(cue.get("every", 0.0))
            for n in range(int(cue["count"])):
                out.append((_render_cue(sound, n, cue, length), start + anchor + n * every))
        else:
            out.append((_render_cue(sound, 0, cue, length), start + anchor))
    return out


def cues_for_scene(scene):
    """Return list of (stereo_audio, absolute_start_seconds) foley cues for one scene."""
    stage = scene.get("stage")
    if not isinstance(stage, dict):
        return []
    out = []
    start = float(scene.get("start", 0.0))
    length = float(scene.get("length", 2.0))
    film = str(stage.get("film") or "")

    if film:
        facts = parts.load()[0].get(film) or {}
        return _film_cues(facts.get("CUES"), scene, start, length)

    # Character bounce/jump cue
    people = stage.get("people") or []
    if any(p.get("does") == "jump" for p in people):
        out.append((boing(), start + min(0.35, length * 0.25)))

    # Footsteps, while somebody really walks in or out (the picture: stage.StageShot)
    for p in people:
        for wish in ("enters", "leaves"):
            if p.get(wish):
                run = p[wish] == "run"
                lasts, apart = (0.75, 0.19) if run else (1.25, 0.36)
                begin = 0.30 if wish == "enters" else max(length - lasts - 0.45, 0.4)
                out += [(step(n, 1.25 if run else 1.0), start + begin + n * apart) for n in range(int(lasts / apart))]

    # Warm glow arrival cue when a lamp/diya/candle is lit in glow/lamp mode
    lit_prop = any(t.get("what") in ("diya", "candle", "lamp", "brass_diya", "lantern") and t.get("on", True) for t in (stage.get("things") or []))
    held_glow = any(p.get("holds") in ("diya", "candle", "brass_diya", "lantern") for p in people)
    if stage.get("light") == "glow" and (lit_prop or held_glow):
        out.append((sparkle(), start + 0.12))

    # Timed `then` cue on the exact spoken word
    then = stage.get("then")
    if isinstance(then, dict):
        when = start + studio.moment(scene)
        if then.get("light") == "dark" or any(p.get("on") is False for p in (then.get("people") or [])):
            out.append((click(), when))
        elif then.get("light") in ("lamp", "glow"):
            out.append((sparkle(), when))
        elif then.get("people"):
            out.append((pop(), when))

    return out


def cues(timeline):
    """All sounds of a video. Rain goes on over the cuts between scenes that follow each other."""
    out, wet = [], None
    for scene in timeline:
        if scene.get("stage"):
            out += cues_for_scene(scene)
        if (scene.get("stage") or {}).get("weather") == "rain":
            wet = [wet[0] if wet else scene["start"], scene["start"] + scene["length"]]
        elif wet:
            out.append((rain(wet[1] - wet[0]), wet[0]))
            wet = None
    return out + ([(rain(wet[1] - wet[0]), wet[0])] if wet else [])
