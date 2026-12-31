"""Tests for explainer factual accuracy verification (no live API calls).
Run: runtime\\env\\Scripts\\python.exe tests\\test_fact_accuracy.py"""
import json
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studio import brains, stories  # noqa: E402
from studio.common import StudioError  # noqa: E402

wrong = []


def check(name, good, why=""):
    print(("ok     " if good else "WRONG  ") + name + ("" if good else f": {why}"))
    if not good:
        wrong.append(name)


# 1. EXPLAIN rules explicitly demand accuracy and reject false poetic endings
check("EXPLAIN requires accurate core mechanism", "ACCURACY" in stories.EXPLAIN and "wavelength" in stories.EXPLAIN.lower() or "blue light" in stories.EXPLAIN.lower())
check("EXPLAIN forbids false poetic ending", "dark stays outside so we stay warm" in stories.EXPLAIN.lower())

# 2. Deterministic fact_flags catches V1-style sky-is-blue errors
v1_inline = {
    "idea": {"text": "explain why the sky is blue", "facts": []},
    "scenes": [
        {"say": "Dadi asked me where the dark hides."},
        {"say": "The threads scattered the sun."},
        {"say": "She smiled: “Ah. The air wraps us.”"},
        {"say": "The dark stays outside so we stay warm."},
    ],
}
flags = stories.fact_flags(v1_inline)
check("fact_flags catches missing wavelength mechanism", any("wavelength" in f.lower() for f in flags), flags)
check("fact_flags catches false warm-darkness ending", any("stay warm" in f.lower() for f in flags), flags)

# 3. Also test actual baseline V1 plan.json if present (never prints secrets)
v1_path = ROOT / "projects" / "20261230-222446-where-the-night-goes" / "plan.json"
if v1_path.exists():
    v1_plan = json.loads(v1_path.read_text(encoding="utf-8"))
    v1_flags = stories.fact_flags(v1_plan)
    check("baseline V1 plan.json flagged by fact_flags", len(v1_flags) >= 2, v1_flags)

# 4. Accurate sky-is-blue explainer passes fact_flags
accurate_sky = {
    "idea": {
        "text": "explain why the sky is blue",
        "facts": [{"claim": "Air molecules scatter shorter blue wavelengths more than red light.", "check": "NASA Space Place"}],
    },
    "scenes": [
        {"say": "Sunlight looks white, but it holds all colours."},
        {"say": "Short blue wavelengths scatter much more in air than red light."},
        {"say": "That scattered blue light reaches our eyes from every direction."},
    ],
}
check("accurate sky explainer has zero fact_flags", not stories.fact_flags(accurate_sky), stories.fact_flags(accurate_sky))

# 5. verify_facts with mocked LLM (pass, fail, and StudioError fallback)
with mock.patch.object(brains, "ask", return_value=({"answered": True, "accurate": True, "missing": [], "issues": [], "correction": ""}, "mock")):
    res = stories.verify_facts(accurate_sky)
    check("verify_facts passes when LLM and local checks agree", res["ok"] and res["answered"] and res["accurate"] and not res["skipped"], res)

with mock.patch.object(
    brains,
    "ask",
    return_value=(
        {
            "answered": False,
            "accurate": False,
            "missing": ["shorter blue wavelengths scatter more than red"],
            "issues": [{"claim": "The dark stays outside so we stay warm.", "problem": "False explanation of sky colour.", "fix": "Explain Rayleigh scattering simply."}],
            "correction": "Say shorter blue light bounces around in air more than red.",
        },
        "mock",
    ),
):
    res = stories.verify_facts(v1_inline)
    check("verify_facts fails accurately when LLM finds errors", (not res["ok"]) and (not res["answered"]) and len(res["issues"]) == 1, res)

with mock.patch.object(brains, "ask", side_effect=StudioError("offline")):
    res = stories.verify_facts(v1_inline)
    check("verify_facts gracefully falls back to local flags on StudioError", (not res["ok"]) and res["skipped"] and len(res["missing"]) >= 2, res)

with mock.patch.object(brains, "ask", side_effect=StudioError("offline")):
    res = stories.verify_facts(accurate_sky)
    check("verify_facts skips cleanly on accurate story when offline", res["ok"] and res["skipped"], res)

sys.exit(1 if wrong else 0)
