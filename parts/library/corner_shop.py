"""corner shop: an imported 3D model. Licence: CC0. See assets/3d/corner_shop/SOURCE.json."""
from blender.model import load_asset

KIND = "thing"
ABOUT = "a corner shop"
HEIGHT = 4.0
FACE = {'at': 3.0, 'out': 1.5, 'size': 1.68, 'fit': True}
ALIVE = True
FLOOR = True


def build(colour, on):
    load_asset("corner_shop/corner-shop.glb", height=HEIGHT, clay_look=True)
