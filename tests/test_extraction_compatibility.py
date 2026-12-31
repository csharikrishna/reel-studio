"""Regression & compatibility tests for the Phase 2-6 architecture extractions.

Verifies that extracting `mastering.py`, `voice_acting.py`, `voice_align.py`,
`director_checks.py`, and `blender/interactions.py` preserves:
- Exact baseline symbol parity (reviewed lists from base commit `6920744`)
- Baseline `director.FAREWELL` regex behavior in `director.FAREWELL` and `director.problems()`
- Mock/injection seams on `studio.pipeline`, `studio.voice`, and `studio.director`
- `timing._is_protected_scene is timing.is_protected_scene` and all protected categories
- `stories.explains()` delegation to `factual_prompt()` across EN/HI/TE/TA
- `stage_guide.faults()` reusing normalized `stage.form()` output without raw invalid leakage

Run:
    runtime\\env\\Scripts\\python.exe tests\\test_extraction_compatibility.py
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import numpy as np
    from studio import director, pipeline, stage, stage_guide, stories, timing, voice
    _HAS_ENV_DEPS = True
except ImportError:
    np = None  # type: ignore[assignment]
    director = pipeline = stage = stage_guide = stories = timing = voice = None  # type: ignore[assignment]
    _HAS_ENV_DEPS = False

# Reviewed top-level symbol contracts from `git show 6920744:<file>`.
BASELINE_PIPELINE_SYMS = (
    "END_CARD", "GOES_ON", "LONG_SHOT", "PEAK_CEILING_DB", "Progress",
    "SHORTEST", "SILENT_SCENE", "_accent", "_camera", "_card_box", "_clips",
    "_cloud_clips", "_created", "_draw", "_extended", "_logo",
    "_measure_true_peak", "_melt", "_minutes", "_open", "_picture", "_read_time",
    "_scene_picture", "_sharp", "_shots", "_sound", "_span", "_speech",
    "_timeline", "_wide", "_word", "check_duration", "clamp_video_peak",
    "limit_peak", "logger", "make", "master_filter", "storyboard",
)

BASELINE_DIRECTOR_SYMS = (
    "BANNED", "CHANGE", "EXAMPLE", "FAREWELL", "FLAT", "LONGEST", "MOST",
    "PACE", "REVIEW", "SHAPE", "SHORTEN", "SHOTS", "STAGE", "SYSTEM", "WATCH",
    "_ALT_CLOTHES", "_ALT_COLOURS", "_LIT_SOURCES", "_NOT_PLAYER_HEAD",
    "_TYPE_ALIASES", "_add_dialogue", "_brief", "_calm", "_caption_parts",
    "_claims", "_cut", "_dedupe_held_things", "_digits", "_diversify_cast",
    "_estimate_seconds", "_fact_findings", "_fit_length", "_fix_dark_closeup",
    "_for_stage", "_merge", "_new_numbers", "_numbers", "_pause", "_pick",
    "_plan", "_present_in_scene", "_remarks", "_repair", "_settle_length",
    "_speaker", "_still", "_subject", "_teller", "_tidy", "_wishes", "accept",
    "change", "direct", "is_business", "pace_of", "polish", "prepare",
    "problems", "review", "scene_count", "silent", "small", "study_video",
    "system_for",
)

BASELINE_VOICE_SYMS = (
    "GEMINI", "KOKORO_LANGUAGE", "MAKER", "SARVAM", "SARVAM_FIRST", "SIMPLE",
    "_ABBR_EN", "_DAILY_COOLDOWN", "_DAILY_QUOTA", "_EMOTION_PATTERNS",
    "_EMOTION_PROFILES", "_INDIC_RANGE", "_LANG_TAG", "_MODEL_NAME",
    "_RETRY_HMS", "_RPM_COOLDOWN", "_RPM_QUOTA", "_SCRIPT_JOIN_LR",
    "_SCRIPT_JOIN_RL", "_at", "_breathe", "_clean", "_cooldown_lock",
    "_cooldowns", "_decode", "_edge", "_ended", "_ends", "_envelope",
    "_kokoro", "_length", "_mood", "_offline", "_pauses", "_phonemes",
    "_place", "_plain", "_reader", "_record_quota_cooldown", "_request",
    "_resample", "_retry_delay", "_short", "_spread", "_stored", "_story",
    "_together", "_tokens", "_trim", "candidates", "catalog",
    "clear_cooldowns", "cooldown_remaining", "is_daily_quota_error",
    "is_rpm_quota_error", "logger", "maker", "map_performance",
    "mark_cooldown", "match_words", "performance_for", "prepare_spoken_text",
    "provider_status", "record", "recording", "sounds", "speak", "split",
    "time_words",
)

BASELINE_SCENE_METHODS = (
    "__init__", "_act", "_actor_span", "_anchor_world",
    "_assert_ownership_invariant", "_camera", "_change", "_collect_prop_states",
    "_corners", "_face_each_other", "_finalize_interaction",
    "_find_openable_props", "_focus", "_interaction_specs", "_later", "_put",
    "_read", "_render_setup", "_row", "_shoot", "_shoot_with_depth",
    "_small_stage", "_step_interaction", "_walk", "_width", "area", "depth",
    "expose", "film", "flames", "ownership", "patch", "spot", "still",
    "visibility",
)

BASELINE_FAREWELL_PATTERN = (
    r"\b(the moral|because in the end|never forget|follow (me|us|for)|"
    r"subscribe|like and|share this|thanks for|what do you think|comment below)\b"
)


class SymbolParityTests(unittest.TestCase):
    @unittest.skipUnless(_HAS_ENV_DEPS, "app env deps (numpy/cv2) not installed in this Python")
    def test_pipeline_symbol_parity(self):
        missing = [name for name in BASELINE_PIPELINE_SYMS if not hasattr(pipeline, name)]
        self.assertEqual(missing, [], f"Missing pipeline symbols: {missing}")

    @unittest.skipUnless(_HAS_ENV_DEPS, "app env deps (numpy/cv2) not installed in this Python")
    def test_director_symbol_parity(self):
        missing = [name for name in BASELINE_DIRECTOR_SYMS if not hasattr(director, name)]
        self.assertEqual(missing, [], f"Missing director symbols: {missing}")
        self.assertTrue(hasattr(director, "brains") and callable(director.brains.ask))

    @unittest.skipUnless(_HAS_ENV_DEPS, "app env deps (numpy/cv2) not installed in this Python")
    def test_voice_symbol_parity(self):
        missing = [name for name in BASELINE_VOICE_SYMS if not hasattr(voice, name)]
        self.assertEqual(missing, [], f"Missing voice symbols: {missing}")

    def test_scene_method_parity_if_bpy_available(self):
        try:
            import bpy  # noqa: F401
        except ImportError:
            self.skipTest("bpy not installed in this Python; run with Blender's Python for Scene parity")
        from studio.blender.scene import Scene

        missing = [name for name in BASELINE_SCENE_METHODS if not hasattr(Scene, name)]
        self.assertEqual(missing, [], f"Missing Scene methods: {missing}")


@unittest.skipUnless(_HAS_ENV_DEPS, "app env deps (numpy/cv2) not installed in this Python")
class FarewellRegressionTests(unittest.TestCase):
    def test_farewell_matches_baseline_pattern_and_flags(self):
        self.assertEqual(director.FAREWELL.pattern, BASELINE_FAREWELL_PATTERN)
        self.assertTrue(director.FAREWELL.flags & re.I)

    def test_farewell_phrases_boundaries_punctuation_and_mixed_case(self):
        should_match = [
            "the moral is clear",               # start of string
            "so remember the moral",            # end of string
            "and the moral is clear",           # inside string
            "Never forget.",                    # start + trailing punctuation
            "Please, subscribe!",               # leading/trailing punctuation
            "Wait—what do you think?",          # em-dash + question mark
            "well because in the end we learned",
            "go follow me now",
            "please follow us here",
            "just follow for more",
            "remember to like and share",
            "please share this with friends",
            "hey thanks for listening",
            "drop a comment below",
            "SO NEVER FORGET THAT",             # mixed/upper case
        ]
        for text in should_match:
            self.assertIsNotNone(director.FAREWELL.search(text), f"Expected match: {text!r}")

        should_not_match = [
            "He walked home in the rain.",
            "She kept the cup beside the lamp.",
            "The story ends where it began.",
            "She liked another cup of tea.",
            "They followed me home quietly.",
            "He was grateful for the warm stone.",
        ]
        for text in should_not_match:
            self.assertIsNone(director.FAREWELL.search(text), f"Unexpected match: {text!r}")

    def test_director_problems_flags_farewell_only_for_non_business(self):
        base_answer = {
            "title": "A Quiet Cup",
            "voice_style": "warm and gentle",
            "genre": ["emotional"],
            "scenes": [
                {"say": "He never paid for his tea.", "stage": {"place": "shop", "shot": "close"}},
                {"say": "Every morning he left a stone.", "stage": {"place": "shop", "shot": "medium"}},
                {"say": "I kept them in a jar.", "stage": {"place": "shop", "shot": "wide"}},
                {"say": "One day the jar was full.", "stage": {"place": "shop", "shot": "medium"}},
                {"say": "He smiled and pointed outside.", "stage": {"place": "street", "shot": "wide"}},
                {"say": "Never forget kindness.", "stage": {"place": "shop", "shot": "medium"}},
            ],
        }
        ctx = {
            "idea": "a tea seller and a stone",
            "language": "en",
            "mix": "none",
            "world": "3d",
            "count": 6,
            "tempo": "natural",
            "genres": ["emotional"],
            "seconds": 30,
            "business": False,
            "pack": None,
            "use": "as_is",
            "photos": 0,
            "facts": "",
        }
        found = director.problems(base_answer, ctx)
        self.assertTrue(any("moral" in f.lower() or "summary" in f.lower() for f in found), found)

        biz_ctx = dict(ctx, idea="my tea shop", genres=["business"], business=True, pack="restaurant")
        biz_found = director.problems(base_answer, biz_ctx)
        self.assertFalse(any("moral" in f.lower() or "summary" in f.lower() for f in biz_found), biz_found)


@unittest.skipUnless(_HAS_ENV_DEPS, "app env deps (numpy/cv2) not installed in this Python")
class MockSeamTests(unittest.TestCase):
    def test_pipeline_clamp_video_peak_forwards_patched_helpers(self):
        fake = Path("dummy_compat.mp4")
        with mock.patch.object(pipeline, "_measure_true_peak", side_effect=[0.2, -1.6]) as m_peak, \
             mock.patch.object(pipeline, "run_ffmpeg") as m_ff, \
             mock.patch.object(Path, "replace") as m_rep, \
             mock.patch.object(Path, "unlink"):
            notes = []
            res = pipeline.clamp_video_peak(fake, -1.0, notes)
        self.assertEqual(res, -1.6)
        self.assertEqual(m_peak.call_count, 2)
        self.assertTrue(m_ff.called)
        self.assertTrue(m_rep.called)
        self.assertTrue(notes and "0.2 dBTP" in notes[0] and "-1.6 dBTP" in notes[0])

    def test_voice_patch_points_callable_and_respected(self):
        # voice.split is patchable
        with mock.patch.object(voice, "split", return_value=[("hi", np.zeros(100, np.float32))]) as m_split:
            out = voice.split(np.zeros(100, np.float32), ["hi"])
        self.assertTrue(m_split.called)
        self.assertEqual(len(out), 1)

        # voice.map_performance is patchable and callable
        mapped = voice.map_performance(
            {"emotion": "warm", "pace": 1.0, "pitch": 0.0, "energy": 0.5, "pause_after": 0.2},
            "sarvam",
        )
        self.assertIsInstance(mapped, dict)
        with mock.patch.object(voice, "map_performance", return_value={"mocked": True}) as m_map:
            self.assertEqual(voice.map_performance({}, "sarvam"), {"mocked": True})
        self.assertTrue(m_map.called)

        # voice.time_words routes through voice._phonemes when patched
        silence = np.zeros(24000, np.float32)
        with mock.patch.object(voice, "_phonemes", return_value=[("hello", "a"), ("world", "b")]) as m_ph:
            timings = voice.time_words("hello world", silence)
        self.assertTrue(m_ph.called, "voice.time_words must honor patched voice._phonemes")
        self.assertEqual(len(timings), 2)


@unittest.skipUnless(_HAS_ENV_DEPS, "app env deps (numpy/cv2) not installed in this Python")
class TimingProtectionTests(unittest.TestCase):
    def test_protected_scene_alias_and_categories(self):
        self.assertIs(timing._is_protected_scene, timing.is_protected_scene)
        total = 10
        # Boundary scenes
        self.assertTrue(timing.is_protected_scene(0, total, {"say": "x"}))
        self.assertTrue(timing.is_protected_scene(8, total, {"say": "x"}))
        self.assertTrue(timing.is_protected_scene(9, total, {"say": "x"}))
        # Flags
        self.assertTrue(timing.is_protected_scene(4, total, {"required": True}))
        self.assertTrue(timing.is_protected_scene(4, total, {"plot_beat": True}))
        # Protected beats
        for beat in ("hook", "turn", "climax", "answer", "last", "payoff"):
            self.assertTrue(timing.is_protected_scene(4, total, {"beat": beat}), beat)
        # Protected effects
        for eff in ("hit", "silence", "riser", "punch"):
            self.assertTrue(timing.is_protected_scene(4, total, {"effect": eff}), eff)
        # Ordinary middle scene
        self.assertFalse(timing.is_protected_scene(4, total, {"say": "Ordinary middle line.", "beat": "setup"}))


@unittest.skipUnless(_HAS_ENV_DEPS, "app env deps (numpy/cv2) not installed in this Python")
class StoriesExplainsTests(unittest.TestCase):
    def test_explains_matches_factual_prompt_across_languages(self):
        cases = [
            # EN/HI/TE/TA explainer asks
            ({"idea": "explain why the sky is blue", "genres": []}, True),
            ({"idea": "आसमान नीला क्यों है", "genres": []}, True),
            ({"idea": "ఆకాశం నీలంగా ఎందుకు ఉంటుంది", "genres": []}, True),
            ({"idea": "வானம் ஏன் நீலமாக உள்ளது விவரி", "genres": []}, True),
            # Explicit factual genre
            ({"idea": "a quiet morning", "genres": ["science"]}, True),
            # Non-factual drama prompts
            ({"idea": "a tea seller and a customer who never pays", "genres": ["emotional"]}, False),
            ({"idea": "ఒక టీ అమ్మేవాడి కథ", "genres": ["emotional"]}, False),
            ({"idea": "एक चाय वाले की कहानी", "genres": ["funny"]}, False),
            ({"idea": "ஒரு டீக்கடைக்காரரின் கதை", "genres": ["emotional"]}, False),
        ]
        for ctx, expected in cases:
            self.assertEqual(stories.explains(ctx), expected, f"stories.explains mismatch for {ctx}")
            self.assertEqual(
                stories.explains(ctx),
                stories.factual_prompt(ctx.get("idea") or "", ctx.get("genres") or []),
                f"explains() diverged from factual_prompt() for {ctx}",
            )


@unittest.skipUnless(_HAS_ENV_DEPS, "app env deps (numpy/cv2) not installed in this Python")
class StageGuideNormalizationTests(unittest.TestCase):
    def test_faults_reuses_normalized_form_over_raw_stage(self):
        cast = {"raju": {"type": "boy", "colour": "blue"}}
        # Put an invalid non-existent prop/state and unsupported action on a raw stage.
        raw_stage = {
            "place": "living",
            "shot": "medium",
            "people": [{"who": "raju", "at": "centre", "action": "backflip", "holds": "cup"}],
            "things": [{"what": "cup", "at": "left", "state": "open"}],
        }
        normalized_form, _ = stage.form(raw_stage, cast, "Scene 1")
        answer = {
            "title": "Test",
            "players": cast,
            "scenes": [
                {"say": "He stands in the room.", "stage": raw_stage},
            ],
        }
        # Capture the exact form passed to stage_guide.semantic_issues.
        seen_forms = []
        real_semantic = stage_guide.semantic_issues

        def spy_semantic(scene, form, cast_arg, number=1):
            seen_forms.append(form)
            return real_semantic(scene, form, cast_arg, number=number)

        with mock.patch.object(stage_guide, "semantic_issues", side_effect=spy_semantic):
            stage_guide.faults(answer)

        self.assertEqual(len(seen_forms), 1)
        self.assertEqual(seen_forms[0], normalized_form)
        # Verify raw invalid state/action didn't leak into the normalized form passed down.
        for p in seen_forms[0].get("people") or []:
            self.assertNotEqual(p.get("action"), "backflip")


if __name__ == "__main__":
    unittest.main(verbosity=2)
