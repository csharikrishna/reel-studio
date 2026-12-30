"""Puts the files of the folder `parts` into the set. Runs inside Blender."""
import importlib.util
import sys
import traceback
from pathlib import Path

from . import people, places, things

FILMS, BROKEN = {}, {}


def _broken(name, reason):
    def build(*_):
        raise RuntimeError(f"parts/{name}.py does not work: {reason}")
    return build


def _poses(module):
    return (getattr(module, "BASE", "stand"), module.hands)


def load(listed):
    """`listed` is {name: file}, checked by the studio."""
    from . import scene
    sys.dont_write_bytecode = True
    for name, file in listed.items():
        try:
            rules = importlib.util.spec_from_file_location(f"part_{name}", Path(file))
            module = importlib.util.module_from_spec(rules)
            sys.modules[f"part_{name}"] = module  # so that one part can use another: from part_auto_rickshaw import build
            rules.loader.exec_module(module)
        except Exception as fault:
            traceback.print_exc()
            reason = BROKEN[name] = f"{type(fault).__name__}: {fault}"
            things.THINGS[name] = (_broken(name, reason), 1.0, None)
            places.PLACES[name] = (_broken(name, reason), True)
            continue
        kind = module.KIND
        if kind == "thing":
            face = getattr(module, "FACE", None)
            things.THINGS[name] = (module.build, module.HEIGHT, (face["at"], face["out"], face["size"]) if face else None)
            if face and face.get("fit"):
                things.FIT.add(name)
            if face and face.get("round"):
                things.ROUND[name] = face["round"]
            if getattr(module, "HAND", None):
                things.HAND[name] = module.HAND
            if getattr(module, "PLAY_SIZE", None):
                things.PLAY_SIZE[name] = module.PLAY_SIZE
            if getattr(module, "ON", False):
                things.LIT.add(name)
                things.BURNING.add(name)
            if getattr(module, "FLOOR", False):
                things.FLOOR.add(name)
        elif kind == "person":
            people.TYPES[name] = people.TYPES[module.BASE]
            people.WEAR[name] = module
        elif kind == "place":
            places.PLACES[name] = (module.build, bool(getattr(module, "INSIDE", True)))
        elif kind == "pose":
            people.POSES[name] = _poses(module)
            if hasattr(module, "legs"):
                people.LEGS[name] = module.legs
        elif kind == "move":
            scene.MOVES[name] = (module.STEPS, module.ORDER)
        elif kind == "film":
            FILMS[name] = module
