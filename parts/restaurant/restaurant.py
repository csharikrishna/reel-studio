"""A small family restaurant with tables, a counter and warm lamps."""
from blender import kit, things
from blender.kit import ball, box, clay, glow, tube, turned
from blender.places import room, window

KIND = "place"
ABOUT = "family restaurant: tables, counter with steel pots, warm lamps"
INSIDE = True


def build(time, weather):
    room((0.44, 0.17, 0.09), clay((0.34, 0.30, 0.25), 0.4, 0.04, 6))
    window(time, 1.75, 3.6, wide=1.5, tall=1.9, weather=weather)
    wood, steel = kit.wood(1.3), clay((0.55, 0.56, 0.58), 0.25, 0.04, metal=1)
    box((3.1, 0.85, 1.45), (-1.55, 2.85, 0.72), wood, 0.05)
    box((3.3, 1.0, 0.10), (-1.55, 2.80, 1.50), clay((0.52, 0.48, 0.42), 0.3, 0.04), 0.03)
    for x, r, h in ((-2.45, 0.34, 0.50), (-1.60, 0.30, 0.62), (-0.80, 0.34, 0.44)):
        turned([(0, 0), (r * 0.9, 0), (r, 0.08), (r, h), (r + 0.05, h + 0.02), (0, h + 0.10)], steel, (x, 2.8, 1.55))
        ball(0.05, (x, 2.8, 1.70 + h), steel, detail=16)
    box((2.2, 0.06, 1.0), (-1.1, 3.42, 3.62), clay((0.025, 0.03, 0.028), 0.9, 0.05), 0.03)          # a board without words: lines of chalk
    for n in range(4):
        tube([(-2.0, 3.37, 3.95 - 0.21 * n), (-1.2 + 0.12 * (n % 2), 3.37, 3.95 - 0.21 * n)], 0.018, clay((0.8, 0.78, 0.7), 1, 0))
        tube([(-0.45, 3.37, 3.95 - 0.21 * n), (-0.22, 3.37, 3.95 - 0.21 * n)], 0.018, clay((0.8, 0.55, 0.2), 1, 0))
    for x in (1.7, 3.6):
        kit.group(lambda: things.table("", False), (x, 2.3, 0), size=0.95)
    kit.group(lambda: things.THINGS["plate"][0]("", False), (1.6, 2.2, 1.02), size=0.7)
    for x in (-1.3, 1.2):
        tube([(x, 2.2, 6), (x, 2.2, 4.55)], 0.015, kit.ink())
        turned([(0.36, 0), (0.30, 0.16), (0.08, 0.30), (0, 0.31)], clay((0.70, 0.40, 0.07), 0.4, 0.05), (x, 2.2, 4.2))
        ball(0.13, (x, 2.2, 4.20), glow((1, 0.70, 0.36), 14 if time in ("evening", "night") else 6), detail=20)
