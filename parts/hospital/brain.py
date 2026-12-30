"""A pink brain that has something to say."""
from blender.kit import ball, clay, rod, tube
from blender.things import paint

KIND = "thing"
ABOUT = "a pink brain, a character for health and learning"
HEIGHT = 1.4
FACE = {"at": 0.72, "out": 0.66, "size": 0.86, "fit": True}
ALIVE = True
HAND = 0.5
PLAY_SIZE = 1.2


def build(colour, on):
    pink = clay((0.66, 0.25, 0.27), 0.45, 0.05, soft=0.2) if not colour else paint(colour, "pink", 0.45)
    ball(0.70, (0, 0.05, 0.72), pink, (1.05, 0.98, 0.88), detail=56)
    for s in (-1, 1):                                              # folds on the top and the sides, the front stays even
        for a, b, c in ((0.12, -0.30, 1.24), (0.40, -0.10, 1.18), (0.62, 0.05, 0.98), (0.68, 0.05, 0.66), (0.52, 0.30, 1.05), (0.30, 0.25, 1.30)):
            tube([(s * a, b - 0.14, c - 0.06), (s * (a + 0.07), b, c + 0.05), (s * (a - 0.02), b + 0.16, c), (s * (a + 0.05), b + 0.30, c - 0.06)], 0.105, pink, [0.7, 1.1, 1.0, 0.6])
    rod(0.17, 0.30, (0, 0.18, 0.15), pink)
