"""A steel plate with rice, curries, papad and a sweet."""
import math

from blender.kit import ball, clay, turned

KIND = "thing"
ABOUT = "a full thali: rice, curries, pickle, papad, sweet"
HEIGHT = 0.45
HAND = 0.62


def build(colour, on):
    steel = clay((0.55, 0.56, 0.58), 0.25, 0.04, metal=1)
    turned([(0, 0), (0.92, 0), (1.02, 0.12), (0.97, 0.12), (0.88, 0.05), (0, 0.05)], steel)
    turned([(0, 0.04), (0.36, 0.04), (0.33, 0.20), (0.18, 0.34), (0, 0.38)], clay((0.78, 0.75, 0.66), 0.95, 0.9, 40), (0, -0.10, 0), squash=0.85)
    ball(0.11, (0, -0.14, 0.40), clay((0.75, 0.45, 0.06), 0.3, 0.05), (1.2, 1.1, 0.5), detail=20)
    for k, food in enumerate(((0.62, 0.30, 0.03), (0.50, 0.08, 0.02), (0.12, 0.24, 0.04), (0.72, 0.66, 0.55), (0.42, 0.20, 0.05))):
        a = math.radians(20 + 35 * k)
        at = (0.66 * math.cos(a), 0.10 + 0.52 * math.sin(a), 0.05)
        turned([(0, 0), (0.15, 0), (0.18, 0.16), (0.16, 0.16), (0.14, 0.03), (0, 0.03)], steel, at, sides=36)
        ball(0.15, (at[0], at[1], 0.17), clay(food, 0.45, 0.4, 22), (1, 1, 0.25), detail=20)
    turned([(0, 0), (0.34, 0.02), (0.33, 0.045), (0, 0.025)], clay((0.72, 0.46, 0.14), 0.9, 0.6, 16), (0.50, -0.42, 0.08))
    for dx in (0, 0.17):
        ball(0.10, (-0.62 + dx, -0.48, 0.13), clay((0.45, 0.14, 0.03), 0.35, 0.05), detail=20)
