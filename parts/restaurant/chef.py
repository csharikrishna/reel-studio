"""A cook with a tall white hat and an apron."""
import math

from blender.kit import ball, clay, ring, turned

KIND = "person"
ABOUT = "a chef with a tall white hat and apron"
BASE = "man"
LOOK = {"clothes": "shirt", "colour": "white", "second": "grey", "extras": ["moustache"]}


def head(figure):
    white = clay((0.80, 0.79, 0.75), 0.95, 0.12)
    turned([(0.50, 0.0), (0.52, 0.04), (0.50, 0.34), (0, 0.36)], white, (0, 0.08, 0.42))
    for k in range(7):
        a = math.pi * 2 * k / 7
        ball(0.27, (0.30 * math.cos(a), 0.08 + 0.30 * math.sin(a), 0.90), white, (1, 1, 0.9), detail=28)
    ball(0.36, (0, 0.08, 1.0), white, detail=28)


def body(figure, hip, top):
    w, cloth = figure.width, clay((0.62, 0.05, 0.05), 0.9, 0.15)
    ring(0.24, 0.07, (0, -0.02, top + 0.0), cloth, (0.2, 0, 0))
    ball(0.38, (0, -0.16 * w, hip + 0.12), clay((0.50, 0.04, 0.04), 0.95, 0.15), (1.0, 0.86, 1.05), detail=40)
