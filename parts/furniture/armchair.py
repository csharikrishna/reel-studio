"""An old armchair with a high back."""
from blender import kit
from blender.kit import box, rod
from blender.things import paint

KIND = "thing"
ABOUT = "a cosy armchair with a high back, a character"
HEIGHT = 2.0
FACE = {"at": 1.48, "out": 0.22, "size": 1.20, "fit": True}
ALIVE = True
FLOOR = True


def build(colour, on):
    cloth, dark = paint(colour, "maroon", 0.95, 0.35), kit.wood(0.9)
    box((1.55, 1.15, 0.46), (0, 0, 0.46), cloth, 0.17)
    box((1.42, 0.40, 1.56), (0, 0.42, 1.22), cloth, 0.22)
    box((1.02, 0.95, 0.24), (0, -0.12, 0.76), cloth, 0.11)
    for s in (-1, 1):
        box((0.36, 1.18, 0.86), (s * 0.74, -0.02, 0.68), cloth, 0.17)
        for y in (-0.42, 0.42):
            rod(0.06, 0.26, (s * 0.66, y, 0.13), dark)
