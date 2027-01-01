"""Unit tests for pipeline.preflight() (no Blender subprocess or LLM calls required).

Run: runtime\\env\\Scripts\\python.exe tests\\test_preflight.py
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio import pipeline, stage  # noqa: E402
from studio.common import StudioError  # noqa: E402


class TestPreflight(unittest.TestCase):
    def _sample_plan(self, shot="medium"):
        return {
            "players": {"raju": {"type": "boy"}},
            "scenes": [
                {"say": "Look.", "stage": {"place": "kitchen", "shot": shot, "people": [{"who": "raju"}], "things": [{"what": "cake", "at": "table"}]}},
                {"say": "Plain.", "stage": None},
            ],
        }

    def test_skips_when_no_staged_scenes(self):
        plan = {"players": {}, "scenes": [{"say": "Hi.", "stage": None}]}
        with mock.patch.object(stage, "dry_run") as mocked:
            self.assertEqual(pipeline.preflight(plan, (720, 1280)), [])
            mocked.assert_not_called()

    def test_fails_fast_on_dry_run_error_and_cleans_temp_dir(self):
        seen_folder = []

        def fake_dry_run(checks, folder, tell, stopped, size, boxes_out=None):
            seen_folder.append(Path(folder))
            (Path(folder) / "scratch.json").write_text("{}", encoding="utf-8")
            return {"scene 1": ["AttributeError: 'Figure' object has no attribute 'handle'"]}

        plan = self._sample_plan()
        with mock.patch.object(stage, "dry_run", side_effect=fake_dry_run):
            with self.assertRaises(StudioError) as ctx:
                pipeline.preflight(plan, (720, 1280))
        self.assertIn("Scene 1", str(ctx.exception))
        self.assertIn("AttributeError", str(ctx.exception))
        self.assertTrue(seen_folder and not seen_folder[0].exists(), "TemporaryDirectory was not cleaned up")

    def test_fails_fast_on_unsupported_action_before_blender(self):
        plan = self._sample_plan()
        with mock.patch.object(stage, "route_info", return_value={"unsupported": ["backflip"]}), \
             mock.patch.object(stage, "dry_run") as mocked:
            with self.assertRaises(StudioError) as ctx:
                pipeline.preflight(plan, (720, 1280))
            mocked.assert_not_called()
        self.assertIn("Scene 1", str(ctx.exception))
        self.assertIn("backflip", str(ctx.exception))

    def test_auto_widens_medium_when_foreground_prop_is_clipped(self):
        seen_folder = []

        def fake_dry_run(checks, folder, tell, stopped, size, boxes_out=None):
            seen_folder.append(Path(folder))
            boxes_out["scene 1"] = {
                "actors": {"raju": (0.25, 0.72, 0.60, 0.78)},
                "held": {},
                "props": {"cake": (0.52, 1.48, 0.19, 0.60)},
            }
            return {"scene 1": []}

        plan = self._sample_plan(shot="medium")
        notes = []
        with mock.patch.object(stage, "dry_run", side_effect=fake_dry_run):
            widened = pipeline.preflight(plan, (720, 1280), notes=notes)
        self.assertEqual(plan["scenes"][0]["stage"]["shot"], "wide")
        self.assertEqual(len(widened), 1)
        self.assertIn("cake", widened[0])
        self.assertEqual(notes, widened)
        self.assertTrue(seen_folder and not seen_folder[0].exists(), "TemporaryDirectory was not cleaned up")

    def test_does_not_widen_close_or_unclipped_medium(self):
        def fake_dry_run(checks, folder, tell, stopped, size, boxes_out=None):
            boxes_out["scene 1"] = {
                "actors": {"raju": (0.25, 0.72, 0.60, 0.78)},
                "held": {},
                "props": {"cake": (0.15, 0.85, 0.25, 0.55)},
            }
            return {"scene 1": []}

        plan = self._sample_plan(shot="medium")
        with mock.patch.object(stage, "dry_run", side_effect=fake_dry_run):
            self.assertEqual(pipeline.preflight(plan, (720, 1280)), [])
        self.assertEqual(plan["scenes"][0]["stage"]["shot"], "medium")


if __name__ == "__main__":
    unittest.main(verbosity=2)
