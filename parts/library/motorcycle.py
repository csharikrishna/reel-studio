"""motorcycle: an imported 3D model. Licence: CC0. See assets/3d/motorcycle/SOURCE.json."""
from blender.model import load_asset

KIND = "thing"
ABOUT = "a motorcycle"
HEIGHT = 1.9
FACE = {'at': 0.855, 'out': 1.8, 'size': 0.916, 'fit': True}
ALIVE = True
FLOOR = True


def build(colour, on):
    load_asset("motorcycle/motorcycle.glb", height=HEIGHT, clay_look=True)
