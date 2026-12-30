"""A concrete mixer truck from the front, its drum behind the cabin."""
from blender import kit
from blender.kit import ball, box, clay, glow, ring, rod, turned
from blender.things import paint

KIND = "thing"
ABOUT = "a concrete mixer truck with a striped drum"
HEIGHT = 3.3
FACE = {"at": 1.30, "out": 0.96, "size": 1.25, "fit": True}
ALIVE = True
FLOOR = True


def build(colour, on):
    coat, black, cream = paint(colour, "orange", 0.35), clay((0.02, 0.02, 0.024), 0.6, 0.05), clay((0.70, 0.66, 0.58), 0.5, 0.05)
    box((1.9, 1.5, 1.42), (0, -0.20, 1.30), coat, 0.20)            # the cabin, with a wide plain front for the face
    box((1.62, 0.06, 0.52), (0, -0.90, 1.86), clay((0.08, 0.14, 0.18), 0.08, 0), 0.10)
    box((2.0, 0.24, 0.26), (0, -0.92, 0.58), black, 0.06)
    for s in (-1, 1):
        rod(0.42, 0.34, (s * 0.86, -0.20, 0.42), black, (0, 1.5708, 0))
        rod(0.42, 0.34, (s * 0.86, 1.60, 0.42), black, (0, 1.5708, 0))
        ball(0.12, (s * 0.72, -1.03, 0.62), glow((1, 0.72, 0.36), 5 if on else 0.6), (1, 0.4, 1), detail=20)
        ball(0.12, (s * 1.08, -0.72, 1.86), black, (0.6, 0.5, 1.3), detail=20)
    def drum():
        turned([(0, -1.15), (0.55, -1.12), (0.98, -0.45), (1.02, 0.10), (0.62, 0.95), (0.40, 1.12), (0, 1.12)], cream)
        for z, r in ((-0.55, 0.935), (0.12, 1.02), (0.62, 0.82)):
            ring(r, 0.085, (0, 0, z), coat, (0.22, 0, 0))
    kit.group(drum, (0, 1.35, 2.15), (-0.95, 0, 0))
