"""Quick checks without Blender, a voice or a graphics card. Run: python tests/basics.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from studio import parts, plan, sfx, stage  # noqa: E402

wrong = []


def check(name, good, why=""):
    print(("ok     " if good else "WRONG  ") + name + ("" if good else f": {why}"))
    if not good:
        wrong.append(name)


good, bad = parts.load()
check("every part can be read", not bad, bad)
for file in sorted([*(ROOT / "examples").glob("*.json"), *(ROOT / "my-stories").glob("*.json")]):
    try:
        plan.check(json.loads(file.read_text(encoding="utf-8")), file.parent)
        check(f"story {file.stem}", True)
    except Exception as fault:
        check(f"story {file.stem}", False, fault)

# Sounds: word times count from the start of a scene, sounds from the start of the video.
form = {"place": "kitchen", "people": [{"who": "cat"}], "then": {"on": "wake the cat", "people": [{"who": "cat", "face": "annoyed"}]}}
words = [("To", 0.3, 0.5), ("wake", 0.9, 1.1), ("the", 1.1, 1.2), ("cat.", 1.2, 1.6)]
scenes = [{"start": 10.0 * n, "length": 3.0, "words": words, "stage": form} for n in range(3)]
times = [round(at, 2) for _, at in sfx.cues(scenes)]
check("a sound plays on its word in every scene", times == [0.8, 10.8, 20.8], times)
wet = [{"start": 3.0 * n, "length": 3.0, "words": [], "stage": {"weather": w}} for n, w in enumerate(("rain", "rain", "clear", "rain"))]
rains = [(round(at, 1), round(sound.shape[1] / sfx.RATE, 1)) for sound, at in sfx.cues(wet)]
check("rain goes on over a cut", rains == [(0.0, 6.0), (9.0, 3.0)], rains)

# The render cache notices a change of shared code and of a downloaded model.
duck, _ = stage.form({"place": "plain", "shot": "full", "things": ["rubber_duck"]}, {}, "test")
before = stage._source(duck, {})
for file in (ROOT / "parts" / "_mesh.py", ROOT / "assets" / "3d" / "rubber_duck_toy" / "rubber_duck_toy.bin"):
    old = file.read_bytes()
    try:
        file.write_bytes(old + b"\n")
        check(f"a change of {file.name} renders again", stage._source(duck, {}) != before)
    finally:
        file.write_bytes(old)

sys.exit(1 if wrong else 0)
