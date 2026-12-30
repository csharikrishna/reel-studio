"""brick: an imported 3D model. Licence: CC0. See assets/3d/brick/SOURCE.json."""
from blender.model import load_asset

KIND = "thing"
ABOUT = "a brick"
HEIGHT = 1.2
FACE = {'at': 0.96, 'out': 0.6, 'size': 1.1, 'fit': True}
ALIVE = True
PLAY_SIZE = 1.2
HAND = 0.52


def build(colour, on):
    load_asset("brick/brick.glb", height=HEIGHT, clay_look=True)
