"""A globe on a stand."""
import math

from blender import kit
from blender.kit import ball, clay, tube, turned

KIND = "thing"
ABOUT = "a globe on a wooden stand, a character"
HEIGHT = 1.7
FACE = {"at": 0.98, "out": 0.60, "size": 0.84, "fit": True}
ALIVE = True
HAND = 0.42
PLAY_SIZE = 1.1


def build(colour, on):
    gold, land = clay((0.62, 0.38, 0.08), 0.3, 0.03, metal=0.8), clay((0.12, 0.36, 0.10), 0.8, 0.2)
    turned([(0, 0), (0.46, 0), (0.48, 0.06), (0.16, 0.16), (0.08, 0.34), (0, 0.35)], kit.wood(1.2))
    ball(0.62, (0, 0, 0.98), clay((0.05, 0.24, 0.46), 0.4, 0.05), detail=56)
    for x, z, a, b in ((-0.38, 1.33, 0.20, 0.15), (0.40, 1.30, 0.22, 0.14), (0.50, 0.70, 0.13, 0.17), (-0.47, 0.70, 0.12, 0.18), (0.05, 1.53, 0.20, 0.07)):
        y = -math.sqrt(max(0.6 ** 2 - x * x - (z - 0.98) ** 2, 0.0))
        ball(1, (x, y, z), land, (a, 0.07, b), (0, 0, math.atan2(x, -y) if y else 0), detail=24)
    tube([(0.71 * math.sin(a), 0, 0.98 + 0.71 * math.cos(a)) for a in (k * math.pi / 10 for k in range(11))], 0.035, gold)
    ball(0.055, (0, 0, 1.66), gold, detail=16)
