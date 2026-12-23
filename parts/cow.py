"""A cow who has seen everything.

Learn here: an animal is made of balls. A round head in front of a round body keeps it cute. `out` in FACE is the
distance from the middle of the part to the front of the head, `round` the radius of the head."""
from blender.kit import ball, clay, rod, tube, turned
from blender.things import paint

KIND = "thing"
ABOUT = "a white cow with brown spots, a bell and a patient face"
HEIGHT = 2.48
FACE = {"at": 1.86, "out": 0.97, "size": 0.74, "round": 0.61}
ALIVE = True
FLOOR = True


def build(colour, on):
    hide, spot, pink = paint(colour, "cream", 0.9, 0.35), clay((0.16, 0.07, 0.03), 0.9, 0.35, 30), clay((0.62, 0.30, 0.26), 0.7, 0.1)
    ball(0.86, (0, 0.55, 1.05), hide, (0.95, 1.30, 0.86), detail=48)
    for x, y, z, r in ((0.55, 0.45, 1.45, 0.42), (-0.62, 0.95, 1.20, 0.44)):
        ball(r, (x, y, z), spot, (0.9, 1.0, 0.8))
    for s in (-1, 1):
        for y in (0.0, 1.15):
            rod(0.17, 0.62, (s * 0.46, y, 0.33), hide)
            rod(0.18, 0.16, (s * 0.46, y, 0.08), spot)
        ball(0.20, (s * 0.76, -0.28, 1.94), hide, (1.5, 0.5, 0.75), (0, s * 0.25, 0))     # ears
        ball(0.12, (s * 0.78, -0.37, 1.94), pink, (1.5, 0.4, 0.7), (0, s * 0.25, 0))
        turned([(0.10, 0), (0.075, 0.14), (0, 0.30)], clay((0.62, 0.50, 0.34), 0.5, 0.1), (s * 0.34, -0.30, 2.18), sides=24)
        ball(0.045, (s * 0.13, -1.06, 1.30), spot, (1, 0.5, 1.2), detail=16)              # nostrils
    ball(0.62, (0, -0.36, 1.80), hide, (1.0, 0.98, 0.95), detail=56)
    ball(0.38, (0, -0.76, 1.32), pink, (1.10, 0.80, 0.48), detail=40)
    ball(0.07, (0, -0.72, 0.84), spot, detail=20)                                         # no red collar: under a face it looks like a second mouth
    turned([(0.15, 0), (0.13, 0.10), (0.05, 0.20), (0, 0.21)], clay((0.8, 0.5, 0.16), 0.25, 0.05, metal=1), (0, -0.72, 0.62), sides=32)
    tube([(0, 1.62, 1.35), (0.34, 1.85, 1.0), (0.42, 1.80, 0.6)], 0.045, hide)
    ball(0.10, (0.42, 1.80, 0.52), spot, (0.8, 0.8, 1.6))
