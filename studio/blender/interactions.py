"""Prop interaction and ownership state machine for Blender scenes.

Handles open/closed prop state resolution, transactional interaction validation
(drop, pick_up, put_down, pass), world-space anchor resolution, per-step
interpolation, final parenting/ownership updates, and custody invariant checks."""
import math

import bpy
from mathutils import Vector

from . import kit, things


def collect_prop_states(scene, then):
    """Merge open/closed targets from both then.things[].state and then.people[].action=open|close."""
    prop_states = {t.get("what"): t.get("state") for t in then.get("things") or [] if t.get("state") in ("open", "closed")}
    for change in then.get("people") or []:
        action = str(change.get("action") or "").strip().lower()
        if action not in ("open", "close"):
            continue
        who = change.get("who")
        actor = scene.names.get(who)
        if not actor:
            continue
        prop_name = str(change.get("target") or change.get("holds") or actor.form.get("holds") or "").strip().lower()
        if not prop_name or prop_name not in things.OPENABLE:
            raise ValueError(f"{who}: action {action!r} requires an openable target ({', '.join(things.OPENABLE)}), got {prop_name!r}.")
        target_obj = actor.held.get(prop_name) if actor.person else None
        if target_obj is None:
            target_obj = next((p for p in scene.props if p.name == prop_name), None)
        if target_obj is None:
            raise ValueError(f"{who}: action {action!r} target {prop_name!r} is not present in the scene.")
        prop_states[prop_name] = "open" if action == "open" else "closed"
    return prop_states


def find_openable_props(scene, prop_states):
    """Return matching openable Thing instances from both scene props and actors' held objects."""
    found = []
    seen = set()
    for p in scene.props:
        if p.name in prop_states and p.name in things.OPENABLE and id(p) not in seen:
            found.append(p)
            seen.add(id(p))
    for actor in scene.actors:
        if not actor.person:
            continue
        for prop_name, obj in actor.held.items():
            if prop_name in prop_states and prop_name in things.OPENABLE and id(obj) not in seen:
                found.append(obj)
                seen.add(id(obj))
    return found


def assert_ownership_invariant(scene, expected_objs=()):
    """Verify every physical prop instance has exactly one authoritative state:
    either held by exactly one actor OR detached in scene.props, never both,
    and never orphaned if listed in `expected_objs`."""
    seen_ids = {}
    for actor in scene.actors:
        if not actor.person:
            continue
        for prop_name, obj in actor.held.items():
            oid = id(obj)
            if oid in seen_ids:
                raise AssertionError(f"Ownership invariant violated: {prop_name!r} held by both {seen_ids[oid]} and {actor.name}.")
            seen_ids[oid] = f"held:{actor.name}"
            if obj.handle.parent is not actor.handle:
                raise AssertionError(f"Parent invariant violated: {actor.name}'s held {prop_name!r} is not parented to {actor.name}'s handle.")
    for obj in scene.props:
        oid = id(obj)
        if oid in seen_ids:
            raise AssertionError(f"Ownership invariant violated: {obj.name!r} is both {seen_ids[oid]} and in scene.props.")
        seen_ids[oid] = f"prop:{obj.name}"
    for obj in expected_objs:
        if id(obj) not in seen_ids:
            raise AssertionError(f"Ownership invariant violated: prop {obj.name!r} lost custody (neither held nor in scene.props).")


def finalize_interaction(scene, spec, later):
    """Apply authoritative final parenting, ownership, and actor state after an interaction completes."""
    action = spec["action"]
    prop_name = spec["prop"]
    obj = spec["obj"]
    giver = spec["actor"]
    receiver = spec.get("receiver")
    # Clear any stale duplicate reference across all actors and loose props first.
    for a in scene.actors:
        if a.person and a.held.get(prop_name) is obj:
            a.held.pop(prop_name, None)
            a._detached.add(prop_name)
            astate = dict(later.get(a.name, a.form))
            if astate.get("holds") == prop_name:
                astate["holds"] = ""
                later[a.name] = astate
    while obj in scene.props:
        scene.props.remove(obj)

    if action in ("drop", "put_down"):
        obj.handle.parent = None
        obj.handle.location = spec["end"].copy()
        if action == "drop":
            obj.handle.rotation_euler = (0.35, 0.0, 0.0)
        scene.props.append(obj)
        kit.show(kit.family(obj.handle), True)
        if giver.person:
            giver.form = dict(later[giver.name])
            giver.apply(later[giver.name])
    elif action == "pick_up":
        if giver.person:
            giver._detached.discard(prop_name)
            giver.held[prop_name] = obj
            state = dict(later[giver.name])
            state["holds"] = prop_name
            later[giver.name] = state
            giver.form = dict(state)
            giver.apply(state)
    elif action == "pass":
        if giver.person:
            giver.form = dict(later[giver.name])
            giver.apply(later[giver.name])
        if receiver is not None and receiver.person:
            receiver._detached.discard(prop_name)
            receiver.held[prop_name] = obj
            rstate = dict(later[receiver.name])
            rstate["holds"] = prop_name
            later[receiver.name] = rstate
            receiver.form = dict(rstate)
            receiver.apply(rstate)
    bpy.context.view_layer.update()


def ownership(scene):
    """Return authoritative ownership mapping for debugging and verification."""
    return {
        "held": {a.name: sorted(a.held.keys()) for a in scene.actors if a.person and a.held},
        "props": [p.name for p in scene.props],
        "parents": {p.name: (p.handle.parent.name if p.handle.parent else None) for p in scene.props},
        "held_parents": {f"{a.name}:{k}": (v.handle.parent.name if v.handle.parent else None) for a in scene.actors if a.person for k, v in a.held.items()},
    }


def anchor_world(scene, actor, key="hold_one_hand"):
    """World-space position of an actor's named interaction anchor."""
    bpy.context.view_layer.update()
    if actor.person:
        local = actor.figure.anchors().get(key, (0.0, -0.5, 1.0))
        return actor.handle.matrix_world @ Vector(local)
    return actor.home + Vector((0.0, -0.2, actor.tall() * 0.5))


def interaction_specs(scene, then, later):
    """Prepare deterministic prop-transform specs for drop, pick_up, put_down, and pass actions.

    Enforces strict ownership (only the holder may drop, put_down, or pass a prop),
    rejects conflicting multiple actions on the same prop, and raises ValueError on invalid targets.
    The complete batch is validated before any prop is detached from its current parent."""
    specs = []
    touched = {}
    for change in then.get("people") or []:
        action = str(change.get("action") or "").strip().lower()
        who = change.get("who")
        actor = scene.names.get(who)
        if not actor or action not in ("drop", "pick_up", "put_down", "pass"):
            continue
        if not actor.person:
            raise ValueError(f"{who} ({actor.kind}): non-human actors cannot hold or manipulate props ({action!r}).")
        prop_name = str(change.get("target") or change.get("holds") or actor.form.get("holds") or "").strip().lower()
        if not prop_name:
            raise ValueError(f"{who}: action {action!r} requires an exact prop in 'holds' or 'target'.")
        if prop_name in touched:
            prev_who, prev_act = touched[prop_name]
            raise ValueError(f"{who}: conflicting action {action!r} on {prop_name!r} (already targeted by {prev_who}:{prev_act}).")
        prev_owner = None
        obj = actor.held.get(prop_name) if actor.person else None
        if obj is not None:
            prev_owner = actor
        if action in ("drop", "put_down", "pass"):
            if obj is None:
                raise ValueError(f"{who}: action {action!r} requires {who!r} to own {prop_name!r} (cannot {action} an unowned prop).")
        else:
            # pick_up: allow acquiring a loose prop or transferring from another holder.
            if obj is not None:
                raise ValueError(f"{who}: already holds {prop_name!r}.")
            for other in scene.actors:
                if other is not actor and other.person and prop_name in other.held:
                    obj = other.held[prop_name]
                    prev_owner = other
                    break
            if obj is None:
                obj = next((p for p in scene.props if p.name == prop_name), None)
            if obj is None:
                raise ValueError(f"{who}: action {action!r} target prop {prop_name!r} was not found in scene or held objects.")
        receiver = None
        if action == "pass":
            target_name = str(change.get("to") or "").strip().lower()
            if target_name:
                receiver = scene.names.get(target_name)
                if receiver is None or receiver is actor:
                    raise ValueError(f"{who}: action 'pass' receiver {target_name!r} is not another player in the scene.")
            else:
                others = [a for a in scene.actors if a is not actor]
                if len(others) != 1:
                    raise ValueError(f"{who}: action 'pass' requires 'to' when there are {len(scene.actors)} players in the scene.")
                receiver = others[0]
            if not receiver.person:
                raise ValueError(f"{who}: action 'pass' receiver {receiver.name!r} ({receiver.kind}) is non-human and cannot hold props.")
        touched[prop_name] = (who, action)
        bpy.context.view_layer.update()
        start = obj.handle.matrix_world.translation.copy()
        if action == "drop":
            end = Vector((start.x, start.y, scene.ground))
            arc = 0.0
        elif action == "put_down":
            surface_z = 1.12 + scene.ground if scene.table else scene.ground
            surface_y = -0.95 if scene.table else actor.home.y - 0.85
            end = Vector((actor.home.x, surface_y, surface_z))
            arc = 0.14
        elif action == "pick_up":
            end = scene._anchor_world(actor, "hold_two_hand")
            arc = 0.18
        else:  # pass
            end = scene._anchor_world(receiver, "hold_two_hand")
            arc = 0.32
        specs.append({"action": action, "prop": prop_name, "actor": actor, "prev_owner": prev_owner, "receiver": receiver, "obj": obj, "start": start, "end": end, "arc": arc})

    # All requested interactions are now known to be valid. Only now mutate Blender parenting.
    for spec in specs:
        obj = spec["obj"]
        obj.handle.parent = None
        obj.handle.location = spec["start"]
    return specs


def step_interaction(spec, t, eased):
    """Interpolate a prop's world transform for one animation step."""
    action = spec["action"]
    start, end, arc = spec["start"], spec["end"], spec["arc"]
    if action == "drop":
        # Gravity-like fall with a small contact bounce near the ground.
        if t < 0.78:
            u = (t / 0.78) ** 2
            pos = start.lerp(end, u)
        else:
            b = (t - 0.78) / 0.22
            pos = Vector((end.x, end.y, end.z + 0.14 * math.sin(b * math.pi)))
        spec["obj"].handle.location = pos
        spec["obj"].handle.rotation_euler = (0.35 * eased, 0.0, 0.0)
    else:
        pos = start.lerp(end, eased)
        pos.z += arc * math.sin(eased * math.pi)
        spec["obj"].handle.location = pos
