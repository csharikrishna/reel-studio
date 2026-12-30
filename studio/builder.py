"""Builds what a story needs and the studio does not have yet.

The language model writes a recipe: a list of simple shapes as plain data. The studio checks every number, builds it in
Blender, measures it, lets the model correct what is wrong, and keeps the result as a file in parts/built. From then on
it belongs to the studio, for every later video. Nothing a model writes is ever run as a program."""
import json
import math
import re

from . import brains, library, parts, stage
from .common import RUNTIME, SHAPES, Cancelled, StudioError, settings

HOME = parts.HOME / "built"
MOST = 70                   # shapes in one recipe
ROUNDS = 3                  # how often the model may correct itself
FINISHES = ("clay", "shiny", "metal", "cloth", "rough", "glass", "glow")
KINDS = {"ball": ("size",), "box": ("size",), "rod": ("radius", "length"), "ring": ("radius", "width"), "turned": ("profile",), "tube": ("points", "radius")}


def _number(value, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return round(min(max(float(value), low), high), 4)


def _row(value, count, low, high):
    if not isinstance(value, (list, tuple)) or not (count[0] <= len(value) <= count[1]):
        return None
    out = [_number(v, low, high) for v in value]
    return None if None in out else out


def _colour(value, main=True):
    if isinstance(value, str) and (value in stage.COLOURS or main and value == "main"):
        return value
    return _row(value, (3, 3), 0, 1) if isinstance(value, list) else None


def shapes(raw, reach=12.0):
    """(clean shapes, faults). Only known fields with sensible numbers get through."""
    clean, faults = [], []
    if not isinstance(raw, list) or not raw:
        return [], ["\"shapes\" must be a list with at least one shape."]
    if len(raw) > MOST:
        faults.append(f"{len(raw)} shapes are too many. Use at most {MOST}.")
    for number, item in enumerate(raw[:MOST], 1):
        kind = item.get("shape") if isinstance(item, dict) else None
        if kind not in KINDS:
            faults.append(f"shape {number}: \"shape\" must be one of {', '.join(KINDS)}.")
            continue
        one, wrong = {"shape": kind}, []
        if kind in ("ball", "box"):
            size = item.get("size")
            one["size"] = [_number(size, 0.005, 40)] * 3 if isinstance(size, (int, float)) else _row(size, (3, 3), 0.005, 40)
        if "radius" in KINDS[kind]:
            one["radius"] = _number(item.get("radius"), 0.004, 20)
        for key in ("length", "width"):
            if key in KINDS[kind]:
                one[key] = _number(item.get(key), 0.004, 40)
        if kind == "turned":
            rows = item.get("profile")
            one["profile"] = [_row(p, (2, 2), 0, 20) for p in rows] if isinstance(rows, list) and 2 <= len(rows) <= 24 else None
            one["squash"] = _number(item.get("squash", 1.0), 0.05, 4) or 1.0
        if kind == "tube":
            rows = item.get("points")
            one["points"] = [_row(p, (3, 3), -reach, 40) for p in rows] if isinstance(rows, list) and 2 <= len(rows) <= 16 else None
            widths = item.get("widths")
            if isinstance(widths, list) and one["points"] and len(widths) == len(one["points"]):
                one["widths"] = _row(widths, (2, 16), 0.02, 6)
        wrong += [f"\"{key}\" is missing or not a number" for key in KINDS[kind] if one.get(key) is None or isinstance(one[key], list) and None in one[key]]
        for key, limit in (("at", 40), ("turn", 360)):
            if item.get(key) is not None:
                one[key] = _row(item[key], (3, 3), -limit, limit)
                if one[key] is None:
                    wrong.append(f"\"{key}\" must be three numbers")
        one["colour"] = _colour(item.get("colour"))
        if one["colour"] is None:
            wrong.append("\"colour\" must be \"main\", a colour from the list or [red, green, blue] from 0 to 1")
        if item.get("finish") in FINISHES:
            one["finish"] = item["finish"]
        if kind == "box" and item.get("round") is not None:
            one["round"] = _number(item["round"], 0, 5) or 0.0
        if item.get("both_sides") is True:
            one["both_sides"] = True
        if wrong:
            faults.append(f"shape {number} ({kind}): {'; '.join(wrong)}.")
        else:
            clean.append(one)
    return clean, faults


def recipe(raw, kind):
    """(clean recipe, faults) of an answer."""
    raw = raw if isinstance(raw, dict) else {}
    out = {"about": " ".join(str(raw.get("about") or "").split())[:150]}
    if kind == "thing":
        out["height"] = _number(raw.get("height"), 0.1, 8)
        out["shapes"], faults = shapes(raw.get("shapes"))
        if out["height"] is None:
            faults.append("\"height\" is missing: a child is 2.7 high.")
        out["main"] = raw["main"] if raw.get("main") in stage.COLOURS else "red"
        out["face"], out["hand"] = raw.get("face") is not False, raw.get("hand") is True
        for shape in out["shapes"]:
            if shape["colour"] == "main":
                shape["main"] = out["main"]
        return out, faults
    out["shapes"], faults = shapes(raw["shapes"], 40) if raw.get("shapes") else ([], [])
    out["inside"], out["window"] = raw.get("inside") is not False, raw.get("window") is not False
    for key in ("wall", "floor", "rug"):
        if raw.get(key) in stage.COLOURS or key == "floor" and raw.get(key) == "wood":
            out[key] = raw[key]
    out["window_at"] = _number(raw.get("window_at", -1.4), -4, 4) or -1.4
    out["furniture"] = []
    for number, item in enumerate((raw.get("furniture") or [])[:14] if isinstance(raw.get("furniture"), list) else [], 1):
        at = _row(item.get("at"), (2, 3), -30, 30) if isinstance(item, dict) else None
        if at is None or item.get("what") not in stage.THINGS:
            faults.append(f"furniture {number}: \"what\" must be an object of the studio and \"at\" its place [x, y].")
            continue
        out["furniture"].append({"what": item["what"], "at": at, "size": _number(item.get("size", 1), 0.2, 4) or 1.0, "turn": _number(item.get("turn", 0), -360, 360) or 0.0, **({"colour": item["colour"]} if item.get("colour") in stage.COLOURS else {}), **({"on": True} if item.get("on") is True else {})})
    if not out["shapes"] and not out["furniture"]:
        faults.append("an empty place says nothing. Add furniture or shapes.")
    return out, faults


GUIDE = """You are a model maker in a clay animation studio. You build one {kind} from simple shapes, as data. Your answer is one JSON object, nothing else.

THE SPACE
x goes to the right, y goes away from the camera, z goes up. The front looks towards the camera, that is towards MINUS y. A child is 2.7 high, an adult 3.3, a cup 0.45, a table 1.1, a car 1.9. Angles are degrees around x, y, z.

THE SHAPES, in "shapes", at most 60
{{"shape": "ball", "size": [wide, deep, tall], "at": [x, y, z]}}            at is its middle. Different sizes make eggs, pebbles, leaves, lentils.
{{"shape": "box", "size": [wide, deep, tall], "at": [x, y, z], "round": 0.05}}   at is its middle, round is how soft the edges are.
{{"shape": "rod", "radius": 0.1, "length": 1, "at": [x, y, z]}}             it stands upright, at is its middle. "turn": [0, 90, 0] lays it from left to right, [90, 0, 0] from front to back (a wheel seen from the side of a car: [0, 90, 0]).
{{"shape": "ring", "radius": 0.5, "width": 0.05, "at": [x, y, z]}}          it lies flat. "turn": [90, 0, 0] lets it face the camera.
{{"shape": "turned", "profile": [[radius, height], ...], "at": [x, y, z]}}  as from a potter's wheel, from bottom to top: bowls, bottles, cones, hats, domes. at is the middle of its foot.
{{"shape": "tube", "points": [[x, y, z], ...], "radius": 0.05, "widths": [1, 1, 0.5]}}  a soft tube through the points: handles, ropes, tails, branches, smoke. widths are optional, one for each point.
Every shape has a "colour": "main" (the colour a story may change), one of {colours}, or [red, green, blue] from 0 to 1, darker than you think. Optional "finish": {finishes}. Optional "turn": [x, y, z]. Optional "both_sides": true builds it again as in a mirror at the other side (x becomes -x): use it for wheels, ears, arms, legs.

BUILD IT WELL
- First its big form, then what everybody recognises it by, then two or three loving details. 12 to 35 shapes are usually right.
- Like a toy: rounder, thicker and simpler than in reality. Nothing thinner than 0.03.
- Every shape touches or enters another one. Nothing hangs in the air.
- No letters, no brands, no logos.
"""

THING = """- "height": its height in the studio. Everything you build is scaled to it.
- "face": true when it could be a character. Then keep one large, plain, even area on the front for eyes and a mouth: at least 0.45 wide, in the upper half, with nothing in front of it.
- "hand": true when a person can hold it.
- "main": the usual colour for "main".
Answer: {{"about": "a few words that say what it is", "height": 1.2, "main": "red", "face": true, "hand": false, "shapes": [...]}}"""

PLACE = """- The characters stand between x -2.5 and 2.5 at y 0. NOTHING of yours may stand in front of y 1.6, except far to the sides (x beyond 4).
- A room has a back wall at y 3.5: furniture stands at y 2.2 to 3.1, pictures and shelves hang at y 3.35. Between x -3.5 and 3.5 is what the camera sees, up to about z 5.
- Outside, near things stand at y 2 to 8, large and far ones at y 10 to 25. The sky and the ground are there already.
- "furniture" takes ready objects: {things}. {{"what": "...", "at": [x, y], "size": 1, "turn": 0, "colour": ""}}
- "wall", "floor" (also "wood") and "rug": a colour from the list. "window": true or false, "window_at": its x.
Answer: {{"about": "name: what one sees there", "inside": true, "wall": "teal", "floor": "wood", "rug": "", "window": true, "window_at": -1.4, "furniture": [...], "shapes": [...]}}"""


def guide(kind):
    stage.refresh()
    text = GUIDE.format(kind="object" if kind == "thing" else "place", colours=", ".join(stage.COLOURS), finishes=", ".join(FINISHES))
    return text + (THING.format() if kind == "thing" else PLACE.format(things=", ".join(stage.THINGS[:140])))


def request(name, about, kind="thing", height=None):
    """The whole task as one text, for a coding assistant or a chat window."""
    return f"{guide(kind)}\n\nBUILD\n{name.replace('_', ' ')}: {about}" + (f"\nIt should be about {height} high." if height else "")


FILE = '''"""{title}: built by the studio for a story. Change the shapes as you like, or delete the file."""
from blender import recipe

KIND = "{kind}"
ABOUT = {about}
{facts}
RECIPE = {recipe}


'''
BUILD = {"thing": "def build(colour, on):\n    recipe.thing(RECIPE, HEIGHT, colour, on)\n", "place": "def build(time, weather):\n    recipe.place(RECIPE, time, weather)\n"}


def name_of(text):
    name = "_".join(re.findall(r"[a-z]+|\d+", str(text).lower()))[:24].strip("_")
    return name if len(name) > 1 and name[0].isalpha() else ""


def _write(name, kind, made, face, size):
    facts = [f"HEIGHT = {made['height']}"] if kind == "thing" else [f"INSIDE = {made['inside']}"]
    if kind == "thing":
        if face:
            facts += [f"FACE = {{'at': {face['at']}, 'out': {face['out']}, 'size': {face['size']}, 'fit': True}}", "ALIVE = True"]
            if made["height"] < 1.3:
                facts.append(f"PLAY_SIZE = {min(round(1.5 / made['height'], 1), 2.6)}")
        if made["height"] > 1.7 or max(size[:2]) > 2.4:
            facts.append("FLOOR = True")
        elif made["hand"]:
            facts.append(f"HAND = {round(min(0.62 / max(made['height'], size[0]), 1.6), 2)}")
    body = made["shapes"] if kind == "thing" else {k: v for k, v in made.items() if k != "about"}
    rows = ascii(body).replace("}, {", "},\n          {")
    HOME.mkdir(parents=True, exist_ok=True)
    path = HOME / f"{name}.py"
    about = made["about"] if len(made["about"]) >= 3 else name.replace("_", " ")
    path.write_text(FILE.format(title=name.replace("_", " "), kind=kind, about=json.dumps(about, ensure_ascii=True), facts="\n".join(facts), recipe=rows) + BUILD[kind], encoding="utf-8")
    return path


def make(name, kind, raw, tell=lambda text, part=0: None, cancelled=lambda: False):
    """Turn an answer into a part. Returns the faults; with none, the part is there."""
    stage.refresh()
    known = parts.load()[0]
    if name in known and known[name]["FILE"].parent != HOME or any(name in stage.CORE[k] for k in stage.CORE):
        return [f"the studio already has {name!r}."]
    made, faults = recipe(raw, kind)
    if faults:
        return faults
    face, size = None, (1, 1, 1)
    if kind == "thing":
        found = stage.measure([{"id": name, "recipe": made["shapes"], "height": made["height"]}], tell, cancelled)[name]
        if found.get("failed_because"):
            return [f"Blender cannot build it: {found['failed_because']}"]
        if found["wrong"]:
            return found["wrong"]
        size, face = found["size"], found["face"] if made["face"] else None
        if made["face"] and not face:
            faults = ["there is no even place for a face. Make a large plain area on the front (towards minus y), in the upper half, with nothing in front of it."]
        if max(size[:2]) > 5.5:
            faults.append(f"it is {max(size[:2]):.1f} wide, too much for an upright picture. Make it narrower or less high.")
        if faults:
            return faults
    file = _write(name, kind, made, face, size)
    stage.refresh()
    good, bad = parts.load()
    if name not in good:
        file.unlink()
        return [bad.get(f"built/{name}.py", "the studio cannot read it.")]
    facts = {k: v for k, v in good[name].items() if k != "FILE"}
    faults = stage.dry_run([{"id": name, "name": name, "kind": kind, "facts": facts}], RUNTIME / "looks", tell, cancelled)[name]
    if faults:
        file.unlink()
        stage.refresh()
    return faults


LOOK = """You see three pictures of a clay model that was built from your recipe{what}. Look at it as a stranger who was not told what it is.
If a stranger would recognise it, answer {{"good": true}}.
If not, answer with the complete better recipe in the same form, and "good": false. Repair what matters most: the big form, then the two things everybody knows it by."""


def build(name, about, kind="thing", height=None, tell=lambda text, part=0: None, cancelled=lambda: False):
    """Let the connected language model build something new. Returns the name, or raises a StudioError."""
    name = name_of(name)
    if not name:
        raise StudioError("Give it a short English name, for example samosa_cart.")
    if kind not in BUILD:
        raise StudioError("The studio can build a thing or a place.")
    title, task = name.replace("_", " "), request(name, about, kind, height)
    question, faults, answer = task, [], None
    for turn in range(ROUNDS):
        tell(f"Building something new: {title}" + (f" (try {turn + 1})" if turn else ""), 0.06)
        answer, _ = brains.ask("You answer with one JSON object and nothing else.", question, (), tell, cancelled, need="shapes")
        faults = make(name, kind, answer, tell, cancelled)
        if not faults:
            break
        question = f"{task}\n\nYOU ANSWERED\n{json.dumps(answer, ensure_ascii=False)[:14000]}\n\nCORRECT THIS\n- " + "\n- ".join(faults[:8]) + "\n\nAnswer with the complete corrected JSON object."
    if faults:
        raise StudioError(f"{title} could not be built: {faults[0]}")
    if settings()["review"]:
        _review(name, kind, about, answer, task, tell, cancelled)
    return name


def _review(name, kind, about, answer, task, tell, cancelled):
    """Show the model what it built, once. A better version replaces the first one, a worse one does not."""
    file = HOME / f"{name}.py"
    try:
        tell(f"Looking at {name.replace('_', ' ')}", 0.07)
        one = lambda **k: stage.form({"place": "plain", "time": "day", "shot": "wide", **k}, {})[0]
        views = [one(things=[{"what": name}]), one(angle="right", things=[{"what": name}]), one(people=[{"who": "girl"}], things=[{"what": name, "at": "right"}])] if kind == "thing" else [one(place=name), one(place=name, people=[{"who": "girl"}]), one(place=name, time="evening")]
        pictures, _ = stage.stills(dict(enumerate(views, 1)), {}, SHAPES["9:16"], RUNTIME / "looks", cancelled=cancelled)
        seen = [(f"Picture {n}", pictures[n].read_bytes()) for n in sorted(pictures)]
        if not seen:
            return
        better, _ = brains.ask("You answer with one JSON object and nothing else.", f"{task}\n\nYOUR RECIPE\n{json.dumps(answer, ensure_ascii=False)[:14000]}\n\n{LOOK.format(what=f': {name} ({about})')}", seen, tell, cancelled, need="good", must_see=True)
    except StudioError:
        return
    if better.get("good") is not False or not better.get("shapes"):
        return
    before = file.read_text(encoding="utf-8")
    if make(name, kind, better, tell, cancelled):
        file.write_text(before, encoding="utf-8")
        stage.refresh()


# ----------------------------------------------------------- what a story wishes for

MOST_BUILT = 2              # new things for one video, so that it does not take forever


def _names(answer):
    """Every place in an answer that names something: (container, key, kind)."""
    out = []
    for looks in (answer.get("players") or {}).values() if isinstance(answer.get("players"), dict) else ():
        if isinstance(looks, dict) and looks.get("type"):
            out.append((looks, "type", "thing"))
    for scene in answer.get("scenes") if isinstance(answer.get("scenes"), list) else ():
        form = scene.get("stage") if isinstance(scene, dict) else None
        if not isinstance(form, dict):
            continue
        out.append((form, "place", "place"))
        out.append((form, "focus", "any"))
        for part in (form, form.get("then") if isinstance(form.get("then"), dict) else {}):
            for item in part.get("things") or [] if isinstance(part.get("things"), list) else ():
                if isinstance(item, dict):
                    out.append((item, "what", "thing"))
            for item in part.get("people") or [] if isinstance(part.get("people"), list) else ():
                if isinstance(item, dict):
                    out += [(item, "who", "any"), (item, "holds", "thing"), (item, "look", "any")]
    return out


def wishes(answer):
    """What the story needs and the studio does not have: {name: {"kind", "about", "height"}}."""
    stage.refresh()
    have = {*stage.THINGS, *stage.PLACES, *stage.PEOPLE}
    found = {}
    listed = answer.get("wishes") if isinstance(answer.get("wishes"), list) else []
    used = {name_of(box.get(key)) for box, key, _ in _names(answer) if isinstance(box.get(key), str)}
    for item in listed[:6]:
        name = name_of(item.get("name")) if isinstance(item, dict) else ""
        if name and name not in have and name in used:
            found[name] = {"kind": "place" if item.get("kind") == "place" else "thing", "about": " ".join(str(item.get("about") or name).split())[:300], "height": _number(item.get("height"), 0.1, 8)}
    for box, key, kind in _names(answer):  # used without asking for it: it is missing all the same
        name = name_of(box.get(key)) if isinstance(box.get(key), str) else ""
        if kind in ("thing", "place") and key != "holds" and name and name not in have and name not in found:
            found[name] = {"kind": kind, "about": name.replace("_", " "), "height": None, "silent": True}
    return found


def rename(answer, old, new):
    for box, key, _ in _names(answer):
        if isinstance(box.get(key), str) and name_of(box[key]) == old:
            box[key] = new


def grant(answer, tell=lambda text, part=0: None, cancelled=lambda: False, may_build=True):
    """Find or build what the story wishes for, and put the right names into it. Returns notes for the person."""
    notes, built = [], 0
    for name, wish in wishes(answer).items():
        title = name.replace("_", " ")
        kinds = (wish["kind"],) if wish["kind"] == "place" else ("thing", "person")
        found = library.find(f"{name} {name} {wish['about'][:80]}", kinds, 3)
        exact = library.find(name, kinds, 1)
        if exact and exact[0][0] >= 2.4:
            rename(answer, name, exact[0][1])
            notes.append(f"{title.capitalize()}: the studio has {exact[0][1]}.")
            continue
        if may_build and built < MOST_BUILT and settings()["build_parts"] and not wish.get("silent") and brains.available():
            try:
                fresh = build(name, wish["about"], wish["kind"], wish["height"], tell, cancelled)
                built += 1
                rename(answer, name, fresh)
                notes.append(f"New in your studio, built for this story: {title}.")
                continue
            except Cancelled:
                raise
            except StudioError as fault:
                built += 1
                notes.append(str(fault) if "could not be built" in str(fault) else f"{title.capitalize()} could not be built: the language model did not answer.")
        library.remember_wish(name, wish["kind"], wish["about"])
        if found and found[0][0] >= 0.8:
            rename(answer, name, found[0][1])
            notes.append(f"{title.capitalize()} does not exist yet, so {found[0][1]} plays it.")
        else:
            notes.append(f"{title.capitalize()} does not exist yet and was left out.")
    return notes
