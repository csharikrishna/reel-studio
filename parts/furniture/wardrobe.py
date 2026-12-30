"""A tall wardrobe with two doors."""
from blender import kit
from blender.kit import ball, box, clay
from blender.things import paint

KIND = "thing"
ABOUT = "a tall wooden wardrobe with two doors, a character; on: one door is open"
HEIGHT = 3.3
FACE = {"at": 2.35, "out": 0.50, "size": 1.55, "fit": True}
ALIVE = True
FLOOR = True


def build(colour, on):
    wood, knob = kit.wood(1.6) if not colour else paint(colour, "brown", 0.6, 0.1), clay((0.72, 0.45, 0.10), 0.25, 0, metal=1)
    box((1.9, 0.92, 2.98), (0, 0, 1.67), wood, 0.05)
    box((2.08, 1.04, 0.16), (0, 0, 3.22), wood, 0.05)
    box((0.022, 0.03, 2.80), (0, -0.462, 1.66), clay((0.03, 0.02, 0.015), 0.9, 0), 0.002)
    for s in (-1, 1):
        box((0.72, 0.04, 0.95), (s * 0.47, -0.47, 0.82), wood, 0.03)
        ball(0.055, (s * 0.11, -0.52, 1.50), knob, detail=18)
        for y in (-0.32, 0.32):
            ball(0.10, (s * 0.80, y, 0.10), wood, detail=20)
