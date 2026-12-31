"""Real headless Blender integration tests for physical interactions, ownership, and mixed `then` transitions.

Run with Blender's Python:
    runtime\\blender\\Scripts\\python.exe tests\\test_blender_interactions.py

When run under the normal app venv (without `bpy`), prints SKIP and exits 0."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import bpy  # noqa: F401
except ImportError:
    print("SKIP: bpy not installed in this Python; run with runtime\\blender\\Scripts\\python.exe")
    sys.exit(0)

from studio.blender import scene as bscene

CAST = {
    "raju": {"type": "boy", "colour": "blue"},
    "amma": {"type": "woman", "colour": "red"},
}

passed = 0


def check(name, cond, detail=""):
    global passed
    if not cond:
        raise AssertionError(f"FAIL: {name}" + (f" ({detail})" if detail else ""))
    passed += 1
    print(f"  PASS: {name}")


def _make_scene(form):
    return bscene.Scene(form, CAST, 360, 640)


def test_drop_ownership():
    print("[1] drop: detaches to ground, removes giver ownership, survives actor.apply()")
    sc = _make_scene({
        "place": "living", "time": "day", "light": "natural", "shot": "medium",
        "people": [{"who": "raju", "pose": "hold", "holds": "cup"}],
        "things": [],
        "then": {"on": "dropped", "people": [{"who": "raju", "action": "drop", "target": "cup"}]},
    })
    cup_id = id(sc.names["raju"].held["cup"])
    later = {a.name: dict(sc._later(a) or a.form) for a in sc.actors}
    specs = sc._interaction_specs(sc.form["then"], later)
    check("drop spec created", len(specs) == 1 and specs[0]["action"] == "drop")
    sc._step_interaction(specs[0], 1.0, 1.0)
    sc._finalize_interaction(specs[0], later)
    sc.names["raju"].apply(later["raju"])
    own = sc.ownership()
    check("giver no longer holds cup", "raju" not in own["held"], str(own))
    check("cup is in scene props exactly once", own["props"].count("cup") == 1, str(own))
    cup_obj = next(p for p in sc.props if p.name == "cup")
    check("same cup instance preserved", id(cup_obj) == cup_id)
    check("cup parent is None", cup_obj.handle.parent is None)
    check("cup resting on ground", abs(cup_obj.handle.location.z - sc.ground) < 0.01, f"z={cup_obj.handle.location.z}")


def test_put_down_table():
    print("[2] put_down: detaches to table surface, clears giver ownership")
    sc = _make_scene({
        "place": "living", "time": "day", "light": "natural", "shot": "medium",
        "people": [{"who": "raju", "pose": "hold", "holds": "cup"}],
        "things": [{"what": "book", "at": "table"}],
        "then": {"on": "down", "people": [{"who": "raju", "action": "put_down", "target": "cup"}]},
    })
    later = {a.name: dict(sc._later(a) or a.form) for a in sc.actors}
    specs = sc._interaction_specs(sc.form["then"], later)
    sc._step_interaction(specs[0], 1.0, 1.0)
    sc._finalize_interaction(specs[0], later)
    sc.names["raju"].apply(later["raju"])
    own = sc.ownership()
    check("giver no longer holds cup after put_down", "raju" not in own["held"], str(own))
    cup_obj = next(p for p in sc.props if p.name == "cup")
    check("cup placed on table height", abs(cup_obj.handle.location.z - (1.12 + sc.ground)) < 0.02, f"z={cup_obj.handle.location.z}")


def test_pick_up_ownership():
    print("[3] pick_up: transfers prop from scene into actor.held without duplication")
    sc = _make_scene({
        "place": "living", "time": "day", "light": "natural", "shot": "medium",
        "people": [{"who": "raju", "pose": "stand"}],
        "things": [{"what": "book", "at": "table"}],
        "then": {"on": "took", "people": [{"who": "raju", "action": "pick_up", "target": "book"}]},
    })
    book_id = id(next(p for p in sc.props if p.name == "book"))
    later = {a.name: dict(sc._later(a) or a.form) for a in sc.actors}
    specs = sc._interaction_specs(sc.form["then"], later)
    sc._step_interaction(specs[0], 1.0, 1.0)
    sc._finalize_interaction(specs[0], later)
    own = sc.ownership()
    check("raju now holds book", own["held"].get("raju") == ["book"], str(own))
    check("book removed from loose props", "book" not in own["props"], str(own))
    check("same book instance transferred", id(sc.names["raju"].held["book"]) == book_id)
    check("book parented to raju handle", sc.names["raju"].held["book"].handle.parent is sc.names["raju"].handle)


def test_pass_ownership():
    print("[4] pass: transfers exact same prop instance from giver to receiver")
    sc = _make_scene({
        "place": "living", "time": "day", "light": "natural", "shot": "medium",
        "people": [{"who": "raju", "at": "left", "pose": "hold", "holds": "cup"}, {"who": "amma", "at": "right", "pose": "stand"}],
        "things": [],
        "then": {"on": "gave", "people": [{"who": "raju", "action": "pass", "target": "cup", "to": "amma"}]},
    })
    cup_id = id(sc.names["raju"].held["cup"])
    later = {a.name: dict(sc._later(a) or a.form) for a in sc.actors}
    specs = sc._interaction_specs(sc.form["then"], later)
    sc._step_interaction(specs[0], 1.0, 1.0)
    sc._finalize_interaction(specs[0], later)
    sc.names["raju"].apply(later["raju"])
    own = sc.ownership()
    check("raju no longer holds cup", "raju" not in own["held"], str(own))
    check("amma now holds cup", own["held"].get("amma") == ["cup"], str(own))
    check("same cup instance handed over", id(sc.names["amma"].held["cup"]) == cup_id)


def test_mixed_light_and_interaction():
    print("[5] mixed then: lighting change + prop drop + open state via then.people")
    sc = _make_scene({
        "place": "living", "time": "night", "light": "lamp", "shot": "medium",
        "people": [{"who": "raju", "pose": "hold", "holds": "cup"}],
        "things": [{"what": "box", "at": "front", "state": "closed"}],
        "then": {
            "on": "dark",
            "light": "spot",
            "people": [
                {"who": "raju", "action": "drop", "target": "cup"},
                {"who": "raju", "action": "open", "target": "box"},
            ],
        },
    })
    prop_states = sc._collect_prop_states(sc.form["then"])
    check("open via then.people collected into prop_states", prop_states.get("box") == "open", str(prop_states))
    with tempfile.TemporaryDirectory() as tmp:
        out = sc._change(Path(tmp), 4, sc.form["then"], lambda: None)
    check("mixed transition rendered then.png", out.get("full") == "then.png", str(out))
    check("mixed transition switched light to spot", out.get("light") == "spot", str(out))
    own = out.get("ownership") or {}
    check("mixed transition cleared raju's held cup", "raju" not in own.get("held", {}), str(own))
    check("mixed transition left cup in scene props", "cup" in own.get("props", []), str(own))


def test_sit_stand_and_missing_target_error():
    print("[6] sit/stand actions & missing target raises ValueError")
    sc = _make_scene({
        "place": "living", "time": "day", "light": "natural", "shot": "medium",
        "people": [{"who": "raju", "pose": "stand", "action": "sit"}],
        "things": [],
    })
    check("initial action 'sit' produces seated pose", sc.names["raju"]._pose(sc.names["raju"].form).startswith("sit"))
    check("action 'stand' maps seated pose back to stand", sc.names["raju"]._pose({"pose": "sit", "action": "stand"}) == "stand")

    raised = False
    try:
        sc._interaction_specs({"people": [{"who": "raju", "action": "pick_up", "target": "missing_cup"}]}, {})
    except ValueError:
        raised = True
    check("missing target raises ValueError (no silent skip)", raised)


def main():
    test_drop_ownership()
    test_put_down_table()
    test_pick_up_ownership()
    test_pass_ownership()
    test_mixed_light_and_interaction()
    test_sit_stand_and_missing_target_error()
    print(f"\nALL {passed} BLENDER INTERACTION TESTS PASSED.")


if __name__ == "__main__":
    main()
