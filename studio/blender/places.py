"""Where a scene plays: rooms and streets, the time of day, and the light."""
import math
import random

import bpy

from . import kit, things
from .kit import ball, box, clay, glow, ring, rod, sheet, soft_light, spot_light, tube, turned, wood
from .people import COLOURS

# time: sky above, sky at the horizon, strength of the sky, colour of the main light, its force, colour of the shadows
TIMES = {
    "morning": ((0.32, 0.50, 0.78), (1.0, 0.72, 0.48), 1.0, (1.0, 0.80, 0.58), 1.0, (0.62, 0.72, 0.95)),
    "day": ((0.18, 0.42, 0.86), (0.72, 0.86, 1.0), 1.2, (1.0, 0.94, 0.84), 1.2, (0.70, 0.80, 1.0)),
    "evening": ((0.17, 0.13, 0.36), (1.0, 0.36, 0.13), 0.85, (1.0, 0.52, 0.24), 0.8, (0.45, 0.42, 0.85)),
    "night": ((0.010, 0.020, 0.070), (0.035, 0.070, 0.19), 0.9, (0.46, 0.62, 1.0), 0.16, (0.30, 0.42, 0.90)),
}


def sky_colours(low, high, strength):
    """A sheet that glows from one colour into another."""
    material = bpy.data.materials.new("sky")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    out, light, ramp, where, split = (nodes.new(n) for n in ("ShaderNodeOutputMaterial", "ShaderNodeEmission", "ShaderNodeValToRGB", "ShaderNodeTexCoord", "ShaderNodeSeparateXYZ"))
    links.new(where.outputs["Generated"], split.inputs[0])
    links.new(split.outputs[1], ramp.inputs[0])
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*low, 1), (*high, 1)
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.06, 0.62
    links.new(ramp.outputs[0], light.inputs[0])
    light.inputs[1].default_value = strength
    links.new(light.outputs[0], out.inputs[0])
    return material


def sky(time, y=34, wide=110, tall=52, low=-3, weather="clear"):
    high, horizon, strength = TIMES[time][:3]
    if weather == "rain":
        high, horizon, strength = tuple(c * 0.45 + 0.05 for c in high), tuple(sum(horizon) / 3 * 0.45 + 0.02 for _ in range(3)), strength * 0.7
    sheet(wide, tall, (0, y, low + tall / 2), sky_colours(horizon, high, strength), (math.pi / 2, 0, 0))
    chance = random.Random(5)
    if weather == "rain":
        return
    if time == "night":
        for _ in range(90):
            ball(chance.uniform(0.03, 0.085), (chance.uniform(-16, 16), y - 0.5, chance.uniform(5, 32)), glow((0.9, 0.94, 1.0), chance.choice((2, 4, 7))), detail=12)
        ball(1.25, (4.6, y - 1, 17.5), glow((0.95, 0.93, 0.82), 2.6), (1, 0.2, 1), detail=48)
    elif time in ("day", "morning"):
        puff = clay((0.92, 0.92, 0.94), 1.0, 0.25, 3)
        for x, z, s in ((-6.5, 15, 1.1), (6.2, 19, 1.3), (-2.0, 23, 0.9), (9.5, 11.5, 0.8)):
            for dx, dz, r in ((0, 0, 1.0), (1.05, -0.12, 0.72), (-1.05, -0.16, 0.66), (0.42, 0.42, 0.70)):
                ball(r * s, (x + dx * s, y - 4, z + dz * s), puff, (1.1, 0.7, 0.85), detail=28)
    else:
        ball(1.7, (-4.2, y - 1, 7.0), glow((1.0, 0.48, 0.16), 5), (1, 0.2, 1), detail=48)


def window(time, x=-1.25, z=3.35, y=3.42, wide=1.8, tall=2.3, weather="clear"):
    kind = {"morning": ((1.0, 0.72, 0.42), 4.5), "day": ((0.72, 0.88, 1.0), 4.5), "evening": ((1.0, 0.40, 0.16), 2.6), "night": ((0.020, 0.045, 0.13), 1.6)}[time]
    if weather == "rain":
        kind = (tuple(sum(kind[0]) / 3 * c for c in (0.85, 0.95, 1.1)), kind[1] * 0.5)
    sheet(wide, tall, (x, y, z), glow(*kind), (math.pi / 2, 0, 0))
    frame = clay((0.26, 0.18, 0.13), 0.6, 0.1)
    for a, b, cx, cz in ((wide + 0.24, 0.13, x, z + tall / 2), (wide + 0.36, 0.17, x, z - tall / 2), (0.13, tall, x - wide / 2, z), (0.13, tall, x + wide / 2, z), (0.07, tall, x, z), (wide, 0.07, x, z + 0.15)):
        box((a, 0.14, b), (cx, y - 0.05, cz), frame, 0.02)
    if time == "night" and weather != "rain":
        chance = random.Random(9)
        for _ in range(12):
            ball(chance.uniform(0.022, 0.045), (x + chance.uniform(-0.75, 0.75), y - 0.012, z + chance.uniform(-1.0, -0.2)), glow(chance.choice(((1, 0.55, 0.2), (1, 0.72, 0.4), (0.8, 0.85, 1))), chance.uniform(4, 10)), (1, 0.2, 1), detail=16)
        ball(0.15, (x + 0.42, y - 0.012, z + 0.72), glow((0.95, 0.93, 0.82), 5), (1, 0.15, 1))
    if time != "night":
        cloth = clay((0.70, 0.60, 0.48), 0.95, 0.3, 6)
        for s in (-1, 1):
            tube([(x + s * (wide / 2 + 0.16), y - 0.16, z + tall / 2 + 0.05), (x + s * (wide / 2 + 0.20), y - 0.2, z), (x + s * (wide / 2 + 0.10), y - 0.16, z - tall / 2 - 0.25)], 0.17, cloth, [0.8, 1.0, 1.1])


STYLE = {}   # how this story wants its room: wall, floor, rug. The places themselves stay as they are.


def floor_of(kind):
    """The ground of a room by name."""
    if kind == "dark_wood":
        return wood(0.35)
    if kind == "red_oxide":                                   # the polished red floor of old South Indian houses
        return clay((0.30, 0.045, 0.030), 0.22, 0.04, 5)
    if kind == "marble":
        return kit.ceramic((0.62, 0.60, 0.56), 0.18, 0.02, 2, coat=0.35)
    if kind == "carpet":
        return kit.cloth((0.20, 0.24, 0.32), 0.98, 0.5, 34, sheen=0.5)
    if kind == "mud":
        return kit.stone((0.34, 0.20, 0.11), 0.97, 0.35, 7)
    if kind == "tiles":
        line = clay((0.30, 0.28, 0.26), 0.8, 0)
        for k in range(-7, 8):
            box((0.028, 14, 0.012), (k * 1.05, -3.6, 0.004), line, 0.002)
        for k in range(12):
            box((16, 0.028, 0.012), (0, 3.2 - k * 1.05, 0.004), line, 0.002)
        return clay((0.60, 0.56, 0.49), 0.25, 0.02, 5)
    return wood(0.75)


def room(wall, floor=None, rug=None):
    if STYLE.get("wall"):
        wall = tuple(c * 0.62 + 0.035 for c in COLOURS[STYLE["wall"]])
    if STYLE.get("floor"):
        floor = floor_of(STYLE["floor"])
    if STYLE.get("rug"):
        rug = None if STYLE["rug"] == "none" else STYLE["rug"]
    sheet(30, 12, (0, 3.5, 6), clay(wall, 0.95, 0.12, 5), (math.pi / 2, 0, 0))
    sheet(30, 30, (0, 0, 0), floor or wood(0.75))
    box((30, 0.10, 0.26), (0, 3.44, 0.13), clay(tuple(c * 0.55 for c in wall), 0.8, 0.05), 0.02)
    if rug:
        turned([(0, 0), (2.7, 0), (2.8, 0.03), (2.7, 0.06), (0, 0.06)], kit.cloth(COLOURS[rug], 0.98, 0.5, 30, sheen=0.45), (0, 0.1, 0), squash=0.62)
        ring(2.35, 0.045, (0, 0.1, 0.055), kit.cloth(COLOURS["cream"], 0.95, 0.3, 24, sheen=0.35), (0, 0, 0)).scale = (1, 0.62, 0.5)


def frame(x, z, colour, wide=0.8, tall=0.9):
    box((wide, 0.08, tall), (x, 3.42, z), wood(1.4), 0.02)
    box((wide - 0.16, 0.02, tall - 0.16), (x, 3.37, z), clay((0.74, 0.70, 0.62), 0.9, 0), 0.004)
    ball(0.15, (x, 3.36, z - 0.04), clay(COLOURS[colour], 0.8, 0), (1, 0.1, 1.25), detail=24)
    ball(0.11, (x, 3.355, z + 0.17), clay((0.50, 0.27, 0.15), 0.8, 0), (1, 0.1, 1), detail=24)


def bedroom(time, weather):
    room((0.20, 0.20, 0.30), rug="maroon")
    window(time, -1.35, 3.5, weather=weather)
    cover = clay((0.09, 0.17, 0.27), 0.95, 0.4, 30)
    box((3.2, 2.0, 0.62), (2.5, 2.35, 0.36), wood(1.2), 0.08)
    box((3.1, 1.9, 0.34), (2.5, 2.30, 0.80), clay((0.72, 0.66, 0.58), 0.95, 0.2), 0.14)
    box((2.1, 1.98, 0.28), (3.05, 2.28, 0.92), cover, 0.13)
    ball(0.52, (1.42, 2.35, 1.12), clay((0.76, 0.72, 0.66), 0.95, 0.15), (0.8, 1.25, 0.45))
    frame(1.3, 3.9, "pink")
    frame(2.35, 4.15, "teal", 0.7, 0.7)
    box((1.5, 0.42, 0.08), (-3.4, 3.2, 2.6), wood(1.5), 0.02)
    for x, c in ((-3.9, "red"), (-3.72, "blue"), (-3.54, "yellow"), (-3.36, "green")):
        box((0.14, 0.34, 0.52 + 0.06 * (c == "blue")), (x, 3.2, 2.92), clay(COLOURS[c], 0.7, 0.05), 0.02)


def living(time, weather):
    room((0.36, 0.25, 0.16), rug="teal")
    window(time, 1.45, 3.6, weather=weather)
    cloth = kit.cloth((0.30, 0.10, 0.06), 0.95, 0.35, 30, sheen=0.50)
    box((3.9, 1.3, 0.72), (-1.3, 2.62, 0.48), cloth, 0.18)
    box((3.9, 0.45, 1.55), (-1.3, 3.12, 1.0), cloth, 0.20)
    for x in (-3.2, 0.6):
        box((0.45, 1.35, 1.10), (x, 2.60, 0.62), cloth, 0.18)
    for x, c in ((-2.4, "gold"), (-0.2, "teal")):
        box((0.62, 0.22, 0.62), (x, 2.72, 1.20), clay(COLOURS[c], 0.95, 0.3, 30), 0.12, (-0.2, 0.15, 0))
    frame(-2.2, 3.9, "blue", 1.0, 1.1)
    frame(-0.8, 4.05, "maroon", 0.7, 0.8)
    kit.group(lambda: things.plant("", False), (2.9, 2.7, 0), size=1.7)


def kitchen(time, weather):
    tile = clay((0.40, 0.44, 0.40), 0.5, 0.05)
    room((0.42, 0.40, 0.28), clay((0.30, 0.22, 0.16), 0.55, 0.06, 6))
    window(time, 0.9, 3.9, wide=1.7, tall=1.7, weather=weather)
    box((9.0, 1.1, 1.55), (0, 2.95, 0.78), clay((0.10, 0.25, 0.24), 0.6, 0.06), 0.03)
    box((9.1, 1.25, 0.12), (0, 2.92, 1.61), tile, 0.03)
    for x in (-3.2, -1.9, -0.6, 0.7, 2.0, 3.3):
        box((1.12, 0.04, 1.15), (x, 2.38, 0.82), clay((0.13, 0.31, 0.30), 0.6, 0.06), 0.02)
        ball(0.045, (x + 0.42, 2.34, 1.0), clay((0.8, 0.5, 0.16), 0.3, 0, metal=1), detail=16)
    black, steel = clay((0.02, 0.02, 0.024), 0.4, 0.03), clay((0.55, 0.56, 0.58), 0.25, 0.05, metal=1)
    box((1.25, 0.72, 0.12), (-1.6, 2.80, 1.73), black, 0.03)
    turned([(0, 0), (0.30, 0), (0.33, 0.04), (0.33, 0.36), (0.36, 0.38), (0.30, 0.38), (0.30, 0.06), (0, 0.05)], steel, (-1.88, 2.75, 1.80))
    turned([(0, 0), (0.20, 0), (0.24, 0.10), (0.24, 0.42), (0.10, 0.58), (0, 0.60)], steel, (-1.22, 2.80, 1.80))
    box((3.2, 0.42, 0.07), (-1.9, 3.2, 3.55), wood(1.5), 0.02)
    for k, (c, h) in enumerate((("red", 0.42), ("gold", 0.52), ("green", 0.40), ("orange", 0.48), ("teal", 0.42))):
        turned([(0, 0), (0.17, 0), (0.18, 0.03), (0.18, h), (0, h)], clay(COLOURS[c], 0.35, 0.05), (-3.1 + 0.58 * k, 3.15, 3.59), sides=36)
        rod(0.17, 0.07, (-3.1 + 0.58 * k, 3.15, 3.64 + h), steel)
    kit.group(lambda: things.pot("", False), (2.6, 2.8, 1.67), size=0.95)


def house(x, y, colour, wide, tall, night, seed):
    chance = random.Random(seed)
    box((wide, 2.2, tall), (x, y, tall / 2), clay(COLOURS[colour] if colour in COLOURS else colour, 0.92, 0.12, 6), 0.05)
    box((wide + 0.25, 2.4, 0.18), (x, y, tall), clay((0.50, 0.42, 0.34), 0.9, 0.1), 0.04)
    rows = max(int((tall - 2.2) / 1.7), 0)
    for row in range(rows):
        for k in range(max(int(wide / 1.3), 1)):
            px = x - wide / 2 + (k + 0.5) * wide / max(int(wide / 1.3), 1)
            lit = night and chance.random() < 0.55
            box((0.66, 0.05, 0.86), (px, y - 1.11, 2.75 + row * 1.7), glow((1, 0.62, 0.24), 2.2) if lit else clay((0.06, 0.09, 0.14), 0.12, 0), 0.02)
            box((0.80, 0.16, 0.08), (px, y - 1.14, 2.28 + row * 1.7), clay((0.62, 0.55, 0.45), 0.9, 0.05), 0.02)
    box((0.95, 0.06, 1.85), (x - wide * 0.18, y - 1.11, 0.93), wood(1.6), 0.03)


def street(time, weather):
    night = time in ("night", "evening")
    wet = weather == "rain"
    sky(time, weather=weather)
    sheet(80, 60, (0, 10, 0), clay((0.075, 0.072, 0.078), 0.12 if wet else 0.85, 0.06 if wet else 0.25, 5))
    box((60, 1.5, 0.20), (0, 2.4, 0.10), clay((0.30, 0.27, 0.24), 0.3 if wet else 0.9, 0.12), 0.04)
    for x, c, w, h, s in ((-5.4, "pink", 3.0, 5.2, 1), (-2.35, "yellow", 2.9, 6.6, 2), (0.55, "sky", 2.7, 5.0, 3), (3.4, "orange", 2.8, 7.1, 4), (6.3, "teal", 2.9, 5.6, 5)):
        house(x, 4.6, tuple(v * 0.75 + 0.05 for v in COLOURS[c]), w, h, night, s)
    post = clay((0.03, 0.04, 0.05), 0.5, 0.05)
    rod(0.07, 5.2, (2.05, 2.1, 2.6), post)
    tube([(2.05, 2.1, 5.15), (1.95, 1.8, 5.42), (1.75, 1.5, 5.42)], 0.05, post)
    ball(0.20, (1.72, 1.42, 5.30), glow((1, 0.68, 0.32), 14) if night else clay((0.8, 0.8, 0.75), 0.2, 0), (1, 1, 0.7))
    if night:
        spot_light((1.72, 1.4, 5.2), (0.6, 0.2, 0), 1500, (1, 0.62, 0.30), 95)


def shop(time, weather):
    """A small tea and sweet stall at the roadside."""
    sky(time, weather=weather)
    sheet(80, 60, (0, 10, 0), clay((0.16, 0.115, 0.085), 0.9, 0.3, 6))
    back = clay((0.09, 0.22, 0.24), 0.8, 0.12, 6)
    box((6.4, 0.2, 4.6), (0, 3.4, 2.3), back, 0.04)
    for x in (-3.15, 3.15):
        rod(0.10, 4.6, (x, 0.9, 2.3), wood(1.2))
    for k in range(10):
        box((0.66, 2.9, 0.07), (-2.97 + 0.66 * k, 1.95, 4.72), clay(COLOURS["red" if k % 2 else "cream"], 0.9, 0.1), 0.02, (0.16, 0, 0))
        ball(0.33, (-2.97 + 0.66 * k, 0.52, 4.44), clay(COLOURS["red" if k % 2 else "cream"], 0.9, 0.1), (1, 0.2, 0.7), detail=24)
    for z in (2.35, 3.35):
        box((5.6, 0.5, 0.08), (0, 3.05, z), wood(1.4), 0.02)
        for k in range(8):
            c = ("orange", "gold", "red", "green", "pink", "cream", "teal", "yellow")[(k + int(z)) % 8]
            turned([(0, 0), (0.20, 0), (0.22, 0.05), (0.22, 0.42), (0.17, 0.50), (0, 0.50)], clay(COLOURS[c], 0.25, 0.05), (-2.45 + 0.7 * k, 3.0, z + 0.04), sides=36)
            rod(0.17, 0.08, (-2.45 + 0.7 * k, 3.0, z + 0.57), clay((0.5, 0.05, 0.05), 0.4, 0))
    if time in ("evening", "night"):
        for x in (-1.6, 1.6):
            tube([(x, 1.6, 4.7), (x, 1.6, 4.1)], 0.015, kit.ink())
            ball(0.15, (x, 1.6, 4.0), glow((1, 0.72, 0.36), 22))
            kit.point_light((x, 1.3, 3.8), 170, (1, 0.66, 0.34), 0.16)


def classroom(time, weather):
    room((0.44, 0.38, 0.22), wood(1.0))
    box((5.4, 0.12, 2.5), (0, 3.40, 3.35), wood(1.5), 0.04)
    box((5.1, 0.04, 2.2), (0, 3.33, 3.35), clay((0.022, 0.075, 0.050), 0.85, 0.10, 4), 0.01)
    chalk = clay((0.80, 0.80, 0.76), 1.0, 0)
    for pts in (((-1.9, 0.6), (-1.5, 0.95), (-1.1, 0.6)), ((-1.75, 0.6), (-1.75, 0.0), (-1.25, 0.0), (-1.25, 0.6)), ((0.3, 0.5), (1.9, 0.5)), ((0.3, 0.15), (1.6, 0.15)), ((0.3, -0.2), (1.8, -0.2))):
        tube([(x, 3.30, 3.35 + z) for x, z in pts], 0.016, chalk)
    window(time, 4.3, 3.6, weather=weather)
    for x in (-2.7, 2.7):
        kit.group(lambda: things.table("", False), (x, 1.9, 0), size=0.85)


def office(time, weather):
    room((0.26, 0.31, 0.36), clay((0.17, 0.18, 0.20), 0.95, 0.3, 20))
    window(time, -1.5, 3.7, wide=2.3, tall=2.5, weather=weather)
    box((1.6, 0.5, 3.4), (2.3, 3.1, 1.7), wood(1.4), 0.04)
    for z in (0.7, 1.5, 2.3):
        box((1.4, 0.06, 0.62), (2.3, 2.83, z + 0.05), clay((0.03, 0.02, 0.018), 0.9, 0), 0.02)
        for k in range(6):
            box((0.13, 0.12, 0.44 + 0.05 * (k % 3)), (1.78 + 0.20 * k, 2.80, z), clay(COLOURS[("red", "blue", "gold", "teal", "maroon", "cream")[(k + int(z * 3)) % 6]], 0.7, 0.05), 0.02)
    kit.group(lambda: things.plant("", False), (-3.6, 2.6, 0), size=1.8)
    kit.group(lambda: things.wall_clock("", False), (0.75, 3.36, 4.1), size=1.0)


def rooftop(time, weather):
    sky(time, y=34, low=-9, weather=weather)
    night = time in ("night", "evening")
    sheet(60, 34, (0, -13.4, 0), clay((0.30, 0.20, 0.15), 0.9, 0.2, 5))
    box((60, 0.34, 1.05), (0, 3.4, 0.52), clay((0.46, 0.34, 0.25), 0.9, 0.18, 6), 0.05)
    chance = random.Random(3)
    for k in range(16):
        x, y, h = -15 + 2.0 * k, chance.uniform(10, 20), chance.uniform(1.5, 5.5)
        box((chance.uniform(1.6, 2.5), 2, h + 9), (x, y, h / 2 - 4.5), clay(tuple(0.05 + 0.10 * chance.random() for _ in range(3)) if night else tuple(0.3 + 0.25 * chance.random() for _ in range(3)), 0.95, 0.1), 0.03)
        for _ in range(5 if night else 0):
            sheet(0.26, 0.34, (x + chance.uniform(-0.7, 0.7), y - 1.03, h - chance.uniform(0.4, 4.0)), glow(chance.choice(((1, 0.62, 0.24), (1, 0.8, 0.5), (0.7, 0.85, 1))), 4), (math.pi / 2, 0, 0))
    rod(0.95, 1.5, (3.4, 2.2, 1.65), clay((0.03, 0.03, 0.035), 0.6, 0.1))
    for x in (2.8, 4.0):
        rod(0.08, 0.95, (x, 2.2, 0.45), wood(0.9))


def park(time, weather):
    sky(time, weather=weather)
    grass = clay((0.075, 0.20, 0.045), 0.95, 0.9, 40)
    sheet(90, 70, (0, 12, 0), grass)
    for x, y, r in ((-7, 16, 5.5), (6, 19, 6.5), (0, 24, 7)):
        ball(r, (x, y, -r * 0.62), clay((0.06, 0.17, 0.05), 0.95, 0.5, 9), (1.6, 0.7, 0.9), detail=48)
    for x, y, s in ((-3.1, 3.4, 1.0), (3.5, 4.6, 1.15), (-6.0, 7.0, 1.2), (1.2, 9.5, 1.1)):
        kit.group(lambda: things.tree("", False), (x, y, 0), size=s)
    chance = random.Random(2)
    for _ in range(26):
        kit.group(lambda: things.flower(chance.choice(("pink", "yellow", "white", "red")), False), (chance.uniform(-4, 4), chance.uniform(0.9, 4.5), 0), size=chance.uniform(0.28, 0.45))


def plain(time, weather):
    """No place at all: a coloured backdrop, for objects and ideas."""
    tone = {"morning": (0.62, 0.36, 0.20), "day": (0.20, 0.42, 0.56), "evening": (0.50, 0.16, 0.12), "night": (0.045, 0.055, 0.14)}[time]
    turned([(26, 0.0), (26, 0.0)], clay(tone, 0.95, 0.04), steps=0)
    sheet(60, 30, (0, -8, 0), clay(tone, 0.95, 0.05, 6))
    points, faces, steps = [], [], 14
    for k in range(steps + 1):
        a = math.pi / 2 * k / steps
        for x in (-30, 30):
            points.append((x, 7 + 5 * math.sin(a), 5 - 5 * math.cos(a)))
    points += [(-30, 12, 30), (30, 12, 30)]
    for k in range(steps + 1):
        faces.append((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2))
    mesh = bpy.data.meshes.new("sweep")
    mesh.from_pydata(points, [], faces)
    for face in mesh.polygons:
        face.use_smooth = True
    mesh.materials.append(clay(tone, 0.95, 0.04))
    kit._link(bpy.data.objects.new("sweep", mesh))


def build(place, time, weather, style=None):
    """A place in the style of this story: other colours, the other way round, dressed for a festival."""
    from . import festival
    STYLE.clear()
    STYLE.update(style or {})
    if STYLE.get("decor") in festival.RANGOLI:
        STYLE["rug"] = "none"
    before = set(bpy.data.objects)
    try:
        PLACES[place][0](time, weather)
        if STYLE.get("mirror"):
            whole = kit.gather(set(bpy.data.objects) - before, name="place")
            whole.scale = (-1, 1, 1)
        if STYLE.get("decor") in festival.DECOR:
            festival.DECOR[STYLE["decor"]](time, PLACES[place][1])
    finally:
        STYLE.clear()


# name: (builder, indoors)
PLACES = {"bedroom": (bedroom, True), "living": (living, True), "kitchen": (kitchen, True), "classroom": (classroom, True), "office": (office, True),
          "street": (street, False), "shop": (shop, False), "rooftop": (rooftop, False), "park": (park, False), "plain": (plain, True)}
# Common grounded contact surface heights for reusable asset placement.
PLACE_ANCHORS = {
    "floor": 0.0,
    "table": 1.12,
    "counter": 1.67,
    "chair": 0.77,
    "bed": 0.97,
}
# How bright the finished picture is: the level of its brighter parts
BRIGHT = {"natural": 0.62, "lamp": 0.52, "dark": 0.21, "glow": 0.36, "spot": 0.40, "party": 0.46}


def lights(place, time, light, target=(0, 0, 1.4)):
    """The lamps of a scene. Colours matter here, the final brightness is measured and set afterwards."""
    inside = PLACES[place][1]
    _, _, _, main, force, shade = TIMES[time]
    back = 3.0
    if light == "natural":
        if inside:
            kit.world(shade, 0.30 * max(force, 0.4))
            soft_light((-5.2, -3.6, 5.2), target, 2.6, 900 * max(force, 0.5), main)
            soft_light((5.0, -4.5, 3.0), target, 3.2, 230 * max(force, 0.5), (1.0, 0.78, 0.58) if time != "night" else shade)
            soft_light((2.6, back - 0.4, 4.6), target, 1.2, 260 * max(force, 0.5), main)
        else:
            kit.world(shade, 0.75 * max(force, 0.35))
            soft_light((-9, -7, 12), target, 2.2, 5200 * max(force, 0.22), main)
            soft_light((8, -8, 4), target, 5.0, 700 * max(force, 0.3), (1.0, 0.80, 0.62) if time != "night" else shade)
            soft_light((6, 6, 8), target, 2.0, 1500 * max(force, 0.2), main)
    elif light == "lamp":
        kit.world((0.10, 0.09, 0.12), 0.5)
        soft_light((-2.2, -3.2, 5.6), target, 1.1, 620, (1.0, 0.68, 0.38))
        soft_light((4.5, -4.0, 2.6), target, 2.4, 120, (1.0, 0.62, 0.40))
        soft_light((3.2, back - 0.5, 4.8), target, 1.0, 190, (0.55, 0.66, 1.0))
    elif light == "dark":
        kit.world((0.012, 0.020, 0.050), 1.3)
        soft_light((-4.6, -3.2, 5.2), target, 1.3, 210, (0.42, 0.58, 1.0))
        soft_light((3.6, back - 0.4, 4.6), target, 1.0, 170, (0.40, 0.55, 1.0))
        soft_light((4.0, -5.0, 1.8), target, 2.5, 34, (0.62, 0.55, 0.80))
    elif light == "glow":  # only what glows in the scene itself: a candle, a screen
        kit.world((0.012, 0.018, 0.042), 0.9)
        soft_light((-4.6, -2.8, 5.0), target, 1.3, 42, (0.42, 0.58, 1.0))
        soft_light((3.6, back - 0.4, 4.6), target, 1.0, 60, (0.40, 0.55, 1.0))
        soft_light((-1.5, -6.0, 3.0), target, 3.0, 30, (0.85, 0.70, 0.62))
    elif light == "spot":
        kit.world((0.015, 0.017, 0.030), 0.7)
        spot_light((-1.6, -4.2, 8.2), target, 5200, (1.0, 0.86, 0.68), 30)
        soft_light((3.6, back - 0.4, 4.6), target, 1.0, 160, (0.45, 0.55, 1.0))
    else:  # party
        kit.world((0.05, 0.02, 0.08), 0.7)
        soft_light((-4.5, -3.8, 4.4), target, 1.8, 560, (1.0, 0.30, 0.55))
        soft_light((4.5, -3.8, 4.0), target, 1.8, 480, (0.25, 0.50, 1.0))
        soft_light((0.5, back - 0.4, 5.2), target, 1.2, 380, (1.0, 0.72, 0.30))
