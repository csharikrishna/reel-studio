"""A pupil in school uniform with a big backpack."""
from blender.kit import ball, box, clay, tube

KIND = "person"
ABOUT = "a schoolgirl in uniform with a big blue backpack"
BASE = "girl"
LOOK = {"clothes": "dress", "colour": "blue", "hair_style": "braids"}


def body(figure, hip, top):
    w, bag, white = figure.width, clay((0.70, 0.12, 0.05), 0.8, 0.15), clay((0.76, 0.75, 0.70), 0.9, 0.1)
    box((0.86, 0.36, 0.92), (0, 0.56 * w, top - 0.42), bag, 0.14)
    box((0.60, 0.14, 0.42), (0, 0.76 * w, top - 0.62), bag, 0.06)
    for s in (-1, 1):
        tube([(s * 0.25, 0.30, top - 0.02), (s * 0.26, -0.20, top - 0.03), (s * 0.28, -0.355 * w, top - 0.30), (s * 0.34, -0.20, top - 0.66)], 0.052, bag)
        ball(0.13, (s * 0.12, -0.24, top - 0.02), white, (1.1, 0.5, 0.45), (0.3, s * 0.4, 0), detail=20)
    tube([(0, -0.30, top - 0.08), (0, -0.385 * w, top - 0.34)], 0.045, clay((0.55, 0.03, 0.05), 0.7, 0.05), [0.7, 1.3])
