"""Original music, composed to the exact length of each video.

Everything is synthesised here, so there is no licence to check and the track always
ends properly instead of being cut off."""
import numpy as np

from .common import RATE

# Beats per minute, chords (semitones from A2) and which parts play.
MOODS = {
    "tender": {"bpm": 58},  # a felt piano, see _tender
    "warm": {"bpm": 92, "chords": [(-4, 3, 8, 12, 19), (-2, 5, 10, 14, 17), (0, 7, 12, 15, 22), (3, 10, 15, 19, 22)], "drums": 0.55, "pluck": 0.8},
    "upbeat": {"bpm": 112, "chords": [(3, 10, 15, 19, 22), (-2, 5, 10, 14, 17), (0, 7, 12, 15, 19), (-4, 3, 8, 12, 15)], "drums": 1.0, "pluck": 1.0},
    "calm": {"bpm": 76, "chords": [(-4, 3, 8, 12, 19), (3, 10, 15, 19, 26), (0, 7, 12, 15, 22), (-2, 5, 10, 14, 17)], "drums": 0.0, "pluck": 0.55},
    # for stories: a slow heartbeat in minor, dry pizzicato with a wink, and light steps in a bright, open key
    "tense": {"bpm": 72, "chords": [(0, 7, 12, 15, 19), (-4, 3, 8, 12, 15), (0, 7, 12, 15, 20), (-5, 2, 7, 11, 14)], "drums": 0.0, "pluck": 0.34, "home": (0, 7, 12, 15, 19), "heart": 0.9, "tick": 0.5, "short": 0.9},
    "playful": {"bpm": 118, "chords": [(3, 10, 15, 19, 22), (0, 7, 12, 16, 19), (5, 12, 17, 20, 24), (-2, 5, 10, 14, 17)], "drums": 0.45, "pluck": 1.25, "short": 0.28, "pads": 0.25, "steps": (0, 2, 4, None, 1, 3, None, 2)},
    "curious": {"bpm": 98, "chords": [(3, 10, 15, 19, 26), (5, 12, 17, 21, 24), (0, 7, 12, 15, 22), (-2, 5, 10, 14, 21)], "drums": 0.4, "pluck": 0.95, "short": 0.7, "tick": 0.25},
}


HOME = (3, 10, 15, 19, 22)  # C major: every track resolves here


def beat_seconds(mood):
    return 60 / MOODS.get(mood, MOODS["warm"])["bpm"]


def _hz(semitone):
    return 110.0 * 2 ** (semitone / 12)


def _lowpass(signal, cutoff):
    spectrum = np.fft.rfft(signal)
    frequency = np.fft.rfftfreq(len(signal), 1 / RATE)
    return np.fft.irfft(spectrum / (1 + (frequency / cutoff) ** 4), len(signal))


def _add(track, sound, at, gain=1.0):
    start = int(at * RATE)
    if start < len(track):
        end = min(len(track), start + len(sound))
        track[start:end] += sound[:end - start] * gain


def _pad(notes, seconds):
    t = np.arange(int(seconds * RATE)) / RATE
    left, right = np.zeros_like(t), np.zeros_like(t)
    for index, note in enumerate(notes):
        f = _hz(note)
        for detune, side in ((-0.35, 0), (0.35, 1), (0.0, 2)):
            wave = sum(np.sin(2 * np.pi * (f * k + detune * k ** 0.5) * t + index + k) / k ** 1.7 for k in range(1, 6))
            if side != 1:
                left += wave
            if side != 0:
                right += wave
    shape = np.minimum(1, t / 0.7) * np.minimum(1, (seconds - t) / 0.9)
    return np.stack([left, right]) * shape / (len(notes) * 3)


def _pluck(note, seconds=1.6, bright=1.0):
    t = np.arange(int(seconds * RATE)) / RATE
    f = _hz(note)
    tone = sum(np.sin(2 * np.pi * f * k * t) * np.exp(-t * (2.2 + 2.6 * k)) * bright ** (k - 1) / k ** 1.2 for k in (1, 2, 3, 4, 6))
    return tone * np.minimum(1, t / 0.004)


def _kick():
    t = np.arange(int(0.32 * RATE)) / RATE
    return np.sin(2 * np.pi * (48 * t + 5.5 * (1 - np.exp(-t * 32)))) * np.exp(-t * 11)


def _brush(seconds, decay, low, high, seed):
    noise = np.random.default_rng(seed).standard_normal(int(seconds * RATE))
    t = np.arange(len(noise)) / RATE
    return (_lowpass(noise, high) - _lowpass(noise, low)) * np.exp(-t * decay)


def _room(stereo, seconds=1.9, amount=0.28):
    size = int(seconds * RATE)
    random = np.random.default_rng(7)
    fade = np.exp(-np.arange(size) / RATE * 3.4)
    total = stereo.shape[1] + size
    wet = []
    for channel in stereo:
        tail = _lowpass(random.standard_normal(size) * fade, 3800)
        tail /= np.sqrt(np.sum(tail ** 2))
        wet.append(np.fft.irfft(np.fft.rfft(channel, total) * np.fft.rfft(tail, total), total)[:stereo.shape[1]])
    return stereo + np.array(wet) * amount


def _felt(note, seconds, touch):
    """One soft piano note: felt on the hammer, two strings that beat very slowly, a tone that darkens as it fades."""
    t = np.arange(int(seconds * RATE)) / RATE
    f, sound = _hz(note), 0
    for k in range(1, 9):
        stretched = f * k * np.sqrt(1 + 0.00035 * k * k)
        if stretched > 9000:
            break
        loud = np.exp(-(k - 1) * (0.95 - 0.45 * touch)) * (0.75 if k == 2 else 1)
        fall = (0.42 + 0.34 * k) * (f / 262) ** 0.45
        sound = sound + loud * (np.sin(2 * np.pi * stretched * t) + 0.7 * np.sin(2 * np.pi * stretched * 1.0007 * t + 0.6)) * (0.75 * np.exp(-t * fall * 2.2) + 0.25 * np.exp(-t * fall * 0.6))
    knock = _lowpass(np.random.default_rng(int(note) + 50).standard_normal(len(t)), 420) * np.exp(-t * 55)
    sound = sound + knock / max(np.abs(knock).max(), 1e-9) * 0.05
    return sound * np.minimum(1, t / 0.009) * np.minimum(1, (seconds - t) / 0.35) * touch


def _tender(seconds, landing):
    """A quiet piano piece that grows with the story and comes home on its last word (`landing`)."""
    beat = beat_seconds("tender")
    bar = 4 * beat
    out, strings = np.zeros((2, int(seconds * RATE))), np.zeros((2, int(seconds * RATE)))
    #         bass  chord notes      melody: (beat, note)
    phrase = [(-9, (7, 10, 15), ((0, 19), (2, 22))), (-10, (5, 10, 14), ((0, 17), (3, 19))), (-12, (3, 7, 12), ((0, 15),)), (-16, (3, 8, 12), ((1, 12), (2, 15), (3, 17))),
              (-5, (3, 10, 15), ((0, 19), (2, 17), (3, 15))), (-7, (5, 8, 12), ((0, 20), (3, 19))), (-16, (3, 8, 12), ((0, 12), (1, 15))), (-14, (5, 10, 14), ((0, 17), (2, 14)))]
    chance, count = np.random.default_rng(12), int(landing // bar)

    def play(note, at, length, touch, side):
        at = max(0.0, at + chance.normal(0, 0.011))
        tone = _felt(note, min(length, seconds - at), touch * chance.uniform(0.92, 1.08))
        _add(out[0], tone, at, 1 - side)
        _add(out[1], tone, at, side)

    if landing - count * bar > 1.2:  # the first bar does not begin at zero: a few notes ask a question
        for at, note, touch in ((0.10, -9, 0.40), (0.14, 10, 0.46), (2 * beat, 15, 0.38), (3 * beat, 19, 0.34)):
            if at < landing - count * bar - 0.3:
                play(note, at, 4.5, touch, 0.52)
    for number in range(count):
        start, left = landing - (count - number) * bar, count - number
        bass, chord, melody = phrase[(8 - left) % 8]
        way = number / max(count - 1, 1)
        swell = 0.62 + 0.26 * np.sin(np.pi * min(way / 0.82, 1) / 2) if left > 2 else 0.52
        play(bass, start, bar * 1.25, 0.60 * swell, 0.42)
        steps = ((1, 0), (2, 1), (3, 2)) if way < 0.45 or left <= 2 else ((0.5, 0), (1, 1), (1.5, 2), (2, 1), (2.5, 0), (3, 1), (3.5, 2))
        for at, index in steps:
            play(chord[index], start + at * beat, 2.6 * beat, 0.40 * swell, 0.40 + 0.08 * index)
        if number and (way > 0.22 or number % 2 == 0):
            for at, note in melody:
                play(note, start + at * beat, 3.2 * beat, 0.74 * swell, 0.60)
        if way > 0.38:
            pad = _pad([n for n in chord], bar + 0.9)
            for side in (0, 1):
                _add(strings[side], pad[side], start, 0.95 * min((way - 0.38) / 0.3, 1) * (0.55 if left <= 2 else 1))
    for delay, note, touch in ((0, -9, 0.42), (0.05, 7, 0.34), (0.12, 10, 0.34), (0.20, 15, 0.46), (2 * beat, 19, 0.30), (3 * beat, 27, 0.22)):  # home
        if landing + delay < seconds - 0.4:
            play(note, landing + delay, seconds, touch, 0.5)
    mix = _room(out + strings * 0.42, 2.6, 0.42)
    t = np.arange(mix.shape[1]) / RATE
    mix *= np.clip((seconds - t) / 1.3, 0, 1)
    return (mix / max(np.abs(mix).max(), 1e-6) * 0.8).astype(np.float32)


def compose(mood, seconds, lift_at=0.0, landing=None):
    """A stereo track of exactly `seconds`. The rhythm enters at `lift_at`, the last word falls at `landing`."""
    if mood == "tender":
        return _tender(seconds, landing or seconds - 3)
    style = MOODS[mood]
    beat = 60 / style["bpm"]
    size = int(seconds * RATE)
    pads, notes, low, drums = np.zeros((2, size)), np.zeros((2, size)), np.zeros(size), np.zeros(size)
    bars = int(np.ceil(seconds / (4 * beat)))
    lift = round(lift_at / beat) * beat
    last_bar = max(bars - 1, 1)
    pattern = style.get("steps", (0, 2, 4, 3, 1, 3, 4, 2))
    length, home, tick = style.get("short", 1.5), style.get("home", HOME), _brush(0.03, 160, 3000, 9000, 3)
    kick, snare, hat = _kick(), _brush(0.22, 20, 900, 5200, 1), _brush(0.07, 65, 5200, 11000, 2)
    for bar in range(bars):
        start = bar * 4 * beat
        chord = home if bar == last_bar and bars > 2 else style["chords"][bar % 4]
        pad = _pad(chord[1:], 4 * beat + 0.8)
        for side in (0, 1):
            _add(pads[side], pad[side], start, 0.85)
        bass = _pluck(chord[0] - 12, 4 * beat, 0.45)
        if start + 0.01 >= lift:
            _add(low, bass, start, 0.75)
            if style["drums"]:
                _add(low, bass, start + 2.5 * beat, 0.45)
        for step in range(8):
            at = start + step * beat / 2
            if style.get("tick") and at < seconds - 2 * beat:
                _add(drums, tick, at, style["tick"] * (1.0 if step % 2 == 0 else 0.5))
            if step % 2 and at < lift or pattern[step] is None:
                continue
            tone = _pluck(chord[pattern[step]] + 12, length, 0.75)
            tone *= np.minimum(1, np.arange(len(tone))[::-1] / (0.05 * RATE))
            pan = 0.5 + 0.28 * np.sin(step * 2.1 + bar)
            level = style["pluck"] * (0.30 if step % 4 == 0 else 0.21)
            _add(notes[0], tone, at, level * (1 - pan) * 2)
            _add(notes[1], tone, at, level * pan * 2)
        if style.get("heart") and start < seconds - 3 * beat:
            for at, level in ((0, 1.0), (0.32, 0.65), (2 * beat, 0.9), (2 * beat + 0.32, 0.6)):
                _add(low, kick, start + at, level * style["heart"])
        if style["drums"] and start + 0.01 >= lift and start < seconds - 2.5 * beat:
            for step in range(8):
                at = start + step * beat / 2
                if step in ((0, 5) if style["drums"] < 1 else (0, 2, 4, 6)):
                    _add(drums, kick, at, 0.62)
                if step in (2, 6):
                    _add(drums, snare, at, 0.42)
                _add(drums, hat, at, 0.30 if step % 2 else 0.17)
    mix = _room(pads * 0.55 * style.get("pads", 1.0) + notes, amount=0.30) + low * 0.55 + drums * max(style["drums"], style.get("tick", 0)) * 0.75
    t = np.arange(size) / RATE
    mix *= np.minimum(1, t / 0.25) * np.clip((seconds - t) / 1.6, 0, 1) ** 1.3
    return (mix / max(np.abs(mix).max(), 1e-6) * 0.8).astype(np.float32)


def whoosh(seconds=0.55):
    """A soft movement sound for scene changes."""
    noise = np.random.default_rng(11).standard_normal(int(seconds * RATE))
    t = np.linspace(0, 1, len(noise))
    air = _lowpass(noise, 1500) - _lowpass(noise, 260)
    shape = np.sin(np.pi * t ** 0.8) ** 2.4
    air = air / np.abs(air).max() * shape
    return np.stack([air * (1 - 0.6 * t), air * (0.4 + 0.6 * t)]).astype(np.float32)


def riser(seconds):
    """Air and a tone that climb and stop dead: something is about to happen."""
    t = np.linspace(0, 1, int(seconds * RATE))
    noise = np.random.default_rng(21).standard_normal(len(t))
    dark, light = _lowpass(noise, 900) - _lowpass(noise, 200), _lowpass(noise, 6500) - _lowpass(noise, 1500)
    air = dark / np.abs(dark).max() * (1 - t) + light / np.abs(light).max() * t
    pitch = np.cumsum(110 * 2 ** (1.6 * t ** 1.5)) / RATE
    tone = np.sin(2 * np.pi * pitch) + 0.5 * np.sin(2 * np.pi * pitch * 1.503)
    shape = t ** 2.6 * np.minimum(1, (1 - t) * seconds / 0.02)
    out = (air * 0.55 + tone * 0.16) * shape
    return np.stack([out, np.roll(out, 240)]).astype(np.float32)


def hit():
    """One deep, soft-edged blow with a long tail."""
    t = np.arange(int(1.7 * RATE)) / RATE
    low = np.sin(2 * np.pi * (43 * t + 9 * (1 - np.exp(-t * 18)))) * np.exp(-t * 3.4)
    noise = _lowpass(np.random.default_rng(31).standard_normal(len(t)), 700)
    out = low + noise / np.abs(noise).max() * np.exp(-t * 14) * 0.5
    out *= np.minimum(1, t / 0.003) * np.minimum(1, (1.7 - t) / 0.3)
    return _room(np.stack([out, out]), 1.2, 0.22).astype(np.float32)
