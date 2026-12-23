"""Everything that has to be downloaded once. Safe to run again: finished parts are skipped."""
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import time
import urllib.error
import urllib.request
import zipfile

from . import ai, hardware, storyteller
from .common import MODELS, ROOT, RUNTIME, WINDOWS, Cancelled, StudioError, quiet_window, web

KOKORO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = [
    ("voices-v1.0.bin", KOKORO + "voices-v1.0.bin", 28214398, "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d", "voice styles"),
    ("kokoro-v1.0.onnx", KOKORO + "kokoro-v1.0.onnx", 325532387, "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5", "offline voice"),
    ("depth_anything_v2_vits_dynamic.onnx", "https://github.com/fabio-sim/Depth-Anything-ONNX/releases/download/v2.0.0/depth_anything_v2_vits_dynamic.onnx", 99092268,
     "46c4e8eeda3a27f34701831b6a2ec7753d7b38779b215acb5633424703deed8f", "camera moves"),
]
WANGP_COMMIT = "57dacc42903f0e7e7bff46c771edf6f232d5a801"  # the version this studio was built against
WANGP_REPO = "https://github.com/deepbeepmeep/WanGP"


def _never():
    return False


STORY = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/sherpa-onnx-supertonic-3-tts-int8-2026-05-11.tar.bz2", 128774318, "82fa96f91c4ef8abaae3a14a3f4153facf88bed821d1f7331cec2700f432c427")


def base_ready():
    return storyteller.installed() and all((MODELS / name).is_file() and (MODELS / name).stat().st_size == size for name, _, size, _, _ in FILES)


def base(tell, cancelled=_never):
    """The voices and the camera model: about 580 MB."""
    MODELS.mkdir(parents=True, exist_ok=True)
    total, before = sum(f[2] for f in FILES) + STORY[1], 0
    for name, url, size, digest, label in FILES:
        target = MODELS / name
        if not (target.is_file() and target.stat().st_size == size):
            download(url, target, size, digest, lambda got: tell(f"Downloading the {label} ({(before + got) / 1e6:.0f} of {total / 1e6:.0f} MB)", (before + got) / total), cancelled)
        before += size
    if not storyteller.installed():
        archive = MODELS / "storyteller.tar.bz2"
        download(*STORY[:1], archive, *STORY[1:], lambda got: tell(f"Downloading the storyteller voice ({(before + got) / 1e6:.0f} of {total / 1e6:.0f} MB)", (before + got) / total), cancelled)
        storyteller.FOLDER.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive) as bundle:
            for entry in bundle:  # only the expected files, only into their own folder
                name = entry.name.rsplit("/", 1)[-1]
                if entry.isfile() and name in storyteller.FILES:
                    draft = storyteller.FOLDER / (name + ".part")
                    with open(draft, "wb") as out:
                        shutil.copyfileobj(bundle.extractfile(entry), out)
                    draft.replace(storyteller.FOLDER / name)
        archive.unlink(missing_ok=True)
        if not storyteller.installed():
            raise StudioError("The storyteller voice could not be unpacked. Run setup again.")
    tell("Everything for videos is installed", 1.0)


def download(url, target, size, digest, tell, cancelled=_never):
    """Fetch a file. Continues where a broken download stopped and checks the result."""
    part = target.with_name(target.name + ".part")
    problem = None
    for attempt in range(6):
        have = part.stat().st_size if part.is_file() else 0
        if size and have > size:
            part.unlink()
            have = 0
        try:
            if not size or have < size:
                headers = {"User-Agent": "ReelStudio/2.2"}
                if have:
                    headers["Range"] = f"bytes={have}-"
                with web(urllib.request.Request(url, headers=headers), 60) as reply:
                    if have and reply.status != 206:
                        have = 0
                    with open(part, "ab" if have else "wb") as out:
                        while chunk := reply.read(1 << 18):
                            if cancelled():
                                raise Cancelled()
                            out.write(chunk)
                            have += len(chunk)
                            tell(have)
            if digest:
                check = hashlib.sha256()
                with open(part, "rb") as stream:
                    while chunk := stream.read(1 << 20):
                        check.update(chunk)
                if check.hexdigest() != digest:
                    if have >= size:
                        part.unlink()  # complete but damaged: start again
                    raise OSError("the download was incomplete or damaged")
            os.replace(part, target)
            return
        except (urllib.error.URLError, OSError) as exc:
            problem = exc
            time.sleep(min(2 ** attempt, 15))
    raise StudioError(f"{target.name} could not be downloaded ({problem}). Check the internet connection and try again: it continues where it stopped.")


# ---------------------------------------------------------------- AI engine

def ai_engine(tell, cancelled=_never):
    """Install WanGP with its own unattended installer, in its own folder and Python."""
    info = hardware.report()
    if not info["ai_possible"]:
        raise StudioError(info["ai_advice"])
    if ai.installed():
        tell("The AI video engine is installed", 1.0)
        return
    if hardware._driver(info["gpu"]) < hardware.DRIVER:  # found out now, not after a long download
        raise StudioError(f"Update the NVIDIA driver first. Version {info['gpu']['driver']} is installed, AI video needs {hardware.DRIVER} or newer: www.nvidia.com/drivers. Then start this again.")
    if info["free_disk_gb"] < info["ai_space_gb"]:
        raise StudioError(f"AI video needs about {info['ai_space_gb']} GB of free disk space here. This drive has {info['free_disk_gb']} GB.")
    uv = shutil.which("uv", path=str(RUNTIME) + os.pathsep + os.environ.get("PATH", ""))
    if not uv:
        raise StudioError("The installer tool uv is missing. Start the studio with its STUDIO file, which fetches it.")
    _fetch_wangp(tell, cancelled)
    tell("Installing the AI video engine. This downloads several GB and can take 15 to 60 minutes.", 0.1)
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
    env.update(PATH=str(RUNTIME) + os.pathsep + env.get("PATH", ""), PYTHONIOENCODING="utf-8", PYTHONUTF8="1",
               UV_PYTHON_INSTALL_DIR=str(RUNTIME / "python"), UV_CACHE_DIR=str(RUNTIME / "cache"), UV_HTTP_TIMEOUT="300")
    log_file = RUNTIME / "ai-install.log"
    generation = info["gpu"]["generation"]
    profile = "RTX_50" if generation >= 12 else "RTX_40" if generation >= 8.9 else "RTX_30" if generation >= 8 else "RTX_20"
    for attempt in (1, 2):
        code = _run([uv, "run", "--no-project", "--python", "3.11", "setup.py", "install", "--env", "uv", "--auto", "--profile", profile], env, log_file, tell, cancelled)
        if code == 0 and ai.python():
            break
        if attempt == 1:
            tell("The installation stopped. Trying once more: finished downloads are kept.", 0.1)
    else:
        lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
        tail = "\n".join([line.strip()[:220] for line in lines if "error" in line.lower() and "Traceback" not in line][-3:] or lines[-5:])
        raise StudioError(f"The AI video engine could not be installed. Everything else still works. From runtime/ai-install.log:\n{tail}")
    tell("Testing the AI video engine", 0.95)
    test = subprocess.run([str(ai.python()), "-c", "import torch;print(torch.cuda.is_available(), torch.__version__)"], capture_output=True, text=True, cwd=ai.WANGP, env=env, timeout=300, **quiet_window())
    if "True" not in test.stdout:
        raise StudioError(f"The AI engine is installed, but it cannot use the graphics card. Update the NVIDIA driver, restart and try again. ({(test.stdout + test.stderr).strip()[-200:]})")
    (ai.WANGP / ".ready").write_text(WANGP_COMMIT, encoding="utf-8")
    tell("The AI video engine is installed", 1.0)


def _fetch_wangp(tell, cancelled):
    if (ai.WANGP / "wgp.py").is_file():
        return
    tell("Downloading the AI video engine", 0.02)
    archive = RUNTIME / "wangp.zip"
    shutil.rmtree(ai.WANGP, ignore_errors=True)
    try:
        download(f"{WANGP_REPO}/archive/{WANGP_COMMIT}.zip", archive, 0, None, lambda got: tell(f"Downloading the AI video engine ({got / 1e6:.0f} MB)", 0.04), cancelled)
        unpacked = RUNTIME / "wangp.part"
        shutil.rmtree(unpacked, ignore_errors=True)
        with zipfile.ZipFile(archive) as bundle:
            for item in bundle.infolist():  # without the long top folder: Windows limits path lengths
                name = item.filename.split("/", 1)[1]
                target = (unpacked / name).resolve()
                if not name or item.is_dir() or unpacked.resolve() not in target.parents:
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(item) as source, open(target, "wb") as out:
                    shutil.copyfileobj(source, out)
        unpacked.rename(ai.WANGP)
    except (StudioError, zipfile.BadZipFile) as exc:
        if not shutil.which("git"):
            raise StudioError(f"The AI video engine could not be downloaded ({exc})") from exc
        ai.WANGP.mkdir(parents=True, exist_ok=True)
        for command in (["init", "-q"], ["fetch", "-q", "--depth", "1", WANGP_REPO, WANGP_COMMIT], ["checkout", "-q", "FETCH_HEAD"]):
            if subprocess.run(["git", "-C", str(ai.WANGP), *command], capture_output=True, **quiet_window()).returncode:
                shutil.rmtree(ai.WANGP, ignore_errors=True)
                raise StudioError("The AI video engine could not be downloaded. Check the internet connection and try again.") from exc
    finally:
        archive.unlink(missing_ok=True)


def _run(command, env, log_file, tell, cancelled):
    """Run the installer, passing its steps on. It never waits for typed answers."""
    with open(log_file, "ab") as log:
        start = log.tell()
        group = {} if WINDOWS else {"start_new_session": True}
        process = subprocess.Popen(command, cwd=ai.WANGP, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, **group, **quiet_window())
        began = time.monotonic()
        while process.poll() is None:
            if cancelled():
                if WINDOWS:
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True, **quiet_window())
                else:
                    os.killpg(process.pid, 15)
                process.wait()
                raise Cancelled()
            text = log_file.read_bytes()[start:].decode("utf-8", "replace")
            step = 3 if "[3/3]" in text else 2 if "[2/3]" in text else 1
            label = {1: "preparing Python", 2: "downloading PyTorch, the largest part", 3: "installing the remaining parts"}[step]
            minutes = int((time.monotonic() - began) / 60)
            tell(f"Installing the AI video engine: {label} ({minutes} min so far)", {1: 0.12, 2: 0.25, 3: 0.60}[step])
            time.sleep(2)
        return process.returncode


def status():
    from . import little, stage
    return {"base": base_ready(), "ai": ai.installed(), "stage": stage.installed(), "light": little.installed(), "light_clips": little.installed("clips")}


def write_agent_facts():
    """For the command line: everything an assistant needs to decide what to do next."""
    return json.dumps({"folder": str(ROOT), "installed": status(), "computer": hardware.report()}, indent=2)
