"""Who says what: the narrator tells, and characters speak their own lines in their own voices.

A scene names its "speaker". What stands in quotation marks is said by the speaker, the rest by the narrator:
    "say": "She said: “Eat. It is hot only once.”", "speaker": "ammamma"
Without quotation marks the whole line belongs to the speaker."""
import re

import numpy as np

from . import voice
from .common import RATE

QUOTE = re.compile(r"[“\"„«]([^“”\"„«»]+)[”\"»]")
SHARPNESS = 24                       # how often in a second the mouth can change
# A voice for everybody: (female or male, how much higher than the voice itself). Children are the women's voices, higher.
SOUND = {"girl": ("female", 1.20), "boy": ("female", 1.13), "toddler": ("female", 1.30), "teen_girl": ("female", 1.08), "teen_boy": ("male", 1.12), "woman": ("female", 1.0), "man": ("male", 1.0),
         "grandma": ("female", 0.96), "grandpa": ("male", 0.97)}
# The offline voices from bright to deep, measured: 220 to 164 and 127 to 83 vibrations a second.
OFFLINE = {"female": ("story:1", "story:3", "story:0", "story:2", "story:4"), "male": ("story:5", "story:8", "story:6", "story:7", "story:9")}
GEMINI = {"female": ("gemini:Aoede", "gemini:Sulafat", "gemini:Kore", "gemini:Vindemiatrix"), "male": ("gemini:Puck", "gemini:Achird", "gemini:Charon", "gemini:Algieba")}


def parts(say, speaker):
    """[(is it the speaker, words as written)] of one line. Joined together they are the line again."""
    say = say.strip()
    if not speaker:
        return [(False, say)] if say else []
    if not QUOTE.search(say):
        return [(True, say)] if say else []
    out, last = [], 0
    for found in QUOTE.finditer(say):
        end = found.end() + len(re.match(r"[.,;:!?…]*", say[found.end():])[0])
        out += [(False, say[last:found.start()].strip()), (True, say[found.start():end].strip())]
        last = end
    return [(who, text) for who, text in [*out, (False, say[last:].strip())] if re.search(r"\w", text)]


def spoken(text, language="en"):
    """What the voice reads: without quotation marks, and never ending in a colon, which sounds like a mistake.

    Uses ``voice.prepare_spoken_text`` for multilingual / code-switch cleanup without
    mutating the display caption text.
    """
    cleaned = re.sub(r"\s+", " ", re.sub(r"[“”\"„«»]", "", text)).strip().rstrip(":,;").strip()
    return voice.prepare_spoken_text(cleaned, language) if cleaned else ""


def character_identity(name, player_info, assigned_voice, pitch=1.0):
    """Compact deterministic voice identity summary for a recurring character."""
    kind = (player_info or {}).get("type") or name
    sex, _ = _sound_of(kind)
    return {
        "name": name,
        "type": kind,
        "sex": sex,
        "voice": assigned_voice,
        "pitch": round(float(pitch), 3),
        "provider": voice.maker(assigned_voice),
    }


def _sound_of(kind):
    from . import parts as own, stage
    known = own.load()[0].get(kind) or {}
    kind = known.get("BASE", kind) if known.get("KIND") == "person" else kind
    if kind in SOUND:
        return SOUND[kind]
    tall = {**{n: 1.6 for n in stage.THINGS}, **({kind: known.get("HEIGHT", 1.6)})}.get(kind, 1.6)
    sex = "female" if sum(map(ord, kind)) % 2 else "male"
    return sex, 1.22 if tall < 1.0 else 1.10 if tall < 2.0 else 0.90 if tall > 2.9 else 1.0   # small things speak high, a wardrobe speaks low


def cast(players, narrator, voices, main, language):
    """{player: (voice, pitch)}. Nobody sounds like the narrator or like somebody else, as far as there are voices."""
    out, taken = {}, {main}
    maker = voice.maker(main) if main not in ("auto", "auto-male") else ""
    ready = {v[0] for v in voice.catalog(language)}
    online = maker == "gemini" or not maker and any(v.startswith("gemini:") for v in ready)
    for name, looks in players.items():
        sex, pitch = _sound_of(looks.get("type") or name)
        if name == narrator:
            out[name] = (main, 1.0)
        elif voices.get(name):
            out[name] = (voices[name], 1.0)
        else:
            fitting = (GEMINI if online else OFFLINE)[sex]
            fitting = fitting if pitch > 1.05 else fitting[::-1] if pitch < 0.99 else fitting[2:] + fitting[:2]
            wanted = [v for v in fitting if v in ready] or [v[0] for v in voice.catalog(language) if v[2] == sex and v[0].endswith("Neural")] or ["auto" if sex == "female" else "auto-male"]
            chosen = next((v for v in wanted if v not in taken), wanted[0])
            if chosen in taken:                              # no voice left: the same one from another body
                pitch *= 0.89 if pitch < 1.05 else 1.12
            taken.add(chosen)
            out[name] = (chosen, round(pitch, 3))
    return out


def _anti_alias(audio, pitch):
    """Windowed-sinc low-pass before pitching up to suppress high-frequency aliasing."""
    taps = 31
    cutoff = 0.47 / max(pitch, 1.0)
    n = np.arange(taps, dtype=np.float32) - (taps - 1) / 2.0
    kernel = np.sinc(2.0 * cutoff * n) * np.blackman(taps)
    kernel = (kernel / np.sum(kernel)).astype(np.float32)
    return np.convolve(audio, kernel, mode="same").astype(np.float32)


def _catmull_rom(src, positions):
    """Vectorized Catmull-Rom cubic interpolation with zero phase shift."""
    n = len(src)
    i1 = np.clip(np.floor(positions).astype(np.int64), 0, n - 1)
    t = (positions - i1).astype(np.float32)
    i0 = np.clip(i1 - 1, 0, n - 1)
    i2 = np.clip(i1 + 1, 0, n - 1)
    i3 = np.clip(i1 + 2, 0, n - 1)
    p0, p1, p2, p3 = src[i0], src[i1], src[i2], src[i3]
    t2 = t * t
    t3 = t2 * t
    return (0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )).astype(np.float32)


def higher(audio, words, pitch):
    """The same words from a smaller or larger body, using bandlimited cubic resampling."""
    if abs(pitch - 1) < 0.01 or not len(audio):
        return audio, words
    count = max(int(len(audio) / pitch), 1)
    src = audio.astype(np.float32, copy=False)
    if len(src) < 4:
        resampled = np.interp(np.linspace(0, len(src) - 1, count), np.arange(len(src)), src).astype(np.float32)
    else:
        if pitch > 1.02 and len(src) >= 31:
            src = _anti_alias(src, pitch)
        positions = np.linspace(0.0, len(src) - 1.0, count, dtype=np.float64)
        resampled = _catmull_rom(src, positions)
    return resampled, [(w, a / pitch, b / pitch) for w, a, b in words]


def _fade_edges(audio, ms=14.0):
    """Apply a smooth cosine fade-in and fade-out to prevent clicks/pops at cuts."""
    if not len(audio):
        return audio
    fade = min(int(RATE * ms / 1000.0), len(audio) // 2)
    if fade <= 1:
        return audio
    out = audio.astype(np.float32, copy=True)
    ramp = (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, fade, dtype=np.float32)))
    out[:fade] *= ramp
    out[-fade:] *= ramp[::-1]
    return out


def join(pieces):
    """Put the parts of a line one after the other. `pieces` are (who, text as written, samples, words).
    Returns (samples, words, [(who, start, end)])."""
    sound, words, turns, now = [], [], [], 0.0
    for number, (who, text, audio, marks) in enumerate(pieces):
        if number:
            gap = 0.22 if text[:1] in "“\"„«" else 0.28      # a natural breath before/after the other voice
            sound.append(np.zeros(int(gap * RATE), np.float32))
            now += gap
        audio = _fade_edges(audio)
        written = text.split()
        if len(written) == len(marks):                       # the captions show the line as it is written
            marks = [(w, a, b) for w, (_, a, b) in zip(written, marks)]
        words += [(w, a + now, b + now) for w, a, b in marks]
        turns.append((who, now, now + len(audio) / RATE))
        sound.append(audio)
        now += len(audio) / RATE
    return np.concatenate(sound).astype(np.float32), words, turns


def speaker_spans(turns, narrator=""):
    """{speaker: [(start, end), ...]} for every named speaker in `turns`.

    When `narrator` is set to a player name, narration turns (``""`` or ``False``)
    belong to that player so their mouth moves during their own narration as well
    as their quoted lines.
    """
    spans = {}
    for who, start, end in turns:
        owner = narrator if (who == "" or who is False) and narrator else who
        if owner and owner is not True:
            spans.setdefault(owner, []).append((float(start), float(end)))
    return spans


def mouth_for_turns(audio, intervals):
    """Mouth openness across one or more ``(start, end)`` speaking intervals.

    Mouth stays shut outside every interval so a speaker stops moving their lips
    during another character's quoted line.
    """
    if not intervals:
        return np.zeros(len(audio) // (RATE // SHARPNESS), np.int8)
    combined = np.zeros(len(audio) // (RATE // SHARPNESS), np.int8)
    for start, end in intervals:
        level = mouth(audio, start, end)
        if len(level) == len(combined):
            combined = np.maximum(combined, level)
    return combined


def mouth(audio, start=0.0, end=None):
    """How far a mouth is open, SHARPNESS times a second: 0 shut, 1 half, 2 open, 3 wide open."""
    step = RATE // SHARPNESS
    count = len(audio) // step
    if not count:
        return np.zeros(0, np.int8)
    loud = np.sqrt(np.mean(audio[:count * step].reshape(count, step).astype(np.float64) ** 2, axis=1))
    top = np.percentile(loud, 92) or 1e-9
    level = np.digitize(loud / top, (0.14, 0.42, 0.86)).astype(np.int8)
    for k in range(1, count - 1):                            # lips come together between syllables, also in a loud word
        if level[k] == level[k - 1] == 2 and loud[k] <= loud[k - 1] and loud[k] < loud[k + 1]:
            level[k] = 1
    times = (np.arange(count) + 0.5) / SHARPNESS
    level[(times < start) | (times > (end if end is not None else 1e9))] = 0
    return level
