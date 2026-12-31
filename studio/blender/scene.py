"""Builds one scene from a filled-in form, places the camera and renders its pictures.

A scene is one full picture and a few small patches: closed eyes, an open mouth, a raised hand. Patches cost a
fraction of a full picture, and the studio puts them together into movement afterwards."""
import math
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from . import extra, kit, people, places, things

STEPS = 4                       # pictures between two poses
SENSOR, LENS = 36.0, 62.0
RATE = 12                       # pictures a second when somebody walks, as in real clay animation
SPREAD = 2 * math.tan(math.atan(SENSOR / 2 / LENS))   # height of the view at distance 1

# How somebody moves while the scene lasts: a list of changes to the pose, and the order they are shown in
MOVES = {
    "nod": ([{"head": (0.16, 0, 0)}], "cycle"), "shake": ([{"head": (0, 0.26, 0)}, {"head": (0, -0.26, 0)}], "swing"), "tilt": ([{"head": (0, 0, round(0.125 * i / 9, 4))} for i in range(1, 10)], "slow"),
    "talk": ([{"mouth": "open"}], "speech"), "laugh": ([{"head": (-0.10, 0, 0), "mouth": "open", "up": 0.05}], "quick"), "tremble": ([{"head": (0.0, 0.035, 0.0)}], "shiver"),
    "wave": ([{"hand": (0.20, 0, 0.06)}, {"hand": (-0.16, 0, 0.10)}], "swing"), "jump": ([{"up": 0.16}, {"up": 0.34}], "hop"), "look_around": ([{"head": (0, -0.42, 0), "look": (-1, 0)}, {"head": (0, 0.42, 0), "look": (1, 0)}], "search"),
    "type": ([{"hands": (0.03, 0, 0.07)}], "quick"), "breathe": ([{"up": round(0.027 * i / 5, 4)} for i in range(1, 6)], "slow"), "bounce": ([{"up": 0.09}], "cycle"), "": ([], ""),
}
# Somebody who speaks: half open, open, and open with a small nod. The voice decides which one is seen.
SPEAK = [{"mouth": "half"}, {"mouth": "open"}, {"mouth": "open", "head": (0.075, 0.03, 0.0)}]
SIT = {"stand": "sit", "wave": "sit_wave", "hold": "sit_hold", "think": "sit_think", "hide": "sit_hide", "cheer": "sit_cheer"}


class Actor:
    """A person or an object in the row, in whatever state the form asks for."""

    def __init__(self, form, cast):
        self.form, self.name = form, form["who"]
        looks = self.looks = cast.get(self.name) or {"type": self.name}
        self.kind = looks.get("type") or self.name
        self.person = self.kind in people.TYPES
        if self.person:
            self.figure = people.Figure(self.kind, looks)
            self.handle = None
            self.held = {}
        else:
            self.thing = things.Thing(self.kind if self.kind in things.THINGS else "box", looks.get("colour") or "", bool(form.get("on", self.kind in things.LIT)),
                                      face=None if self.kind in ("phone", "tv", "laptop") and form.get("on") is False else form.get("face") or "calm", tall=looks.get("tall") or form.get("tall"))
            self.handle = self.thing.handle
            self.size = float(looks.get("size") or things.PLAY_SIZE.get(self.kind, 1.0))
            self.handle.scale = (self.size,) * 3
        self.turn = 0.0
        self.home = Vector((0, 0, 0))
        self._detached = set()
        self.apply(form)

    def _hold(self, name, colour, on):
        """What the hands carry. Each object is made once and shown when it is needed."""
        for key, thing in self.held.items():
            kit.show(kit.family(thing.handle), key == name)
        if name and name not in self.held:
            self.held[name] = things.Thing(name, colour, on)
        return self.held.get(name)

    def apply(self, form, blend=None, t=1.0, blink=False, move=None):
        """Set the state in `form`; with `blend`, somewhere between that earlier state and this one."""
        move = move or {}
        if not self.person:
            scale = 1.0
            lift = move.get("up", 0) * 1.0
            nod, turn, tilt = move.get("head", (0, 0, 0))
            self.handle.location = self.home + Vector((0, 0, lift))
            self.handle.rotation_euler = (nod * 0.6, tilt * 0.8, self.turn + turn * 0.7)
            self.handle.scale = (self.size * scale,) * 3
            if self.thing.face:
                face = form.get("face") or "calm" if not blend or t > 0.4 else blend.get("face") or "calm"
                self.thing.face.set(face, move.get("look") or self._look(form), blink, move.get("mouth") or ("shut" if form.get("speaks") else None))
                self.thing.mood = face
            return
        fig = self.figure
        spots = fig.points(self._pose(form), self._head(form))
        if blend is not None:
            before = fig.points(self._pose(blend), self._head(blend))
            if before["base"] == spots["base"]:
                spots = {**people._mix(before, spots, t), "base": spots["base"]}
            elif t < 0.5:
                spots = before
        if move.get("head"):
            spots["head"] = tuple(a + b for a, b in zip(spots["head"], move["head"]))
        if "stride" in move:
            spots, up = fig.stride(spots, move["stride"], move.get("run"), not form.get("holds"))
            move = {**move, "up": move.get("up", 0) + up}
        for s, key in ((1, "hand1"), (-1, "hand-1")):
            by = move.get("hand") if s > 0 else None
            if move.get("hands"):
                by = tuple(v * (1 if s > 0 else -1) if n == 2 else v for n, v in enumerate(move["hands"]))
            if by:
                spots[key] = tuple(a + b for a, b in zip(spots[key], by))
        what = form.get("holds") if not blend or t > 0.4 else blend.get("holds")
        if what in self._detached:
            what = None
        if what == "umbrella" and spots["base"] != "lie":  # above the head, on the outer side; reached over to a neighbour with "give"
            side = 1 if form.get("at") == "right" else -1
            low = max(fig.head_z + spots["root1"][2] + 0.13 - fig.shoulder + 0.84 - 1.60 * 1.25, 0.1)
            if form.get("pose") == "give":
                side, hand = -side, (-side * 0.74, -0.34, low + 0.45)
            else:
                hand = (side * 0.52, -0.46, low + 0.45)
            root = spots[f"root{side}"]
            spots[f"hand{side}"], spots[f"elbow{side}"] = hand, (side * 0.66, -0.22, min(root[2], hand[2]) - 0.20)
            shade = Vector((hand[0], hand[1] - 0.04, low))
        face = form.get("face") or "calm" if not blend or t > 0.4 else blend.get("face") or "calm"
        fig.pose(spots, face, move.get("look") or self._look(form), blink, move.get("mouth") or ("shut" if form.get("speaks") else None))
        self.handle = fig.handle
        self.handle.location = self.home + Vector((0, 0, move.get("up", 0)))
        self.handle.rotation_euler = (0, 0, self.turn)
        thing = self._hold(what if what in things.THINGS else None, form.get("holds_colour") or "", bool(form.get("holds_on", what in things.BURNING | {"phone", "lamp"})))
        if thing:
            thing.handle.parent = self.handle
            big = things.HAND.get(what, 0.8)
            a, b = Vector(spots["hand1"]), Vector(spots["hand-1"])
            both = (a - b).length < 0.75 and self._pose(form).split("_")[-1] in ("hold", "sit", "give", "chair", "hug", "type")
            if what == "umbrella":
                thing.handle.location = shade
                big = 1.25
            elif what in ("balloon", "kite"):
                thing.handle.location = b + Vector((-0.02, -0.05, 0.0))
            elif both:
                mid = (a + b) / 2
                thing.handle.location = mid + Vector((0, 0.02, -things.THINGS[what][1] * big * 0.36))
            else:
                thing.handle.location = b + Vector((0, -0.12, -things.THINGS[what][1] * big * 0.35))
            thing.handle.scale = (big,) * 3
            back = math.pi if what in ("phone", "laptop", "camera", "letter", "book") else 0  # its front is for the one who holds it
            thing.handle.rotation_euler = (-0.10 if what not in ("umbrella", "balloon") else 0, 0, back)

    def _pose(self, form):
        pose = form.get("pose") or "stand"
        action = str(form.get("action") or "").strip().lower()
        if action == "sit" and not pose.startswith(("sit", "chair", "sleep")):
            pose = SIT.get(pose, "sit")
        elif action == "stand" and pose.startswith(("sit", "chair")):
            pose = "hold" if (form.get("holds") and form.get("holds") not in self._detached) else "stand"
        if form.get("holds") and form["holds"] not in self._detached and form["holds"] not in ("umbrella", "balloon", "kite"):
            pose = {"sleep": "sleep", "stand": "hold", "sit": "sit_hold", "chair": "chair_hold"}.get(pose, pose)
        return pose if pose in people.POSES else "stand"

    def _head(self, form):
        x, z = self._look(form)
        return (-z * 0.20 + {"sad": 0.16, "crying": 0.20, "sleepy": 0.10, "asleep": 0.20, "love": 0.05, "proud": -0.08, "laughing": -0.06}.get(form.get("face"), 0.0), x * 0.42, {"thinking": 0.10, "love": 0.09, "worried": -0.06, "smirk": 0.07}.get(form.get("face"), 0.0))

    def _look(self, form):
        look = form.get("look") or "camera"
        if look in people.LOOKS:
            return people.LOOKS[look]
        return getattr(self, "towards", (0, 0))

    # what the camera and the other actors need to know

    def tall(self):
        if self.person:
            if self.form.get("holds") == "umbrella":
                return self.figure.head_z + self.figure.lift + 1.62
            if self.figure.base == "lie":
                return 1.62
            if not hasattr(self, "_hat"):                         # tall hair and hats need room above the head
                bpy.context.view_layer.update()
                head = self.figure.head.matrix_world.inverted()
                tops = [(head @ part.matrix_world @ Vector(c)).z for part in kit.family(self.figure.head) if part.type == "MESH" and not part.hide_render for c in part.bound_box]
                self._hat = max(max(tops, default=0.72), 0.72)
            return self.figure.head_z + self.figure.lift + (self._hat + 0.06 if self._hat > 0.86 else 0.72)
        return self.thing.height * self.size

    def wide(self):
        if self.person and self.form.get("holds") == "umbrella" and self.form.get("pose") != "give":
            return 2.1
        if self.person:
            return {"floor": 2.15, "seat": 1.35, "lie": 4.0 if self.figure.adult else 3.6}.get(self.figure.base, 1.45)
        box = [c for part in kit.family(self.handle) if part.type == "MESH" and not part.hide_render for c in (part.matrix_world @ Vector(v) for v in part.bound_box)]
        xs = [c.x - self.handle.matrix_world.translation.x for c in box] or [0.5]
        return max(max(xs) - min(xs), 0.4) + 0.15

    def head(self):
        """Centre and half height of the face."""
        if self.person and self.figure.base == "lie":
            return self.home + Vector((-0.92, -0.4, 0.80)), 0.72
        if self.person:
            return self.home + Vector((0, -0.4, self.figure.head_z + self.figure.lift)), 0.72
        if self.thing.face:
            return self.home + Vector((0, -0.3, self.thing.face_z * self.size)), max(0.52 * self.thing.face_size * self.size, 0.16)
        return self.home + Vector((0, 0, self.thing.height * self.size / 2)), max(self.thing.height * self.size / 2, 0.15)

    def moving(self, move=None):
        """The parts that change, for the patch around them. A blink or a mouth touches only the face."""
        if move is not None and set(move) <= {"mouth", "blink"}:
            face = self.figure.face if self.person else self.thing.face
            return [p for p in face.parts if p is not None]
        if self.person and move is not None and not move.get("up") and set(move) <= {"head", "look", "mouth"}:
            return kit.family(self.figure.head)
        return kit.family(self.handle)


class Scene:
    def __init__(self, form, cast, width, height):
        self.scene = kit.fresh()
        self.form, self.width, self.height = form, width, height
        kit.seed(4)
        self.place = form.get("place") if form.get("place") in places.PLACES else "plain"
        self.time = form.get("time") if form.get("time") in places.TIMES else "day"
        self.weather = form.get("weather") or "clear"
        places.build(self.place, self.time, self.weather, form.get("set"))
        self.actors, self.props = [Actor(f, cast) for f in form.get("people") or []], []
        self._put(form.get("things") or [], cast)
        self._row()
        self.names = {a.name: a for a in self.actors}
        self._face_each_other()
        light = form.get("light") if form.get("light") in places.BRIGHT else "natural"
        if light == "natural" and self.time == "night" and places.PLACES[self.place][1]:
            light = "lamp"
        self.light = light
        focus = self._focus()
        places.lights(self.place, self.time, light, tuple(focus))
        self._camera(form.get("shot") or "wide", form.get("angle") or "eye")
        self._render_setup()

    # ---------------------------------------------------------- arranging

    def _put(self, forms, cast):
        self.on_table = [f for f in forms if f.get("at") == "table"]
        self.table = None
        if self.on_table:
            self.table = things.Thing("table")
        for form in forms:
            name = form.get("what")
            if name not in things.THINGS:
                continue
            thing = things.Thing(name, form.get("colour") or "", bool(form.get("on", name in things.BURNING)), face=form.get("face"), tall=form.get("tall"), state=form.get("state"))
            thing.form, thing.size = form, float(form.get("size") or 1.0) * (1.25 if form.get("at") == "table" and thing.height < 0.7 else 1.0)
            thing.handle.scale = (thing.size,) * 3
            self.props.append(thing)

    def _small_stage(self):
        """Only small things play here: they stand on a table, so that the picture is not mostly floor."""
        inside = self.place != "plain" and places.PLACES[self.place][1]
        small = lambda t: t.height * t.size <= 2.1 and t.name not in things.FLOOR
        everything = [a.thing for a in self.actors if not a.person] + [p for p in self.props if p.form.get("at") not in ("back", "sky")]
        for actor in self.actors:
            if not actor.person:
                actor.thing.size = actor.size
        return inside and everything and not self.table and not any(a.person for a in self.actors) and all(small(t) for t in everything)

    def _row(self):
        """Everybody next to each other without touching, the small things in front."""
        self.ground = 0.0
        if self._small_stage():
            self.ground = 1.25
            kit.box((7.0, 2.3, 0.14), (0, -0.35, 1.18), kit.wood(1.25), 0.04)
            for x in (-3.2, 3.2):
                kit.rod(0.09, 1.12, (x, -1.2, 0.56), kit.wood(1.25))
        order = {"left": 0, "": 1, "center": 1, "right": 2}
        row = sorted(self.actors, key=lambda a: order.get(a.form.get("at") or "", 1))
        beside = [p for p in self.props if p.form.get("at") in ("left", "right")]
        deep = 0.55 if self.table else 0.0
        bpy.context.view_layer.update()
        widths = [a.wide() for a in row]
        gap = 0.10
        total = sum(widths) + gap * max(len(row) - 1, 0)
        x = -total / 2
        for actor, width in zip(row, widths):
            actor.home = Vector((x + width / 2, deep + (0.0 if actor.person else -0.1), 0))
            actor.turn = float(actor.form.get("turn") or 0.0)
            x += width + gap
        if len(row) == 1 and row[0].form.get("at") in ("left", "right"):
            row[0].home.x = -0.75 if row[0].form["at"] == "left" else 0.75
        edge = {"left": -total / 2, "right": total / 2}
        for prop in beside:
            side, small = prop.form["at"], prop.height * prop.size < 1.0
            wide = self._width(prop.handle)
            shift = wide / 2 * (0.75 if small else 1.0) + (0.02 if small else 0.15)
            place = edge[side] + (-shift if side == "left" else shift)
            if not row:
                place = (-1 if side == "left" else 1) * max(wide / 2 + 0.1, 0.5)
            prop.handle.location = (place * 0.85, -0.75 if small else 0.35, 0)
            edge[side] += -wide * 0.9 if side == "left" else wide * 0.9
        front = [p for p in self.props if p.form.get("at") in ("front", None, "", "center")]
        spread = sum(self._width(p.handle) + 0.15 for p in front)
        x = -spread / 2
        for prop in front:
            wide = self._width(prop.handle) + 0.15
            seated = any(a.person and a.figure.base == "floor" for a in self.actors)
            prop.handle.location = (x + wide / 2, (-1.75 if seated else -1.25) if self.actors else 0, 0)
            x += wide
        for n, prop in enumerate([p for p in self.props if p.form.get("at") == "back"]):
            prop.handle.location = ((-1) ** n * (0.9 + 0.8 * (n // 2)) if n or self.actors else 0, 1.6, 0)
        for n, prop in enumerate([p for p in self.props if p.form.get("at") == "sky"]):
            prop.handle.location = (0.9 - 1.7 * n, 0.8, 3.6 + 0.4 * n)
        if self.table:
            self.table.handle.location = (0, -0.85, 0)
            wide = max(sum(self._width(p.handle) + 0.12 for p in self.props if p.form.get("at") == "table"), 0.1)
            self.table.handle.scale = (max(1.0, (wide + 0.4) / 2.3), 1, 1)
            x = -wide / 2
            for prop in (p for p in self.props if p.form.get("at") == "table"):
                w = self._width(prop.handle) + 0.12
                prop.handle.location = (x + w / 2, -0.95, 1.12)
                if prop.name == "laptop" and self.actors and not prop.form.get("face"):
                    prop.handle.rotation_euler = (0, 0, math.pi)
                x += w
        for thing in [p.handle for p in self.props] if self.ground else []:
            thing.location.z += self.ground
        for actor in self.actors:
            actor.home.z = self.ground
            actor.apply(actor.form)
            if actor.person and actor.figure.base == "seat":
                seat = things.Thing("chair")
                seat.handle.location = actor.home + Vector((0, 0.08, 0))
                seat.handle.scale = (1.0, 1.0, (actor.figure.hip + actor.figure.lift - 0.12) / 0.77)
                seat.handle.rotation_euler = (0, 0, actor.turn)
        bpy.context.view_layer.update()

    @staticmethod
    def _width(handle):
        bpy.context.view_layer.update()
        xs = [(part.matrix_world @ Vector(v)).x for part in kit.family(handle) if part.type == "MESH" and not part.hide_render for v in part.bound_box]
        return max(xs) - min(xs) if xs else 0.5

    def _face_each_other(self):
        """Somebody who looks at somebody turns the head there, and a little of the body too."""
        spots = {**{a.name: a.home for a in self.actors}, **{p.name: p.handle.location for p in self.props}}
        for actor in self.actors:
            for state in [actor.form, *[c for c in [self._later(actor)] if c]]:
                target = state.get("look")
                if target in spots and target != actor.name:
                    other = self.names.get(target)
                    away = Vector(spots[target]) - actor.home
                    eye = actor.head()[0].z
                    aim = other.head()[0].z if other else spots[target].z + 0.3
                    side = max(-1.0, min(1.0, away.x / 1.6)) if abs(away.x) > 0.25 else 0.0
                    actor.towards = (side, max(-1.0, min(0.8, (aim - eye) / 1.4)))
                    if state is actor.form and not actor.form.get("turn"):
                        actor.turn = side * 0.42
            actor.apply(actor.form)
        bpy.context.view_layer.update()

    def _later(self, actor):
        then = self.form.get("then") or {}
        change = next((c for c in then.get("people") or [] if c.get("who") == actor.name), None)
        return {**actor.form, **change} if change else None

    # ---------------------------------------------------------- the camera

    def _focus(self):
        name = self.form.get("focus")
        if name in self.names:
            return self.names[name].head()[0]
        for prop in self.props:
            if prop.name == name:
                return prop.handle.location + Vector((0, 0, prop.height * prop.size / 2))
        if self.actors:
            return sum((a.head()[0] for a in self.actors), Vector()) / len(self.actors)
        if self.props:
            return self.props[0].handle.location + Vector((0, 0, self.props[0].height * self.props[0].size / 2))
        return Vector((0, 0, 1.6))

    def _actor_span(self, actor):
        """Horizontal and vertical bounds of an actor, expanded to include any visible held prop."""
        w = actor.wide() / 2
        left, right, low, high = actor.home.x - w, actor.home.x + w, actor.home.z, actor.home.z + actor.tall()
        if actor.person and actor.held:
            shapes = bpy.context.evaluated_depsgraph_get()
            for thing in actor.held.values():
                for part in kit.family(thing.handle):
                    if part.type in ("MESH", "CURVE") and not part.hide_render:
                        for c in kit.corners(part, shapes):
                            left, right = min(left, c.x), max(right, c.x)
                            low, high = min(low, c.z), max(high, c.z)
        return (left, right, low, high)

    def _camera(self, shot, angle):
        ratio = self.width / self.height
        name = self.form.get("focus")
        actor = self.names.get(name) or (self.actors[0] if len(self.actors) == 1 else None)
        prop = next((p for p in self.props if p.name == name), None)
        bpy.context.view_layer.update()
        spans = [self._actor_span(a) for a in self.actors]
        for p in self.props:
            if p.form.get("at") != "back":
                w, at = self._width(p.handle) / 2, p.handle.location
                spans.append((at.x - w, at.x + w, at.z, at.z + p.height * p.size))
        left, right, low, high = (min(s[0] for s in spans), max(s[1] for s in spans), min(s[2] for s in spans), max(s[3] for s in spans)) if spans else (-2, 2, 0, 4)
        centre, y, front = Vector(((left + right) / 2, 0, 0)), 0.0, 0.5
        single_actor = actor if (actor and (len(self.actors) <= 1 or shot in ("close", "extreme"))) else None
        if shot in ("close", "extreme", "medium", "full") and (single_actor or (prop and not actor)):
            if prop and not single_actor:
                at, tall = prop.handle.location, prop.height * prop.size
                centre, y = Vector((at.x, 0, 0)), at.y
                half = {"close": 0.72, "extreme": 0.5, "medium": 1.3, "full": 1.0}[shot] * max(tall, self._width(prop.handle) / 1.0)
                middle = at.z + tall / 2
                size = 2 * half
            else:
                actor = single_actor
                spot, half = actor.head()
                centre, y = Vector((spot.x, 0, 0)), actor.home.y
                front = 0.58 if actor.person else (things.THINGS[actor.thing.name][2] or (0, 0.3, 0))[1] or 0.42
                front *= 1.0 if actor.person else actor.size
                if front > 0.62:                                 # the face of a cow is far in front of its middle: measure from there
                    y, front = y - front * 0.92, front * 0.08
                narrow = 0 if actor.person else actor.thing.face_size * actor.size * 0.82 / ratio if actor.thing.face else 0
                whole = 0 if actor.person or actor.tall() > 2.3 else max(actor.tall() * 1.28, actor.wide() * 1.12 / ratio)  # a small thing is shown whole
                if shot == "full":
                    size, middle = max(actor.tall() * 1.42, actor.wide() * 1.18 / ratio), actor.home.z + actor.tall() * 0.46
                elif shot == "medium":
                    size, middle = max(half * 5.0, whole * 1.35), actor.home.z + actor.tall() * 0.42 if whole else spot.z - half * 0.95
                elif shot == "close":
                    round_ = 0 if actor.person or whole else min(2.04 * things.ROUND.get(actor.thing.name, 0) * actor.size / ratio, actor.tall())  # the whole head of a large one
                    wide_face = 0 if actor.person or whole else max(actor.thing.face_size * actor.size * 1.48 / ratio, actor.wide() * 0.92 / ratio) if actor.thing.face else 0
                    close_scale = 3.45 if angle == "low" else 3.25
                    size, middle = max(half * close_scale, whole, round_, wide_face), actor.home.z + actor.tall() * 0.45 if whole else spot.z - half * (0.12 if angle == "low" else 0.30)
                else:
                    size, middle = max(half * 1.75, narrow), spot.z - half * 0.05
        elif shot in ("close", "extreme", "medium") and len(self.actors) > 1:  # together: all faces and held props
            heads = [a.head() for a in self.actors]
            a, b = min(h[0].x - h[1] for h in heads), max(h[0].x + h[1] for h in heads)
            actor_spans = [self._actor_span(act) for act in self.actors]
            a_left, a_right = min(s[0] for s in actor_spans), max(s[1] for s in actor_spans)
            top, bottom = max(h[0].z + h[1] for h in heads), min(h[0].z - h[1] for h in heads)
            centre = Vector(((a_left + a_right) / 2, 0, 0))
            size = max((b - a) * 1.12 / ratio, (a_right - a_left) * 1.08 / ratio, (right - left) * 1.05 / ratio if self.ground else 0, (top - bottom) * 1.9)
            middle = (top + bottom) / 2 - size * 0.08
        else:
            size = max((right - left) * 1.14 / ratio, (high - low) * 1.55, 2.4 if self.ground else 3.4)
            middle = low + (high - low) * 0.5 + size * 0.05
            if shot == "far":
                size, middle = size * 1.5, middle + size * 0.12
        away = size / SPREAD
        tilt, side = {"low": (-10, 0), "high": (27, 0), "top": (62, 0), "left": (3, -27), "right": (3, 27)}.get(angle, (3.5, 0))
        aim = Vector((centre.x, y, middle))
        tilt, side = math.radians(tilt), math.radians(side)
        eye = aim + Vector((away * math.cos(tilt) * math.sin(side), -away * math.cos(tilt) * math.cos(side), away * math.sin(tilt)))
        eye.z = max(eye.z, 0.16)
        lens = bpy.data.cameras.new("camera")
        lens.sensor_fit, lens.sensor_height, lens.sensor_width, lens.lens = "VERTICAL", SENSOR, SENSOR, LENS
        lens.clip_end = 300
        self.eye = kit._aim(kit._link(bpy.data.objects.new("camera", lens)), eye, aim)
        self.scene.camera = self.eye
        self.sharp = max((aim - eye).length - front, 0.3)
        lens.dof.use_dof, lens.dof.focus_distance = True, self.sharp
        lens.dof.aperture_fstop = {"extreme": 2.4, "close": 2.0, "medium": 2.2, "full": 2.8}.get(shot, 3.6) * min(max(away / 5.0, 0.35), 1.6)

    # ---------------------------------------------------------- rendering

    def _render_setup(self, engine="cycles"):
        scene = self.scene
        self.engine = "eevee" if engine == "eevee" else "cycles"
        if self.engine == "eevee":
            scene.render.engine = "BLENDER_EEVEE"
            ev = scene.eevee
            ev.taa_render_samples = 12
            ev.use_shadows = True
            ev.use_raytracing = False
            ev.shadow_ray_count = 1
            ev.shadow_step_count = 4
        else:
            scene.render.engine = "CYCLES"
            scene.cycles.use_denoising, scene.cycles.max_bounces = True, 4
            scene.cycles.diffuse_bounces, scene.cycles.glossy_bounces = 2, 2
            scene.cycles.transmission_bounces, scene.cycles.transparent_max_bounces = 4, 4
            scene.cycles.volume_bounces = 0
            scene.cycles.caustics_reflective = scene.cycles.caustics_refractive = False
            scene.cycles.use_adaptive_sampling, scene.cycles.adaptive_threshold = True, 0.05
            scene.cycles.sample_clamp_indirect = 6
        scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = self.width, self.height, 100
        scene.render.use_persistent_data = True
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.compression = 1

    def _shoot(self, path, samples, part=None, percent=100):
        render = self.scene.render
        if getattr(self, "engine", "cycles") == "eevee":
            self.scene.eevee.taa_render_samples = min(max(samples, 4), 12)
        else:
            self.scene.cycles.samples = samples
        render.resolution_percentage = percent
        render.use_border = render.use_crop_to_border = part is not None
        if part is not None:
            render.border_min_x, render.border_max_x, render.border_min_y, render.border_max_y = part
        render.filepath = str(path)
        bpy.ops.render.render(write_still=True)

    @staticmethod
    def _read(path):
        image = bpy.data.images.load(str(path))
        image.colorspace_settings.name = "Non-Color"
        wide, tall = image.size
        data = np.empty(wide * tall * 4, np.float32)
        image.pixels.foreach_get(data)
        bpy.data.images.remove(image)
        return data.reshape(tall, wide, 4)[::-1, :, :3]

    def expose(self, folder, limit=2):
        """Look at a tiny version first and set the brightness, so that no scene is too dark or washed out."""
        goal = places.BRIGHT[self.light]
        if self.time == "evening" and self.light == "natural":
            goal *= 0.90
        if self.time == "night" and self.light == "natural":
            goal *= 0.70
        percent = max(round(9600 / self.width), 5)
        is_cycles = getattr(self, "engine", "cycles") != "eevee"
        prev_denoise = self.scene.cycles.use_denoising if is_cycles else False
        if is_cycles:
            self.scene.cycles.use_denoising = False
        tiny_samples = 5 if is_cycles else 8
        try:
            for _ in range(max(limit, 1)):
                self._shoot(folder / "tiny.png", tiny_samples, percent=percent)
                small = self._read(folder / "tiny.png")
                light = small @ np.array((0.2126, 0.7152, 0.0722), np.float32)
                weights = np.ones_like(light)
                rows, columns = light.shape
                weights[int(rows * 0.18):int(rows * 0.82), int(columns * 0.12):int(columns * 0.88)] = 3
                order = np.argsort(light, axis=None)
                share = np.cumsum(weights.ravel()[order])
                level = float(light.ravel()[order][np.searchsorted(share, 0.80 * share[-1])])
                off = math.log2(max(goal, 0.02) / max(level, 0.004)) * 1.5
                if abs(off) < 0.12:
                    break
                self.scene.view_settings.exposure += max(min(off, 2.5), -2.5)
        finally:
            if is_cycles:
                self.scene.cycles.use_denoising = prev_denoise

    def _shoot_with_depth(self, folder, samples):
        """Render base.png and extract near.png from the same pass via Blender 5 compositor Z output when supported."""
        near_path = folder / "near.png"
        near_path.unlink(missing_ok=True)
        layer = self.scene.view_layers[0]
        if not hasattr(self.scene, "compositing_node_group") or not hasattr(layer, "use_pass_z"):
            self._shoot(folder / "base.png", samples)
            return False
        tmp_dir = folder / "_depth_tmp"
        if tmp_dir.exists():
            import shutil
            shutil.rmtree(tmp_dir, ignore_errors=True)
        tmp_dir.mkdir(parents=True, exist_ok=True)
        ng = None
        prev_z = layer.use_pass_z
        prev_ng = self.scene.compositing_node_group
        try:
            layer.use_pass_z = True
            ng = bpy.data.node_groups.new("reel_depth_comp", "CompositorNodeTree")
            ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            self.scene.compositing_node_group = ng
            rl = ng.nodes.new("CompositorNodeRLayers")
            go = ng.nodes.new("NodeGroupOutput")
            ng.links.new(rl.outputs["Image"], go.inputs["Image"])
            div = ng.nodes.new("ShaderNodeMath")
            div.operation = "DIVIDE"
            div.use_clamp = True
            div.inputs[0].default_value = self.sharp * 0.60
            fo = ng.nodes.new("CompositorNodeOutputFile")
            fo.directory = str(tmp_dir)
            fo.file_name = "near"
            if hasattr(fo.format, "media_type"):
                fo.format.media_type = "IMAGE"
            fo.format.file_format = "PNG"
            fo.format.color_mode = "RGB"
            fo.format.color_management = "OVERRIDE"
            fo.format.display_settings.display_device = "sRGB"
            fo.format.view_settings.view_transform = "Raw"
            fo.format.view_settings.look = "None"
            fo.format.view_settings.exposure = 0.0
            fo.file_output_items.new("FLOAT", "d")
            ng.links.new(rl.outputs["Depth"], div.inputs[1])
            ng.links.new(div.outputs["Value"], fo.inputs["d"])
            self._shoot(folder / "base.png", samples)
            found = sorted(tmp_dir.glob("*.png"))
            if found and (folder / "base.png").is_file():
                found[0].replace(near_path)
                return True
        except Exception as exc:
            import sys
            print(f"reel-studio depth compositor fallback: {type(exc).__name__}: {exc}", file=sys.stderr)
        finally:
            self.scene.compositing_node_group = prev_ng
            layer.use_pass_z = prev_z
            if ng is not None:
                bpy.data.node_groups.remove(ng, do_unlink=True)
            import shutil
            shutil.rmtree(tmp_dir, ignore_errors=True)
        return False

    def depth(self, path):
        """How near everything is, for the camera move: white is near, black is far."""
        material = bpy.data.materials.new("depth")
        material.use_nodes = True
        nodes, links = material.node_tree.nodes, material.node_tree.links
        nodes.clear()
        out, light, far, scale = (nodes.new(n) for n in ("ShaderNodeOutputMaterial", "ShaderNodeEmission", "ShaderNodeCameraData", "ShaderNodeMath"))
        scale.operation, scale.inputs[0].default_value = "DIVIDE", self.sharp * 0.60
        links.new(far.outputs["View Z Depth"], scale.inputs[1])
        links.new(scale.outputs[0], light.inputs[0])
        links.new(light.outputs[0], out.inputs[0])
        layer, view = self.scene.view_layers[0], self.scene.view_settings
        kept = view.view_transform, view.look, view.exposure
        view.view_transform, view.look, view.exposure = "Raw", "None", 0
        layer.material_override = material
        is_cycles = getattr(self, "engine", "cycles") != "eevee"
        self.scene.camera.data.dof.use_dof = False
        if is_cycles:
            self.scene.cycles.use_denoising = False
        self._shoot(path, 2 if is_cycles else 1, percent=50)
        layer.material_override = None
        self.scene.camera.data.dof.use_dof = True
        if is_cycles:
            self.scene.cycles.use_denoising = True
        view.view_transform, view.look, view.exposure = kept

    def _corners(self, parts):
        out = []
        shapes = bpy.context.evaluated_depsgraph_get()
        for part in parts:
            if part.type in ("MESH", "CURVE") and not part.hide_render:
                out += [world_to_camera_view(self.scene, self.eye, c) for c in kit.corners(part, shapes)]
        return out

    def area(self, corners, margin=0.018):
        """The part of the picture around some things: left, right, bottom, top, each from 0 to 1."""
        xs, ys = [c.x for c in corners], [c.y for c in corners]
        part = [max(min(xs) - margin / (self.width / self.height), 0), min(max(xs) + margin / (self.width / self.height), 1), max(min(ys) - margin, 0), min(max(ys) + margin, 1)]
        return part if part[1] - part[0] > 0.01 and part[3] - part[2] > 0.01 else None

    def visibility(self):
        """Normalized camera-space bounding boxes (left, right, bottom, top) for each actor face and visible held prop."""
        bpy.context.view_layer.update()
        actors, held = {}, {}
        for actor in self.actors:
            face = actor.figure.face if actor.person else actor.thing.face
            if face:
                corners = self._corners([p for p in face.parts if p is not None and not p.hide_render])
                corners = [c for c in corners if c.z > 0]
                if corners:
                    actors[actor.name] = (min(c.x for c in corners), max(c.x for c in corners), min(c.y for c in corners), max(c.y for c in corners))
            if actor.person and actor.held:
                for prop_name, thing in actor.held.items():
                    parts = [p for p in kit.family(thing.handle) if p.type in ("MESH", "CURVE") and not p.hide_render]
                    corners = [c for c in self._corners(parts) if c.z > 0]
                    if corners:
                        held[f"{actor.name}:{prop_name}"] = (min(c.x for c in corners), max(c.x for c in corners), min(c.y for c in corners), max(c.y for c in corners))
        return {"actors": actors, "held": held}

    def spot(self, point):
        at = world_to_camera_view(self.scene, self.eye, Vector(point))
        return at.x, 1 - at.y

    def flames(self):
        """Where flames burn, so that the studio can let them dance: foot x, foot y and height in the picture."""
        out = []
        for thing in bpy.data.objects:
            if thing.get("flame") and not thing.hide_render:
                foot, tip = self.spot(thing.matrix_world @ Vector((0, 0, 0.02))), self.spot(thing.matrix_world @ Vector((0, 0, 0.36)))
                if 0 < foot[0] < 1 and 0 < foot[1] < 1.1:
                    out.append([round(foot[0], 4), round(foot[1], 4), round(foot[1] - tip[1], 4)])
        return out

    def patch(self, folder, name, samples, corners, changes):
        """Render only what changed. `changes` sets the new state; returns the patch or None."""
        changes()
        bpy.context.view_layer.update()
        part = self.area(corners + self._corners(self._watch))
        if part is None:
            return None
        self._shoot(folder / f"{name}.png", samples, part)
        return {"file": f"{name}.png", "at": [round(part[0] * self.width), round((1 - part[3]) * self.height)]}

    def still(self, folder, samples):
        """Only the first picture, for a quick look."""
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.expose(folder)
        self._shoot(folder / "base.png", samples)

    def film(self, folder, samples, tell):
        """All pictures of the scene. Returns what the studio needs to play them."""
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.expose(folder)
        got_depth = self._shoot_with_depth(folder, samples)
        tell()
        if not got_depth:
            if not (folder / "base.png").is_file():
                self._shoot(folder / "base.png", samples)
            self.depth(folder / "near.png")
        result = {"size": [self.width, self.height], "base": "base.png", "near": "near.png", "flames": self.flames(), "light": self.light, "weather": self.weather, "inside": places.PLACES[self.place][1], "actors": [], "then": None}
        for number, actor in enumerate(self.actors):
            result["actors"].append(self._act(folder, f"a{number}", samples, actor, actor.form))
            for wish, leaving in (("enters", False), ("leaves", True)):
                if actor.form.get(wish):
                    walked = self._walk(folder, f"a{number}-{wish}", samples, actor, actor.form, actor.form[wish], leaving, tell)
                    if walked:
                        result["actors"][-1][wish] = walked
            tell()
        then = self.form.get("then")
        if then:
            result["then"] = self._change(folder, samples, then, tell, previous_actors=result["actors"])
        return result

    def _act(self, folder, name, samples, actor, form):
        """The patches of one actor: closed eyes and the pictures of a movement."""
        out = {"who": actor.name, "blink": None, "move": [], "order": ""}
        face = actor.figure.face if actor.person else actor.thing.face
        mood = form.get("face") or "calm"
        patch_samples = max(samples // 2, 12) if samples > 12 else samples
        if face and people.FACES.get(mood, ("open",))[0] in ("open", "wide", "half"):
            self._watch = actor.moving({"blink": 1})
            before = self._corners(self._watch)
            out["blink"] = self.patch(folder, f"{name}-blink", patch_samples, before, lambda: actor.apply(form, blink=True))
            actor.apply(form)
        steps, order = (SPEAK, "voice") if form.get("speaks") else MOVES.get(form.get("does") or "", ([], ""))
        out["order"] = order
        for n, move in enumerate(steps):
            self._watch = actor.moving(move)
            before = self._corners(self._watch)
            picture = self.patch(folder, f"{name}-move{n}", patch_samples, before, lambda move=move: actor.apply(form, move=move))
            if picture or order == "voice":                       # here every place in the list has its meaning
                out["move"].append(picture)
            actor.apply(form)
        bpy.context.view_layer.update()
        return out

    def _walk(self, folder, name, samples, actor, form, how, leaving, tell):
        """Somebody comes in or goes out on foot. The picture without them, and one small picture for every moment."""
        run, sides = how == "run", {"left": -1, "right": 1}
        side = sides.get(form.get("at") or "", 1 if leaving else -1)
        parts = [p for p in kit.family(actor.handle)]
        home, turn = actor.home.copy(), actor.turn
        self._watch = parts
        here = self._corners(parts)
        shown = {p: p.hide_render for p in parts}
        for p in parts:
            p.hide_render = True
        def around(corners):                                     # with its shadow, which falls to the right
            spot = self.area(corners, 0.03)
            return spot and [max(spot[0] - 0.04, 0), min(spot[1] + 0.22, 1), max(spot[2] - 0.07, 0), min(spot[3] + 0.03, 1)]
        area = around(here)
        if area is None:
            for p, hidden in shown.items():
                p.hide_render = hidden
            return None
        self._shoot(folder / f"{name}-bare.png", samples, area)
        out = {"bare": {"file": f"{name}-bare.png", "at": [round(area[0] * self.width), round((1 - area[3]) * self.height)]}, "steps": [], "rate": RATE, "leaving": leaving}
        for p, hidden in shown.items():
            p.hide_render = hidden
        going = {k: v for k, v in form.items() if k not in ("does",)} | ({"pose": "hold" if form.get("holds") else "stand"} if actor.person else {}) | {"look": "camera"}
        towards = side if leaving else -side                     # 1: they go to the right of the picture
        if actor.person:
            pace = (1.65 if run else 1.10) * (1.0 if actor.figure.adult else 1.35)       # double steps in a second
            speed = 4 * actor.figure.reach(run) * pace
        else:
            pace, speed = 2.6, 3.6 if run else 2.3
        rolls = not actor.person and (actor.kind in things.FLOOR or actor.wide() > actor.tall() * 1.3)

        def place(away, seconds):
            actor.home.x = home.x + side * away
            if actor.person:
                actor.turn = towards * 1.05
                actor.apply(going, move={"stride": (2 * math.pi * pace * seconds) % (2 * math.pi), "run": run})
            else:
                hop = 0 if rolls else abs(math.sin(math.pi * pace * seconds))
                actor.turn = towards * (0.55 if rolls else 0.30)
                actor.apply(going, move={"up": 0.012 * math.sin(40 * seconds) if rolls else 0.20 * hop * min(actor.size, 1.3), "head": (0, 0, 0 if rolls else -towards * 0.10 * hop)})
            bpy.context.view_layer.update()

        far = 0.0
        while far < 9:                                           # from where nothing of them is in the picture
            far += 0.12
            place(far, 0)
            spots = self._corners(kit.family(actor.handle))
            if min(c.x for c in spots) > 1.01 or max(c.x for c in spots) < -0.01:
                break
        walk_samples = max(samples * 3 // 7, 12) if samples > 12 else samples
        count = min(max(round(far / speed * RATE), 5), 30)
        for k in range(count):
            part = (k + 1) / count if leaving else k / count
            place(far * part if leaving else far * (1 - part), k / RATE)
            spot = around(self._corners(kit.family(actor.handle)))
            if spot is None:
                out["steps"].append(None)
                continue
            self._shoot(folder / f"{name}-{k}.png", walk_samples, spot)
            out["steps"].append({"file": f"{name}-{k}.png", "at": [round(spot[0] * self.width), round((1 - spot[3]) * self.height)]})
            tell()
        actor.home, actor.turn = home, turn
        actor.apply(form)
        bpy.context.view_layer.update()
        return out

    def _collect_prop_states(self, then):
        """Merge open/closed targets from both then.things[].state and then.people[].action=open|close."""
        prop_states = {t.get("what"): t.get("state") for t in then.get("things") or [] if t.get("state") in ("open", "closed")}
        for change in then.get("people") or []:
            action = str(change.get("action") or "").strip().lower()
            if action not in ("open", "close"):
                continue
            who = change.get("who")
            actor = self.names.get(who)
            if not actor:
                continue
            prop_name = str(change.get("target") or change.get("holds") or actor.form.get("holds") or "").strip().lower()
            if not prop_name or prop_name not in things.OPENABLE:
                raise ValueError(f"{who}: action {action!r} requires an openable target ({', '.join(things.OPENABLE)}), got {prop_name!r}.")
            target_obj = actor.held.get(prop_name) if actor.person else None
            if target_obj is None:
                target_obj = next((p for p in self.props if p.name == prop_name), None)
            if target_obj is None:
                raise ValueError(f"{who}: action {action!r} target {prop_name!r} is not present in the scene.")
            prop_states[prop_name] = "open" if action == "open" else "closed"
        return prop_states

    def _find_openable_props(self, prop_states):
        """Return matching openable Thing instances from both scene props and actors' held objects."""
        found = []
        seen = set()
        for p in self.props:
            if p.name in prop_states and p.name in things.OPENABLE and id(p) not in seen:
                found.append(p)
                seen.add(id(p))
        for actor in self.actors:
            if not actor.person:
                continue
            for prop_name, obj in actor.held.items():
                if prop_name in prop_states and prop_name in things.OPENABLE and id(obj) not in seen:
                    found.append(obj)
                    seen.add(id(obj))
        return found

    def _assert_ownership_invariant(self, expected_objs=()):
        """Verify every physical prop instance has exactly one authoritative state:
        either held by exactly one actor OR detached in self.props, never both,
        and never orphaned if listed in `expected_objs`."""
        seen_ids = {}
        for actor in self.actors:
            if not actor.person:
                continue
            for prop_name, obj in actor.held.items():
                oid = id(obj)
                if oid in seen_ids:
                    raise AssertionError(f"Ownership invariant violated: {prop_name!r} held by both {seen_ids[oid]} and {actor.name}.")
                seen_ids[oid] = f"held:{actor.name}"
                if obj.handle.parent is not actor.handle:
                    raise AssertionError(f"Parent invariant violated: {actor.name}'s held {prop_name!r} is not parented to {actor.name}'s handle.")
        for obj in self.props:
            oid = id(obj)
            if oid in seen_ids:
                raise AssertionError(f"Ownership invariant violated: {obj.name!r} is both {seen_ids[oid]} and in scene.props.")
            seen_ids[oid] = f"prop:{obj.name}"
        for obj in expected_objs:
            if id(obj) not in seen_ids:
                raise AssertionError(f"Ownership invariant violated: prop {obj.name!r} lost custody (neither held nor in scene.props).")

    def _finalize_interaction(self, spec, later):
        """Apply authoritative final parenting, ownership, and actor state after an interaction completes."""
        action = spec["action"]
        prop_name = spec["prop"]
        obj = spec["obj"]
        giver = spec["actor"]
        receiver = spec.get("receiver")
        # Clear any stale duplicate reference across all actors and loose props first.
        for a in self.actors:
            if a.person and a.held.get(prop_name) is obj:
                a.held.pop(prop_name, None)
                a._detached.add(prop_name)
                astate = dict(later.get(a.name, a.form))
                if astate.get("holds") == prop_name:
                    astate["holds"] = ""
                    later[a.name] = astate
        while obj in self.props:
            self.props.remove(obj)

        if action in ("drop", "put_down"):
            obj.handle.parent = None
            obj.handle.location = spec["end"].copy()
            if action == "drop":
                obj.handle.rotation_euler = (0.35, 0.0, 0.0)
            self.props.append(obj)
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

    def ownership(self):
        """Return authoritative ownership mapping for debugging and verification."""
        return {
            "held": {a.name: sorted(a.held.keys()) for a in self.actors if a.person and a.held},
            "props": [p.name for p in self.props],
            "parents": {p.name: (p.handle.parent.name if p.handle.parent else None) for p in self.props},
            "held_parents": {f"{a.name}:{k}": (v.handle.parent.name if v.handle.parent else None) for a in self.actors if a.person for k, v in a.held.items()},
        }

    def _change(self, folder, samples, then, tell, previous_actors=None):
        """What is different in the second half of the scene: supports mixed lighting, switches, open/close, poses, and interactions."""
        out = {"full": None, "steps": [], "actors": [], "flames": None}
        later = {a.name: dict(self._later(a) or a.form) for a in self.actors}
        new_light = then.get("light") in places.BRIGHT and then["light"] != self.light
        lit = {t.get("what"): t.get("on") for t in then.get("things") or [] if "on" in t}
        prop_states = self._collect_prop_states(then)
        switched = any(later[a.name].get("on") is not None and later[a.name].get("on") != a.form.get("on") for a in self.actors)
        if new_light or lit or switched:
            # Capture settings from self.scene BEFORE Scene(...) calls kit.fresh() and invalidates self.scene.
            prev_engine = getattr(self, "engine", "cycles")
            prev_device = self.scene.cycles.device if prev_engine == "cycles" else None
            prev_denoise_gpu = self.scene.cycles.denoising_use_gpu if prev_engine == "cycles" else False
            prev_exposure = self.scene.view_settings.exposure
            # Preserve pre-interaction ownership when building `again` so interactions execute from the true start state.
            start_people = []
            for a in self.actors:
                sp = dict(later[a.name])
                if a.person:
                    sp["holds"] = a.form.get("holds") or ""
                start_people.append(sp)
            # Build updated things list preserving BOTH `on` and `state` values.
            next_things = []
            for t in self.form.get("things") or []:
                nt = dict(t)
                if t.get("what") in lit:
                    nt["on"] = lit[t["what"]]
                if t.get("what") in prop_states:
                    nt["state"] = prop_states[t["what"]]
                next_things.append(nt)
            # Re-apply any interaction actions in a dedicated scene so light, prop states, and ownership ALL take effect.
            again = Scene({**self.form, "then": None, "light": then.get("light") or self.light, "people": start_people,
                           "things": next_things}, _Same(self.actors), self.width, self.height)
            again._render_setup(prev_engine)
            if prev_engine == "cycles":
                again.scene.cycles.device = prev_device
                again.scene.cycles.denoising_use_gpu = prev_denoise_gpu
            again_later = {a.name: dict(a.form) for a in again.actors}
            again_interactions = again._interaction_specs(then, again_later)
            for spec in again_interactions:
                again._step_interaction(spec, 1.0, 1.0)
                again._finalize_interaction(spec, again_later)
            for a in again.actors:
                if again_later[a.name] != a.form:
                    a.form = dict(again_later[a.name])
                    a.apply(again_later[a.name])
            for p in again._find_openable_props(prop_states):
                p.set_state(prop_states[p.name])
            again._assert_ownership_invariant([s["obj"] for s in again_interactions])
            again.scene.view_settings.exposure = prev_exposure
            again.expose(folder, limit=2)
            again._shoot(folder / "then.png", samples)
            tell()
            out.update(full="then.png", flames=again.flames(), light=again.light, ownership=again.ownership())
            for number, actor in enumerate(again.actors):
                out["actors"].append(again._act(folder, f"b{number}", samples, actor, again_later[actor.name]))
            return out
        moving = [a for a in self.actors if later[a.name] != a.form]
        state_props = self._find_openable_props(prop_states)
        interactions = self._interaction_specs(then, later)
        watch_extra = [part for p in state_props for part in kit.family(p.handle)] + [part for spec in interactions for part in kit.family(spec["obj"].handle)]
        patch_samples = max(samples // 2, 12) if samples > 12 else samples
        for step in range(1, STEPS + 1):
            t = step / STEPS
            eased = t * t * (3 - 2 * t)
            self._watch = [part for a in moving for part in a.moving()] + watch_extra
            before = self._corners(self._watch)

            def set_all(t=t, eased=eased):
                for a in moving:
                    a.apply(later[a.name], blend=a.form, t=eased)
                for p in state_props:
                    target = prop_states[p.name]
                    amt = eased if target == "open" else 1.0 - eased
                    p.set_state(target, amount=amt)
                for spec in interactions:
                    self._step_interaction(spec, t, eased)
            picture = self.patch(folder, f"then{step}", patch_samples, before + getattr(self, "_whole", []), set_all)
            self._whole = before + getattr(self, "_whole", [])
            if picture:
                out["steps"].append(picture)
        for p in state_props:
            p.set_state(prop_states[p.name])
        for spec in interactions:
            self._step_interaction(spec, 1.0, 1.0)
            self._finalize_interaction(spec, later)
        self._assert_ownership_invariant([s["obj"] for s in interactions])
        out["ownership"] = self.ownership()
        tell()
        for number, actor in enumerate(self.actors):
            state = later[actor.name]
            unchanged = state == actor.form and not interactions and not state_props
            if unchanged and previous_actors and number < len(previous_actors):
                prev = previous_actors[number]
                out["actors"].append({"who": prev["who"], "blink": prev["blink"], "move": list(prev["move"]), "order": prev["order"]})
                continue
            actor.form = dict(state)
            actor.apply(state)
            out["actors"].append(self._act(folder, f"b{number}", samples, actor, state))
        return out

    def _anchor_world(self, actor, key="hold_one_hand"):
        """World-space position of an actor's named interaction anchor."""
        bpy.context.view_layer.update()
        if actor.person:
            local = actor.figure.anchors().get(key, (0.0, -0.5, 1.0))
            return actor.handle.matrix_world @ Vector(local)
        return actor.home + Vector((0.0, -0.2, actor.tall() * 0.5))

    def _interaction_specs(self, then, later):
        """Prepare deterministic prop-transform specs for drop, pick_up, put_down, and pass actions.

        Enforces strict ownership (only the holder may drop, put_down, or pass a prop),
        rejects conflicting multiple actions on the same prop, and raises ValueError on invalid targets."""
        specs = []
        touched = {}
        for change in then.get("people") or []:
            action = str(change.get("action") or "").strip().lower()
            who = change.get("who")
            actor = self.names.get(who)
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
                for other in self.actors:
                    if other is not actor and other.person and prop_name in other.held:
                        obj = other.held[prop_name]
                        prev_owner = other
                        break
                if obj is None:
                    obj = next((p for p in self.props if p.name == prop_name), None)
                if obj is None:
                    raise ValueError(f"{who}: action {action!r} target prop {prop_name!r} was not found in scene or held objects.")
            # Validate receiver BEFORE detaching obj from its current parent so failed specs leave the scene untouched.
            receiver = None
            if action == "pass":
                target_name = str(change.get("to") or "").strip().lower()
                if target_name:
                    receiver = self.names.get(target_name)
                    if receiver is None or receiver is actor:
                        raise ValueError(f"{who}: action 'pass' receiver {target_name!r} is not another player in the scene.")
                else:
                    others = [a for a in self.actors if a is not actor]
                    if len(others) != 1:
                        raise ValueError(f"{who}: action 'pass' requires 'to' when there are {len(self.actors)} players in the scene.")
                    receiver = others[0]
                if not receiver.person:
                    raise ValueError(f"{who}: action 'pass' receiver {receiver.name!r} ({receiver.kind}) is non-human and cannot hold props.")
            touched[prop_name] = (who, action)
            bpy.context.view_layer.update()
            start = obj.handle.matrix_world.translation.copy()
            # Detach from parent while preserving world transform so interpolation is smooth.
            obj.handle.parent = None
            obj.handle.location = start
            if action == "drop":
                end = Vector((start.x, start.y, self.ground))
                arc = 0.0
            elif action == "put_down":
                surface_z = 1.12 + self.ground if self.table else self.ground
                surface_y = -0.95 if self.table else actor.home.y - 0.85
                end = Vector((actor.home.x, surface_y, surface_z))
                arc = 0.14
            elif action == "pick_up":
                end = self._anchor_world(actor, "hold_two_hand")
                arc = 0.18
            elif action == "pass":
                end = self._anchor_world(receiver, "hold_two_hand")
                arc = 0.32
            else:
                continue
            specs.append({"action": action, "prop": prop_name, "actor": actor, "prev_owner": prev_owner, "receiver": receiver, "obj": obj, "start": start, "end": end, "arc": arc})
        return specs

    @staticmethod
    def _step_interaction(spec, t, eased):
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


RATE = 12                       # pictures per second of a film, like real clay animation


class Film(Scene):
    """A part of the kind `film`: free Blender code that moves everything itself, one full picture after the other."""

    def __init__(self, form, cast, width, height):
        part = extra.FILMS.get(form["film"])
        if part is None:
            raise RuntimeError(f"parts/{form['film']}.py does not work: {extra.BROKEN.get(form['film'], 'it is not a film')}")
        self.scene, self.form, self.width, self.height = kit.fresh(), form, width, height
        kit.seed(4)
        self.place, self.time, self.light = getattr(part, "PLACE", "plain"), getattr(part, "TIME", "day"), getattr(part, "LIGHT", "natural")
        self.weather, self.frames = "clear", max(round(part.SECONDS * RATE), 2)
        self.scene.render.fps, self.scene.frame_start, self.scene.frame_end = RATE, 1, self.frames
        if self.place:
            places.PLACES[self.place][0](self.time, self.weather)
        self.move = part.build(form.get("text") or getattr(part, "TEXT", ""), form.get("colour") or "", self.frames)
        if self.scene.camera is None:
            kit.camera((0, -9, 2.4), (0, 0, 1.4))
        if self.light:
            places.lights(self.place or "plain", self.time, self.light, getattr(part, "LOOK_AT", (0, 0, 1.4)))
        else:
            self.light = "natural"  # the part has its own lamps
        self.poster = min(max(round(getattr(part, "POSTER", 0.8) * self.frames), 1), self.frames)
        self._render_setup()

    def go(self, frame):
        self.scene.frame_set(frame)
        if self.move:
            self.move((frame - 1) / max(self.frames - 1, 1))
        bpy.context.view_layer.update()

    def still(self, folder, samples, at=None):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        goal = self.poster if at is None else max(round(at * self.frames), 1)
        for frame in range(1, goal + 1):  # physics only works when no picture is left out
            self.go(frame)
        self.expose(folder)
        self._shoot(folder / "base.png", samples)

    def film(self, folder, samples, tell):
        folder = Path(folder)
        self.still(folder, samples)
        tell()
        names = []
        for frame in range(1, self.frames + 1):
            self.go(frame)
            names.append(f"film{frame:03d}.png")
            if not (folder / names[-1]).is_file():  # kept after a stop
                self._shoot(folder / "drawing.png", max(samples * 2 // 3, 8))
                (folder / "drawing.png").replace(folder / names[-1])
            tell()
        return {"film": True, "rate": RATE, "size": [self.width, self.height], "base": "base.png", "frames": names}


class _Same(dict):
    """The same looks for the same names when a scene is built a second time."""

    def __init__(self, actors):
        super().__init__({a.name: a.looks for a in actors})
