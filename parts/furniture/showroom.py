"""A furniture showroom with a big window and hanging lamps."""
from blender import kit, things
from blender.kit import ball, box, clay, glow, tube
from blender.places import room, window

KIND = "place"
ABOUT = "furniture showroom: sofas, lamps, a large window"
INSIDE = True


def build(time, weather):
    room((0.50, 0.46, 0.40), clay((0.50, 0.44, 0.36), 0.25, 0.03, 4))
    window(time, 0.0, 3.55, wide=2.6, tall=2.0, weather=weather)
    cloth, second = clay((0.10, 0.24, 0.34), 0.95, 0.3, 24), clay((0.62, 0.30, 0.06), 0.95, 0.3, 24)
    for x, c in ((-1.75, cloth), (1.95, second)):
        box((1.9, 1.0, 0.45), (x, 2.55, 0.42), c, 0.15)
        box((1.9, 0.38, 1.05), (x, 2.98, 0.95), c, 0.17)
        for s in (-1, 1):
            box((0.34, 1.05, 0.75), (x + s * 0.95, 2.52, 0.55), c, 0.15)
    kit.group(lambda: things.THINGS["lamp"][0]("", time in ("evening", "night")), (0.1, 2.75, 0), size=1.35)
    for x in (-1.25, 0.0, 1.25):
        tube([(x, 2.1, 6), (x, 2.1, 4.35)], 0.014, kit.ink())
        ball(0.24, (x, 2.1, 4.12), glow((1, 0.78, 0.50), 4.0), (1, 1, 0.85), detail=28)
    kit.group(lambda: things.plant("", False), (3.7, 2.6, 0), size=1.7)
