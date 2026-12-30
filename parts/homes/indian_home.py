"""The front room of an old South Indian house."""
import math

from blender import kit
from blender.kit import ball, box, clay, glow, tube, turned
from blender.places import room, window

KIND = "place"
ABOUT = "old Indian home: red floor, wooden pillars, swing, lamp corner"
INSIDE = True


def build(time, weather):
    room((0.58, 0.44, 0.22), clay((0.30, 0.045, 0.030), 0.22, 0.04, 5))
    window(time, 1.45, 3.45, wide=1.5, tall=1.9, weather=weather)
    wood, brass = kit.wood(0.8), clay((0.70, 0.42, 0.09), 0.25, 0.05, metal=1)
    for x in (-2.9, 2.9):                                          # carved pillars
        turned([(0, 0), (0.30, 0), (0.30, 0.22), (0.20, 0.30), (0.17, 2.0), (0.22, 2.4), (0.17, 2.8), (0.18, 4.6), (0.32, 4.9), (0, 5.0)], wood, (x, 2.2, 0), sides=40)
    for x in (-1.95, -0.25):                                       # the swing
        tube([(x, 2.55, 6), (x, 2.55, 0.92)], 0.026, brass)
    box((2.0, 0.82, 0.12), (-1.10, 2.55, 0.88), wood, 0.04)
    ball(0.26, (-1.72, 2.55, 1.10), clay((0.55, 0.05, 0.05), 0.95, 0.2), (1.2, 1.1, 0.6), detail=28)
    box((1.05, 0.40, 0.08), (-1.1, 3.25, 2.75), wood, 0.02)        # the lamp corner
    turned([(0, 0), (0.17, 0), (0.05, 0.07), (0.04, 0.36), (0.16, 0.42), (0.17, 0.46), (0, 0.45)], brass, (-1.1, 3.2, 2.79), sides=36)
    ball(0.045, (-1.1, 3.05, 3.31), glow((1, 0.55, 0.15), 14), (0.8, 0.8, 1.7), detail=16)
    for k in range(9):
        a = math.pi * k / 8
        ball(0.06, (-1.1 + 0.46 * math.cos(a), 3.40, 3.05 + 0.62 * math.sin(a)), clay((0.80, 0.36, 0.03) if k % 2 else (0.78, 0.55, 0.05), 0.95, 0.1), detail=14)
