"""A site engineer: white helmet, papers under the arm."""
from blender.kit import clay, ring, turned

KIND = "person"
ABOUT = "a site engineer, a woman with a white helmet and a waistcoat"
BASE = "woman"
LOOK = {"clothes": "waistcoat", "colour": "teal", "second": "grey", "hair_style": "long", "extras": ["glasses"]}


def head(figure):
    shell = clay((0.80, 0.80, 0.78), 0.3, 0.02)
    turned([(0.68, 0.0), (0.70, 0.05), (0.66, 0.22), (0.54, 0.40), (0.32, 0.53), (0, 0.58)], shell, (0, 0.06, 0.40))
    ring(0.70, 0.05, (0, 0.0, 0.42), shell, (0.05, 0, 0))


def body(figure, hip, top):
    pass
