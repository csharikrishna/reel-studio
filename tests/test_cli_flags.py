"""Unit tests for per-run CLI flags (--preview, --quality, --share) without LLM calls or settings writes.

Run: runtime\\env\\Scripts\\python.exe tests\\test_cli_flags.py
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio import __main__ as cli, common, stage  # noqa: E402


class TestCliFlags(unittest.TestCase):
    def test_settings_override_never_writes_settings_json(self):
        before_exists = common.SETTINGS_FILE.is_file()
        before_bytes = common.SETTINGS_FILE.read_bytes() if before_exists else None
        original = common.settings()["stage_quality"]
        with common.settings_override(stage_quality="draft"):
            self.assertEqual(common.settings()["stage_quality"], "draft")
            self.assertEqual(stage.quality(), stage.QUALITY["draft"])
        self.assertEqual(common.settings()["stage_quality"], original)
        self.assertEqual(common.SETTINGS_FILE.is_file(), before_exists)
        if before_exists:
            self.assertEqual(common.SETTINGS_FILE.read_bytes(), before_bytes)

    def test_make_quality_and_share_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "plan.json").write_text("{}", encoding="utf-8")
            seen_quality = []

            def fake_make(target, tell):
                seen_quality.append(common.settings()["stage_quality"])
                return {"video": str(target / "video.mp4"), "problems": [], "notes": []}

            with mock.patch("studio.pipeline.make", side_effect=fake_make), \
                 mock.patch("studio.render.share", return_value=folder / "out-small.mp4") as mock_share, \
                 mock.patch("studio.install.base"), \
                 mock.patch.object(sys, "argv", ["studio", "make", str(folder), "--quality", "draft", "--share"]):
                rc = cli.main()
            self.assertEqual(rc, 0)
            self.assertEqual(seen_quality, ["draft"])
            mock_share.assert_called_once_with(folder.resolve())
            saved_result = (folder / "result.json").read_text(encoding="utf-8")
            self.assertIn("out-small.mp4", saved_result)

    def test_make_quality_final_maps_to_best(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "plan.json").write_text("{}", encoding="utf-8")
            seen_quality = []

            def fake_make(target, tell):
                seen_quality.append(common.settings()["stage_quality"])
                return {"video": str(target / "video.mp4"), "problems": [], "notes": []}

            with mock.patch("studio.pipeline.make", side_effect=fake_make), \
                 mock.patch("studio.install.base"), \
                 mock.patch.object(sys, "argv", ["studio", "make", str(folder), "--quality", "final"]):
                rc = cli.main()
            self.assertEqual(rc, 0)
            self.assertEqual(seen_quality, ["best"])

    def test_make_preview_calls_plan_command_without_rendering(self):
        plan_file = ROOT / "examples" / "eleven-minutes.json"
        with mock.patch("studio.workshop.plan_command", return_value=0) as mock_plan, \
             mock.patch("studio.pipeline.make") as mock_make, \
             mock.patch("studio.install.base"), \
             mock.patch.object(sys, "argv", ["studio", "make", str(plan_file), "--preview"]):
            rc = cli.main()
        self.assertEqual(rc, 0)
        mock_make.assert_not_called()
        mock_plan.assert_called_once()
        ns = mock_plan.call_args[0][0]
        self.assertEqual(ns.plan, plan_file.resolve())
        self.assertTrue(ns.look)

    def test_create_preview_stops_before_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with mock.patch("studio.create.from_idea", return_value=folder) as mock_create, \
                 mock.patch("studio.workshop.plan_command", return_value=0) as mock_plan, \
                 mock.patch("studio.pipeline.make") as mock_make, \
                 mock.patch("studio.install.base"), \
                 mock.patch.object(sys, "argv", ["studio", "create", "test idea", "--world", "3d", "--preview", "--quality", "draft", "--share"]):
                rc = cli.main()
            self.assertEqual(rc, 0)
            mock_create.assert_called_once()
            mock_make.assert_not_called()
            ns = mock_plan.call_args[0][0]
            self.assertEqual(ns.plan, folder / "plan.json")
            self.assertTrue(ns.look)

    def test_make_share_skipped_when_problems_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "plan.json").write_text("{}", encoding="utf-8")
            with mock.patch("studio.pipeline.make", return_value={"video": "x.mp4", "problems": ["too loud"], "notes": []}), \
                 mock.patch("studio.render.share") as mock_share, \
                 mock.patch("studio.install.base"), \
                 mock.patch.object(sys, "argv", ["studio", "make", str(folder), "--share"]):
                rc = cli.main()
            self.assertEqual(rc, 1)
            mock_share.assert_not_called()

    def test_create_parses_quality_and_share_into_make(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with mock.patch("studio.create.from_idea", return_value=folder), \
                 mock.patch("studio.__main__.make", return_value=0) as mock_cli_make, \
                 mock.patch("studio.install.base"), \
                 mock.patch.object(sys, "argv", ["studio", "create", "test idea", "--world", "3d", "--quality", "auto", "--share"]):
                rc = cli.main()
            self.assertEqual(rc, 0)
            mock_cli_make.assert_called_once_with(folder, share=True, quality="auto")


if __name__ == "__main__":
    unittest.main(verbosity=2)
