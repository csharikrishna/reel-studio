"""Lightweight directing cards and cross-scene continuity tracker between story and renderer.

All helpers are pure Python, deterministic, and backward-compatible: they never mutate a plan
or add unknown keys to `plan.json` (so `plan.check()` always passes).

Integration status:
- Consumed by `director._plan()` / `pipeline.make()`: `camera.move` (when scene camera is "auto"),
  and `check_continuity()` warnings.
- Advisory metadata (for QA/reports, not directly applied to Blender yet): `dramatic_purpose`,
  `emotional_state`, `physical_acting`, `spatial_relationships`, `lighting.emphasis`, and `transition`."""
import copy

# Default cinematic purpose for common story beats.
BEAT_PURPOSE = {
    "hook": "open_question",
    "setup": "establish",
    "build": "escalate",
    "quiet": "breathe",
    "turn": "reversal",
    "climax": "peak",
    "answer": "payoff",
    "last": "resolution",
    "payoff": "resolution",
}

# Motivated shot choices mapped to dramatic purpose (never random alternation).
SHOT_FOR_PURPOSE = {
    "open_question": "close",
    "establish": "wide",
    "escalate": "medium",
    "breathe": "wide",
    "reversal": "close",
    "peak": "extreme",
    "payoff": "medium",
    "resolution": "close",
}

# Motivated camera moves mapped to dramatic purpose.
CAMERA_FOR_PURPOSE = {
    "open_question": "push_in",
    "establish": "slide_right",
    "escalate": "push_in",
    "breathe": "pull_out",
    "reversal": "orbit",
    "peak": "push_in",
    "payoff": "pull_out",
    "resolution": "pull_out",
}

_TIME_ORDER = {"morning": 0, "day": 1, "evening": 2, "night": 3}
_POSITIVE_FACES = {"happy", "laughing", "excited", "proud", "love", "relieved", "smirk"}
_NEGATIVE_FACES = {"sad", "crying", "scared", "shocked", "angry", "worried", "disgusted"}
_OPPOSITE_DIR = {"left": "right", "right": "left"}


def _infer_beat(scene, index, total):
    beat = str(scene.get("beat") or "").strip().lower()
    if beat in BEAT_PURPOSE:
        return beat
    if index == 0:
        return "hook"
    if index == total - 1:
        return "last"
    if total >= 5 and index == int(total * 0.65):
        return "turn"
    return "build"


def _screen_direction(people):
    """Describe primary eyeline/screen direction for a scene's cast."""
    if not people:
        return ""
    if len(people) == 1:
        p = people[0]
        look = str(p.get("look") or "camera").lower()
        return look if look in ("left", "right", "up", "down", "camera") else "towards_target"
    left_p = next((p for p in people if p.get("at") == "left"), people[0])
    right_p = next((p for p in people if p.get("at") == "right"), people[-1])
    if left_p is not right_p:
        return f"{left_p.get('who', '')}->right / {right_p.get('who', '')}->left"
    return "ensemble"


def _lighting_emphasis(form, effect):
    light = str(form.get("light") or "natural")
    if effect == "punch":
        return f"{light} + punch_reveal"
    if effect == "silence":
        return f"{light} + quiet_hold"
    if light == "spot":
        return "isolated_spotlight"
    if light == "glow":
        return "intimate_practical_glow"
    if light == "lamp":
        return "warm_practical_lamp"
    if light == "dark":
        return "low_key_moonlight"
    return light


def _transition(scene, prev_form, form, index):
    pause = float(scene.get("pause") or 0.0) if isinstance(scene.get("pause"), (int, float)) else 0.0
    effect = str(scene.get("effect") or "")
    if index == 0:
        return {"type": "open", "pause": pause, "reason": "opening_hook"}
    if effect == "silence" or pause >= 0.6:
        return {"type": "silence_beat", "pause": pause, "reason": "dramatic_pause"}
    if prev_form and form and prev_form.get("place") != form.get("place"):
        return {"type": "dissolve", "pause": pause, "reason": "location_change"}
    if prev_form and form and prev_form.get("time") != form.get("time"):
        return {"type": "dissolve", "pause": pause, "reason": "time_shift"}
    return {"type": "cut", "pause": pause, "reason": "continuity_cut"}


def build_direction_card(scene, index, total, prev_form=None):
    """Build a structured directing card for one scene."""
    form = scene.get("stage") if isinstance(scene.get("stage"), dict) else {}
    people = [p for p in (form.get("people") or []) if isinstance(p, dict)]
    things = [t for t in (form.get("things") or []) if isinstance(t, dict)]
    beat = _infer_beat(scene, index, total)
    purpose = BEAT_PURPOSE.get(beat, "escalate")
    effect = str(scene.get("effect") or "")
    shot = str(form.get("shot") or scene.get("shot") or SHOT_FOR_PURPOSE.get(purpose, "medium"))
    angle = str(form.get("angle") or "eye")
    focus = str(form.get("focus") or "")
    move = str(scene.get("camera") or "auto")
    if move == "auto":
        move = CAMERA_FOR_PURPOSE.get(purpose, "push_in")

    primary = focus or (str(scene.get("speaker") or "") or (people[0].get("who", "") if people else (things[0].get("what", "") if things else "")))
    secondary = ""
    for p in people:
        who = str(p.get("who") or "")
        if who and who != primary:
            secondary = who
            break

    characters = []
    actions = []
    props = []
    spatial = []
    for p in people:
        who = str(p.get("who") or "")
        at = str(p.get("at") or "center")
        pose = str(p.get("pose") or "stand")
        face = str(p.get("face") or "calm")
        look = str(p.get("look") or "camera")
        holds = str(p.get("holds") or "")
        does = str(p.get("does") or "")
        enters = str(p.get("enters") or "")
        leaves = str(p.get("leaves") or "")
        characters.append({
            "who": who,
            "at": at,
            "pose": pose,
            "face": face,
            "look": look,
            "holds": holds,
            "does": does,
            "enters": enters,
            "leaves": leaves,
            "speaks": bool(scene.get("speaker") and str(scene.get("speaker")).lower() == who.lower()),
        })
        if enters:
            actions.append(f"{who} enters ({enters})")
        elif leaves:
            actions.append(f"{who} leaves ({leaves})")
        elif does:
            actions.append(f"{who} {does}")
        else:
            actions.append(f"{who} {pose}")
        if holds:
            props.append({"what": holds, "at": f"hand:{who}", "owner": who})
        spatial.append(f"{who}@{at}->{look}")

    for t in things:
        what = str(t.get("what") or "")
        if what:
            props.append({"what": what, "at": str(t.get("at") or ""), "owner": ""})

    then = form.get("then") if isinstance(form.get("then"), dict) else {}
    physical_parts = []
    for ch in characters:
        part = f"{ch['who']}:{ch['pose']}"
        if ch["does"]:
            part += f"+{ch['does']}"
        if ch["holds"]:
            part += f"({ch['holds']})"
        physical_parts.append(part)
    if then.get("on"):
        physical_parts.append(f"then@{then['on']}")

    lead_face = characters[0]["face"] if characters else ""
    if primary:
        match = next((c for c in characters if c["who"] == primary), None)
        if match:
            lead_face = match["face"]

    return {
        "scene": index + 1,
        "beat": beat,
        "dramatic_purpose": purpose,
        "characters": characters,
        "actions": actions,
        "emotional_state": {
            "face": lead_face,
            "acting": str(scene.get("acting") or ""),
            "feeling": str(scene.get("feeling") or ""),
        },
        "physical_acting": ", ".join(physical_parts),
        "primary_subject": primary,
        "secondary_subject": secondary,
        "location": {
            "place": str(form.get("place") or ""),
            "time": str(form.get("time") or "day"),
            "weather": str(form.get("weather") or "clear"),
        },
        "props": props,
        "spatial_relationships": spatial,
        "camera": {
            "shot": shot,
            "angle": angle,
            "focus": focus,
            "move": move,
            "screen_direction": _screen_direction(people),
        },
        "lighting": {
            "light": str(form.get("light") or "natural"),
            "emphasis": _lighting_emphasis(form, effect),
            "effect": effect,
        },
        "transition": _transition(scene, prev_form, form, index),
    }


def _apply_then(form):
    """Return effective character/prop state at the END of a scene (after `then`)."""
    people_map = {}
    for p in (form.get("people") or []):
        if isinstance(p, dict) and p.get("who"):
            people_map[str(p["who"]).lower()] = dict(p)
    then = form.get("then") if isinstance(form.get("then"), dict) else {}
    for tp in (then.get("people") or []):
        if isinstance(tp, dict) and tp.get("who"):
            who = str(tp["who"]).lower()
            entry = people_map.setdefault(who, {"who": who})
            for k, v in tp.items():
                if v not in (None, ""):
                    entry[k] = v
    return people_map


def check_continuity(plan):
    """Check cross-scene continuity (positions, exits, expressions, prop ownership, environment).

    Returns a list of concise, actionable issue strings (empty when clean)."""
    if not isinstance(plan, dict):
        return []
    scenes = [s for s in (plan.get("scenes") or []) if isinstance(s, dict)]
    if len(scenes) < 2:
        return []

    issues = []
    prev_form = None
    prev_people = {}
    prev_left = set()
    prev_owners = {}  # prop -> who
    prev_place = ""
    prev_time = ""
    prev_weather = ""
    prev_pair_dirs = {}  # (a, b) -> (at_a, at_b)

    for idx, scene in enumerate(scenes, 1):
        form = scene.get("stage") if isinstance(scene.get("stage"), dict) else {}
        if not form or form.get("film"):
            prev_form = None
            prev_people = {}
            prev_left = set()
            prev_owners = {}
            prev_place = ""
            prev_time = ""
            prev_weather = ""
            prev_pair_dirs = {}
            continue

        place = str(form.get("place") or "").lower()
        time_of = str(form.get("time") or "day").lower()
        weather = str(form.get("weather") or "clear").lower()
        same_scene_space = bool(prev_form) and place == prev_place and time_of == prev_time

        curr_people_list = [p for p in (form.get("people") or []) if isinstance(p, dict) and p.get("who")]
        curr_people = {str(p["who"]).lower(): p for p in curr_people_list}
        curr_owners = {}
        for who, p in curr_people.items():
            holds = str(p.get("holds") or "").strip().lower()
            if holds:
                curr_owners[holds] = who

        if same_scene_space:
            # 1. Character who explicitly left in the previous scene should not suddenly stand in the same unbroken moment.
            for who in prev_left:
                if who in curr_people and not curr_people[who].get("enters"):
                    issues.append(f"Scene {idx}: {who} left in scene {idx - 1} but reappears in the same {place}/{time_of} without entering.")

            # 2. Sudden extreme position flip (left <-> right) in unbroken shot without entrance.
            for who, p in curr_people.items():
                if who in prev_people and not p.get("enters"):
                    old_at = str(prev_people[who].get("at") or "")
                    new_at = str(p.get("at") or "")
                    if _OPPOSITE_DIR.get(old_at) == new_at:
                        issues.append(f"Scene {idx}: {who} jumps from {old_at} to {new_at} in the same {place}/{time_of} shot (breaks screen direction).")

            # 3. Prop ownership transfer check: if a prop switches hands between consecutive scenes, mention who gave/took it or warn.
            for prop, new_owner in curr_owners.items():
                old_owner = prev_owners.get(prop)
                if old_owner and old_owner != new_owner:
                    said = f"{scene.get('say') or ''} {scene.get('roman') or ''}".lower()
                    if not any(w in said for w in ("gave", "give", "hand", "pass", "took", "take", "kept", "borrow", "return")):
                        issues.append(f"Scene {idx}: {prop} moved from {old_owner} to {new_owner} without a visible handoff or mention.")

            # 4. Weather flip inside the same unbroken outdoor/indoor moment.
            if prev_weather and weather != prev_weather and place in ("street", "park", "rooftop", "shop", "playground"):
                issues.append(f"Scene {idx}: weather flipped from {prev_weather} to {weather} inside the same {place}/{time_of}.")

            # 5. Severe expression whiplash without a `then` change or spoken line.
            for who, p in curr_people.items():
                if who in prev_people and not (form.get("then") or {}).get("on"):
                    f_old = str(prev_people[who].get("face") or "").lower()
                    f_new = str(p.get("face") or "").lower()
                    if (f_old in _POSITIVE_FACES and f_new in _NEGATIVE_FACES) or (f_old in _NEGATIVE_FACES and f_new in _POSITIVE_FACES):
                        if not str(scene.get("say") or "").strip():
                            issues.append(f"Scene {idx}: {who} jumps from {f_old} to {f_new} with no spoken trigger or 'then' beat.")

        # 6. Eyeline / 180-degree axis flip for recurring two-shots in the same place.
        if len(curr_people_list) >= 2 and place == prev_place:
            a, b = sorted([str(curr_people_list[0]["who"]).lower(), str(curr_people_list[1]["who"]).lower()])
            at_a = str(curr_people.get(a, {}).get("at") or "")
            at_b = str(curr_people.get(b, {}).get("at") or "")
            if at_a in ("left", "right") and at_b in ("left", "right") and at_a != at_b:
                prev_ab = prev_pair_dirs.get((a, b))
                if prev_ab and prev_ab != (at_a, at_b) and not curr_people.get(a, {}).get("enters") and not curr_people.get(b, {}).get("enters"):
                    issues.append(f"Scene {idx}: {a} and {b} swapped left/right positions (180-degree axis flip).")
                prev_pair_dirs[(a, b)] = (at_a, at_b)

        # Update tracking state using END-of-scene state (after `then`).
        end_people = _apply_then(form)
        prev_left = {who for who, p in end_people.items() if p.get("leaves")}
        prev_people = end_people
        prev_owners = {str(p.get("holds") or "").strip().lower(): who for who, p in end_people.items() if p.get("holds")}
        prev_place = place
        prev_time = time_of
        prev_weather = weather
        prev_form = form

    return issues


def annotate_direction(plan):
    """Return a non-destructive directing & continuity package for a plan.

    Safe to call on any plan dict; never mutates the input plan or breaks `plan.check()`."""
    source = copy.deepcopy(plan) if isinstance(plan, dict) else {}
    scenes = [s for s in (source.get("scenes") or []) if isinstance(s, dict)]
    total = len(scenes)
    cards = []
    states = []
    prev_form = None
    for idx, scene in enumerate(scenes):
        form = scene.get("stage") if isinstance(scene.get("stage"), dict) else {}
        card = build_direction_card(scene, idx, total, prev_form=prev_form)
        cards.append(card)
        end_people = _apply_then(form) if form and not form.get("film") else {}
        states.append({
            "scene": idx + 1,
            "place": card["location"]["place"],
            "time": card["location"]["time"],
            "weather": card["location"]["weather"],
            "positions": {who: str(p.get("at") or "center") for who, p in end_people.items()},
            "faces": {who: str(p.get("face") or "calm") for who, p in end_people.items()},
            "held_props": {str(p.get("holds")).lower(): who for who, p in end_people.items() if p.get("holds")},
            "left": sorted(who for who, p in end_people.items() if p.get("leaves")),
        })
        prev_form = form if form and not form.get("film") else None

    issues = check_continuity(source)
    return {
        "version": 1,
        "title": str(source.get("title") or ""),
        "cards": cards,
        "states": states,
        "issues": issues,
    }


def state_summary(plan):
    """Compact summary counts useful for QA reports and metadata."""
    pkg = annotate_direction(plan)
    places = []
    for st in pkg["states"]:
        p = st.get("place")
        if p and (not places or places[-1] != p):
            places.append(p)
    return {
        "scene_count": len(pkg["cards"]),
        "places_visited": places,
        "continuity_issues": len(pkg["issues"]),
        "issues": pkg["issues"],
    }
