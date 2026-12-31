"""What the director has to know to stage a story in the 3D studio. The lists come from stage.py, so they always fit."""
import json
import re

from . import stage

_list = ", ".join


def _films():
    if not stage.FILMS:
        return ""
    lines = "\n".join(f"  - {name}: {facts['ABOUT']}" + (" (needs \"text\")" if facts.get("TEXT") else "") for name, facts in stage.FILMS.items())
    return f"""
- "film" INSTEAD of all the rest: a ready animated shot without your players. "stage": {{"film": "...", "colour": "", "text": ""}}. Use at most one or two in a video, only where the words are about exactly this:
{lines}"""


def manual(text=""):
    """`text` is the idea: with a large library, the lists show first what fits it."""
    stage.refresh()
    return f"""THE STAGE ("players" and "stage")
The pictures come from a 3D studio with clay figures. You do not describe a picture, you fill in a form, and everything in it is built, lit, filmed and animated exactly so. Only the words below exist, and what you wish for.

"wishes": the studio can build new things. When the story really needs an object or a place that is not in the lists, use a short new English name for it in the forms (small letters and _), and describe it here: [{{"name": "pressure_cooker", "kind": "thing", "about": "an old steel pressure cooker with a black handle and a red whistle", "height": 1.0}}]. "kind" is thing or place, "height" compares with a child of 2.7. At most 2 in a video, best the one thing the story is about; it can also be a player with a face. No new people, poses or movements. Otherwise leave "wishes" empty.

"players": everybody who plays a part, 1 to 4, each with a short name and a look. They look the same in every scene.
- People: {'; '.join(f'{k} ({v})' for k, v in stage.PEOPLE.items())}.
- Objects and animals with a face that can play a part, also as the narrator: {stage.about(stage.ALIVE, text)}. An object with feelings is often funnier and more touching than a person: it sees everything and can do almost nothing.
- Looks, all optional: "skin" ({_list(stage.SKINS)}), "hair" ({_list(stage.HAIRS)}), "hair_style" ({_list(stage.STYLES)}), "clothes" ({_list(stage.CLOTHES)}), "colour" and "second" for clothes or object ({_list(stage.COLOURS)}), "extras" ({_list(stage.EXTRAS)}).

"stage", one form for each scene:
- "place": {'; '.join(f'{k} ({v})' for k, v in stage.PLACES.items())}. "time": {_list(stage.TIMES)}. "weather": {_list(stage.WEATHER)}.
- "light": {'; '.join(f'{k} ({v})' for k, v in stage.LIGHTS.items())}. Light is feeling: lamp and glow for warmth and closeness, spot for loneliness or a big entrance. Avoid "dark" on close or extreme shots where a face or object must stay readable on a phone screen (prefer "lamp" or "glow").
- "shot": far, wide, full (one whole figure), medium, close (a face), extreme (the eyes). "angle": {_list(stage.ANGLES)}. "focus": the name of the one the camera is on. Leave "focus" empty ("") on 2- or 3-person wide, full, or medium shots so every player and held prop stays inside the frame; only set "focus" when using close or extreme on one speaker or listener. Change the shot size for rhythm — never use 3 identical shots in a row. A face in close-up is the strongest picture you have: use it for the hook, the turn and the end.
- "sets", once for the whole video, beside "players": how your places look: {{"bedroom": {{"wall": "teal", "floor": "tiles", "rug": "maroon", "mirror": true, "decor": "diwali"}}}}. "wall" and "rug": a colour; "floor": {_list(stage.FLOORS)}; "mirror" turns the room round; "decor": {'; '.join(f'{k} ({v})' for k, v in stage.DECOR.items())}. The name "all" is for every place. Let the home fit the people: a poor home, a grandmother's old house and a new flat do not look the same. Use "decor" only when the story happens at that time.
- "people": who is in the picture, at most {stage.MOST}, better 1 or 2:
  "who": a player. "at": {_list(stage.SPOTS)}. "face": {_list(stage.FACES)}. "look": {_list(stage.LOOKS)}, or the name of somebody or something in the picture (they then turn to each other).
  For persons also "pose": {stage.about(stage.POSES)}; and "holds": {_list(stage.offer(stage.HELD, text))}.
  "enters" and "leaves": walk or run. They really come in from the side, or go out at the end of the scene. It takes long to render, so use it at most twice in a video, for the moment that matters: somebody arrives, somebody goes. Only with a pose on two feet, in a wide or full shot; "leaves" not together with "then".
  "does", a small movement during the scene: {stage.about(stage.MOVES)}. Give idle characters gentle ambient motion (such as "breathe", "nod", or "tilt") so they feel alive instead of frozen.
- "things": up to 4 objects without a part: "what": {_list(stage.offer(stage.THINGS, text))}. "at": {_list(stage.THING_SPOTS)}. Optional "colour", "on" (true or false for candle, diya, lamp, phone, laptop, tv, bulb, oven, cake), "size" (0.5 to 2). Never list an object in "things" when a character in the same scene already "holds" it.
- "speaker", beside "say", not in the form: the player who speaks this line. What stands in quotation marks is said by them, the rest by the narrator: "say": "She said: “Eat. It is hot only once.”", "speaker": "ammamma". Without quotation marks the whole line is theirs. They get a voice of their own, and their mouth moves with it, so they must be in the picture. Use it for the two to four sentences that matter most.
- "narrator_is", once beside "players": the player who tells the story, if it is one of them. When they also speak in a scene, it is the same voice.
- "then": what CHANGES in the middle of the scene, at the moment a word is spoken. This is where jokes and feelings happen: the face falls, the light goes out, the arms go up. "on": that word, copied exactly from "say". Then only what is different: "light", "people" with new "face", "pose", "look", "holds", "on", or "action" ({_list(stage.TRANSITION_ACTIONS)}; initial "people" only supports {_list(stage.INITIAL_ACTIONS)}), "things" with a new "on" or "state" (open/closed for {_list(stage.OPENABLE)}). Use it in a third to half of all scenes.{_films()}

STAGING WELL
- The picture tells what the words leave out. "She was fine." while she hides her face is a story. "She was sad." with a sad face is a caption.
- What is named must be seen: when the line says "his phone", the phone is in his hand. Keep visual staging literal — never narrate fine body details (like "swollen hands") or unsupported physical actions (like kneeling, crawling, climbing, or vehicles driving through an indoor room) that 3D clay cannot show. When the line speaks of a feeling, show what the feeling does.
- A listener is as strong as a speaker: during an important sentence show the face of the one who hears it.
- For a joke: the words stay calm and polite, the picture shows the disaster. The change comes ON the last word.
- Motivated camera choices (never random alternation): use `wide`/`far` to establish a new place or time shift; `medium`/two-shot for interaction and tension between characters; `close`/`extreme` for inner emotion, key decisions, hooks, turns, and endings; reaction shots right after important dialogue; `low` angle for awe, authority, or triumph; `high` angle for vulnerability or loneliness; and keep consistent eyelines (`left` looking `right`, `right` looking `left`).
- Keep camera movement meaningful: `push_in` for rising tension or realization, `pull_out` for isolation or reveal, `slide_left`/`slide_right` for observation, `rise` for hope or scale, `orbit` for a pivotal turn.
- Keep cross-scene continuity tight: preserve character positions, screen direction, weather, and prop ownership across unbroken scenes in the same place and time.
- Vary angles, lighting, and places as the feeling turns: do not leave the camera on the same angle, light, and backdrop for every scene. Keep one main place when the story stays there, or move to another place when the plot moves.
- Use "effect": "punch" sparingly on the single biggest reveal or turn word (at most once or twice in a video), never on ordinary lines.
- The first scene is a face or a strange sight, close, in strong light. The last scene comes back to the first place or the first shot, and something in it is different now.
- The lower third of the picture belongs to the captions."""


FORM = """    {"beat": "hook | build | quiet | turn | answer | last", "feeling": "one word", "say": "...", "roman": "...", "strong": "...", "speaker": "", "acting": "how this line is said", "pause": 0, "effect": "", "title": "",
     "camera": "push_in | pull_out | slide_left | slide_right | rise | orbit",
     "stage": {"place": "...", "time": "...", "weather": "clear", "light": "...", "shot": "...", "angle": "eye", "focus": "", "people": [{"who": "...", "at": "", "face": "...", "look": "camera", "pose": "...", "holds": "", "does": ""}], "things": [{"what": "...", "at": "..."}], "then": {"on": "a word from say", "people": [{"who": "...", "face": "..."}]}}}"""

SAMPLE = {
    "players": {"clock": {"type": "clock", "colour": "red"}, "phone": {"type": "phone"}, "raju": {"type": "boy", "colour": "sky"}, "amma": {"type": "woman"}},
    "scenes": [
        {"say": "I was fired on a Monday.", "acting": "flat, still cannot believe it", "stage": {"place": "bedroom", "time": "night", "light": "spot", "shot": "close", "people": [{"who": "clock", "face": "sad", "does": "tilt"}]}},
        {"say": "By a phone.", "acting": "dry, disgusted", "stage": {"place": "bedroom", "time": "morning", "shot": "medium", "people": [{"who": "clock", "at": "left", "face": "annoyed", "look": "phone"}, {"who": "phone", "at": "right", "face": "smirk", "does": "bounce"}]}},
        {"say": "I know one thing. Six o'clock.", "acting": "simply, with dignity", "stage": {"place": "plain", "time": "morning", "shot": "medium", "people": [{"who": "clock", "face": "calm", "does": "nod"}], "then": {"on": "six", "people": [{"who": "clock", "face": "proud"}]}}},
        {"say": "The night before the big exam, he had one percent. Then he had none.", "acting": "slow, enjoying it", "stage": {"place": "bedroom", "time": "night", "light": "glow", "shot": "close", "people": [{"who": "phone", "face": "sleepy", "does": "tremble"}], "then": {"on": "none", "light": "dark", "people": [{"who": "phone", "on": False}]}}},
        {"say": "So I did the only thing I know.", "acting": "calm, decided", "stage": {"place": "bedroom", "time": "morning", "light": "dark", "shot": "extreme", "people": [{"who": "clock", "face": "angry", "does": "tremble"}]}},
    ],
}


def example():
    return "EXAMPLE OF THE STAGING (parts of a funny story told by an old alarm clock: learn the form, invent something else)\n" + json.dumps(SAMPLE, ensure_ascii=False)


_INDOOR_PLACES = {"bedroom", "living", "kitchen", "classroom", "office", "shop"}
_VEHICLE_PASS_RE = re.compile(r"\b(truck|bus|car|train|van|lorry|scooter|motorbike|auto|rickshaw)\s+(passed|drove|rushed|honked|rolled|stopped|pulled up|zoomed|came)\b|\b(passed|drove)\s+by\s+in\s+a\s+(truck|bus|car|auto|van)\b", re.I)
_UNSUPPORTED_POSE_RE = re.compile(r"\b(dropped to (his|her|their) knees|fell to (his|her|their) knees|on (his|her|their) knees|knelt|kneeling|crawled|crawling|collapsed on the floor|climbed (up|onto|the)|swam across|flying through|somersault)\b", re.I)
_SEATED_POSES = {"sit", "sit_hold", "sit_wave", "sit_hide", "sit_think", "sit_cheer", "chair", "chair_hold", "chair_type", "chair_think", "chair_cheer"}
_HANDS_BUSY_POSES = {"hide", "sleep", "crossed"}
_PASS_VERB_RE = re.compile(r"\b(handed|passed|gave)\s+(him|her|them|me|it|the)\b", re.I)
_RISE_MOVE_RE = re.compile(r"\b(stood up|jumped up|ran away|walked out|sprinted)\b", re.I)


def semantic_issues(scene, form, cast, number=1):
    """Validate requested physical actions against what the 3D stage can actually depict.

    Never invents unsupported Blender fields; flags contradictory or impossible staging honestly."""
    if not isinstance(scene, dict) or not isinstance(form, dict) or form.get("film"):
        return []
    issues = []
    spoken_text = f"{scene.get('say') or ''} {scene.get('roman') or ''}".lower()
    place = str(form.get("place") or "").lower()
    people = [p for p in (form.get("people") or []) if isinstance(p, dict)]
    then = form.get("then") if isinstance(form.get("then"), dict) else {}
    then_people = [p for p in (then.get("people") or []) if isinstance(p, dict)]

    # 1. Vehicle passing inside an indoor room.
    if place in _INDOOR_PLACES and _VEHICLE_PASS_RE.search(spoken_text):
        issues.append(f"Scene {number}: describes a vehicle passing inside indoor place {place!r} (move to 'street' or adjust the line).")

    # 2. Unsupported ground/acrobatic poses (kneeling, crawling, climbing, etc.).
    m_pose = _UNSUPPORTED_POSE_RE.search(spoken_text)
    if m_pose:
        issues.append(f"Scene {number}: action {m_pose.group(0)!r} is not supported by the 3D clay rig (use sit, crouch/hide, stand, or walk).")

    # 3. Sitting/standing contradiction without a `then` pose transition.
    has_then_pose = any(p.get("pose") for p in then_people)
    if people and not has_then_pose and _RISE_MOVE_RE.search(spoken_text):
        if all(str(p.get("pose") or "") in _SEATED_POSES for p in people):
            issues.append(f"Scene {number}: line says someone stood up or ran, but all staged characters remain seated without a 'then' pose change.")

    # 4. Holding an object while hands are hidden/asleep/crossed.
    for p in people:
        if p.get("holds") and str(p.get("pose") or "") in _HANDS_BUSY_POSES:
            issues.append(f"Scene {number}: {p.get('who', 'character')} holds {p['holds']!r} while in pose {p.get('pose')!r}, which hides or occupies their hands.")

    # 5. Passing/handing an object with only one character in frame (or no prop present).
    if _PASS_VERB_RE.search(spoken_text):
        if len(people) < 2 and not any(p.get("enters") or p.get("leaves") for p in people):
            issues.append(f"Scene {number}: line describes handing/passing an object, but fewer than 2 characters are staged in the scene.")

    # 6. Action placement check: transition actions belong inside `then.people`.
    for p in people:
        act = str(p.get("action") or "").strip().lower()
        if act in stage.TRANSITION_ACTIONS:
            issues.append(f"Scene {number}: {p.get('who', 'character')}: action {act!r} must be placed in \"then.people\", not initial \"people\".")

    return issues


def faults(answer):
    """What is wrong with the players and forms, in words the model can act on. Also where the story stands still."""
    cast, found = stage.players(answer.get("players"))
    if not cast:
        found.append("\"players\" is empty. Name everybody who plays a part, with a type.")
    shots, changes, same, before, films, walks = [], 0, 0, None, 0, 0
    scenes = [s for s in answer.get("scenes") or [] if isinstance(s, dict)]
    checked_forms = []
    for number, scene in enumerate(scenes, 1):
        form, wrong = stage.form(scene.get("stage"), cast, f"Scene {number}")
        checked_forms.append(form if form else (scene.get("stage") if isinstance(scene.get("stage"), dict) else {}))
        found += wrong[:3]
        if not form:
            continue
        if form.get("film"):
            films += 1
            shots.append("film")
            if before == json.dumps(form):
                found.append(f"Scene {number}: the same film twice.")
            before = json.dumps(form)
            continue
        if not form["people"] and not form["things"]:
            found.append(f"Scene {number}: nobody and nothing is in the picture.")
        held_now = {str(p.get("holds") or "").strip().lower() for p in form["people"] if p.get("holds")}
        dup_things = [t.get("what") for t in form["things"] if str(t.get("what") or "").strip().lower() in held_now]
        if dup_things:
            found.append(f"Scene {number}: {', '.join(dup_things)} is already in a character's hand (\"holds\"). Remove it from \"things\" so it is not duplicated.")
        if form.get("shot") in ("close", "extreme") and form.get("light") == "dark":
            found.append(f"Scene {number}: light \"dark\" on a {form['shot']} shot is too dim to read on phones. Use \"lamp\" or \"glow\" instead.")
        shots.append(form["shot"])
        walks += sum(bool(p.get("enters")) + bool(p.get("leaves")) for p in form["people"])
        changes += bool(form.get("then"))
        look = json.dumps({k: form[k] for k in ("place", "shot", "angle", "light")}) + json.dumps([[p["who"], p.get("face"), p.get("pose")] for p in form["people"]])
        same = same + 1 if look == before else 0
        if same:
            found.append(f"Scene {number}: the same picture as before. Change the shot, the face or who is in it.")
        before = look
        then = form.get("then") or {}
        if then.get("on") and then["on"].lower().strip(".,?…") not in str(scene.get("say") or "").lower():
            found.append(f"Scene {number}: the change waits for the word {then['on']!r}, which is not in \"say\". Copy a word exactly.")
    if films > 2:
        found.append(f"{films} films are too many. The story lives from its characters: keep the best two at most.")
    if walks > 3:
        found.append(f"{walks} times somebody walks in or out. Each one takes minutes to render: keep the two that matter.")
    if len(scenes) >= 6:
        if changes < max(len(scenes) // 5, 1):
            found.append("Almost nothing changes inside the scenes. Give a third of them a \"then\": a face, a pose or a light that changes on a word.")
        if not {"close", "extreme"} & set(shots):
            found.append("There is no close-up. Show faces: at the hook, at the turn and at the end.")
        for i in range(2, len(shots)):
            if shots[i] != "film" and shots[i] == shots[i - 1] == shots[i - 2]:
                found.append(f"Scenes {i - 1}-{i + 1} all use the same shot size ({shots[i]}). Vary shot sizes for rhythm (no 3 identical shots in a row).")
                break
    # Version 5.3 cast, narrator, dialogue & place/vehicle code checks
    import math
    import re
    visible_in = {name: [] for name in cast}
    meeting_scenes = 0
    for number, scene in enumerate(scenes, 1):
        sform = checked_forms[number - 1]
        if not sform or sform.get("film"):
            continue
        vis = set()
        for block in (sform, sform.get("then") if isinstance(sform.get("then"), dict) else {}):
            for p in block.get("people") or []:
                if isinstance(p, dict) and p.get("who"):
                    vis.add(str(p["who"]).lower())
            for t in block.get("things") or []:
                if isinstance(t, dict) and t.get("what"):
                    vis.add(str(t["what"]).lower())
        if len([p for p in sform.get("people") or [] if isinstance(p, dict)]) >= 2:
            meeting_scenes += 1
        for name in cast:
            if name in vis:
                visible_in[name].append(number)
        spoken_text = f"{scene.get('say') or ''} {scene.get('roman') or ''}".lower()
        place = str(sform.get("place") or "").lower()
        types_in = vis | {str((cast.get(v) or {}).get("type") or "").lower() for v in vis}
        if re.search(r"\b(auto|rickshaw|auto_rickshaw)\b", spoken_text) and not any("auto" in t or "rickshaw" in t for t in types_in):
            found.append(f"Scene {number}: names \"auto\" but no auto_rickshaw is shown in the scene.")
        if re.search(r"\b(tea stall|chai shop|the shop|my shop)\b", spoken_text) and place != "shop":
            found.append(f"Scene {number}: names a shop but place is {place!r}.")
        if re.search(r"\b(school|classroom)\b", spoken_text) and place not in ("classroom", "playground"):
            found.append(f"Scene {number}: names \"school\" but place is {place!r} (use classroom or playground).")
        found += semantic_issues(scene, sform, cast, number=number)
    narrator = str(answer.get("narrator") or answer.get("narrator_is") or "").strip().lower()
    if narrator in cast and scenes:
        seen_n = visible_in[narrator]
        if not seen_n:
            found.append(f"Narrator {narrator!r} is never seen in the video.")
        else:
            if len(seen_n) < math.ceil(len(scenes) / 3):
                found.append(f"Narrator {narrator!r} is seen in only {len(seen_n)} of {len(scenes)} scenes (needs at least a third).")
            if len(scenes) >= 2 and not ({1, 2} & set(seen_n)):
                found.append(f"Narrator {narrator!r} is not seen in the first two scenes.")
    for spk in {str(s.get("speaker") or "").strip().lower() for s in scenes}:
        if spk and spk in cast and not visible_in[spk]:
            found.append(f"Character {spk!r} speaks but is never seen in the video.")
    names_list = list(cast.items())
    for i in range(len(names_list)):
        for j in range(i + 1, len(names_list)):
            (n1, l1), (n2, l2) = names_list[i], names_list[j]
            if l1.get("type") == l2.get("type") and l1.get("type") in stage.PEOPLE:
                same_col = not (l1.get("colour") and l2.get("colour")) or l1.get("colour") == l2.get("colour")
                same_style = l1.get("clothes") == l2.get("clothes") and l1.get("hair_style") == l2.get("hair_style") and l1.get("hair") == l2.get("hair")
                if same_col or same_style:
                    found.append(f"Players {n1!r} and {n2!r} share type {l1.get('type')!r} and look too alike; give them different colour and hair or clothes.")
    if len(cast) >= 2 and meeting_scenes >= 2:
        non_narr_lines = sum(1 for s in scenes if (sp := str(s.get("speaker") or "").strip().lower()) in cast and sp != narrator)
        if non_narr_lines < 2:
            found.append(f"Two characters meet, but only {non_narr_lines} line(s) are spoken by a non-narrator character (need at least two lines).")
    return found[:16]
