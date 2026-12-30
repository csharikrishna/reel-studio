"""Dresses any place for a festival or a party: garlands, lights, rangoli, kites, balloons.

An upright picture shows only about x -1.4 to 1.4 and z up to 4 of the back wall behind one figure: everything that
matters hangs there, and the strings go on to both sides for wider pictures."""
import math
import random

from . import kit, things
from .kit import ball, box, clay, glow, ring, rod, tube, turned
from .people import COLOURS


def _paint(name, rough=0.8):
    return clay(COLOURS[name], rough, 0.08)


def _hang(inside, high=3.95):
    """Where a string hangs: just before the wall, or between two poles outside."""
    if inside:
        return 3.05, high
    for x in (-4.2, 4.2):
        rod(0.06, 5.0, (x, 2.0, 2.5), kit.wood(1.1))
    return 2.0, high


def _swags(y, z, count=6, wide=8.4, deep=0.30, steps=9):
    """Points along a string that hangs in arcs."""
    for arc in range(count):
        for k in range(steps):
            t = k / steps
            yield -wide / 2 + (arc + t) * wide / count, y, z - deep * 4 * t * (1 - t)
    yield wide / 2, y, z


def garland(inside, colours=("orange", "yellow"), count=6, high=3.95):
    """Marigolds on a string, with a tail at every fixing."""
    y, z = _hang(inside, high)
    paints = [_paint(c, 0.95) for c in colours]
    for n, at in enumerate(_swags(y, z, count, steps=9)):
        ball(0.095, at, paints[n % len(paints)], (1, 0.9, 0.85), detail=14)
    for arc in range(count + 1):
        x = -4.2 + arc * 8.4 / count
        for k in range(1, 5):
            ball(0.088, (x, y, z - 0.16 * k), paints[k % len(paints)], (1, 0.9, 0.85), detail=14)


def lights(inside, colours=((1, 0.62, 0.22), (1, 0.30, 0.20), (0.30, 0.65, 1), (0.35, 0.95, 0.40)), high=4.05, count=6):
    y, z = _hang(inside, high)
    points = list(_swags(y, z, count, deep=0.24, steps=5))
    tube(points, 0.012, kit.ink())
    for n, at in enumerate(points):
        ball(0.062, (at[0], at[1] - 0.02, at[2] - 0.06), glow(colours[n % len(colours)], 9), (1, 1, 1.3), detail=14)


def bunting(inside, colours, high=4.0):
    y, z = _hang(inside, high)
    points = list(_swags(y, z, 6, deep=0.22, steps=5))
    tube(points, 0.014, _paint("cream"))
    for n, (x, y, z) in enumerate(points):
        box((0.30, 0.025, 0.30), (x, y - 0.03 - 0.035 * (n % 2), z - 0.13), _paint(colours[n % len(colours)]), 0.01, (0, math.pi / 4, 0))


def rangoli(colours=("pink", "yellow", "white", "teal"), wide=1.75):
    """A pattern of coloured powder on the floor, under everybody's feet."""
    flat = lambda r, h, c: turned([(0, 0), (r, 0), (r, h), (0, h)], _paint(c, 1.0), (0, -0.1, 0), squash=0.66, steps=0)
    flat(wide, 0.012, colours[0])
    flat(wide * 0.86, 0.016, colours[2 % len(colours)])
    flat(wide * 0.80, 0.020, colours[1])
    for k in range(12):
        a = math.pi * k / 6
        ball(0.26 * wide / 2.0, (wide * 0.92 * math.cos(a), -0.1 + wide * 0.61 * math.sin(a), 0.01), _paint(colours[(k + 1) % len(colours)], 1.0), (1, 0.72, 0.07), detail=18)
    flat(wide * 0.52, 0.026, colours[3 % len(colours)])
    flat(wide * 0.44, 0.030, colours[0])


def lamps(spots=((-1.35, -0.75), (-0.95, -1.25), (0.95, -1.25), (1.35, -0.75))):
    for x, y in spots:
        kit.group(lambda: things.diya("", True), (x, y, 0), size=0.62)


def balloons(colours, spots=((-1.35, 2.5, 2.7), (-1.05, 2.7, 3.35), (-1.75, 2.6, 3.45), (1.30, 2.5, 2.75), (1.75, 2.7, 3.4), (1.02, 2.6, 3.4), (-2.6, 2.6, 3.0), (2.6, 2.6, 3.1))):
    for n, (x, y, z) in enumerate(spots):
        ball(0.36, (x, y, z), clay(COLOURS[colours[n % len(colours)]], 0.22, 0.02), (1, 1, 1.18), detail=30)
        tube([(x, y, z - 0.42), (x + 0.04, y, z - 1.0), (math.copysign(1.55, x), y, 1.3)], 0.010, _paint("cream"))


def diwali(time, inside):
    garland(inside)
    lights(inside, high=4.15)
    rangoli()
    lamps()


def christmas(time, inside):
    lights(inside)
    green = clay((0.03, 0.16, 0.06), 0.9, 0.7, 24)
    def tree():
        rod(0.12, 0.5, (0, 0, 0.25), kit.wood(0.6))
        for z, r, h in ((0.42, 0.95, 1.15), (1.05, 0.76, 1.05), (1.65, 0.55, 1.0)):
            turned([(0, z), (r, z - 0.05), (r * 0.92, z + 0.10), (0.05, z + h), (0, z + h)], green)
        shine = [clay(COLOURS[c], 0.18, 0, metal=0.4) for c in ("red", "gold", "sky")]
        for k in range(15):
            a, z = 2.4 * k, 0.55 + 0.125 * k
            r = max(0.90 - 0.36 * (z - 0.42), 0.12) * (0.95 if k % 5 else 0.85)
            ball(0.085, (r * math.cos(a), r * math.sin(a), z), shine[k % 3], detail=16)
        ball(0.15, (0, 0, 2.72), glow((1, 0.75, 0.25), 6), (1, 0.5, 1), detail=20)
    kit.group(tree, (-1.42, 2.1, 0), size=1.18)
    for x, y, c, s in ((1.35, 1.7, "red", 0.75), (1.85, 1.5, "blue", 0.6)):
        kit.group(lambda: things.gift(c, False), (x, y, 0), size=s)


def birthday(time, inside):
    bunting(inside, ("pink", "yellow", "sky", "green", "orange"))
    balloons(("red", "yellow", "blue", "pink", "green", "orange"))


def wedding(time, inside):
    garland(inside, ("orange", "yellow", "red"), 6, 4.05)
    paints = [_paint(c, 0.95) for c in ("orange", "yellow", "maroon")]
    for x in (-1.42, 1.42):
        rod(0.13, 4.6, (x, 2.3, 2.3), _paint("maroon"))
        for k in range(22):
            ball(0.13, (x + 0.15 * math.cos(1.9 * k), 2.3 + 0.15 * math.sin(1.9 * k), 0.2 + 0.2 * k), paints[k % 3], detail=14)
    rangoli(("maroon", "gold", "white", "orange"))
    lamps(((-1.2, -1.0), (1.2, -1.0)))


def sankranti(time, inside):
    rangoli(("white", "yellow", "pink", "green"))
    for n, (x, z, c, t) in enumerate(((-1.05, 3.55, "red", 0.4), (1.15, 3.7, "yellow", -0.3), (2.3, 3.4, "pink", 0.2), (-2.3, 3.7, "green", -0.5))):
        at = (x, 3.0 if inside else 5.0 + n, z if inside else z + 0.75)
        box((0.62, 0.03, 0.62), at, _paint(c), 0.01, (0, math.pi / 4 + t, 0))
        tube([(at[0], at[1], at[2] - 0.42), (at[0] + 0.18, at[1], at[2] - 0.8), (at[0] - 0.05, at[1], at[2] - 1.2)], 0.022, _paint("orange"))
    for s in (-1, 1):                                          # sugar cane on both sides
        for k in range(3):
            tube([(s * (1.50 + 0.14 * k), 2.3, 0), (s * (1.48 + 0.14 * k), 2.3, 2.0), (s * (1.40 + 0.14 * k), 2.3, 3.4)], 0.065, clay((0.22, 0.10, 0.12), 0.6, 0.2, 9))
            tube([(s * (1.40 + 0.14 * k), 2.3, 3.3), (s * (1.15 + 0.3 * k), 2.2, 3.85), (s * (0.85 + 0.5 * k), 2.1, 3.5)], 0.07, clay((0.08, 0.28, 0.07), 0.8, 0.2), [1, 1, 0.2])
    kit.group(lambda: things.pot("orange", False), (1.2, 1.5, 0), size=1.0)


def onam(time, inside):
    garland(inside, ("yellow", "white", "orange"))
    rangoli(("maroon", "yellow", "white", "orange"), 1.85)
    lamps(((-1.2, -1.0), (1.2, -1.0)))


def holi(time, inside):
    chance = random.Random(11)
    for _ in range(30):
        c = chance.choice(("pink", "yellow", "green", "sky", "purple", "orange"))
        if inside and chance.random() < 0.6:
            ball(chance.uniform(0.16, 0.5), (chance.uniform(-2.6, 2.6), 3.47, chance.uniform(1.6, 4.2)), _paint(c, 1.0), (1, 0.06, chance.uniform(0.7, 1.2)), detail=20)
        else:
            ball(chance.uniform(0.2, 0.6), (chance.uniform(-2.4, 2.4), chance.uniform(-1.4, 1.8), 0.0), _paint(c, 1.0), (1, 0.8, 0.06), detail=20)
    for x, c in ((-1.75, "yellow"), (-1.2, "pink"), (1.2, "green"), (1.75, "sky")):   # heaps of colour on plates
        turned([(0, 0), (0.34, 0), (0.38, 0.07), (0, 0.07)], clay((0.5, 0.5, 0.52), 0.3, 0.03, metal=1), (x, -0.55, 0))
        turned([(0, 0.05), (0.28, 0.05), (0.04, 0.36), (0, 0.37)], _paint(c, 1.0), (x, -0.55, 0))


def eid(time, inside):
    y, z = _hang(inside, 4.2)
    shine = glow((1.0, 0.72, 0.30), 3.5)
    tube([(0.95 + 0.50 * math.cos(a), y, 3.40 + 0.50 * math.sin(a)) for a in (k * 0.38 + 0.95 for k in range(12))], 0.10, shine, [0.15, 0.5, 0.8, 1, 1.15, 1.2, 1.2, 1.15, 1, 0.8, 0.5, 0.15])
    for n, (x, h, c) in enumerate(((-1.12, 0.75, "teal"), (-0.35, 0.35, "gold"), (2.1, 0.8, "teal"), (-2.0, 0.4, "gold"), (3.0, 0.6, "purple"))):
        tube([(x, y, 5.2), (x, y, z - h + 0.3)], 0.012, kit.ink())
        turned([(0, -0.34), (0.16, -0.30), (0.24, 0), (0.16, 0.26), (0.05, 0.36), (0, 0.38)], clay(COLOURS[c], 0.3, 0.03, metal=0.6), (x, y, z - h))
        ball(0.17, (x, y - 0.13, z - h), glow((1, 0.66, 0.28), 6), (0.8, 0.6, 1.1), detail=18)


def independence(time, inside):
    bunting(inside, ("orange", "white", "green"))
    balloons(("orange", "white", "green"))


def new_year(time, inside):
    lights(inside, ((1, 0.75, 0.35), (1, 0.9, 0.7)))
    balloons(("gold", "black", "white"))


RANGOLI = {"diwali", "wedding", "sankranti", "onam"}   # it lies where the rug would be
DECOR = {"diwali": diwali, "christmas": christmas, "birthday": birthday, "wedding": wedding, "sankranti": sankranti, "onam": onam, "holi": holi, "eid": eid, "independence": independence, "new_year": new_year}
