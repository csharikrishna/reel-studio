"""Builds objects and places from a recipe: a list of simple shapes, written as plain data.

A recipe can come from a language model. It holds only numbers, colours and names, so nothing it says is ever run as a
program. studio/builder.py checks every value before it arrives here."""
import math

import bpy
from mathutils import Vector

from . import kit, places, things
from .kit import ball, box, clay, glow, ring, rod, sheet, tube, turned
from .people import COLOURS

FINISH = {"clay": (0.75, 0.12, 0), "shiny": (0.25, 0.03, 0), "metal": (0.28, 0.04, 1), "cloth": (0.95, 0.35, 0), "rough": (0.95, 0.5, 0)}


def material(shape, colour=""):
    tone = shape.get("colour") or "grey"
    if tone == "main":
        tone = colour if colour in COLOURS else shape.get("main") or "red"
    rgb = COLOURS[tone] if isinstance(tone, str) and tone in COLOURS else tuple(tone) if not isinstance(tone, str) else COLOURS["grey"]
    finish = shape.get("finish") or "clay"
    if finish == "glow":
        return glow(rgb, 4.0)
    if finish == "glass":
        return clay(rgb, 0.06, 0, clear=0.55)
    rough, bump, metal = FINISH[finish]
    return clay(rgb, rough, bump, metal=metal)


def _one(shape, colour, side=1):
    """One shape; with side -1 its mirror image on the other side."""
    look, kind = material(shape, colour), shape["shape"]
    at = tuple(shape.get("at") or (0, 0, 0))
    turn = [math.radians(a) for a in shape.get("turn") or (0, 0, 0)]
    if side < 0:
        at, turn = (-at[0], at[1], at[2]), [turn[0], -turn[1], -turn[2]]
    if kind == "ball":
        size = shape["size"]
        return ball(1, at, look, tuple(v / 2 for v in size), turn)
    if kind == "box":
        return box(tuple(shape["size"]), at, look, min(shape.get("round", 0.04), min(shape["size"]) * 0.45), turn)
    if kind == "rod":
        return rod(shape["radius"], shape["length"], at, look, turn)
    if kind == "ring":
        return ring(shape["radius"], shape["width"], at, look, turn)
    if kind == "turned":
        return turned([tuple(p) for p in shape["profile"]], look, at, squash=shape.get("squash", 1.0))
    points = [(p[0] * side, p[1], p[2]) for p in shape["points"]]
    return tube(points, shape["radius"], look, shape.get("widths"))


def shapes(listed, colour=""):
    for shape in listed:
        _one(shape, colour)
        if shape.get("both_sides"):
            _one(shape, colour, -1)


def _span(made):
    bpy.context.view_layer.update()
    seen = bpy.context.evaluated_depsgraph_get()
    spots = [c for t in made if t.type in ("MESH", "CURVE", "FONT") for c in kit.corners(t, seen)]
    return [(min(s[k] for s in spots), max(s[k] for s in spots)) for k in range(3)]


def thing(listed, height, colour="", on=False):
    """An object: it stands on the ground in the middle and gets exactly this height."""
    before = set(bpy.data.objects)
    shapes(listed, colour)
    made = set(bpy.data.objects) - before
    low, high = _span(made)[2]
    k = height / max(high - low, 1e-4)
    kit.gather(made, (0, 0, -low * k), size=k, name="recipe")   # x 0 stays the middle: a pot is not moved by its handle


def loose(listed):
    """Shapes that touch nothing else hang in the air: their numbers in the list."""
    kit.fresh()
    boxes = []
    for number, shape in enumerate(listed, 1):
        before = set(bpy.data.objects)
        _one(shape, "")
        boxes.append((number, _span(set(bpy.data.objects) - before)))
    if len(boxes) < 2:
        return []
    whole = max(max(b[k][1] for _, b in boxes) - min(b[k][0] for _, b in boxes) for k in range(3))
    near = 0.012 * whole
    touch = lambda a, b: all(a[k][0] - near <= b[k][1] and b[k][0] - near <= a[k][1] for k in range(3))
    joined, waiting = [boxes[0]], boxes[1:]
    while True:
        found = [b for b in waiting if any(touch(b[1], j[1]) for j in joined)]
        if not found:
            return [n for n, _ in waiting]
        joined += found
        waiting = [b for b in waiting if b not in found]


def place(recipe, time, weather):
    """A room or a place outside: the ground, the wall or sky, furniture from the studio's own list, and shapes."""
    tone = lambda name, other, dim=0.6: tuple(c * dim + 0.03 for c in COLOURS.get(name or other, COLOURS[other]))
    if recipe.get("inside", True):
        floor = recipe.get("floor") or "wood"
        places.room(tone(recipe.get("wall"), "cream"), None if floor == "wood" else clay(tone(floor, "grey"), 0.6, 0.08, 6), rug=recipe.get("rug") or None)
        if recipe.get("window", True):
            places.window(time, recipe.get("window_at", -1.4), 3.6, weather=weather)
    else:
        places.sky(time, weather=weather)
        wet = weather == "rain"
        sheet(90, 70, (0, 12, 0), clay(tone(recipe.get("floor"), "brown", 0.5), 0.35 if wet else 0.95, 0.3, 7))
    shapes(recipe.get("shapes") or [])
    for item in recipe.get("furniture") or []:
        if item["what"] in things.THINGS:
            x, y = item["at"][:2]
            z = item["at"][2] if len(item["at"]) > 2 else 0
            kit.group(lambda item=item: things.THINGS[item["what"]][0](item.get("colour") or "", bool(item.get("on"))), (x, y, z), (0, 0, math.radians(item.get("turn") or 0)), item.get("size") or 1.0)


def measure(listed, height):
    """Its size, and where a face would fit."""
    from . import model
    wrong = [f"shape {n} touches nothing, it hangs in the air. Move it to the others." for n in loose(listed)[:4]]
    kit.fresh()
    thing(listed, height)
    made = [o for o in bpy.data.objects if o.type == "MESH"]
    bpy.context.view_layer.update()
    corners = [m.matrix_world @ Vector(c) for m in made for c in m.bound_box]
    size = [max(c[k] for c in corners) - min(c[k] for c in corners) for k in range(3)]
    return {"size": [round(v, 3) for v in size], "faces": sum(len(m.data.polygons) for m in made), "face": model.find_face(made, size[2], size[0]), "wrong": wrong}
