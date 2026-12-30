"""A yellow pencil with a sharp mind."""
from blender.kit import clay, turned
from blender.things import paint

KIND = "thing"
ABOUT = "a yellow pencil, a character"
HEIGHT = 2.4
FACE = {"at": 1.22, "out": 0.33, "size": 0.58, "fit": True}
ALIVE = True
HAND = 0.36


def build(colour, on):
    coat, wood = paint(colour, "yellow", 0.4), clay((0.66, 0.44, 0.24), 0.9, 0.1)
    turned([(0, 0), (0.28, 0.0), (0.31, 0.05), (0.31, 0.24), (0, 0.25)], clay((0.70, 0.22, 0.26), 0.8, 0.05))
    turned([(0.33, 0.22), (0.34, 0.26), (0.33, 0.30), (0.34, 0.34), (0.33, 0.40), (0, 0.41)], clay((0.55, 0.56, 0.58), 0.3, 0, metal=1), steps=0)
    turned([(0, 0.40), (0.33, 0.40), (0.33, 1.76), (0, 1.77)], coat, steps=0)
    turned([(0.33, 1.75), (0.115, 2.20), (0, 2.21)], wood, steps=0)
    turned([(0.118, 2.19), (0.03, 2.38), (0, 2.40)], clay((0.03, 0.03, 0.035), 0.5, 0), steps=0)
