"""Quick checks without Blender, a voice or a graphics card. Run: python tests/basics.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from studio import builder, library, packs, parts, plan, series, sfx, stage  # noqa: E402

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

truck, _ = stage.form({"place": "plain", "shot": "full", "people": [{"who": "truck_red"}]}, {}, "test")
before = stage._source(truck, {})
for file in (ROOT / "parts" / "library" / "truck_red.py", ROOT / "assets" / "3d" / "truck_red" / "truck-red.glb"):
    old = file.read_bytes()
    try:
        file.write_bytes(old + b"\n")
        check(f"a change of an imported model renders again: {file.name}", stage._source(truck, {}) != before)
    finally:
        file.write_bytes(old)

# Packs and series name only what exists.
check("packs are complete", not packs.faults(), packs.faults())
for name in series.names():
    check(f"series {name}", not series.check(series.load(name)), series.check(series.load(name)))

# A recipe holds only data: whatever else a model writes is refused.
hostile = {"about": "x", "height": "__import__('os')", "shapes": [{"shape": "exec", "code": "import os"}, {"shape": "box", "size": [1, 1, "os.system"], "colour": "red"}, {"shape": "ball", "size": float("nan"), "colour": "red"}]}
clean, faults = builder.recipe(hostile, "thing")
check("a hostile recipe leaves nothing behind", not clean["shapes"] and len(faults) >= 4, (clean, faults))
clean, faults = builder.recipe({"about": "a cup", "height": 0.5, "main": "blue", "shapes": [{"shape": "turned", "profile": [[0, 0], [0.2, 0], [0.25, 0.5]], "colour": "main", "surprise": 1}]}, "thing")
check("a good recipe is accepted", not faults and "surprise" not in clean["shapes"][0], faults)

# Wishes: what is missing is found, what exists is not a wish.
story = {"players": {"cart": {"type": "samosa_cart"}}, "wishes": [{"name": "samosa cart", "kind": "thing", "about": "a cart"}], "scenes": [{"stage": {"place": "kitchen", "people": [{"who": "cart"}], "things": [{"what": "cup"}]}}]}
check("a wish is noticed", list(builder.wishes(story)) == ["samosa_cart"], builder.wishes(story))
builder.rename(story, "samosa_cart", "auto_rickshaw")
check("a wish can be replaced", story["players"]["cart"]["type"] == "auto_rickshaw" and not builder.wishes(story))
found = [name for _, name, _, _ in library.find("red truck")]
check("the library is searched by words", found[:1] == ["truck_red"], found)
check("a height is guessed from the name", library._height("vehicle-truck-red") == 3.1 and library._height("CoffeeCup") < 1)

# Rooms: the look of a place reaches its scenes, and new videos do not all look the same.
styled = {"title": "x", "sets": {"living": {"wall": "teal", "decor": "diwali"}}, "scenes": [{"say": "Hello.", "stage": {"place": "living", "people": [{"who": "girl"}]}}, {"say": "Out.", "stage": {"place": "street", "people": [{"who": "girl"}]}}]}
scenes = plan.check(styled, ROOT)["scenes"]
check("a room keeps its style in every scene", scenes[0]["stage"].get("set") == {"wall": "teal", "decor": "diwali"} and "set" not in scenes[1]["stage"], scenes[0]["stage"])
rooms = set()
for title in "abcdefgh":
    one = {"title": title, "scenes": [{"stage": {"place": "living"}}]}
    stage.vary(one)
    rooms.add(json.dumps(one.get("sets")))
check("different videos have different rooms", len(rooms) > 3, rooms)

# Walking has rules, and it can be heard.
people, _ = stage.players({"a": {"type": "girl"}})
form, faults = stage.form({"shot": "wide", "people": [{"who": "a", "enters": "walk"}]}, people)
steps = sfx.cues([{"start": 0.0, "length": 4.0, "words": [], "stage": form}])
check("walking in", not faults and form["people"][0]["enters"] == "walk" and len(steps) == 3, (faults, len(steps)))
_, faults = stage.form({"shot": "close", "people": [{"who": "a", "enters": "walk"}]}, people)
check("no walking in a close-up", bool(faults))

# OpenRouter preset uses a valid rolling-alias ID (with leading ~).
index_html = (ROOT / "studio" / "web" / "index.html").read_text(encoding="utf-8")
check("OpenRouter preset uses ~google/gemini-helium-latest", "'~google/gemini-helium-latest'" in index_html)

# Generated part files escape tricky licence strings cleanly.
import ast  # noqa: E402
bad_lic = library._doc_safe('CC0\n"""bad\\path\\')
part_src = library.PART.format(title="test", licence=bad_lic, name="test_box", about="a test", height=1.0, extra="", file="test.glb", clay=True, turn="", widest="")
check("generated part escapes licence text", bool(ast.parse(part_src)))

# Shared stage cache trims oldest unused folders while preserving active ones.
import os, tempfile  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    troot = Path(tmp)
    a, b, c = troot / "stage-old", troot / "stage-keep", troot / "stage-new"
    for idx, folder in enumerate((a, b, c)):
        folder.mkdir()
        (folder / "f.bin").write_bytes(b"x" * 100)
        os.utime(folder, (1000 + idx * 10, 1000 + idx * 10))
    stage._trim_cache(troot, keep=(b,), limit=200)
    check("shared stage cache trims oldest unused folders", not a.exists() and b.exists() and c.exists())

sys.exit(1 if wrong else 0)
