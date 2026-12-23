"""Creates the picture of every scene that asks for one.

Three ways lead to a picture: a real photo as it is, a new picture from words, or a new picture
around the real subject of one or more photos. Several makers can do the work; when one cannot,
the next one is tried, and the video is finished in every case."""
import shutil
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

from . import ai, brains, cloud, director, enlarge, little, motion
from .common import Cancelled, StudioError, fingerprint, settings
from .net import ServiceError

NAMES = {"gemini": "Gemini", "local": "this computer", "nvidia": "NVIDIA", "light": "this computer"}
FRAME = {"9:16": "Vertical 9:16 frame", "4:5": "Vertical 4:5 frame", "1:1": "Square frame", "16:9": "Wide 16:9 frame"}


def makers(budget_left, references=False):
    """Who can create pictures now, best first."""
    can = {"gemini": bool(brains.key("gemini")) and budget_left >= cloud.PICTURE_PRICE, "local": ai.installed(), "nvidia": bool(brains.key("nvidia")) and not references, "light": little.installed()}  # after "local": it takes over when the big engine cannot
    order = [name for name in ("gemini", "local", "nvidia", "light") if can[name]]
    first = settings()["pictures"]
    if first == "local" and not can["local"]:
        first = "light"
    if first == "stock":
        return [name for name in order if name != "gemini"] if references else []
    return sorted(order, key=lambda name: name != first)


def prompt(scene, plan):
    """The full description for the image model."""
    tail = f"{plan['style']} {FRAME[plan['shape']]}, main subject in the middle, {'simple empty background in the top quarter and ' if scene['title'] else ''}simple uncluttered lower third. Photographic realism, natural colours and textures. No text, no letters, no logos, no watermark, no border."
    if scene["references"]:
        return (f"Create a new photograph around the subject of the reference photo{'s' if len(scene['references']) > 1 else ''}. Keep that subject exactly as it is: the same shape, proportions, colours, material, pattern and label. "
                f"Change only its surroundings, the light and the camera angle. New scene: {scene['picture']} {tail} Text that is printed on the real product stays unchanged.")
    person = f"The same person appears in several pictures of this series: {plan['cast'].rstrip('.')}. " if scene["cast"] and plan["cast"] else ""
    return f"{person}{scene['picture']} {tail}"


LIKE = "The reference photo shows the person of this series. Keep the face, age, hair, skin tone and clothes exactly the same. Everything else is new. "


def create(plan, folder, size, tell, cancelled, budget, notes):
    """Return {scene index: file} for every scene with a `picture`. Finished pictures are reused."""
    store = folder / "pictures"
    wanted = {}
    for index, scene in enumerate(plan["scenes"]):
        if scene["picture"] and not scene["media"] and (scene["references"] or settings()["pictures"] != "stock"):
            text = prompt(scene, plan)
            key = fingerprint("picture-2", text, plan["shape"], scene["take"], *scene["references"])
            wanted[index] = {"index": index, "scene": scene, "prompt": text, "file": store / f"{key}.jpg", "references": scene["references"]}
    todo = [w for w in wanted.values() if not w["file"].is_file()]
    if todo:
        store.mkdir(exist_ok=True)
        cast = [w for w in wanted.values() if w["scene"]["cast"] and plan["cast"] and not w["references"]]
        first, later = cast[:1], [w for w in cast[1:] if w in todo]
        now = [w for w in todo if w not in later]
        if now:
            _make(now, plan, size, folder, tell, cancelled, budget, notes)
        if later:  # the first picture of a person shows the picture model how that person looks
            for item in later:
                item["person"] = [first[0]["file"]] if first[0]["file"].is_file() else []
            _make(later, plan, size, folder, tell, cancelled, budget, notes)
        fresh = [w for w in todo if w["file"].is_file()]
        if fresh and settings()["review"]:
            _review(fresh, plan, size, folder, tell, cancelled, budget, notes)
    return {index: w["file"] for index, w in wanted.items() if w["file"].is_file()}


def _make(todo, plan, size, folder, tell, cancelled, budget, notes):
    waiting, reasons, count = list(todo), {}, len(todo)
    tried = {w["index"]: set() for w in waiting}
    while waiting:
        groups = {}
        for item in waiting:
            maker = next((m for m in makers(budget.left(), bool(item["references"])) if m not in tried[item["index"]] and not (m == "nvidia" and item.get("person") and little.installed())), None)
            groups.setdefault(maker, []).append(item)
        groups.pop(None, None)
        if not groups:
            break
        for maker, items in groups.items():
            for item in items:
                tried[item["index"]].add(maker)
            (_locally if maker in ("local", "light") else _online)(maker, items, plan, size, folder, tell, cancelled, budget, reasons, count)
        waiting = [w for w in waiting if not w["file"].is_file()]
    plain = [w for w in waiting if w["index"] not in reasons and not w["references"]]
    if plain:
        missing = "No picture maker is connected, so scenes without a photo use a plain background or stock footage. Add a free NVIDIA key in Settings for created pictures."
        if missing not in notes:
            notes.append(missing)
    for item in waiting:
        if item in plain:
            continue
        why = reasons.get(item["index"], "that needs AI video on this computer, or a Gemini budget in Settings").rstrip(".")
        if item["references"]:
            notes.append(f"Scene {item['index'] + 1}: the new picture could not be created ({why}). The photo is shown as it is.")
        else:
            notes.append(f"Scene {item['index'] + 1}: the picture could not be created ({why}).")


def _online(maker, items, plan, size, folder, tell, cancelled, budget, reasons, count):
    done, stop = [0], []

    def work(item):
        if stop or cancelled():
            return
        try:
            if maker == "gemini":
                seen = item["references"] or item.get("person") or []
                text = (LIKE if seen and not item["references"] else "") + item["prompt"]
                data = cloud.gemini_picture(text, [director.small(motion.load_photo(r), 1280) for r in seen], plan["shape"], budget, cancelled)
            else:
                data = cloud.nvidia_picture(item["prompt"], plan["shape"], 1000 + 37 * item["index"] + item["scene"]["take"], cancelled)
            _keep(data, item["file"])
        except ServiceError as exc:
            reasons[item["index"]] = str(exc)
            if exc.kind in ("key", "network", "denied"):
                stop.append(True)  # the others would fail the same way
                for other in items:
                    reasons.setdefault(other["index"], str(exc))
        except StudioError as exc:
            reasons[item["index"]] = str(exc)
        done[0] += 1
        tell(f"Creating pictures with {NAMES[maker]} ({done[0]} of {len(items)})", done[0] / count)

    tell(f"Creating pictures with {NAMES[maker]}", 0)
    with ThreadPoolExecutor(3) as pool:
        for future in [pool.submit(work, item) for item in items]:
            future.result()
    if cancelled():
        raise Cancelled()


def _locally(maker, items, plan, size, folder, tell, cancelled, budget, reasons, count):
    cache = folder / "cache"
    requests = [{"id": item["index"], "prompt": (LIKE if item.get("person") else "") + item["prompt"], "references": item["references"] or item.get("person") or [], "shape": size, "take": item["scene"]["take"]} for item in items]
    try:
        made, failed = (ai if maker == "local" else little).make_pictures(requests, cache, tell, cancelled)
    except StudioError as exc:
        made, failed = {}, {item["index"]: str(exc) for item in items}
    for item in items:
        reason = failed.get(item["index"])
        if item["index"] in made:
            try:
                with open(made[item["index"]], "rb") as stream:
                    _keep(stream.read(), item["file"])
            except StudioError as exc:
                reason = str(exc)
        if reason:
            reasons[item["index"]] = reason
    ai.tidy(cache)


def _keep(data, target):
    """Accept a picture only if it opens and shows something."""
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None or min(image.shape[:2]) < 256:
        raise StudioError("the picture was damaged")
    if cv2.resize(image, (64, 64), interpolation=cv2.INTER_AREA).std() < 6:
        raise StudioError("the picture was blank")
    target.write_bytes(cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes())


def _sheet(items):
    """All new pictures on one sheet, numbered: one question to the director instead of many."""
    cells = []
    for item in items:
        picture = enlarge.read(item["file"])
        height = 560
        picture = cv2.resize(picture, (max(int(picture.shape[1] * height / picture.shape[0]), 1), height), interpolation=cv2.INTER_AREA)
        head = np.full((60, picture.shape[1], 3), 255, np.uint8)
        cv2.putText(head, f"Scene {item['index'] + 1}", (12, 42), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 0), 3, cv2.LINE_AA)
        cells.append(cv2.copyMakeBorder(np.vstack([head, picture]), 0, 12, 0, 12, cv2.BORDER_CONSTANT, value=(255, 255, 255)))
    across = min(len(cells), 4)
    rows = []
    for start in range(0, len(cells), across):
        row = cells[start:start + across]
        row += [np.full_like(cells[0], 255)] * (across - len(row))
        rows.append(np.hstack([cv2.resize(c, (cells[0].shape[1], cells[0].shape[0])) for c in row]))
    return np.vstack(rows)


def _review(items, plan, size, folder, tell, cancelled, budget, notes):
    """The director looks at the pictures once and has weak ones made again."""
    tell("Checking the pictures", 0.9)
    try:
        wanted = {i["index"] + 1: i["scene"]["picture"] for i in items}
        real = [(i["index"] + 1, i["references"][0]) for i in items if i["references"]]
        rejected = director.review(_sheet(items), wanted, real, lambda text: None, cancelled)
    except StudioError:  # no connected model can see, or none has time now
        return  # a check that cannot run must not stop the video
    again = []
    for item in items:
        fault = rejected.get(item["index"] + 1)
        if fault:
            spare = item["file"].with_suffix(".first.jpg")
            shutil.move(item["file"], spare)
            scene = {**item["scene"], "picture": fault[1] or item["scene"]["picture"], "take": item["scene"]["take"] + 100}
            again.append({**item, "scene": scene, "prompt": prompt(scene, plan), "spare": spare, "fault": fault[0]})
    if not again:
        return
    _make(again, plan, size, folder, tell, cancelled, budget, [])
    for item in again:
        if item["file"].is_file():
            item["spare"].unlink()
            notes.append(f"Scene {item['index'] + 1}: the first picture was replaced ({item['fault']}).")
        else:
            shutil.move(item["spare"], item["file"])
            notes.append(f"Scene {item['index'] + 1}: please look at this picture ({item['fault']}).")
