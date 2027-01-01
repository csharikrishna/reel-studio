"""New characters, objects, places, poses, movements and films for the 3D studio, one file each in the folder `parts`.

Subfolders: `library` for imported models, `built` for what the studio built for a story, others as you like.

The head of a part is plain data, so this file can read it without running it and without Blender. Everything that
builds something runs later, inside Blender (studio/blender/extra.py). A faulty part is left out and explained."""
import ast
import re

from .common import ROOT, StudioError

HOME = ROOT / "parts"
NEEDS = {"thing": ("build",), "person": (), "place": ("build",), "pose": ("hands",), "move": (), "film": ("build",)}
ORDERS = ("cycle", "swing", "slow", "speech", "quick", "shiver", "hop", "search")
CUE_SOUNDS = ("pop", "boing", "click", "shutter", "crunch", "sparkle", "sizzle", "step")
CUE_KEYS = frozenset({"sound", "at", "word", "offsets", "count", "every", "fractions", "seconds", "heavy", "max_fraction"})
_kept = [None, {}, {}]


def _number(value, low, high):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high


def _check_cues(cues):
    """Validate optional plain-data CUES list declared by a KIND = 'film' part."""
    if not isinstance(cues, list) or len(cues) > 24:
        return "CUES must be a list of at most 24 cue dictionaries."
    for idx, cue in enumerate(cues, 1):
        if not isinstance(cue, dict):
            return f"CUES[{idx}] must be a dictionary."
        extra = sorted(set(cue) - CUE_KEYS)
        if extra:
            return f"CUES[{idx}] has unknown key(s): {', '.join(extra)}."
        if cue.get("sound") not in CUE_SOUNDS:
            return f"CUES[{idx}]: sound must be one of: {', '.join(CUE_SOUNDS)}."
        if "at" in cue and not _number(cue["at"], 0, 60):
            return f"CUES[{idx}]: at must be a number from 0 to 60."
        if "word" in cue and (not isinstance(cue["word"], str) or not cue["word"].strip()):
            return f"CUES[{idx}]: word must be a non-empty string."
        if "count" in cue and (not isinstance(cue["count"], int) or isinstance(cue["count"], bool) or not 1 <= cue["count"] <= 20):
            return f"CUES[{idx}]: count must be an integer from 1 to 20."
        if "every" in cue and not _number(cue["every"], 0, 10):
            return f"CUES[{idx}]: every must be a number from 0 to 10."
        if "offsets" in cue and (not isinstance(cue["offsets"], list) or not cue["offsets"] or not all(_number(v, -10, 60) for v in cue["offsets"])):
            return f"CUES[{idx}]: offsets must be a non-empty list of numbers."
        if "fractions" in cue and (not isinstance(cue["fractions"], list) or not cue["fractions"] or not all(_number(v, 0, 1) for v in cue["fractions"])):
            return f"CUES[{idx}]: fractions must be a non-empty list of numbers from 0 to 1."
        if "seconds" in cue and not _number(cue["seconds"], 0.05, 10):
            return f"CUES[{idx}]: seconds must be a number from 0.05 to 10."
        if "heavy" in cue and not _number(cue["heavy"], 0.05, 5):
            return f"CUES[{idx}]: heavy must be a number from 0.05 to 5."
        if "max_fraction" in cue and not _number(cue["max_fraction"], 0, 1):
            return f"CUES[{idx}]: max_fraction must be a number from 0 to 1."
    return ""


def _read(path, taken):
    """(facts, fault) of one file."""
    from . import stage
    name = path.stem
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,23}", name):
        return None, "the file name is the name of the part: small letters, digits and _, at most 24 characters."
    if name in taken:
        return None, f"the studio already has something called {name!r}. Choose another file name."
    try:
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    except (SyntaxError, ValueError, OSError) as fault:
        return None, f"Python cannot read it: {fault}"
    facts, functions = {}, {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            functions[node.name] = len(node.args.args)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id.isupper():
            try:
                facts[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                facts[node.targets[0].id] = None  # colours and other values that only the builder needs
    kind = facts.get("KIND")
    if kind not in NEEDS:
        return None, f"KIND must be one of: {', '.join(NEEDS)}."
    for wanted in NEEDS[kind]:
        if wanted not in functions:
            return None, f"a {kind} needs the function {wanted}()."
    about = facts.get("ABOUT")
    if not isinstance(about, str) or not 3 <= len(about) <= 160:
        return None, "ABOUT must say in a few words what it is (3 to 160 characters). The director reads it."
    fault = ""
    if kind == "thing":
        face = facts.get("FACE")
        if not _number(facts.get("HEIGHT"), 0.05, 12):
            fault = "HEIGHT must be its height, 0.05 to 12. A child is 2.7 high."
        elif face is not None and not (isinstance(face, dict) and all(_number(face.get(k), -5, 12) for k in ("at", "out", "size"))):
            fault = 'FACE must be {"at": height of the face, "out": how far in front of the middle, "size": 0.3 to 1.2}, with "round": radius for a round body, or "fit": True for any other shape.'
        elif facts.get("ALIVE") and not face:
            fault = "ALIVE needs a FACE."
        elif functions["build"] != 2:
            fault = "build needs two arguments: build(colour, on)."
    elif kind == "person":
        if facts.get("BASE") not in stage.CORE["PEOPLE"]:
            fault = f"BASE must be one of: {', '.join(stage.CORE['PEOPLE'])}."
        elif facts.get("LOOK") is not None:
            _, wrong = stage.players({"x": {**facts["LOOK"], "type": facts["BASE"]}}, fresh=False) if isinstance(facts["LOOK"], dict) else ({}, ["LOOK must be a dictionary."])
            fault = " ".join(wrong)
    elif kind == "place" and functions["build"] != 2:
        fault = "build needs two arguments: build(time, weather)."
    elif kind == "pose":
        if facts.get("BASE", "stand") not in ("stand", "floor", "seat"):
            fault = "BASE must be stand, floor or seat."
        elif functions["hands"] != 4:
            fault = "hands needs four arguments: hands(side, top, head, hip)."
    elif kind == "move":
        steps = facts.get("STEPS")
        if not isinstance(steps, list) or not 1 <= len(steps) <= 6 or not all(isinstance(s, dict) and s and set(s) <= {"head", "hand", "hands", "up", "look", "mouth"} for s in steps):
            fault = "STEPS must be a list of 1 to 6 changes, each a dictionary with head, hand, hands, up, look or mouth."
        elif facts.get("ORDER") not in ORDERS:
            fault = f"ORDER must be one of: {', '.join(ORDERS)}."
    elif kind == "film":
        if not _number(facts.get("SECONDS"), 1, 8):
            fault = "SECONDS must be 1 to 8."
        elif facts.get("PLACE", "plain") not in stage.CORE["PLACES"] and facts.get("PLACE") is not None and not any(p.stem == facts["PLACE"] for p in files()):
            fault = f"PLACE {facts['PLACE']!r} does not exist."
        elif functions["build"] != 3:
            fault = "build needs three arguments: build(text, colour, frames)."
        elif facts.get("CUES") is not None:
            fault = _check_cues(facts["CUES"])
    return (None, fault) if fault else ({**facts, "NAME": name, "FILE": path}, "")


def files():
    """All part files: those in the folder itself, and those in its subfolders (library, built, packs)."""
    if not HOME.is_dir():
        return []
    found = [*HOME.glob("*.py"), *HOME.glob("*/*.py")]
    return sorted((p for p in found if not p.name.startswith("_") and not p.parent.name.startswith("_")), key=lambda p: (len(p.parts), str(p)))


def load():
    """All parts: ({name: facts}, {file name: fault}). Reads again only when a file changed."""
    from . import stage
    found = files()
    mark = [(str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in found]
    if mark != _kept[0]:
        taken = {*stage.CORE["PEOPLE"], *stage.CORE["THINGS"], *stage.CORE["PLACES"], *stage.CORE["POSES"], *stage.CORE["MOVES"], *stage.LOOKS, "left", "right", "center", "none"}
        good, bad = {}, {}
        for path in found:
            facts, fault = _read(path, taken) if path.stem not in good else (None, f"there are two files with this name: {good[path.stem]['FILE'].relative_to(HOME)} is used.")
            if fault:
                bad[path.relative_to(HOME).as_posix()] = fault
            else:
                good[path.stem] = facts
        _kept[:] = [mark, good, bad]
    return _kept[1], _kept[2]


def of(kind):
    return {name: facts for name, facts in load()[0].items() if facts["KIND"] == kind}


TEMPLATES = {
    "thing": '''"""{title}. Look at parts/kettle.py for a simple object and parts/cow.py for one that can play a part."""
from blender import kit
from blender.kit import ball, box, clay, rod, tube, turned
from blender.things import paint

KIND = "thing"
ABOUT = "a {title}"
HEIGHT = 0.8                      # a child is 2.7 high
FACE = {{"at": 0.42, "out": 0.30, "size": 0.55, "round": 0.30}}
ALIVE = True                      # it can be a character with feelings
HAND = 0.7                        # its size in somebody's hands; leave the line out if nobody can hold it


def build(colour, on):
    """Stands on the ground at (0, 0, 0) and looks towards -y. x is right, z is up."""
    body = paint(colour, "orange")
    turned([(0, 0), (0.26, 0.02), (0.30, 0.40), (0.20, 0.72), (0, 0.80)], body)
''',
    "person": '''"""{title}. Look at parts/doctor.py."""
from blender import kit
from blender.kit import ball, box, clay, ring, tube, turned

KIND = "person"
ABOUT = "a {title}"
BASE = "man"                      # girl, boy, woman, man, grandma or grandpa
LOOK = {{"colour": "blue", "second": "grey"}}


def head(figure):
    """Things on the head. (0, 0, 0) is its middle, its radius is 0.62, the face looks towards -y."""
    ball(0.30, (0, 0, 0.66), clay((0.6, 0.1, 0.1), 0.8), (1.6, 1.6, 0.5))


def body(figure, hip, top):
    """Things on the body. `hip` and `top` are the heights of hips and shoulders in the pose of the moment."""
''',
    "place": '''"""{title}. Look at parts/clinic.py for a room and parts/beach.py for a place outside."""
from blender import kit
from blender.kit import ball, box, clay, rod, sheet, tube, turned
from blender.places import frame, room, sky, window

KIND = "place"
ABOUT = "{title}: what one sees there"
INSIDE = True                     # a room; False for a place under the sky


def build(time, weather):
    """The characters stand between x -2.5 and 2.5 at y 0. Keep that free. The back wall is at y 3.5."""
    room((0.30, 0.36, 0.40), rug="teal")
    window(time, -1.3, 3.5, weather=weather)
''',
    "pose": '''"""{title}. Look at parts/facepalm.py."""
KIND = "pose"
ABOUT = "{title}"
BASE = "stand"                    # stand, floor or seat


def hands(side, top, head, hip):
    """Where a hand is: x, y, z, and how far the elbow points outwards (0 to 1.5). side is 1 for the right of the
    picture and -1 for the left. top, head and hip are heights. y is negative towards the camera."""
    return side * 0.5, -0.3, top - 0.4, 1.0
''',
    "move": '''"""{title}. Look at parts/groove.py."""
KIND = "move"
ABOUT = "{title}"
STEPS = [{{"head": (0.0, 0.0, 0.10), "up": 0.04}}, {{"head": (0.0, 0.0, -0.10), "up": 0.04}}]   # head: nod, turn, tilt
ORDER = "swing"                   # cycle, swing, slow, speech, quick, shiver, hop or search
''',
    "film": '''"""{title}. Look at parts/growth_bars.py first, then parts/coin_rain.py for real physics."""
from blender import kit
from blender.kit import ball, box, clay
from blender.things import paint

KIND = "film"
ABOUT = "{title}"
SECONDS = 3                       # it is filmed with 12 pictures a second, like real clay animation
PLACE, TIME, LIGHT = "plain", "day", "natural"


def build(text, colour, frames):
    """Build everything once. The returned function is called for every picture with t from 0 to 1."""
    thing = ball(0.6, (0, 0, 0.6), paint(colour, "red"))
    kit.camera((0, -9, 2.2), (0, 0, 1.2))

    def move(t):
        thing.location.z = 0.6 + 1.6 * abs(__import__("math").sin(t * 9.42))
    return move
''',
}


def new(kind, name):
    """Write a small working part to start from."""
    if kind not in TEMPLATES:
        raise StudioError(f"A part is one of: {', '.join(TEMPLATES)}.")
    path = HOME / f"{name}.py"
    if path.exists():
        raise StudioError(f"parts/{name}.py exists already.")
    HOME.mkdir(exist_ok=True)
    path.write_text(TEMPLATES[kind].format(title=name.replace("_", " ")), encoding="utf-8")
    fault = load()[1].get(path.name)
    if fault:
        path.unlink()
        raise StudioError(f"{name}: {fault}")
    return path
