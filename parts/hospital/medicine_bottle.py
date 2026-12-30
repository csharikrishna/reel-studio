"""A brown medicine bottle with a white label."""
from blender.kit import clay, turned
from blender.things import paint

KIND = "thing"
ABOUT = "a brown medicine bottle, a character"
HEIGHT = 1.4
FACE = {"at": 0.52, "out": 0.41, "size": 0.62, "fit": True}
ALIVE = True
HAND = 0.42
PLAY_SIZE = 1.2


def build(colour, on):
    glass, label = clay((0.30, 0.10, 0.02), 0.12, 0.02), clay((0.78, 0.76, 0.70), 0.85, 0.04)
    turned([(0, 0), (0.36, 0), (0.40, 0.05), (0.40, 0.86), (0.33, 0.98), (0.17, 1.08), (0.17, 1.18), (0, 1.19)], glass)
    turned([(0.408, 0.16), (0.412, 0.18), (0.412, 0.80), (0.408, 0.82)], label, steps=0)
    turned([(0, 1.12), (0.23, 1.12), (0.24, 1.15), (0.24, 1.36), (0.21, 1.40), (0, 1.40)], paint(colour, "white", 0.5), steps=0)
