"""AI pictures and video clips, made on this computer by WanGP.

WanGP runs as a separate program with its own Python. It starts when clips are needed and
closes afterwards, so the graphics card is free the rest of the time."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import time

import cv2
import numpy as np

from . import hardware, quality
from .common import RUNTIME, WINDOWS, Cancelled, StudioError, fingerprint, quiet_window, settings, write_json

WANGP = RUNTIME / "WanGP"
LOG = RUNTIME / "ai.log"
OFFLINE = re.compile(r"connection|resolve|timed? ?out|HTTP|Max retries|offline|SSL|getaddrinfo", re.I)
START_LIMIT = 20 * 60           # seconds without any news while WanGP starts
CLIP_LIMIT = 60 * 60            # seconds without any news during a clip

AVOID = "text, subtitles, watermark, logo changes, warped objects, extra objects, distorted hands, distorted faces, flicker, blurry, low quality"
CAMERA_WORDS = {
    "push_in": "The camera slowly pushes in.", "pull_out": "The camera slowly pulls back.", "slide_left": "The camera slides slowly to the left.",
    "slide_right": "The camera slides slowly to the right.", "rise": "The camera rises slowly.", "orbit": "The camera moves slowly in a gentle arc around the subject.",
}
LIGHT = "Soft light moves gently across the scene. Steam, flames, fabric or leaves move naturally if present."


def python():
    path = WANGP / ("env_uv/Scripts/python.exe" if WINDOWS else "env_uv/bin/python")
    return path if path.is_file() else None


def installed():
    return python() is not None and (WANGP / "wgp.py").is_file() and (WANGP / ".ready").is_file()


def clip_size(shape_size, model, short):
    """The size to ask for, in the shape of the frame and in steps the model accepts."""
    step = hardware.MODELS.get(model, {}).get("multiple", 32)
    width, height = shape_size
    ratio = min(max(width, height) / min(width, height), 1.82)
    small = max(round(short / step), 1) * step
    long = round(small * ratio / step) * step
    return (small, long) if height >= width else (long, small)


def prompt_for(scene, camera):
    """What moves in the scene, in plain words. `written_for` gives it the form a model was trained on."""
    if scene["motion"]:
        return f"{scene['motion'].rstrip('.')}. Smooth, steady camera. The main subject keeps its exact shape, colours and label. Realistic."
    return f"{CAMERA_WORDS[camera]} {LIGHT} The main subject stays still and keeps its exact shape, colours and label. Realistic, steady, natural motion."


def written_for(model, prompt, picture="", sound=""):
    form = hardware.MODELS.get(model, {}).get("prompt", "plain")
    scene = f"{picture.strip().rstrip('.')}. {prompt}" if picture else prompt
    heard = sound.strip().rstrip(".") or "Quiet natural room tone"
    if form == "h3":
        return (f"integrated_multimodal_description: [Shot 1] One continuous, realistic take that starts exactly from the given first frame. {scene} There is no cut, nobody speaks and no text appears.\n"
                f"overall_soundscape: {heard}. No speech, no music.")
    if form == "k6":
        return f"{scene} One continuous shot without cuts. Visible people keep their lips closed. Realistic documentary footage. <AUDCAP>{heard}.<ENDAUDCAP>"
    return f"{scene} One continuous shot without cuts, nobody speaks." + (f" The sound is quiet and natural: {heard}. No music." if sound else "")


def job_settings(model, picture, prompt, size, seconds, seed):
    known = hardware.MODELS.get(model, {})
    values = {
        "model_type": model, "prompt": prompt, "negative_prompt": AVOID, "image_start": str(picture), "image_prompt_type": "S",
        "resolution": f"{size[0]}x{size[1]}", "video_length": f"{int(np.ceil(min(max(seconds, 2), known.get('seconds', 5))))}s", "seed": seed, "repeat_generation": 1,
    }
    steps = settings()["ai_steps"] or known.get("steps")
    if steps:
        values["num_inference_steps"] = int(steps)
    helper = hardware.helper_choice(model, hardware.ram_gb())
    if helper:
        values["config"] = helper
    return values


def make_clips(requests, cache, tell, cancelled):
    """Create every requested clip. Returns {id: file} for the good ones and a list of notes.

    The studio climbs down a ladder until everything is done: the best model for this computer at its best
    size, then smaller sizes, then lighter models. What works and how long it takes is remembered.
    Each request: id, image (BGR array at frame shape), prompt, seconds, and what the picture shows."""
    clips, notes, waiting = {}, [], []
    values = settings()
    for request in requests:  # a finished clip stays valid, whichever model made it
        look = hashlib.sha256(cv2.resize(request["image"], (192, 192), interpolation=cv2.INTER_AREA).tobytes()).hexdigest()
        wish = [values[k] for k in ("ai_goal", "ai_model", "ai_size", "ai_steps")]
        target = cache / f"clip-{fingerprint('clip-4', look, list(request['image'].shape), request['prompt'], request.get('shows', ''), request.get('sound', ''), round(request['seconds'], 1), *wish)}.mp4"
        if target.is_file():
            clips[request["id"]] = target
        else:
            waiting.append({**request, "target": target})
    if not waiting:
        return _larger(requests, clips, notes, cache, tell, cancelled), notes
    steps, switches, last, skipped = hardware.ladder(), 0, None, set()
    if hardware.on_battery():
        notes.append("The laptop ran on battery, which makes AI video much slower. Plug in the charger next time.")
    reasons = {}
    for model, short in steps:
        if not waiting or switches > 2:
            break
        known = hardware.MODELS.get(model, {})
        name = known.get("name", model)
        if model in skipped:
            continue
        if model != last:
            missing = _space_missing(model, known)
            if missing:
                skipped.add(model)
                notes.append(f"{name} was skipped: its download needs {missing} GB more free disk space.")
                continue
            switches += 1
            last = model
        waiting, trouble = _try(model, name, short, waiting, clips, reasons, cache, tell, cancelled, (model, short) != steps[-1])
        if trouble == "slow":
            notes.append(f"{name} at {short}p was too slow on this computer. The remaining clips were made with a faster setting, and next time it starts with that.")
            continue
        if trouble and OFFLINE.search(trouble):
            notes.append(f"{name} could not be downloaded. Check the internet connection and make the video again: the download continues.")
            break  # not the model's fault, and another download would fail the same way
        if trouble:
            sizes = [short]
            if trouble != "not enough memory" and "closed unexpectedly" not in trouble:  # smaller pictures would not help
                skipped.add(model)
                sizes = known.get("sizes", sizes)
            for size in sizes:
                hardware.remember(model, size, failed=trouble)
            if waiting:
                notes.append(f"{name} at {short}p did not run on this computer ({trouble}). A lighter setting was tried.")
    for request in waiting:
        notes.append(f"Scene {request['id']}: no usable AI clip ({reasons.get(request['id'], 'no model could run')}). The photo with a camera move was used.")
    return _larger(requests, clips, notes, cache, tell, cancelled), notes


def _larger(requests, clips, notes, cache, tell, cancelled):
    """Clips are made small, because that is many times faster, and then rebuilt at full size by FlashVSR.

    It is a step of its own: whatever happens here, the finished small clip is still there and is used."""
    if not clips or not settings()["ai_upscale"] or (hardware.nvidia() or {"vram": 0})["vram"] < hardware.UPSCALE_VRAM:
        return clips
    result, jobs, wanted = dict(clips), [], {r["id"]: r for r in requests if r["id"] in clips}
    for number, request in wanted.items():
        large = clips[number].with_suffix(".large.mp4")
        if large.is_file():
            result[number] = large
            continue
        need = min(request["image"].shape[:2]) / max(quality.short_side(clips[number]), 1)
        if need >= 1.25 and not hardware.upscale_failed():
            jobs.append({"id": number, "kinds": [".mp4", ".mkv", ".mov", ".webm"], "file": str(clips[number]), "upscale": f"flashvsrplus*{'1.5' if need <= 1.6 else '2'}"})
    if not jobs:
        return result
    fault, limit, times = None, 1.5 * hardware.PATIENCE.get(settings()["ai_goal"], 720), []

    def arrived(event):
        nonlocal fault
        number, small = event["id"], clips[event["id"]]
        times.append(event.get("seconds") or 0)
        fault = quality.larger_problem(event["file"], small)
        if not fault:
            result[number] = small.with_suffix(".large.mp4")
            shutil.move(event["file"], result[number])
        if not fault and len(times) > 1 and times[-1] > limit and len(times) < len(jobs):
            fault = "it takes too long"
        return bool(fault)

    tell("Making the clips larger and sharper")
    try:
        answers = _run(jobs, cache, tell, cancelled, "clip enlargement", arrived)
        fault = fault or next((a["message"] for a in answers.values() if a.get("message")), None)
    except StudioError as exc:
        fault = str(exc)
    finally:
        tidy(cache)
    if fault:
        if not OFFLINE.search(fault):  # next time the download may work
            hardware.remember_upscale(fault)
        notes.append(f"The clips could not all be enlarged on this computer ({fault[:160].rstrip('.')}). They were used at their first size.")
    return result


def _space_missing(model, known):
    """GB of disk space that a model's first download would lack."""
    if model in hardware.learned()["ready"] or not known:
        return 0
    already = _downloaded() / 1e9  # part of it may be here from an earlier start
    free = shutil.disk_usage(RUNTIME).free / 1e9
    return max(round(max(known["download"] - already, 4) + 6 - free), 0)


def _try(model, name, short, waiting, clips, reasons, cache, tell, cancelled, may_switch):
    """One model at one size. Returns (what is still missing, why this step does not work here or None)."""
    items = {}
    for request in waiting:
        size = clip_size((request["image"].shape[1], request["image"].shape[0]), model, short)
        picture = cv2.resize(request["image"], size, interpolation=cv2.INTER_AREA)
        data = cv2.imencode(".png", picture)[1].tobytes()
        prompt = written_for(model, request["prompt"], request.get("shows", ""), request.get("sound", ""))
        start = cache / f"start-{request['id']}.png"
        start.write_bytes(data)
        items[request["id"]] = {"request": request, "picture": picture, "start": start, "size": size, "prompt": prompt, "target": request["target"]}
    trouble = None
    for attempt, seed in enumerate((1234, 90210)):
        if not items:
            break
        minutes = hardware.expected(model, short)
        tell((f"Starting {name}" if attempt == 0 else f"Trying {len(items)} clip(s) again with another variation") + (f", about {max(round(len(items) * minutes / 60), 1)} min in total" if minutes else ""))
        jobs = [{"id": i, "kinds": [".mp4", ".mkv", ".mov", ".webm"], "settings": job_settings(model, v["start"], v["prompt"], v["size"], v["request"]["seconds"], seed)} for i, v in items.items()]
        times, slow = [], []

        def arrived(event, items=items, times=times, slow=slow):
            """Keep a clip the moment it is ready, so that Stop or a crash never costs finished work."""
            item = items.get(event["id"])
            if item is None:
                return
            fault = quality.clip_problem(event["file"], item["picture"], item["request"]["seconds"])
            times.append(event.get("seconds") or 0)
            if len(times) > 1:  # the first clip also loads the model
                hardware.remember(model, short, seconds=times[-1])
            if fault:
                reasons[event["id"]] = fault
            else:
                shutil.move(event["file"], item["target"])
                clips[event["id"]] = item["target"]
            # Far too slow, and enough clips left to gain from a change: stop here and take the next step.
            if may_switch and len(times) > 1 and times[-1] > 1.3 * hardware.PATIENCE.get(settings()["ai_goal"], 720) and len(items) - len(times) >= 2 and settings()["ai_model"] == "auto":
                slow.append(True)
            return bool(slow)

        results, crash = {}, None
        try:
            results = _run(jobs, cache, tell, cancelled, "clip", arrived)
        except StudioError as exc:
            crash = str(exc)
        finally:
            tidy(cache)
        if len(times) == 1:
            hardware.remember(model, short, seconds=times[0])
        items = {i: v for i, v in items.items() if i not in clips}
        errors = [r["message"] for r in results.values() if r.get("message")]
        for number, result in results.items():
            if result.get("message"):
                reasons[number] = result["message"][:200]
        if crash:
            trouble = crash if not times else None
            if not trouble:
                continue  # it ran before, so one more start is worth it
            break
        if slow and items:
            trouble = "slow"
            break
        if any("out of memory" in e.lower() for e in errors):
            trouble = "not enough memory"
            break
        if errors and not times:
            trouble = errors[0][:200]
            break
    return [v["request"] for v in items.values()], trouble


def _downloaded():
    """Bytes of model files on disk, including unfinished downloads."""
    total = 0
    for folder in (WANGP / "ckpts", RUNTIME / "hf"):
        for file in folder.rglob("*") if folder.is_dir() else ():
            try:
                if not file.is_symlink():
                    total += file.stat().st_size
            except OSError:  # a temporary file that was just renamed
                pass
    return total


def make_pictures(requests, cache, tell, cancelled):
    """Create pictures, or change real photos. Returns ({id: file}, {id: reason}).

    Each request: id, prompt, references (files), shape (width, height), take."""
    card = hardware.nvidia() or {"vram": 8}
    made, failed, waiting = {}, {}, list(requests)
    for short in (832 if card["vram"] >= 10 else 720, 576):
        if not waiting:
            break
        jobs = []
        for request in waiting:
            width, height = request["shape"]
            long = int(round(short * max(width, height) / min(width, height) / 16) * 16)
            values = {"model_type": hardware.PICTURE_MODEL["id"], "prompt": request["prompt"], "image_mode": 1, "seed": 1000 + request["take"], "repeat_generation": 1,
                      "resolution": f"{short}x{long}" if height >= width else f"{long}x{short}"}
            if request["references"]:
                values.update(image_refs=[str(r) for r in request["references"]], video_prompt_type="KI")
            jobs.append({"id": request["id"], "kinds": [".png", ".jpg", ".jpeg", ".webp"], "settings": values})
        tell(f"Starting {hardware.PICTURE_MODEL['name']}")
        results = _run(jobs, cache, tell, cancelled, "picture")
        again = []
        for request in waiting:
            result = results.get(request["id"], {})
            if result.get("file"):
                made[request["id"]] = result["file"]
                failed.pop(request["id"], None)
                continue
            failed[request["id"]] = result.get("message") or "nothing was returned"
            if "out of memory" in failed[request["id"]].lower():  # once more, smaller
                again.append(request)
        waiting = again
    return made, failed


def tidy(cache):
    for leftover in cache.glob("ai-*"):
        shutil.rmtree(leftover, ignore_errors=True)


def _run(jobs, cache, tell, cancelled, noun="clip", arrived=None):
    if not installed():
        raise StudioError("The AI video engine is not installed.")
    folder = cache / f"ai-{int(time.time() * 1000)}"
    folder.mkdir()
    jobs_file, events_file = folder / "jobs.json", folder / "events.jsonl"
    write_json(jobs_file, {"output": str(folder / "out"), "jobs": jobs})
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
    env.update(PYTHONIOENCODING="utf-8", PYTHONUTF8="1", HF_HOME=str(RUNTIME / "hf"), PATH=str(RUNTIME) + os.pathsep + env.get("PATH", ""))
    worker = str(RUNTIME.parent / "studio" / "wangp_worker.py")
    results, position, count, current = {}, 0, len(jobs), 0
    fatal, news, started = None, time.monotonic(), False
    size_before = size_last = _downloaded()
    looked = time.monotonic()
    with open(LOG, "ab") as log:
        log.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} {count} {noun}(s)\n".encode())
        log.flush()
        process = subprocess.Popen([str(python()), "-u", worker, str(WANGP), str(jobs_file), str(events_file)], cwd=WANGP, env=env,
                                   stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, **quiet_window())
        try:
            while True:
                running = process.poll() is None
                fresh = b""
                if events_file.is_file():
                    with open(events_file, "rb") as stream:
                        stream.seek(position)
                        fresh = stream.read()
                    fresh = fresh[:fresh.rfind(b"\n") + 1]  # a half-written line waits for the next look
                    position += len(fresh)
                for line in fresh.decode("utf-8").splitlines():
                    event = json.loads(line)
                    news = time.monotonic()
                    kind = event["kind"]
                    if kind == "fatal":
                        fatal = event["message"]
                    elif kind == "ready":
                        started = True
                    elif kind == "start":
                        current += 1
                        tell(f"AI {noun} {current} of {count}: loading the model" + (". The first time, it is downloaded." if current == 1 else ""), (current - 1) / count)
                    elif kind == "progress":
                        step, steps = event.get("step"), event.get("steps")
                        part = (step or 0) / steps if steps else 0
                        tell(f"AI {noun} {current} of {count}: {event['text'] or 'working'}" + (f" ({step}/{steps})" if step and steps else ""), (current - 1 + part) / count)
                    elif kind in ("done", "failed"):
                        results[event["id"]] = event
                        if kind == "done" and arrived and arrived(event):
                            events_file.with_suffix(".stop").touch()
                if not running:
                    break
                if cancelled():
                    events_file.with_suffix(".stop").touch()
                    try:
                        process.wait(timeout=25)
                    except subprocess.TimeoutExpired:
                        pass
                    raise Cancelled()
                if time.monotonic() - looked > 5:  # a model download shows up as a growing folder, not as an event
                    looked, size = time.monotonic(), _downloaded()
                    if size > size_last + 5e6:
                        news, size_last = looked, size
                        tell(f"Downloading the AI model, once only: {(size - size_before) / 1e9:.1f} GB so far", max(current - 1, 0) / count)
                if time.monotonic() - news > (CLIP_LIMIT if started else START_LIMIT):
                    fatal = "it stopped responding"
                    break
                time.sleep(0.4)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
    if fatal:
        raise StudioError(f"The AI video engine could not run: {fatal}. Details are in {LOG.relative_to(RUNTIME.parent)}.")
    if len(results) < count and process.returncode not in (0, None):  # often the system ended it for lack of memory
        raise StudioError(f"The AI video engine closed unexpectedly, often a sign of too little free RAM. Details are in {LOG.relative_to(RUNTIME.parent)}.")
    if not results:
        raise StudioError(f"The AI video engine closed unexpectedly. Details are in {LOG.relative_to(RUNTIME.parent)}.")
    return results


def try_out(tell):
    """Make two real clips from the sample photos and measure them. The result also guides later videos."""
    from .common import ROOT
    from .motion import cover, load_photo
    if not installed():
        raise StudioError("The AI video engine is not installed. Run setup with the AI option first.")
    cache = RUNTIME / "test-ai"
    shutil.rmtree(cache, ignore_errors=True)
    cache.mkdir(parents=True)
    texts = (("lamp", "The flame flickers softly and a little smoke rises. The camera slowly pushes in."), ("vases", "The dried stems sway gently in a light breeze. The camera slides slowly to the right."))
    requests = [{"id": n, "image": cover(load_photo(ROOT / "sample" / "photos" / f"{name}.jpg"), (1080, 1920)), "prompt": prompt_for({"motion": text}, "push_in"), "shows": "", "seconds": 4.5}
                for n, (name, text) in enumerate(texts, 1)]
    clips, notes = make_clips(requests, cache, tell, lambda: False)
    model, short = hardware.ladder()[0]
    seconds = hardware.expected(model, short)
    return {"clips": [str(clips[n]) for n in sorted(clips)], "notes": notes, "model": hardware.MODELS.get(model, {}).get("name", model), "size": f"{short}p", "seconds_per_clip": seconds and round(seconds),
            "minutes_for_a_reel_with_6_scenes": seconds and round(6 * seconds / 60, 1)}
