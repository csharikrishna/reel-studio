"""A carpenter with an apron and a pencil behind the ear."""
from blender.kit import ball, clay, tube

KIND = "person"
ABOUT = "a carpenter with a leather apron and a pencil behind the ear"
BASE = "man"
LOOK = {"clothes": "shirt", "colour": "green", "second": "brown", "hair_style": "curly", "extras": ["moustache", "beard"]}


def head(figure):
    tube([(0.60, -0.40, 0.10), (0.68, 0.08, 0.18)], 0.035, clay((0.75, 0.10, 0.05), 0.5, 0))


def body(figure, hip, top):
    w, hide = figure.width, clay((0.24, 0.10, 0.04), 0.7, 0.25, 12)
    ball(0.42, (0, -0.10 * w, hip + 0.18), hide, (0.96, 0.92, 1.05), detail=40)
    for s in (-1, 1):
        tube([(s * 0.18, -0.42 * w, hip + 0.40), (s * 0.20, -0.36 * w, top - 0.18), (s * 0.24, -0.10, top + 0.02), (s * 0.18, 0.30, top - 0.10)], 0.042, hide)
