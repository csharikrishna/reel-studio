"""Regression tests for Version 5.3 cast, dialogue, prop, dark-closeup, and length checks.
Uses the three cleaned Version 5.2 video plans in tests/fixtures/.
Run: runtime\\env\\Scripts\\python.exe tests\\test_cast_and_direction.py"""
import json
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studio import brains, director, stage_guide  # noqa: E402

FIX = ROOT / "tests" / "fixtures"
wrong = []


def check(name, good, why=""):
    print(("ok     " if good else "WRONG  ") + name + ("" if good else f": {why}"))
    if not good:
        wrong.append(name)


def _ctx(plan_data):
    idea = plan_data.get("idea") or {}
    return {
        "language": plan_data.get("language") or "en",
        "mix": plan_data.get("mix") or "everyday",
        "auto": False,
        "photos": 0,
        "count": len(plan_data.get("scenes") or []),
        "seconds": idea.get("seconds") or 45,
        "use": "auto",
        "can_create": True,
        "can_change": True,
        "facts": "",
        "brand": {},
        "idea": idea.get("text") or "",
        "wish": "",
        "genres": idea.get("genre") or [],
        "world": "3d",
        "tempo": plan_data.get("tempo") or "calm",
        "fixed_tempo": True,
        "closing": False,
        "concept": None,
        "found": "",
        "study": None,
        "pack": None,
        "series": None,
    }


sky = json.loads((FIX / "5.2-why-is-my-sky-black.json").read_text(encoding="utf-8"))
chai = json.loads((FIX / "5.2-the-silent-payback.json").read_text(encoding="utf-8"))
late = json.loads((FIX / "5.2-late-telugu.json").read_text(encoding="utf-8"))

# 1. Late Telugu fixture: unseen character narrator/speaker + missing named place ("school")
late_faults = director.problems(late, _ctx(late))
check("5.2-late: unseen narrator/speaker is flagged", any("driver" in f and ("never seen" in f.lower() or "not seen" in f.lower() or "first two" in f.lower()) for f in late_faults), late_faults)
check("5.2-late: named place 'school' missing from scene is flagged", any("school" in f.lower() for f in late_faults), late_faults)

# 2. Chai fixture: identical same-type characters + zero non-narrator dialogue + dark close-up
chai_faults = director.problems(chai, _ctx(chai))
check("5.2-chai: two same-type characters without colour/clothes diff flagged", any("seller" in f and "customer" in f for f in chai_faults), chai_faults)
check("5.2-chai: multi-character script with 0 non-narrator dialogue lines flagged", any("non-narrator" in f.lower() or "two lines" in f.lower() or "speaker" in f.lower() for f in chai_faults), chai_faults)

chai_plan = director._plan(chai, _ctx(chai), photos=())
p_s, p_c = chai_plan["players"]["seller"], chai_plan["players"]["customer"]
diff_colour = p_s.get("colour") != p_c.get("colour") and bool(p_s.get("colour") or p_c.get("colour"))
diff_other = p_s.get("clothes") != p_c.get("clothes") or p_s.get("hair_style") != p_c.get("hair_style") or p_s.get("hair") != p_c.get("hair")
check("5.2-chai: _plan() auto-diversifies twin characters (colour AND hair/clothes)", diff_colour and diff_other, (p_s, p_c))
check("5.2-chai: _plan() converts dark close-up (scene 8) to lamp or glow", chai_plan["scenes"][7]["stage"]["light"] in ("lamp", "glow"), chai_plan["scenes"][7]["stage"]["light"])

# 3. Sky fixture: single-character story must NOT be flagged for missing dialogue; dark close-up fixed
sky_faults = director.problems(sky, _ctx(sky))
check("5.2-sky: single-character story allows no non-narrator dialogue", not any("two lines" in f.lower() or "non-narrator" in f.lower() for f in sky_faults), sky_faults)
sky_plan = director._plan(sky, _ctx(sky), photos=())
check("5.2-sky: _plan() converts dark close-up (scene 8) to lamp or glow", sky_plan["scenes"][7]["stage"]["light"] in ("lamp", "glow"), sky_plan["scenes"][7]["stage"]["light"])

# 4. Dark close-up WITH a lamp/candle/diya stays dark
lamp_answer = {
    "title": "Candle", "voice": "male", "voice_style": "Warm.",
    "players": {"boy": {"type": "boy"}},
    "scenes": [{"say": "He watched the flame.", "stage": {"place": "bedroom", "shot": "close", "light": "dark", "people": [{"who": "boy", "face": "calm"}], "things": [{"what": "candle", "at": "front", "on": True}]}}],
}
lamp_plan = director._plan(lamp_answer, _ctx(lamp_answer), photos=())
check("dark close-up WITH candle stays dark", lamp_plan["scenes"][0]["stage"]["light"] == "dark", lamp_plan["scenes"][0]["stage"]["light"])

# 5. Vehicle/place words check via stage_guide.faults()
auto_ans = {
    "players": {"boy": {"type": "boy"}},
    "scenes": [{"say": "He ran to the auto on the street.", "stage": {"place": "street", "shot": "wide", "people": [{"who": "boy", "face": "worried"}], "things": []}}],
}
check("stage_guide flags 'auto' mentioned without auto_rickshaw in scene", any("auto" in f.lower() for f in stage_guide.faults(auto_ans)), stage_guide.faults(auto_ans))

# 6. _fit_length() triggers ONE short request when > 4s too short or too long after polish
short_ans = json.loads(json.dumps(chai))
for s in short_ans["scenes"]:
    s["say"] = "He stayed."  # way under 45s
fit_calls = []


def fake_fit_ask(system, user, images=(), tell=lambda t: None, cancelled=lambda: False, need="scenes", must_see=False, craft=False):
    fit_calls.append(need)
    grown = json.loads(json.dumps(short_ans))
    grown["scenes"].append({"say": "He poured one more warm cup before closing the shop.", "speaker": "", "acting": "warm", "stage": {"place": "shop", "shot": "medium", "people": [{"who": "seller", "face": "calm"}]}})
    return {"scene": grown["scenes"][-1]}, "mock"


if hasattr(director, "_fit_length"):
    with mock.patch.object(brains, "ask", side_effect=fake_fit_ask):
        fitted = director._fit_length(short_ans, _ctx(chai), lambda t: None, lambda: False)
    check("_fit_length adds a scene in 1 call when >4s too short", len(fit_calls) == 1 and len(fitted["scenes"]) == len(short_ans["scenes"]) + 1, (len(fit_calls), len(fitted["scenes"])))
else:
    check("director._fit_length() exists", False)

# 7. Missing non-narrator dialogue rescue: director._add_dialogue() asks once for 2 lines
if hasattr(director, "_add_dialogue"):
    dlg_calls = []

    def fake_dlg(system, user, images=(), tell=lambda t: None, cancelled=lambda: False, need="lines", must_see=False, craft=False):
        dlg_calls.append(need)
        return {"lines": [{"n": 2, "speaker": "customer", "say": "“Keep the change.”"}, {"n": 5, "speaker": "customer", "say": "“Look inside the clock.”"}]}, "mock"

    with mock.patch.object(brains, "ask", side_effect=fake_dlg):
        rescued = director._add_dialogue(json.loads(json.dumps(chai)), _ctx(chai), lambda t: None, lambda: False)
    non_narr = [s for s in rescued["scenes"] if s.get("speaker") and s["speaker"] != rescued.get("narrator")]
    check("_add_dialogue adds 2 non-narrator lines in 1 call", len(dlg_calls) == 1 and len(non_narr) >= 2, (dlg_calls, len(non_narr)))
else:
    check("director._add_dialogue() exists", False)

sys.exit(1 if wrong else 0)
