"""Vintage travel suitcase (CC0 3D asset from Poly Haven)."""
import importlib.util
from pathlib import Path

KIND = "thing"
ABOUT = "a vintage leather travel suitcase (CC0 3D model) for journeys and memories"
HEIGHT = 1.05
FLOOR = True

_spec = importlib.util.spec_from_file_location("parts_mesh_helper", Path(__file__).with_name("_mesh.py"))
_mesh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mesh)


def build(colour, on):
    _mesh.load_asset("vintage_suitcase/vintage_suitcase.gltf", height=HEIGHT, keep=("vintage_suitcase_02",))
