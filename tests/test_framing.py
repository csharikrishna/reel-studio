"""Tests for character framing, multi-person visibility, Scene 1 title safe band, continuity, and quality settings.

Run pure-Python checks with:
    runtime\\env\\Scripts\\python.exe tests\\test_framing.py
Run Blender geometry checks (multi-person framing, held props, grandma no_glasses, student clothes) with:
    runtime\\blender\\Scripts\\python.exe tests\\test_framing.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import bpy  # noqa: F401
    HAS_BPY = True
except ImportError:
    HAS_BPY = False


def test_stage_quality_and_extras():
    from studio import stage

    assert stage.QUALITY["high"] == (720, 28), f"Unexpected high quality: {stage.QUALITY['high']}"
    assert "no_glasses" in stage.EXTRAS, "EXTRAS must allow no_glasses"

    cast, faults = stage.players({"grandma": {"type": "grandma", "extras": ["no_glasses"]}})
    assert not faults, f"Unexpected faults: {faults}"
    assert cast["grandma"]["extras"] == ["no_glasses"]

    # Static composition check helper
    assert stage.check_visibility({"a": (0.1, 0.4, 0.2, 0.6)}, {"a:cup": (0.2, 0.35, 0.15, 0.3)}) == []
    bad = stage.check_visibility({"a": (0.1, 0.4, 0.2, 0.6), "b": (1.1, 1.4, 0.2, 0.6)}, {"b:dupatta": (1.2, 1.5, 0.3, 0.7)})
    assert len(bad) == 2 and any("b:" in x for x in bad) and any("dupatta" in x for x in bad), bad

    overlap = stage.check_visibility({"grandma": (0.3, 0.7, 0.5, 0.85)}, top_safe=0.22)
    assert overlap and "title safe band" in overlap[0], overlap

    warn = stage.framing_issues({"shot": "close", "focus": "seller", "people": [{"who": "seller"}, {"who": "doctor"}]})
    assert warn, "Expected warning for close shot with focus and 2 people"
    assert stage.framing_issues({"shot": "medium", "focus": "seller", "people": [{"who": "seller"}, {"who": "doctor"}]}) == []
    print("OK  stage quality, extras, and visibility helpers")


def test_stageshot_motion_and_dark_lift():
    import json
    import tempfile
    import cv2
    import numpy as np
    from studio import stage

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        h, w = 128, 72
        # Dark gradient image (mean luma < 55) so dark-shadow safety lift activates.
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        base = np.stack([18 + 20 * (xx / w), 14 + 18 * (yy / h), 16 + 15 * (xx / w)], axis=2).astype(np.uint8)
        near = np.full((h, w), 128, np.uint8)
        cv2.imwrite(str(folder / "base.png"), base)
        cv2.imwrite(str(folder / "near.png"), near)
        info = {"size": [w, h], "base": "base.png", "near": "near.png", "flames": [], "light": "dark", "weather": "clear", "inside": True, "actors": [], "then": None}
        (folder / "scene.json").write_text(json.dumps(info), encoding="utf-8")

        shot = stage.StageShot(folder, {"index": 1, "length": 3.0, "words": [], "stage": {}}, (w, h), "push_in")
        assert shot._dark_lut is not None, "Expected dark-shadow safety LUT on low-luma dark scene"
        f0 = shot.frame(0.5, 0.0)
        f1 = shot.frame(0.5, 1.3)
        assert not np.array_equal(f0, f1), "Expected continuous micro-motion drift between frames"
        assert float(f0.mean()) > float(base.mean()), f"Expected dark lift ({f0.mean():.1f} > {base.mean():.1f})"

        # Opaque frames only (alpha 1.0 or None/0) — never half-transparent double faces.
        slow_steps = [shot._move("slow", 9, t) for t in np.linspace(-0.3, 2.9, 65)]
        for idx, alpha in slow_steps:
            assert (idx is None and alpha == 0) or (isinstance(idx, int) and 0 <= idx < 9 and alpha == 1.0), f"Invalid slow step: {(idx, alpha)}"
        # Must rise monotonically to peak and fall monotonically back once per 3.2s cycle.
        levels = [-1 if idx is None else idx for idx, _ in slow_steps]
        peak_i = levels.index(max(levels))
        assert max(levels) == 8, f"Expected full range up to index 8, got max={max(levels)}"
        up = levels[:peak_i + 1]
        down = levels[peak_i:]
        assert up == sorted(up) and down == sorted(down, reverse=True), f"Slow movement should go up and down once per cycle, got {levels}"
        # Count direction reversals (ignoring flat plateaus): going up once then down once has 1 turn (excluding wrap).
        assert any(lv > -1 for lv in up) and any(lv < max(levels) for lv in down), f"Expected full up/down arc: {levels}"

        # cycle/swing/search/hop must also always be opaque (alpha 1.0 or None/0).
        for order in ("cycle", "swing", "search", "hop"):
            for t in np.linspace(0.0, 2.5, 50):
                idx, alpha = shot._move(order, 2, t)
                assert (idx is None and alpha == 0) or (alpha == 1.0), f"{order} at t={t:.2f} used non-opaque alpha: {(idx, alpha)}"

        # Bright scene must NOT trigger dark LUT.
        bright = np.full((h, w, 3), 160, np.uint8)
        cv2.imwrite(str(folder / "base.png"), bright)
        info["light"] = "natural"
        (folder / "scene.json").write_text(json.dumps(info), encoding="utf-8")
        shot_bright = stage.StageShot(folder, {"index": 2, "length": 3.0, "words": [], "stage": {}}, (w, h), "push_in")
        assert shot_bright._dark_lut is None, "Bright scene must not trigger dark LUT"
        print("OK  StageShot smooth motion, opaque movement steps, and dark-shadow safety lift")


def test_scene1_title_safe_band():
    import numpy as np
    from studio import render

    for size in ((720, 1280), (1080, 1920)):
        frame = np.zeros((size[1], size[0], 3), np.uint8)
        words = render.Words(size, "en", "warm", (255, 190, 70))
        words.title(frame, "Where the Night Goes", now=1.0, length=3.0, hero=True)
        ys = np.flatnonzero(frame.max(axis=(1, 2)) > 20)
        assert ys.size > 0, "Title did not draw any pixels"
        top_frac = ys[0] / size[1]
        bottom_frac = ys[-1] / size[1]
        assert top_frac >= 0.03, f"{size}: title too close to top edge ({top_frac:.3f})"
        assert bottom_frac <= 0.24, f"{size}: hero title extends too far down ({bottom_frac:.3f})"
        print(f"OK  Scene 1 title {size[0]}x{size[1]} spans y={top_frac:.3f}..{bottom_frac:.3f}")


def _box_issues(actors_boxes, prop_boxes=(), margin=0.03, top_safe=0.0):
    issues = []
    for name, (left, right, bottom, top) in actors_boxes.items():
        if left < -margin or right > 1.0 + margin or bottom < -margin or top > 1.0 + margin:
            issues.append(f"{name}: face outside frame ({left:.2f}..{right:.2f}, {bottom:.2f}..{top:.2f})")
        elif top_safe > 0 and top > 1.0 - top_safe:
            issues.append(f"{name}: face overlaps top title band (top={top:.2f} > {1.0 - top_safe:.2f})")
    for label, (left, right, bottom, top) in prop_boxes.items():
        if left < -margin or right > 1.0 + margin or bottom < -margin or top > 1.0 + margin:
            issues.append(f"prop {label}: held prop outside frame ({left:.2f}..{right:.2f}, {bottom:.2f}..{top:.2f})")
    return issues


def test_blender_framing_and_continuity():
    from studio.blender import kit, people, scene as scenes

    assert scenes.RATE == 12, f"Expected 12 fps walking speed, got {scenes.RATE}"
    assert len(scenes.MOVES["tilt"][0]) == 9, f"Expected 9 tilt steps, got {len(scenes.MOVES['tilt'][0])}"
    assert len(scenes.MOVES["breathe"][0]) == 5, f"Expected 5 breathe steps, got {len(scenes.MOVES['breathe'][0])}"

    # Grandma with explicit no_glasses keeps bindi and omits glasses
    kit.fresh()
    g_no = people.Figure("grandma", {"extras": ["no_glasses"]})
    assert "glasses" not in g_no.extras and "bindi" in g_no.extras, f"Unexpected grandma no_glasses extras: {g_no.extras}"

    kit.fresh()
    g_def = people.Figure("grandma", {})
    assert "glasses" in g_def.extras and "bindi" in g_def.extras, f"Unexpected default grandma extras: {g_def.extras}"

    # Student / girl explicit clothes override keeps self.clothes == "salwar" and doesn't force dress bottom color logic
    kit.fresh()
    girl = people.Figure("girl", {"clothes": "salwar", "colour": "blue"})
    assert girl.clothes == "salwar", girl.clothes
    print("OK  Blender people continuity (grandma no_glasses, girl clothes override, RATE=12)")

    # Multi-character medium & full shots with focus set MUST keep ALL actors and held props inside frame
    cases = [
        ("V1-S9 medium focus+held prop", {
            "place": "rooftop", "time": "day", "weather": "clear", "light": "natural",
            "shot": "medium", "angle": "eye", "focus": "grandma",
            "people": [
                {"who": "grandma", "face": "calm", "pose": "sit", "at": "left", "look": "girl"},
                {"who": "girl", "face": "happy", "pose": "stand", "holds": "book", "at": "right", "look": "grandma"},
            ],
            "things": [],
        }, {"grandma": {"type": "grandma"}, "girl": {"type": "girl", "clothes": "salwar", "colour": "blue"}}),
        ("V3-S7 full focus+2 actors", {
            "place": "street", "time": "morning", "weather": "clear", "light": "natural",
            "shot": "full", "angle": "eye", "focus": "boy",
            "people": [
                {"who": "boy", "face": "calm", "pose": "walk", "at": "left"},
                {"who": "grandma", "face": "happy", "pose": "walk", "at": "right"},
            ],
            "things": [],
        }, {"boy": {"type": "boy"}, "grandma": {"type": "grandma"}}),
        ("V1-S1 close+low headroom", {
            "place": "rooftop", "time": "day", "weather": "clear", "light": "natural",
            "shot": "close", "angle": "low", "focus": "grandma",
            "people": [
                {"who": "grandma", "face": "confused", "pose": "sit", "at": "center", "look": "up"},
            ],
            "things": [],
        }, {"grandma": {"type": "grandma"}}),
        ("Side prop pulled inward", {
            "place": "shop", "time": "day", "weather": "clear", "light": "natural",
            "shot": "medium", "angle": "eye",
            "people": [
                {"who": "man", "face": "calm", "pose": "stand", "at": "left"},
            ],
            "things": [
                {"what": "pot", "at": "right"},
            ],
        }, {"man": {"type": "man"}}),
        ("Single actor + table prop medium", {
            "place": "kitchen", "time": "day", "weather": "clear", "light": "natural",
            "shot": "medium", "angle": "eye",
            "people": [
                {"who": "teen_boy", "face": "smirk", "pose": "hold", "holds": "phone", "at": "left"},
            ],
            "things": [
                {"what": "cake", "at": "table", "size": 1.25},
            ],
        }, {"teen_boy": {"type": "teen_boy"}}),
        ("Single actor + table prop full", {
            "place": "kitchen", "time": "day", "weather": "clear", "light": "natural",
            "shot": "full", "angle": "eye",
            "people": [
                {"who": "teen_boy", "face": "smirk", "pose": "hold", "holds": "phone", "at": "left"},
            ],
            "things": [
                {"what": "cake", "at": "table", "size": 1.25},
            ],
        }, {"teen_boy": {"type": "teen_boy"}}),
    ]
    for label, form, cast in cases:
        built = scenes.Scene(form, cast, 720, 1280)
        vis = built.visibility()
        assert set(vis["actors"]) == {p["who"] for p in form["people"]}, f"{label}: missing actors in visibility {vis}"
        top_safe = 0.22 if form["shot"] == "close" and form["angle"] == "low" else 0.0
        extra_props = dict(vis["held"])
        if label.startswith("Single actor + table prop"):
            # Directly verify the foreground table prop's projected corners stay inside the frame.
            fg = [p for p in built.props if p.form.get("at") not in ("back", "sky")]
            assert fg, f"{label}: expected foreground table prop"
            for p in fg:
                parts = [m for m in kit.family(p.handle) if m.type in ("MESH", "CURVE") and not m.hide_render]
                corners = [c for c in built._corners(parts) if c.z > 0]
                assert corners, f"{label}: prop {p.name} has no projected corners"
                extra_props[f"table:{p.name}"] = (min(c.x for c in corners), max(c.x for c in corners), min(c.y for c in corners), max(c.y for c in corners))
        issues = _box_issues(vis["actors"], extra_props, margin=0.03, top_safe=top_safe)
        assert not issues, f"{label}: {issues} | vis={vis} | extra={extra_props}"
        print(f"OK  {label}: actors={list(vis['actors'])} props={list(extra_props)}")

    # Close-up stays tightly focused on the single actor even when a table prop is present.
    close_scene = scenes.Scene({
        "place": "kitchen", "time": "day", "weather": "clear", "light": "natural",
        "shot": "close", "angle": "eye",
        "people": [{"who": "teen_boy", "face": "smirk", "pose": "stand", "at": "left"}],
        "things": [{"what": "cake", "at": "table", "size": 1.25}],
    }, {"teen_boy": {"type": "teen_boy"}}, 720, 1280)
    close_vis = close_scene.visibility()
    close_box = close_vis["actors"]["teen_boy"]
    assert (close_box[1] - close_box[0]) > 0.35, f"close shot should remain tightly focused on actor face: {close_box}"
    print(f"OK  close shot remains tight: face_width={close_box[1] - close_box[0]:.2f}")


def main():
    if HAS_BPY:
        test_blender_framing_and_continuity()
    else:
        test_stage_quality_and_extras()
        test_stageshot_motion_and_dark_lift()
        test_scene1_title_safe_band()
    print("ALL OK")


if __name__ == "__main__":
    main()
