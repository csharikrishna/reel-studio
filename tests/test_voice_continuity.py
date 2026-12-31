"""Unit tests for voice continuity, narrator mouth sync, and TTS quota cooldowns.

All network/TTS calls are mocked — zero live API quota is consumed.
Run: runtime\\env\\Scripts\\python.exe tests\\test_voice_continuity.py
"""
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from studio import cloud, dialogue, pipeline, voice  # noqa: E402
from studio.common import RATE  # noqa: E402
from studio.net import ServiceError  # noqa: E402

wrong = []


def check(name, good, why=""):
    print(("ok     " if good else "WRONG  ") + name + ("" if good else f": {why}"))
    if not good:
        wrong.append(name)


def _tone(seconds, amp=0.5):
    t = np.arange(int(seconds * RATE), dtype=np.float32)
    return (np.sin(t / 40.0) * amp).astype(np.float32)


def _silence(seconds):
    return np.zeros(int(seconds * RATE), dtype=np.float32)


# 1. Narrator/speaker continuity: speaker_spans attributes "" turns to narrator
turns_mixed = [("", 0.0, 1.0), ("doctor", 1.2, 2.2), ("", 2.4, 3.4)]
spans_with_narr = dialogue.speaker_spans(turns_mixed, narrator="seller")
check(
    "speaker_spans attributes narrator turns to narrator player",
    spans_with_narr == {"seller": [(0.0, 1.0), (2.4, 3.4)], "doctor": [(1.2, 2.2)]},
    spans_with_narr,
)

spans_no_narr = dialogue.speaker_spans(turns_mixed, narrator="")
check(
    "speaker_spans skips narrator turns when narrator is empty",
    spans_no_narr == {"doctor": [(1.2, 2.2)]},
    spans_no_narr,
)

# 2. mouth_for_turns moves narrator's mouth during narration and shuts it during another speaker's quote
audio = np.concatenate([_tone(1.0), _silence(0.2), _tone(1.0), _silence(0.2), _tone(1.0)])
seller_mouth = dialogue.mouth_for_turns(audio, [(0.0, 1.0), (2.4, 3.4)])
doctor_mouth = dialogue.mouth_for_turns(audio, [(1.2, 2.2)])
# SHARPNESS = 24 fps
check(
    "narrator mouth opens on both own narration turns and shuts during quote",
    seller_mouth[12] >= 2 and seller_mouth[40] == 0 and seller_mouth[68] >= 2,
    (int(seller_mouth[12]), int(seller_mouth[40]), int(seller_mouth[68])),
)
check(
    "other speaker mouth opens only during their quote",
    doctor_mouth[12] == 0 and doctor_mouth[40] >= 2 and doctor_mouth[68] == 0,
    (int(doctor_mouth[12]), int(doctor_mouth[40]), int(doctor_mouth[68])),
)

# 3. _timeline() wires narrator mouth for pure narration scene ("speaker": "")
plan_narr = {
    "tempo": "natural",
    "end": None,
    "narrator": "seller",
    "scenes": [{"say": "I kept every cup marked down.", "speaker": "", "pause": 0.0, "title": "", "stage": None, "media": None}],
}
speech_narr = {0: (_tone(1.5), [("I", 0.0, 0.2)], [("", 0.0, 1.5)])}
tl, _ = pipeline._timeline(plan_narr, speech_narr, None, 0.5)
check(
    "timeline gives visible narrator a mouth track on pure narration turns",
    "seller" in tl[0]["mouths"] and tl[0]["mouths"]["seller"][1].max() >= 2,
    list(tl[0]["mouths"].keys()),
)

# 4. dialogue.cast keeps one persistent voice profile per speaker, narrator gets main voice
cast_map = dialogue.cast(
    {"seller": {"type": "man"}, "doctor": {"type": "man"}, "boy": {"type": "boy"}},
    "seller",
    {},
    "story:5",
    "en",
)
check(
    "cast keeps narrator on main voice with pitch 1.0 and distinct voices for others",
    cast_map["seller"] == ("story:5", 1.0) and cast_map["doctor"][0] != "story:5" and len({v[0] for v in cast_map.values()}) == 3,
    cast_map,
)

# 5. Gemini TTS daily 429 vs temporary 3-RPM 429 detection & cooldown
voice.clear_cooldowns()
daily_err = ServiceError(
    "The free limit of Gemini is used up for now. It said: Rate limit exceeded for model "
    "gemini-3.8-flash-lite-tts (limit: 10 requests per day on Free Tier). Please retry in 14h35m29s.",
    "quota",
)
daily_err.daily = True

rpm_err = ServiceError(
    "The free limit of Gemini is used up for now. It said: Rate limit exceeded for model "
    "gemini-3.8-flash-tts (limit: 3 requests per minute on Free Tier). Please retry in 18s.",
    "quota",
)
rpm_err.daily = False

check("detects daily 429 quota exhaustion", voice.is_daily_quota_error(daily_err) and not voice.is_rpm_quota_error(daily_err))
check("distinguishes temporary 3-RPM 429 from daily", voice.is_rpm_quota_error(rpm_err) and not voice.is_daily_quota_error(rpm_err))

# Mock Gemini TTS daily 429 -> verify cooldown prevents repeated calls to dead model
with tempfile.TemporaryDirectory() as tmp:
    cache = Path(tmp)
    calls = {"gemini": 0, "simple": 0}

    def fake_together(lines, name, language, style, cache_dir, acting, tempo, cancelled):
        calls["gemini"] += 1
        raise daily_err

    def fake_speak(text, name, cache_dir, language, tempo, feeling, slower):
        calls["simple"] += 1
        return _tone(0.5, 0.2), [(w, 0.0, 0.1) for w in text.split()]

    with mock.patch.object(voice, "candidates", return_value=["gemini:Achird", "story:5"]), \
         mock.patch.object(voice, "_together", side_effect=fake_together), \
         mock.patch.object(voice, "speak", side_effect=fake_speak):
        _, used1, notes1 = voice.record(["Hello world."], "gemini:Achird", "en", "", cache)
        _, used2, notes2 = voice.record(["Second character."], "gemini:Achird", "en", "", cache)

    check("first call falls back to story:5 with clear daily quota note", used1 == "story:5" and any("daily quota" in n.lower() for n in notes1), (used1, notes1))
    check("second call skips cooled-down Gemini TTS without extra request", calls["gemini"] == 1 and used2 == "story:5" and any("cooldown" in n.lower() for n in notes2), (calls, used2, notes2))
    check("provider_status exposes cooldown without leaking keys", "gemini" in voice.provider_status() and f"gemini:{cloud.SPEECH_MODELS[-1]}" in voice.provider_status(), voice.provider_status())

# 6. RPM 429 does NOT trigger long daily cooldown
voice.clear_cooldowns()
with tempfile.TemporaryDirectory() as tmp:
    cache = Path(tmp)
    with mock.patch.object(voice, "candidates", return_value=["gemini:Achird", "story:5"]), \
         mock.patch.object(voice, "_together", side_effect=rpm_err), \
         mock.patch.object(voice, "speak", return_value=(_tone(0.5, 0.2), [("Hi", 0.0, 0.2)])):
        _, used_rpm, notes_rpm = voice.record(["Hi."], "gemini:Achird", "en", "", cache)
    check("RPM 429 logs temporary per-minute note and does not set daily cooldown", used_rpm == "story:5" and any("per-minute" in n.lower() for n in notes_rpm) and voice.cooldown_remaining("gemini") == 0.0, (notes_rpm, voice.provider_status()))

# 7. Exact fallback transparency in pipeline._speech when voice changes
voice.clear_cooldowns()
with tempfile.TemporaryDirectory() as tmp:
    cache = Path(tmp)
    test_plan = {
        "voice": "gemini:Achird",
        "voice_style": "",
        "language": "en",
        "tempo": "natural",
        "narrator": "",
        "players": {},
        "voices": {},
        "scenes": [{"say": "Hello.", "speaker": "", "acting": "", "recording": None}],
        "end": None,
    }
    notes = []
    with mock.patch.object(voice, "record", return_value=([(_tone(0.5, 0.2), [("Hello.", 0.0, 0.5)])], "story:5", [])):
        pipeline._speech(test_plan, cache, pipeline.Progress(), notes)
    check("pipeline._speech records fallback note when provider changes silently", any("fell back" in n.lower() and "gemini:Achird" in n and "story:5" in n for n in notes), notes)

# 8. limit_peak keeps audio strictly <= -1.0 dBFS without hard 0 dBFS clipping
loud = np.array([[1.2, -1.5, 0.5], [0.8, -0.9, 1.1]], dtype=np.float32)
limited = pipeline.limit_peak(loud, ceiling_db=-1.0)
ceiling = 10.0 ** (-1.0 / 20.0)
max_peak = float(np.max(np.abs(limited)))
check("limit_peak clamps 1.5 peak down to <= -1.0 dBFS", max_peak <= ceiling + 1e-6 and max_peak > 0.8, max_peak)

quiet = np.array([[0.2, -0.3, 0.1], [0.1, -0.2, 0.2]], dtype=np.float32)
check("limit_peak leaves quiet audio untouched", np.allclose(pipeline.limit_peak(quiet, -1.0), quiet))

# 9. Round-2: dialogue.join() applies smooth cosine fade-in/fade-out edges and natural gaps
seg_a = np.full(int(0.5 * RATE), 0.6, dtype=np.float32)
seg_b = np.full(int(0.5 * RATE), 0.6, dtype=np.float32)
joined, _, jturns = dialogue.join([(False, "He said:", seg_a, [("He", 0.0, 0.2), ("said:", 0.2, 0.5)]),
                                   (True, "“Wait.”", seg_b, [("Wait.", 0.0, 0.5)])])
gap_before_quote = round(jturns[1][1] - jturns[0][2], 2)
seg_b_start = int(round(jturns[1][1] * RATE))
check(
    "dialogue.join applies cosine fade-in/out (zero clicks) and 0.22s gap before quote",
    abs(float(joined[0])) < 1e-4 and abs(float(joined[-1])) < 1e-4 and abs(float(joined[seg_b_start])) < 1e-4 and gap_before_quote == 0.22,
    (float(joined[0]), float(joined[seg_b_start]), float(joined[-1]), gap_before_quote),
)

# 10. Round-2: dialogue.higher() Lanczos-4 resampling beats linear interp on a sine wave
f_in = 1200.0
pitch = 1.18
t_src = np.arange(RATE // 2, dtype=np.float32) / RATE
sine_src = np.sin(2.0 * np.pi * f_in * t_src).astype(np.float32)
lanczos_out, _ = dialogue.higher(sine_src, [], pitch)
out_n = len(lanczos_out)
linear_out = np.interp(np.linspace(0, len(sine_src) - 1, out_n), np.arange(len(sine_src)), sine_src).astype(np.float32)
t_ref = np.linspace(0, (len(sine_src) - 1) / RATE, out_n, dtype=np.float32)
ref = np.sin(2.0 * np.pi * f_in * t_ref).astype(np.float32)
# Compare RMS error on the interior (skipping filter edge transients).
sl = slice(40, out_n - 40)
err_lanczos = float(np.sqrt(np.mean((lanczos_out[sl] - ref[sl]) ** 2)))
err_linear = float(np.sqrt(np.mean((linear_out[sl] - ref[sl]) ** 2)))
check(
    "dialogue.higher bandlimited cubic resampling has lower error than linear np.interp",
    err_lanczos < err_linear,
    (round(err_lanczos, 6), round(err_linear, 6)),
)

# 11. Round-2: English fallback ordering prefers Kokoro & Edge Neural before story:*
en_cands = voice.candidates("gemini:Achird", "en")
non_gemini = [v for v in en_cands if voice.maker(v) != "gemini"]
story_idx = next((i for i, v in enumerate(non_gemini) if voice.maker(v) == "story"), 99)
kokoro_idx = next((i for i, v in enumerate(non_gemini) if voice.maker(v) == "kokoro"), 99)
edge_idx = next((i for i, v in enumerate(non_gemini) if voice.maker(v) == "edge"), 99)
check(
    "English fallback prefers Kokoro and Edge Neural before story:*",
    kokoro_idx < story_idx and edge_idx < story_idx and "story:5" in [v[0] for v in voice.catalog("en")],
    (en_cands, kokoro_idx, edge_idx, story_idx),
)

# 12. Round-2: _mood() speed clamping stays cleanly in [0.90, 1.08]
mood_vals = [voice._mood(m) for m in ("", "whisper sad slow gentle", "quick urgent excited laugh", "dramatic")]
check(
    "_mood speed multipliers stay clamped within 0.90..1.08",
    all(0.90 <= v <= 1.08 for v in mood_vals),
    mood_vals,
)

# 13. Round-2: master_filter includes highpass rumble cut and oversampled true-peak limiter
mf = pipeline.master_filter(-1.0)
check(
    "pipeline.master_filter has highpass=f=70 and oversampled alimiter",
    "highpass=f=70" in mf and "aresample=192000" in mf and "alimiter=" in mf,
    mf,
)

voice.clear_cooldowns()
sys.exit(1 if wrong else 0)
