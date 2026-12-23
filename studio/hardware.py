"""What this computer can do, and which AI model suits it.

The first choice comes from the hardware. After that the studio goes by what really happened here:
measured times and sizes that did not fit are kept in runtime/learned.json."""
import json
import os
import platform
import shutil
import subprocess
import time
from functools import lru_cache
from pathlib import Path

from .common import ROOT, RUNTIME, WINDOWS, StudioError, quiet_window, settings, write_json

# Models that turn a photo into a clip, all in WanGP's catalogue. Chosen in December 2026 from blind-vote
# rankings, published tests on 8 to 16 GB cards, and licences. `vram` and `ram` are the least that make sense,
# `download` is a rough total in GB with its helpers, `sizes` the short sides to use, best first.
# `prompt` is the form its makers trained it on.
MODELS = {
    "ltx2_25_22B_distilled": {"name": "LTX 2.5 Distilled", "vram": 7.5, "ram": 30, "sizes": (704, 512), "multiple": 64, "seconds": 7.0, "download": 40, "prompt": "plain",
                              "license": "LTX community licence, free below $10M yearly revenue", "note": "Best balance: keeps product shapes well and is fast for its quality."},
    "ltx2_25_22B_distilled_nvfp4": {"name": "LTX 2.5 Distilled, 4-bit", "vram": 7.5, "ram": 23, "newest": True, "sizes": (704, 512), "multiple": 64, "seconds": 7.0, "download": 30, "prompt": "plain",
                                    "license": "LTX community licence, free below $10M yearly revenue", "note": "The same for RTX 50 cards with less RAM."},
    "minimax_h3_fl2va_pruned_pdd": {"name": "MiniMax H3 Pruned", "vram": 11, "ram": 60, "generation": 8.0, "sizes": (704, 576, 480), "multiple": 32, "seconds": 8.0, "download": 42, "prompt": "h3", "terms": "h3",
                                    "license": "MiniMax H3 community licence", "note": "Best picture and motion of all free models. Slow, and needs 64 GB of RAM."},
    "minimax_h3_fl2va_hyperflow": {"name": "MiniMax H3 Flash", "vram": 7.5, "ram": 30, "generation": 8.0, "sizes": (704, 576, 480), "multiple": 32, "seconds": 8.0, "download": 25, "prompt": "h3", "terms": "h3",
                                   "license": "MiniMax H3 community licence", "note": "The lighter H3 for laptops: 6 steps, a little less fine detail."},
    "k6_lite_distill": {"name": "Kandinsky 6 Lite", "vram": 5.5, "ram": 14.5, "sizes": (480, 384), "multiple": 32, "seconds": 5.0, "download": 20, "prompt": "k6",
                        "license": "MIT", "note": "Small model for laptops with 16 GB of RAM. Lower resolution."},
    "ti2v_2_2": {"name": "Wan 2.2 5B", "vram": 5.5, "ram": 14.5, "sizes": (704, 480), "multiple": 32, "seconds": 5.0, "steps": 20, "download": 20, "prompt": "plain",
                 "license": "Apache 2.0", "note": "Freest licence. Slower, and it sometimes adds objects."},
    "ti2v_2_2_fastwan": {"name": "FastWan 2.2 5B", "vram": 5.5, "ram": 14.5, "sizes": (704, 480), "multiple": 32, "seconds": 5.0, "download": 20, "prompt": "plain",
                         "license": "Apache 2.0", "note": "3 steps, for quick drafts. Photo use is not documented by its makers."},
}
# Which model is tried first, for each wish. The next one takes over when a model does not run here.
ORDER = {
    "best": ("minimax_h3_fl2va_pruned_pdd", "minimax_h3_fl2va_hyperflow", "ltx2_25_22B_distilled", "ltx2_25_22B_distilled_nvfp4", "k6_lite_distill", "ti2v_2_2"),
    "balanced": ("ltx2_25_22B_distilled", "ltx2_25_22B_distilled_nvfp4", "k6_lite_distill", "ti2v_2_2"),
    "fast": ("ltx2_25_22B_distilled", "ltx2_25_22B_distilled_nvfp4", "k6_lite_distill", "ti2v_2_2_fastwan"),
}
PATIENCE = {"best": 40 * 60, "balanced": 12 * 60, "fast": 4 * 60}  # longest acceptable time for one clip, in seconds
UPSCALE_VRAM = 5.5              # GB of video memory that enlarging a clip needs
ENGINE_SPACE = 30               # GB for the engine, the picture model and room to work
DRIVER = 580                    # the engine's CUDA 13 needs this NVIDIA driver or newer


# One picture model for both jobs: new pictures from words, and real products in new scenes.
PICTURE_MODEL = {"id": "flux2_klein_4b", "name": "FLUX.2 Klein 4B", "download": 12, "license": "Apache 2.0"}


def ram_gb():
    try:
        if WINDOWS:
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "free", "a", "b", "c", "d", "e")]

            status = Status()
            status.length = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return status.total / 1024 ** 3
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024 ** 3
    except (OSError, ValueError, AttributeError):
        return 0.0


@lru_cache(1)
def nvidia():
    """The NVIDIA card with the most memory, or None."""
    try:
        done = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,compute_cap,driver_version", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=20, **quiet_window())
    except (OSError, subprocess.TimeoutExpired):
        return None
    cards = []
    for row in done.stdout.splitlines() if done.returncode == 0 else []:
        parts = [p.strip() for p in row.split(",")]
        try:
            cards.append({"name": parts[0], "vram": round(float(parts[1]) / 1024, 1), "generation": float(parts[2]), "driver": parts[3]})
        except (IndexError, ValueError):
            continue
    return max(cards, key=lambda c: c["vram"]) if cards else None


def on_battery():
    """True when a laptop runs without its charger, which makes AI video several times slower."""
    try:
        if WINDOWS:
            import ctypes
            state = (ctypes.c_ubyte * 12)()
            return bool(ctypes.windll.kernel32.GetSystemPowerStatus(state)) and state[0] == 0
        chargers = [f.read_text().strip() for f in Path("/sys/class/power_supply").glob("A*/online")]
        return bool(chargers) and "1" not in chargers
    except (OSError, AttributeError):
        return False


def fits(key, card, ram):
    model = MODELS[key]
    return card["vram"] >= model["vram"] and ram >= model["ram"] and card["generation"] >= model.get("generation", 7.5) and (not model.get("newest") or card["generation"] >= 12)


def report():
    card = nvidia()
    info = {
        "system": f"{platform.system()} {platform.release()}".strip(),
        "processor_threads": os.cpu_count() or 1,
        "ram_gb": round(ram_gb(), 1),
        "free_disk_gb": round(shutil.disk_usage(ROOT).free / 1e9),
        "gpu": card,
    }
    info["ai_models"] = [key for key in MODELS if card and fits(key, card, info["ram_gb"])]
    info["ai_possible"] = bool(info["ai_models"])
    from . import little
    info["light_possible"], info["light_advice"] = little.possible()
    if info["ai_possible"]:
        steps = ladder(info)
        info["ai_pick"], info["ai_space_gb"] = steps[0][0], ENGINE_SPACE + MODELS.get(steps[0][0], {"download": 40})["download"]
        name = MODELS.get(info["ai_pick"], {}).get("name", info["ai_pick"])
        info["ai_advice"] = f"{card['name']} can create AI video. Chosen for this computer: {name} at {steps[0][1]}p."
        seconds = expected(*steps[0])
        if seconds:
            info["ai_advice"] += f" Measured here: about {max(round(seconds / 60), 1)} min for each clip."
        if _driver(card) < DRIVER:
            info["ai_advice"] += f" First update the NVIDIA driver: version {card['driver']} is installed, {DRIVER} or newer is needed."
    elif not card:
        info["ai_advice"] = "No NVIDIA graphics card found. Videos use camera moves on your photos, which need no graphics card."
    elif card["generation"] < 7.5:
        info["ai_advice"] = f"{card['name']} is too old for AI video. Videos use camera moves on your photos."
    else:
        info["ai_advice"] = f"AI video needs about 6 GB of video memory and 16 GB of RAM. The big AI engine needs more than this computer has ({card['vram']} GB and {info['ram_gb']} GB). The 3D studio works here" + (", and so does the light AI engine for pictures and short clips." if info["light_possible"] else ".")
    return info


def _driver(card):
    number = str(card.get("driver", "")).split(".")[0]
    return int(number) if number.isdigit() else DRIVER


# ------------------------------------------------------ learning from use

LEARNED = RUNTIME / "learned.json"


def learned():
    """What happened on this computer. Another graphics card or other memory starts afresh."""
    card = nvidia() or {"name": "", "vram": 0}
    me = f"{card['name']}, {card['vram']} GB, {round(ram_gb())} GB RAM"
    try:
        known = json.loads(LEARNED.read_text(encoding="utf-8"))
        if known["computer"] == me:
            return known
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {"computer": me, "clips": {}, "ready": []}


def remember(model, size, seconds=None, failed=None):
    """Store the time of a finished clip, or why this size did not work."""
    known = learned()
    entry = known["clips"].setdefault(f"{model} {size}", {})
    if seconds:
        entry["seconds"] = round(seconds if "seconds" not in entry else 0.6 * entry["seconds"] + 0.4 * seconds)
        entry.pop("failed", None)
        entry.pop("day", None)
        if model not in known["ready"]:
            known["ready"].append(model)
    if failed:
        entry["failed"], entry["day"] = failed, int(time.time() / 86400)
    write_json(LEARNED, known)


def remember_upscale(fault):
    known = learned()
    known["upscale"] = {"failed": fault[:200], "day": int(time.time() / 86400)}
    write_json(LEARNED, known)


def upscale_failed():
    """True for two weeks after enlarging a clip did not work here."""
    past = learned().get("upscale") or {}
    return bool(past.get("failed")) and time.time() / 86400 - past.get("day", 0) < 14


def expected(model, size, known=None):
    """Seconds for one clip, measured here, or estimated from another size of the same model."""
    clips = (known or learned())["clips"]
    exact = clips.get(f"{model} {size}", {}).get("seconds")
    if exact:
        return exact
    others = [(int(key.split()[1]), entry["seconds"]) for key, entry in clips.items() if key.split()[0] == model and entry.get("seconds")]
    if not others:
        return None
    other, seconds = min(others, key=lambda o: abs(o[0] - size))
    return seconds * (size / other) ** 2.2


def ladder(info=None):
    """What to try on this computer, in order: [(model, short side in pixels), ...]."""
    info = info or report()
    values, known = settings(), learned()
    goal = values["ai_goal"] if values["ai_goal"] in ORDER else "balanced"
    if values["ai_model"] != "auto":
        models = [values["ai_model"]]
    else:
        models = [key for key in ORDER[goal] if key in info["ai_models"] and (MODELS[key].get("terms") != "h3" or values["accept_h3"])]
        if "ltx2_25_22B_distilled" in models and "ltx2_25_22B_distilled_nvfp4" in models:
            models.remove("ltx2_25_22B_distilled_nvfp4")
    if not models:
        raise StudioError(info.get("ai_advice") or "No AI video model fits this computer.")
    fixed = int(values["ai_size"][:-1]) if values["ai_size"] != "auto" else None
    steps, slow = [], []
    for key in models:
        sizes = MODELS.get(key, {}).get("sizes", (480,))
        sizes = [fixed] if fixed else list(sizes[1:] or sizes) if goal == "fast" else list(sizes)
        for size in sizes:
            past = known["clips"].get(f"{key} {size}", {})
            if past.get("failed") and time.time() / 86400 - past.get("day", 0) < 14 and not fixed:  # after two weeks it gets another chance
                continue
            seconds = past.get("seconds")  # only what was measured: a guess must not cost another large download
            (slow if seconds and seconds > PATIENCE[goal] and not fixed else steps).append((key, size))
    slow.sort(key=lambda step: expected(*step, known))  # too slow is still better than nothing
    if not steps + slow:  # everything failed once: perhaps other programs held the memory, so start again
        LEARNED.unlink(missing_ok=True)
        return [(key, MODELS.get(key, {}).get("sizes", (480,))[-1]) for key in models]
    return steps + slow


def helper_choice(key, ram):
    """H3 reads prompts with a very large language model. Its smaller versions save RAM on laptops."""
    if MODELS.get(key, {}).get("prompt") != "h3" or ram >= 60:
        return ""
    return "text_encoder=distilled_4b" if ram < 45 else "text_encoder=gguf_q4_k_m"
