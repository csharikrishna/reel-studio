"""An ambulance with a blue lamp."""
import math

from blender.kit import ball, box, clay, glow, rod

KIND = "thing"
ABOUT = "a white ambulance; on: the blue lamp shines"
HEIGHT = 2.95
FACE = {"at": 1.08, "out": 1.12, "size": 1.15, "fit": True}
ALIVE = True
FLOOR = True


def build(colour, on):
    white, black, red = clay((0.76, 0.76, 0.74), 0.3, 0.03), clay((0.02, 0.02, 0.024), 0.6, 0.05), clay((0.62, 0.03, 0.03), 0.4, 0.02)
    box((2.1, 2.6, 2.1), (0, 0.75, 1.55), white, 0.24)
    box((2.0, 1.1, 1.05), (0, -0.55, 0.98), white, 0.28)           # the bonnet: a plain front for the face
    box((1.70, 0.12, 0.74), (0, -0.56, 1.94), clay((0.08, 0.15, 0.20), 0.05, 0), 0.10, (-0.10, 0, 0))
    box((2.08, 0.20, 0.24), (0, -1.05, 0.42), black, 0.06)
    for s in (-1, 1):
        rod(0.40, 0.30, (s * 0.90, -0.40, 0.40), black, (0, math.pi / 2, 0))
        rod(0.40, 0.30, (s * 0.90, 1.55, 0.40), black, (0, math.pi / 2, 0))
        ball(0.12, (s * 0.80, -1.08, 0.80), glow((1, 0.85, 0.6), 4 if on else 0.7), (1, 0.4, 1), detail=20)
        ball(0.12, (s * 1.14, -0.60, 1.72), black, (0.6, 0.5, 1.3), detail=20)
        box((0.02, 1.9, 0.20), (s * 1.056, 0.85, 1.35), red, 0.005)
    box((0.16, 0.05, 0.50), (0, -0.565, 2.46), red, 0.01)
    box((0.50, 0.05, 0.16), (0, -0.570, 2.46), red, 0.01)
    rod(0.17, 0.26, (0, 0.0, 2.72), glow((0.12, 0.35, 1.0), 14) if on else clay((0.05, 0.16, 0.50), 0.15, 0))
    ball(0.17, (0, 0.0, 2.80), glow((0.12, 0.35, 1.0), 14) if on else clay((0.05, 0.16, 0.50), 0.15, 0), (1, 1, 0.8), detail=24)
