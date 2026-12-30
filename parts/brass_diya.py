"""Ornate Indian brass diya lantern (CC0 3D asset from Poly Haven).

Demonstrates loading a real glTF model into Reel Studio via parts/_mesh.py."""
import importlib.util
from pathlib import Path

from blender import kit

KIND = "thing"
ABOUT = "an ornate brass diya lantern (CC0 3D model); on: warm glowing flame"
HEIGHT = 0.78
HAND = 0.78
PLAY_SIZE = 1.4
ON = True

_spec = importlib.util.spec_from_file_location("parts_mesh_helper", Path(__file__).with_name("_mesh.py"))
_mesh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mesh)


def build(colour, on):
    _mesh.load_asset("brass_diya_lantern/brass_diya_lantern.gltf", height=HEIGHT, drop=("chain", "connection"))
    if on:
        kit.flame((0, 0, HEIGHT * 0.44), 0.45, 12)
        kit.point_light((0, -0.18, HEIGHT * 0.50), 55, (1.0, 0.62, 0.25), 0.14)
