"""Quick checks without Blender, a voice or a graphics card. Run: python tests/basics.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

from studio import builder, dialogue, drama, library, packs, parts, plan, series, sfx, stage  # noqa: E402
from studio.common import StudioError  # noqa: E402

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

# Characters speak for themselves.
said = dialogue.parts("She said: \u201cEat. It is hot only once.\u201d Softly.", "amma")
check("narrator and speaker share a line", said == [(False, "She said:"), (True, "\u201cEat. It is hot only once.\u201d"), (False, "Softly.")], said)
check("a line without quotation marks belongs to the speaker", dialogue.parts("No duck.", "raju") == [(True, "No duck.")] and dialogue.parts("No duck.", "") == [(False, "No duck.")])
heard = [(who, text, np.zeros(48000, np.float32), [(w, n * 0.1, n * 0.1 + 0.1) for n, w in enumerate(dialogue.spoken(text).split())]) for who, text in said]
audio, words, turns = dialogue.join(heard)
check("captions keep the line as it is written", " ".join(w for w, _, _ in words) == "She said: \u201cEat. It is hot only once.\u201d Softly." and [w[1] for w in words] == sorted(w[1] for w in words), words)
check("the voices take turns", [t[0] for t in turns] == [False, True, False] and turns[1][1] > turns[0][2] and len(audio) > 3 * 48000)
voices = dialogue.cast({"bot": {"type": "robot"}, "boy": {"type": "boy"}, "gran": {"type": "grandma"}, "chef": {"type": "chef"}}, "bot", {}, "story:5", "en")
check("everybody has a voice of their own", voices["bot"] == ("story:5", 1.0) and len({v[0] for v in voices.values()}) == 4 and voices["boy"][1] > 1.05, voices)
tone = np.sin(np.arange(48000) / 40).astype(np.float32) * (np.arange(48000) % 16000 < 8000)
mouth = dialogue.mouth(tone)
check("the mouth is open while there is sound and shut in the pause", mouth[2] >= 2 and mouth[13] == 0 and dialogue.mouth(np.zeros(48000, np.float32)).max() == 0, mouth)
one = {"title": "x", "players": {"raju": {"type": "boy"}}, "scenes": [{"say": "\u201cNo.\u201d", "speaker": "raju", "stage": {"place": "living", "people": [{"who": "raju"}]}}]}
check("the speaker's mouth is drawn", plan.check(one, ROOT)["scenes"][0]["stage"]["people"][0].get("speaks") is True)
try:
    plan.check({**one, "scenes": [{**one["scenes"][0], "speaker": "nobody"}]}, ROOT)
    check("an unknown speaker is named", False)
except StudioError as exc:
    check("an unknown speaker is named", "speaker" in str(exc), exc)

# The plot check tells a lecture from a story.
weak = drama.findings(json.loads((ROOT / "my-stories" / "not-a-brain-in-a-box.json").read_text(encoding="utf-8")))
strong = drama.findings(json.loads((ROOT / "my-stories" / "i-lied-to-a-little-boy.json").read_text(encoding="utf-8")))
check("a lecture is found out", len(weak) >= 5 and any(w.startswith("LECTURE") for w in weak), weak)
check("a story passes", not strong, strong)
check("a short plan is not judged", not drama.findings({"scenes": [{"say": "People need this."}] * 3}))
check("damaged plans do no harm", isinstance(drama.findings({"players": [1], "scenes": [{"say": 5, "stage": {"people": ["x", None], "things": [3], "then": "y"}}, None, "z"] * 4}), list))

sys.exit(1 if wrong else 0)
