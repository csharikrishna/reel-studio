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

    # Non-owner drop/put_down/pass rejected even when `holds` is redundantly set in `then.people`.
    for act in ("drop", "put_down", "pass"):
        extra = {"to": "raju"} if act == "pass" else {}
        _, faults = stage.form({
            "place": "living",
            "people": [{"who": "raju", "holds": "cup"}, {"who": "amma"}],
            "then": {"on": "now", "people": [{"who": "amma", "action": act, "holds": "cup", "target": "cup", **extra}]},
        }, CAST)
        check(f"non-owner {act} with holds bypass rejected", any("cannot" in f or "own" in f or "hold" in f for f in faults), f"faults={faults}")

    # Non-human actor (robot) rejected for pick_up and pass receiver in stage.form().
    robot_cast = {**CAST, "bot": {"type": "robot", "colour": "teal"}}
    _, faults_bot_pick = stage.form({
        "place": "living",
        "people": [{"who": "bot"}],
        "things": [{"what": "cup", "at": "table"}],
        "then": {"on": "now", "people": [{"who": "bot", "action": "pick_up", "target": "cup"}]},
    }, robot_cast)
    check("non-human pick_up rejected in stage.form", any("non-human" in f.lower() for f in faults_bot_pick), f"faults={faults_bot_pick}")
    _, faults_bot_pass = stage.form({
        "place": "living",
        "people": [{"who": "raju", "holds": "cup"}, {"who": "bot"}],
        "then": {"on": "now", "people": [{"who": "raju", "action": "pass", "target": "cup", "to": "bot"}]},
    }, robot_cast)
    check("pass to non-human receiver rejected in stage.form", any("non-human" in f.lower() for f in faults_bot_pass), f"faults={faults_bot_pass}")
    _, faults_bot_inferred = stage.form({
        "place": "living",
        "people": [{"who": "raju", "holds": "cup"}, {"who": "bot"}],
        "then": {"on": "now", "people": [{"who": "raju", "action": "pass", "target": "cup"}]},
    }, robot_cast)
    check("pass auto-inference rejects a non-human receiver", any("non-human" in f.lower() for f in faults_bot_inferred), f"faults={faults_bot_inferred}")

    # Conflicting two actions on the same prop in one `then` block rejected.
    _, faults = stage.form({
        "place": "living",
        "people": [{"who": "raju", "holds": "cup"}, {"who": "amma"}],
        "then": {"on": "now", "people": [
            {"who": "raju", "action": "drop", "target": "cup"},
            {"who": "raju", "action": "pass", "target": "cup", "to": "amma"},
        ]},
    }, CAST)
    check("conflicting actions on same prop rejected in stage.form", any("conflicting" in f.lower() for f in faults), f"faults={faults}")


def test_timing_reconciliation_affects_timeline():
    print("[2] Audio-aware timing reconciliation matches _timeline() EXACTLY")
    def mk_scene(say, pause=0.0, title="", effect=""):
        return {"say": say, "pause": pause, "title": title, "camera": "auto", "motion": "", "search": "", "sound": "", "roman": "", "strong": "", "effect": effect, "visuals": "photo", "media": None, "stage": None, "speaker": "", "acting": "", "recording": None}

    def mk_speech(durs):
        return {i: (np.zeros(int(d * RATE), dtype=np.float32), [("w", 0.0, max(d, 0.01))], [("", 0.0, d)]) for i, d in enumerate(durs) if d > 0}

    # Test matrix across tempos, GOES_ON, closing cards, mixed spoken/non-spoken, and beat rounding.
    cases = [
        ("multi-spoken natural no-card", [mk_scene("One line.", 0.9), mk_scene("And another line.", 1.1), mk_scene("Final line.", 0.8)], [3.0, 3.0, 3.0], "natural", 0.5, False, 0.0, 10.5),
        ("multi-spoken calm with-card", [mk_scene("First.", 0.5), mk_scene("But wait.", 0.4), mk_scene("Last.", 0.3)], [2.2, 2.8, 1.9], "calm", 0.6, True, 1.5, 16.0),
        ("single-spoken brisk no-card", [mk_scene("Only line.", 0.2)], [4.0], "brisk", 0.4, False, 0.0, 8.0),
        ("mixed spoken & silent scenes", [mk_scene("Spoken.", 0.3), mk_scene("", 0.0, title="Card"), mk_scene("Spoken end.", 0.4)], [2.5, 0.0, 2.5], "natural", 0.5, False, 0.0, 14.0),
        ("no target duration", [mk_scene("Hi.", 0.2), mk_scene("Bye.", 0.2)], [2.0, 2.0], "natural", 0.5, False, 0.0, None),
        ("unreachable over target", [mk_scene("Long one.", 0.2), mk_scene("Long two.", 0.2)], [10.0, 10.0], "natural", 0.5, False, 0.0, 12.0),
        ("unreachable under target", [mk_scene("Tiny.", 0.0)], [1.0], "natural", 0.5, False, 0.0, 25.0),
    ]
    for label, scenes, durs, tempo, beat, has_card, end_dur, target in cases:
        speech = mk_speech(durs)
        end_sp = (np.zeros(int(end_dur * RATE), dtype=np.float32), [], []) if (has_card and end_dur > 0) else None
        plan = {"scenes": [dict(s) for s in scenes], "tempo": tempo, "look": "warm", "end": {"say": "Call."} if has_card else {}, "narrator": ""}
        _, pre_total = pipeline._timeline(plan, speech, end_sp, beat)
        rec = timing_mod.reconcile_timing(plan["scenes"], durs, target, tempo=tempo, beat=beat, has_end_card=has_card, end_speech_duration=end_dur)
        reconciled_scenes = timing_mod.apply_reconciliation(plan["scenes"], rec)
        plan["scenes"] = reconciled_scenes
        tl_after, post_total = pipeline._timeline(plan, speech, end_sp, beat)
        check(f"{label}: reconciler matches rebuilt _timeline()", abs(rec["reconciled_total_seconds"] - post_total) < 0.02, f"rec={rec['reconciled_total_seconds']} vs tl={post_total}")
        if has_card:
            check(f"{label}: closing card suppresses end_hold adjustment", rec["end_hold"] is None and all(a["kind"] != "hold" for a in rec["adjustments"]), str(rec))
        if label.startswith("multi-spoken natural"):
            check("reconcile_timing trims over-target pauses/rests/hold/transition", len(rec["adjustments"]) > 0, str(rec))
            check("original_total excludes overlapping transitions", rec["transition_seconds"] >= 0.0 and abs(rec["original_total_seconds"] - pre_total) < 0.02, f"orig={rec['original_total_seconds']} vs pre={pre_total}")
            check("reconciled _timeline() is shorter than pre-reconciliation", post_total < pre_total, f"{post_total} vs {pre_total}")
            check("_melt(plan, timeline) honors reconciled transition", abs(pipeline._melt(plan, tl_after) - rec["transition_seconds"]) < 1e-6)
        if label == "unreachable over target":
            check("unreachable over reports over_target status", rec["status"] == "over_target", str(rec))
        if label == "unreachable under target":
            check("unreachable under reports under_target status", rec["status"] == "under_target", str(rec))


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

    # Persistent character identity + series cross-episode persistence.
    id1 = dialogue.character_identity("raju", CAST["raju"], "gemini:Achird", 1.0)
    id2 = dialogue.character_identity("raju", CAST["raju"], "gemini:Achird", 1.0)
    check("character_identity stable across scenes", id1 == id2 and id1.get("voice") == "gemini:Achird" and id1.get("provider") == "gemini", str(id1))

    # Server speech adapter transmits instructions and speed.
    from studio import cloud as cloud_mod, series as series_mod
    server_payloads = []
    with mock.patch("studio.cloud.settings", return_value={"speech_url": "http://localhost:8000/v1", "speech_key": "", "speech_model": "maya3", "speech_voice": "Ahana"}), \
         mock.patch("studio.cloud.call", side_effect=lambda url, payload, *a, **kw: server_payloads.append(payload) or b"WAV"):
        cloud_mod.server_speech("Hello.", "en", instructions="urgent, breathless", speed=1.06)
    check("server_speech transmits instructions and speed", server_payloads and server_payloads[0].get("instructions") == "urgent, breathless" and server_payloads[0].get("speed") == 1.06, str(server_payloads))

    # Contrasting server lines must be synthesized individually with their own instructions and speed.
    with tempfile.TemporaryDirectory() as tmp_server:
        cache_server = Path(tmp_server)
        server_wav = np.full(int(0.5 * RATE), 0.1, dtype=np.float32)
        server_calls = []
        mapped_controls = iter([
            {"instructions": "whisper sadly", "speed": 0.82, "pause_before": 0.0, "pause_after": 0.0},
            {"instructions": "shout angrily", "speed": 1.14, "pause_before": 0.0, "pause_after": 0.0},
            {"instructions": "calm reassurance", "speed": 0.97, "pause_before": 0.0, "pause_after": 0.0},
        ])
        def fake_server_line(text, language, cancelled, instructions=None, speed=None):
            server_calls.append((text, instructions, speed))
            return b"FAKE"
        with mock.patch("studio.voice.map_performance", side_effect=lambda *a, **kw: next(mapped_controls)), \\
             mock.patch("studio.voice.cloud.server_speech", side_effect=fake_server_line), \\
             mock.patch("studio.voice._decode", return_value=server_wav), \\
             mock.patch("studio.voice.settings", return_value={"speech_url": "http://localhost:8000/v1", "speech_voice": "Ahana"}):
            voice._together(
                ["Open the door.", "Get down!", "It is safe now."],
                "server:Ahana", "en", "", cache_server,
                ["sad whisper", "angry shout", "calm reassurance"],
                "natural", lambda: False,
            )
        check("contrasting server lines sent as three requests", [c[0] for c in server_calls] == ["Open the door.", "Get down!", "It is safe now."], str(server_calls))
        check("contrasting server instructions and speeds stay per-line", [(c[1], c[2]) for c in server_calls] == [("whisper sadly", 0.82), ("shout angrily", 1.14), ("calm reassurance", 0.97)], str(server_calls))

    # Sarvam client-side pause padding actually lengthens output when pause_after > 0.
    with tempfile.TemporaryDirectory() as tmp2:
        cache2 = Path(tmp2)
        base_wav = np.full(int(0.5 * RATE), 0.1, dtype=np.float32)
        with mock.patch("studio.voice.cloud.sarvam_speech", return_value=b"FAKE"), \
             mock.patch("studio.voice._decode", return_value=base_wav), \
             mock.patch("studio.voice.split", return_value=[base_wav]):
            padded = voice._together(["Wait…"], "sarvam:anushka", "en", "", cache2, ["sad whisper"], "natural", lambda: False)
        check("sarvam pause_after pads audio length client-side", len(padded[0][0]) > len(base_wav), f"{len(padded[0][0])} vs {len(base_wav)}")

    # Contrasting Sarvam lines must NOT be averaged into one batched pace.
    with tempfile.TemporaryDirectory() as tmp_c:
        cache_c = Path(tmp_c)
        c_calls = []
        base_wav = np.full(int(0.5 * RATE), 0.1, dtype=np.float32)
        with mock.patch("studio.voice.cloud.sarvam_speech", side_effect=lambda text, n, l, pace, c: c_calls.append((text, pace)) or b"FAKE"), \
             mock.patch("studio.voice._decode", return_value=base_wav):
            voice._together(
                ["Listen closely.", "Stop right now.", "Everything is fine."],
                "sarvam:anushka", "en", "", cache_c,
                ["whisper sadly", "shout angrily fast", "calm neutral"],
                "natural", lambda: False,
            )
        check("contrasting Sarvam lines sent individually (3 calls)", len(c_calls) == 3, str(c_calls))
        check("contrasting Sarvam lines keep distinct paces", len({p for _, p in c_calls}) == 3, str(c_calls))

    # Series voice persistence across episodes (without leaking into unrelated series).
    with tempfile.TemporaryDirectory() as tmp3:
        orig_home = series_mod.HOME
        series_mod.HOME = Path(tmp3)
        try:
            series_mod.save("tea-series", {"title": "Tea Series", "cast": {"raju": {"looks": {"type": "boy"}}}, "episodes": []})
            series_mod.remember("tea-series", {"title": "Ep 1", "scenes": [{"say": "Hi"}], "voice_identities": {"raju": {"voice": "gemini:Puck", "fallback_to_narrator": False}}})
            check("series persists character voice across episodes", series_mod.voice_map("tea-series").get("raju") == "gemini:Puck")
            check("unrelated series does not inherit voice", series_mod.voice_map("other-series") == {})
        finally:
            series_mod.HOME = orig_home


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

    # Spam/trending/duplicate AND ungrounded / mixed-compound tags and ungrounded title/hook/desc must be stripped.
    m = meta_mod.build_metadata(
        plan,
        enhancer=lambda draft, p: {
            "title": "Mars Rocket Launch Secrets",
            "hook": "Astronauts discover alien gold.",
            "description": "Unrelated sci-fi story about rockets and planets.",
            "hashtags": ["#viral", "#trendingnow", "#tea", "#tea", "#quantum", "#crypto", "#fyp"],
            "keywords": ["trending", "chai", "chai", "quantum tea", "crypto chai", "quantum physics", "x" * 60, "warm story"],
        },
    )
    check("enhancer spam hashtags stripped", not ({"viral", "trendingnow", "fyp"} & set(m["hashtags"])), str(m["hashtags"]))
    check("enhancer ungrounded hashtags stripped", not ({"quantum", "crypto"} & set(m["hashtags"])), str(m["hashtags"]))
    check("enhancer duplicate hashtags removed", m["hashtags"].count("tea") == 1, str(m["hashtags"]))
    check("enhancer mixed grounded/ungrounded compounds stripped", "quantum tea" not in m["keywords"] and "crypto chai" not in m["keywords"], str(m["keywords"]))
    check("enhancer spam/long/ungrounded keywords stripped", "trending" not in m["keywords"] and "quantum physics" not in m["keywords"] and all(len(k) <= 40 for k in m["keywords"]), str(m["keywords"]))
    check("enhancer ungrounded title/hook/description rejected", m["title"] == "The Chai Wallah" and "alien" not in m["hook"].lower() and "rockets" not in m["description"].lower(), str(m))

    baseline = meta_mod.build_metadata(plan)
    mixed_grounding = meta_mod.build_metadata(
        plan,
        enhancer=lambda draft, p: {
            "title": "Chai Mars Invasion",
            "hook": "Warm tea stall welcomes alien visitors.",
            "description": "The warm tea stall story becomes a Martian invasion.",
            "long_description": "A warm tea stall story turns into an orbital battle beyond Earth.",
        },
    )
    for field in ("title", "hook", "description", "long_description"):
        check(
            f"partly grounded enhanced {field} rejected",
            mixed_grounding[field] == baseline[field],
            f"enhanced={mixed_grounding[field]!r}; baseline={baseline[field]!r}",
        )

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
