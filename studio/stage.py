"""The 3D studio: scenes with people and objects made of clay, built from a simple form and rendered by Blender.

No AI model draws here. Everything stands ready in the folder `blender`, so the same girl is the same girl in
every scene. This file checks the forms, starts Blender, and turns its pictures into movement."""
import json
import os
import platform
import re
import shutil
import subprocess
import threading
import time
from collections import OrderedDict
from pathlib import Path

import cv2
import numpy as np

from . import dialogue, enlarge, motion, parts
from .common import ROOT, RUNTIME, WINDOWS, Cancelled, StudioError, fingerprint, quiet_window, settings, write_json

HOME = RUNTIME / "blender"
LOG = RUNTIME / "blender.log"
KNOWN = RUNTIME / "blender.json"        # how fast it was here
VERSION = "1"                           # changes when the same form would give another picture
PACKAGE = "bpy==4.5.18" if platform.system() == "Darwin" and platform.machine() == "x86_64" else "bpy==5.0.1"

# ------------------------------------------------------------------ the form

PEOPLE = {"girl": "a girl of 7 with two braids", "boy": "a boy of 7", "woman": "a mother in a saree", "man": "a father in shirt and trousers", "grandma": "a grandmother with a white bun and glasses", "grandpa": "a grandfather, bald, with a white moustache and glasses",
          "toddler": "a child of 2, one curl", "teen_girl": "a girl of 16 in salwar, ponytail", "teen_boy": "a boy of 16 in a hoodie, spiky hair"}
ALIVE = ("robot", "dog", "cat", "phone", "clock", "wall_clock", "fridge", "oven", "washer", "tv", "laptop", "bulb", "candle", "cup", "tiffin", "book", "gift", "balloon", "kite", "bag", "plant", "mango", "cake", "coin", "box", "pot")
THINGS = ("teddy", "candle", "diya", "phone", "cup", "glass", "plate", "tiffin", "book", "letter", "gift", "ball", "balloon", "kite", "lamp", "clock", "wall_clock", "laptop", "bag", "fridge", "oven", "washer", "tv", "robot", "bulb",
          "plant", "flower", "mango", "cake", "coin", "money", "key", "umbrella", "bat", "camera", "box", "pot", "dog", "cat", "chair", "table", "tree")
HELD = ("teddy", "candle", "diya", "phone", "cup", "glass", "plate", "tiffin", "book", "letter", "gift", "ball", "balloon", "kite", "clock", "laptop", "bag", "plant", "flower", "mango", "cake", "coin", "money", "key", "umbrella", "bat", "camera", "box", "pot", "cat")
PLACES = {"bedroom": "bed, window, shelf", "living": "sofa, pictures, window", "kitchen": "counter, stove, jars", "classroom": "blackboard, desks", "office": "book shelf, window, clock", "street": "coloured houses, street lamp", "shop": "small tea and sweet stall with jars",
          "rooftop": "low wall, city, big sky", "park": "grass, trees, flowers", "plain": "a coloured backdrop and nothing else, for objects and ideas"}
TIMES, WEATHER = ("morning", "day", "evening", "night"), ("clear", "rain")
LIGHTS = {"natural": "daylight, or the room lamp at night", "lamp": "warm lamp", "dark": "only moonlight", "glow": "only a candle, flame or screen that is in the scene", "spot": "one spotlight, all else dark", "party": "pink and blue"}
SHOTS, ANGLES = ("far", "wide", "full", "medium", "close", "extreme"), ("eye", "low", "high", "top", "left", "right")
FACES = ("calm", "happy", "laughing", "sad", "crying", "scared", "surprised", "shocked", "angry", "annoyed", "proud", "smirk", "sleepy", "asleep", "worried", "thinking", "love", "talking", "excited", "bored", "confused", "shy", "relieved", "disgusted", "wink", "determined")
POSES = ("stand", "walk", "run", "wave", "point", "cheer", "shock", "hide", "think", "hips", "shrug", "crossed", "hold", "give", "pray", "hug", "sit", "sit_hold", "sit_wave", "sit_hide", "sit_think", "sit_cheer", "chair", "chair_hold", "chair_type", "chair_think", "chair_cheer", "sleep")
MOVES = ("nod", "shake", "tilt", "talk", "laugh", "tremble", "wave", "jump", "look_around", "type", "breathe", "bounce")
LOOKS = ("camera", "left", "right", "up", "down")
COLOURS = ("yellow", "red", "blue", "green", "pink", "white", "orange", "purple", "teal", "maroon", "brown", "grey", "black", "cream", "sky", "gold")
SKINS, HAIRS, STYLES, CLOTHES = ("light", "wheat", "brown", "dark"), ("black", "brown", "grey", "white"), ("short", "side", "spiky", "curly", "braids", "ponytail", "puffs", "bun", "long", "bald"), ("shirt", "tshirt", "hoodie", "jacket", "waistcoat", "kurta", "salwar", "dress", "saree")
EXTRAS = ("glasses", "no_glasses", "moustache", "beard", "bindi", "earrings", "flowers", "cap", "turban", "scarf", "helmet", "headphones", "crown")
SPOTS = ("left", "center", "right")
FLOORS = ("wood", "dark_wood", "tiles", "marble", "red_oxide", "carpet", "mud")
DECOR = {"diwali": "marigolds, lights, rangoli and small oil lamps", "christmas": "tree, gifts, lights", "birthday": "balloons and flags", "wedding": "flower pillars, garlands", "sankranti": "kites, sugar cane, rangoli (also Pongal)", "onam": "flower carpet, garlands",
         "holi": "splashes and heaps of colour", "eid": "crescent and lanterns", "independence": "orange, white and green flags", "new_year": "warm lights and balloons"}
COMING = ("walk", "run")
THING_SPOTS = ("left", "right", "front", "back", "table", "sky")
OPENABLE = ("box", "gift", "book", "laptop", "fridge", "oven")
PROP_STATES = ("open", "closed")
INITIAL_ACTIONS = ("hold", "sit", "stand")
TRANSITION_ACTIONS = ("pick_up", "put_down", "drop", "pass", "open", "close")
SUPPORTED_ACTIONS = INITIAL_ACTIONS + TRANSITION_ACTIONS
UNSUPPORTED_ACTIONS = ("fight", "punch", "kick", "climb", "swim", "fly", "drive", "cook", "pour", "cut", "break", "smash", "throw_catch", "carry_person", "ride", "hug_lift", "kiss", "write", "eat_bite", "drink_sip", "dance_partner", "fold", "tie", "sew")
OBJECT_ANIM_ACTIONS = TRANSITION_ACTIONS
ROUTING_MODES = ("hybrid_still", "object_anim", "full_3d")
MOST = 3                                # people in one picture
FILMS = {}
CORE = {"PEOPLE": PEOPLE, "ALIVE": ALIVE, "THINGS": THINGS, "HELD": HELD, "PLACES": PLACES, "POSES": POSES, "MOVES": MOVES}
_loaded = [None]


def refresh():
    """Add what the folder `parts` offers to the words above. Costs nothing when no file has changed."""
    good, _ = parts.load()
    if good is _loaded[0]:
        return
    kind = {k: {n: f for n, f in good.items() if f["KIND"] == k} for k in parts.NEEDS}
    things = kind["thing"]
    globals().update(
        PEOPLE={**CORE["PEOPLE"], **{n: f["ABOUT"] for n, f in kind["person"].items()}}, PLACES={**CORE["PLACES"], **{n: f["ABOUT"] for n, f in kind["place"].items()}},
        THINGS=(*CORE["THINGS"], *things), ALIVE=(*CORE["ALIVE"], *(n for n, f in things.items() if f.get("ALIVE"))), HELD=(*CORE["HELD"], *(n for n, f in things.items() if f.get("HAND"))),
        POSES=(*CORE["POSES"], *kind["pose"]), MOVES=(*CORE["MOVES"], *kind["move"]), FILMS=kind["film"])
    _loaded[0] = good


def offer(names, text="", most=60):
    """A list for the director that stays short when hundreds of models were imported: everything the studio is born
    with, then what the words of the idea ask for, then a changing choice of the rest."""
    known = parts.load()[0]
    more = [n for n in names if n in known]
    if len(more) <= most:
        return list(names)
    from . import library
    wanted = {name: n for n, (_, name, _, _) in enumerate(library.find(text, most=most))} if text else {}
    mixed = sorted(more, key=lambda n: (wanted.get(n, 999), known[n]["FILE"].parent != parts.HOME, fingerprint(text, n)))
    chosen = set(mixed[:most])
    return [n for n in names if n not in known or n in chosen]


def about(names, text=None):
    """Names for the director; what comes from the folder `parts` is explained."""
    known = parts.load()[0]
    names = offer(names, text) if text is not None else names
    return ", ".join(f"{n} ({known[n]['ABOUT']})" if n in known else n for n in names)


def players(raw, fresh=True):
    """The cast: a short name for everybody, and how they look. Returns (clean, faults)."""
    if fresh:
        refresh()
    clean, faults = {}, []
    if not isinstance(raw, dict):
        return {}, ["\"players\" must be an object: a short name for each character, and how they look."] if raw else []
    allowed = {"skin": SKINS, "hair": HAIRS, "hair_style": STYLES, "clothes": CLOTHES, "colour": COLOURS, "second": COLOURS}
    for name, looks in list(raw.items())[:8]:
        key = re.sub(r"[^\w]+", "_", str(name)).strip("_").lower()[:24]
        looks = looks if isinstance(looks, dict) else {"type": looks}
        kind = str(looks.get("type") or key).lower()
        if not key or kind not in PEOPLE and kind not in ALIVE:
            faults.append(f"Player {name!r}: type {kind!r} does not exist. Use one of: {', '.join((*PEOPLE, *ALIVE))}.")
            continue
        entry = {"type": kind}
        for field, values in allowed.items():
            if looks.get(field) in (None, ""):
                continue
            if looks[field] in values:
                entry[field] = looks[field]
            else:
                faults.append(f"Player {name!r}: {field} {looks[field]!r} does not exist. Use one of: {', '.join(values)}.")
        extras = [e for e in looks.get("extras") or [] if e in EXTRAS] if isinstance(looks.get("extras"), list) else None
        if extras is not None:
            entry["extras"] = extras
        clean[key] = entry
    return clean, faults


def sets(raw):
    """How the places of this story look: {place or "all": {"wall", "floor", "rug", "mirror", "decor"}}. Returns (clean, faults)."""
    refresh()
    clean, faults = {}, []
    for place, wish in raw.items() if isinstance(raw, dict) else ():
        if place not in PLACES and place != "all" or not isinstance(wish, dict):
            faults.append(f"sets: {place!r} must be a place, or \"all\", with a form like {{\"wall\": \"teal\"}}.")
            continue
        one = {}
        for key, allowed in (("wall", COLOURS), ("floor", FLOORS), ("rug", (*COLOURS, "none")), ("decor", DECOR)):
            value = str(wish.get(key) or "").strip().lower()
            if value and value in allowed:
                one[key] = value
            elif value and value != "none":
                faults.append(f"sets: {place}: {key} {value!r} does not exist. Use one of: {', '.join(allowed)}.")
        if wish.get("mirror") is True:
            one["mirror"] = True
        if one:
            clean[place] = one
    return clean, faults


# Colours that look good together. A new video without wishes for its rooms gets one of these, so that they do not all look the same.
HOMES = ({}, {"wall": "teal", "floor": "tiles", "rug": "maroon"}, {"wall": "yellow", "floor": "red_oxide", "rug": "none"}, {"wall": "pink", "floor": "marble", "rug": "cream"}, {"wall": "green", "floor": "wood", "rug": "orange"},
         {"wall": "sky", "floor": "tiles", "rug": "cream"}, {"wall": "cream", "floor": "red_oxide", "rug": "teal"}, {"wall": "orange", "floor": "dark_wood", "rug": "cream"}, {"wall": "purple", "floor": "carpet", "rug": "gold"}, {"wall": "blue", "floor": "dark_wood", "rug": "red"})


def vary(plan):
    """Give the rooms of a new video their own look, where the writer did not choose one. The same title gives the same look."""
    chosen, _ = sets(plan.get("sets"))
    for place in dict.fromkeys((s.get("stage") or {}).get("place") for s in plan["scenes"]):
        if place in ("bedroom", "living", "kitchen", "classroom", "office") and not any(k in chosen.get(place, {}) or k in chosen.get("all", {}) for k in ("wall", "floor")):
            number = int(fingerprint("home", plan.get("title"), place), 16)
            chosen[place] = {**HOMES[number % len(HOMES)], **({"mirror": True} if number // 64 % 2 and place != "classroom" else {}), **chosen.get(place, {})}
            if place == "kitchen":
                chosen[place].pop("rug", None)
    plan["sets"] = {k: v for k, v in chosen.items() if v}
    if not plan["sets"]:
        plan.pop("sets")


def form(raw, cast, where="stage"):
    """A checked form for one scene: (clean, faults). What is wrong is left out, so a picture is always possible."""
    faults = []
    if not isinstance(raw, dict):
        return {}, [f"{where}: \"stage\" must be a form."]
    refresh()

    def choose(value, allowed, what, default=""):
        if value in (None, ""):
            return default
        value = str(value).strip().lower()
        if value in allowed:
            return value
        faults.append(f"{where}: {what} {value!r} does not exist. Use one of: {', '.join(allowed)}.")
        return default

    def person(item, first=None):
        out, name = {}, re.sub(r"[^\w]+", "_", str(item.get("who") or "")).strip("_").lower()
        if name not in cast and name not in PEOPLE and name not in ALIVE:
            faults.append(f"{where}: {item.get('who')!r} is not one of the players ({', '.join(cast) or 'none yet'}).")
            return None
        out["who"] = name
        kind = (cast.get(name) or {"type": name})["type"]
        human = kind in PEOPLE
        checks = [("face", FACES, ""), ("does", MOVES, "")]
        if human:
            checks += [("pose", POSES, ""), ("holds", HELD, ""), ("holds_colour", COLOURS, "")]
        if first is None:
            checks += [("at", SPOTS, "")]
        for field, allowed, default in checks:
            value = choose(item.get(field), allowed, f"{name}: {field}", default)
            if value or (first is not None and field in item):
                out[field] = value
        for field in ("enters", "leaves"):
            if first is None and item.get(field) not in (None, "", False):
                how = choose(item[field], COMING, f"{name}: {field}")
                if how and str(out.get("pose") or "").startswith(("sit", "chair", "sleep")):
                    faults.append(f"{where}: {name}: \"{field}\" needs a pose on two feet, not {out['pose']}.")
                elif how:
                    out[field] = how
        look = str(item.get("look") or "").strip().lower()
        if look:
            known = {*LOOKS, *cast, *ALIVE, *THINGS, *PEOPLE}
            if look in known:
                out["look"] = look
            else:
                faults.append(f"{where}: {name}: look {look!r} does not exist. Use {', '.join(LOOKS)}, or the name of somebody or something in the picture.")
        if isinstance(item.get("on"), bool):
            out["on"] = item["on"]
        if item.get("action") not in (None, ""):
            act = str(item["action"]).strip().lower()
            if act in SUPPORTED_ACTIONS:
                out["action"] = act
            elif act in UNSUPPORTED_ACTIONS:
                faults.append(f"{where}: {name}: action {act!r} is not supported in 3D (supported: {', '.join(SUPPORTED_ACTIONS)}).")
            else:
                faults.append(f"{where}: {name}: action {act!r} does not exist. Use one of: {', '.join(SUPPORTED_ACTIONS)}.")
        if item.get("to") not in (None, ""):
            out["to"] = re.sub(r"[^\w]+", "_", str(item["to"])).strip("_").lower()
        if item.get("target") not in (None, ""):
            out["target"] = str(item["target"]).strip().lower()
        return out

    clean = {"place": choose(raw.get("place"), PLACES, "place", "plain"), "time": choose(raw.get("time"), TIMES, "time", "day"), "weather": choose(raw.get("weather"), WEATHER, "weather", "clear"),
             "light": choose(raw.get("light"), LIGHTS, "light", "natural"), "shot": choose(raw.get("shot"), SHOTS, "shot", "wide"), "angle": choose(raw.get("angle"), ANGLES, "angle", "eye"), "people": [], "things": []}
    if raw.get("film") not in (None, ""):
        film = choose(raw["film"], FILMS, "film")
        if film:
            text = re.sub(r"\s+", " ", str(raw.get("text") or "")).strip()[:40]
            if text and not FILMS[film].get("TEXT"):
                text = ""
            if any(ord(c) > 0x24F and not 0x2010 <= ord(c) <= 0x20BF for c in text):
                faults.append(f"{where}: clay letters exist only for English letters, digits and signs. Write \"text\" in English letters.")
                text = ""
            return {**clean, "place": "plain", "time": "day", "weather": "clear", "light": "natural", "film": film, "text": text, "colour": choose(raw.get("colour"), COLOURS, f"{film}: colour")}, faults
    given = [p for p in raw.get("people") or [] if isinstance(p, dict)] if isinstance(raw.get("people"), list) else []
    if len(given) > MOST:
        faults.append(f"{where}: {len(given)} characters do not fit into an upright picture. Use at most {MOST}, better 1 or 2.")
    for item in given[:MOST]:
        one = person(item)
        if one and one["who"] not in [p["who"] for p in clean["people"]]:
            clean["people"].append(one)
    for item in (raw.get("things") or [])[:5] if isinstance(raw.get("things"), list) else []:
        item = item if isinstance(item, dict) else {"what": item}
        what = choose(item.get("what"), THINGS, "thing")
        if what:
            entry = {"what": what, "at": choose(item.get("at"), THING_SPOTS, f"{what}: at", "front")}
            for field, allowed in (("colour", COLOURS), ("face", FACES)):
                value = choose(item.get(field), allowed, f"{what}: {field}")
                if value:
                    entry[field] = value
            if isinstance(item.get("on"), bool):
                entry["on"] = item["on"]
            if item.get("state") not in (None, ""):
                st = choose(item.get("state"), PROP_STATES, f"{what}: state")
                if st:
                    if what not in OPENABLE:
                        faults.append(f"{where}: {what} does not support open/close state (openable: {', '.join(OPENABLE)}).")
                    else:
                        entry["state"] = st
            if isinstance(item.get("size"), (int, float)):
                entry["size"] = min(max(float(item["size"]), 0.4), 2.5)
            clean["things"].append(entry)
    if not clean["people"] and not clean["things"] and clean["shot"] in ("full", "medium", "close", "extreme"):
        clean["shot"] = "wide"
    names = [p["who"] for p in clean["people"]] + [t["what"] for t in clean["things"]]
    focus = re.sub(r"[^\w]+", "_", str(raw.get("focus") or "")).strip("_").lower()
    if focus:
        if focus in names:
            clean["focus"] = focus
        else:
            faults.append(f"{where}: focus {focus!r} is not in the picture.")
    if clean["light"] == "glow" and not any(p.get("holds") in ("candle", "diya", "phone", "laptop") or (cast.get(p["who"]) or {"type": p["who"]})["type"] in ("candle", "phone", "tv", "laptop", "bulb", "robot") for p in clean["people"]) \
            and not any(t["what"] in ("candle", "diya", "phone", "lamp", "laptop", "tv", "bulb", "cake") for t in clean["things"]):
        clean["light"] = "dark"  # nothing glows here
    then = raw.get("then")
    if isinstance(then, dict) and then:
        change = {}
        light = choose(then.get("light"), LIGHTS, "then: light")
        if light and light != clean["light"]:
            change["light"] = light
        changed = [person(p, first=True) for p in then.get("people") or [] if isinstance(p, dict)] if isinstance(then.get("people"), list) else []
        changed = [p for p in changed if p and len(p) > 1 and p["who"] in names]
        if changed:
            change["people"] = changed
        lit = []
        for t in then.get("things") or [] if isinstance(then.get("things"), list) else ():
            if not isinstance(t, dict) or t.get("what") not in names:
                continue
            step = {"what": t["what"]}
            if isinstance(t.get("on"), bool):
                step["on"] = t["on"]
            if t.get("state") not in (None, ""):
                st = choose(t.get("state"), PROP_STATES, f"then: {t['what']}: state")
                if st:
                    if t["what"] not in OPENABLE:
                        faults.append(f"{where}: then: {t['what']} does not support open/close state (openable: {', '.join(OPENABLE)}).")
                    else:
                        step["state"] = st
            if len(step) > 1:
                lit.append(step)
        if lit:
            change["things"] = lit
        if change:
            change["on"] = re.sub(r"\s+", " ", str(then.get("on") or "")).strip()[:60]
            clean["then"] = change
    for one in clean["people"]:
        if one.get("leaves") and clean.get("then"):
            faults.append(f"{where}: {one['who']} cannot leave in a scene that has a \"then\". Let the change happen in the scene before.")
            one.pop("leaves")
        if one.get("action") == "sit" and (one.get("enters") or one.get("leaves")):
            faults.append(f"{where}: {one['who']}: action \"sit\" cannot be combined with enters/leaves.")
            one.pop("action", None)
    # Semantic validation for physical interaction actions across base people and then.people.
    thing_names = {t["what"] for t in clean["things"]}
    people_by_name = {p["who"]: p for p in clean["people"]}
    held_by_name = {p["who"]: str(p.get("holds") or "").strip().lower() for p in clean["people"] if p.get("holds")}
    all_held = set(held_by_name.values())
    # Track simulated ownership & props touched during `then` to reject conflicts and inconsistent ownership.
    sim_held = dict(held_by_name)
    sim_loose = set(thing_names)
    then_touched_props = {}
    for phase_name, p_list in (("people", clean["people"]), ("then", (clean.get("then") or {}).get("people") or [])):
        valid_phase_people = []
        for one in p_list:
            act = one.get("action")
            if not act:
                valid_phase_people.append(one)
                continue
            who = one["who"]
            base_p = people_by_name.get(who, {})
            actor_kind = (cast.get(who) or {"type": who})["type"]
            actor_is_human = actor_kind in PEOPLE
            if phase_name == "people" and act in TRANSITION_ACTIONS:
                faults.append(f"{where}: {who}: action {act!r} requires a \"then\" transition (initial people only support: {', '.join(INITIAL_ACTIONS)}).")
                one.pop("action", None)
                valid_phase_people.append(one)
                continue
            prop = str(one.get("target") or one.get("holds") or base_p.get("holds") or "").strip().lower()
            ok = True
            if act in ("hold", "pick_up", "put_down", "drop", "pass") and not actor_is_human:
                faults.append(f"{where}: {who} ({actor_kind}): non-human actors cannot hold or manipulate props ({act!r}).")
                ok = False
            elif act == "hold":
                if not prop:
                    faults.append(f"{where}: {who}: action \"hold\" requires a prop in \"holds\" or \"target\".")
                    ok = False
                elif prop not in HELD:
                    faults.append(f"{where}: {who}: {prop!r} cannot be held (holdable: {', '.join(HELD[:12])}, ...).")
                    ok = False
            elif act in ("pass", "pick_up", "put_down", "drop", "open", "close"):
                # Reject conflicting multiple actions targeting the same prop in one `then` block.
                if prop and prop in then_touched_props:
                    prev_who, prev_act = then_touched_props[prop]
                    faults.append(f"{where}: {who}: conflicting action {act!r} on {prop!r} (already targeted by {prev_who}:{prev_act} in the same \"then\").")
                    ok = False
                elif act == "pass":
                    target_person = str(one.get("to") or "").strip().lower()
                    if len(clean["people"]) < 2:
                        faults.append(f"{where}: {who}: action \"pass\" requires at least 2 people in the scene.")
                        ok = False
                    elif not target_person:
                        others = [n for n in people_by_name if n != who]
                        if len(others) == 1:
                            one["to"] = others[0]
                            target_person = others[0]
                        else:
                            faults.append(f"{where}: {who}: action \"pass\" requires \"to\" when more than 2 people are in the scene.")
                            ok = False
                    elif target_person not in people_by_name or target_person == who:
                        faults.append(f"{where}: {who}: action \"pass\" receiver {target_person!r} must be another player in the scene.")
                        ok = False
                    if (target_person in people_by_name and target_person != who
                            and (cast.get(target_person) or {"type": target_person})["type"] not in PEOPLE):
                        faults.append(f"{where}: {who}: action \"pass\" receiver {target_person!r} is non-human and cannot hold props.")
                        ok = False
                    if not prop:
                        faults.append(f"{where}: {who}: action \"pass\" requires an exact prop in \"holds\" or \"target\".")
                        ok = False
                    elif prop not in HELD:
                        faults.append(f"{where}: {who}: {prop!r} cannot be passed (must be holdable).")
                        ok = False
                    elif sim_held.get(who) != prop:
                        faults.append(f"{where}: {who}: action \"pass\" requires {who!r} to hold {prop!r} (cannot pass an unowned prop).")
                        ok = False
                    if ok:
                        sim_held.pop(who, None)
                        sim_held[target_person] = prop
                        then_touched_props[prop] = (who, act)
                elif act == "pick_up":
                    if not prop:
                        faults.append(f"{where}: {who}: action \"pick_up\" requires an exact prop in \"holds\" or \"target\".")
                        ok = False
                    elif prop not in HELD:
                        faults.append(f"{where}: {who}: {prop!r} cannot be picked up (must be holdable).")
                        ok = False
                    elif prop not in sim_loose and prop not in sim_held.values():
                        faults.append(f"{where}: {who}: action \"pick_up\" target {prop!r} is not in the scene's \"things\" or held by anyone.")
                        ok = False
                    elif sim_held.get(who) == prop:
                        faults.append(f"{where}: {who}: already holds {prop!r}.")
                        ok = False
                    if ok:
                        for owner_name, owner_prop in list(sim_held.items()):
                            if owner_prop == prop:
                                sim_held.pop(owner_name, None)
                        sim_loose.discard(prop)
                        sim_held[who] = prop
                        then_touched_props[prop] = (who, act)
                elif act in ("put_down", "drop"):
                    if not prop:
                        faults.append(f"{where}: {who}: action {act!r} requires an exact prop in \"holds\" or \"target\".")
                        ok = False
                    elif prop not in HELD:
                        faults.append(f"{where}: {who}: {prop!r} cannot be manipulated by {act!r} (must be holdable).")
                        ok = False
                    elif sim_held.get(who) != prop:
                        faults.append(f"{where}: {who}: action {act!r} requires {who!r} to hold {prop!r} (cannot {act} an unowned prop).")
                        ok = False
                    if ok:
                        sim_held.pop(who, None)
                        sim_loose.add(prop)
                        then_touched_props[prop] = (who, act)
                elif act in ("open", "close"):
                    if not prop:
                        faults.append(f"{where}: {who}: action {act!r} requires an exact openable prop in \"target\" or \"holds\" ({', '.join(OPENABLE)}).")
                        ok = False
                    elif prop not in OPENABLE:
                        faults.append(f"{where}: {who}: action {act!r} is not supported on {prop!r} (openable: {', '.join(OPENABLE)}).")
                        ok = False
                    elif prop not in sim_loose and prop not in sim_held.values():
                        faults.append(f"{where}: {who}: action {act!r} target {prop!r} is not in the scene.")
                        ok = False
                    if ok:
                        then_touched_props[prop] = (who, act)
            if not ok:
                one.pop("action", None)
                if phase_name == "then" and len(one) <= 1:
                    continue
            valid_phase_people.append(one)
        if phase_name == "then":
            if clean.get("then"):
                clean["then"]["people"] = valid_phase_people
                if not clean["then"]["people"] and not clean["then"].get("things") and not clean["then"].get("light"):
                    clean.pop("then", None)
        else:
            clean["people"] = valid_phase_people
    if clean["shot"] in ("close", "extreme") and any(one.pop(k, None) for one in clean["people"] for k in ("enters", "leaves")):
        faults.append(f"{where}: walking is not seen in a close-up. Use the shot wide or full.")
    return clean, faults


def asset_capabilities(name):
    """Pure-Python capability summary for a prop or player type (no Blender import required)."""
    key = str(name or "").strip().lower()
    return {
        "name": key,
        "holdable": key in HELD,
        "openable": key in OPENABLE,
        "sittable": key == "chair",
        "alive": key in ALIVE,
        "is_person": key in PEOPLE,
    }


def route_info(form):
    """Capability classification metadata for a stage form within the unified Blender+2.5D pipeline.

    Note: Reel Studio uses two player implementations (`FilmShot` for custom 12 fps film sequences,
    and `StageShot` for parallax stills, interaction/state `then` patches, and 12 fps walk frames).
    `mode` classifies the required stage capability:
    - "hybrid_still": `StageShot` parallax still + blink/talk/expression/pose patches.
    - "object_anim": `StageShot` with physical prop/state `then` transition patches.
    - "full_3d": `FilmShot` (custom film) or `StageShot` with 12 fps walking/running entry/exit frames.
    """
    form = form if isinstance(form, dict) else {}
    reasons, interactions, unsupported = [], [], []
    if form.get("film"):
        return {"mode": "full_3d", "reasons": [f"film:{form['film']}"], "interactions": [], "unsupported": []}
    for p in form.get("people") or ():
        if isinstance(p, dict):
            if p.get("enters"):
                reasons.append(f"{p.get('who')}:enters:{p['enters']}")
            if p.get("leaves"):
                reasons.append(f"{p.get('who')}:leaves:{p['leaves']}")
            act = str(p.get("action") or "").strip().lower()
            if act in UNSUPPORTED_ACTIONS:
                unsupported.append(f"{p.get('who')}:{act}")
            elif act in TRANSITION_ACTIONS:
                unsupported.append(f"{p.get('who')}:{act}:needs_then")
    then = form.get("then") if isinstance(form.get("then"), dict) else {}
    for p in then.get("people") or ():
        if isinstance(p, dict):
            act = str(p.get("action") or "").strip().lower()
            if act in UNSUPPORTED_ACTIONS:
                unsupported.append(f"{p.get('who')}:{act}")
            elif act in TRANSITION_ACTIONS:
                interactions.append(f"{p.get('who')}:{act}")
    for t in then.get("things") or ():
        if isinstance(t, dict):
            if t.get("state") in PROP_STATES:
                interactions.append(f"{t.get('what')}:{t['state']}")
            elif isinstance(t.get("on"), bool):
                interactions.append(f"{t.get('what')}:switch")
    if reasons:
        return {"mode": "full_3d", "reasons": reasons, "interactions": interactions, "unsupported": unsupported}
    if interactions:
        return {"mode": "object_anim", "reasons": interactions, "interactions": interactions, "unsupported": unsupported}
    return {"mode": "hybrid_still", "reasons": ["still+patches"], "interactions": [], "unsupported": unsupported}


def route_scene(form):
    """Return the capability-aware rendering route for a stage form: 'hybrid_still' | 'object_anim' | 'full_3d'."""
    return route_info(form)["mode"]


def check_visibility(actors_boxes, prop_boxes=(), margin=0.02, top_safe=0.0):
    """Check normalized camera-space boxes (left, right, bottom, top) in [0, 1] (y=0 bottom, y=1 top).

    Returns a list of human-readable issues for any actor face or held prop that is cut off or outside the frame,
    or overlaps the top title band when `top_safe > 0` (e.g. 0.22 reserves the top 22% of the frame)."""
    issues = []
    for name, box in (actors_boxes or {}).items():
        if not box or len(box) != 4:
            issues.append(f"{name}: missing projected face bounds.")
            continue
        left, right, bottom, top = box
        if left < -margin or right > 1.0 + margin or bottom < -margin or top > 1.0 + margin:
            issues.append(f"{name}: face is outside the frame ({left:.2f}..{right:.2f}, {bottom:.2f}..{top:.2f}).")
        elif top_safe > 0 and top > 1.0 - top_safe:
            issues.append(f"{name}: face overlaps the top title safe band (top={top:.2f} > {1.0 - top_safe:.2f}).")
    items = prop_boxes.items() if isinstance(prop_boxes, dict) else enumerate(prop_boxes or ())
    for label, box in items:
        if not box or len(box) != 4:
            continue
        left, right, bottom, top = box
        if left < -margin or right > 1.0 + margin or bottom < -margin or top > 1.0 + margin:
            issues.append(f"prop {label}: held prop is cut off or outside the frame ({left:.2f}..{right:.2f}, {bottom:.2f}..{top:.2f}).")
    return issues


def framing_issues(form, where="stage"):
    """Pure-Python composition check for a checked stage form (used by silent_test / check-plan)."""
    issues = []
    people_list = form.get("people") or []
    shot_kind = form.get("shot") or "wide"
    focus = form.get("focus") or ""
    if len(people_list) > 1 and shot_kind in ("close", "extreme") and focus:
        issues.append(f"{where}: {shot_kind} shot focuses on {focus!r} with {len(people_list)} people; other characters may be cropped out.")
    return issues


# ------------------------------------------------------------------- Blender

def python():
    path = HOME / ("Scripts/python.exe" if WINDOWS else "bin/python")
    return path if path.is_file() else None


def installed():
    return python() is not None and (HOME / ".ready").is_file()


def _environment():
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
    env.update(PYTHONIOENCODING="utf-8", PYTHONUTF8="1", UV_PYTHON_INSTALL_DIR=str(RUNTIME / "python"), UV_CACHE_DIR=str(RUNTIME / "cache"), UV_HTTP_TIMEOUT="300", UV_NO_CONFIG="1")
    return env


def install(tell=lambda text, part=0: None, cancelled=lambda: False):
    """Blender as a Python package, in a folder of its own: about 330 MB to download, 1 GB on the disk."""
    if installed():
        return look()
    uv = shutil.which("uv", path=str(RUNTIME) + os.pathsep + os.environ.get("PATH", ""))
    if not uv:
        raise StudioError("The installer tool uv is missing. Start the studio with its STUDIO file, which fetches it.")
    tell("Installing the 3D studio (Blender, about 330 MB)", 0.05)
    with open(LOG, "ab") as log:
        for command in ([uv, "venv", "-q", "--allow-existing", "--python", "3.11", str(HOME)], [uv, "pip", "install", "--python", str(python() or HOME / ("Scripts/python.exe" if WINDOWS else "bin/python")), PACKAGE]):
            for _ in (1, 2, 3):
                process = subprocess.Popen(command, env=_environment(), stdin=subprocess.DEVNULL, stdout=log, stderr=log, **quiet_window())
                began = time.monotonic()
                while process.poll() is None:
                    if cancelled():
                        process.kill()
                        process.wait()
                        raise Cancelled()
                    tell(f"Installing the 3D studio (Blender, about 330 MB, {int(time.monotonic() - began)} s so far)", 0.3)
                    time.sleep(0.5)
                if process.returncode == 0:
                    break
            else:
                lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-4:]
                raise StudioError("The 3D studio could not be installed. Check the internet connection and try again. From runtime/blender.log: " + " | ".join(lines)[-400:])
    tell("Testing the 3D studio", 0.9)
    found = look()
    (HOME / ".ready").write_text(PACKAGE, encoding="utf-8")
    tell("The 3D studio is installed", 1.0)
    return found


def look():
    """Which device renders here: {"device": "OPTIX", "name": ...}."""
    done = subprocess.run([str(python()), str(ROOT / "studio" / "blender" / "worker.py"), "--look"], capture_output=True, env=_environment(), timeout=300, **quiet_window())
    try:
        found = json.loads(done.stdout.decode("utf-8", "replace").strip().splitlines()[-1])
    except (ValueError, IndexError) as exc:
        reason = done.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or [f"exit code {done.returncode}"]
        raise StudioError(f"Blender does not start on this computer: {reason[0][:300]}") from exc
    write_json(KNOWN, {**_known(), **found})
    return found


def _known():
    try:
        return json.loads(KNOWN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# The short side in pixels and the samples. Smaller pictures are made sharp and large afterwards.
QUALITY = {"draft": (432, 12), "good": (540, 24), "high": (720, 28), "best": (1080, 48)}
CACHE = RUNTIME / "stage-cache"     # shared across projects so recurring series shots reuse renders instantly
CACHE_LIMIT = 2_500_000_000         # bytes


def _trim_cache(cache, keep=(), limit=CACHE_LIMIT):
    """Delete oldest unused stage-* cache folders when total size exceeds `limit`."""
    if not cache.is_dir():
        return
    for left in cache.glob("stage-job-*.json"):              # from a render that was stopped hard
        if time.time() - left.stat().st_mtime > 86400:
            left.unlink(missing_ok=True)
    keep_set = {Path(p).resolve() for p in keep}
    entries = []
    total = 0
    for item in cache.iterdir():
        if not item.is_dir() or not item.name.startswith("stage-"):
            continue
        try:
            size = sum(f.stat().st_size for f in item.rglob("*") if f.is_file())
            mtime = item.stat().st_mtime
        except OSError:
            continue
        total += size
        entries.append((mtime, size, item))
    for _, size, item in sorted(entries):
        if total <= limit:
            break
        if item.resolve() in keep_set:
            continue
        shutil.rmtree(item, ignore_errors=True)
        total -= size


def quality():
    wish = settings()["stage_quality"]
    if wish in QUALITY:
        return QUALITY[wish]
    known = _known()
    if known.get("device", "CPU") == "CPU":
        return QUALITY["good"]
    speed = known.get("seconds")                       # measured for one scene of the high quality
    return QUALITY["high"] if not speed or speed < 75 else QUALITY["good"]


def render(shots, cast, size, cache, tell, cancelled, notes):
    """Render the forms in `shots` ({number: form}). Returns {number: folder}. Finished scenes are kept and used again."""
    if not shots:
        return {}
    if not installed():
        install(tell, cancelled)
    short, samples = quality()
    cfg = settings()
    engine = str(cfg.get("stage_engine") or "cycles").lower()
    if engine not in ("cycles", "eevee"):
        engine = "cycles"
    workers = max(1, min(int(cfg.get("stage_workers") or 1), 2))
    scale = short / min(size)
    width, height = (round(v * scale / 2) * 2 for v in size)
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    folders, missing = {}, {}
    for number, one in shots.items():
        used = {p["who"]: cast[p["who"]] for p in one["people"] if p["who"] in cast}
        extra_key = (engine,) if engine != "cycles" else ()
        folder = cache / f"stage-{fingerprint('stage', VERSION, _source(one, used), _still(one), used, width, height, samples, *extra_key)}"
        folders[number] = folder
        if (folder / "scene.json").is_file():
            try:
                os.utime(folder, None)
            except OSError:
                pass
        else:
            missing.setdefault(folder, (number, {"id": number, "folder": str(folder), "form": one}))
    device, began, done = "auto", time.monotonic(), 0
    total = len(missing)
    lock = threading.Lock()
    while missing:
        failed = {}
        jobs = [job for _, job in missing.values()]
        n_workers = min(workers, len(jobs)) if device == "auto" and len(jobs) >= 4 else 1

        def handle(news):
            nonlocal done
            with lock:
                if news.get("done") is not None:
                    done += 1
                    known = _known()
                    if news.get("device") not in ("CPU", "EEVEE") and (short, samples) == QUALITY["high"] and engine == "cycles":
                        known["seconds"] = round(0.6 * known.get("seconds", news["seconds"]) + 0.4 * news["seconds"], 1)
                    if engine == "cycles":
                        write_json(KNOWN, {**known, "device": news.get("device"), "name": news.get("name")})
                if news.get("failed") is not None:
                    failed[news["failed"]] = news["reason"]
                left = (time.monotonic() - began) / max(done, 0.5) * (total - done)
                tell(f"Building 3D scenes ({min(done + 1, total)} of {total})" + (f", about {max(round(left / 60), 1)} min left" if done else ""), done / total)

        if n_workers > 1:
            from concurrent.futures import ThreadPoolExecutor
            buckets = [jobs[k::n_workers] for k in range(n_workers)]
            def run_bucket(bucket):
                for news in _run(bucket, cast, width, height, samples, device, cache, cancelled, engine=engine):
                    handle(news)
            with ThreadPoolExecutor(max_workers=n_workers) as pool:
                list(pool.map(run_bucket, buckets))
        else:
            for news in _run(jobs, cast, width, height, samples, device, cache, cancelled, engine=engine):
                handle(news)
        missing = {folder: job for folder, job in missing.items() if not (folder / "scene.json").is_file()}
        if missing and device == "auto" and engine == "cycles" and _known().get("device", "CPU") != "CPU":
            device = "CPU"  # the graphics card gave up: the processor is slower but always works
            notes.append("The graphics card stopped while rendering 3D scenes, so the processor finished them.")
            continue
        if missing:
            reason = next(iter(failed.values()), "") or _last_words()
            raise StudioError(f"{len(missing)} of {total} 3D scenes could not be made. {reason} Details are in runtime/blender.log.")
    _trim_cache(cache, keep=folders.values())
    return folders


def _still(one):
    """The part of a form that changes the picture. The word a change waits for does not."""
    return {**one, "then": {k: v for k, v in one["then"].items() if k != "on"}} if one.get("then") else one


def _source(one=None, used=None):
    """A new version of the set gives new pictures. Of the parts, only those in this scene count."""
    good, seen, todo = parts.load()[0], {}, set(re.findall(r"\w+", json.dumps([one, used])))
    while todo:
        name = todo.pop()
        if name in good and name not in seen:
            seen[name] = good[name]["FILE"].read_text(encoding="utf-8-sig")
            todo |= set(re.findall(r"\w+", seen[name])) & set(good)  # a part may use another one
    helpers = {p.stem: p for p in parts.HOME.glob("_*.py")}  # shared code of parts, such as _mesh.py
    for text in list(seen.values()):
        for name in set(re.findall(r"\w+", text)) & set(helpers):
            seen[name] = helpers[name].read_text(encoding="utf-8-sig")
        for folder in {ROOT / "assets" / "3d" / m for m in re.findall(r"[\"']([\w.-]+)/[^\"'\n]+\.(?:glb|gltf|obj|fbx|usd|usda|usdc)[\"']", text)}:  # and the models they load
            seen[f"model {folder.name}"] = [[p.name, p.stat().st_size, p.stat().st_mtime_ns] for p in sorted(folder.rglob("*")) if p.is_file()]
    return [fingerprint(sorted(seen.items())), *(fingerprint((ROOT / "studio" / "blender" / name).read_text(encoding="utf-8")) for name in ("kit.py", "people.py", "things.py", "places.py", "scene.py", "extra.py", "model.py", "recipe.py", "festival.py"))]


def stills(forms, cast, size, folder, tell=lambda text, part=0: None, cancelled=lambda: False, short=360, samples=12):
    """Only the first picture of every form, for a quick look: ({number: file}, {number: what went wrong}).

    `forms` is {number: form} or {number: (form, moment)} for one moment of a film, 0 to 1."""
    if not installed():
        install(tell, cancelled)
    scale, pictures, failed, jobs = short / min(size), {}, {}, []
    width, height = (round(v * scale / 2) * 2 for v in size)
    for number, one in forms.items():
        one, moment = one if isinstance(one, tuple) else (one, None)
        used = {p["who"]: cast[p["who"]] for p in one["people"] if p["who"] in cast}
        place = folder / f"still-{fingerprint('still', VERSION, _source(one, used), _still(one), used, width, height, samples, moment)}"
        pictures[number] = place / "base.png"
        if not pictures[number].is_file():
            jobs.append({"id": number, "folder": str(place), "form": one, **({"at": moment} if moment is not None else {})})
    began = time.monotonic()
    for device in ("auto", "CPU"):
        done = 0
        for news in _run(jobs, cast, width, height, samples, device, folder, cancelled, still=True) if jobs else ():
            done += bool(news.get("done"))
            if news.get("failed"):
                failed[news["failed"]] = news["reason"]
            tell(f"Taking pictures ({min(done + 1, len(jobs))} of {len(jobs)})" + (f", about {max(round((time.monotonic() - began) / done * (len(jobs) - done)), 1)} s left" if 0 < done < len(jobs) else ""), done / len(jobs))
        jobs = [j for j in jobs if not pictures[j["id"]].is_file() and j["id"] not in failed]
        if not jobs:
            break
    for job in jobs:
        failed[job["id"]] = _last_words() or "Blender stopped. Read runtime/blender.log."
    return {n: p for n, p in pictures.items() if p.is_file()}, failed


def dry_run(checks, folder, tell=lambda text, part=0: None, cancelled=lambda: False, size=(432, 768), boxes_out=None):
    """Build without rendering and measure. `checks` is a list of {"id", "name", "kind", "facts"} for parts or
    {"id", "form", "cast"} for scenes. Returns {id: [what is wrong]}. When `boxes_out` is a dict, fills {id: boxes}."""
    if not installed():
        install(tell, cancelled)
    folder.mkdir(parents=True, exist_ok=True)
    found = {}
    for news in _run([], {}, *size, 1, "CPU", folder, cancelled, check=checks):
        if "checked" in news:
            found[news["checked"]] = news["wrong"]
            if boxes_out is not None and "boxes" in news:
                boxes_out[news["checked"]] = news["boxes"]
            tell(f"Checking {news['checked']}", len(found) / max(len(checks), 1))
    return {c["id"]: found.get(c["id"], [f"Blender stopped here. {_last_words()}"]) for c in checks}


def measure(jobs, tell=lambda text, part=0: None, cancelled=lambda: False):
    """Size of downloaded models and where a face fits: {id: {"size", "faces", "face"}}."""
    if not installed():
        install(tell, cancelled)
    folder, found, waiting = RUNTIME / "looks", {}, list(jobs)
    folder.mkdir(parents=True, exist_ok=True)
    while waiting:
        before = len(found)
        for news in _run([], {}, 432, 768, 1, "CPU", folder, cancelled, measure=waiting):
            if "measured" in news:
                found[news.pop("measured")] = news
                tell(f"Measuring the models ({len(found)} of {len(jobs)})", 0.1 + 0.85 * len(found) / len(jobs))
        waiting = [j for j in waiting if j["id"] not in found]
        if waiting and len(found) == before:  # this one brings Blender down: leave it out and go on
            found[waiting.pop(0)["id"]] = {"failed_because": _last_words() or "Blender stopped"}
    return found


def _last_words():
    try:
        lines = [line for line in LOG.read_text(encoding="utf-8", errors="replace").splitlines() if "Error" in line or "error" in line]
        return lines[-1].strip()[-250:] if lines else ""
    except OSError:
        return ""


def _run(jobs, cast, width, height, samples, device, cache, cancelled, still=False, check=None, measure=None, engine="cycles"):
    """Start Blender once for all scenes and pass on what it says."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    job = cache / f"stage-job-{os.getpid()}-{time.time_ns()}.json"
    write_json(job, {"width": width, "height": height, "samples": samples, "device": device, "engine": engine, "cast": cast, "shots": jobs, "still": still, "check": check, "measure": measure, "parts": {name: str(facts["FILE"]) for name, facts in parts.load()[0].items()}})
    with open(LOG, "wb") as log:
        process = subprocess.Popen([str(python()), str(ROOT / "studio" / "blender" / "worker.py"), str(job)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=log, env=_environment(), **quiet_window())
        lines, ended = [], threading.Event()

        def listen():
            for line in process.stdout:
                lines.append(line)
            ended.set()
        threading.Thread(target=listen, daemon=True).start()
        try:
            while True:
                if cancelled():
                    raise Cancelled()
                over = ended.is_set()
                while lines:
                    try:
                        yield json.loads(lines.pop(0))
                    except ValueError:
                        continue
                if over:
                    break
                ended.wait(0.4)
        finally:
            if process.poll() is None:
                try:
                    process.wait(5 if ended.is_set() else 0.01)
                except subprocess.TimeoutExpired:
                    process.kill()
            process.wait()
            job.unlink(missing_ok=True)


# ------------------------------------------------------------------- movement

def _noise(t, seed=0.0):
    return 0.5 * np.sin(t * 4.1 + seed) + 0.3 * np.sin(t * 7.7 + 1.7 * seed) + 0.2 * np.sin(t * 12.9 + 2.9 * seed)


def _soft(x):
    x = min(max(float(x), 0.0), 1.0)
    return x * x * (3 - 2 * x)


def _large(image, box, factor):
    """Larger and crisp. Rendered pictures are clean, so plain sharpening looks as good on them as the slow photo enlarger."""
    pixels, x, y = enlarge.part_of(image, box, factor, sharp=False)
    if factor > 1.15:
        pixels = cv2.addWeighted(pixels, 1.65, cv2.GaussianBlur(pixels, (0, 0), 0.7 * factor), -0.65, 0)
    return pixels, x, y


class _Patch:
    """A piece of picture that covers what moved, with soft edges and nothing where nothing changed."""

    def __init__(self, base, small, at, factor, fade=0):
        x, y = at
        h, w = min(small.shape[0], base.shape[0] - y), min(small.shape[1], base.shape[1] - x)
        small = small[:h, :w]
        change = cv2.absdiff(small, base[y:y + h, x:x + w]).max(axis=2)
        change = cv2.GaussianBlur(change, (0, 0), 1.2)
        found = cv2.morphologyEx((change > 9).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        count, labels, sizes, _ = cv2.connectedComponentsWithStats(found, connectivity=8)
        for n in range(1, count):  # grain is not movement
            if sizes[n, cv2.CC_STAT_AREA] < 24:
                found[labels == n] = 0
        mask = cv2.dilate(found, np.ones((7, 7), np.uint8))
        if fade:  # a soft shadow may reach the edge of the piece: let it end gently there, but not at the edge of the picture
            ramp_x, ramp_y = np.ones(w, np.float32), np.ones(h, np.float32)
            up = np.linspace(0, 1, fade, dtype=np.float32)
            for ramp, long, first, last in ((ramp_x, w, x > 0, x + w < base.shape[1]), (ramp_y, h, y > 0, y + h < base.shape[0])):
                if long > 2 * fade:
                    ramp[:fade] = up if first else ramp[:fade]
                    ramp[-fade:] = up[::-1] if last else ramp[-fade:]
            soft = (ramp_y[:, None] * ramp_x)[..., None]
            small = (small * soft + base[y:y + h, x:x + w] * (1 - soft) + 0.5).astype(np.uint8)
        self.empty = not mask.any()
        if self.empty:
            return
        rows, columns = np.flatnonzero(mask.any(axis=1)), np.flatnonzero(mask.any(axis=0))
        top, bottom, left, right = max(rows[0] - 10, 0), min(rows[-1] + 11, h), max(columns[0] - 10, 0), min(columns[-1] + 11, w)
        small, mask, change = small[top:bottom, left:right], mask[top:bottom, left:right], change[top:bottom, left:right]
        x, y, w, h = x + left, y + top, right - left, bottom - top
        whole = base.copy()
        whole[y:y + h, x:x + w] = small
        self.pixels, self.x, self.y = _large(whole, (x, y, w, h), factor)
        force = cv2.GaussianBlur(cv2.dilate(change, np.ones((5, 5), np.uint8)), (0, 0), 1.5)
        self.force = cv2.resize(force, (self.pixels.shape[1], self.pixels.shape[0]), interpolation=cv2.INTER_LINEAR)
        mask = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 2.0)
        self.mask = (np.clip(cv2.resize(mask, (self.pixels.shape[1], self.pixels.shape[0]), interpolation=cv2.INTER_LINEAR), 0, 1) * 255).astype(np.uint8)
        self.whole = np.where(cv2.resize(mask, (w, h))[..., None] > 0.02, small, base[y:y + h, x:x + w])
        self.small_at = (x, y, w, h)

    def onto(self, canvas, strength=1.0, power=None):
        """Lay it over the picture. `power` remembers how strongly each place was changed already: where two figures
        move across each other, the one that really changes a place wins it."""
        if self.empty or strength <= 0.01:
            return
        h, w = self.pixels.shape[:2]
        part = canvas[self.y:self.y + h, self.x:self.x + w]
        h, w = part.shape[:2]
        mask = self.mask[:h, :w]
        if power is not None:
            before = power[self.y:self.y + h, self.x:self.x + w]
            wins = cv2.compare(cv2.add(self.force[:h, :w], 4), before, cv2.CMP_GE)
            mask = cv2.multiply(mask, cv2.GaussianBlur(wins, (0, 0), 2.0), scale=1 / 255)
            before[:] = cv2.max(before, cv2.min(self.force[:h, :w], self.mask[:h, :w]))
        alpha = cv2.merge([cv2.convertScaleAbs(mask, alpha=strength)] * 3)
        part[:] = cv2.add(cv2.multiply(self.pixels[:h, :w], alpha, scale=1 / 255), cv2.multiply(part, cv2.bitwise_not(alpha), scale=1 / 255))


class _Phase:
    """The scene before or after its change: a full picture and the movements that belong to it."""

    def __init__(self, folder, base, info, factor, flames, light):
        self.base = base
        self.big, _, _ = _large(base, (0, 0, base.shape[1], base.shape[0]), factor)
        self.flames, self.light, self.actors = flames or [], light, []
        for one in info:
            load = lambda p: _Patch(base, enlarge.read(folder / p["file"]), p["at"], factor)
            self.actors.append({"order": one["order"], "blink": load(one["blink"]) if one.get("blink") else None, "move": [load(m) if m else None for m in one["move"]], "who": one.get("who", "")})


def moment(scene):
    """Seconds into the scene when its `then` happens: on the word the form names, else in the middle.
    The picture and its sound both use this."""
    words = scene["words"]
    wish = re.sub(r"[^\w\s]", "", str((scene["stage"].get("then") or {}).get("on") or "")).lower().split()
    said = [re.sub(r"[^\w]", "", w[0]).lower() for w in words]
    for n in range(len(said)):
        if wish and said[n:n + len(wish)] == wish:
            return max(words[n][1] - 0.10, 0.25)
    for n, word in enumerate(said):
        if wish and word == wish[-1]:
            return max(words[n][1] - 0.10, 0.25)
    if len(words) > 2:
        gaps = [(words[n + 1][1] - words[n][2], words[n][2]) for n in range(len(words) - 1) if 0.25 < (words[n][2]) / scene["length"] < 0.75]
        if gaps and max(gaps)[0] > 0.18:  # a natural stop in the middle
            return max(gaps)[1]
    return scene["length"] * 0.45


class StageShot(motion.PhotoShot):
    """Plays one 3D scene: a slow camera move with real depth, blinking, small movements, and the change on its word."""

    def __init__(self, folder, scene, size, camera, tempo="natural"):
        info = json.loads((folder / "scene.json").read_text(encoding="utf-8"))
        base = enlarge.read(folder / info["base"])
        near = cv2.cvtColor(enlarge.read(folder / info["near"]), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
        near = cv2.GaussianBlur(cv2.dilate(near, np.ones((5, 5), np.uint8)), (0, 0), 2.0)
        margin = 1.07
        big = (int(size[0] * margin), int(size[1] * margin))
        factor = max(big[0] / base.shape[1], big[1] / base.shape[0])
        super().__init__(cv2.resize(base, big, interpolation=cv2.INTER_AREA if factor < 1 else cv2.INTER_LINEAR), near, size, camera, (0.5, 0.5), strength=1.08)
        mean_luma = float(cv2.cvtColor(base, cv2.COLOR_BGR2GRAY).mean())
        if info.get("light") == "dark" and mean_luma < 55.0:
            self._dark_lut = np.clip(((np.arange(256, dtype=np.float32) / 255.0) ** (1.0 / 1.12)) * 255.0 + 0.5, 0, 255).astype(np.uint8)
        else:
            self._dark_lut = None
        self.glow = None
        self.phases, self.words = [_Phase(folder, base, info["actors"], factor, info["flames"], info["light"])], scene["words"]
        self.mouths = scene.get("mouths") or {}
        self.seed = scene["index"] * 7 + 3
        self.outside_rain = info["weather"] == "rain" and not info["inside"]
        self.steps, self.turn, then = [], None, info.get("then")
        if then:
            self.turn = moment(scene)
            if then.get("full"):
                second = enlarge.read(folder / then["full"])
                self.phases.append(_Phase(folder, second, then["actors"], factor, then.get("flames"), then.get("light")))
            else:
                last = base
                for step in then["steps"]:
                    piece = _Patch(base, enlarge.read(folder / step["file"]), step["at"], factor)
                    self.steps.append(piece)
                    if not piece.empty:
                        x, y, w, h = piece.small_at
                        last = base.copy()
                        last[y:y + h, x:x + w] = piece.whole
                self.phases.append(_Phase(folder, last, then["actors"], factor, info["flames"], info["light"]))
        self.walks = []
        for number, one in enumerate(info["actors"]):
            for walk in (one.get("enters"), one.get("leaves")):
                if walk:
                    self.walks.append(self._walk(folder, base, walk, number, factor, scene["length"]))
        if self.turn is not None:                               # nothing changes before everybody is there
            self.turn = max([self.turn, *(w["end"] + 0.12 for w in self.walks if not w["leaving"])])
        self.canvas_size = (self.phases[0].big.shape[1], self.phases[0].big.shape[0])
        self.kept, self.lock = OrderedDict(), threading.Lock()
        self.rain = _rain(size) if self.outside_rain else None
        yy, xx = np.mgrid[0:self.canvas_size[1] // 8, 0:self.canvas_size[0] // 8].astype(np.float32)
        self.haloes = {id(p): np.clip(sum(np.exp(-(((xx * 8 / self.canvas_size[0] - f[0]) / 0.75) ** 2 + ((yy * 8 / self.canvas_size[1] - f[1]) / 0.5) ** 2)) for f in p.flames), 0, 1) if p.flames else None for p in self.phases}

    @staticmethod
    def _walk(folder, base, walk, number, factor, length):
        """Somebody on the way in or out: the place without them, and the pictures of their steps."""
        bare = _Patch(base, enlarge.read(folder / walk["bare"]["file"]), walk["bare"]["at"], factor, base.shape[1] // 14)
        empty = base.copy()
        if not bare.empty:
            x, y, w, h = bare.small_at
            empty[y:y + h, x:x + w] = bare.whole
        steps = [_Patch(empty, enlarge.read(folder / s["file"]), s["at"], factor, base.shape[1] // 14) if s else None for s in walk["steps"]]
        lasts = len(steps) / walk["rate"]
        start = max(length - lasts - 0.45, 0.4) if walk["leaving"] else 0.25
        return {"actor": number, "leaving": walk["leaving"], "bare": bare, "steps": steps, "rate": walk["rate"], "start": start, "end": start + lasts}

    def _walking(self, t):
        """Who is on the way now: [(number of the walk, picture or -1 for nobody there)]."""
        out = []
        for n, walk in enumerate(self.walks):
            k = int((t - walk["start"]) * walk["rate"] + 1e-6) if t >= walk["start"] else -1
            if walk["leaving"] and k >= 0:
                out.append((n, k if k < len(walk["steps"]) else -1))
            elif not walk["leaving"] and k < len(walk["steps"]):
                out.append((n, k))
        return tuple(out)

    def _blinks(self, number, t):
        chance = np.random.default_rng(self.seed * 31 + number)
        at = 0.7 + 1.3 * chance.random()
        while at < t + 0.2:
            if at <= t < at + 0.13:
                return True
            at += 2.0 + 2.6 * chance.random() if chance.random() > 0.15 else 0.28
        return False

    def _level(self, who, now):
        """How far the mouth of somebody is open now, from the sound of their voice."""
        start, levels = self.mouths.get(who) or (0, ())
        at = int((now - start + 0.02) * dialogue.SHARPNESS)     # lips move a little before the sound is heard
        return int(levels[at]) if 0 <= at < len(levels) and now >= start - 0.02 else 0

    def _move(self, order, count, t):
        """Which picture of a movement is shown now: (number or None, strength)."""
        if order == "speech":
            if self.mouths:
                return (0, 1.0) if self._level("*", t) >= 2 else (None, 0)
            for _, start, end in self.words:
                if start <= t < end:
                    beat = (t - start) % 0.24
                    return (0, 1.0) if beat < 0.14 else (None, 0)
            return None, 0
        if order == "slow":
            if not count:
                return None, 0
            k = 0.5 - 0.5 * np.cos(2 * np.pi * (t + 0.3) / 3.2)
            level = int(round(_soft(k * 1.3 - 0.15) * count))  # opaque in-between pictures, never half-transparent double faces
            return (level - 1, 1.0) if level else (None, 0)
        plans = {"cycle": ((0, 0.24), (None, 0.20), (0, 0.24), (None, 1.1)), "swing": ((0, 0.15), (None, 0.07), (1, 0.15), (None, 0.07), (0, 0.15), (None, 0.07), (1, 0.15), (None, 0.55)), "quick": ((0, 0.14), (None, 0.12), (0, 0.14), (None, 0.12), (0, 0.14), (None, 0.42)),
                 "shiver": ((0, 0.07), (None, 0.07)), "hop": ((None, 0.35), (0, 0.07), (1, 0.17), (0, 0.07), (None, 0.12), (0, 0.07), (1, 0.17), (0, 0.07), (None, 0.7)), "search": ((None, 0.5), (0, 0.85), (None, 0.22), (1, 0.85), (None, 0.4))}
        steps = plans.get(order)
        if not steps:
            return None, 0
        at = (t - 0.3) % sum(s for _, s in steps) if t > 0.3 else 1e9
        for number, length in steps:
            if at < length:
                return (min(number, count - 1), 1.0) if number is not None and count else (None, 0)
            at -= length
        return None, 0

    def _state(self, phase, t, now=None):
        """What is laid over the picture now, as a key that can be kept. `t` counts from the last change, `now` from
        the beginning of the scene, like the voice."""
        out, now = [], t if now is None else now
        for number, actor in enumerate(phase.actors):
            if actor["order"] == "voice":
                level = self._level(actor["who"], now)
                if level and actor["move"][level - 1] is not None:
                    out.append((number, level - 1, 1.0))
                if level < 3 and actor["blink"] and self._blinks(number, t):
                    out.append((number, "blink", 1.0))
                continue
            which, strength = self._move(actor["order"], len(actor["move"]), now if actor["order"] == "speech" else t - 0.13 * number)  # not all at once
            if which is not None and which < len(actor["move"]):
                out.append((number, which, round(strength * 12) / 12))
            elif actor["blink"] and self._blinks(number, t):
                out.append((number, "blink", 1.0))
        return tuple(out)

    def _picture(self, which, state):
        key = (which, state)
        with self.lock:
            if key in self.kept:
                self.kept.move_to_end(key)
                return self.kept[key]
        phase = self.phases[which] if isinstance(which, int) else self.phases[0]
        picture = phase.big.copy()
        if isinstance(which, tuple) and which[0] == "step":
            self.steps[which[1]].onto(picture)
        elif isinstance(which, tuple):
            for n, _ in which[1]:
                self.walks[n]["bare"].onto(picture)
            for n, k in which[1]:
                if k >= 0 and self.walks[n]["steps"][k]:
                    self.walks[n]["steps"][k].onto(picture)
        power = np.zeros(picture.shape[:2], np.uint8) if len(state) > 1 else None
        for number, part, strength in state:
            actor = phase.actors[number]
            (actor["blink"] if part == "blink" else actor["move"][part]).onto(picture, strength, power)
        with self.lock:
            self.kept[key] = picture
            while len(self.kept) > 10:
                self.kept.popitem(last=False)
        return picture

    def _alive(self, phase, picture, t):
        """Flames sway and their light breathes."""
        if not phase.flames:
            return picture
        halo = self.haloes[id(phase)]
        force = 0.055 if phase.light in ("glow", "dark", "spot") else 0.025
        out = cv2.multiply(picture, cv2.merge([cv2.resize(1 + force * float(_noise(t * 1.3, 1 + self.seed)) * halo, self.canvas_size)] * 3), dtype=cv2.CV_8U)
        for n, (fx, fy, fh) in enumerate(phase.flames):
            bx, by, high = fx * self.canvas_size[0], fy * self.canvas_size[1], fh * self.canvas_size[1]
            if high < 6:
                continue
            x0, x1, y0, y1 = max(int(bx - high * 0.75), 0), min(int(bx + high * 0.75), self.canvas_size[0]), max(int(by - high * 1.5), 0), min(int(by + 2), self.canvas_size[1])
            if x1 - x0 < 4 or y1 - y0 < 4:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            up = np.clip((by - yy) / high, 0, 1.25)
            by_flame = np.exp(-((xx - bx) / (high * 0.26)) ** 2) * np.clip((1.5 - (by - yy) / high) * 3, 0, 1)
            side = high * 0.07 * (float(_noise(t * 0.8, n + self.seed)) * up ** 1.7 + 0.3 * np.sin(t * 6 - up * 4) * up ** 2)
            tall = 1 + 0.05 * float(_noise(t * 1.1, 2 + n))
            source = picture[y0:y1, x0:x1]
            moved = cv2.remap(source, np.float32(xx - x0 - side * by_flame), np.float32(yy - y0 + (by - yy) * (1 - 1 / tall) * by_flame), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            weight = np.clip(by_flame * 2.2, 0, 1)[..., None]
            out[y0:y1, x0:x1] = (moved * weight + out[y0:y1, x0:x1] * (1 - weight) + 0.5).astype(np.uint8)
        return out

    def _now(self, t):
        first = self.phases[0]
        walking = self._walking(t) if self.walks and (self.turn is None or t < self.turn) else ()
        if walking:
            away = {self.walks[n]["actor"] for n, _ in walking}
            return self._alive(first, self._picture(("walk", walking), tuple(s for s in self._state(first, t) if s[0] not in away)), t)
        if self.turn is None or t < self.turn:
            return self._alive(first, self._picture(0, self._state(first, t)), t)
        since = t - self.turn
        second = self.phases[1]
        if self.steps:
            step = int(since / 0.075)
            if step < len(self.steps):
                return self._alive(first, self._picture(("step", step), ()), t)
            return self._alive(second, self._picture(1, self._state(second, since, t)), t)
        after = self._alive(second, self._picture(1, self._state(second, since, t)), t)
        darker = second.light in ("dark", "glow", "spot") and first.light not in ("dark", "glow", "spot")
        if darker:  # the light fails: off, on, off
            k = 0.75 if since < 0.07 else 0.15 if since < 0.17 else 0.9 if since < 0.23 else 0.3 if since < 0.30 else _soft(0.6 + (since - 0.30) / 0.3)
        else:
            k = _soft(since / (0.9 if second.light == "glow" else 0.28))
        return after if k >= 1 else cv2.addWeighted(self._alive(first, self._picture(0, ()), t), 1 - k, after, k, 0)

    def frame(self, t, seconds):
        a, b = self.path
        k = motion.ease(t)
        sx, sy, zoom = (a[i] + (b[i] - a[i]) * k for i in range(3))
        # Subtle organic breathing/float micro-motion so idle frames never feel frozen.
        phase = seconds * 1.15 + self.seed * 0.7
        zoom *= 1.0 + 0.004 * float(np.sin(phase))
        sx += 0.018 * float(np.sin(phase * 0.65))
        sy += 0.014 * float(np.cos(phase * 0.90))
        width, height = self.size
        cx, cy = width / 2, height / 2
        dx, dy = (self.x - cx) / zoom, (self.y - cy) / zoom
        map_x, map_y = cx + dx, cy + dy
        depth_zoom = (zoom - 1) * 0.55
        for _ in range(3):
            d = cv2.remap(self.near, (map_x + self.offset[0]) / 6, (map_y + self.offset[1]) / 6, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) - 0.45
            map_x = cx + dx * (1 - depth_zoom * d) + sx * self.reach * d
            map_y = cy + dy * (1 - depth_zoom * d) + sy * self.reach * d
        fit_x, fit_y = self.canvas_size[0] / (width + 2 * self.offset[0]), self.canvas_size[1] / (height + 2 * self.offset[1])
        full_x = cv2.resize((map_x + self.offset[0]) * fit_x, self.size, interpolation=cv2.INTER_LINEAR)
        full_y = cv2.resize((map_y + self.offset[1]) * fit_y, self.size, interpolation=cv2.INTER_LINEAR)
        picture = cv2.remap(self._now(seconds), full_x, full_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if self._dark_lut is not None:
            picture = cv2.LUT(picture, self._dark_lut)
        if self.rain is not None:
            for sheet, speed, slant in self.rain:
                shift = int(seconds * speed) % height
                fall = np.roll(np.roll(sheet, shift, axis=0), int(-shift * slant), axis=1)
                picture = cv2.add(picture, cv2.merge([fall] * 3))
        return picture


def shot(folder, scene, size, camera, route=None):
    """Select `FilmShot` (for custom 12 fps film parts) or `StageShot` (for parallax, interactions, and walks).

    Attaches the `route_info()` capability classification on `.route`."""
    info = json.loads((folder / "scene.json").read_text(encoding="utf-8"))
    chosen = route or route_info(scene.get("stage"))
    if info.get("film"):
        player = FilmShot(folder, info, scene["length"], size)
        player.route = {"mode": "full_3d", "reasons": chosen.get("reasons", ["film"])}
        return player
    player = StageShot(folder, scene, size, camera)
    player.route = chosen
    return player


class FilmShot:
    """Plays the pictures of a film at its own 12 pictures a second and holds the last one."""

    def __init__(self, folder, info, length, size):
        self.folder, self.names, self.size = folder, info["frames"], size
        self.rate = max(info["rate"], (len(self.names) - 1) / max(length - 0.5, 0.5))  # a short scene plays it faster, so that the end is seen
        self.kept, self.lock = OrderedDict(), threading.Lock()

    def frame(self, t, seconds):
        number = min(int(seconds * self.rate), len(self.names) - 1)
        with self.lock:
            if number not in self.kept:
                small = enlarge.read(self.folder / self.names[number])
                factor = max(self.size[0] / small.shape[1], self.size[1] / small.shape[0])
                whole = _large(small, (0, 0, small.shape[1], small.shape[0]), factor)[0]
                self.kept[number] = motion.cover(whole, self.size)
                while len(self.kept) > 6:
                    self.kept.popitem(last=False)
            return self.kept[number].copy()


def _rain(size):
    """Two sheets of falling drops, near and far, that repeat without a seam."""
    width, height = size
    sheets = []
    for count, length, thick, light, speed in ((260, 0.035, 1, 46, 1.25), (90, 0.075, 2, 74, 2.1)):
        chance = np.random.default_rng(count)
        sheet = np.zeros((height, width), np.uint8)
        for _ in range(count):
            x, y, long = chance.integers(0, width), chance.integers(0, height), int(height * length * chance.uniform(0.6, 1.3))
            for again in (0, -height):
                cv2.line(sheet, (int(x), int(y + again)), (int(x - long * 0.10), int(y + again + long)), int(light * chance.uniform(0.5, 1)), thick, cv2.LINE_AA)
        sheets.append((cv2.GaussianBlur(sheet, (0, 0), 0.8), height * speed, 0.0))
    return sheets


refresh()
