"""green truck: an imported 3D model. Licence: CC0. See assets/3d/truck_green/SOURCE.json."""
from blender.model import load_asset

KIND = "thing"
ABOUT = "a green truck"
HEIGHT = 2.026
FACE = {'at': 1.62, 'out': 0.639, 'size': 0.998, 'fit': True}
ALIVE = True
FLOOR = True


def build(colour, on):
    load_asset("truck_green/truck-green.glb", height=HEIGHT, clay_look=True)
