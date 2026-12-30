"""Business packs: which people, objects and places belong to a trade, story ideas for it, and what must not be claimed.

One JSON file each in the folder `packs`. A new trade is a new file."""
import json

from . import parts, stage
from .common import ROOT, StudioError

HOME = ROOT / "packs"


def load():
    """{name: pack}, without the faulty ones."""
    found = {}
    for file in sorted(HOME.glob("*.json")) if HOME.is_dir() else ():
        try:
            pack = json.loads(file.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if isinstance(pack, dict) and pack.get("name"):
            found[file.stem] = pack
    return found


def get(name):
    packs = load()
    if name not in packs:
        raise StudioError(f"There is no pack {name!r}. Packs: {', '.join(packs)}.")
    return packs[name]


def _known(names):
    stage.refresh()
    everything = {*stage.PEOPLE, *stage.THINGS, *stage.PLACES}
    return [n for n in names or [] if n in everything]


def brief(name):
    """For the director: the set of this trade, and its rules."""
    pack = get(name)
    line = lambda key: stage.about(_known(pack.get(key)))
    about = [f"THE TRADE: {pack['name']} ({pack.get('for', '')})",
             f"These fit best. People: {line('people')}. Objects: {line('things')}. Places: {line('places')}.",
             "The story is still a story: small, human and funny or warm. The business appears because it belongs there, near the end.",
             "TRADE RULES, more important than a good line\n" + pack.get("rules", "")]
    if pack.get("ideas"):
        about.append("The kind of idea that works here (do not copy one, invent your own): " + " | ".join(pack["ideas"]))
    return "\n".join(about)


def words(name):
    """The names in the pack, so that a large library offers them first."""
    pack = get(name)
    return " ".join(_known([*(pack.get("people") or []), *(pack.get("things") or []), *(pack.get("places") or [])]))


def faults():
    """Names in the packs that the studio does not have."""
    out = []
    for name, pack in load().items():
        wanted = [*(pack.get("people") or []), *(pack.get("things") or []), *(pack.get("places") or [])]
        out += [f"packs/{name}.json: {n!r} does not exist." for n in wanted if n not in _known([n])]
    return out + [f"parts/{n}: {why}" for n, why in parts.load()[1].items()]
