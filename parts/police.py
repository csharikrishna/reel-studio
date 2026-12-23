"""A police officer.

Learn here: a cap is a turned shape, a ring and a flat ball. Everything on the head stays outside radius 0.66."""
from blender.kit import ball, box, clay, ring, turned

KIND = "person"
ABOUT = "a police officer in khaki with a cap"
BASE = "man"
LOOK = {"colour": "cream", "second": "brown", "extras": ["moustache"]}

KHAKI, LEATHER, BRASS = (0.40, 0.27, 0.12), (0.06, 0.030, 0.016), (0.80, 0.50, 0.16)


def head(figure):
    cloth = clay(KHAKI, 0.85, 0.2, 30)
    turned([(0.70, 0), (0.72, 0.10), (0.90, 0.26), (0.84, 0.36), (0, 0.46)], cloth, (0, 0.05, 0.34))
    ring(0.70, 0.055, (0, 0.05, 0.38), clay(LEATHER, 0.4, 0.05))
    ball(0.40, (0, -0.62, 0.34), clay(LEATHER, 0.15, 0.02), (1.05, 0.85, 0.12), (0.22, 0, 0))
    ball(0.085, (0, -0.78, 0.55), clay(BRASS, 0.2, 0.05, metal=1), (1, 0.4, 1.2))


def body(figure, hip, top):
    w = figure.width
    turned([(0.415 * w, hip + 0.10), (0.428 * w, hip + 0.12), (0.428 * w, hip + 0.22), (0.412 * w, hip + 0.24)], clay(LEATHER, 0.4, 0.05), steps=0)
    box((0.16, 0.05, 0.13), (0, -0.435 * w, hip + 0.17), clay(BRASS, 0.2, 0.05, metal=1), 0.02)
    ball(0.055, (0.19, -0.365 * w, top - 0.32), clay(BRASS, 0.2, 0.05, metal=1), (1, 0.4, 1.1), detail=20)
    for s in (-1, 1):
        box((0.17, 0.15, 0.035), (s * 0.33 * w, -0.02, top + 0.01), clay(LEATHER, 0.4, 0.05), 0.012, (0, s * 0.45, 0))
