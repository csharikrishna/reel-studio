"""Tests for declarative plain-data film CUES parsing and sfx.cues_for_scene() evaluation.

Run: runtime\\env\\Scripts\\python.exe tests\\test_film_cues.py
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio import parts, sfx  # noqa: E402


class TestFilmCues(unittest.TestCase):
    def _write_film(self, folder: Path, name: str, cues_source: str) -> Path:
        path = folder / f"{name}.py"
        path.write_text(
            'KIND = "film"\n'
            'ABOUT = "a small test film"\n'
            'SECONDS = 4.0\n'
            f'{cues_source}\n'
            'def build(text, colour, frames):\n'
            '    return lambda t: None\n',
            encoding="utf-8",
        )
        return path

    def test_valid_cues_parse_without_blender(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_film(
                Path(tmp),
                "sample_cue_film",
                'CUES = [\n'
                '    {"sound": "step", "at": 0.15, "count": 2, "every": 0.25, "heavy": 1.2},\n'
                '    {"sound": "sizzle", "at": 0.4, "seconds": 0.8},\n'
                '    {"sound": "shutter", "word": "snap", "at": 1.0, "offsets": [0.0, 0.3]},\n'
                '    {"sound": "click", "fractions": [0.5, 0.9]},\n'
                '    {"sound": "crunch", "word": "bite", "at": 0.28, "max_fraction": 0.2},\n'
                ']',
            )
            facts, fault = parts._read(path, set())
            self.assertEqual(fault, "")
            self.assertEqual(len(facts["CUES"]), 5)

    def test_invalid_cues_are_rejected(self):
        cases = [
            ('CUES = "bad"', "list"),
            ('CUES = [{"sound": "laser"}]', "sound"),
            ('CUES = [{"sound": "pop", "bogus": 1}]', "unknown key"),
            ('CUES = [{"sound": "step", "count": 0}]', "count"),
            ('CUES = [{"sound": "click", "fractions": [1.5]}]', "fractions"),
            ('CUES = [{"sound": "sizzle", "seconds": 99}]', "seconds"),
            ('CUES = [{"sound": "step", "heavy": True}]', "heavy"),
            ('CUES = [{"sound": "crunch", "word": ""}]', "word"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for idx, (src, expected) in enumerate(cases):
                path = self._write_film(Path(tmp), f"bad_film_{idx}", src)
                facts, fault = parts._read(path, set())
                self.assertIsNone(facts, src)
                self.assertIn(expected, fault, f"{src} -> {fault}")

    def test_film_cues_expansion_timing_and_waveforms(self):
        scene = {
            "stage": {"film": "custom_test"},
            "start": 5.0,
            "length": 4.0,
            "words": [("Snap!", 1.2, 1.4), ("Bite", 2.0, 2.2)],
        }
        spec = [
            {"sound": "step", "at": 0.1, "count": 3, "every": 0.2, "heavy": 1.1},
            {"sound": "sizzle", "at": 0.5, "seconds": 0.9},
            {"sound": "shutter", "word": "snap", "at": 1.5, "offsets": [0.0, 0.35]},
            {"sound": "click", "fractions": [0.75, 0.90]},
            {"sound": "crunch", "word": "missing", "at": 0.5, "max_fraction": 0.1},
        ]
        cues = sfx._film_cues(spec, scene, 5.0, 4.0)
        times = [round(at, 4) for _, at in cues]
        self.assertEqual(times, [5.1, 5.3, 5.5, 5.5, 6.2, 6.55, 8.0, 8.6, 5.4])
        # Verify step heavy and sizzle seconds match direct generators.
        self.assertTrue((cues[0][0] == sfx.step(0, 1.1)).all())
        self.assertTrue((cues[3][0] == sfx.sizzle(0.9)).all())
        self.assertTrue((cues[4][0] == sfx.shutter()).all())
        self.assertTrue((cues[6][0] == sfx.click()).all())
        self.assertTrue((cues[8][0] == sfx.crunch()).all())

    def test_dosa_parts_declare_cues_in_parts_directory(self):
        loaded, bad = parts.load()
        self.assertFalse(bad, str(bad))
        self.assertEqual(len(loaded["dosa_countdown"]["CUES"]), 4)
        self.assertEqual(len(loaded["dosa_bite"]["CUES"]), 1)

    def test_unknown_film_returns_no_cues(self):
        scene = {"stage": {"film": "does_not_exist"}, "start": 0.0, "length": 3.0}
        self.assertEqual(sfx.cues_for_scene(scene), [])

    def test_film_scene_duration_respects_part_seconds_floor(self):
        from studio import timing

        scenes = [
            {"say": "Quick line.", "stage": {"film": "dosa_countdown"}},
            {"say": "Last line.", "stage": {"place": "restaurant"}},
        ]
        _, _, lengths = timing.estimate_timeline(scenes, [2.0, 1.5], tempo="natural", beat=0.5)
        self.assertGreaterEqual(lengths[0], 6.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
