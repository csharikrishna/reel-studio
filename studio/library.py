"""Brings whole folders of downloaded 3D models into the studio, and finds things in it by words.

Every model gets its files in assets/3d/<name>/, a line about its licence in SOURCE.json there, and a small part file in
parts/library/. A model without a known licence is not taken: a video with it could cost its maker money."""
import json
import re
import shutil
import struct
import time
import urllib.parse
import zipfile
from pathlib import Path

from . import parts, stage
from .common import ROOT, RUNTIME, StudioError, write_json

MODELS = {".glb", ".gltf", ".obj", ".fbx", ".usd", ".usda", ".usdc"}
STORE, HOME = ROOT / "assets" / "3d", parts.HOME / "library"
LARGEST = 60_000_000            # bytes of one model with its pictures
UNPACKED = 3_000_000_000         # bytes of a whole .zip
FREE = re.compile(r"CC0|Creative Commons Zero|public domain", re.I)

# Heights in the studio, where a child is 2.7 and a cup 0.45. The first word that is part of a name counts.
TALL = (("building skyscraper tower hospital", 6.0), ("house hut home shop store temple church", 4.6), ("tree palm pine", 4.4), ("bus truck lorry tractor crane excavator van ambulance firetruck", 3.1), ("car taxi jeep suv sedan police", 1.9), ("bike motorcycle scooter bicycle cycle", 1.9),
        ("elephant giraffe", 3.0), ("horse cow bull buffalo camel deer zebra", 2.4), ("lion tiger bear pig goat sheep", 1.7), ("dog fox wolf monkey", 1.5), ("cat rabbit duck chicken hen bird fish frog turtle", 0.9),
        ("door wardrobe cupboard closet shelf bookcase fridge refrigerator", 3.4), ("lamp streetlight", 2.4), ("sofa couch bed bench", 1.5), ("chair stool armchair", 1.7), ("table desk counter", 1.15), ("oven stove washer washing sink toilet bath", 1.6),
        ("tv television monitor computer", 1.2), ("laptop keyboard", 0.8), ("plant bush cactus barrel drum bin", 1.3), ("sign board", 2.2), ("guitar umbrella", 1.7), ("rocket spaceship ship boat plane airplane helicopter train", 2.4),
        ("burger pizza cake bread sandwich donut icecream cookie samosa fruit apple banana orange mango vegetable carrot tomato egg food bowl plate pan pot bottle glass cup mug jar can", 0.6), ("phone book key coin watch ball camera hat shoe", 0.6))
FLOOR = re.compile(r"build|tower|house|shop|tree|palm|bus|truck|car|taxi|van|bike|scooter|elephant|horse|cow|sofa|couch|bed|bench|chair|table|desk|door|wardrobe|shelf|fridge|oven|sink|toilet|boat|ship|plane|train|crane|tractor|sign", re.I)


def words(text):
    """Plain words in their simplest form: cars and car are the same."""
    found = re.findall(r"[a-z]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", str(text)).lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found]


def _height(name):
    have = set(words(name))
    joined = "".join(words(name))
    for group, tall in TALL:
        for word in group.split():
            if word in have or len(word) > 3 and word in joined:
                return tall
    return 1.2


COLOURS = {"red", "blue", "green", "yellow", "white", "black", "purple", "orange", "pink", "brown", "grey", "gray"}
NOISE = {"vehicle", "decoration", "prop", "model", "mesh", "asset", "low", "poly", "lowpoly"}
HELPERS = re.compile(r"collision|collider|(^|[-_ ])lod[1-9]|particle", re.I)   # invisible helpers of games


def _called(path):
    """What a person would call it: vehicle-truck-red is a red truck."""
    found = words(path.stem)
    found = [w for w in found if w not in NOISE and len(w) > 1] or found or ["model"]
    return " ".join([w for w in found if w in COLOURS] + [w for w in found if w not in COLOURS]) if set(found) - COLOURS else " ".join(found)


def _name(path, taken):
    stem = path.stem if path.stem.lower() not in ("scene", "model", "source", "untitled", "mesh") else path.parent.name
    found = re.findall(r"[a-z]+|\d+", re.sub(r"([a-z])([A-Z])", r"\1 \2", stem).lower())
    name = "_".join([w for w in found if w not in NOISE] or found)[:22].strip("_") or "model"
    name = name if name[0].isalpha() else f"m_{name}"[:22]
    name = name if len(name) > 1 else f"{name}_model"
    base, number = name, 2
    while name in taken:
        name, number = f"{base[:20]}_{number}", number + 1
    return name


def _licence(path, top, given):
    """(licence, where that is written). Looks for a licence file next to the model and upwards."""
    if given:
        return given, "said by the person who imported it"
    folder = path.parent
    while True:
        for file in sorted(folder.iterdir()):
            if file.is_file() and re.search(r"licen[cs]e|readme|copying|credits", file.name, re.I) and file.suffix.lower() in ("", ".txt", ".md") and file.stat().st_size < 200_000:
                found = FREE.search(file.read_text(encoding="utf-8", errors="replace"))
                if found:
                    return "CC0", file.name
        if folder == top or folder == folder.parent:
            return None, None
        folder = folder.parent


def _head(path):
    """The description inside a .glb file. Some of them keep their pictures in files next to them."""
    with path.open("rb") as file:
        magic, _, _, length, kind = struct.unpack("<4sIII4s", file.read(20))
        if magic != b"glTF" or kind != b"JSON" or length > 40_000_000:
            return {}
        return json.loads(file.read(length))


def _files(path):
    """The model with everything it needs: {source: name inside the new folder}."""
    needed = {path: path.name}
    try:
        if path.suffix.lower() in (".gltf", ".glb"):
            data = json.loads(path.read_text(encoding="utf-8-sig")) if path.suffix.lower() == ".gltf" else _head(path)
            for item in [*data.get("buffers", []), *data.get("images", [])]:
                uri = urllib.parse.unquote(item.get("uri") or "")
                if uri and not uri.startswith("data:"):
                    needed[(path.parent / uri).resolve()] = uri
        elif path.suffix.lower() == ".obj":
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("mtllib "):
                    sheet = path.parent / line[7:].strip()
                    needed[sheet] = line[7:].strip()
                    for row in sheet.read_text(encoding="utf-8", errors="replace").splitlines() if sheet.is_file() else ():
                        if row.strip().lower().startswith("map_"):
                            picture = row.strip().split(None, 1)[1].split()[-1]
                            needed[path.parent / picture] = picture
        elif path.suffix.lower() == ".fbx":
            for picture in [*path.parent.glob("*.png"), *path.parent.glob("*.jpg")][:12]:
                needed[picture] = picture.name
    except (ValueError, OSError, IndexError, struct.error):
        return {path: path.name}
    inside = {}
    for source, name in needed.items():
        name = name.replace("\\", "/")
        if source.is_file() and not name.startswith("/") and ".." not in name.split("/") and ":" not in name:
            inside[source] = name
    return inside


def unpack(archive, folder):
    """Take models, their pictures and licence texts out of a .zip, and nothing else."""
    wanted = MODELS | {".bin", ".mtl", ".png", ".jpg", ".jpeg", ".tga", ".webp", ".txt", ".md", ""}
    try:
        with zipfile.ZipFile(archive) as box:
            inside = [i for i in box.infolist() if not i.is_dir() and Path(i.filename).suffix.lower() in wanted and "__MACOSX" not in i.filename]
            if sum(i.file_size for i in inside) > UNPACKED:
                raise StudioError("This archive is too large. Unpack it yourself and import the folder that you need.")
            for item in inside:
                target = (folder / item.filename.replace("\\", "/")).resolve()
                if folder.resolve() not in target.parents or ":" in item.filename:
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with box.open(item) as source, open(target, "wb") as out:
                    shutil.copyfileobj(source, out)
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as exc:
        raise StudioError(f"{archive.name} cannot be unpacked: {exc}") from exc


def told(result):
    """The result of an import in one sentence."""
    added, skipped = result["added"], result["skipped"]
    faces = sum(f["face"] for f in added.values())
    text = f"{len(added)} model{'' if len(added) == 1 else 's'} added, {faces} with a face, ready to play a part."
    unknown = sum("licence is unknown" in why for why in skipped.values())
    if unknown:
        text += f" {unknown} left out because no free licence was found next to them."
    elif skipped:
        name, why = next(iter(skipped.items()))
        text += f" {len(skipped)} left out, for example {name}: {why}."
    return text


def _doc_safe(text):
    """Keep user-supplied licence/title text safe inside generated Python docstrings and string literals."""
    return re.sub(r"[\r\n\t]+", " ", str(text)).replace("\\", "/").replace('"""', "'").replace('"', "'").strip()


PART = '''"""{title}: an imported 3D model. Licence: {licence}. See assets/3d/{name}/SOURCE.json."""
from blender.model import load_asset

KIND = "thing"
ABOUT = "{about}"
HEIGHT = {height}
{extra}

def build(colour, on):
    load_asset("{name}/{file}", height=HEIGHT, clay_look={clay}{turn}{widest})
'''


def bring(folder, tell=lambda text, part=0: None, cancelled=lambda: False, licence="", source="", faces=True, clay=True, turn=0, height=0.0, only="", limit=300):
    """Import every model in a folder. Returns {"added": {...}, "skipped": {...}}."""
    folder = folder.resolve()
    if not folder.exists():
        raise StudioError(f"{folder} was not found.")
    if folder.suffix.lower() == ".zip":
        opened = RUNTIME / "unpacked" / f"{time.time_ns()}"
        opened.mkdir(parents=True)
        try:
            tell("Unpacking", 0.02)
            unpack(folder, opened)
            return bring(opened, tell, cancelled, licence, source or folder.name, faces, clay, turn, height, only, limit)
        finally:
            shutil.rmtree(opened, ignore_errors=True)
    found = [folder] if folder.is_file() else sorted(p for p in folder.rglob("*") if p.suffix.lower() in MODELS and p.is_file())
    top = folder.parent if folder.is_file() else folder
    better = {}
    for path in found:  # the same model often comes in several formats: take the best one
        key = re.sub(r"[^a-z0-9]", "", path.stem.lower())
        rank = [".glb", ".gltf", ".usdc", ".usd", ".usda", ".fbx", ".obj"].index(path.suffix.lower())
        if path.stem.lower() in ("scene", "model"):
            key = path.parent.name.lower()
        if key not in better or rank < better[key][0]:
            better[key] = (rank, path)
    chosen = sorted(p for _, p in better.values())
    chosen = [p for p in chosen if not HELPERS.search(p.stem)] or chosen
    if only:
        wanted = set(words(only))
        chosen = [p for p in chosen if wanted & set(words(p.stem))]
    if not chosen:
        raise StudioError("There are no 3D models here. The studio reads .glb, .gltf, .fbx, .obj and .usd files.")
    good, _ = parts.load()
    taken = {*good, *stage.CORE["PEOPLE"], *stage.CORE["THINGS"], *stage.CORE["PLACES"], *stage.CORE["POSES"], *stage.CORE["MOVES"], *stage.LOOKS, *stage.SPOTS, "none"}
    known = {}
    for file in STORE.glob("*/SOURCE.json"):
        try:
            known[json.loads(file.read_text(encoding="utf-8"))["original"]] = file.parent.name
        except (OSError, ValueError, KeyError):
            continue
    jobs, skipped = [], {}
    for path in chosen[:limit]:
        needed = _files(path)
        size = sum(p.stat().st_size for p in needed)
        original = f"{path.name} {path.stat().st_size}"
        allowed, written = _licence(path, top, licence)
        if original in known:
            skipped[path.name] = f"already here as {known[original]}"
        elif size > LARGEST:
            skipped[path.name] = f"too large ({size / 1e6:.0f} MB)"
        elif not allowed:
            skipped[path.name] = "its licence is unknown. If you know it, add for example --licence CC0"
        else:
            name = _name(path, taken)
            taken.add(name)
            target = STORE / name
            for source_file, inside in needed.items():
                (target / inside).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source_file, target / inside)
            write_json(target / "SOURCE.json", {"original": original, "licence": allowed, "licence_from": written, "source": source, "imported": time.strftime("%Y-%m-%d")})
            jobs.append({"id": name, "file": f"{name}/{needed[path]}", "height": height or _height(path.stem), "widest": 4.2, "licence": allowed, "title": _called(path)})
    for path in chosen[limit:]:
        skipped[path.name] = f"only {limit} at once. Run it again for the rest"
    added = {}
    if jobs:
        tell(f"Measuring {len(jobs)} models", 0.1)
        measured = stage.measure(jobs, tell, cancelled)
        HOME.mkdir(parents=True, exist_ok=True)
        for job in jobs:
            result = measured.get(job["id"]) or {"failed_because": "Blender stopped"}
            if result.get("failed_because"):
                skipped[job["title"]] = f"Blender cannot use it: {result['failed_because']}"
                shutil.rmtree(STORE / job["id"], ignore_errors=True)
                continue
            wide, deep, tall = result["size"]
            face, extra = result["face"] if faces else None, []
            if face:
                extra += [f"FACE = {{'at': {face['at']}, 'out': {face['out']}, 'size': {face['size']}, 'fit': True}}", "ALIVE = True"]
                if tall < 1.3:
                    extra.append(f"PLAY_SIZE = {min(round(1.5 / tall, 1), 2.6)}")
            if FLOOR.search(job["title"].replace(" ", "")) or max(wide, deep) > 2.4:
                extra.append("FLOOR = True")
            elif tall <= 1.4:
                extra.append(f"HAND = {round(min(0.62 / max(tall, wide), 1.6), 2)}")
            article = "an" if job["title"][0] in "aeiou" else "a"
            named = job["title"] if job["title"].isascii() else job["id"].replace("_", " ")
            safe_title = _doc_safe(named)
            safe_licence = _doc_safe(job["licence"])
            (HOME / f"{job['id']}.py").write_text(PART.format(title=safe_title, licence=safe_licence, name=job["id"], about=f"{article} {safe_title}"[:150], height=round(tall, 3), extra="\n".join(extra) + ("\n" if extra else ""), file=job["file"].split("/", 1)[1],
                                                                   clay=clay, turn=f", turn_z={round(turn * 3.14159 / 180, 4)}" if turn else "", widest=""), encoding="utf-8")
            added[job["id"]] = {"face": bool(face), "height": round(tall, 2)}
        _, bad = parts.load()
        for name in list(added):
            if f"library/{name}.py" in bad:
                skipped[name] = bad[f"library/{name}.py"]
                added.pop(name)
                (HOME / f"{name}.py").unlink()
    stage.refresh()
    return {"added": added, "skipped": skipped}


# ------------------------------------------------------------------- finding

LIKE = ("car truck bus van vehicle jeep", "car taxi vehicle jeep sedan", "auto rickshaw tuktuk", "truck lorry tempo", "bike motorcycle scooter motorbike", "sofa couch settee", "home house", "shop store stall market", "hospital clinic doctor", "food meal snack", "dish plate thali", "computer laptop", "mobile phone smartphone",
        "fridge refrigerator", "kid child boy girl", "cup mug tea coffee chai", "tree plant", "street road", "temple mandir shrine", "school classroom", "cement concrete construction", "steel rod bar metal iron tmt", "bed cot mattress", "bag suitcase luggage", "money cash coin rupee", "sea beach ocean shore", "field farm village", "restaurant hotel cafe dhaba", "lamp light lantern")
_same = {}
for _group in LIKE:
    for _word in _group.split():
        _same.setdefault(_word, set()).update(_group.split())
PLAIN = {"a", "an", "the", "of", "with", "and", "in", "on", "for", "to", "is", "it", "its", "that", "small", "big", "old", "new", "model", "imported", "one", "red", "blue", "green", "yellow", "white", "black"}


def find(text, kinds=("thing", "person", "place", "pose", "move", "film"), most=8):
    """The things of the studio that fit some words, best first: [(points, name, kind, about)]."""
    stage.refresh()
    wanted = [w for w in words(text) if w not in PLAIN]
    good, _ = parts.load()
    everything = [(n, f["KIND"], f["ABOUT"]) for n, f in good.items()]
    everything += [(n, "thing", n) for n in stage.CORE["THINGS"]] + [(n, "person", a) for n, a in stage.CORE["PEOPLE"].items()] + [(n, "place", a) for n, a in stage.CORE["PLACES"].items()] + [(n, "pose", n) for n in stage.CORE["POSES"]] + [(n, "move", n) for n in stage.CORE["MOVES"]]
    out = []
    for name, kind, about in everything:
        if kind not in kinds:
            continue
        called, told = set(words(name)), set(words(about)) - PLAIN
        points = 0.0
        for w in wanted:
            near = _same.get(w, set())
            points += 3 if w in called else 1.8 if near & called else 1 if w in told else 0.5 if near & told else 0
        if points:
            points = points / max(len(wanted), 1) + 0.2 * len(set(words(text)) & COLOURS & (called | set(words(about))))   # a red truck before a green one
            out.append((round(points, 2), name, kind, about))
    return sorted(out, key=lambda o: (-o[0], o[1]))[:most]


def remember_wish(name, kind, about):
    """What a story wanted and nobody could make. The list is for an assistant to work off."""
    file = RUNTIME / "wishes.json"
    try:
        known = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        known = {}
    known[name] = {"kind": kind, "about": about, "day": time.strftime("%Y-%m-%d")}
    write_json(file, known)
