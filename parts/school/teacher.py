"""A teacher in a saree with glasses and a pen behind the ear."""
from blender.kit import ball, clay, tube

KIND = "person"
ABOUT = "a teacher in a saree, glasses, a pencil behind the ear"
BASE = "woman"
LOOK = {"clothes": "saree", "colour": "maroon", "second": "gold", "extras": ["glasses", "bindi"]}


def head(figure):
    tube([(0.60, -0.34, 0.12), (0.66, 0.10, 0.20)], 0.032, clay((0.78, 0.45, 0.05), 0.5, 0))
    ball(0.034, (0.595, -0.36, 0.118), clay((0.7, 0.5, 0.3), 0.8, 0), detail=14)
