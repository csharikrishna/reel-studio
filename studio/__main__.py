"""Command line. The app and coding assistants use the same functions."""
import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .common import PROJECTS, RUNTIME, Cancelled, StudioError, save_settings, settings, settings_override, write_json

QUALITY_FLAG_MAP = {"draft": "draft", "auto": "auto", "final": "best"}


def _preview(plan_path, tell):
    """Validate plan, run fast Blender pre-flight, and write runtime/looks/<name>.jpg without rendering MP4."""
    from . import workshop
    return workshop.plan_command(argparse.Namespace(plan=plan_path, look=True), tell)


def printer():
    last = [None]

    def tell(text, part=0.0):
        line = f"[{part * 100:3.0f}%] {text}"
        if text != last[0]:
            last[0] = text
            print(line, flush=True)
    return tell


def make(folder, share=False, quality=None):
    from . import pipeline, render
    if quality:
        with settings_override(stage_quality=QUALITY_FLAG_MAP[quality]):
            result = pipeline.make(folder, printer())
    else:
        result = pipeline.make(folder, printer())
    if share and not result["problems"]:
        small = render.share(folder)
        result["share"] = str(small)
    write_json(folder / "result.json", result)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 1 if result["problems"] else 0


def _folder(path):
    for folder in (path.resolve(), PROJECTS / path):
        if (folder / "plan.json").is_file():
            return folder
    raise StudioError(f"There is no video in {path}.")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="studio", description="Reel Studio: an idea, photos or both in, a finished video out.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command")
    start = commands.add_parser("start", help="open the app (the default)")
    start.add_argument("--port", type=int, default=7788)
    start.add_argument("--no-browser", action="store_true")
    setup = commands.add_parser("setup", help="download what is needed, about 580 MB")
    setup.add_argument("--ai", action="store_true", help="also install the AI video engine (about 60 GB, needs an NVIDIA card)")
    setup.add_argument("--light", action="store_true", help="also install the light AI engine for small graphics cards: pictures (about 5.5 GB)")
    setup.add_argument("--clips", action="store_true", help="with --light: also its models for short moving clips (about 8 GB more)")
    setup.add_argument("--3d", dest="stage", action="store_true", help="also install the 3D studio (Blender, about 330 MB)")
    commands.add_parser("check", help="what is installed and what this computer can do, as JSON")
    sampler = commands.add_parser("sample", help="make the sample video")
    sampler.add_argument("--3d", dest="stage", action="store_true", help="the 3D sample, a clock that lost its job (needs Blender, which is downloaded if missing)")
    maker = commands.add_parser("make", help="make a video from a plan file, or again from a video folder")
    maker.add_argument("plan", type=Path)
    maker.add_argument("--preview", action="store_true", help="validate plan, run pre-flight, and write runtime/looks/NAME.jpg without rendering MP4")
    maker.add_argument("--quality", choices=("draft", "auto", "final"), help="override stage_quality for this run only (never changes settings.json)")
    maker.add_argument("--share", action="store_true", help="also write compact PROJECT-small.mp4 after mastering")
    sharer = commands.add_parser("share", help="write a compact PROJECT-small.mp4 (540 wide, crf 28, aac 96k) for sending")
    sharer.add_argument("project", type=Path)
    creator = commands.add_parser("create", help="make a video from an idea in plain words, with or without photos")
    creator.add_argument("idea", nargs="?", default="", help="what the video is about, with the facts it may use")
    creator.add_argument("--idea-file", type=Path, help="read the idea from a text file, best for long texts and other scripts")
    creator.add_argument("--language", choices=("en", "te", "hi", "ta"), default="en", help="with --series, the language of the series counts")
    creator.add_argument("--pack", default="", help="a trade with its own people, objects, places and rules: hospital, construction, restaurant, school, furniture")
    creator.add_argument("--series", default="", help="the next episode of a series from my-series")
    creator.add_argument("--seconds", type=int, default=0, help="length, 12 to 90; without it the director decides")
    creator.add_argument("--genre", default="", help="one to three of: emotional, funny, dark, mystery, science, tech, ai, business. For example dark,science")
    creator.add_argument("--tempo", choices=("calm", "natural", "brisk"), help="how it is told; without it the director decides")
    creator.add_argument("--world", choices=("auto", "3d", "pictures"), default="auto", help="3d: clay figures from the 3D studio, works on every computer. pictures: created or real pictures")
    creator.add_argument("--closing", choices=("auto", "yes", "no"), default="auto", help="a card with the brand at the end; auto: only for business")
    creator.add_argument("--ideas", action="store_true", help="only print story ideas to choose from")
    creator.add_argument("--story", type=int, help="use this idea number from the last --ideas")
    creator.add_argument("--mix", choices=("everyday", "english", "pure"), default="everyday", help="Telugu, Hindi and Tamil as people talk (with everyday English words), with more English, or pure")
    creator.add_argument("--captions", choices=("auto", "pop", "box", "clean", "none"), default="auto")
    creator.add_argument("--letters", choices=("spoken", "roman"), default="spoken", help="captions in the native script, or everything in English letters")
    creator.add_argument("--shape", choices=("9:16", "4:5", "1:1", "16:9"), default="9:16")
    creator.add_argument("--photos", type=Path, nargs="*", default=[], help="real photos of the product, place or people")
    creator.add_argument("--use", choices=("auto", "as_is", "new_scenes"), default="auto", help="show photos as they are, or create new scenes around their subject")
    creator.add_argument("--reference", type=Path, help="a video whose style and pace should be followed")
    creator.add_argument("--wish", default="", help="wishes for style, mood or story")
    creator.add_argument("--voice", default="auto", help="auto, auto-male or a name from the list of voices")
    creator.add_argument("--name", default="", help="business name")
    creator.add_argument("--tagline", default="")
    creator.add_argument("--contact", default="", help="phone or website for the closing card")
    creator.add_argument("--logo", type=Path)
    creator.add_argument("--request", action="store_true", help="only print the director's instructions, for an assistant or chat window to answer")
    creator.add_argument("--answer", type=Path, help="a file with the answer to --request; no key is needed then")
    creator.add_argument("--pictures-only", action="store_true", help="stop after the pictures, to look at them first")
    creator.add_argument("--preview", action="store_true", help="validate plan, run pre-flight, and write runtime/looks/NAME.jpg without rendering MP4")
    creator.add_argument("--quality", choices=("draft", "auto", "final"), help="override stage_quality for this run only (never changes settings.json)")
    creator.add_argument("--share", action="store_true", help="also write compact PROJECT-small.mp4 after mastering")
    partser = commands.add_parser("parts", help="the 3D characters, objects, places, poses, movements and films in the folder parts")
    partser.add_argument("name", nargs="?", help="only this one")
    partser.add_argument("--new", metavar="KIND", help="write a small working file to start from: thing, person, place, pose, move or film")
    partser.add_argument("--check", action="store_true", help="build it in Blender without rendering and measure it, a few seconds each")
    partser.add_argument("--look", action="store_true", help="also take small pictures of it: runtime/looks/NAME.jpg")
    bringer = commands.add_parser("import", help="bring a folder of downloaded 3D models into the studio, each with a face where one fits")
    bringer.add_argument("folder", type=Path, help="a folder (with subfolders) or one .glb, .gltf, .fbx, .obj or .usd file")
    bringer.add_argument("--licence", default="", help="the licence of these models, when no licence file lies next to them, for example CC0")
    bringer.add_argument("--source", default="", help="where they come from, for example the web page; it is kept with the models")
    bringer.add_argument("--only", default="", help="only models with one of these words in their name")
    bringer.add_argument("--no-faces", action="store_true", help="do not look for a place for eyes and a mouth")
    bringer.add_argument("--original-colours", action="store_true", help="keep the shiny look of the model instead of clay")
    bringer.add_argument("--turn", type=float, default=0, help="degrees to turn them, when they do not look at the viewer: 90, 180 or 270")
    bringer.add_argument("--height", type=float, default=0, help="height for all of them; a child is 2.7 high. Without it the studio guesses from the name")
    builder = commands.add_parser("build", help="build a new object or place for the 3D studio from a recipe of simple shapes")
    builder.add_argument("name", help="a short English name, for example samosa_cart")
    builder.add_argument("about", nargs="?", default="", help="what it is and how one recognises it")
    builder.add_argument("--kind", choices=("thing", "place"), default="thing")
    builder.add_argument("--height", type=float, help="a child is 2.7 high")
    builder.add_argument("--request", action="store_true", help="only print the instructions, for an assistant to answer")
    builder.add_argument("--recipe", type=Path, help="a file with the answer to --request; no key is needed then")
    rower = commands.add_parser("series", help="regular characters that remember what happened: list, look at one, or start one")
    rower.add_argument("name", nargs="?")
    rower.add_argument("--from", dest="video", type=Path, help="start it with the characters and rooms of this video folder or plan file")
    rower.add_argument("--about", default="", help="what the series is about, in one or two sentences")
    commands.add_parser("packs", help="the trades that have their own people, objects, places and rules")
    finder = commands.add_parser("find", help="search everything the 3D studio has, for example: find small car")
    finder.add_argument("words", nargs="+")
    looker = commands.add_parser("check-plan", help="check a 3D plan without rendering: words, rules, and whether every face is in the picture")
    looker.add_argument("plan", type=Path)
    looker.add_argument("--look", action="store_true", help="also take a small picture of every scene: runtime/looks/PLAN.jpg")
    learner = commands.add_parser("learn", help="save views, rating and drop-off second for a video in learning.json")
    learner.add_argument("video", nargs="?", default="", help="video folder name or id")
    learner.add_argument("--title", default="")
    learner.add_argument("--language", default="en")
    learner.add_argument("--genre", default="", help="comma-separated genres")
    learner.add_argument("--views", type=int)
    learner.add_argument("--rating", type=int, help="1 to 5")
    learner.add_argument("--drop-second", type=float, dest="drop_second", help="second at which viewers left")
    learner.add_argument("--retention", type=float, help="0.0 to 1.0")
    learner.add_argument("--notes", default="")
    learner.add_argument("--summary", action="store_true", help="print saved results summary")
    changer = commands.add_parser("change", help="change a finished video in plain words")
    changer.add_argument("folder", type=Path)
    changer.add_argument("wish", help="for example: make the first line funnier")
    changer.add_argument("--scene", type=int, help="change only this scene")
    changer.add_argument("--pictures-only", action="store_true")
    voices = commands.add_parser("voices", help="list the voices that can be used now")
    voices.add_argument("language", nargs="?", choices=("en", "te", "hi", "ta"))
    commands.add_parser("test-ai", help="make two real AI clips on this computer and measure the time")
    commands.add_parser("test-services", help="one small free request to every connected service")
    tester = commands.add_parser("test-key", help="check a saved key")
    tester.add_argument("service", choices=("gemini", "nvidia", "sarvam"))
    setter = commands.add_parser("set", help="change a setting, for example: set ai_model ti2v_2_2")
    setter.add_argument("name")
    setter.add_argument("value")
    options = parser.parse_args(sys.argv[1:] or ["start"])

    from . import install
    if options.command in (None, "start"):
        from .server import serve
        return serve(getattr(options, "port", 7788), not getattr(options, "no_browser", False))
    if options.command == "check":
        print(install.write_agent_facts())
        return 0
    if options.command == "share":
        from . import render
        target = options.project
        if not target.exists() and (PROJECTS / target).exists():
            target = PROJECTS / target
        out = render.share(target)
        size_mb = round(out.stat().st_size / 1e6, 2)
        print(f"Saved: {out} ({size_mb} MB)")
        return 0
    if options.command == "learn":
        from . import learning
        if options.summary or not options.video:
            text = learning.brief()
            print(text or "No learning.json entries saved yet.")
            return 0
        genres = [g.strip() for g in options.genre.split(",") if g.strip()] if options.genre else ()
        entry = learning.record(
            options.video,
            title=options.title,
            language=options.language,
            genre=genres,
            views=options.views,
            drop_second=options.drop_second,
            retention=options.retention,
            rating=options.rating,
            notes=options.notes,
        )
        print(json.dumps(entry, indent=2, ensure_ascii=False))
        return 0
    if options.command == "voices":
        from .voice import catalog
        for language in [options.language] if options.language else ("en", "te", "hi", "ta"):
            for key, label, _, maker in catalog(language):
                print(f"{language}  {key:22} {label} ({maker})")
        return 0
    if options.command == "test-ai":
        from . import ai, little
        print(json.dumps((ai if ai.installed() or not little.installed() else little).try_out(printer()), indent=2, ensure_ascii=False))
        return 0
    if options.command == "test-services":
        from . import selftest
        results = selftest.run(printer())
        for r in results:
            print(f"{'OK     ' if r['ok'] else 'SKIPPED' if r['ok'] is None else 'FAILED '} {r['name']}: {r['text']}" + (f" ({r['seconds']} s)" if r["ok"] else ""))
        if any(r["ok"] is False for r in results):
            print("What the services answered is in runtime/services.log. It contains no keys.")
        return 0
    if options.command == "test-key":
        from . import brains
        if not brains.key(options.service):
            raise StudioError(f"No key is saved for {options.service}. Add it in the app's Settings, or run: set {options.service}_key YOUR_KEY")
        print(brains.test(options.service, brains.key(options.service)))
        return 0
    if options.command == "set":
        known = settings()
        if options.name not in known or options.name == "brand":
            raise StudioError(f"Unknown setting. Settings: {', '.join(k for k in known if k != 'brand')}.")
        value = options.value
        if options.name == "ai_steps":
            value = int(value) if value.isdigit() else None
        elif options.name == "budget":
            try:
                value = min(max(float(value), 0.0), 50.0)
            except ValueError as exc:
                raise StudioError("The budget is a number of US dollars for one video, for example 1.5. 0 means no paid work.") from exc
        elif options.name == "ai_goal" and value not in ("best", "balanced", "fast"):
            raise StudioError("ai_goal is best, balanced or fast.")
        elif options.name in ("review", "accept_h3", "scene_sounds", "ai_upscale", "enlarge", "build_parts", "silent_test"):
            value = value.lower() in ("1", "yes", "true", "on")
        save_settings(**{options.name: value})
        print(f"{options.name} = {'saved' if options.name.endswith('_key') else value}")
        return 0
    if options.command == "create":
        for file in [*options.photos, options.reference, options.logo, options.answer, options.idea_file]:
            if file and not file.is_file():
                raise StudioError(f"{file} was not found.")
        brand = {"name": options.name, "tagline": options.tagline, "contact": options.contact, **({"logo": str(options.logo.resolve())} if options.logo else {})}
        wanted = {**{k: getattr(options, k) for k in ("idea", "language", "seconds", "shape", "use", "wish", "voice", "mix", "captions", "letters", "tempo", "world", "pack", "series")}, "genres": options.genre, "closing": {"yes": True, "no": False}.get(options.closing), "photos": [p.resolve() for p in options.photos],
                  "reference": options.reference, "brand": brand, "answer": options.answer.read_text(encoding="utf-8-sig") if options.answer else None}
        if options.idea_file:
            wanted["idea"] = options.idea_file.read_text(encoding="utf-8-sig")
        memory = RUNTIME / "ideas.json"
        if options.ideas:
            from . import create
            found = create.ideas(wanted, printer())
            RUNTIME.mkdir(exist_ok=True)
            write_json(memory, found)
            for number, item in enumerate(found, 1):
                print(f"\n{number}. {item['title']} ({' + '.join(item['genre'])})\n   \"{item['hook']}\"\n   {item['plot']}")
            print("\nTo make one: the same command with --story NUMBER instead of --ideas")
            return 0
        if options.story:
            try:
                wanted["concept"] = json.loads(memory.read_text(encoding="utf-8"))[options.story - 1]
            except (OSError, ValueError, IndexError) as exc:
                raise StudioError("There is no story with this number. Run the command with --ideas first.") from exc
        if options.request:
            from . import create
            print(create.request_text(wanted))
            return 0
    if options.command == "create" and options.preview:
        from . import create
        folder = create.from_idea(wanted, printer())
        print(f"Plan: {folder / 'plan.json'}", flush=True)
        return _preview(folder / "plan.json", printer())
    if options.command == "make" and options.preview:
        return _preview(options.plan.resolve(), printer())
    if options.command in ("parts", "check-plan", "import", "find", "build", "series", "packs"):
        from . import workshop
        return {"parts": workshop.parts_command, "check-plan": workshop.plan_command, "import": workshop.import_command, "find": workshop.find_command, "build": workshop.build_command, "series": workshop.series_command, "packs": workshop.packs_command}[options.command](options, printer())
    install.base(printer())
    if options.command == "setup":
        if options.stage:
            from . import stage
            stage.install(printer())
        if options.light or options.clips:
            from . import little
            little.install(printer(), clips=options.clips)
        if options.ai:
            install.ai_engine(printer())
        return 0
    from . import projects
    if options.command == "sample":
        return make(projects.sample(options.stage))
    if options.command in ("create", "change"):
        from . import create, pipeline
        if options.command == "create":
            folder = create.from_idea(wanted, printer())
        else:
            folder = _folder(options.folder)
            create.change(folder, options.wish, options.scene, printer())
        print(f"Plan: {folder / 'plan.json'}", flush=True)
        if options.pictures_only:
            print(json.dumps(pipeline.storyboard(folder, printer()), indent=2, ensure_ascii=False))
            print(f"Pictures: {folder / 'pictures'}\nTo finish the video: make \"{folder}\"")
            return 0
        return make(folder, share=getattr(options, "share", False), quality=getattr(options, "quality", None))
    path = options.plan.resolve()
    if path.is_dir():
        return make(path, share=options.share, quality=options.quality)
    if path.name == "plan.json" and path.parent.parent == PROJECTS.resolve():
        return make(path.parent, share=options.share, quality=options.quality)
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise StudioError(f"{path} was not found.") from exc
    except ValueError as exc:
        raise StudioError(f"{path.name} is not valid JSON: {exc}") from exc
    return make(projects.import_plan(raw, path.parent), share=options.share, quality=options.quality)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except StudioError as exc:
        print(f"\nSTOPPED: {exc}", file=sys.stderr)
        sys.exit(1)
    except (KeyboardInterrupt, Cancelled):
        sys.exit(130)
