"""A doctor in a white coat.

Learn here: a person is one of the six built-in figures (BASE) with things put on. `body` is called again whenever
the figure is dressed anew, for example when it sits down. Arms and legs move by themselves."""
import math

from blender.kit import ball, box, clay, ring, tube

KIND = "person"
ABOUT = "a doctor in a white coat with a stethoscope"
BASE = "woman"
LOOK = {"clothes": "shirt", "colour": "white", "second": "teal", "hair": "black", "hair_style": "bun", "extras": ["glasses"]}


def head(figure):
    """(0, 0, 0) is the middle of the head, its radius is 0.62, the face looks towards -y."""
    ball(0.12, (0, -0.63, 0.40), clay((0.75, 0.78, 0.80), 0.12, 0, metal=1), (1, 0.35, 1))   # a head mirror
    ring(0.630, 0.030, (0, 0.09, 0.34), clay((0.10, 0.12, 0.14), 0.4, 0.05), (0.06, 0, 0))


def body(figure, hip, top):
    """hip and top are the heights of hips and shoulders in the pose of the moment."""
    w, dark = figure.width, clay((0.03, 0.05, 0.08), 0.4, 0)
    tube([(-0.20, -0.17, top + 0.02), (-0.24 * w, -0.38 * w, top - 0.32), (0.0, -0.44 * w, top - 0.56), (0.24 * w, -0.38 * w, top - 0.32), (0.20, -0.17, top + 0.02)], 0.024, dark)
    ball(0.075, (0.0, -0.455 * w, top - 0.60), clay((0.6, 0.62, 0.64), 0.2, 0, metal=1), (1, 0.45, 1))
    box((0.20, 0.03, 0.15), (0.20, -0.375 * w, top - 0.62), clay((0.62, 0.60, 0.56), 0.9, 0.05), 0.01, (0, 0, math.radians(24)))
