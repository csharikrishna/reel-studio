"""An elephant with big ears.

Learn here: `tube` takes a list of widths, so a trunk or a tail gets thinner towards its end."""
from blender.kit import ball, clay, rod, tube
from blender.things import paint

KIND = "thing"
ABOUT = "a grey elephant with big ears who remembers everything"
HEIGHT = 2.96
FACE = {"at": 2.36, "out": 1.05, "size": 0.86, "round": 0.73}
ALIVE = True
FLOOR = True


def build(colour, on):
    skin, inner, ivory = paint(colour, "grey", 0.85, 0.45), clay((0.50, 0.28, 0.27), 0.8, 0.2), clay((0.82, 0.76, 0.62), 0.4, 0.05)
    ball(1.05, (0, 0.75, 1.40), skin, (1.0, 1.15, 0.95), detail=48)
    for s in (-1, 1):
        for y in (0.15, 1.35):
            rod(0.27, 0.95, (s * 0.52, y, 0.48), skin)
            for k in (-1, 0, 1):
                ball(0.075, (s * 0.52 + 0.14 * k, y - 0.25, 0.09), ivory, (1, 0.5, 0.9), detail=16)
        ball(0.66, (s * 0.98, -0.06, 2.20), skin, (0.92, 0.18, 1.05), (0, 0, s * -0.35))   # ears
        ball(0.52, (s * 0.98, -0.16, 2.18), inner, (0.90, 0.14, 1.02), (0, 0, s * -0.35))
        tube([(s * 0.34, -0.86, 1.68), (s * 0.40, -1.16, 1.48), (s * 0.38, -1.34, 1.56)], 0.075, ivory, [1, 0.8, 0.35])
    ball(0.74, (0, -0.32, 2.26), skin, (1.0, 0.99, 0.94), detail=56)
    tube([(0, -0.90, 1.78), (0, -1.20, 1.36), (0.04, -1.26, 0.95), (0.20, -1.42, 0.66), (0.40, -1.50, 0.80)], 0.19, skin, [1.0, 0.86, 0.70, 0.56, 0.46])
    tube([(0, 1.92, 1.55), (0.20, 2.10, 1.15), (0.22, 2.08, 0.8)], 0.05, skin)
