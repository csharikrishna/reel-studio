"""A full bag of cement, a little proud of its weight."""
from blender.kit import ball, box, clay
from blender.things import paint

KIND = "thing"
ABOUT = "a bag of cement, heavy and full, a character"
HEIGHT = 1.5
FACE = {"at": 0.86, "out": 0.36, "size": 0.72, "fit": True}
ALIVE = True
HAND = 0.6


def build(colour, on):
    paper, band = clay((0.52, 0.44, 0.32), 0.95, 0.30, 9), paint(colour, "blue", 0.8)
    box((1.16, 0.66, 1.30), (0, 0, 0.68), paper, 0.26)
    ball(0.5, (0, -0.10, 0.66), paper, (1.12, 0.54, 1.10), detail=48)
    box((1.10, 0.20, 0.16), (0, 0, 1.38), paper, 0.05)
    box((1.10, 0.23, 0.07), (0, 0, 1.465), band, 0.03)
    box((1.19, 0.69, 0.12), (0, 0, 0.20), band, 0.05)
