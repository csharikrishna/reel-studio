"""Renders scenes with Blender. The studio starts this with Blender's own Python and reads its lines.

  python worker.py job.json      each finished scene is one line of JSON on the output
  python worker.py --look        which device renders here"""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
_say = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
os.dup2(2, 1)  # Blender's own messages go to the log

import bpy  # noqa: E402


def say(**news):
    _say.write(json.dumps(news) + "\n")
    _say.flush()


def device(scene, wish="auto"):
    """The fastest way to render on this computer: graphics card first, processor last."""
    settings = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI") if wish == "auto" else () if wish == "CPU" else (wish,):
        try:
            settings.compute_device_type = kind
            settings.refresh_devices()
        except (TypeError, RuntimeError):
            continue
        cards = [d for d in settings.devices if d.type == kind]
        if cards:
            for d in settings.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            return kind, cards[0].name
    scene.cycles.device = "CPU"
    return "CPU", f"{os.cpu_count()} threads"


def main():
    if not bpy.context.preferences.addons.get("cycles"):
        import addon_utils
        addon_utils.enable("cycles", default_set=True)
    if sys.argv[1] == "--look":
        kind, name = device(bpy.context.scene)
        return say(device=kind, name=name, version=bpy.app.version_string)
    from blender import extra, scene as scenes
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    extra.load(job.get("parts") or {})
    if job.get("measure"):
        from blender import model, recipe
        for one in job["measure"]:
            try:
                say(measured=one["id"], **(recipe.measure(one["recipe"], one["height"]) if one.get("recipe") else model.measure(one["file"], one["height"], one["widest"])))
            except Exception as fault:
                say(measured=one["id"], failed_because=f"{type(fault).__name__}: {str(fault)[:200]}")
        return
    if job.get("check"):
        from blender import check
        for one in job["check"]:
            boxes = None if "name" in one else {}
            try:
                wrong = check.part(one["name"], one["kind"], one["facts"]) if "name" in one else check.story(one["form"], one["cast"], job["width"], job["height"], boxes_out=boxes)
            except Exception as fault:
                import traceback
                traceback.print_exc()
                line = [f"line {t.lineno} of {Path(t.filename).name}" for t in traceback.extract_tb(fault.__traceback__)][-1]
                wrong = [f"{type(fault).__name__}: {str(fault)[:300]} ({line})"]
            say(checked=one["id"], wrong=wrong, **({"boxes": boxes} if boxes else {}))
        return
    engine = job.get("engine", "cycles")
    for shot in job["shots"]:
        began = time.monotonic()
        if engine == "cycles" and not bpy.context.preferences.addons.get("cycles"):
            import addon_utils
            addon_utils.enable("cycles", default_set=True)
        try:
            built = (scenes.Film if shot["form"].get("film") else scenes.Scene)(shot["form"], job["cast"], job["width"], job["height"])
            built._render_setup(engine)
            if engine == "eevee":
                kind, name = "EEVEE", "GPU/OpenGL"
            else:
                kind, name = device(built.scene, job.get("device", "auto"))
                built.scene.cycles.denoising_use_gpu = kind != "CPU"
            if job.get("still"):
                built.still(shot["folder"], job["samples"], **({"at": shot["at"]} if "at" in shot else {}))
                say(done=shot["id"], seconds=round(time.monotonic() - began, 1), device=kind, name=name)
                continue
            result = built.film(shot["folder"], job["samples"], lambda: say(step=shot["id"]))
            (Path(shot["folder"]) / "scene.json").write_text(json.dumps(result), encoding="utf-8")
            say(done=shot["id"], seconds=round(time.monotonic() - began, 1), device=kind, name=name)
        except MemoryError:
            raise
        except Exception as fault:  # one odd scene must not cost the others
            import traceback
            traceback.print_exc()
            say(failed=shot["id"], reason=f"{type(fault).__name__}: {str(fault)[:300]}")


if __name__ == "__main__":
    main()
