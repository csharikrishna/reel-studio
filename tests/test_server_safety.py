"""Deterministic thread-safety and HTTP POST framing tests for studio.server."""
import http.client
import json
import sys
import threading
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from studio import server
from studio.common import Cancelled, StudioError


def _make_studio_stub():
    """Create a Studio instance without running hardware probes or background worker."""
    st = server.Studio.__new__(server.Studio)
    st.lock = threading.Lock()
    st.jobs = []
    st._seq = 0
    st.wake = threading.Event()
    st.stop = threading.Event()
    st.computer = {"ai_models": []}
    st.directors = []
    st.abilities = {}
    # Tests use synthetic project identifiers unless a test overrides this resolver.
    st._project_folder = lambda _project: Path.cwd()
    return st


def _headers(pairs):
    msg = Message()
    for k, v in pairs:
        msg.add_header(k, v)
    return msg


class TestStudioJobsSafety(unittest.TestCase):
    def test_concurrent_add_all_unique(self):
        st = _make_studio_stub()
        threads = 10
        per_thread = 5
        barrier = threading.Barrier(threads)
        ids = []
        ids_lock = threading.Lock()

        def worker(idx):
            barrier.wait()
            local = []
            for j in range(per_thread):
                jid = st.add("plan", f"job-{idx}-{j}", lambda tell, stopped: None)
                local.append(jid)
            with ids_lock:
                ids.extend(local)

        ts = [threading.Thread(target=worker, args=(i,)) for i in range(threads)]
        for t in ts:
            t.start()
        for t in ts:
            t.join(timeout=5)

        self.assertEqual(len(ids), threads * per_thread)
        self.assertEqual(len(set(ids)), threads * per_thread)
        snap = st.jobs_snapshot()
        self.assertEqual(len(snap), threads * per_thread)
        for item in snap:
            self.assertNotIn("work", item)

    def test_duplicate_suppression_for_same_kind_and_project(self):
        st = _make_studio_stub()
        barrier = threading.Barrier(6)
        returned = []
        ret_lock = threading.Lock()

        def submit():
            barrier.wait()
            jid = st.add("video", "make", lambda tell, stopped: None, project="proj-a")
            with ret_lock:
                returned.append(jid)

        ts = [threading.Thread(target=submit) for _ in range(6)]
        for t in ts:
            t.start()
        for t in ts:
            t.join(timeout=5)

        self.assertEqual(len(set(returned)), 1)
        self.assertEqual(len(st.jobs_snapshot()), 1)

    def test_snapshot_during_progress_completion_and_pruning(self):
        st = _make_studio_stub()
        started = threading.Event()
        release = threading.Event()
        errors = []
        stop_reader = threading.Event()

        def reader():
            while not stop_reader.is_set():
                try:
                    snap = st.jobs_snapshot()
                    for item in snap:
                        _ = (item["id"], item["state"], item["text"], item["part"], item["project"])
                except Exception as exc:  # pragma: no cover
                    errors.append(exc)

        rt = threading.Thread(target=reader)
        rt.start()

        wt = threading.Thread(target=st._work, daemon=True)
        wt.start()

        def gated_work(tell, stopped):
            tell("Working", 0.5)
            started.set()
            release.wait(timeout=5)

        first_id = st.add("video", "first", gated_work, project="p0")
        self.assertTrue(started.wait(timeout=5))
        self.assertTrue(st.has_running_job("p0"))
        release.set()

        # Enqueue enough jobs to trigger pruning (keep last 12).
        all_ids = [first_id]
        done_event = threading.Event()
        for i in range(1, 20):
            is_last = i == 19

            def noop(tell, stopped, is_last=is_last, i=i):
                tell(f"step-{i}", 0.25)
                if is_last:
                    done_event.set()

            all_ids.append(st.add("video", f"j-{i}", noop, project=f"p{i}"))

        self.assertTrue(done_event.wait(timeout=5))
        # Wait briefly for last job state update + prune.
        for _ in range(50):
            snap = st.jobs_snapshot()
            if len(snap) <= 12 and snap[-1]["state"] == "done":
                break
            threading.Event().wait(0.01)

        stop_reader.set()
        rt.join(timeout=5)
        self.assertEqual(errors, [])
        self.assertLessEqual(len(st.jobs_snapshot()), 12)
        # Updating a pruned job ID must be a safe no-op returning False.
        self.assertFalse(st.update_job(first_id, text="late"))

    def test_cancel_waiting_and_running(self):
        st = _make_studio_stub()
        running_started = threading.Event()
        running_stop_seen = threading.Event()
        wt = threading.Thread(target=st._work, daemon=True)
        wt.start()

        def long_job(tell, stopped):
            running_started.set()
            while not stopped():
                threading.Event().wait(0.01)
            running_stop_seen.set()
            raise Cancelled("stopped")

        run_id = st.add("video", "run", long_job, project="run-p")
        self.assertTrue(running_started.wait(timeout=5))
        wait_id = st.add("video", "wait", lambda tell, stopped: None, project="wait-p")

        st.cancel(wait_id)
        st.cancel(run_id)
        self.assertTrue(running_stop_seen.wait(timeout=5))
        for _ in range(50):
            snap = {j["id"]: j for j in st.jobs_snapshot()}
            if snap[run_id]["state"] == "stopped":
                break
            threading.Event().wait(0.01)

        self.assertEqual(snap[wait_id]["state"], "stopped")
        self.assertEqual(snap[run_id]["state"], "stopped")

    def test_concurrent_project_and_text_updates_via_enqueue(self):
        st = _make_studio_stub()
        barrier = threading.Barrier(2)
        done = threading.Event()
        count = 0
        count_lock = threading.Lock()

        def make_work(job_id):
            def work(tell, stopped):
                nonlocal count
                barrier.wait(timeout=5)
                ok_p = st.update_job(job_id, project=f"proj-{job_id}")
                ok_t = st.update_job(job_id, text=f"text-{job_id}")
                self.assertTrue(ok_p)
                self.assertTrue(ok_t)
                with count_lock:
                    count += 1
                    if count == 2:
                        done.set()
            return work

        id1 = st._enqueue("plan", "a", make_work)
        id2 = st._enqueue("models", "b", make_work)
        # Run both work callables directly on separate threads to test immediate race.
        with st.lock:
            w1 = next(j["work"] for j in st.jobs if j["id"] == id1)
            w2 = next(j["work"] for j in st.jobs if j["id"] == id2)
        t1 = threading.Thread(target=w1, args=(lambda *_: None, lambda: False))
        t2 = threading.Thread(target=w2, args=(lambda *_: None, lambda: False))
        t1.start()
        t2.start()
        t1.join(timeout=5)
        t2.join(timeout=5)
        self.assertTrue(done.is_set())

        snap = {j["id"]: j for j in st.jobs_snapshot()}
        self.assertEqual(snap[id1]["project"], f"proj-{id1}")
        self.assertEqual(snap[id1]["text"], f"text-{id1}")
        self.assertEqual(snap[id2]["project"], f"proj-{id2}")
        self.assertEqual(snap[id2]["text"], f"text-{id2}")

    def test_delete_blocks_waiting_job_and_pruning_keeps_pending_work(self):
        st = _make_studio_stub()
        st.add("video", "queued", lambda tell, stopped: None, project="queued-proj")
        self.assertTrue(st.has_running_job("queued-proj"))
        with self.assertRaises(StudioError):
            st.delete_project("queued-proj")

        # Enqueue 18 waiting jobs while job 0 runs; pruning must NOT drop any pending job.
        import time
        st2 = _make_studio_stub()
        ran = []
        gate = threading.Event()

        def first_job(tell, stopped):
            gate.wait(timeout=5)
            ran.append(0)

        st2.add("video", "j0", first_job)
        for i in range(1, 19):
            st2.add("video", f"j{i}", lambda tell, stopped, idx=i: ran.append(idx))
        worker = threading.Thread(target=st2._work, daemon=True)
        worker.start()
        # Let job 0 enter running, then release it.
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and not any(j["state"] == "running" for j in st2.jobs_snapshot()):
            time.sleep(0.01)
        gate.set()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and len(ran) < 19:
            time.sleep(0.01)
        self.assertEqual(sorted(ran), list(range(19)), f"Expected all 19 jobs to execute, got {len(ran)}")
        finished = [j for j in st2.jobs_snapshot() if j["state"] == "done"]
        self.assertLessEqual(len(finished), 12)

    def test_delete_and_enqueue_are_serialized_for_project(self):
        # Both operations share Studio.lock. The winner determines the only valid outcome:
        # enqueue wins -> delete is refused; delete wins -> enqueue sees no project.
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "project-a"
            folder.mkdir()
            project = folder.name
            st = _make_studio_stub()
            start = threading.Barrier(3)
            outcomes = {}

            def find_project(name):
                if name != project or not folder.is_dir():
                    raise StudioError("Project no longer exists.")
                return folder

            def enqueue():
                start.wait(timeout=5)
                try:
                    job_id = st.add("video", "queued", lambda tell, stopped: None, project=project)
                    outcomes["enqueue"] = ("accepted", job_id)
                except StudioError:
                    outcomes["enqueue"] = ("rejected", None)

            def delete():
                start.wait(timeout=5)
                try:
                    st.delete_project(project)
                    outcomes["delete"] = "deleted"
                except StudioError:
                    outcomes["delete"] = "blocked"

            st._project_folder = find_project
            threads = [threading.Thread(target=enqueue), threading.Thread(target=delete)]
            for thread in threads:
                thread.start()
            start.wait(timeout=5)
            for thread in threads:
                thread.join(timeout=5)
                self.assertFalse(thread.is_alive(), "delete/enqueue race thread did not finish")

            self.assertIn(outcomes["delete"], ("deleted", "blocked"))
            self.assertIn(outcomes["enqueue"][0], ("accepted", "rejected"))
            if outcomes["delete"] == "deleted":
                self.assertEqual(outcomes["enqueue"][0], "rejected")
                self.assertFalse(folder.exists())
                self.assertEqual(st.jobs_snapshot(), [])
            else:
                self.assertEqual(outcomes["enqueue"][0], "accepted")
                self.assertTrue(folder.is_dir())
                self.assertTrue(st.has_running_job(project))

    def test_delete_endpoint_blocks_running_job_under_lock(self):
        st = _make_studio_stub()
        jid = st.add("video", "busy", lambda tell, stopped: None, project="busy-proj")
        st.update_job(jid, state="running")
        self.assertTrue(st.has_running_job("busy-proj"))
        self.assertFalse(st.has_running_job("idle-proj"))

        httpd = server.Server(("127.0.0.1", 0), server.Handler)
        old_studio = server.Handler.studio
        server.Handler.studio = st
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            body = json.dumps({"project": "busy-proj"}).encode("utf-8")
            conn = http.client.HTTPConnection("127.0.0.1", httpd.server_port, timeout=5)
            conn.request("POST", "/api/delete", body=body, headers={
                "Host": f"127.0.0.1:{httpd.server_port}",
                "X-Studio": "1",
                "Content-Type": "application/json",
                "Content-Length": str(len(body)),
            })
            resp = conn.getresponse()
            data = json.loads(resp.read().decode("utf-8"))
            conn.close()
            self.assertEqual(resp.status, 400)
            self.assertIn("Stop the video first", data["error"])
        finally:
            server.Handler.studio = old_studio
            httpd.shutdown()
            httpd.server_close()


class TestStrictContentLength(unittest.TestCase):
    def test_parse_post_length_table(self):
        invalid_cases = [
            ("missing", []),
            ("empty", [("Content-Length", "")]),
            ("alpha", [("Content-Length", "abc")]),
            ("negative", [("Content-Length", "-1")]),
            ("plus_sign", [("Content-Length", "+1")]),
            ("float", [("Content-Length", "1.5")]),
            ("underscore", [("Content-Length", "1_0")]),
            ("non_ascii_digits", [("Content-Length", "\u0661\u0660")]),
            ("leading_space", [("Content-Length", " 10")]),
            ("trailing_space", [("Content-Length", "10 ")]),
            ("duplicate_same", [("Content-Length", "10"), ("Content-Length", "10")]),
            ("conflicting", [("Content-Length", "10"), ("Content-Length", "20")]),
            ("transfer_encoding", [("Transfer-Encoding", "chunked"), ("Content-Length", "0")]),
            ("transfer_encoding_only", [("Transfer-Encoding", "chunked")]),
            ("over_limit", [("Content-Length", str(server.LARGEST_UPLOAD + 1))]),
            ("huge_5000_digits", [("Content-Length", "9" * 5000)]),
        ]
        for name, pairs in invalid_cases:
            with self.subTest(case=name):
                with self.assertRaises(StudioError):
                    server._parse_post_length(_headers(pairs))

        valid_cases = [
            ("zero", [("Content-Length", "0")], 0),
            ("hundred", [("Content-Length", "100")], 100),
            ("leading_zeros_5000", [("Content-Length", "0" * 4997 + "100")], 100),
            ("exact_limit", [("Content-Length", str(server.LARGEST_UPLOAD))], server.LARGEST_UPLOAD),
        ]
        for name, pairs, expected in valid_cases:
            with self.subTest(case=name):
                self.assertEqual(server._parse_post_length(_headers(pairs)), expected)

    def test_do_post_rejects_bad_framing_with_400_and_accepts_zero(self):
        st = _make_studio_stub()
        httpd = server.Server(("127.0.0.1", 0), server.Handler)
        old_studio = server.Handler.studio
        server.Handler.studio = st
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            bad_requests = [
                ("missing", ""),
                ("alpha", "Content-Length: abc\r\n"),
                ("negative", "Content-Length: -1\r\n"),
                ("plus", "Content-Length: +1\r\n"),
                ("float", "Content-Length: 1.5\r\n"),
                ("underscore", "Content-Length: 1_0\r\n"),
                ("duplicate", "Content-Length: 0\r\nContent-Length: 0\r\n"),
                ("conflicting", "Content-Length: 2\r\nContent-Length: 4\r\n"),
                ("chunked", "Transfer-Encoding: chunked\r\n"),
                ("over_limit", f"Content-Length: {server.LARGEST_UPLOAD + 1}\r\n"),
            ]
            import socket
            for name, extra_hdr in bad_requests:
                with self.subTest(case=name):
                    raw = (
                        f"POST /api/cancel HTTP/1.1\r\n"
                        f"Host: 127.0.0.1:{httpd.server_port}\r\n"
                        f"X-Studio: 1\r\n"
                        f"{extra_hdr}\r\n"
                    ).encode("latin-1")
                    with socket.create_connection(("127.0.0.1", httpd.server_port), timeout=5) as sock:
                        sock.sendall(raw)
                        resp = b""
                        while b"\r\n\r\n" not in resp:
                            chunk = sock.recv(4096)
                            if not chunk:
                                break
                            resp += chunk
                    status_line = resp.split(b"\r\n", 1)[0].decode("latin-1")
                    self.assertIn(" 400 ", status_line, msg=f"{name}: got {status_line!r}")

            # Valid Content-Length: 0 reaches handler (returns 400 only for unknown/empty JSON, not framing error).
            conn = http.client.HTTPConnection("127.0.0.1", httpd.server_port, timeout=5)
            conn.request("POST", "/api/cancel", body=b"", headers={
                "Host": f"127.0.0.1:{httpd.server_port}",
                "X-Studio": "1",
                "Content-Length": "0",
            })
            resp = conn.getresponse()
            data = json.loads(resp.read().decode("utf-8"))
            conn.close()
            self.assertNotIn("Content-Length", data.get("error", ""))
            self.assertNotIn("Transfer-Encoding", data.get("error", ""))
        finally:
            server.Handler.studio = old_studio
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
