"""A golden cup for the winner.

Learn here: `metal=1` turns clay into metal. The same list of points mirrored with `for s in (-1, 1)` makes two handles."""
from blender.kit import box, clay, tube, turned
from blender.things import COLOURS

KIND = "thing"
ABOUT = "a golden winner's cup on a dark base"
HEIGHT = 1.22
FACE = {"at": 0.93, "out": 0.345, "size": 0.48, "round": 0.345}
ALIVE = True
HAND = 0.75
PLAY_SIZE = 1.5


def build(colour, on):
    gold = clay(COLOURS.get(colour, (0.86, 0.52, 0.12)), 0.20, 0.05, 12, metal=1)
    box((0.52, 0.52, 0.24), (0, 0, 0.12), clay((0.05, 0.03, 0.03), 0.4, 0.05), 0.04)
    turned([(0, 0.24), (0.20, 0.24), (0.16, 0.30), (0.06, 0.38), (0.07, 0.48), (0.20, 0.56), (0.31, 0.74), (0.345, 1.00), (0.37, 1.22), (0.34, 1.22), (0.30, 1.0), (0, 0.70)], gold)
    for s in (-1, 1):
        tube([(s * 0.33, 0, 1.10), (s * 0.58, 0, 1.08), (s * 0.54, 0, 0.78), (s * 0.27, 0, 0.68)], 0.035, gold)
