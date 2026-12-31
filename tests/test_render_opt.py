"""Unit tests for render-opt settings, actor-patch reuse, and parallel/engine wiring."""
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from studio import common, stage


class TestRenderOpt(unittest.TestCase):
    def test_default_settings_keep_cycles_and_single_worker(self):
        self.assertEqual(common.DEFAULT_SETTINGS["stage_engine"], "cycles")
        self.assertEqual(common.DEFAULT_SETTINGS["stage_workers"], 1)

    def test_stage_render_passes_engine_and_splits_workers(self):
        calls = []

        def fake_run(jobs, cast, width, height, samples, device, cache, cancelled, still=False, check=None, measure=None, engine="cycles"):
            calls.append((engine, [j["id"] for j in jobs]))
            for j in jobs:
                folder = pathlib.Path(j["folder"])
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "scene.json").write_text(json.dumps({"size": [width, height], "base": "base.png"}), encoding="utf-8")
                yield {"done": j["id"], "seconds": 1.0, "device": "EEVEE" if engine == "eevee" else "OPTIX", "name": "Mock"}

        shots = {i: {"place": "plain", "time": "day", "weather": "clear", "light": "natural", "shot": "medium", "angle": "eye", "people": [{"who": "boy", "face": "calm", "pose": "stand"}], "things": []} for i in range(4)}
        # Make each shot unique so none deduplicate in the cache dictionary
        for i, face in enumerate(("calm", "happy", "sad", "angry")):
            shots[i]["people"][0]["face"] = face
        cast = {"boy": {"type": "boy"}}

        with tempfile.TemporaryDirectory() as tmp:
            cache = pathlib.Path(tmp)
            with mock.patch.object(stage, "installed", return_value=True), \
                 mock.patch.object(stage, "settings", return_value={**common.DEFAULT_SETTINGS, "stage_quality": "draft", "stage_engine": "eevee", "stage_workers": 2}), \
                 mock.patch.object(stage, "_run", side_effect=fake_run):
                folders = stage.render(shots, cast, (1080, 1920), cache, lambda t, p=0: None, lambda: False, [])

        self.assertEqual(len(folders), 4)
        self.assertEqual(len(calls), 2, f"Expected 2 worker buckets, got {calls}")
        self.assertTrue(all(eng == "eevee" for eng, _ in calls), calls)
        self.assertEqual(sorted(i for _, ids in calls for i in ids), [0, 1, 2, 3])

    def test_stage_render_defaults_to_single_worker_for_cycles(self):
        calls = []

        def fake_run(jobs, cast, width, height, samples, device, cache, cancelled, still=False, check=None, measure=None, engine="cycles"):
            calls.append((engine, [j["id"] for j in jobs]))
            for j in jobs:
                folder = pathlib.Path(j["folder"])
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "scene.json").write_text(json.dumps({"size": [width, height], "base": "base.png"}), encoding="utf-8")
                yield {"done": j["id"], "seconds": 1.0, "device": "OPTIX", "name": "Mock"}

        shots = {i: {"place": "plain", "time": "day", "weather": "clear", "light": "natural", "shot": "medium", "angle": "eye", "people": [{"who": "boy", "face": f, "pose": "stand"}], "things": []} for i, f in enumerate(("calm", "happy", "sad", "angry"))}
        cast = {"boy": {"type": "boy"}}

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(stage, "installed", return_value=True), \
                 mock.patch.object(stage, "settings", return_value={**common.DEFAULT_SETTINGS, "stage_quality": "draft"}), \
                 mock.patch.object(stage, "_known", return_value={"device": "OPTIX", "seconds": 28.0}), \
                 mock.patch.object(stage, "write_json"), \
                 mock.patch.object(stage, "_run", side_effect=fake_run):
                stage.render(shots, cast, (1080, 1920), pathlib.Path(tmp), lambda t, p=0: None, lambda: False, [])

        self.assertEqual(len(calls), 1, f"Expected 1 worker by default, got {calls}")
        self.assertEqual(calls[0][0], "cycles")


if __name__ == "__main__":
    unittest.main()
