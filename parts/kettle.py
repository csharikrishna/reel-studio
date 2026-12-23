"""A tea kettle. The simplest kind of part: a few round shapes and two tubes.

Learn here: `turned` makes anything that could come from a potter's wheel, from a list of (radius, height).
`tube` makes handles, spouts, legs and tails through a list of points."""
from blender.kit import ball, clay, tube, turned
from blender.things import paint

KIND = "thing"
ABOUT = "a round tea kettle; on: it steams"
HEIGHT = 1.03
FACE = {"at": 0.36, "out": 0.475, "size": 0.62, "round": 0.475}   # `round` lets the face follow the belly
ALIVE = True
HAND = 0.6
PLAY_SIZE = 1.5                                                  # small things are larger when they play a part


def build(colour, on):
    coat, dark = paint(colour, "teal", 0.3), clay((0.03, 0.02, 0.02), 0.5, 0.05)
    turned([(0, 0), (0.34, 0), (0.44, 0.16), (0.45, 0.42), (0.34, 0.68), (0.20, 0.76), (0, 0.78)], coat)
    ball(0.07, (0, 0, 0.83), dark)
    tube([(0.38, 0, 0.36), (0.62, 0, 0.44), (0.72, 0, 0.72)], 0.085, coat, [1.2, 0.9, 0.7])
    tube([(-0.30, 0, 0.66), (-0.30, 0, 0.98), (0.30, 0, 0.98), (0.30, 0, 0.66)], 0.040, dark)
    if on:                                                       # "on" is true or false in the form: here, steam
        for x, z, r in ((0.80, 0.86, 0.08), (0.90, 1.00, 0.11), (0.84, 1.20, 0.15)):
            ball(r, (x, 0, z), clay((0.9, 0.9, 0.92), 1.0, 0.2, 5))
