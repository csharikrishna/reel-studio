"""A nurse in teal with a small cap."""
from blender.kit import box, clay

KIND = "person"
ABOUT = "a nurse in teal clothes with a white cap"
BASE = "woman"
LOOK = {"clothes": "tshirt", "colour": "teal", "second": "teal", "hair_style": "bun", "extras": []}


def head(figure):
    white, red = clay((0.80, 0.80, 0.78), 0.8, 0.05), clay((0.60, 0.03, 0.03), 0.6, 0)
    box((0.62, 0.16, 0.26), (0, -0.36, 0.70), white, 0.06, (-0.45, 0, 0))
    box((0.15, 0.03, 0.05), (0, -0.462, 0.715), red, 0.008, (-0.45, 0, 0))
    box((0.05, 0.03, 0.15), (0, -0.464, 0.715), red, 0.008, (-0.45, 0, 0))
