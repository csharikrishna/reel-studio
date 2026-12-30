"""A golden, crisp dosa rolled on a plate with chutneys, a character with a smile."""
import math

from blender.kit import ball, clay, ring, rod, tube, turned

KIND = "thing"
ABOUT = "a big crisp masala dosa on a plate, a character"
HEIGHT = 1.0
FACE = {"at": 0.60, "out": 0.44, "size": 0.98, "fit": True}
ALIVE = True
HAND = 0.55
PLAY_SIZE = 1.1


def build(colour, on):
    crisp = clay((0.72, 0.36, 0.08), 0.75, 0.30, 7, second=(0.52, 0.20, 0.04))
    turned([(0, 0), (1.05, 0), (1.16, 0.10), (1.10, 0.10), (1.0, 0.05), (0, 0.05)], clay((0.55, 0.56, 0.58), 0.25, 0.04, metal=1), squash=0.62)
    rod(0.44, 1.62, (0, 0, 0.50), crisp, (0, math.pi / 2, 0))
    for s in (-1, 1):
        ring(0.40, 0.05, (s * 0.82, 0, 0.50), crisp, (0, math.pi / 2, 0))
        ball(0.33, (s * 0.80, 0, 0.50), clay((0.70, 0.46, 0.10), 0.9, 0.6, 18), (0.35, 1, 1), detail=28)
    tube([(-0.80, 0.10, 0.93), (0, 0.06, 0.95), (0.80, 0.10, 0.93)], 0.05, crisp, [0.6, 1, 0.6])
    for x, c in ((-0.62, (0.72, 0.70, 0.62)), (0.62, (0.55, 0.12, 0.03))):
        turned([(0, 0), (0.15, 0), (0.19, 0.13), (0, 0.13)], clay(c, 0.5, 0.3, 20), (x, -0.52, 0.06), sides=36)
