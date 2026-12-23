"""Runs inside WanGP's own Python. Reads a list of pictures or clips to make and reports as it goes.

Usage: python wangp_worker.py <WanGP folder> <jobs.json> <events.jsonl>"""
import json
import os
import sys
import time
import traceback
from pathlib import Path


def _allow_upscaling():
    """The video upscaler is a feature that WanGP's owner switches on in its settings. Here it is on for this run."""
    engine = sys.modules.get("wgp")
    section = getattr(engine, "server_config", {}).get("spatial_upsamplers", {}).get("flashvsr")
    if isinstance(section, dict) and not section.get("mode"):
        section["mode"] = 1


def main():
    root, jobs_file, events_file = (Path(a).resolve() for a in sys.argv[1:4])
    request = json.loads(jobs_file.read_text(encoding="utf-8"))
    stop_file = events_file.with_suffix(".stop")
    events = open(events_file, "a", encoding="utf-8")

    def tell(kind, **data):
        events.write(json.dumps({"kind": kind, **data}, ensure_ascii=False) + "\n")
        events.flush()

    os.chdir(root)
    sys.path[0] = str(root)
    sys.argv = [str(root / "wgp.py")]
    try:
        tell("loading")
        from shared.api import init
        session = init(root=root, output_dir=request["output"], console_isatty=False)
        tell("ready")
    except BaseException as exc:
        traceback.print_exc()
        tell("fatal", message=f"{type(exc).__name__}: {exc}"[:600])
        return 1
    for job in request["jobs"]:
        if stop_file.exists():
            break
        began = time.monotonic()
        tell("start", id=job["id"])
        try:
            if job.get("upscale"):  # a finished clip gets more detail; the clip itself stays untouched
                _allow_upscaling()
                running = session.submit_media_postprocessing(job["file"], spatial_upsampling=job["upscale"], seed=1234)
            else:
                running = session.submit_task(job["settings"])
            shown = None
            while not running.done:
                if stop_file.exists() and not running.cancel_requested:
                    running.cancel()
                event = running.events.get(timeout=0.5)
                if event is None or event.kind != "progress":
                    continue
                data = event.data
                state = (str(data.status or data.phase or ""), data.current_step, data.total_steps)
                if state != shown:
                    shown = state
                    tell("progress", id=job["id"], text=state[0][:160], step=state[1], steps=state[2])
            result = running.result()
            files = [str(Path(f).resolve()) for f in result.generated_files if str(f).lower().endswith(tuple(job["kinds"]))]
            if result.success and files:
                tell("done", id=job["id"], file=files[-1], seconds=round(time.monotonic() - began, 1))
            else:
                reason = "; ".join(str(getattr(e, "message", e)) for e in result.errors) or "nothing was returned"
                tell("failed", id=job["id"], message=reason[:600])
                if "out of memory" in reason.lower():  # the next ones would fail the same way
                    break
        except Exception as exc:
            traceback.print_exc()
            tell("failed", id=job["id"], message=f"{type(exc).__name__}: {exc}"[:600])
            if "out of memory" in str(exc).lower():
                break
    tell("finished")
    return 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)  # leaves at once, so all video memory is returned
