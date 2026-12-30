"""One ribbed steel bar that stands upright: a tough character for steel and construction stories."""
from blender.kit import clay, ring, rod, turned
from blender.things import paint

KIND = "thing"
ABOUT = "a ribbed steel bar (TMT), strong and proud, a character"
HEIGHT = 2.6
FACE = {"at": 1.85, "out": 0.36, "size": 0.76, "fit": True}
ALIVE = True
HAND = 0.4
PLAY_SIZE = 1.0


def build(colour, on):
    steel = clay((0.30, 0.32, 0.36), 0.38, 0.10, metal=0.7) if not colour else paint(colour, "grey", 0.35)
    turned([(0, 0), (0.33, 0), (0.36, 0.04), (0.36, 2.54), (0.33, 2.60), (0, 2.60)], steel, steps=0)
    for k in range(5):                                            # ribs, but not where the face is
        ring(0.355, 0.045, (0, 0, 0.18 + 0.23 * k), steel, (0.32, 0, 0))
    for s in (-1, 1):
        rod(0.035, 2.5, (s * 0.365, 0, 1.28), steel)
    ring(0.355, 0.045, (0, 0, 2.42), steel, (0.18, 0, 0))
