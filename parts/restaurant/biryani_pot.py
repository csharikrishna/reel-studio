"""A big copper pot of biryani, sealed and steaming."""
from blender import kit
from blender.kit import ball, clay, ring, turned
from blender.things import paint

KIND = "thing"
ABOUT = "a big copper pot of biryani; on: the lid is up and it steams"
HEIGHT = 1.42
FACE = {"at": 0.62, "out": 0.70, "size": 0.86, "fit": True}
ALIVE = True
PLAY_SIZE = 1.2
HAND = 0.42


def build(colour, on):
    copper = clay((0.62, 0.25, 0.09), 0.28, 0.08, metal=0.8) if not colour else paint(colour, "orange", 0.3)
    turned([(0, 0), (0.45, 0), (0.70, 0.30), (0.72, 0.66), (0.60, 0.96), (0.66, 1.04), (0.60, 1.06), (0, 1.02)], copper)
    for s in (-1, 1):
        ring(0.13, 0.035, (s * 0.76, 0, 0.82), copper, (1.57, 0, 0))
    ball(0.56, (0, 0, 1.02), clay((0.74, 0.50, 0.14), 0.95, 1.0, 46), (1, 1, 0.26), detail=36)
    lift, lean = (0.10, 0.35) if on else (0.0, 0.0)
    def lid():
        turned([(0.66, 0), (0.62, 0.10), (0.30, 0.24), (0, 0.27)], copper)
        ball(0.075, (0, 0, 0.32), copper, detail=20)
    kit.group(lid, (0.22 if on else 0, 0.1 if on else 0, 1.05 + lift), (0, lean, 0))
