"""The app: a small web server that only this computer can reach."""
import json
import mimetypes
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import __version__, brains, create, hardware, install, library, little, motion, packs, parts, pipeline, plan as plans, projects, selftest, series, stage, voice, stories
from .common import FONTS, RUNTIME, WINDOWS, Cancelled, StudioError, save_settings, settings, write_json

PAGE = Path(__file__).parent / "web" / "index.html"
UPLOADS = RUNTIME / "uploads"
LARGEST_UPLOAD = 600 * 1024 * 1024
SECRETS = ("gemini_key", "nvidia_key", "sarvam_key", "pexels_key", "writer_key", "speech_key")  # never sent to the page
PLAIN_SETTINGS = ("stage_quality", "ai_model", "ai_goal", "accept_h3", "budget", "brain", "pictures", "clips", "review", "scene_sounds", "speech_url", "speech_model", "speech_voice", "writer_url", "writer_model", "build_parts", "silent_test")


def _uploaded(value):
    """The file behind an upload: name, and nothing else on this computer."""
    file = UPLOADS / Path(str(value).removeprefix("upload:")).name
    if not str(value).startswith("upload:") or not file.is_file():
        raise StudioError("A file is missing. Add it again.")
    return file


class Studio:
    """The one worker behind the app: jobs run one after another."""

    def __init__(self):
        self.lock = threading.Lock()
        self.jobs = []
        self._seq = 0
        self.wake = threading.Event()
        self.stop = threading.Event()
        self.look_around()
        threading.Thread(target=self._work, daemon=True).start()

    def look_around(self):
        """Which services are connected. Asked at the start and after a change in Settings."""
        self.computer = hardware.report()
        self.directors = [b.name for b in brains.available()]
        self.abilities = create.abilities()

    def jobs_snapshot(self):
        """Return a thread-safe copy of job metadata without callable work objects."""
        with self.lock:
            return [{k: v for k, v in j.items() if k != "work"} for j in self.jobs]

    def update_job(self, job_id, **changes):
        """Update a job by ID under lock so concurrent pruning is safe."""
        with self.lock:
            for job in self.jobs:
                if job["id"] == job_id:
                    job.update(changes)
                    return True
        return False

    def has_running_job(self, project):
        """Return True if the given project currently has a waiting or running job."""
        with self.lock:
            return any(j["project"] == project and j["state"] in ("waiting", "running") for j in self.jobs)

    def _project_folder(self, project):
        """Resolve an existing project directory; kept as a seam for deterministic concurrency tests."""
        return projects.find(project)

    def delete_project(self, project):
        """Atomically block deletion if the project has a waiting/running job, then remove its directory."""
        with self.lock:
            if any(j["project"] == project and j["state"] in ("waiting", "running") for j in self.jobs):
                raise StudioError("Stop the video first.")
            folder = self._project_folder(project)
            return shutil.rmtree(folder)

    def _enqueue(self, kind, label, make_work, project=None):
        with self.lock:
            # Resolve project-backed jobs under the same lock as delete_project().
            # Either enqueue wins and deletion is refused, or deletion wins and this
            # lookup rejects the job instead of queuing work for a deleted directory.
            if project is not None:
                self._project_folder(project)
            same = next((j for j in self.jobs if j["kind"] == kind and project and j["project"] == project and j["state"] in ("waiting", "running")), None)
            if same:
                return same["id"]
            self._seq += 1
            number = f"{time.time_ns()}-{self._seq}"
            work = make_work(number)
            self.jobs.append({"id": number, "kind": kind, "label": label, "project": project, "state": "waiting", "text": "Waiting", "part": 0.0, "error": None, "work": work})
        self.wake.set()
        return number

    def add(self, kind, label, work, project=None):
        return self._enqueue(kind, label, lambda _job_id: work, project)

    def _work(self):
        while True:
            self.wake.wait()
            self.wake.clear()
            while True:
                with self.lock:
                    job = next((j for j in self.jobs if j["state"] == "waiting"), None)
                    if not job:
                        break
                    job_id = job["id"]
                    work_fn = job["work"]
                    self.stop.clear()
                    job.update(state="running", text="Starting")

                def tell(text, part=0.0, job_id=job_id):
                    self.update_job(job_id, text=text, part=round(part, 4))

                try:
                    work_fn(tell, self.stop.is_set)
                    self.update_job(job_id, state="done", part=1.0)
                except Cancelled:
                    self.update_job(job_id, state="stopped", text="Stopped")
                except StudioError as exc:
                    self.update_job(job_id, state="failed", error=str(exc))
                except Exception as exc:
                    traceback.print_exc()
                    self.update_job(job_id, state="failed", error=f"Something unexpected went wrong ({type(exc).__name__}: {exc}). The window behind the app shows the details.")
                with self.lock:
                    # Keep ALL waiting/running jobs; prune only completed-job history to the latest 12 finished records.
                    active = [j for j in self.jobs if j["state"] in ("waiting", "running")]
                    finished = [j for j in self.jobs if j["state"] not in ("waiting", "running")][-12:]
                    active_ids = {j["id"] for j in active}
                    keep_ids = active_ids | {j["id"] for j in finished}
                    self.jobs[:] = [j for j in self.jobs if j["id"] in keep_ids]

    def cancel(self, number):
        with self.lock:
            for job in self.jobs:
                if job["id"] == number:
                    if job["state"] == "waiting":
                        job.update(state="stopped", text="Stopped")
                    elif job["state"] == "running":
                        job["text"] = "Stopping"
                        self.stop.set()

    # ------------------------------------------------------------- jobs

    def prepare(self):
        def work(tell, stopped):
            install.base(tell, stopped)
            if not projects.listing():
                self.render(projects.sample())
        self.add("setup", "Getting ready", work)

    def render(self, folder):
        def work(tell, stopped):
            install.base(lambda text, part: tell(text, 0), stopped)
            write_json(folder / "result.json", pipeline.make(folder, tell, stopped))
            self.computer = hardware.report()  # it may have learned how fast this computer is
        return self.add("video", "Making your video", work, folder.name)

    def draw(self, folder):
        """Only the pictures, to look at before the video is made."""
        return self.add("pictures", "Creating the pictures", lambda tell, stopped: pipeline.storyboard(folder, tell, stopped), folder.name)

    def _options(self, data):
        options = {k: data.get(k) for k in ("idea", "language", "seconds", "shape", "use", "wish", "voice", "look", "music", "answer", "mix", "captions", "letters", "genres", "concept", "closing", "tempo", "world", "pack", "series")}
        brand = {k: str(v or "")[:70] for k, v in (data.get("brand") or {}).items() if k in ("name", "tagline", "contact", "color")}
        options.update(photos=[_uploaded(f) for f in (data.get("photos") or [])[:12]], reference=_uploaded(data["reference"]) if data.get("reference") else None, brand=dict(brand))
        if data.get("logo"):
            options["brand"]["logo"] = str(_uploaded(data["logo"]))
        return options, brand

    def create(self, data):
        """An idea, photos or both become a video."""
        options, brand = self._options(data)
        if not self.directors:
            self.look_around()
        save_settings(brand=brand)

        def make_work(job_id):
            def work(tell, stopped):
                folder = create.from_idea(options, tell, stopped)
                self.update_job(job_id, project=folder.name)
                (self.draw if data.get("hold") else self.render)(folder)
            return work
        number = self._enqueue("plan", "Planning your video", make_work)
        return {"job": number}

    def change(self, data):
        folder = projects.find(data["project"])

        def work(tell, stopped):
            create.change(folder, data.get("wish"), data.get("scene"), tell, stopped)
            (self.draw if data.get("hold") else self.render)(folder)
        return {"job": self.add("change", "Planning the change", work, folder.name), "project": folder.name}

    def bring(self, data):
        """Add downloaded 3D models: a .zip with a whole pack, or single .glb files."""
        file = _uploaded(data["file"])
        if file.suffix.lower() == ".glb":                         # the model is called what its file was called
            folder = UPLOADS / f"models-{file.stem}"
            folder.mkdir()
            file = file.replace(folder / f"{re.sub(r'[^A-Za-z0-9 _-]+', '', Path(str(data.get('name') or '')).stem)[:60] or 'model'}.glb")

        def make_work(job_id):
            def work(tell, stopped):
                try:
                    result = library.bring(file, tell, stopped, licence="CC0, said by the person who added it" if data.get("free") else "", source=str(data.get("name") or "")[:120])
                finally:
                    file.unlink(missing_ok=True)
                    if file.suffix.lower() == ".glb":
                        shutil.rmtree(file.parent, ignore_errors=True)
                self.update_job(job_id, text=library.told(result))
            return work
        number = self._enqueue("models", "Adding 3D models", make_work)
        return {"job": number}

    def new_series(self, data):
        folder = projects.find(data["project"])
        plan = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
        name = series.name_of(data.get("name"))
        series.start(name, plan)
        plan["series"] = name
        write_json(folder / "plan.json", plan)
        return {"series": name}

    def install_stage(self):
        self.add("ai", "Installing the 3D studio", stage.install)

    def install_light(self, clips):
        self.add("ai", "Adding AI pictures" if not clips else "Adding AI pictures and clips", lambda tell, stopped: little.install(tell, stopped, clips))

    def install_ai(self):
        self.add("ai", "Adding AI video", install.ai_engine)

    # ------------------------------------------------------------ state

    def state(self):
        values = settings()
        stage.refresh()  # parts may have been added while the app is open
        return {
            "version": __version__, "installed": install.status(), "computer": self.computer,
            "jobs": self.jobs_snapshot(),
            "videos": projects.listing(),
            "voices": {language: [{"id": i, "name": n, "maker": m} for i, n, _, m in voice.catalog(language)] for language in plans.LANGUAGES},
            "directors": self.directors, "abilities": self.abilities,
            "stage": {"places": list(stage.PLACES), "times": stage.TIMES, "lights": list(stage.LIGHTS), "shots": stage.SHOTS, "faces": stage.FACES, "poses": stage.POSES, "moves": stage.MOVES, "people": list(stage.PEOPLE), "films": {n: bool(f.get("TEXT")) for n, f in stage.FILMS.items()}, "colours": stage.COLOURS},
            "packs": [{"id": k, "name": p["name"]} for k, p in packs.load().items()], "series": [{"id": k, "title": t} for k, t in series.names().items()], "parts": len(parts.load()[0]),
            "genres": [{"id": key, "name": value[0]} for key, value in stories.GENRES.items()], "models": [{"id": key, **model, "fits": key in self.computer["ai_models"]} for key, model in hardware.MODELS.items()],
            "settings": {**{k: values[k] for k in PLAIN_SETTINGS + ("brand",)}, "saved": [k for k in SECRETS if values[k]] + [f"{n}_key" for n in ("gemini", "nvidia", "sarvam") if brains.key(n)]},
        }

    def save(self, raw, name=None, hold=False):
        """Store a plan from the app and start the video, or only its pictures. New files come from the upload folder."""
        folder = projects.find(name) if name else projects.new_folder(str(raw.get("title") or "video"))
        try:
            media = folder / "media"
            media.mkdir(exist_ok=True)

            def settle(value):
                if not isinstance(value, str) or not value.startswith("upload:"):
                    if value and Path(value).is_absolute():
                        raise StudioError("Add files through the app.")
                    return value
                source = _uploaded(value)
                shutil.copyfile(source, media / source.name)
                return f"media/{source.name}"

            for scene in raw.get("scenes", []):
                for part in ("media", "recording"):
                    if scene.get(part):
                        scene[part] = settle(scene[part])
                if scene.get("references"):
                    scene["references"] = [settle(r) for r in scene["references"]]
            brand = raw.get("brand") or {}
            brand["logo"] = settle(brand.get("logo"))
            raw["music"] = settle(raw.get("music"))
            if isinstance(raw.get("idea"), dict):
                raw["idea"].pop("notes", None)
            plans.check(raw, folder)
        except BaseException:
            if not name:
                shutil.rmtree(folder, ignore_errors=True)
            raise
        write_json(folder / "plan.json", raw)
        save_settings(brand={k: brand.get(k) or "" for k in ("name", "tagline", "contact", "color")})
        return {"project": folder.name, "job": (self.draw if hold else self.render)(folder)}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    studio = None

    def log_message(self, *_):
        pass

    # Only pages served from this computer may talk to the app.
    def _trusted(self, changing):
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        return host in ("127.0.0.1", "localhost") and (not changing or self.headers.get("X-Studio") == "1")

    def _send(self, code, body, kind="application/json; charset=utf-8", extra=None):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", (extra or {}).pop("Cache-Control", "no-store"))
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _answer(self, work):
        try:
            self._send(200, work() or {})
        except StudioError as exc:
            self._send(400, {"error": str(exc)})
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            traceback.print_exc()
            self._send(400, {"error": f"The app sent something unexpected ({exc})."})

    def do_GET(self):
        if not self._trusted(False):
            return self._send(403, {"error": "Not allowed."})
        address = urllib.parse.urlsplit(self.path)
        parts = [urllib.parse.unquote(p) for p in address.path.strip("/").split("/")]
        if address.path == "/":
            return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        if parts[0] == "fonts" and len(parts) == 2 and re.fullmatch(r"Anek[A-Za-z]+-(ExtraBold|SemiBold)\.ttf", parts[1]) and (FONTS / parts[1]).is_file():
            return self._send(200, (FONTS / parts[1]).read_bytes(), "font/ttf", {"Cache-Control": "max-age=86400"})
        if address.path == "/api/state":
            return self._answer(self.studio.state)
        if parts[:2] == ["api", "plan"] and len(parts) == 3:
            return self._answer(lambda: _plan(projects.find(parts[2])))
        if parts[0] == "files" and len(parts) in (3, 4, 5):  # five for cache/stage-…/base.png, the pictures of the 3D studio
            try:
                folder = projects.find(parts[1])
            except StudioError:
                return self._send(404, {"error": "Not found."})
            file = folder.joinpath(*parts[2:]).resolve()
            if folder in file.parents and file.is_file():
                return self._file(file, "download" in address.query)
        return self._send(404, {"error": "Not found."})

    do_HEAD = do_GET

    def _file(self, file, download):
        size = file.stat().st_size
        start, end, code = 0, size - 1, 200
        wanted = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if wanted and (wanted[1] or wanted[2]):
            start = int(wanted[1]) if wanted[1] else max(size - int(wanted[2]), 0)
            end = min(int(wanted[2]), size - 1) if wanted[1] and wanted[2] else size - 1
            if start > end:
                return self._send(416, {"error": "Out of range."}, extra={"Content-Range": f"bytes */{size}"})
            code = 206
        self.send_response(code)
        self.send_header("Content-Type", mimetypes.guess_type(file.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-cache")
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        if download:
            name = urllib.parse.quote(f"{file.parent.name.split('-', 2)[-1]}{file.suffix}")
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{name}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(file, "rb") as stream:
            stream.seek(start)
            left = end - start + 1
            try:
                while left > 0 and (chunk := stream.read(min(left, 1 << 18))):
                    self.wfile.write(chunk)
                    left -= len(chunk)
            except ConnectionError:  # the browser moved on, for example after a jump in the video
                self.close_connection = True

    def do_POST(self):
        try:
            length = _parse_post_length(self.headers, LARGEST_UPLOAD)
        except StudioError as exc:
            self.close_connection = True
            return self._send(400, {"error": str(exc)})
        if not self._trusted(True):
            self.close_connection = True
            return self._send(403, {"error": "Not allowed."})
        address = urllib.parse.urlsplit(self.path)
        studio = self.studio
        if address.path == "/api/upload":
            return self._answer(lambda: self._receive(urllib.parse.parse_qs(address.query).get("name", ["photo"])[0], length))
        body = self.rfile.read(length)

        def work():
            data = json.loads(body or b"{}")
            name = address.path
            if name == "/api/save":
                return studio.save(data["plan"], data.get("project"), bool(data.get("hold")))
            if name == "/api/create":
                return studio.create(data)
            if name == "/api/ideas":
                return {"ideas": create.ideas(studio._options(data)[0])}
            if name == "/api/request":
                return {"text": create.request_text(studio._options(data)[0])}
            if name == "/api/change":
                return studio.change(data)
            if name == "/api/undo":
                folder = projects.find(data["project"])
                create.undo(folder)
                return {"project": folder.name, "job": studio.render(folder)}
            if name == "/api/again":
                return {"project": data["project"], "job": studio.render(projects.find(data["project"]))}
            if name == "/api/delete":
                return studio.delete_project(data["project"])
            if name == "/api/cancel":
                return studio.cancel(data["id"])
            if name == "/api/models":
                return studio.bring(data)
            if name == "/api/series":
                return studio.new_series(data)
            if name == "/api/install-3d":
                return studio.install_stage()
            if name == "/api/install-light":
                return studio.install_light(bool(data.get("clips")))
            if name == "/api/install-ai":
                return studio.install_ai()
            if name == "/api/test-key":
                if data.get("name") not in ("gemini", "nvidia", "sarvam"):
                    raise StudioError("This key cannot be tested.")
                return {"text": brains.test(data["name"], str(data.get("key") or "").strip() or brains.key(data["name"]))}
            if name == "/api/selftest":
                return {"results": selftest.run()}
            if name == "/api/settings":
                return _change_settings(studio, data)
            if name == "/api/open":
                return _show(projects.find(data["project"]))
            raise StudioError("The app asked for something unknown. Reload the page.")

        self._answer(work)

    def _receive(self, name, length):
        suffix = Path(name).suffix.lower()
        try:
            if suffix not in plans.IMAGES | plans.VIDEOS | plans.SOUNDS | {".zip", ".glb"}:
                raise StudioError(f"{name}: this kind of file is not supported. Use JPG, PNG, WEBP, MP4 or MOV, and .zip or .glb for 3D models.")
            UPLOADS.mkdir(parents=True, exist_ok=True)
            target = UPLOADS / f"{time.time_ns()}{suffix}"
            left = length
            with open(target, "wb") as out:
                while left > 0:
                    chunk = self.rfile.read(min(left, 1 << 18))
                    if not chunk:
                        break
                    out.write(chunk)
                    left -= len(chunk)
        except StudioError:
            self.close_connection = True
            raise
        if left:
            target.unlink()
            raise StudioError(f"{name} did not arrive completely. Add it again.")
        if suffix in plans.IMAGES:
            try:
                motion.load_photo(target)
            except StudioError as exc:
                target.unlink()
                raise StudioError(str(exc).replace(target.name, name)) from exc
        return {"file": target.name}


def _parse_post_length(headers, max_bytes=LARGEST_UPLOAD):
    """Strictly validate HTTP POST framing headers and return Content-Length as int."""
    if headers.get_all("Transfer-Encoding"):
        raise StudioError("Unsupported Transfer-Encoding header.")
    values = headers.get_all("Content-Length")
    if not values or len(values) != 1:
        raise StudioError("Missing or duplicate Content-Length header.")
    raw = values[0]
    if not isinstance(raw, str) or not re.fullmatch(r"[0-9]+", raw):
        raise StudioError("Invalid Content-Length header.")
    # Bound digits BEFORE calling int() so >4300-digit headers never hit Python 3.11's ValueError limit.
    norm = raw.lstrip("0") or "0"
    max_str = str(max_bytes)
    if len(norm) > len(max_str) or (len(norm) == len(max_str) and norm > max_str):
        raise StudioError(f"The file is larger than {max_bytes // (1024 * 1024)} MB.")
    return int(norm)


def _plan(folder):
    """The plan with what each scene shows now, for the editor."""
    file = folder / "story.json"
    story = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {"scenes": [], "notes": []}
    return {"plan": json.loads((folder / "plan.json").read_text(encoding="utf-8")), "story": story["scenes"], "notes": story["notes"],
            "can_undo": (folder / "plan.before.json").is_file()}


def _change_settings(studio, data):
    known = settings()
    changes = {}
    for name, value in data.items():
        if name in SECRETS or name in PLAIN_SETTINGS:
            if name == "budget":
                value = min(max(float(value or 0), 0.0), 50.0)
            elif name in ("review", "accept_h3", "scene_sounds", "build_parts", "silent_test"):
                value = bool(value)
            else:
                value = str(value).strip()
            if name in ("speech_url", "writer_url") and value and not re.match(r"https?://", value):
                raise StudioError("An address must start with http:// or https://")
            if name in ("speech_url", "writer_url") and value != known[name]:  # a saved key never travels to a new address
                changes.setdefault(name.replace("_url", "_key"), "")
            changes[name] = value
    changes.update({k: str(v).strip() for k, v in data.items() if k in SECRETS and v})
    save_settings(**changes)
    studio.look_around()


def _show(folder):
    """Open the video's folder in the computer's own file window."""
    command = ["explorer", str(folder)] if WINDOWS else ["open", str(folder)] if sys.platform == "darwin" else ["xdg-open", str(folder)]
    try:
        subprocess.Popen(command)
    except OSError as exc:
        raise StudioError(f"The folder is {folder}") from exc


class Server(ThreadingHTTPServer):
    allow_reuse_address = not WINDOWS
    daemon_threads = True

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):  # a browser that closes a connection is not news
            super().handle_error(request, client_address)


def serve(port, browser):
    for candidate in range(port, port + 20):
        try:
            server = Server(("127.0.0.1", candidate), Handler)
            break
        except OSError:
            continue
    else:
        raise StudioError(f"No free port between {port} and {port + 19}. Close other copies of the studio and try again.")
    shutil.rmtree(UPLOADS, ignore_errors=True)
    Handler.studio = Studio()
    Handler.studio.prepare()
    address = f"http://127.0.0.1:{server.server_port}"
    print(f"\n  Reel Studio is running at {address}\n  Keep this window open. Close it to stop the studio.\n", flush=True)
    if browser:
        threading.Timer(0.6, webbrowser.open, [address]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        Handler.studio.stop.set()  # lets a running AI clip close and return the graphics card
        time.sleep(0.5)
    return 0
