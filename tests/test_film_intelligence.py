"""Comprehensive tests for the film-intelligence-upgrade branch.

Covers:
1. Story structure, stakes/motif fields & causal progression (`stories.py`, `drama.py`)
2. Dialogue speaker presence, context checks & filler/on-the-nose rejection
3. Semantic stage validation (`stage.py`, `stage_guide.py`)
4. Cross-scene continuity tracking & direction cards (`continuity.py`)
5. Narration performance metadata & provider mapping (`voice.py`, `dialogue.py`)
6. Audio-aware timing reconciliation (`timing.py`)
7. Multilingual validation (Telugu, Hindi, Tamil code-switching safety)
8. Publishing metadata & thumbnail generation (`metadata.py`, `thumbnail.py`)
9. Capability-aware hybrid routing (`stage.route_scene`, `stage.route_info`)
10. Backward compatibility on existing plans
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np

from studio import (
    continuity,
    dialogue,
    drama,
    metadata,
    stage,
    stage_guide,
    stories,
    thumbnail,
    timing,
    voice,
)


def _check(label, cond, detail=""):
    if not cond:
        raise AssertionError(f"FAIL: {label}" + (f" ({detail})" if detail else ""))
    print(f"ok     {label}")


def test_story_and_dialogue():
    plan_path = ROOT / "my-stories" / "i-lied-to-a-little-boy.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    arc = drama.story_arc_summary(plan, "en")
    _check("story_arc_summary detects full arc on i-lied-to-a-little-boy", arc["has_hook"] and arc["has_turn"] and arc["has_payoff"], str(arc))
    _check("i-lied-to-a-little-boy has 0 dialogue_plan_issues", not drama.dialogue_plan_issues(plan, "en"))
    _check("i-lied-to-a-little-boy has 0 drama.findings", not drama.findings(plan, "en"))

    # Optional stakes & motif fields survive tidy()
    concept = stories.tidy({
        "title": "Test",
        "story": "A baker hides burnt bread.",
        "stakes": "He could lose his morning customers.",
        "motif": "the cracked brass bell",
    })
    _check("stories.tidy preserves optional stakes & motif", concept.get("stakes") and concept.get("motif"))

    # Dialogue speaker not present in scene must be flagged
    bad_scene = {
        "say": "“I am sorry!”",
        "speaker": "visitor",
        "stage": {"place": "shop", "people": [{"who": "gopal", "pose": "stand"}]},
    }
    issues = drama.dialogue_context_issues(bad_scene, speaker="visitor", cast={"gopal": {}, "visitor": {}}, language="en")
    _check("dialogue_context_issues flags off-scene speaker", bool(issues), str(issues))

    # Unknown speaker not in cast must be flagged
    issues_cast = drama.dialogue_context_issues(bad_scene, speaker="stranger", cast={"gopal": {}}, language="en")
    _check("dialogue_context_issues flags unknown speaker", bool(issues_cast), str(issues_cast))

    # Empty / pure filler quote flagged
    filler_scene = {
        "say": "“Um...”",
        "speaker": "gopal",
        "stage": {"place": "shop", "people": [{"who": "gopal", "pose": "stand"}]},
    }
    issues_filler = drama.dialogue_context_issues(filler_scene, speaker="gopal", cast={"gopal": {}}, language="en")
    _check("dialogue_context_issues flags pure filler quote", bool(issues_filler), str(issues_filler))


def test_multilingual():
    for lang, hook in [
        ("te", "ఒకప్పుడు ఒక రాజు ఉండేవాడు."),
        ("hi", "एक बार की बात है एक गांव में."),
        ("ta", "ஒரு காலத்தில் ஒரு அரசன் இருந்தான்."),
    ]:
        _check(f"generic_hook catches Indic fairy-tale opener ({lang})", bool(stories.generic_hook(hook, language=lang)))

    te_plan = json.loads((ROOT / "examples" / "late-again-telugu.json").read_text(encoding="utf-8"))
    _check("late-again-telugu has 0 drama.findings", not drama.findings(te_plan, "te"))
    _check("late-again-telugu has 0 dialogue_plan_issues", not drama.dialogue_plan_issues(te_plan, "te"))

    spoken_te = voice.prepare_spoken_text("నేను chairమీద కూర్చుంటా", "te")
    _check("prepare_spoken_text inserts code-switch space for te", "chair మీద" in spoken_te, repr(spoken_te))


def test_semantic_stage_and_routing():
    cast = {"gopal": {"type": "man"}, "customer": {"type": "grandpa"}}

    # Hybrid routing modes
    still_form, _ = stage.form({"place": "shop", "shot": "medium", "people": [{"who": "gopal", "pose": "stand"}]}, cast)
    _check("route_scene returns hybrid_still for simple scene", stage.route_scene(still_form) == "hybrid_still")

    anim_form, _ = stage.form({
        "place": "shop", "shot": "medium",
        "people": [{"who": "gopal", "pose": "hold", "holds": "cup"}],
        "then": {"on": "fell", "people": [{"who": "gopal", "action": "drop", "target": "cup"}]},
    }, cast)
    _check("route_scene returns object_anim for drop interaction", stage.route_scene(anim_form) == "object_anim")

    walk_form, _ = stage.form({"place": "street", "shot": "wide", "people": [{"who": "gopal", "pose": "walk", "enters": "walk"}]}, cast)
    _check("route_scene returns full_3d for walking entry", stage.route_scene(walk_form) == "full_3d")

    info = stage.route_info(anim_form)
    _check("route_info includes mode and interactions", info["mode"] == "object_anim" and any("drop" in x for x in info["interactions"]), str(info))

    # Semantic validation: unsupported action, indoor truck, kneeling
    _, notes_unsup = stage.form({"place": "shop", "people": [{"who": "gopal", "action": "backflip"}]}, cast)
    _check("stage.form flags unsupported action", any("backflip" in n or "not supported" in n.lower() for n in notes_unsup), str(notes_unsup))

    _, notes_contra = stage.form({"place": "shop", "people": [{"who": "gopal", "pose": "sit", "enters": "walk"}]}, cast)
    _check("stage.form flags contradictory sit + enters walk", bool(notes_contra), str(notes_contra))

    sem_indoor = stage_guide.semantic_issues(
        {"say": "A truck passed right outside.", "stage": {"place": "shop", "things": [{"what": "truck_red"}]}},
        {"place": "shop", "people": [{"who": "gopal", "pose": "stand"}], "things": [{"what": "truck_red"}]},
        cast,
        number=7,
    )
    _check("semantic_issues flags indoor truck passing", bool(sem_indoor), str(sem_indoor))

    sem_kneel = stage_guide.semantic_issues(
        {"say": "He dropped to his knees.", "stage": {"place": "street"}},
        {"place": "street", "people": [{"who": "customer", "pose": "pray"}]},
        cast,
        number=5,
    )
    _check("semantic_issues flags unsupported kneeling wording", bool(sem_kneel), str(sem_kneel))


def test_continuity_and_direction():
    stone_path = ROOT / "projects" / "20261231-143939-the-stone-payment" / "plan.json"
    if not stone_path.is_file():
        stone_path = ROOT / "artifacts" / "before-after" / "benchmark_plan.json"
    plan = json.loads(stone_path.read_text(encoding="utf-8"))
    ann = continuity.annotate_direction(plan)
    _check("annotate_direction returns cards for every scene", len(ann["cards"]) == len(plan["scenes"]))
    _check("direction card has required fields", all(k in ann["cards"][0] for k in ("dramatic_purpose", "characters", "camera", "lighting", "transition")))

    # Synthetic left<->right jump without cut/exit
    jump_plan = {
        "title": "Jump",
        "players": {"a": {"type": "boy"}},
        "scenes": [
            {"say": "First.", "stage": {"place": "shop", "people": [{"who": "a", "at": "left", "pose": "stand"}]}},
            {"say": "Second.", "stage": {"place": "shop", "people": [{"who": "a", "at": "right", "pose": "stand"}]}},
        ],
    }
    jump_issues = continuity.check_continuity(jump_plan)
    _check("check_continuity detects left->right jump", bool(jump_issues), str(jump_issues))


def test_narration_and_timing():
    perf = voice.performance_for({"say": "He waited quietly.", "acting": "soft whisper, sad, slow", "strong": "waited"}, tempo="calm")
    _check("performance_for parses emotion, pace, and emphasis", 0.90 <= perf["pace"] <= 1.08 and "waited" in perf["emphasis"], str(perf))
    for provider in ("gemini", "edge", "sarvam", "server", "kokoro"):
        mapped = voice.map_performance(perf, provider, tempo="calm")
        _check(f"map_performance returns dict for {provider}", isinstance(mapped, dict) and "supported" in mapped)

    ident = dialogue.character_identity("gopal", {"type": "man"}, "am_michael", pitch=1.0)
    _check("character_identity preserves voice and pitch", ident["name"] == "gopal" and ident["voice"] == "am_michael")

    # Audio-aware timing reconciliation adjusts pauses before ever recommending cuts
    scenes = [{"say": "Line one.", "pause": 0.8}, {"say": "Line two.", "pause": 0.8}, {"say": "Line three.", "pause": 0.8}]
    durs = [3.5, 4.0, 3.5]
    rec = timing.reconcile_timing(scenes, durs, target_seconds=12.0, tempo="natural")
    _check("reconcile_timing never recommends cutting necessary plot beats", rec["recommended_cuts"] == [], str(rec))
    applied = timing.apply_reconciliation(scenes, rec)
    _check("apply_reconciliation returns new scene list with valid pauses", len(applied) == 3 and all(s["pause"] >= 0 for s in applied))


def test_metadata_and_thumbnail():
    bench_plan = ROOT / "artifacts" / "before-after" / "benchmark_plan.json"
    bench_vid = ROOT / "artifacts" / "before-after" / "baseline" / "video.mp4"
    if not bench_plan.is_file():
        print("skip   metadata/thumbnail test (no benchmark_plan.json)")
        return
    plan = json.loads(bench_plan.read_text(encoding="utf-8"))
    meta = metadata.build_metadata(plan, result={"check": {"seconds": 39.9}}, thumbnail_path="thumbnail.jpg")
    _check("build_metadata contains required fields", all(k in meta for k in ("title", "hook", "description", "long_description", "hashtags", "keywords", "language", "duration_seconds", "aspect_ratio", "thumbnail_path")))
    banned = {"viral", "trending", "fyp", "foryou"}
    _check("build_metadata bans spam/trending hashtags", not (banned & {h.lower() for h in meta["hashtags"]}), str(meta["hashtags"]))

    with tempfile.TemporaryDirectory() as td:
        out_dir = Path(td)
        meta_path = metadata.write_metadata(out_dir, meta)
        _check("write_metadata writes valid JSON", meta_path.is_file() and json.loads(meta_path.read_text(encoding="utf-8"))["title"] == plan["title"])
        if bench_vid.is_file():
            thumb_path = thumbnail.build_thumbnail(bench_vid, out_dir, plan=plan, title=plan["title"])
            _check("build_thumbnail writes non-empty JPEG", thumb_path.is_file() and thumb_path.stat().st_size > 10000)

        # Clean caption-free base.png must be preferred over video frames
        import cv2
        import numpy as np
        sdir = out_dir / "stage_s2"
        sdir.mkdir()
        clean = np.full((640, 360, 3), (80, 120, 160), dtype=np.uint8)
        cv2.circle(clean, (180, 260), 70, (120, 170, 210), -1)
        cv2.imwrite(str(sdir / "base.png"), clean)
        dummy_vid = out_dir / "dummy.mp4"
        vw = cv2.VideoWriter(str(dummy_vid), cv2.VideoWriter_fourcc(*"mp4v"), 30, (360, 640))
        for _ in range(5):
            vw.write(np.zeros((640, 360, 3), dtype=np.uint8))
        vw.release()
        tl = [{"start": 5.0, "length": 4.0, "stage_folder": sdir, "stage": {"shot": "medium", "people": [{"who": "gopal", "holds": "cup"}]}}]
        frame, info = thumbnail.select_best_frame(dummy_vid, timeline=tl)
        _check("select_best_frame prefers caption-free base.png", bool(info.get("caption_free")) and frame.shape[:2] == (640, 360))


def main():
    test_story_and_dialogue()
    test_multilingual()
    test_semantic_stage_and_routing()
    test_continuity_and_direction()
    test_narration_and_timing()
    test_metadata_and_thumbnail()
    print("\nALL FILM INTELLIGENCE TESTS OK")


if __name__ == "__main__":
    main()
