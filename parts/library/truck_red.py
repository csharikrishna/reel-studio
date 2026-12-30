"""red truck: an imported 3D model. Licence: CC0. See assets/3d/truck_red/SOURCE.json."""
from blender.model import load_asset

KIND = "thing"
ABOUT = "a red truck"
HEIGHT = 1.95
FACE = {'at': 0.975, 'out': 2.1, 'size': 1.1, 'fit': True}
ALIVE = True
FLOOR = True


def build(colour, on):
    load_asset("truck_red/truck-red.glb", height=HEIGHT, clay_look=True)
