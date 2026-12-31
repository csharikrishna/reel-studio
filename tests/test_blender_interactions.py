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


def test_adversarial_ownership_and_conflicts():
    print("[7] adversarial: non-owner drop/put_down/pass, pick_up transfer, conflicts, duplicate cleanup, repeated apply")
    # Non-owner drop / put_down / pass must raise ValueError.
    for act in ("drop", "put_down", "pass"):
        sc = _make_scene({
            "place": "living", "time": "day", "light": "natural", "shot": "medium",
            "people": [{"who": "raju", "at": "left", "pose": "hold", "holds": "cup"}, {"who": "amma", "at": "right", "pose": "stand"}],
            "things": [],
        })
        extra = {"to": "raju"} if act == "pass" else {}
        raised = False
        try:
            sc._interaction_specs({"people": [{"who": "amma", "action": act, "target": "cup", **extra}]}, {})
        except ValueError:
            raised = True
        check(f"non-owner {act} raises ValueError", raised)

    # pick_up transfer from another holder updates both owners cleanly.
    sc = _make_scene({
        "place": "living", "time": "day", "light": "natural", "shot": "medium",
        "people": [{"who": "raju", "at": "left", "pose": "hold", "holds": "cup"}, {"who": "amma", "at": "right", "pose": "stand"}],
        "things": [],
        "then": {"on": "took", "people": [{"who": "amma", "action": "pick_up", "target": "cup"}]},
    })
    cup_id = id(sc.names["raju"].held["cup"])
    later = {a.name: dict(sc._later(a) or a.form) for a in sc.actors}
    specs = sc._interaction_specs(sc.form["then"], later)
    sc._step_interaction(specs[0], 1.0, 1.0)
    sc._finalize_interaction(specs[0], later)
    sc._assert_ownership_invariant()
    check("pick_up transfer removes from raju", "cup" not in sc.names["raju"].held)
    check("pick_up transfer assigns to amma with same id", id(sc.names["amma"].held["cup"]) == cup_id)
    # Repeated Actor.apply() must not reattach to raju.
    sc.names["raju"].apply(later["raju"])
    sc.names["amma"].apply(later["amma"])
    sc._assert_ownership_invariant()
    check("repeated apply keeps ownership invariant", "cup" not in sc.names["raju"].held and "cup" in sc.names["amma"].held)

    # Conflicting two actions on the same prop in one `then` block must raise ValueError.
    sc_conflict = _make_scene({
        "place": "living", "time": "day", "light": "natural", "shot": "medium",
        "people": [{"who": "raju", "at": "left", "pose": "hold", "holds": "cup"}, {"who": "amma", "at": "right", "pose": "stand"}],
        "things": [],
    })
    raised_conflict = False
    try:
        sc_conflict._interaction_specs({"people": [
            {"who": "raju", "action": "drop", "target": "cup"},
            {"who": "raju", "action": "pass", "target": "cup", "to": "amma"},
        ]}, {})
    except ValueError:
        raised_conflict = True
    check("conflicting actions on same prop raise ValueError", raised_conflict)

    # Accidental duplicate in both held and self.props is cleaned up by _finalize_interaction.
    sc_dup = _make_scene({
        "place": "living", "time": "day", "light": "natural", "shot": "medium",
        "people": [{"who": "raju", "pose": "hold", "holds": "cup"}],
        "things": [],
        "then": {"on": "drop", "people": [{"who": "raju", "action": "drop", "target": "cup"}]},
    })
    cup_obj = sc_dup.names["raju"].held["cup"]
    sc_dup.props.append(cup_obj)  # simulate accidental duplicate entry
    later_dup = {a.name: dict(sc_dup._later(a) or a.form) for a in sc_dup.actors}
    specs_dup = sc_dup._interaction_specs(sc_dup.form["then"], later_dup)
    sc_dup._step_interaction(specs_dup[0], 1.0, 1.0)
    sc_dup._finalize_interaction(specs_dup[0], later_dup)
    sc_dup._assert_ownership_invariant()
    check("accidental duplicate cleaned up cleanly", sc_dup.props.count(cup_obj) == 1 and "cup" not in sc_dup.names["raju"].held)


def test_mixed_multi_interaction_full_change():
    print("[8] mixed then: light + switch + open + drop + pass in ONE Scene._change()")
    sc = _make_scene({
        "place": "living", "time": "night", "light": "lamp", "shot": "medium",
        "people": [
            {"who": "raju", "at": "left", "pose": "hold", "holds": "cup"},
            {"who": "amma", "at": "right", "pose": "hold", "holds": "book"},
        ],
        "things": [
            {"what": "lamp", "at": "left", "on": True},
            {"what": "box", "at": "front", "state": "closed"},
        ],
        "then": {
            "on": "dark",
            "light": "spot",
            "people": [
                {"who": "raju", "action": "drop", "target": "cup", "face": "shocked"},
                {"who": "amma", "action": "pass", "target": "book", "to": "raju"},
                {"who": "raju", "action": "open", "target": "box"},
            ],
            "things": [{"what": "lamp", "on": False}],
        },
    })
    with tempfile.TemporaryDirectory() as tmp:
        out = sc._change(Path(tmp), 4, sc.form["then"], lambda: None)
    own = out.get("ownership") or {}
    check("mixed multi-interaction rendered then.png", out.get("full") == "then.png")
    check("mixed multi-interaction light=spot", out.get("light") == "spot")
    check("cup dropped into loose props", "cup" in own.get("props", []) and own.get("parents", {}).get("cup") is None, str(own))
    check("book passed from amma to raju", own.get("held", {}).get("raju") == ["book"] and "amma" not in own.get("held", {}), str(own))


def test_non_human_prop_custody_rejected():
    print("[9] non-human actor (robot) rejected for pick_up and pass receiver")
    robot_cast = {"raju": {"type": "boy", "colour": "blue"}, "bot": {"type": "robot", "colour": "teal"}}
    sc = bscene.Scene({
        "place": "living", "time": "day", "light": "natural", "shot": "medium",
        "people": [{"who": "raju", "at": "left", "pose": "hold", "holds": "cup"}, {"who": "bot", "at": "right"}],
        "things": [],
    }, robot_cast, 360, 640)
    raised_pass = False
    try:
        sc._interaction_specs({"people": [{"who": "raju", "action": "pass", "target": "cup", "to": "bot"}]}, {})
    except ValueError:
        raised_pass = True
    check("pass to non-human robot raises ValueError", raised_pass)

    raised_inferred_pass = False
    try:
        sc._interaction_specs({"people": [{"who": "raju", "action": "pass", "target": "cup"}]}, {})
    except ValueError as exc:
        raised_inferred_pass = "non-human" in str(exc).lower()
    check("auto-inferred pass to robot raises ValueError", raised_inferred_pass)

    raised_pick = False
    try:
        sc._interaction_specs({"people": [{"who": "bot", "action": "pick_up", "target": "cup"}]}, {})
    except ValueError:
        raised_pick = True
    check("non-human robot pick_up raises ValueError", raised_pick)
    # Custody of cup must remain strictly with raju.
    sc._assert_ownership_invariant([sc.names["raju"].held["cup"]])
    check("cup remains owned by raju after rejected robot actions", "cup" in sc.names["raju"].held)


def test_interaction_specs_are_atomic_on_late_failure():
    print("[10] interaction spec preparation is atomic when a later action is invalid")
    cast = {
        "raju": {"type": "boy", "colour": "blue"},
        "amma": {"type": "woman", "colour": "red"},
        "bot": {"type": "robot", "colour": "teal"},
    }
    sc = bscene.Scene({
        "place": "living", "time": "day", "light": "natural", "shot": "medium",
        "people": [
            {"who": "raju", "at": "left", "pose": "hold", "holds": "cup"},
            {"who": "amma", "at": "centre", "pose": "hold", "holds": "book"},
            {"who": "bot", "at": "right"},
        ],
        "things": [],
    }, cast, 360, 640)
    cup = sc.names["raju"].held["cup"]
    book = sc.names["amma"].held["book"]
    cup_parent = cup.handle.parent
    book_parent = book.handle.parent
    raised = False
    try:
        sc._interaction_specs({"people": [
            {"who": "raju", "action": "drop", "target": "cup"},
            {"who": "amma", "action": "pass", "target": "book", "to": "bot"},
        ]}, {})
    except ValueError:
        raised = True
    check("late invalid interaction raises ValueError", raised)
    sc._assert_ownership_invariant([cup, book])
    check("earlier valid action did not detach cup", cup.handle.parent is cup_parent and cup_parent is sc.names["raju"].handle)
    check("later invalid action did not detach book", book.handle.parent is book_parent and book_parent is sc.names["amma"].handle)


def test_anchor_world_patch_seam():
    print("[11] Scene._anchor_world patch seam is respected by _interaction_specs()")
    from mathutils import Vector
    from unittest import mock

    sc = _make_scene({
        "place": "living", "time": "day", "light": "natural", "shot": "medium",
        "people": [{"who": "raju", "at": "left"}],
        "things": [{"what": "book", "at": "centre"}],
    })
    sentinel = Vector((1.23, -2.34, 0.77))
    with mock.patch.object(bscene.Scene, "_anchor_world", return_value=sentinel) as mocked:
        specs = sc._interaction_specs(
            {"people": [{"who": "raju", "action": "pick_up", "target": "book"}]},
            {},
        )
    check("patched Scene._anchor_world was called", mocked.called)
    check(
        "pick_up spec uses patched anchor coordinates",
        len(specs) == 1 and (specs[0]["end"] - sentinel).length < 1e-4,
        str(specs),
    )


def main():
    test_drop_ownership()
    test_put_down_table()
    test_pick_up_ownership()
    test_pass_ownership()
    test_mixed_light_and_interaction()
    test_sit_stand_and_missing_target_error()
    test_adversarial_ownership_and_conflicts()
    test_mixed_multi_interaction_full_change()
    test_non_human_prop_custody_rejected()
    test_interaction_specs_are_atomic_on_late_failure()
    test_anchor_world_patch_seam()
    print(f"\nALL {passed} BLENDER INTERACTION TESTS PASSED.")


if __name__ == "__main__":
    main()
