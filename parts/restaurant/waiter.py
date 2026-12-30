"""A waiter with a black waistcoat and a bow tie."""
from blender.kit import ball, clay, tube

KIND = "person"
ABOUT = "a waiter with waistcoat and bow tie"
BASE = "man"
LOOK = {"clothes": "shirt", "colour": "white", "second": "black", "hair_style": "side", "extras": []}


def body(figure, hip, top):
    w, black = figure.width, clay((0.025, 0.022, 0.028), 0.85, 0.12)
    for s in (-1, 1):
        tube([(s * 0.23, -0.31 * w, hip + 0.06), (s * 0.25, -0.31 * w, hip + 0.42), (s * 0.27, -0.22 * w, top - 0.06)], 0.145, black)
        ball(0.085, (s * 0.085, -0.335 * w, top - 0.02), clay((0.55, 0.03, 0.04), 0.7, 0.05), (1.1, 0.6, 0.8), detail=20)
    ball(0.04, (0, -0.35 * w, top - 0.02), clay((0.45, 0.02, 0.03), 0.7, 0.05), detail=16)
