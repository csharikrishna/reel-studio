"""The commands `parts` and `check-plan`: for people and assistants who build new things for the 3D studio."""
import json

import cv2
import numpy as np

from . import builder, drama, enlarge, library, parts, plan as plans, stage, stage_guide
from .common import PROJECTS, ROOT, RUNTIME, SHAPES, StudioError

LOOKS = RUNTIME / "looks"


def _sheet(pictures, labels, target):
    """Small pictures next to each other, with a line of text under each."""
    if not pictures:
        return None
    columns, tiles = min(len(pictures), 5), []
    for file, label in zip(pictures, labels):
        image = enlarge.read(file)
        image = cv2.resize(image, (270, round(270 * image.shape[0] / image.shape[1])), interpolation=cv2.INTER_AREA)
        image = cv2.copyMakeBorder(image, 4, 30, 4, 4, cv2.BORDER_CONSTANT, value=(250, 250, 250))
        cv2.putText(image, label.translate({0x201c: 34, 0x201d: 34, 0x2019: 39, 0x2026: 46}).encode("ascii", "replace").decode()[:34], (8, image.shape[0] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (30, 30, 30), 1, cv2.LINE_AA)
        tiles.append(image)
    while len(tiles) % columns:
        tiles.append(np.full_like(tiles[0], 250))
    sheet = np.vstack([np.hstack(tiles[k:k + columns]) for k in range(0, len(tiles), columns)])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(cv2.imencode(".jpg", sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes())
    return target


def _views(name, facts):
    """Forms that show a part from its important sides: {label: form or (form, moment)}."""
    def one(**k):
        return stage.form({"place": "plain", "time": "day", "shot": "full", **k}, {})[0]
    kind = facts["KIND"]
    if kind == "thing":
        views = {"front": one(shot="wide", things=[{"what": name}]), "side": one(shot="wide", angle="right", things=[{"what": name}]), "next to a girl": one(shot="wide", people=[{"who": "girl"}], things=[{"what": name, "at": "right"}])}
        if facts.get("ALIVE"):
            views.update({"happy": one(people=[{"who": name, "face": "happy"}]), "angry, close": one(shot="close", people=[{"who": name, "face": "angry"}]), "on": one(people=[{"who": name, "face": "surprised", "on": True}])})
        if facts.get("HAND"):
            views["held"] = one(people=[{"who": "girl", "pose": "hold", "holds": name}])
        return views
    if kind == "person":
        return {"front": one(people=[{"who": name, "face": "happy"}]), "side": one(angle="right", people=[{"who": name}]), "close": one(shot="close", people=[{"who": name, "face": "thinking"}]), "sitting": one(people=[{"who": name, "pose": "sit"}]), "on a chair": one(people=[{"who": name, "pose": "chair"}])}
    if kind == "place":
        return {t: one(place=name, time=t, shot="wide", people=[{"who": "girl"}]) for t in stage.TIMES}
    if kind == "pose":
        return {k: one(people=[{"who": k, "pose": name}]) for k in ("girl", "man", "grandma")}
    if kind == "move":
        return {k: one(people=[{"who": k, "does": name}]) for k in ("girl", "clock")}
    form = one(film=name)
    return {f"{int(m * 100)} %": (form, m) for m in (0.05, 0.25, 0.45, 0.65, 0.85, 1.0)}


def parts_command(options, tell):
    if options.new:
        if not options.name:
            raise StudioError("Give it a name, for example: parts samosa --new thing")
        path = parts.new(options.new, options.name)
        print(f"Written: {path}\nChange it, then run: parts {options.name} --check")
        return 0
    good, bad = parts.load()
    if options.name and options.name not in good and not any(n.rsplit("/", 1)[-1] == f"{options.name}.py" for n in bad):
        raise StudioError(f"parts/{options.name}.py does not exist. New ones begin with: parts {options.name} --new thing")
    wanted = {n: f for n, f in good.items() if options.name in (None, n)}
    faults = {n: w for n, w in bad.items() if options.name in (None, n.rsplit("/", 1)[-1][:-3])}
    if not options.check and not options.look:
        for kind in parts.NEEDS:
            for name, facts in wanted.items():
                if facts["KIND"] == kind:
                    print(f"{kind:7} {name:18} {facts['ABOUT']}")
        for name, fault in faults.items():
            print(f"FAULTY  {name}: {fault}")
        return 1 if faults else 0
    result = stage.dry_run([{"id": n, "name": n, "kind": f["KIND"], "facts": {k: v for k, v in f.items() if k != "FILE"}} for n, f in wanted.items()], LOOKS, tell) if wanted else {}
    for name, fault in faults.items():
        print(f"FAULTY  {name}: {fault}")
    for name, wrong in result.items():
        print(f"{'FAULTY ' if wrong else 'OK     '} {name}" + "".join(f"\n        {w}" for w in wrong))
    if options.look:
        for name in [n for n, w in result.items() if options.name or not w]:
            views = _views(name, good[name])
            pictures, failed = stage.stills(dict(enumerate(views.values(), 1)), {}, SHAPES["9:16"], LOOKS, tell)
            sheet = _sheet([pictures[n] for n in sorted(pictures)], [list(views)[n - 1] for n in sorted(pictures)], LOOKS / f"{name}.jpg")
            print(f"Pictures: {sheet}" if sheet else f"No pictures of {name}: {next(iter(failed.values()), '')}")
    return 1 if faults or any(result.values()) else 0


def import_command(options, tell):
    result = library.bring(options.folder, tell, licence=options.licence.strip(), source=options.source.strip(), faces=not options.no_faces, clay=not options.original_colours, turn=options.turn, height=options.height, only=options.only)
    for name, facts in result["added"].items():
        print(f"ADDED   {name:24} height {facts['height']}{', can have a face and tell a story' if facts['face'] else ''}")
    for name, why in result["skipped"].items():
        print(f"SKIPPED {name}: {why}")
    print(f"{len(result['added'])} models added, {len(result['skipped'])} left out." + (" Look at one with: parts NAME --look" if result["added"] else ""))
    return 0 if result["added"] or all(w.startswith("already") for w in result["skipped"].values()) else 1


def build_command(options, tell):
    from . import brains
    name = builder.name_of(options.name)
    if not name:
        raise StudioError("Give it a short English name, for example samosa_cart.")
    if options.request:
        print(builder.request(name, options.about or name.replace("_", " "), options.kind, options.height))
        return 0
    if options.recipe:
        try:
            answer = brains.parse(options.recipe.read_text(encoding="utf-8-sig"), "The recipe")
        except OSError as exc:
            raise StudioError(f"{options.recipe} cannot be read.") from exc
        faults = builder.make(name, options.kind, answer, tell)
        for fault in faults:
            print(f"FAULTY  {fault}")
        if faults:
            return 1
    else:
        builder.build(name, options.about or name.replace("_", " "), options.kind, options.height, tell)
    print(f"Built: parts/built/{name}.py. Look at it with: parts {name} --look")
    return 0


def series_command(options, tell):
    from . import series
    if options.video:
        if not options.name:
            raise StudioError("Give the series a name: series raju-and-the-fridge --from FOLDER")
        path = options.video.resolve()
        for file in (path, path / "plan.json", PROJECTS / options.video / "plan.json"):
            if file.is_file():
                break
        else:
            raise StudioError(f"There is no video in {options.video}.")
        file = series.start(options.name, json.loads(file.read_text(encoding="utf-8")), options.about)
        print(f"Started: {file}\nWrite in \"is\" how each character is. The next episode: create \"what happens\" --series {file.stem}")
        return 0
    if options.name:
        print(series.brief(options.name))
        return 0
    known = series.names()
    for name, title in known.items():
        print(f"{name:28} {title}, {len(series.load(name).get('episodes') or [])} episodes")
    if not known:
        print("No series yet. Start one with the characters of a finished 3D video: series NAME --from FOLDER")
    return 0


def packs_command(options, tell):
    from . import packs
    for name, pack in packs.load().items():
        print(f"{name:14} {pack['name']}: {pack.get('for', '')}\n" + "".join(f"               ask first: {q}\n" for q in pack.get("ask", [])))
    for fault in packs.faults():
        print(f"FAULTY  {fault}")
    return 1 if packs.faults() else 0


def find_command(options, tell):
    found = library.find(" ".join(options.words), most=20)
    for points, name, kind, about in found:
        print(f"{points:4}  {kind:7} {name:22} {about}")
    if not found:
        print("Nothing fits. Import models with: import FOLDER, or write a part with: parts NAME --new thing")
    return 0 if found else 1


def _copied(path, plan):
    """Whether a new story is really one of the examples with another name."""
    def lines(scenes):
        return {"".join(c for c in str(s.get("say") or "").lower() if c.isalnum()) for s in scenes} - {""}
    mine, home = lines(plan["scenes"]), ROOT / "examples"
    if path.parent == home.resolve() or not mine:
        return ""
    for file in sorted(home.glob("*.json")):
        same = mine & lines(json.loads(file.read_text(encoding="utf-8")).get("scenes") or [])
        if len(same) >= max(len(mine) * 0.25, 2):
            return f"{len(same)} of {len(mine)} lines are copied from examples/{file.name}. Write a new story."
    return ""


def plan_command(options, tell):
    path = options.plan.resolve()
    path = path / "plan.json" if path.is_dir() else path
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise StudioError(f"{path} was not found.") from exc
    except ValueError as exc:
        raise StudioError(f"{path.name} is not valid JSON: {exc}") from exc
    missing = builder.wishes(raw)
    for name, wish in missing.items():
        near = [n for _, n, _, _ in library.find(f"{name} {wish['about']}", (wish["kind"],), 3)]
        print(f"MISSING {name}: {wish['about']}. " + (f"The studio has: {', '.join(near)}. " if near else "") + f"To build it: build {name} \"{wish['about']}\" --kind {wish['kind']} --request")
    if missing:
        return 1
    plan = plans.check(raw, path.parent)
    staged = {n: s["stage"] for n, s in enumerate(plan["scenes"], 1) if s["stage"]}
    if not staged:
        raise StudioError("This plan has no 3D scenes.")
    advice = stage_guide.faults(raw)
    genres = (raw.get("idea") or {}).get("genre") if isinstance(raw.get("idea"), dict) else None
    weak = drama.findings(raw, business="business" in (genres or []))
    twin = _copied(path, plan)
    boxes = {}
    result = stage.dry_run([{"id": f"scene {n}", "form": form, "cast": plan["players"]} for n, form in staged.items()], LOOKS, tell, size=SHAPES[plan["shape"]], boxes_out=boxes)
    for n, form in staged.items():
        advice += stage.framing_issues(form, f"Scene {n}")
        if options.look and f"scene {n}" in boxes:
            b = boxes[f"scene {n}"]
            top_safe = 0.22 if n == 1 and form.get("shot") == "close" else 0.0
            advice += [f"Scene {n}: {msg}" for msg in stage.check_visibility(b.get("actors"), b.get("held"), top_safe=top_safe)]
    for name, wrong in result.items():
        for line in wrong:
            print(f"FAULTY  {name}: {line}")
    if twin:
        print(f"FAULTY  the story: {twin}")
    for line in advice:
        print(f"ADVICE  {line}")
    for line in weak:
        print(f"STORY   {line}")
    if weak:
        if len(weak) > 2:
            print(f"The story has {len(weak)} weak points. The pictures cannot save it: repair the plot first. STORY-GUIDE.md shows how.")
        else:
            print("The story is close. Repair this, or leave it if the story breaks the rule on purpose.")
    if not any(result.values()):
        print(f"OK      {len(staged)} scenes can be built, and every face is in the picture.")
    if options.look:
        pictures, failed = stage.stills(staged, plan["players"], SHAPES[plan["shape"]], LOOKS, tell)
        name = path.parent.name if path.name == "plan.json" else path.stem
        sheet = _sheet([pictures[n] for n in sorted(pictures)], [f"{n}. {plan['scenes'][n - 1]['say']}" for n in sorted(pictures)], LOOKS / f"{name}.jpg")
        print(f"Pictures: {sheet}" if sheet else f"No pictures: {next(iter(failed.values()), '')}")
    return 1 if twin or any(result.values()) else 0
