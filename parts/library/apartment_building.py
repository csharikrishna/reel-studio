"""apartment building: an imported 3D model. Licence: CC0. See assets/3d/apartment_building/SOURCE.json."""
from blender.model import load_asset

KIND = "thing"
ABOUT = "an apartment building"
HEIGHT = 6.0
FACE = {'at': 3.6, 'out': 1.476, 'size': 2.52, 'fit': True}
ALIVE = True
FLOOR = True


def build(colour, on):
    load_asset("apartment_building/apartment-building.glb", height=HEIGHT, clay_look=True)
