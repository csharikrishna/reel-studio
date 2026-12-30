"""little house: an imported 3D model. Licence: CC0. See assets/3d/little_house/SOURCE.json."""
from blender.model import load_asset

KIND = "thing"
ABOUT = "a little house"
HEIGHT = 3.99
FACE = {'at': 3.192, 'out': 1.68, 'size': 1.676, 'fit': True}
ALIVE = True
FLOOR = True


def build(colour, on):
    load_asset("little_house/little-house.glb", height=HEIGHT, clay_look=True)
