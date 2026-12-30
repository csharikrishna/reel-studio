"""A bundle of steel bars, tied together, lying on two blocks."""
from blender import kit
from blender.kit import box, clay, rod, tube
from blender.things import paint

KIND = "thing"
ABOUT = "a bundle of steel bars on wooden blocks"
HEIGHT = 0.95
FLOOR = True


def build(colour, on):
    steel, tie, wood = clay((0.24, 0.26, 0.30), 0.35, 0.10, metal=0.8), paint(colour, "orange", 0.4), kit.wood(1.3)
    for x in (-0.8, 0.8):
        box((0.26, 0.95, 0.22), (x, 0, 0.11), wood, 0.03)
    for row, count in ((0, 6), (1, 5), (2, 4), (3, 3)):
        for n in range(count):
            rod(0.088, 2.9 + 0.12 * ((n + row) % 3), (0.05 * ((n * 3 + row) % 3), (n - (count - 1) / 2) * 0.172, 0.31 + 0.155 * row), steel, (0, 1.5708, 0))
    for x in (-0.95, 0.95):
        tube([(x, -0.56, 0.24), (x, -0.55, 0.40), (x, -0.30, 0.86), (x, 0, 0.90), (x, 0.30, 0.86), (x, 0.55, 0.40), (x, 0.56, 0.24)], 0.045, tie)
