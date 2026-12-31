"""Regression tests for Reel Studio Film Intelligence Remediation (P0-P3)."""
from __future__ import annotations

import json
import logging
import sys
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studio import (
    continuity,
    dialogue,
    director,
    drama,
    metadata as meta_mod,
    pipeline,
    plan as plans,
    stage,
    stage_guide,
    stories,
    thumbnail as thumb_mod,
    timing as timing_mod,
    voice,
)
from studio.common import RATE

CAST = {
    "raju": {"type": "boy", "colour": "blue"},
    "amma": {"type": "woman", "colour": "red"},
    "ram": {"type": "man", "colour": "green"},
}

passed = 0


def check(name, cond, detail=""):
    global passed
    if not cond:
        raise AssertionError(f"FAIL: {name}" + (f" ({detail})" if detail else ""))
    passed += 1
    print(f"  PASS: {name}")


def test_action_contract_and_validation():
    print("[1] Action contract & exact validation")
    # Initial people allow hold, sit, stand.
    for act, extra in (("hold", {"holds": "cup"}), ("sit", {}), ("stand", {})):
        cleaned, faults = stage.form({
            "place": "living",
            "people": [{"who": "raju", "action": act, **extra}],
        }, CAST)
        check(f"initial action {act!r} accepted", not faults and cleaned["people"][0].get("action") == act, f"faults={faults}")

    # Initial people reject transition actions.
    for act in stage.TRANSITION_ACTIONS:
        cleaned, faults = stage.form({
            "place": "living",
            "people": [{"who": "raju", "action": act, "holds": "cup" if act != "open" and act != "close" else "box"}],
            "things": [{"what": "box", "at": "front"}] if act in ("open", "close") else [],
        }, CAST)
        check(f"initial transition action {act!r} rejected", any("requires a \"then\"" in f for f in faults), f"faults={faults}")
        check(f"route_info excludes rejected initial {act!r}", stage.route_info(cleaned)["mode"] != "object_anim")

    # Unrelated prop ('book') does NOT satisfy pick_up of 'cup'.
    _, faults = stage.form({
        "place": "living",
        "people": [{"who": "raju"}],
        "things": [{"what": "book", "at": "table"}],
        "then": {"on": "cup", "people": [{"who": "raju", "action": "pick_up", "target": "cup"}]},
    }, CAST)
    check("unrelated prop rejected for pick_up", any("cup" in f and "not in the scene" in f for f in faults), f"faults={faults}")

    # Nonexistent prop fails validation.
    _, faults = stage.form({
        "place": "living",
        "people": [{"who": "raju"}],
        "then": {"on": "now", "people": [{"who": "raju", "action": "pick_up", "target": "unicorn"}]},
    }, CAST)
    check("nonexistent prop rejected", any("unicorn" in f for f in faults), f"faults={faults}")

    # Invalid receiver for pass (nonexistent or self).
    _, faults = stage.form({
        "place": "living",
        "people": [{"who": "raju", "holds": "cup"}, {"who": "amma"}],
        "then": {"on": "take", "people": [{"who": "raju", "action": "pass", "target": "cup", "to": "ghost"}]},
    }, CAST)
    check("invalid pass receiver rejected", any("ghost" in f for f in faults), f"faults={faults}")

    _, faults = stage.form({
        "place": "living",
        "people": [{"who": "raju", "holds": "cup"}, {"who": "amma"}],
        "then": {"on": "take", "people": [{"who": "raju", "action": "pass", "target": "cup", "to": "raju"}]},
    }, CAST)
    check("self pass receiver rejected", any("another player" in f for f in faults), f"faults={faults}")

    # Non-openable prop rejected for open/close.
    _, faults = stage.form({
        "place": "living",
        "people": [{"who": "raju", "holds": "cup"}],
        "then": {"on": "open", "people": [{"who": "raju", "action": "open", "target": "cup"}]},
    }, CAST)
    check("non-openable prop rejected", any("not supported" in f for f in faults), f"faults={faults}")

    # Valid transition action passes and routes to object_anim.
    cleaned, faults = stage.form({
        "place": "living",
        "people": [{"who": "raju", "holds": "cup"}, {"who": "amma"}],
        "then": {"on": "take", "people": [{"who": "raju", "action": "pass", "target": "cup", "to": "amma"}]},
    }, CAST)
    check("valid pass accepted", not faults, f"faults={faults}")
    check("valid pass routes to object_anim", stage.route_info(cleaned)["mode"] == "object_anim")


def test_timing_reconciliation_affects_timeline():
    print("[2] Audio-aware timing reconciliation affects _timeline()")
    scenes = [
        {"say": "One short line here.", "pause": 0.9, "title": "T", "camera": "auto", "motion": "", "search": "", "sound": "", "roman": "", "strong": "", "effect": "", "visuals": "photo", "media": None, "stage": None, "speaker": "", "acting": "", "recording": None},
        {"say": "Middle line with pause.", "pause": 1.1, "title": "", "camera": "auto", "motion": "", "search": "", "sound": "", "roman": "", "strong": "", "effect": "", "visuals": "photo", "media": None, "stage": None, "speaker": "", "acting": "", "recording": None},
        {"say": "Final line lands softly.", "pause": 0.8, "title": "", "camera": "auto", "motion": "", "search": "", "sound": "", "roman": "", "strong": "", "effect": "", "visuals": "photo", "media": None, "stage": None, "speaker": "", "acting": "", "recording": None},
    ]
    # Deterministic audio arrays: 3.0s each = 9.0s speech.
    speech = {
        i: (np.zeros(int(3.0 * RATE), dtype=np.float32), [("word", 0.0, 1.0)], [("", 0.0, 3.0)])
        for i in range(3)
    }
    plan = {"scenes": [dict(s) for s in scenes], "tempo": "natural", "look": "warm", "end": {}, "narrator": ""}
    beat = 0.5
    _, pre_total = pipeline._timeline(plan, speech, None, beat)
    rec = timing_mod.reconcile_timing(plan["scenes"], [3.0, 3.0, 3.0], target_seconds=10.5, tempo="natural")
    check("reconcile_timing trims over-target pauses/rests/hold/transition", len(rec["adjustments"]) > 0, str(rec))
    check("original_total excludes overlapping transitions", rec["original_total_seconds"] > 9.0 + 0.9 + 1.1 + 0.8 and rec["transition_seconds"] >= 0.0)
    reconciled_scenes = timing_mod.apply_reconciliation(plan["scenes"], rec)
    check("apply_reconciliation applies rest", "rest" in reconciled_scenes[0])
    check("apply_reconciliation applies end_hold on last scene", "end_hold" in reconciled_scenes[-1])
    check("apply_reconciliation applies transition", "transition" in reconciled_scenes[0])
    plan["scenes"] = reconciled_scenes
    tl_after, post_total = pipeline._timeline(plan, speech, None, beat)
    check("reconciled _timeline() is shorter than pre-reconciliation", post_total < pre_total, f"{post_total} vs {pre_total}")
    check("_melt(plan, timeline) honors reconciled transition", abs(pipeline._melt(plan, tl_after) - rec["transition_seconds"]) < 1e-6)


def test_fit_length_protects_beats():
    print("[3] director._fit_length() protects essential beats")
    answer = {
        "title": "Test",
        "players": {"raju": {"type": "boy"}},
        "scenes": [
            {"say": "First hook line with many words to trigger length trimming check.", "beat": "hook", "pause": 0.4},
            {"say": "Second required scene with many words to trigger length trimming check.", "required": True, "pause": 0.4},
            {"say": "Third plot beat scene with many words to trigger length trimming check.", "plot_beat": True, "pause": 0.4},
            {"say": "Fourth turn scene with many words to trigger length trimming check.", "beat": "turn", "pause": 0.4},
            {"say": "Fifth ending line with many words to trigger length trimming check.", "beat": "last", "pause": 0.4},
        ],
    }
    ctx = {"auto": False, "world": "3d", "seconds": 12, "tempo": "natural", "language": "en", "granted": []}
    with mock.patch("studio.director.brains.ask") as mock_ask:
        out = director._fit_length(answer, ctx)
    check("all 5 protected scenes preserved", len(out["scenes"]) == 5)
    check("no LLM cut request sent when all scenes are protected", mock_ask.call_count == 0)
    check("conflict note recorded", any("protected story beat" in n for n in ctx["granted"]))


def test_continuity_resets_around_film():
    print("[4] continuity.check_continuity() resets across film scenes")
    plan = {
        "title": "Axis Reset",
        "scenes": [
            {"say": "Hello.", "stage": {"place": "living", "time": "day", "people": [{"who": "raju", "at": "left"}, {"who": "amma", "at": "right"}]}},
            {"say": "Flashback.", "stage": {"film": "calendar"}},
            {"say": "Later.", "stage": {"place": "living", "time": "day", "people": [{"who": "raju", "at": "right"}, {"who": "amma", "at": "left"}]}},
        ],
    }
    issues = continuity.check_continuity(plan)
    check("no false 180-degree flip after film scene", not any("180-degree" in i for i in issues), f"issues={issues}")


def test_voice_provider_performance_and_identity():
    print("[5] Voice provider performance mapping & persistent identity")
    with tempfile.TemporaryDirectory() as tmp:
        cache = Path(tmp)
        dummy_wav = np.zeros(int(1.2 * RATE), dtype=np.float32)
        calls = []

        def fake_sarvam(text, name, language, pace, cancelled):
            calls.append(("sarvam", pace, text))
            return b"FAKE"

        with mock.patch("studio.voice.cloud.sarvam_speech", side_effect=fake_sarvam), \
             mock.patch("studio.voice._decode", return_value=dummy_wav), \
             mock.patch("studio.voice.split", return_value=[dummy_wav]):
            voice._together(["I am scared."], "sarvam:anushka", "en", "", cache, ["urgent panic fast"], "natural", lambda: False)
            voice._together(["I am scared."], "sarvam:anushka", "en", "", cache, ["slow tired whisper"], "natural", lambda: False)

        check("sarvam received two distinct calls for different acting", len(calls) == 2, f"calls={calls}")
        check("sarvam urgent pace > slow pace", calls[0][1] > calls[1][1], f"paces={[c[1] for c in calls]}")

    # Persistent character identity.
    id1 = dialogue.character_identity("raju", CAST["raju"], "gemini:Achird", 1.0)
    id2 = dialogue.character_identity("raju", CAST["raju"], "gemini:Achird", 1.0)
    check("character_identity stable across scenes", id1 == id2 and id1.get("voice") == "gemini:Achird" and id1.get("provider") == "gemini", str(id1))


def test_thumbnail_aspect_ratio():
    print("[6] Thumbnail preserves aspect ratio (no stretching)")
    cases = [
        ((720, 1280, 3), 1080, 1920),  # 9:16 -> 9:16
        ((1280, 720, 3), 1920, 1080),  # 16:9 -> 16:9
        ((1080, 1080, 3), 1080, 1080), # 1:1 -> 1:1
        ((720, 1280, 3), 1920, 1080),  # portrait -> landscape
        ((1280, 720, 3), 1080, 1920),  # landscape -> portrait
    ]
    for shape, tw, th in cases:
        img = np.full(shape, 120, dtype=np.uint8)
        out = thumb_mod._fit_cover_preserving_aspect(img, tw, th)
        check(f"fit {shape[1]}x{shape[0]} -> {tw}x{th}", out.shape == (th, tw, 3), f"got {out.shape}")


def test_metadata_enhancer_filtering_and_logging():
    print("[7] Metadata enhancer spam filtering & error logging")
    plan = {"title": "The Chai Wallah", "language": "en", "idea": {"text": "A warm tea stall story", "genre": ["drama"]}, "scenes": [{"say": "He poured hot tea."}]}

    # Spam/trending/duplicate tags must be stripped.
    m = meta_mod.build_metadata(
        plan,
        enhancer=lambda draft, p: {
            "title": "The Chai Wallah",
            "hashtags": ["#viral", "#trendingnow", "#tea", "#tea", "shortfilm", "#fyp"],
            "keywords": ["trending", "chai", "chai", "x" * 60, "warm story"],
        },
    )
    check("enhancer spam hashtags stripped", not ({"viral", "trendingnow", "fyp"} & set(m["hashtags"])), str(m["hashtags"]))
    check("enhancer duplicate hashtags removed", m["hashtags"].count("tea") == 1, str(m["hashtags"]))
    check("enhancer spam/long keywords stripped", "trending" not in m["keywords"] and all(len(k) <= 40 for k in m["keywords"]), str(m["keywords"]))

    # Exception falls back cleanly and logs a warning.
    with mock.patch.object(meta_mod.logger, "warning") as warn_mock:
        m2 = meta_mod.build_metadata(plan, enhancer=lambda d, p: (_ for _ in ()).throw(RuntimeError("boom")))
    check("enhancer exception keeps deterministic metadata", m2["title"] == "The Chai Wallah")
    check("enhancer exception logs warning", warn_mock.call_count == 1)


def test_multilingual_regressions():
    print("[8] Multilingual regression coverage (en, te, hi, ta)")
    samples = {
        "en": ("Dr. Rao saved 50% of the tea.", "Today we will learn about rain."),
        "te": ("రాజు chairమీద కూర్చున్నాడు.", "నమస్తే ఈరోజు మనం చూద్దాం."),
        "hi": ("राजू chairपर बैठा है।", "नमस्ते आज हम देखेंगे।"),
        "ta": ("ராஜு chairமேல் உட்கார்ந்தான்.", "வணக்கம் இன்னைக்கு நாம பார்க்கலாம்."),
    }
    for lang, (code_sw, opener) in samples.items():
        prepared = voice.prepare_spoken_text(code_sw, lang)
        if lang == "en":
            check("en prepare_spoken_text expands Dr. and %", "Doctor Rao" in prepared and "50 percent" in prepared, prepared)
        else:
            check(f"{lang} prepare_spoken_text splits script boundary", "chair " in prepared, prepared)
        check(f"{lang} weak opener caught by FLAT or generic_hook", bool(director.FLAT.search(opener) or stories.generic_hook(opener, lang)), opener)
        if lang != "en":
            issues = drama.dialogue_context_issues({"say": code_sw}, speaker="raju", cast=CAST, language=lang)
            check(f"{lang} dialogue_context_issues does not reject native script", not issues, f"issues={issues}")


def test_legacy_plans_backward_compatibility():
    print("[9] Legacy plans backward compatibility (examples/ & my-stories/)")
    files = sorted((ROOT / "examples").glob("*.json")) + sorted((ROOT / "my-stories").glob("*.json"))
    check("found legacy plan files", len(files) >= 5, f"count={len(files)}")
    ok = 0
    for f in files:
        raw = json.loads(f.read_text(encoding="utf-8"))
        try:
            checked = plans.check(raw, f.parent)
            if checked.get("scenes"):
                ok += 1
        except Exception as exc:
            raise AssertionError(f"FAIL legacy plan {f.name}: {exc}") from exc
    check(f"all {ok}/{len(files)} legacy plans validate via plan.check()", ok == len(files))


def test_pr6_invariants():
    print("[10] PR #6 optimization invariants")
    scene_src = (ROOT / "studio" / "blender" / "scene.py").read_text(encoding="utf-8")
    check("_shoot_with_depth present", "def _shoot_with_depth(" in scene_src)
    check("expose(limit=2) preserved", "again.expose(folder, limit=2)" in scene_src)
    check("RATE == 12 preserved", "RATE = 12" in scene_src)
    check("tilt uses 9 steps", "range(1, 10)" in scene_src)
    check("breathe uses 5 steps", "range(1, 6)" in scene_src)
    check("stage.shot accepts route", "def shot(folder, scene, size, camera, route=None):" in (ROOT / "studio" / "stage.py").read_text(encoding="utf-8"))


def main():
    test_action_contract_and_validation()
    test_timing_reconciliation_affects_timeline()
    test_fit_length_protects_beats()
    test_continuity_resets_around_film()
    test_voice_provider_performance_and_identity()
    test_thumbnail_aspect_ratio()
    test_metadata_enhancer_filtering_and_logging()
    test_multilingual_regressions()
    test_legacy_plans_backward_compatibility()
    test_pr6_invariants()
    print(f"\nALL {passed} REMEDIATION TESTS PASSED.")


if __name__ == "__main__":
    main()
