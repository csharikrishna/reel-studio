"""The plan: one readable JSON file that describes a whole video.

The app, the command line and a coding assistant all produce the same plan, so every
video can be opened, edited and rendered again."""
import re
from pathlib import Path

from .common import SHAPES, StudioError

LANGUAGES = {"en": "English", "te": "Telugu", "hi": "Hindi", "ta": "Tamil"}
LOOKS = ("warm", "clean", "bold")
# How a story is told. speed: of the voice. lead, rest, breath: seconds of quiet before a line, after it and between its
# sentences. cut: how long two pictures melt into each other. end: how long the last picture stays after the last word.
TEMPO = {"calm": {"speed": 0.90, "lead": 0.35, "rest": 0.80, "breath": 0.34, "cut": 0.95, "end": 3.0, "pace": 0.60},
         "natural": {"speed": 0.97, "lead": 0.25, "rest": 0.45, "breath": 0.16, "cut": None, "end": 1.8, "pace": 0.78},
         "brisk": {"speed": 1.06, "lead": 0.20, "rest": 0.26, "breath": 0.0, "cut": None, "end": 0.7, "pace": 1.0}}
MUSIC = ("tender", "warm", "upbeat", "calm", "tense", "playful", "curious", "none")
EFFECTS = ("", "riser", "hit", "silence", "punch")  # sound and picture effects at the turns of a story
CAMERAS = ("auto", "push_in", "pull_out", "slide_left", "slide_right", "rise", "orbit")
VISUALS = ("auto", "ai", "photo")
IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
VIDEOS = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
SOUNDS = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".webm", ".mp4"}
MAX_SCENES = 24
CAPTIONS = ("auto", "pop", "box", "clean", "none")  # auto follows the look
LETTERS = ("spoken", "roman")  # captions as spoken, or everything in English letters
MAX_REFERENCES = 4

# A scene shows `media` as it is. With `picture` (a description) a new picture is created,
# and `references` are real photos whose subject the new picture must keep.
SCENE_KEYS = {"say", "title", "media", "picture", "references", "take", "camera", "motion", "search", "visuals", "recording", "roman", "strong", "sound", "cast", "pause", "effect", "acting", "stage", "speaker"}
PLAN_KEYS = {"title", "language", "shape", "look", "music", "voice", "voice_style", "style", "visuals", "brand", "scenes", "end", "idea", "post", "mix", "cast", "captions", "letters", "tempo", "players", "sets", "wishes", "series", "narrator", "voices", "narrator_is", "engine", "retell"}


def _text(value, name, limit):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise StudioError(f"{name} must be text.")
    value = re.sub(r"\s+", " ", value).strip()
    if len(value) > limit:
        raise StudioError(f"{name} is {len(value)} characters long. Keep it under {limit}.")
    return value


def _choice(value, name, allowed, default):
    if value in (None, ""):
        return default
    if value not in allowed:
        raise StudioError(f"{name} is {value!r}. Use one of: {', '.join(allowed)}.")
    return value


def _file(value, base, name, kinds):
    if not value:
        return None
    path = Path(value)
    path = path if path.is_absolute() else Path(base) / path
    if not path.is_file():
        raise StudioError(f"{name}: the file {value} was not found.")
    if path.suffix.lower() not in kinds:
        raise StudioError(f"{name}: {path.name} is not supported. Use {', '.join(sorted(kinds))}.")
    return path.resolve()


def _references(value, base, where):
    if not value:
        return []
    if not isinstance(value, list) or len(value) > MAX_REFERENCES:
        raise StudioError(f"{where} references must be a list of up to {MAX_REFERENCES} photos.")
    return [_file(item, base, f"{where} references", IMAGES) for item in value]


def _unknown(given, known, where):
    extra = sorted(set(given) - known)
    if extra:
        raise StudioError(f"{where} has unknown fields: {', '.join(extra)}. Known fields: {', '.join(sorted(known))}.")


def check(raw, base):
    """Return a complete, valid plan, or raise a StudioError that says what to change."""
    if not isinstance(raw, dict):
        raise StudioError("The plan must be a JSON object.")
    _unknown(raw, PLAN_KEYS, "The plan")
    brand = raw.get("brand") or {}
    _unknown(brand, {"name", "tagline", "contact", "logo", "color"}, "brand")
    color = _text(brand.get("color"), "brand.color", 7)
    if color and not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise StudioError("brand.color must look like #D9A441.")
    music = raw.get("music") or "warm"
    if music not in MUSIC:
        music = _file(music, base, "music", {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"})
    plan = {
        "title": _text(raw.get("title"), "title", 120) or "Untitled",
        "language": _choice(raw.get("language"), "language", tuple(LANGUAGES), "en"),
        "shape": _choice(raw.get("shape"), "shape", tuple(SHAPES), "9:16"),
        "look": _choice(raw.get("look"), "look", LOOKS, "warm"),
        "music": music,
        "voice": _text(raw.get("voice"), "voice", 60) or "auto",
        "voice_style": _text(raw.get("voice_style"), "voice_style", 300),
        "tempo": _choice(raw.get("tempo"), "tempo", tuple(TEMPO), "natural"),
        "style": _text(raw.get("style"), "style", 700),
        "visuals": _choice(raw.get("visuals"), "visuals", VISUALS, "auto"),
        "cast": _text(raw.get("cast"), "cast", 420),
        "captions": _choice(raw.get("captions"), "captions", CAPTIONS, "auto"),
        "letters": _choice(raw.get("letters"), "letters", LETTERS, "spoken"),
        "brand": {"name": _text(brand.get("name"), "brand.name", 40), "tagline": _text(brand.get("tagline"), "brand.tagline", 70),
                  "contact": _text(brand.get("contact"), "brand.contact", 60), "logo": _file(brand.get("logo"), base, "brand.logo", IMAGES), "color": color},
        "scenes": [],
    }
    from . import stage
    plan["players"], faults = stage.players(raw.get("players"))
    _text(raw.get("series"), "series", 60)
    plan["narrator"] = _text(raw.get("narrator"), "narrator", 24).lower()
    if plan["narrator"] and plan["narrator"] not in plan["players"]:
        faults.append(f"\"narrator\" {plan['narrator']!r} must be one of the players, or empty for a voice from outside.")
    plan["voices"] = {str(k).lower(): _text(v, f"voice of {k}", 60) for k, v in raw["voices"].items()} if isinstance(raw.get("voices"), dict) else {}
    plan["sets"], wrong = stage.sets(raw.get("sets"))
    faults += wrong
    scenes = raw.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise StudioError("The plan needs at least one scene.")
    if len(scenes) > MAX_SCENES:
        raise StudioError(f"The plan has {len(scenes)} scenes. Use at most {MAX_SCENES}.")
    for number, scene in enumerate(scenes, 1):
        where = f"Scene {number}"
        if not isinstance(scene, dict):
            raise StudioError(f"{where} must be a JSON object.")
        _unknown(scene, SCENE_KEYS, where)
        entry = {
            "say": _text(scene.get("say"), f"{where} say", 320),
            "title": _text(scene.get("title"), f"{where} title", 60),
            "media": _file(scene.get("media"), base, f"{where} media", IMAGES | VIDEOS),
            "picture": _text(scene.get("picture"), f"{where} picture", 1200),
            "references": _references(scene.get("references"), base, where),
            "take": scene["take"] if isinstance(scene.get("take"), int) else 1,
            "recording": _file(scene.get("recording"), base, f"{where} recording", SOUNDS),
            "camera": _choice(scene.get("camera"), f"{where} camera", CAMERAS, "auto"),
            "motion": _text(scene.get("motion"), f"{where} motion", 600),
            "search": _text(scene.get("search"), f"{where} search", 80),
            "roman": _text(scene.get("roman"), f"{where} roman", 340),
            "strong": _text(scene.get("strong"), f"{where} strong", 60),
            "sound": _text(scene.get("sound"), f"{where} sound", 200),
            "cast": scene.get("cast") is True,
            "pause": min(max(float(scene["pause"]), 0.0), 2.0) if isinstance(scene.get("pause"), (int, float)) else 0.0,
            "acting": _text(scene.get("acting"), f"{where} acting", 120),
            "effect": _choice(scene.get("effect"), f"{where} effect", EFFECTS, ""),
            "visuals": _choice(scene.get("visuals"), f"{where} visuals", VISUALS, plan["visuals"]),
        }
        entry["stage"] = None
        entry["speaker"] = _text(scene.get("speaker"), f"{where} speaker", 24).lower()
        if entry["speaker"] and entry["speaker"] not in plan["players"]:
            faults.append(f"{where}: \"speaker\" {entry['speaker']!r} must be one of the players: {', '.join(plan['players']) or 'there are none'}.")
        if scene.get("stage"):
            entry["stage"], wrong = stage.form(scene["stage"], plan["players"], where)
            faults += wrong
            style = {**plan["sets"].get("all", {}), **plan["sets"].get(entry["stage"].get("place"), {})}
            if style and not entry["stage"].get("film"):
                entry["stage"]["set"] = style
            if entry["speaker"]:
                for person in entry["stage"].get("people") or []:
                    if person["who"] == entry["speaker"]:
                        person["speaks"] = True              # the mouth follows the voice, see stage.StageShot
        if not (entry["say"] or entry["title"] or entry["media"] or entry["picture"] or entry["stage"]):
            raise StudioError(f"{where} is empty. Give it something to say, a title or a photo.")
        plan["scenes"].append(entry)
    if faults:
        raise StudioError(" ".join(faults[:4]))
    end = raw.get("end")
    if end is None:
        end = {"title": plan["brand"]["name"]} if plan["brand"]["name"] else {}
    _unknown(end, {"say", "title", "button"}, "end")
    plan["end"] = {"say": _text(end.get("say"), "end say", 200), "title": _text(end.get("title"), "end title", 60) or plan["brand"]["name"],
                   "button": _text(end.get("button"), "end button", 60) or plan["brand"]["contact"]} if any(end.values()) else None
    return plan

