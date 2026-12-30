"""A soft sofa that has heard everything."""
from blender import kit
from blender.kit import box, rod
from blender.things import paint

KIND = "thing"
ABOUT = "a soft sofa with two cushions, a character"
HEIGHT = 1.62
FACE = {"at": 1.30, "out": 0.24, "size": 1.05, "fit": True}
ALIVE = True
FLOOR = True


def build(colour, on):
    cloth, dark = paint(colour, "teal", 0.95, 0.35), kit.wood(0.9)
    box((2.5, 1.15, 0.42), (0, 0, 0.42), cloth, 0.16)
    box((2.5, 0.42, 1.10), (0, 0.42, 1.05), cloth, 0.19)
    for s in (-1, 1):
        box((0.40, 1.20, 0.82), (s * 1.28, -0.02, 0.62), cloth, 0.18)
        box((0.98, 0.95, 0.22), (s * 0.51, -0.10, 0.70), cloth, 0.10)
        for y in (-0.42, 0.42):
            rod(0.06, 0.24, (s * 1.18, y, 0.12), dark)
