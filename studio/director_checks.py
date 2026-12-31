"""Pure plan and staging checks and cleaners for Reel Studio.

Extracted from ``studio/director.py`` so validation, text cleanup, narrator
matching, and stage sanitization live separately from LLM orchestration and IO.
Must not import ``director``, ``brains``, ``builder``, ``voice``, ``pipeline``,
``server``, or ``blender``.
"""
import json
import re

from . import continuity, drama, everyday, stage, stage_guide, stories
from .plan import LANGUAGES, TEMPO

PACE = {"en": 2.5, "hi": 2.6, "te": 2.0, "ta": 1.95}  # spoken words per second in a short video
SHOTS = ("wide", "medium", "close", "detail")

BANNED = re.compile(
    r"are you tired of|look no further|in today'?s world|\bunlock\b|\belevate\b|game.?changer|say goodbye|#\w|!|[\U0001F300-\U0001FAFF\u2600-\u27BF]",
    re.I,
)
FAREWELL = re.compile(
    r"\b(the moral|because in the end|never forget|follow (me|us|for)|subscribe|like and|share this|thanks for|what do you think|comment below)\b",
    re.I,
)
FLAT = re.compile(
    r"^\W*(hi\b|hello|hey guys|welcome|today (we|i)('ll| will| are| am)|did you know|in this (video|reel)|have you ever wondered|let me tell you|once upon a time|हेलो|नमस्ते|आज हम|क्या आप जानते|నమస్తే|నమస్కారం|ఈ వీడియో|ఈరోజు మనం|மக்களே|வணக்கம்|இன்னைக்கு நாம)",
    re.I,
)

_TYPE_ALIASES = {
    "grandmother": "grandma",
    "nani": "grandma",
    "dadi": "grandma",
    "ammamma": "grandma",
    "nayanamma": "grandma",
    "grandfather": "grandpa",
    "nana": "grandpa",
    "dada": "grandpa",
    "thatha": "grandpa",
}
_NOT_PLAYER_HEAD = re.compile(
    r"\b(of|about|for|watching|who|both|and|storyteller|narrator|voice|witness|observer|stranger|somebody|someone|unseen|omniscient)\b",
    re.I,
)

_ALT_COLOURS = ("blue", "maroon", "teal", "orange", "green", "brown", "yellow", "purple", "grey")
_ALT_CLOTHES = ("shirt", "kurta", "jacket", "tshirt", "waistcoat", "hoodie")
_LIT_SOURCES = {"lamp", "candle", "diya", "bulb", "lantern", "phone", "tv", "laptop"}


def pace_of(c):
    """Spoken words per second of video: a calm story leaves almost half of the time to the pictures."""
    return PACE[c["language"]] * TEMPO[c["tempo"]]["pace"]


def is_business(answer, c):
    genres = c["genres"] or stories.clean(answer.get("genre"))
    return "business" in genres


def _digits(text):
    return "".join(str(ord(ch) - ord(z)) if (z := next((b for b in "౦०௦" if ord(b) <= ord(ch) <= ord(b) + 9), None)) else ch for ch in text)


def _numbers(text):
    return {n.lstrip("0") or "0" for n in re.findall(r"\d+", re.sub(r"(?<=\d),(?=\d)", "", _digits(text)))}


def _calm(text):
    """No quotes around the line and no exclamation marks, which make voices shout."""
    text = text.strip()
    if re.fullmatch(r'["“][^"“”]*["”]?|[^"“”]*["”]', text):         # around the whole line; inside, they say who speaks
        text = text.strip('"“”')
    text = re.sub(r"\.{3,}", "…", text).replace("!", ".")
    return re.sub(r"([.?…।])\.+", r"\1", text)


def _tidy(answer):
    """Fix what needs no judgement: list wrappers, number words, stray marks."""
    answer = answer.get("plan", answer) if isinstance(answer.get("plan"), dict) else answer
    for scene in answer.get("scenes") if isinstance(answer.get("scenes"), list) else []:
        if not isinstance(scene, dict):
            continue
        photo = scene.get("photo")
        if isinstance(photo, str):
            number = re.search(r"\d+", photo)
            scene["photo"] = int(number[0]) if number else None
        elif isinstance(photo, list):
            scene["photo"] = next((p for p in photo if isinstance(p, int)), None)
        elif isinstance(photo, bool) or photo == 0:
            scene["photo"] = None
        if isinstance(scene.get("say"), str):
            scene["say"] = _calm(scene["say"])
    return answer


def _cut(text, limit):
    """Shorten to whole sentences or words, never in the middle of a word."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(text) <= limit:
        return text
    short = text[:limit].rsplit(" ", 1)[0]
    stop = max(short.rfind(m) for m in ".?।,;")
    return short[:stop + 1].rstrip(",;") if stop > limit * 0.55 else short


def _pick(value, allowed, default):
    word = str(value or "").split("|")[0].strip().lower()
    return word if word in allowed else default


def _caption_parts(scene, say, language):
    """The word to highlight and the line in English letters, only if they really belong to the line."""
    strong, roman = _cut(scene.get("strong"), 40), _cut(scene.get("roman"), 320)
    plain = lambda t: re.sub(r"[^\w\u0900-\u0dff]", "", t.lower())
    if plain(strong) not in [plain(w) for w in say.split()]:
        strong = ""
    if language == "en" or re.search(r"[\u0900-\u0dff]", roman):
        roman = ""
    return {"strong": strong, "roman": roman}


def _pause(value):
    try:
        return round(min(max(float(value or 0), 0.0), 1.8), 2)
    except (TypeError, ValueError):
        return 0.0


def _teller(answer, cast):
    """The player whose voice is the narrator's, when the narrator IS one of them.

    Honours explicit `narrator_is` first; otherwise matches only the head subject phrase of `narrator`
    (e.g. "the boy himself", "the tea seller", "the grandmother, years later"). Mentions in clauses
    like "a neighbour who watches the boy" or "an old friend of grandma" return ""."""
    if not cast:
        return ""
    explicit = re.sub(r"[^\w]+", "_", str(answer.get("narrator_is") or "")).strip("_").lower()
    if explicit in cast:
        return explicit
    text = str(answer.get("narrator") or "").strip().lower()
    if not text:
        return ""
    # Keep only the head noun phrase before commas or subordinate/participial clauses.
    head = re.split(
        r"[,;:.—–()]|\b(?:who|that|which|remembering|reflecting|looking|talking|telling|speaking|watching|recalling|confessing|sitting|standing|waiting|thinking|years later|long after)\b",
        text,
        maxsplit=1,
    )[0].strip()
    if not head or _NOT_PLAYER_HEAD.search(head):
        return ""
    words = [w for w in re.findall(r"[a-z0-9_]+", head) if w not in ("the", "a", "an", "this", "himself", "herself", "itself", "themselves")]
    if not words:
        return ""
    candidates = {w for w in words} | {_TYPE_ALIASES[w] for w in words if w in _TYPE_ALIASES}
    # Prefer matching the actual head noun (last word of the subject phrase) or full phrase.
    last = words[-1]
    last_forms = {last, _TYPE_ALIASES.get(last, last)}
    key_hits = [k for k in cast if k.replace("_", " ") == " ".join(words) or k in last_forms]
    if len(key_hits) == 1:
        return key_hits[0]
    if len(key_hits) > 1:
        return ""
    type_hits = [
        k for k, look in cast.items()
        if str((look or {}).get("type") or "").replace("_", " ").strip().lower() in last_forms
        or str((look or {}).get("type") or "").strip().lower() in candidates and last in (str((look or {}).get("type") or "").split("_"))
    ]
    return type_hits[0] if len(type_hits) == 1 else ""


def _diversify_cast(cast):
    """Ensure two human players of the same type always differ in colour AND clothes/hair."""
    seen = {}
    for name, look in cast.items():
        ptype = look.get("type")
        if ptype not in stage.PEOPLE:
            continue
        if ptype not in seen:
            seen[ptype] = [look]
            continue
        used_cols = {l.get("colour") or "blue" for l in seen[ptype]}
        used_cloth = {l.get("clothes") or "" for l in seen[ptype]}
        if not look.get("colour") or look.get("colour") in used_cols:
            look["colour"] = next((col for col in _ALT_COLOURS if col not in used_cols), "maroon")
        if all(look.get(k) == prev.get(k) for k in ("clothes", "hair_style", "hair") for prev in seen[ptype]):
            look["clothes"] = next((cl for cl in _ALT_CLOTHES if cl not in used_cloth), "kurta")
        seen[ptype].append(look)
    return cast


def _fix_dark_closeup(form):
    """Convert dim light='dark' close-ups without a visible light source to 'lamp'."""
    if not isinstance(form, dict):
        return form
    if form.get("shot") in ("close", "extreme") and form.get("light") == "dark":
        sources = {str(t.get("what") or "").lower() for t in form.get("things") or [] if isinstance(t, dict)}
        sources |= {str(p.get("holds") or "").lower() for p in form.get("people") or [] if isinstance(p, dict) and p.get("holds")}
        if not (sources & _LIT_SOURCES):
            form["light"] = "lamp"
    return form


def _dedupe_held_things(form):
    """Never duplicate a prop in `things` when a character in the same scene already `holds` it."""
    if not isinstance(form, dict):
        return form
    held = {str(p.get("holds") or "").strip().lower() for p in form.get("people") or [] if isinstance(p, dict) and p.get("holds")}
    if held and isinstance(form.get("things"), list):
        form["things"] = [t for t in form["things"] if not (isinstance(t, dict) and str(t.get("what") or "").strip().lower() in held)]
    return form


def problems(answer, c):
    """Everything wrong with an answer, in words the model can act on."""
    found = []
    scenes = answer.get("scenes")
    if not isinstance(scenes, list) or not scenes or not all(isinstance(s, dict) for s in scenes):
        return ["\"scenes\" must be a list of scene objects."]
    if abs(len(scenes) - c["count"]) > (1 if c["count"] > 4 else 0):
        found.append(f"There are {len(scenes)} scenes. Give exactly {c['count']}.")
    if not all(str(answer.get(k) or "").strip() for k in ("title", "voice_style") + (() if c["world"] == "3d" else ("style",))):
        found.append("title, style and voice_style must not be empty." if c["world"] != "3d" else "title and voice_style must not be empty.")
    if len(str(answer.get("title") or "")) > 45:
        found.append("The title is too long for the screen. Use at most 6 short words.")
    longest = max(round((c["seconds"] - 3) * pace_of(c) / c["count"]) + 8, 15)
    used = []
    for n, scene in enumerate(scenes, 1):
        say, picture, motion = (str(scene.get(k) or "").strip() for k in ("say", "picture", "motion"))
        photo = scene.get("photo")
        if not say:
            found.append(f"Scene {n}: \"say\" is empty.")
        elif len(say.split()) > longest or len(say) > 300:
            found.append(f"Scene {n}: \"say\" has {len(say.split())} words. Use at most {longest}.")
        if BANNED.search(say):
            found.append(f"Scene {n}: \"say\" contains a cliche, an exclamation mark, an emoji or a hashtag. Write it like a person talking.")
        if say and everyday.wrong_script(say, c["language"], c["mix"]):
            found.append(f"Scene {n}: \"say\" must be written in {LANGUAGES[c['language']]} script, with only the English words in English letters.")
        for word, people_say in everyday.bookish(say, c["language"], c["mix"])[:3]:
            found.append(f"Scene {n}: \"{word}\" is a word from books. People say: {people_say}.")
        if n == 1 and len(say.split()) > 11:
            found.append("Scene 1: the first line is too long to stop anyone. Use at most 9 words.")
        if n == 1 and (FLAT.search(say) or stories.generic_hook(say, c["language"])):
            found.append("Scene 1: the first line is a greeting, a topic or a general truth. Begin in the middle of the trouble, with a question the viewer must see answered.")
        if c["world"] == "3d":
            continue
        shot = str(scene.get("shot") or "").strip().lower()
        if photo is None and shot in SHOTS and n > 1 and isinstance(scenes[n - 2], dict) and str(scenes[n - 2].get("shot") or "").strip().lower() == shot and scenes[n - 2].get("photo") is None:
            found.append(f"Scene {n}: the same shot size as before ({shot}). Change it, and the beginning of the picture description with it.")
        if photo is not None and (not isinstance(photo, int) or not 1 <= photo <= c["photos"]):
            found.append(f"Scene {n}: \"photo\" is {photo!r}, but " + (f"only photos 1 to {c['photos']} exist." if c["photos"] else "there are no photos. Use null."))
        elif photo is None and c["can_create"] and len(picture.split()) < 25:
            found.append(f"Scene {n}: \"picture\" is too thin. Describe shot, subject, moment, place, light and lens in 45 to 90 words.")
        elif photo is not None:
            used.append(photo)
            if picture and not c["can_change"]:
                found.append(f"Scene {n}: a photo can only be shown as it is here. Set \"picture\" to \"\".")
        if len(picture) > 1150 or len(motion) > 580:
            found.append(f"Scene {n}: \"picture\" or \"motion\" is too long.")
        if (picture or photo is not None) and not motion:
            found.append(f"Scene {n}: \"motion\" is empty.")
    if c["world"] == "3d":
        found += stage_guide.faults(answer)
        found += continuity.check_continuity(answer)[:3]
    spoken = sum(len(str(s.get("say") or "").split()) for s in scenes)
    room = (c["seconds"] - 3) * pace_of(c)
    if spoken > 1.25 * room:
        found.append(f"All lines together have {spoken} words. {c['seconds']} seconds hold about {round(room)}. The telling would feel rushed. Cut words, or a scene that nobody would miss.")
    if c["seconds"] >= 25 and len(scenes) >= 6:
        acting = [str(s.get("acting") or "").strip().lower() for s in scenes]
        if len(set(acting) - {""}) < 0.5 * len(scenes):
            found.append("The lines would all be spoken in the same way. Give every scene its own \"acting\": how this line is said, changing with the feeling.")
        sentences = [w for s in scenes for w in re.split(r"(?<=[.?!।…])\s+", str(s.get("say") or "").strip()) if w]
        if sentences and sum(len(w.split()) for w in sentences) / len(sentences) > (9.5 if c["language"] == "en" else 8):
            found.append("The sentences are too long for the ear. Break them up: mostly 3 to 9 words, one thought in each.")
        last = str(scenes[-1].get("say") or "")
        if len(last.split()) > 12:
            found.append("The last line is too long to be an ending. Say it in the fewest and simplest words, and let it answer the first line.")
        elif FAREWELL.search(last) and not is_business(answer, c):
            found.append("The last line is a moral, a summary or a request to the viewer. End inside the story: the first line comes back with a new meaning.")
    if stories.explains(c):
        found += stories.fact_flags(answer, c)
    if c["use"] != "as_is":
        found += drama.findings(answer, c["language"], is_business(answer, c))
    if not str(answer.get("retell") or "").strip():
        found.append("\"retell\" is empty. If the story cannot be told in one plain sentence, it is not clear yet.")
    if c["world"] != "3d" and not str(answer.get("thread") or "").strip():
        found.append("\"thread\" is empty. Name the object, person or place that the eye follows through the pictures.")
    if c["photos"] and c["use"] != "new_scenes" and c["count"] >= c["photos"]:
        missing = [str(p) for p in range(1, c["photos"] + 1) if p not in used]
        if missing:
            found.append(f"Photo {', '.join(missing)} is not used. Use every photo at least once.")
    elif c["photos"] and not used:
        found.append("The photos are not used at all.")
    said = " ".join([str(s.get("say") or "") + " " + str(s.get("title") or "") for s in scenes] + [str(answer.get("title") or ""), str((answer.get("end") or {}).get("say") or "")])
    # In a story, numbers may be invented. About a business they may not, and claims about the world stand in "facts".
    invented = sorted(_numbers(said) - _numbers(c["facts"]) - _numbers(json.dumps(answer.get("facts") or "", ensure_ascii=False))) if is_business(answer, c) else []
    if invented:
        found.append(f"These numbers are not in the brief: {', '.join(invented)}. Remove them, do not invent facts.")
    return found
