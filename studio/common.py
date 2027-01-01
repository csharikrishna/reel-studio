"""Folders, settings and small helpers shared by every part of the studio."""
import contextlib
import hashlib
import json
import os
import ssl
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

os.environ["ORT_DISABLE_TELEMETRY"] = "1"  # onnxruntime would otherwise report usage to its maker

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / "runtime"          # Python, models and engines. Safe to delete: setup rebuilds it.
MODELS = RUNTIME / "models"
PROJECTS = ROOT / "projects"
ASSETS = ROOT / "assets"
FONTS = ASSETS / "fonts"
SETTINGS_FILE = ROOT / "settings.json"
WINDOWS = sys.platform == "win32"

SHAPES = {"9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350), "16:9": (1920, 1080)}
FPS = 30
RATE = 48000

DEFAULT_SETTINGS = {
    "stage_quality": "auto",        # 3D scenes: auto, draft, good, high or best
    "stage_engine": "cycles",       # 3D engine: cycles (default path tracing) or eevee (fast rasterized preview)
    "stage_workers": 1,             # parallel Blender workers for multi-scene renders (1 or 2)
    "ai_upscale": True,             # AI clips are made small and then enlarged with FlashVSR
    "enlarge": True,                # small photos and pictures are made sharp before use
    "scene_sounds": True,           # quiet natural sounds of AI clips under the voice
    "ai_model": "auto",             # a WanGP model id, or auto
    "ai_steps": None,               # overrides the model's number of steps
    "ai_goal": "balanced",          # best, balanced or fast
    "accept_h3": False,             # the person has read and accepted the MiniMax H3 licence
    "ai_size": "auto",              # e.g. "480p" or "720p"
    "gemini_key": "",               # the director, the best voices and, if allowed, paid pictures and clips
    "nvidia_key": "",               # the director and free pictures
    "sarvam_key": "",               # optional Indian voices
    "pexels_key": "",               # optional stock footage
    "budget": 0.0,                  # most US dollars one video may spend on paid Gemini work. 0 means never.
    "brain": "auto",                # auto, gemini, nvidia or ollama: which one directs first
    "pictures": "auto",             # auto, local, nvidia, gemini or stock: who creates pictures
    "clips": "auto",                # auto, local, gemini or off: who creates moving clips
    "build_parts": True,            # 3D stories: build an object or a place that a story needs and the studio lacks
    "silent_test": True,            # 3D stories: look at small pictures of all scenes without the text, and repair what cannot be understood
    "review": True,                 # let the director look at created pictures and replace weak ones
    "speech_url": "",               # optional voice server with an OpenAI-style address, e.g. Maya 2
    "speech_key": "",
    "speech_model": "",
    "speech_voice": "",
    "writer_url": "",               # optional: any other OpenAI-compatible language model
    "writer_key": "",
    "writer_model": "",
    "brand": {},                    # remembered from the last video
}


class StudioError(Exception):
    """A problem the person can fix. The message is shown as it is."""


class Cancelled(Exception):
    pass


_lock = threading.Lock()
_overrides = threading.local()


@contextlib.contextmanager
def settings_override(**changes):
    """Temporarily override settings in memory for the current thread (never modifies settings.json)."""
    prev = getattr(_overrides, "values", {})
    _overrides.values = {**prev, **changes}
    try:
        yield _overrides.values
    finally:
        _overrides.values = prev


def settings():
    values = dict(DEFAULT_SETTINGS)
    if SETTINGS_FILE.is_file():
        try:
            values.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
        except ValueError as exc:
            raise StudioError(f"settings.json is not valid JSON ({exc}). Fix it, or delete the file to start fresh.") from exc
    active = getattr(_overrides, "values", None)
    if active:
        values.update(active)
    return values


def save_settings(**changes):
    with _lock:
        values = settings()
        values.update(changes)
        write_json(SETTINGS_FILE, values)
        if not WINDOWS:
            SETTINGS_FILE.chmod(0o600)  # keys are for this person only


def write_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, path)


def fingerprint(*parts):
    """Short stable id for cached work. Paths count by content, everything else by value."""
    digest = hashlib.sha256()
    for part in parts:
        if isinstance(part, Path):
            digest.update(part.read_bytes())
        else:
            digest.update(json.dumps(part, sort_keys=True, ensure_ascii=False).encode("utf-8"))
        digest.update(b"|")
    return digest.hexdigest()[:20]


def quiet_window():
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}


_secure = None


def web(request, timeout):
    """Open an address. Certificates come from the system and from certifi, so it works on every computer."""
    global _secure
    if _secure is None:
        import certifi
        _secure = ssl.create_default_context()
        _secure.load_verify_locations(certifi.where())
    return urllib.request.urlopen(request, timeout=timeout, context=_secure)


_ffmpeg = None


def ffmpeg():
    global _ffmpeg
    if _ffmpeg is None:
        import imageio_ffmpeg
        folder = Path(imageio_ffmpeg.__file__).parent / "binaries"
        own = [f for f in folder.glob("ffmpeg*") if f.is_file()]
        _ffmpeg = str(own[0]) if own else imageio_ffmpeg.get_ffmpeg_exe()
    return _ffmpeg


def run_ffmpeg(*arguments, data=None):
    done = subprocess.run([ffmpeg(), "-hide_banner", "-nostdin", "-y", *map(str, arguments)] if data is None else [ffmpeg(), "-hide_banner", "-y", *map(str, arguments)],
                          input=data, capture_output=True, **quiet_window())
    if done.returncode:
        raise StudioError("ffmpeg failed: " + done.stderr.decode("utf-8", "replace")[-600:])
    return done
