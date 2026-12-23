"""Video folders: creating, listing and the sample."""
import json
import re
import shutil
import time

from . import plan as plans
from .common import PROJECTS, ROOT, StudioError, write_json

SAMPLE = ROOT / "sample"


def new_folder(title):
    name = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-") or "video"
    stamp = time.strftime("%Y%m%d-%H%M%S")
    folder = PROJECTS / f"{stamp}-{name}"
    number = 2
    while folder.exists():
        folder = PROJECTS / f"{stamp}-{name}-{number}"
        number += 1
    folder.mkdir(parents=True)
    return folder


def find(name):
    folder = (PROJECTS / name).resolve()
    if folder.parent != PROJECTS.resolve() or not folder.is_dir():
        raise StudioError("That video no longer exists.")
    return folder


def import_plan(raw, base):
    """Copy a plan and the files it uses into a new video folder, so the folder is complete."""
    checked = plans.check(raw, base)
    folder = new_folder(checked["title"])
    media = folder / "media"
    media.mkdir()
    copied = {}

    def keep(source):
        if source not in copied:
            target = media / f"{len(copied) + 1:02d}-{re.sub(r'[^A-Za-z0-9._-]+', '-', source.name)[-40:]}"
            shutil.copyfile(source, target)
            copied[source] = f"media/{target.name}"
        return copied[source]

    raw = json.loads(json.dumps(raw))
    for scene, entry in zip(raw["scenes"], checked["scenes"]):
        for name in ("media", "recording"):
            if entry[name]:
                scene[name] = keep(entry[name])
        if entry["references"]:
            scene["references"] = [keep(r) for r in entry["references"]]
    if checked["brand"]["logo"]:
        raw["brand"]["logo"] = keep(checked["brand"]["logo"])
    if not isinstance(checked["music"], str):
        raw["music"] = keep(checked["music"])
    write_json(folder / "plan.json", raw)
    return folder


def sample(stage=False):
    return import_plan(json.loads((SAMPLE / ("clock.json" if stage else "plan.json")).read_text(encoding="utf-8")), SAMPLE)


def listing():
    videos = []
    for folder in sorted(PROJECTS.glob("*/plan.json"), reverse=True) if PROJECTS.is_dir() else []:
        folder = folder.parent
        try:
            title = json.loads((folder / "plan.json").read_text(encoding="utf-8")).get("title") or folder.name
            result = json.loads((folder / "result.json").read_text(encoding="utf-8")) if (folder / "result.json").is_file() else None
        except (ValueError, OSError, AttributeError):
            continue
        ready = (folder / "video.mp4").is_file()
        videos.append({"id": folder.name, "title": title, "ready": ready, "version": int((folder / "video.mp4").stat().st_mtime) if ready else 0,
                       "story": int((folder / "story.json").stat().st_mtime) if (folder / "story.json").is_file() else 0, "result": result})
    return videos
