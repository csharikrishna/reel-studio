"""Tests for explainer factual accuracy verification (no live API calls).
Run: runtime\\env\\Scripts\\python.exe tests\\test_fact_accuracy.py"""
import json
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studio import brains, director, stories  # noqa: E402
from studio.common import StudioError  # noqa: E402

wrong = []


def check(name, good, why=""):
    print(("ok     " if good else "WRONG  ") + name + ("" if good else f": {why}"))
    if not good:
        wrong.append(name)


# 1. EXPLAIN rules demand accuracy without hard-coded sky/dark examples
check("EXPLAIN requires accuracy", "ACCURACY" in stories.EXPLAIN)
check("EXPLAIN has no hard-coded sky example", "sky is blue" not in stories.EXPLAIN.lower() and "dark stays outside" not in stories.EXPLAIN.lower())

# 2. No hard-coded sky-is-blue rules in fact_flags()
plain_blue = {
    "idea": {"text": "explain why the sky is blue", "facts": [{"claim": "Air throws blue light around the most.", "check": "NASA"}]},
    "scenes": [
        {"say": "Sunlight carries every colour together."},
        {"say": "The air throws blue around the most."},
        {"say": "That is why we see blue above us."},
    ],
}
check("plain accurate phrasing 'The air throws blue around the most' has zero fact_flags", not stories.fact_flags(plain_blue), stories.fact_flags(plain_blue))

# 3. Single words like phone/light/dark do NOT make fiction count as factual science
check("'a boy loses his phone' is not factual", not stories.factual_prompt("a boy loses his phone"))
check("'a girl afraid of the dark waits for light' is not factual", not stories.factual_prompt("a girl afraid of the dark waits for light"))
check("'explain why the sky is blue' IS factual", stories.factual_prompt("explain why the sky is blue"))
check("chosen science genre IS factual", stories.factual_prompt("a girl afraid of the dark", requested_genres=("science",)))

# 4. verify_facts with mocked LLM (fast model craft=False, pass, fail, and StudioError fallback)
seen_craft = []


def capture_ask(system, user, images=(), tell=lambda t: None, cancelled=lambda: False, need="scenes", must_see=False, craft=False):
    seen_craft.append(craft)
    return {"answered": True, "accurate": True, "missing": [], "issues": [], "correction": ""}, "mock"


with mock.patch.object(brains, "ask", side_effect=capture_ask):
    res = stories.verify_facts(plain_blue)
    check("verify_facts passes when LLM approves", res["ok"] and res["answered"] and res["accurate"] and not res["skipped"], res)
    check("verify_facts uses fast model (craft=False)", seen_craft == [False], seen_craft)

v1_inline = {
    "idea": {"text": "explain why the sky is blue", "facts": []},
    "scenes": [
        {"say": "Dadi asked me where the dark hides."},
        {"say": "The dark stays outside so we stay warm."},
    ],
}
with mock.patch.object(
    brains,
    "ask",
    return_value=(
        {
            "answered": False,
            "accurate": False,
            "missing": ["shorter blue wavelengths scatter more than red"],
            "issues": [{"claim": "The dark stays outside so we stay warm.", "problem": "False explanation of sky colour.", "fix": "Explain blue light scattering simply."}],
            "correction": "Say shorter blue light bounces around in air more than red.",
        },
        "mock",
    ),
):
    res = stories.verify_facts(v1_inline)
    check("verify_facts fails when LLM finds errors", (not res["ok"]) and (not res["answered"]) and len(res["issues"]) == 1, res)

with mock.patch.object(brains, "ask", side_effect=StudioError("offline")):
    res = stories.verify_facts(plain_blue)
    check("verify_facts skips cleanly on StudioError", res["skipped"], res)

# 5. director.direct() calls verify_facts() once for explainers, passes findings to _repair(), and notes when skipped
draft = {
    "title": "Blue Sky",
    "retell": "A girl shows her grandma why air spreads blue light.",
    "engine": "Grandma asks why the sky is blue, girl shows her.",
    "narrator": "an observer",
    "genre": ["science"],
    "voice": "female",
    "voice_style": "Warm and clear.",
    "style": "Warm daylight, soft focus.",
    "thread": "sunlight passing through air",
    "facts": [{"claim": "Blue light scatters more in air.", "check": "NASA"}],
    "scenes": [
        {"say": "Why is today so blue?", "acting": "curious", "shot": "close", "picture": "A girl looks up at a bright blue morning sky from a rooftop while warm light hits her face and city roofs blur far below, 50mm lens, calm.", "motion": "Her hair moves in a gentle breeze as the camera slowly pushes in.", "camera": "push_in"},
        {"say": "The air throws blue around the most.", "acting": "clear", "shot": "medium", "picture": "Medium view of a girl standing beside her grandmother on the rooftop pointing upward into the bright blue sky, soft shadows, morning sun, 35mm lens.", "motion": "She lowers her hand slowly while clouds drift gently behind them.", "camera": "slide_left"},
    ],
}
prepared = director.prepare("explain why the sky is blue", seconds=20, world="pictures", concept={"title": "Blue Sky", "genre": ["science"], "hook": "Why is today so blue?", "opening": "A girl on a roof.", "plot": "She explains blue light.", "answer": "Blue scatters most."})
fact_calls = []
repair_inputs = []


def fake_direct_ask(system, user, images=(), tell=lambda t: None, cancelled=lambda: False, need="scenes", must_see=False, craft=False):
    if need == "lines":
        return {"lines": []}, "mock-fast"
    if "CORRECT THESE POINTS" in user:
        repair_inputs.append(user)
    return json.loads(json.dumps(draft)), "mock"


def fake_verify_fail(plan_obj, ctx, tell=lambda t: None, cancelled=lambda: False):
    fact_calls.append(ctx["idea"])
    return {"ok": False, "answered": False, "accurate": False, "missing": ["blue light scatters more than red"], "issues": [], "correction": "Mention blue light scatters more than red.", "skipped": False}


with mock.patch.object(brains, "ask", side_effect=fake_direct_ask), \
     mock.patch.object(stories, "verify_facts", side_effect=fake_verify_fail):
    _, notes = director.direct(prepared)
    check("director.direct() calls verify_facts() before and after repair for explainers", len(fact_calls) == 2, fact_calls)
    check("director.direct() feeds verify_facts findings to _repair()", any("blue light scatters more than red" in x for x in repair_inputs), repair_inputs)


def fake_verify_skip(plan_obj, ctx, tell=lambda t: None, cancelled=lambda: False):
    return {"ok": True, "answered": None, "accurate": None, "missing": [], "issues": [], "correction": "", "skipped": True}


with mock.patch.object(brains, "ask", side_effect=fake_direct_ask), \
     mock.patch.object(stories, "verify_facts", side_effect=fake_verify_skip):
    _, notes_skip = director.direct(prepared)
    check("director.direct() adds note when verify_facts cannot answer", any("check the facts" in n.lower() for n in notes_skip), notes_skip)

# 6. Fix 2 (5.3): repair fails / returns unchanged -> "Do not post before you correct this:" note, and fact findings reach round 2
def fake_ask_repair_raises(system, user, images=(), tell=lambda t: None, cancelled=lambda: False, need="scenes", must_see=False, craft=False):
    if need == "lines":
        return {"lines": []}, "mock-fast"
    if "CORRECT THESE POINTS" in user:
        raise StudioError("temporary failure")
    return json.loads(json.dumps(draft)), "mock"


with mock.patch.object(brains, "ask", side_effect=fake_ask_repair_raises), \
     mock.patch.object(stories, "verify_facts", side_effect=fake_verify_fail):
    _, notes_err = director.direct(prepared)
    check("repair error leaves 'Do not post before you correct this:' note", any("Do not post before you correct this:" in n for n in notes_err), notes_err)

verify_calls = []


def fake_verify_always_bad(plan_obj, ctx, tell=lambda t: None, cancelled=lambda: False):
    verify_calls.append(1)
    return {
        "ok": False, "answered": False, "accurate": False,
        "missing": [],
        "issues": [{"claim": "The sky is blue because it keeps us warm.", "problem": "False reason.", "fix": "Air scatters shorter blue light most."}],
        "correction": "Air scatters shorter blue light most.",
        "skipped": False,
    }


with mock.patch.object(brains, "ask", side_effect=fake_direct_ask), \
     mock.patch.object(stories, "verify_facts", side_effect=fake_verify_always_bad):
    _, notes_same = director.direct(prepared)
    check("unchanged repair leaves 'Do not post before you correct this:' note", any("Do not post before you correct this:" in n and "Air scatters shorter blue light most." in n for n in notes_same), notes_same)
    check("verify_facts runs before AND after repair when plan changed/attempted", len(verify_calls) >= 2, verify_calls)

# Fact findings passed to round 2 as well
r2_users = []


def fake_r2_ask(system, user, images=(), tell=lambda t: None, cancelled=lambda: False, need="scenes", must_see=False, craft=False):
    r2_users.append(user)
    out = json.loads(json.dumps(draft))
    if len(r2_users) == 1:
        out["title"] = ""
        out["voice_style"] = ""
        out["scenes"][0]["say"] = "too long " * 12  # leaves 3 problems (< initial 5, > 2) so round 2 runs
    return out, "mock"


bad_draft = json.loads(json.dumps(draft))
bad_draft["title"] = ""
bad_draft["voice_style"] = ""
bad_draft["retell"] = ""
bad_draft["scenes"][0]["say"] = "bad line " * 12
bad_draft["scenes"][1]["say"] = "bad line " * 12
with mock.patch.object(brains, "ask", side_effect=fake_r2_ask):
    director._repair(bad_draft, "BRIEF", prepared[0], (), lambda t: None, lambda: False, extra=["FACT. Fix: mention blue light scatters more."])
check("round 2 of _repair still receives fact findings", len(r2_users) == 2 and "mention blue light scatters more" in r2_users[1], (len(r2_users), [u[-120:] for u in r2_users]))

# A repair that fixes facts must be rejected if it makes the plot worse by > 1 finding
worse_draft = json.loads(json.dumps(draft))
worse_draft["title"] = ""
worse_draft["voice_style"] = ""
worse_draft["retell"] = ""
with mock.patch.object(brains, "ask", return_value=(worse_draft, "mock")):
    repaired, _ = director._repair(json.loads(json.dumps(draft)), "BRIEF", prepared[0], (), lambda t: None, lambda: False, extra=["FACT. Fix: sky."])
check("repair worsening plot by >1 finding is rejected", repaired["title"] == draft["title"], repaired["title"])

sys.exit(1 if wrong else 0)
