"""AI pictures and short clips on small graphics cards (4 GB and up), also AMD and Intel, with stable-diffusion.cpp.

One small program and compressed models. Weights wait in the computer's memory and visit the card in parts, so a card
with 4 GB is enough. It is the light alternative to WanGP: a small download instead of 60 GB, and less quality for clips."""
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
import zipfile

import cv2
import numpy as np

from . import enlarge, hardware, quality
from .common import RUNTIME, WINDOWS, Cancelled, StudioError, ffmpeg, fingerprint, quiet_window, run_ffmpeg, settings, write_json

HOME = RUNTIME / "little"
LOG = RUNTIME / "little.log"
KNOWN = RUNTIME / "little.json"
BUILD = "master-1288-addada6"
_RELEASE = f"https://github.com/leejet/stable-diffusion.cpp/releases/download/{BUILD}/sd-master-{BUILD.split('-')[-1]}-bin-"
ENGINES = {  # (file, bytes, sha256). Vulkan runs on NVIDIA, AMD and Intel cards and is small.
    "windows": ("win-vulkan-x64.zip", 32826391, "0dcd9653125f842912ee925caa1b2f483f1494934fcc5aff9709dcedc55032a0"),
    "linux": ("Linux-Ubuntu-24.04-x86_64-vulkan.zip", 0, None),
}
_HUB = "https://huggingface.co/"
# name: (address, rough GB)
PICTURES = {
    "flux-2-klein-4b-Q4_0.gguf": (_HUB + "leejet/FLUX.2-klein-4B-GGUF/resolve/main/flux-2-klein-4b-Q4_0.gguf", 2.46),
    "Qwen3-4B-Q4_K_M.gguf": (_HUB + "unsloth/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_K_M.gguf", 2.50),
    "flux2-vae.safetensors": (_HUB + "Comfy-Org/flux2-klein-4B/resolve/main/split_files/vae/flux2-vae.safetensors", 0.34),
}
CLIPS = {
    "Wan2_2-TI2V-5B-Turbo-Q4_K_S.gguf": (_HUB + "hum-ma/Wan2.2-TI2V-5B-Turbo-GGUF/resolve/main/Wan2_2-TI2V-5B-Turbo-Q4_K_S.gguf", 3.12),
    "umt5-xxl-encoder-Q4_K_S.gguf": (_HUB + "city96/umt5-xxl-encoder-gguf/resolve/main/umt5-xxl-encoder-Q4_K_S.gguf", 3.50),
    "wan2.2_vae.safetensors": (_HUB + "Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors", 1.41),
}
SIZES = ((576, 1024), (512, 896), (448, 768))              # pictures, short side first; the next one when memory runs out
CLIP_SIZES = ((480, 832, 73), (416, 736, 57), (352, 640, 49))   # clips, with their number of pictures at 24 a second
STEADY = ("--linear-scale", "0.0078125", "--attn-scale", "0.0078125")   # against black pictures on some cards
PATIENCE = {"picture": 15 * 60, "clip": 40 * 60}
SHORT = {"picture": "FLUX.2 Klein 4B", "clip": "Wan 2.2 5B Turbo"}


def _system():
    return "windows" if WINDOWS else "linux" if platform.system() == "Linux" and platform.machine() == "x86_64" else None


def program():
    path = HOME / ("sd-cli.exe" if WINDOWS else "sd-cli")
    return path if path.is_file() else None


def _have(files):
    return all((HOME / name).is_file() for name in files)


def installed(what="pictures"):
    return program() is not None and _have(PICTURES if what == "pictures" else CLIPS)


def possible(info=None):
    """Whether this computer is one the light engine is for: a card with about 4 GB and 12 GB of RAM."""
    card = hardware.nvidia()
    memory = hardware.ram_gb()
    if not _system():
        return False, "The light AI engine is ready for Windows and Linux computers."
    if memory < 11.5:
        return False, f"The light AI engine needs about 12 GB of RAM. This computer has {memory:.0f} GB."
    if card and card["vram"] < 3.6:
        return False, f"The light AI engine needs about 4 GB of video memory. {card['name']} has {card['vram']} GB."
    return True, f"{card['name'] if card else 'This computer'} can create pictures by itself with the light AI engine ({SHORT['picture']}). It is a download of about 5.5 GB."


# ---------------------------------------------------------------- installing

class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def _facts(url):
    """Size and checksum of a model file, as the model page states them. (0, None) when it does not."""
    try:
        with urllib.request.build_opener(_Stay).open(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "ReelStudio/3"}), timeout=30) as reply:
            heads = reply.headers
    except urllib.error.HTTPError as answer:  # a redirect to the storage: the facts are in its headers
        heads = answer.headers
        if answer.code >= 400:
            raise StudioError(f"A model file is not where it was ({answer.code}): {url}") from answer
    except OSError:
        return 0, None
    size = heads.get("X-Linked-Size") or heads.get("Content-Length") or "0"
    mark = (heads.get("X-Linked-ETag") or "").strip('"')
    return int(size) if size.isdigit() else 0, mark if re.fullmatch(r"[0-9a-f]{64}", mark) else None


def install(tell=lambda text, part=0: None, cancelled=lambda: False, clips=False):
    """The engine and its models. Continues where a broken download stopped."""
    from .install import download
    fine, why = possible()
    if not fine:
        raise StudioError(why)
    HOME.mkdir(parents=True, exist_ok=True)
    wanted = {**PICTURES, **(CLIPS if clips else {})}
    missing = {n: v for n, v in wanted.items() if not (HOME / n).is_file()}
    need = sum(gb for _, gb in missing.values()) + 0.3
    free = shutil.disk_usage(HOME).free / 1e9
    if free < need + 2:
        raise StudioError(f"The light AI engine needs {need + 2:.0f} GB of free disk space. This drive has {free:.0f} GB.")
    if not program():
        name, size, digest = ENGINES[_system()]
        archive = HOME / "engine.zip"
        tell("Downloading the light AI engine", 0.01)
        download(_RELEASE + name, archive, size, digest, lambda got: tell(f"Downloading the light AI engine ({got / 1e6:.0f} MB)", 0.01), cancelled)
        with zipfile.ZipFile(archive) as bundle:
            for item in bundle.infolist():
                plain = item.filename.replace("\\", "/").rsplit("/", 1)[-1]
                if not item.is_dir() and re.fullmatch(r"[\w.+-]+", plain):
                    with bundle.open(item) as source, open(HOME / plain, "wb") as out:
                        shutil.copyfileobj(source, out)
        archive.unlink()
        if not WINDOWS:
            program().chmod(0o755)
    before, total = 0.0, max(sum(gb for _, gb in missing.values()), 0.1)
    for name, (url, gb) in missing.items():
        size, digest = _facts(url)
        download(url, HOME / name, size, digest, lambda got, before=before, name=name: tell(f"Downloading AI models ({before + got / 1e9:.1f} of {total:.1f} GB)", 0.02 + 0.93 * min((before + got / 1e9) / total, 1)), cancelled)
        before += gb
    tell("Looking at the graphics card", 0.97)
    found = devices()
    write_json(KNOWN, {**_known(), "devices": found})
    tell("The light AI engine is installed", 1.0)
    return found


def _known():
    try:
        return json.loads(KNOWN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def devices():
    done = subprocess.run([str(program()), "--list-devices"], capture_output=True, env=_environment(), timeout=120, **quiet_window())
    return [line.strip()[:160] for line in done.stdout.decode("utf-8", "replace").splitlines() if line.strip()][:8]


def _environment():
    env = dict(os.environ, SD_FFMPEG_PATH=str(ffmpeg()))
    if not WINDOWS:
        env["LD_LIBRARY_PATH"] = str(HOME) + os.pathsep + env.get("LD_LIBRARY_PATH", "")
    return env


# ------------------------------------------------------------------- running

def _work(arguments, target, limit, tell, cancelled):
    """Run the engine once. Returns "" or what went wrong."""
    target.unlink(missing_ok=True)
    began, lines, last = time.monotonic(), [], [time.monotonic()]
    process = subprocess.Popen([str(program()), *map(str, arguments), "-o", str(target)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=_environment(), cwd=HOME, **quiet_window())

    def listen():
        text = b""
        while piece := process.stdout.read1(4096):  # progress is written over the same line
            text += piece
            *whole, text = re.split(rb"[\r\n]+", text)
            for line in whole:
                lines.append(line.decode("utf-8", "replace").strip())
                last[0] = time.monotonic()
        lines.append(text.decode("utf-8", "replace").strip())
    listener = threading.Thread(target=listen, daemon=True)
    listener.start()
    try:
        while process.poll() is None:
            if cancelled():
                raise Cancelled()
            if time.monotonic() - began > limit:
                process.kill()
                return "too slow"
            steps = next((m for m in (re.search(r"\b(\d+)/(\d+)\s*-", line) for line in reversed(lines[-6:])) if m and 1 < int(m[2]) <= 60), None)
            tell(f" (step {steps[1]} of {steps[2]})" if steps else "")
            time.sleep(0.4)
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()
        listener.join(3)
        with open(LOG, "a", encoding="utf-8") as log:
            log.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')} exit {process.returncode}, {time.monotonic() - began:.0f} s\n" + "\n".join(line for line in lines if line)[-6000:] + "\n")
    if process.returncode == 0 and target.is_file() and target.stat().st_size > 2000:
        return ""
    said = " ".join(lines[-40:]).lower()
    if re.search(r"out of memory|failed to allocate|erroroutofdevicememory|alloc.*fail|not enough|device lost|devicelost", said):
        return "out of memory"
    return next((line for line in reversed(lines) if re.search(r"error|fail|unknown", line, re.I)), f"the engine stopped with code {process.returncode}")[-240:]


def _blank(image):
    return image is None or cv2.resize(image, (64, 64), interpolation=cv2.INTER_AREA).std() < 6


def _fit(size, shape):
    """The wanted size in the shape of the video, in steps the models accept."""
    short, long = size[:2]
    wide, high = shape
    ratio = min(max(wide, high) / min(wide, high), long / short)
    step = 32
    a, b = short, round(short * ratio / step) * step
    if ratio < 1.35:  # square-like pictures have room for a longer short side
        a = b = round((short * long) ** 0.5 / step) * step
        b = round(a * ratio / step) * step
    return (a, b) if high >= wide else (b, a)


def make_pictures(requests, cache, tell, cancelled):
    """Pictures from words, also around the subject of real photos. Returns ({id: file}, {id: reason})."""
    made, failed, known = {}, {}, _known()
    first, steady = known.get("picture_size", 0), known.get("steady", False)
    for number, request in enumerate(requests, 1):
        references = [str(r) for r in request["references"][:3]]
        seed = 1000 + 37 * (request["id"] if isinstance(request["id"], int) else 0) + request["take"]
        marks = [hashlib.sha256(open(r, "rb").read()).hexdigest()[:16] for r in references]
        reason = "no attempt"
        for level in range(first, len(SIZES)):
            width, height = _fit(SIZES[level], request["shape"])
            target = cache / f"picture-{fingerprint('little-1', request['prompt'], marks, width, height, seed)}.png"
            if target.is_file():
                made[request["id"]] = target
                break
            began = time.monotonic()
            for calm in (steady, True) if not steady else (True,):
                arguments = ["--diffusion-model", HOME / "flux-2-klein-4b-Q4_0.gguf", "--llm", HOME / "Qwen3-4B-Q4_K_M.gguf", "--vae", HOME / "flux2-vae.safetensors", "-p", request["prompt"], "--cfg-scale", "1.0", "--steps", "4",
                             "--sampling-method", "euler", "-W", width, "-H", height, "-s", seed, "--vae-tiling", *(STEADY if calm else ())]
                for reference in references:
                    arguments += ["-r", reference]
                draft = target.with_suffix(".new.png")
                reason = _work(arguments, draft, PATIENCE["picture"], lambda step: tell(f"Creating pictures on this computer ({number} of {len(requests)}){step}", (number - 1) / len(requests)), cancelled)
                if reason:
                    break
                if not _blank(enlarge.read(draft)):
                    draft.replace(target)
                    made[request["id"]] = target
                    spent = time.monotonic() - began
                    known.update(picture_size=level, steady=calm, picture_seconds=round(0.6 * known.get("picture_seconds", spent) + 0.4 * spent))
                    first, steady = level, calm
                    write_json(KNOWN, known)
                    break
                draft.unlink(missing_ok=True)
                reason = "the picture was blank"
            if request["id"] in made or reason not in ("out of memory", "too slow", "the picture was blank"):
                break
        if request["id"] not in made:
            failed[request["id"]] = {"out of memory": "not enough video memory", "too slow": "this computer needs too long for it"}.get(reason, reason)
            if len(failed) >= 2 and not made:  # it does not work here: do not try every scene
                failed.update({r["id"]: failed[request["id"]] for r in requests if r["id"] not in made})
                break
    return made, failed


def make_clips(requests, cache, tell, cancelled):
    """Short moving clips from pictures. Returns ({id: file}, [what went wrong])."""
    clips, notes, known = {}, [], _known()
    first = known.get("clip_size", 0)
    reason = ""
    for number, request in enumerate(requests, 1):
        for level in range(first, len(CLIP_SIZES)):
            short, long, frames = CLIP_SIZES[level]
            high = request["image"].shape[0] >= request["image"].shape[1]
            width, height = _fit((short, long), (request["image"].shape[1], request["image"].shape[0]))
            start = cv2.resize(request["image"], (width, height), interpolation=cv2.INTER_AREA)
            file = cache / f"clip-{fingerprint('little-1', request['prompt'], hashlib.sha256(start.tobytes()).hexdigest(), frames, high)}.mp4"
            if file.is_file():
                clips[request["id"]] = file
                break
            picture, draft, ready = cache / "little-start.png", cache / "little-clip.avi", cache / "little-clip.mp4"
            picture.write_bytes(cv2.imencode(".png", start)[1].tobytes())
            began = time.monotonic()
            arguments = ["-M", "vid_gen", "--diffusion-model", HOME / "Wan2_2-TI2V-5B-Turbo-Q4_K_S.gguf", "--t5xxl", HOME / "umt5-xxl-encoder-Q4_K_S.gguf", "--vae", HOME / "wan2.2_vae.safetensors", "-i", picture, "-p", request["prompt"],
                         "--cfg-scale", "1.0", "--steps", "4", "--sampling-method", "lcm", "--sigmas", "1.0,0.9375,0.8333,0.625,0.0", "-W", width, "-H", height, "--video-frames", frames, "--fps", 24, "-s", 7, "--vae-tiling", *(STEADY if known.get("steady") else ())]
            reason = _work(arguments, draft, PATIENCE["clip"], lambda step: tell(f"Creating moving clips on this computer ({number} of {len(requests)}){step}", (number - 1) / len(requests)), cancelled)
            if not reason:
                fault = quality.clip_problem(draft, start, 1.5)
                if fault:
                    reason = fault
                    break
                _larger(draft, ready, request["image"].shape[1::-1], cancelled)
                ready.replace(file)
                clips[request["id"]] = file
                spent = time.monotonic() - began
                known.update(clip_size=level, clip_seconds=round(0.6 * known.get("clip_seconds", spent) + 0.4 * spent))
                first = level
                write_json(KNOWN, known)
                break
            if reason not in ("out of memory", "too slow"):
                break
        if request["id"] not in clips:
            notes.append(f"Scene {request['id']}: no usable clip from this computer ({reason}). A camera move was used.")
            if not clips and len(notes) >= 2:
                notes = [f"The light AI engine could not make clips here ({reason}). Camera moves were used."]
                break
    for name in ("little-start.png", "little-clip.avi", "little-clip.mp4"):
        (cache / name).unlink(missing_ok=True)
    return clips, notes


def _larger(small, target, size, cancelled):
    """Bring a clip to the size of the video: with the photo enlarger where the processor is fast enough, else plainly sharpened."""
    capture = cv2.VideoCapture(str(small))
    count, rate = int(capture.get(cv2.CAP_PROP_FRAME_COUNT)), capture.get(cv2.CAP_PROP_FPS) or 24
    good, frame = capture.read()
    if not good:
        raise StudioError("the clip could not be read")
    factor = max(size[0] / frame.shape[1], size[1] / frame.shape[0])
    began = time.monotonic()
    first = enlarge.part_of(frame, (0, 0, frame.shape[1], frame.shape[0]), factor)[0]
    each = time.monotonic() - began
    fine = settings()["enlarge"] and factor >= enlarge.WORTH and each * max(count, 1) < 240
    height, width = (v // 2 * 2 for v in first.shape[:2])
    writer = subprocess.Popen([str(ffmpeg()), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", f"{rate:.4f}", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", str(target)],
                              stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **quiet_window())
    try:
        while good:
            if cancelled():
                raise Cancelled()
            if fine:
                large = enlarge.part_of(frame, (0, 0, frame.shape[1], frame.shape[0]), factor)[0]
            else:
                large = cv2.resize(frame, (first.shape[1], first.shape[0]), interpolation=cv2.INTER_LANCZOS4)
                large = cv2.addWeighted(large, 1.35, cv2.GaussianBlur(large, (0, 0), 1.6), -0.35, 0)
            writer.stdin.write(np.ascontiguousarray(large[:height, :width]).tobytes())
            good, frame = capture.read()
        writer.stdin.close()
        if writer.wait() != 0:
            raise StudioError("the clip could not be written")
    finally:
        capture.release()
        if writer.poll() is None:
            writer.kill()
            writer.wait()


def try_out(tell):
    """One real picture and, when its models are here, one clip, with times: what the test button shows."""
    folder = RUNTIME / "little-test"
    folder.mkdir(exist_ok=True)
    for old in folder.glob("*"):
        old.unlink()
    began = time.monotonic()
    made, failed = make_pictures([{"id": 1, "prompt": "Close-up of a small brass oil lamp burning on a wooden table in a South Indian home at dusk, warm light, shallow depth of field, photographic.", "references": [], "shape": (1080, 1920), "take": 1}], folder, tell, lambda: False)
    out = {"engine": "light", "device": (_known().get("devices") or ["unknown"])[0], "picture": str(made.get(1, "")), "picture_seconds": round(time.monotonic() - began), "problem": failed.get(1, "")}
    if made and installed("clips"):
        began = time.monotonic()
        clips, notes = make_clips([{"id": 1, "image": cv2.resize(enlarge.read(made[1]), (1080, 1920)), "prompt": "The flame sways gently. The camera slowly pushes in.", "seconds": 3}], folder, tell, lambda: False)
        out.update(clip=str(clips.get(1, "")), clip_seconds=round(time.monotonic() - began), problem=" ".join(notes))
    return out


def still_of(clip, target):
    run_ffmpeg("-i", clip, "-frames:v", 1, "-update", 1, target)
