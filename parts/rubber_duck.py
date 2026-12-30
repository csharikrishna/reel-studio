"""Cute yellow rubber duck toy (CC0 3D asset from Poly Haven)."""
import importlib.util
from pathlib import Path

KIND = "thing"
ABOUT = "a cute yellow rubber duck toy (CC0 3D model) for kids and funny stories"
HEIGHT = 0.68
HAND = 0.65
PLAY_SIZE = 1.5

_spec = importlib.util.spec_from_file_location("parts_mesh_helper", Path(__file__).with_name("_mesh.py"))
_mesh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mesh)


def build(colour, on):
    _mesh.load_asset("rubber_duck_toy/rubber_duck_toy.gltf", height=HEIGHT)
