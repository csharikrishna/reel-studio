"""Builds parts and scenes without rendering them and measures whether they can work: seconds instead of minutes."""
import math

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from . import extra, kit, people, places, scene as scenes, things


def _hit(start, goal, skip=()):
    """The first thing on the way from one point to another: (object, point) or (None, None)."""
    start, goal = Vector(start), Vector(goal)
    way, left = (goal - start).normalized(), (goal - start).length
    shapes = bpy.context.evaluated_depsgraph_get()
    for _ in range(60):
        found, point, _, _, thing, _ = bpy.context.scene.ray_cast(shapes, start, way, distance=left)
        if not found:
            return None, None
        if not thing.hide_render and thing.original not in skip:
            return thing.original, point
        left -= (point - start).length + 0.0002
        start = point + way * 0.0002
        if left <= 0:
            return None, None
    return None, None


def _span(handle):
    bpy.context.view_layer.update()
    shapes = bpy.context.evaluated_depsgraph_get()
    spots = []
    for part in kit.family(handle):
        if part.type in ("MESH", "CURVE", "FONT") and not part.hide_render:
            spots += kit.corners(part, shapes)
    return [(min(s[k] for s in spots), max(s[k] for s in spots)) for k in range(3)] if spots else [(0, 0)] * 3


def _face_free(face, middle, size, handle, what):
    """Are eyes and mouth in front of the body, and is nothing before them? `middle` is the face's place in the world."""
    own, wrong = set(face.parts), []
    bpy.context.view_layer.update()
    for name, x, z in (("left eye", -0.215, 0), ("right eye", 0.215, 0), ("mouth", 0, -0.262)):
        goal = Vector((middle.x + x * size, 0, middle.z + z * size))
        depth = face.depth(x * size, z * size) + middle.y       # where the face thinks the surface is
        thing, point = _hit((goal.x, -8, goal.z), (goal.x, 4, goal.z), own)
        if thing is None:
            wrong.append(f"{what}: the {name} hangs in the air, nothing is behind it. Move FACE or make it smaller.")
        elif point.y < depth - 0.042 * max(size, 0.6):
            wrong.append(f"{what}: the {name} is covered by {depth - point.y:.2f}. Move the face forward (\"out\") or the thing in front of it away.")
        elif point.y > depth + 0.30 * max(size, 0.5):
            wrong.append(f"{what}: the {name} floats {point.y - depth:.2f} in front of the body. Make \"out\" smaller.")
    return wrong


def _thing(name, facts):
    wrong = []
    for on in (False, True):
        kit.fresh()
        thing = things.Thing(name, "red" if on else "", on)
        (_, _), _, (low, high) = _span(thing.handle)
        if not on and abs(low) > 0.10:
            wrong.append(f"it {'floats above' if low > 0 else 'sinks into'} the ground by {abs(low):.2f}. Its lowest point should be at z 0.")
        if not on and abs(high - facts["HEIGHT"]) > 0.12 * facts["HEIGHT"]:
            wrong.append(f"HEIGHT says {facts['HEIGHT']}, but it is {high:.2f} high.")
        if facts.get("FACE"):
            kit.fresh()
            thing = things.Thing(name, "", on, face="happy")
            wrong += _face_free(thing.face, Vector((0, 0, thing.face_z)), thing.face_size, thing.handle, "on" if on else "off")
            for mood in people.FACES:
                thing.face.set(mood, (1, 1), mouth="open")
    if facts.get("HAND"):
        kit.fresh()
        actor = scenes.Actor({"who": "girl", "holds": name, "pose": "hold"}, {})
        if not actor.held.get(name):
            wrong.append("nobody can hold it.")
    return wrong


def _person(name, facts):
    wrong = []
    for pose in ("stand", "sit", "chair", "sleep", "cheer", "hug"):
        kit.fresh()
        figure = people.Figure(name)
        figure.pose(figure.points(pose), "happy")
        bpy.context.view_layer.update()
        if pose in ("stand", "sit", "chair"):
            wrong += _face_free(figure.face, figure.head.matrix_world.translation, 1.0, figure.handle, pose)
            low = _span(figure.handle)[2][0]
            if low < -0.12:
                wrong.append(f"{pose}: something is {-low:.2f} under the ground.")
    return wrong


def _place(name, facts):
    wrong = []
    for time in places.TIMES:
        for weather in ("clear", "rain"):
            kit.fresh()
            places.PLACES[name][0](time, weather)
            places.lights(name, time, "natural", (0, 0, 1.4))
            bpy.context.view_layer.update()
            if (time, weather) != ("day", "clear"):
                continue
            blocked = {}
            for x in (-1.5, -0.75, 0, 0.75, 1.5):
                for z in (0.3, 1.0, 1.8, 2.6):
                    thing, point = _hit((x * 0.3, -9, 2.0), (x, 0.9, z))
                    if thing:
                        blocked[thing.name] = point
            for point in list(blocked.values())[:3]:
                wrong.append(f"something stands where the characters play, at x {point.x:.1f}, y {point.y:.1f}, z {point.z:.1f}. Keep x -2.5 to 2.5 free up to y 1.")
            holes = [x for x in (-2.5, 0, 2.5) for z in (1.0, 4.0) if _hit((0, -9, 2.0), (x * 8, 63, 2 + (z - 2) * 8))[0] is None]
            if holes:
                wrong.append("one can see past the end of the place. Make the sky or the wall larger.")
            if _hit((0, 0, 1), (0, 0, -1))[0] is None:
                wrong.append("there is no ground under the characters.")
    return wrong


def _pose(name, facts):
    wrong = []
    for kind in people.TYPES if len(people.TYPES) < 8 else ("girl", "boy", "woman", "man", "grandma", "grandpa"):
        kit.fresh()
        figure = people.Figure(kind)
        spots = figure.points(name)
        figure.pose(spots, "calm")
        for s in (-1, 1):
            reach, arm = math.dist(spots[f"root{s}"], spots[f"hand{s}"]), 1.18 if figure.adult else 1.02
            if reach > arm:
                wrong.append(f"{kind}: the {'right' if s > 0 else 'left'} hand is {reach - arm:.2f} farther than the arm is long.")
            if spots[f"hand{s}"][2] < 0.05:
                wrong.append(f"{kind}: a hand is in the ground.")
            if math.dist(spots[f"hand{s}"], (0, -0.03, figure.head_z + figure.lift)) < 0.60:
                wrong.append(f"{kind}: a hand is inside the head. Put it further towards the camera (y smaller).")
        bpy.context.view_layer.update()
        middle = figure.head.matrix_world.translation
        hidden = [n for n, x in (("left", -0.215), ("right", 0.215)) if _hit((middle.x + x, -8, middle.z), (middle.x + x, 4, middle.z), set(figure.face.parts))[1].y < middle.y - 0.70]
        if len(hidden) == 2 and "hide" not in name:
            wrong.append(f"{kind}: both eyes are covered.")
    return wrong


def _move(name, facts):
    kit.fresh()
    for who in ("girl", "clock"):
        actor = scenes.Actor({"who": who, "face": "happy", "does": name}, {})
        for step in scenes.MOVES[name][0]:
            actor.apply(actor.form, move=step)
    return []


def _seen(eye, handle_or_things):
    """How much of the picture some things fill: left, right, bottom, top in parts of the picture."""
    shapes = bpy.context.evaluated_depsgraph_get()
    spots = [world_to_camera_view(bpy.context.scene, eye, c) for part in handle_or_things if part.type in ("MESH", "CURVE", "FONT") and not part.hide_render for c in kit.corners(part, shapes)]
    spots = [s for s in spots if s.z > 0]
    return (min(s.x for s in spots), max(s.x for s in spots), min(s.y for s in spots), max(s.y for s in spots)) if spots else None


def _film(name, facts):
    wrong, before, first = [], None, {}
    for text, colour in (("", ""), ("SALE 50% OFF", "red")):
        film = scenes.Film({"film": name, "text": text, "colour": colour}, {}, 432, 768)
        moved = 0
        for frame in range(1, film.frames + 1):
            film.go(frame)
            state = [tuple(round(v, 3) for row in t.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world for v in row) for t in bpy.data.objects if t.type in ("MESH", "CURVE", "FONT", "CAMERA")]
            moved += before is not None and state != before
            before = state
            if any(not math.isfinite(v) for one in state for v in one):
                wrong.append(f"picture {frame}: a position is not a number.")
                break
            spots = {t.name: t.matrix_world.translation.copy() for t in bpy.data.objects if t.type in ("MESH", "FONT") and not t.hide_render and max(t.dimensions) < 3.2}
            first = first or spots
            if frame == film.frames:                             # what moves is what the film is about: it must be in the picture at the end
                eye = bpy.context.scene.camera
                def whole(thing):                                # a moving street is background, not the subject
                    while thing.parent:
                        thing = thing.parent
                    return thing
                wide = {top: (lambda b: b[0][1] - b[0][0])(_span(top)) for top in {whole(bpy.data.objects[n]) for n in spots}}
                stars = [bpy.data.objects[n] for n, at in spots.items() if n in first and (at - first[n]).length > 0.2 and wide[whole(bpy.data.objects[n])] < 5]
                cut = [s for s in stars for box in [_seen(eye, [s])] if box and (box[0] < -0.01 or box[1] > 1.01 or box[3] < 0 or box[2] > 1)]
                if stars and len(cut) > 0.25 * len(stars):
                    wrong.append(f"{len(cut)} of {len(stars)} moving things are cut off at the end. The picture is {0.327 * 100:.0f} % as wide as the camera is far away: move the camera back or make it all narrower.")
            if frame == film.poster:
                eye = bpy.context.scene.camera
                spot = eye.matrix_world.translation
                near = [_hit(spot, spot + eye.matrix_world.to_quaternion() @ Vector((x, y, -40))) for x in (-6, 0, 6) for y in (-9, 0, 9)]
                if any(p is not None and (p - spot).length < 0.6 for _, p in near):
                    wrong.append("the camera is inside something.")
        if moved < film.frames // 3:
            wrong.append("almost nothing moves.")
    return wrong


KINDS = {"thing": _thing, "person": _person, "place": _place, "pose": _pose, "move": _move, "film": _film}


def part(name, kind, facts):
    if name in extra.BROKEN:
        return [extra.BROKEN[name]]
    return list(dict.fromkeys(KINDS[kind](name, facts)))[:8]


def story(form, cast, width, height, boxes_out=None):
    """Build one scene of a story and look where everybody is in the picture."""
    if form.get("film"):
        film = scenes.Film(form, cast, width, height)
        if callable(film.move):
            # Sample start, mid, and end states so runtime errors inside move(t) fail fast in pre-flight.
            for t in (0.0, 0.5, 1.0):
                film.move(t)
        if boxes_out is not None:
            boxes_out.update(actors={}, held={}, props={})
        return []
    built, wrong = scenes.Scene(form, cast, width, height), []
    bpy.context.view_layer.update()
    if boxes_out is not None:
        boxes_out.update(built.visibility())
    states = [("", None)] + ([("after the change, ", built.form["then"])] if form.get("then") else [])
    for label, then in states:
        for actor in built.actors:
            if then:
                actor.apply(built._later(actor) or actor.form)
        bpy.context.view_layer.update()
        for actor in built.actors:
            face = actor.figure.face if actor.person else actor.thing.face
            if not face or (built.form.get("focus") not in (None, "", actor.name) and form["shot"] in ("medium", "close", "extreme", "full")):
                continue
            middle = face.parts[0].matrix_world.translation.lerp(face.parts[4].matrix_world.translation, 0.5) if len(face.parts) > 4 else actor.head()[0]
            at = world_to_camera_view(built.scene, built.eye, middle)
            if not (0.02 < at.x < 0.98 and 0.12 < at.y < 0.98):
                wrong.append(f"{label}the face of {actor.name} is outside the picture. Use a wider shot, or \"focus\".")
                continue
            if form["shot"] != "extreme":
                wide = _seen(built.eye, [p for p in face.parts if not p.hide_render])
                if wide and (wide[0] < -0.02 or wide[1] > 1.02 or wide[3] > 1.02 or wide[2] < 0):
                    wrong.append(f"{label}the face of {actor.name} is cut off. Use a wider shot, or change its place.")
            own = set(kit.family(actor.handle))
            eye = built.eye.matrix_world.translation
            thing, _ = _hit(eye, middle - (middle - eye).normalized() * 0.05, own)
            if thing:
                wrong.append(f"{label}something stands in front of {actor.name}'s face.")
    return list(dict.fromkeys(wrong))
