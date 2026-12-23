"""A child who wants to go to the moon.

Learn here: how to put something large around a head without hiding the face. The helmet lies behind it, the ring
frames it, and nothing is in front of y -0.45 near the eyes."""
import math

from blender.kit import ball, box, clay, glow, ring, tube

KIND = "person"
ABOUT = "a child in a white space suit with an open round helmet"
BASE = "boy"
LOOK = {"colour": "white", "second": "white"}


def head(figure):
    shell, orange = clay((0.80, 0.78, 0.74), 0.35, 0.04), clay((0.75, 0.20, 0.03), 0.35, 0.05)
    ball(0.80, (0, 0.30, 0.05), shell, (1.04, 0.84, 1.02), detail=56)
    ring(0.74, 0.070, (0, -0.06, 0.04), orange, (math.pi / 2, 0, 0))
    tube([(0.66, 0.10, 0.55), (0.70, 0.08, 0.86)], 0.020, shell)
    ball(0.055, (0.70, 0.08, 0.90), glow((1.0, 0.25, 0.12), 5), detail=20)


def body(figure, hip, top):
    w, grey = figure.width, clay((0.35, 0.36, 0.40), 0.45, 0.05)
    box((0.72, 0.34, 0.74), (0, 0.46, top - 0.34), grey, 0.10)                   # the pack on the back
    box((0.34, 0.08, 0.24), (0, -0.40 * w, top - 0.36), grey, 0.03)
    for k, tone in enumerate(((1.0, 0.25, 0.12), (0.3, 1.0, 0.5), (0.3, 0.6, 1.0))):
        ball(0.028, (-0.09 + 0.09 * k, -0.45 * w, top - 0.32), glow(tone, 3), detail=16)
    ring(0.30, 0.05, (0, 0, top + 0.03), clay((0.75, 0.20, 0.03), 0.35, 0.05))
