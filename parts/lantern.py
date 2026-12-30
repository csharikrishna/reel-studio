"""Vintage metal lantern (CC0 3D asset from Poly Haven)."""
import importlib.util
from pathlib import Path

from blender import kit

KIND = "thing"
ABOUT = "a vintage metal and glass lantern (CC0 3D model); on: glows warmly"
HEIGHT = 1.15
HAND = 0.72
PLAY_SIZE = 1.35
ON = True

_spec = importlib.util.spec_from_file_location("parts_mesh_helper", Path(__file__).with_name("_mesh.py"))
_mesh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mesh)


def build(colour, on):
    _mesh.load_asset("Lantern_01/Lantern_01.gltf", height=HEIGHT)
    if on:
        kit.flame((0, 0, HEIGHT * 0.34), 0.45, 12)
        kit.point_light((0, -0.20, HEIGHT * 0.42), 65, (1.0, 0.66, 0.30), 0.14)
