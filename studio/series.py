"""A series: the same characters again and again, with a memory of what has happened.

People come back for characters, not for clips. One JSON file each in the folder `my-series` holds the cast with their
looks, how each of them is, how their home looks, the running jokes and what happened so far. The writer reads it before
every new episode, and the studio adds a line about each finished one."""
import json
import re
import time

from . import stage
from .common import ROOT, StudioError, write_json

HOME = ROOT / "my-series"
MEMORY = 12                  # episodes the writer hears about; older ones become one line each
KEYS = ("title", "about", "tone", "language", "voice", "voices", "cast", "sets", "jokes", "episodes")


def name_of(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:40]


def _file(name):
    file = HOME / f"{name_of(name)}.json"
    if not name_of(name):
        raise StudioError("Give the series a name in English letters.")
    return file


def names():
    return {f.stem: data["title"] for f in sorted(HOME.glob("*.json")) for data in [_read(f)] if data} if HOME.is_dir() else {}


def _read(file):
    try:
        data = json.loads(file.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("title") else None


def load(name):
    data = _read(_file(name))
    if data is None:
        raise StudioError(f"There is no series {name!r}. Series: {', '.join(names()) or 'none yet'}.")
    found = check(data)
    if found:
        raise StudioError(f"my-series/{name_of(name)}.json: {found[0]}")
    return data


def check(data):
    """What is wrong with a series."""
    unknown = sorted(set(data) - set(KEYS))
    if unknown:
        return [f"unknown fields: {', '.join(unknown)}. Known: {', '.join(KEYS)}."]
    cast = data.get("cast")
    if not isinstance(cast, dict) or not 1 <= len(cast) <= 6 or not all(isinstance(c, dict) and isinstance(c.get("looks"), dict) for c in cast.values()):
        return ['"cast" needs 1 to 6 characters: {"raju": {"looks": {"type": "boy"}, "is": "always late, never sorry"}}.']
    _, faults = stage.players({n: c["looks"] for n, c in cast.items()})
    return faults + stage.sets(data.get("sets"))[1]


def save(name, data):
    HOME.mkdir(exist_ok=True)
    write_json(_file(name), {k: data[k] for k in KEYS if k in data})


def start(name, plan, about=""):
    """Make a series from a video that people liked: its characters and rooms stay."""
    file = _file(name)
    if file.exists():
        raise StudioError(f"The series {file.stem} exists already.")
    if not plan.get("players"):
        raise StudioError("Only a 3D video with characters can become a series.")
    story = (plan.get("idea") or {}).get("story") or plan.get("title")
    data = {"title": name.replace("-", " ").strip().title(), "about": about or story, "tone": " + ".join((plan.get("idea") or {}).get("genre") or []), "language": plan.get("language") or "en", "voice": plan.get("voice") or "auto",
            "cast": {n: {"looks": looks, "is": ""} for n, looks in plan["players"].items()}, "sets": plan.get("sets") or {}, "jokes": [], "episodes": []}
    found = check(data)
    if found:
        raise StudioError(found[0])
    save(name, data)
    remember(name, plan)
    return file


def brief(name):
    """For the writer: who they are, and what has happened."""
    data = load(name)
    lines = [f"THIS IS EPISODE {len(data.get('episodes') or []) + 1} OF THE SERIES \"{data['title']}\"", str(data.get("about") or "")]
    if data.get("tone"):
        lines.append(f"Tone: {data['tone']}")
    lines.append("THE REGULAR CHARACTERS. Use only the ones you need, with exactly these names and looks. Do not describe their looks again.")
    lines += [f"- {n} ({c['looks'].get('type')}): {c.get('is') or 'show who they are by what they do'}" for n, c in data["cast"].items()]
    if data.get("jokes"):
        lines.append("RUNNING JOKES, use at most one, and turn it a little further than last time: " + " | ".join(map(str, data["jokes"][-8:])))
    episodes = data.get("episodes") or []
    if episodes:
        lines.append("WHAT HAPPENED SO FAR (do not tell it again; somebody who sees only this episode must still understand everything)")
        lines += [f"- {e.get('title')}" + (f": {e.get('story')}" if n >= len(episodes) - MEMORY else "") for n, e in enumerate(episodes)]
    lines.append("One guest who appears only in this episode is allowed: add them to \"players\". If a new running joke is born, write it in \"joke\" beside \"players\": one short sentence. Otherwise leave \"joke\" empty.")
    return "\n".join(lines)


def dress(name, answer):
    """The regular characters and their rooms look as always, whatever the writer sent."""
    data = load(name)
    given = answer.get("players") if isinstance(answer.get("players"), dict) else {}
    regular = {n: c["looks"] for n, c in data["cast"].items()}
    used = json.dumps(answer.get("scenes"), ensure_ascii=False)
    guests = {n: looks for n, looks in given.items() if re.sub(r"[^\w]+", "_", str(n)).strip("_").lower() not in regular}
    answer["players"] = {**{n: looks for n, looks in regular.items() if f'"{n}"' in used}, **dict(list(guests.items())[:3])}
    if data.get("sets"):
        fresh = answer.get("sets") if isinstance(answer.get("sets"), dict) else {}
        answer["sets"] = {**fresh, **{place: {**({"decor": fresh[place]["decor"]} if isinstance(fresh.get(place), dict) and fresh[place].get("decor") else {}), **look} for place, look in data["sets"].items()}}


def voice_map(name):
    """Saved per-character voice assignments for a series (empty dict if missing/unset)."""
    try:
        data = _read(_file(name))
    except StudioError:
        return {}
    if not data or not isinstance(data.get("voices"), dict):
        return {}
    return {str(k).lower(): str(v) for k, v in data["voices"].items() if k and v}


def remember(name, plan):
    """Write down what happened and persist character voice assignments across episodes."""
    data = _read(_file(name))
    if data is None:
        return
    idea = plan.get("idea") or {}
    episodes, title = data.setdefault("episodes", []), str(plan.get("title") or "")[:100]
    entry = {"title": title, "story": str(idea.get("story") or " ".join(str(s.get("say") or "") for s in plan["scenes"]))[:400], "day": time.strftime("%Y-%m-%d")}
    same = next((n for n, e in enumerate(episodes) if e.get("title") == title), None)
    if same is None:
        episodes.append(entry)
    else:
        episodes[same] = entry
    joke = str(idea.get("joke") or "").strip()[:200]
    if joke and joke not in data.setdefault("jokes", []):
        data["jokes"].append(joke)
    for place, look in (plan.get("sets") or {}).items():          # a room seen for the first time stays as it was
        data.setdefault("sets", {}).setdefault(place, {k: v for k, v in look.items() if k != "decor"})
    data["sets"] = {k: v for k, v in (data.get("sets") or {}).items() if v}
    identities = plan.get("voice_identities")
    if isinstance(identities, dict) and identities:
        saved_voices = data.setdefault("voices", {})
        for char_name, ident in identities.items():
            if isinstance(ident, dict) and ident.get("voice") and not ident.get("fallback_to_narrator"):
                saved_voices[str(char_name).lower()] = str(ident["voice"])
    save(name, data)
