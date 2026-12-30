"""A red heart, the kind that beats."""
from blender.kit import ball
from blender.things import paint

KIND = "thing"
ABOUT = "a red heart, a character for health and love"
HEIGHT = 1.4
FACE = {"at": 0.82, "out": 0.44, "size": 0.80, "fit": True}
ALIVE = True
HAND = 0.5
PLAY_SIZE = 1.2


def build(colour, on):
    red = paint(colour, "red", 0.28, 0.03)
    for s in (-1, 1):
        ball(0.44, (s * 0.31, 0, 0.98), red, (1.0, 0.86, 0.96), detail=48)
        for k in range(9):
            t = k / 8
            ball(0.44 - 0.30 * t, (s * 0.31 * (1 - t) ** 1.1, 0, 0.92 - 0.74 * t), red, (1.0, 0.86, 1.0), detail=36)
    ball(0.42, (0, 0, 0.78), red, (1.05, 0.88, 0.95), detail=40)
