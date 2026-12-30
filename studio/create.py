"""From an idea to a video folder, and changes to a finished video in plain words.

The app and the command line both use these two functions."""
import json

from . import brains, cloud, director, everyday, packs, pictures, projects, series, stage, stories
from .common import StudioError, settings, write_json
from .plan import LANGUAGES, SHAPES


def abilities():
    """What can be created right now, for the director and for the app."""
    values = settings()
    budget = float(values["budget"] or 0)
    return {"pictures": pictures.makers(budget), "from_photos": pictures.makers(budget, references=True), "stock": bool(values["pexels_key"])}


def world(options, can=None):
    """3D studio or pictures. Without a choice: 3D for a story when it is installed or nothing else can make pictures."""
    if options.get("world") in ("3d", "pictures"):
        return options["world"]
    if (options.get("series") or options.get("pack")) and not options.get("photos"):
        return "3d"
    if options.get("photos") or options.get("reference") or "business" in (options.get("genres") or ()):
        return "pictures"
    can = can or abilities()
    if settings()["pictures"] == "stock" and can["stock"]:
        return "pictures"
    return "3d" if stage.installed() or not (can["pictures"] or can["stock"]) else "pictures"


def _prepare(options, tell):
    if options.get("pack"):
        packs.get(options["pack"])
    regular = series.load(options["series"]) if options.get("series") else {}
    if regular:
        options["language"] = regular.get("language") or options.get("language")
        if options.get("voice") in (None, "", "auto"):
            options["voice"] = regular.get("voice") or "auto"
    language, shape = options.get("language") or "en", options.get("shape") or "9:16"
    if language not in LANGUAGES or shape not in SHAPES:
        raise StudioError("Choose a language and a shape from the list.")
    can, study = abilities(), None
    if options.get("reference"):
        tell("Studying the reference video", 0.02)
        study = director.study_video(options["reference"])
    photos = list(options.get("photos") or [])
    seconds = int(options.get("seconds") or 0)
    seconds = min(max(seconds, 12), director.LONGEST) if seconds else 0  # 0: the director decides
    mix = options.get("mix") if options.get("mix") in everyday.MIXES else "everyday"
    prepared = director.prepare(options.get("idea"), language, seconds, options.get("brand"), photos, options.get("use") or "auto",
                                can_create=bool(can["pictures"]), can_change=bool(can["from_photos"]), wish=options.get("wish") or "", study=study, mix=mix,
                                genres=options.get("genres") or (), closing=options.get("closing") if isinstance(options.get("closing"), bool) else None, concept=options.get("concept") or None, tempo=options.get("tempo") or None, world=world(options, can), pack=options.get("pack"), series=options.get("series"))
    return prepared, photos


def request_text(options):
    """The director's instructions as one text, for a chat window or a coding assistant instead of a key."""
    options = {**options, "reference": None}
    context, request, images = _prepare(options, lambda text, part=0: None)[0]
    extra = f"\n\nThe {len(images)} photos are attached in this order: Photo 1 is the first." if images else ""
    return f"{director.system_for(context)}\n\n{request}{extra}"


def _facts(context, tell, cancelled):
    """For stories that live from facts: look them up, but only inside a budget the person has set."""
    if context.get("series"):
        return False
    genres = context["genres"] or (context["concept"] or {}).get("genre") or []
    if not any(g in stories.FACTUAL for g in genres) or float(settings()["budget"] or 0) < 2 * cloud.SEARCH_PRICE or not brains.key("gemini"):
        return False
    tell("Looking up the facts with Google Search", 0.03)
    subject = context["concept"]["plot"] if context["concept"] else context["idea"] or f"Surprising facts about an everyday object, for a short {' and '.join(genres)} film"
    try:
        context["found"] = cloud.look_up(f"Find 6 to 10 true, surprising and well-sourced facts for a short film. Prefer facts that most people do not know and that can be shown in a picture. Give exact numbers with their source. Say so when something is disputed or new.\n\nSubject: {subject[:1500]}", cancelled)
        return True
    except StudioError:
        return False  # the director then uses only what is well established and lists it for checking


def ideas(options, tell=lambda text, part=0: None, cancelled=lambda: False):
    """Several story ideas to choose from, best first."""
    (context, _, images), _ = _prepare({**options, "reference": None, "concept": None}, tell)
    _facts(context, tell, cancelled)
    return stories.concepts(context, lambda text: tell(text, 0.05), cancelled, images[:6])


def from_idea(options, tell, cancelled=lambda: False):
    """Plan a video and store it in a new folder. Returns the folder.

    options: idea, language, mix, seconds (0: the director decides), shape, photos (files), use, wish, reference (video file),
    voice, look, music, captions, letters, brand,
    genres (from stories.GENRES), concept (one of `ideas`), closing (true, false or nothing: only for business),
    tempo (calm, natural, brisk or nothing: the director decides), world (3d, pictures or nothing),
    pack (a trade from the folder packs), series (a name from my-series).
    With `answer` the plan comes from that text instead of a connected language model."""
    prepared, photos = _prepare(options, tell)
    searched = False if options.get("answer") else _facts(prepared[0], tell, cancelled)
    if options.get("answer"):
        plan, notes = director.accept(prepared, options["answer"], photos, lambda text: tell(text, 0.05), cancelled)
    else:
        plan, notes = director.direct(prepared, photos, lambda text: tell(text, 0.05), cancelled)
    plan.update(shape=options.get("shape") or "9:16", brand={k: v for k, v in (options.get("brand") or {}).items() if v})
    for name in ("voice", "look", "music", "captions", "letters"):
        if options.get(name) and options[name] != "auto":
            plan[name] = options[name]
    plan["idea"]["notes"] = notes
    folder = projects.import_plan(plan, "/")
    if searched:
        cloud.Budget(folder).take(cloud.SEARCH_PRICE)
    return folder


def change(folder, wish, only, tell, cancelled=lambda: False):
    """Change a video by an instruction. The plan before the change is kept as plan.before.json."""
    file = folder / "plan.json"
    plan = json.loads(file.read_text(encoding="utf-8"))
    fresh, notes = director.change(plan, wish, can_change=bool(abilities()["from_photos"]), only=only, tell=lambda text: tell(text, 0.05), cancelled=cancelled)
    fresh["idea"] = {**(plan.get("idea") or {}), "notes": notes}
    from . import plan as plans
    plans.check(fresh, folder)
    write_json(folder / "plan.before.json", plan)
    write_json(file, fresh)


def undo(folder):
    before = folder / "plan.before.json"
    if not before.is_file():
        raise StudioError("There is no earlier version of this video.")
    current = (folder / "plan.json").read_text(encoding="utf-8")
    write_json(folder / "plan.json", json.loads(before.read_text(encoding="utf-8")))
    write_json(before, json.loads(current))
