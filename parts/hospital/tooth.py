"""A white tooth: a good narrator for a dentist."""
from blender.kit import ball, clay, tube
from blender.things import paint

KIND = "thing"
ABOUT = "a white tooth, a character for dentists"
HEIGHT = 1.6
FACE = {"at": 0.98, "out": 0.50, "size": 0.86, "fit": True}
ALIVE = True
HAND = 0.42
PLAY_SIZE = 1.15


def build(colour, on):
    white = clay((0.80, 0.79, 0.74), 0.22, 0.03, soft=0.15) if not colour else paint(colour, "white", 0.25)
    ball(0.62, (0, 0, 1.00), white, (1.0, 0.80, 0.80), detail=56)
    for s in (-1, 1):
        ball(0.34, (s * 0.30, 0, 1.30), white, (1.0, 1.05, 0.88), detail=40)
        tube([(s * 0.30, 0, 0.90), (s * 0.34, 0, 0.45), (s * 0.26, 0, 0.06)], 0.29, white, [1.1, 0.80, 0.22])
