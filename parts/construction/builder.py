"""A construction worker: helmet and orange vest over a shirt."""
from blender.kit import clay, turned

KIND = "person"
ABOUT = "a construction worker with yellow helmet and orange vest"
BASE = "man"
LOOK = {"clothes": "shirt", "colour": "sky", "second": "brown", "extras": ["helmet", "moustache"]}


def body(figure, hip, top):
    w, vest, shine = figure.width, clay((0.85, 0.22, 0.02), 0.8, 0.12, 20), clay((0.80, 0.82, 0.30), 0.4, 0.05)
    turned([(0.415 * w, hip + 0.10), (0.425 * w, hip + 0.30), (0.405 * w, top - 0.26), (0.345 * w, top - 0.08), (0.26, top - 0.02)], vest)
    for z in (hip + 0.24, hip + 0.44):
        turned([(0.432 * w, z), (0.434 * w, z + 0.075)], shine, steps=0)
