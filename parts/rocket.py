"""A toy rocket that can start its engine.

Learn here: `glow` makes things that shine, `point_light` lets them light the ground, `on` switches both."""
import math

from blender import kit
from blender.kit import ball, box, clay, glow, ring, turned
from blender.things import paint

KIND = "thing"
ABOUT = "a round toy rocket with fins; on: the engine burns"
HEIGHT = 2.88
FACE = {"at": 1.55, "out": 0.51, "size": 0.74, "round": 0.51}
ALIVE = True
HAND = 0.30


def build(colour, on):
    hull, trim = clay((0.78, 0.75, 0.70), 0.35, 0.05), paint(colour, "red", 0.35)
    turned([(0, 0.34), (0.30, 0.34), (0.46, 0.70), (0.51, 1.30), (0.47, 1.95), (0.36, 2.30), (0, 2.32)], hull)
    turned([(0.385, 2.24), (0.30, 2.48), (0.14, 2.76), (0, 2.88)], trim)
    ring(0.475, 0.030, (0, 0, 0.80), trim)
    for k in range(3):                                           # three fins around the body
        a = math.radians(90 + 120 * k)
        box((0.10, 0.52, 0.80), (0.52 * math.cos(a), 0.52 * math.sin(a), 0.40), trim, 0.045, (0, 0, a - math.pi / 2))
    if on:
        for z, r, c, force in ((0.28, 0.17, (1.0, 0.75, 0.30), 9), (0.13, 0.11, (1.0, 0.42, 0.10), 7)):
            ball(r, (0, 0, z), glow(c, force), (1, 1, 1.15))
        kit.point_light((0, -0.7, 0.20), 160, (1.0, 0.55, 0.22), 0.25)
