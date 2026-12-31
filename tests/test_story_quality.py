"""Tests for story quality, genre guards, hook engine, Tamil regex fix, and ending intelligence.
Run: runtime\\env\\Scripts\\python.exe tests\\test_story_quality.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studio import drama, stories  # noqa: E402

wrong = []


def check(name, good, why=""):
    print(("ok     " if good else "WRONG  ") + name + ("" if good else f": {why}"))
    if not good:
        wrong.append(name)


# 1. Tamil regex fix (no Telugu codepoints mixed into Tamil word)
check("Tamil ASKS regex matches pure Tamil விவரி", bool(stories.ASKS.search("இதை விவரி")), stories.ASKS.pattern)
check("Tamil ASKS regex does not contain corrupted வివரி", "వివரி" not in stories.ASKS.pattern)
tamil_part = stories.ASKS.pattern.split("ఎందుకు|")[-1]
has_telugu = bool(re.search(r"[\u0c00-\u0c7f]", tamil_part))
check("Tamil section of ASKS has zero Telugu characters", not has_telugu, repr(tamil_part))

# Preserve Hindi, Telugu, Tamil explainer detection
check("Hindi explainer keyword detected", stories.explains({"idea": "आकाश नीला क्यों है"}))
check("Telugu explainer keyword detected", stories.explains({"idea": "ఆకాశం నీలంగా ఎందుకు ఉంటుంది"}))
check("Tamil explainer keyword detected", stories.explains({"idea": "வானம் ஏன் நீலமாக இருக்கிறது"}))

# 2. Genre guard & stray fact stripping (V2 tea seller regression)
check("pure drama prompt is not factual", not stories.factual_prompt("a tea seller and a customer who never pays"))
check("schoolboy drama prompt is not factual", not stories.factual_prompt("a boy is late for school every day"))
check("phone loss drama is not factual", not stories.factual_prompt("a boy loses his phone"))
check("afraid of dark drama is not factual", not stories.factual_prompt("a girl afraid of the dark waits for light"))
check("explainer prompt is factual", stories.factual_prompt("explain why the sky is blue"))
check("explain AI prompt is factual", stories.factual_prompt("explain how AI guesses words"))
check("AI genre makes prompt factual", stories.factual_prompt("how AI guesses words", requested_genres=["ai"]))

check(
    "genre guard strips unrequested science from pure drama",
    stories.guard_genres(["emotional", "science"], "a tea seller and a customer who never pays") == ["emotional"],
)
check(
    "genre guard falls back to emotional if only unrequested factual genre",
    stories.guard_genres(["science"], "a tea seller and a customer who never pays") == ["emotional"],
)
check(
    "genre guard preserves science when user asks to explain",
    "science" in stories.guard_genres(["emotional", "science"], "explain why the sky is blue"),
)
check(
    "genre guard preserves science when explicitly requested by user",
    "science" in stories.guard_genres(["emotional", "science"], "a tea seller and a customer", requested_genres=["science"]),
)

kept, dropped = stories.guard_facts(
    [{"claim": "Tannins in black tea reduce dietary iron absorption.", "check": "American Journal of Clinical Nutrition"}],
    "a tea seller and a customer who never pays",
)
check("stray science/medical fact dropped from pure drama", not kept and len(dropped) == 1, (kept, dropped))

kept_exp, dropped_exp = stories.guard_facts(
    [{"claim": "Shorter blue wavelengths scatter more in air.", "check": "NASA"}],
    "explain why the sky is blue",
)
check("real fact kept for factual explainer", len(kept_exp) == 1 and not dropped_exp, (kept_exp, dropped_exp))

# 3. Hook Engine: rejects generic openers and picks strongest open question with matching visual
for bad_hook in (
    "Once upon a time there was a tea seller.",
    "Do you know why the sky is blue?",
    "Did you know tea blocks iron?",
    "One day a boy walked to school.",
    "Hello everyone, welcome back.",
    "Everyone thinks I have a brain.",
):
    check(f"rejects generic hook: {bad_hook}", stories.generic_hook(bad_hook) is not None)

picked = stories.pick_hook([
    {"hook": "Once upon a time a doctor drank free chai.", "opening": "A shop in the morning."},
    {"hook": "Do you know why tea is hot?", "opening": "Close-up of a teacup."},
    {"hook": "My worst customer had thirty minutes left.", "opening": "Tea seller holds a worn ledger while a pale doctor enters."},
])
check(
    "pick_hook chooses strongest non-generic hook",
    picked["hook"] == "My worst customer had thirty minutes left." and not picked["rejected"] and picked["score"] >= 7,
    picked,
)
check(
    "pick_hook flags all-generic candidates as rejected",
    stories.pick_hook(["Once upon a time.", "Do you know why?"])["rejected"] is True,
)

# 4. Ending intelligence in studio/drama.py
v2_plan = {
    "language": "en",
    "idea": {"narrator": "The tea seller, looking back late at night on the doctor."},
    "players": {"seller": {"type": "man"}, "doctor": {"type": "doctor"}},
    "scenes": [
        {"say": "My worst customer had thirty minutes left.", "speaker": "", "stage": {"place": "shop", "shot": "close", "people": [{"who": "seller", "face": "worried"}]}},
        {"say": "Ten years. Daily chai. Zero rupees.", "speaker": "", "stage": {"place": "shop", "shot": "medium", "people": [{"who": "seller", "face": "annoyed"}]}},
        {"say": "He never paid me a single coin.", "speaker": "", "stage": {"place": "shop", "shot": "close", "people": [{"who": "seller", "face": "sad"}]}},
        {"say": "Then he walked in pale and quiet.", "speaker": "", "stage": {"place": "shop", "shot": "wide", "people": [{"who": "doctor", "face": "sad"}]}},
        {"say": "Right underneath, he signed: “Paid in full.”", "speaker": "seller", "pause": 0.8, "stage": {"place": "shop", "shot": "close", "people": [{"who": "seller", "face": "relieved"}]}},
        {"say": "My worst customer had thirty minutes left.", "speaker": "", "pause": 1.2, "stage": {"place": "shop", "shot": "close", "people": [{"who": "seller", "face": "calm"}]}},
    ],
}
v2_findings = drama.findings(v2_plan)
check("detects verbatim repeated opening line in ending", any("almost word for word" in f for f in v2_findings), v2_findings)
check("detects unset narrator who also speaks via speaker", any('Set "narrator": "seller"' in f for f in v2_findings), v2_findings)

# Callback with new meaning should NOT trigger verbatim repeat
check("callback with new meaning is allowed", not drama._repeated_opening("I have one night to live.", "I had one night. And I'm so glad it was hers."))
check("exact repeat is caught", drama._repeated_opening("My worst customer had thirty minutes left.", "My worst customer had thirty minutes left."))
check("near-verbatim repeat without new core words is caught", drama._repeated_opening("My worst customer had thirty minutes left.", "My worst customer had thirty minutes left!"))

# Emotionally mismatched cheerful face on sad line
sad_smile_plan = {
    "language": "en",
    "players": {"boy": {"type": "boy"}},
    "scenes": [
        {"say": "Grandpa died three years ago.", "stage": {"place": "home", "shot": "close", "people": [{"who": "boy", "face": "happy"}]}},
    ] * 6,
}
sad_findings = drama.findings(sad_smile_plan)
check("detects cheerful face on sad line", any("cheerful face" in f for f in sad_findings), sad_findings)

# Relief/bittersweet line with happy face should NOT trigger mismatch
relief_plan = {
    "language": "en",
    "players": {"boy": {"type": "boy"}},
    "scenes": [
        {"say": "I was sorry, and then she smiled and hugged me.", "stage": {"place": "home", "shot": "close", "people": [{"who": "boy", "face": "happy"}]}},
    ],
}
check("bittersweet relief line with happy face is allowed", drama._emotional_mismatch(relief_plan["scenes"], [s["stage"] for s in relief_plan["scenes"]]) is None)

# 5. Baseline repo stories stay intact
strong = drama.findings(json.loads((ROOT / "my-stories" / "i-lied-to-a-little-boy.json").read_text(encoding="utf-8")))
weak = drama.findings(json.loads((ROOT / "my-stories" / "not-a-brain-in-a-box.json").read_text(encoding="utf-8")))
check("i-lied-to-a-little-boy passes drama.findings()", not strong, strong)
check("not-a-brain-in-a-box still flagged as LECTURE", any(f.startswith("LECTURE") for f in weak), weak)

# Telugu/Hindi/Tamil short everyday lines should not falsely trigger English-only LECTURE/cheerful checks
te_plan = {
    "language": "te",
    "narrator": "boy",
    "players": {"boy": {"type": "boy"}, "grandma": {"type": "grandma"}},
    "scenes": [
        {"say": "నేను ఎందుకు late అవుతానో తెలుసా?", "speaker": "boy", "stage": {"place": "home", "shot": "close", "people": [{"who": "boy", "face": "sad"}]}},
        {"say": "కానీ నాయనమ్మ glasses మర్చిపోతుంది.", "stage": {"place": "home", "shot": "medium", "people": [{"who": "grandma", "face": "confused"}]}},
        {"say": "నేనే వెతికి ఇవ్వాలి.", "stage": {"place": "home", "shot": "medium", "people": [{"who": "boy", "face": "happy"}]}},
        {"say": "ఈ రోజు road దాటిస్తుంటే…", "stage": {"place": "street", "shot": "full", "people": [{"who": "boy", "face": "calm"}, {"who": "grandma", "face": "happy"}]}},
        {"say": "అప్పుడు అందరికీ అర్థమైంది.", "pause": 0.6, "stage": {"place": "street", "shot": "medium", "people": [{"who": "boy", "face": "relieved"}]}},
        {"say": "ఇప్పుడు అర్థమైందా… నేను ఎందుకు late అవుతానో?", "pause": 0.8, "stage": {"place": "home", "shot": "close", "people": [{"who": "boy", "face": "happy"}]}},
    ],
}
te_findings = drama.findings(te_plan)
check("Telugu callback story has no LECTURE or narrator false alarm", not any(f.startswith(("LECTURE", "VOICES")) for f in te_findings), te_findings)
check("Telugu callback with added words is not flagged verbatim repeat", not any("almost word for word" in f for f in te_findings), te_findings)

# 6. Round-2 Clarity Rules + Unified short-line rule across VIEWER, HOLD, STORY-GUIDE.md, drama.py
check("VIEWER forbids deleting WHO/WHAT/WHY and causal connectors", "WHO did WHAT" in stories.VIEWER and "causal connectors" in stories.VIEWER)
check("VIEWER allows two or three clear short lines (not 'at most ONE')", "at most ONE" not in stories.VIEWER and "two or three" in stories.VIEWER.lower(), stories.VIEWER)
check("HOLD states unified short-line rule", "two or three" in stories.HOLD.lower() and "1 to 4 words" in stories.HOLD.lower(), stories.HOLD)
guide_text = (ROOT / "STORY-GUIDE.md").read_text(encoding="utf-8")
check("STORY-GUIDE states unified short-line rule", "two or three" in guide_text.lower() and "he ran." in guide_text.lower() and "swollen hands." in guide_text.lower())
clear_short = {"language": "en", "scenes": [{"say": "He ran."}, {"say": "No duck."}]}
check("clear short lines 'He ran.' / 'No duck.' are allowed by clarity_issues", not any("Swollen" in x or "No duck" in x or "He ran" in x for x in drama.clarity_issues(clear_short) if "Back-to-back" not in x), drama.clarity_issues(clear_short))
check("drama.findings passes i-lied-to-a-little-boy with zero STORY lines", not drama.findings(json.loads((ROOT / "my-stories" / "i-lied-to-a-little-boy.json").read_text(encoding="utf-8"))))

sixty_days = {
    "language": "en",
    "narrator": "seller",
    "players": {"seller": {"type": "man"}, "builder": {"type": "builder"}},
    "scenes": [
        {"say": "He has not paid for sixty days.", "stage": {"place": "shop", "shot": "medium", "people": [{"who": "seller", "face": "annoyed"}]}},
        {"say": "Every evening at five.", "stage": {"place": "shop", "shot": "close", "people": [{"who": "builder", "face": "calm"}]}},
        {"say": "Today, he left.", "stage": {"place": "street", "shot": "wide", "people": [{"who": "builder", "face": "sad"}]}},
        {"say": "Pay me.", "speaker": "seller", "stage": {"place": "shop", "shot": "medium", "people": [{"who": "seller", "face": "angry"}]}},
        {"say": "Swollen hands.", "pause": 0.5, "stage": {"place": "shop", "shot": "full", "people": [{"who": "seller", "face": "shocked"}]}},
        {"say": "He gave me a carved cement brick.", "stage": {"place": "shop", "shot": "close", "people": [{"who": "builder", "face": "calm"}]}},
        {"say": "Made during unpaid night shifts.", "pause": 0.8, "stage": {"place": "shop", "shot": "medium", "people": [{"who": "seller", "face": "sad"}]}},
        {"say": "It sits on my counter.", "pause": 1.2, "stage": {"place": "shop", "shot": "wide", "people": [{"who": "seller", "face": "calm"}]}},
    ],
}
c_issues = drama.clarity_issues(sixty_days)
check("clarity_issues catches back-to-back short fragments", any("Back-to-back short fragments" in c for c in c_issues), c_issues)
check("clarity_issues catches verbless 'Swollen hands.'", any("Swollen hands." in c for c in c_issues), c_issues)
check("clarity_issues catches dangling 'Made during unpaid night shifts.'", any("Made during unpaid night shifts." in c for c in c_issues), c_issues)
sixty_findings = drama.findings(sixty_days)
check("drama.findings flags CLARITY on fragmented sixty-days-of-tea", any(f.startswith("CLARITY.") for f in sixty_findings), sixty_findings)

# Indic languages must NOT be falsely flagged by clarity_issues
check("clarity_issues skips Telugu plans", not drama.clarity_issues(te_plan))
check("clarity_issues skips Hindi plans", not drama.clarity_issues({"language": "hi", "scenes": [{"say": "आज।"}, {"say": "कल।"}]}))
check("clarity_issues skips Tamil plans", not drama.clarity_issues({"language": "ta", "scenes": [{"say": "இன்று."}, {"say": "நாளை."}]}))

# 7. Fix 3 (5.3): hook, opening, and answer move together; judge is not overruled; non-English hooks skip EN word lists
from unittest import mock  # noqa: E402
from studio import brains  # noqa: E402

check("ROOM schema requires answer inside each hook option", '"answer":' in stories.ROOM.split('"hooks":')[1])
te_hook = stories.score_hook("నేను ప్రతి రోజు school కి late గా వెళ్తాను.", "Boy sitting worried.", language="te")
check("Telugu hook is not penalized by English word lists", not any("weak tension" in r for r in te_hook["reasons"]) and te_hook["score"] >= 7, te_hook)

# Judge picks hook 3 -> hook, opening, AND answer all update to option 3, NOT overruled by pick_hook()
fake_concepts = {
    "concepts": [
        {
            "title": "Test Hook Sync",
            "genre": ["emotional"],
            "hook": "Original hook.",
            "opening": "Original opening.",
            "answer": "Original answer.",
            "hooks": [
                {"hook": "My worst customer had thirty minutes left.", "opening": "Shop closeup.", "answer": "My best customer had thirty minutes left."},
                {"hook": "Every morning he drank tea and left a key.", "opening": "Key on table.", "answer": "Today the key opened my new shop."},
                {"hook": "I threw his brass coin away twice.", "opening": "Coin in bin.", "answer": "On Sunday I fished it out."},
            ],
            "plot": "A seller learns why a customer leaves small objects.",
            "engine": "Seller wants payment.",
            "feelings": ["doubt", "warmth"],
            "facts": [],
            "stop": 7, "stay": 7, "send": 7,
        },
        {"title": "Other 1", "genre": ["emotional"], "hook": "He ran away.", "opening": "Street.", "answer": "He came back.", "plot": "Plot 1.", "hooks": []},
        {"title": "Other 2", "genre": ["emotional"], "hook": "She hid the box.", "opening": "Room.", "answer": "She opened the box.", "plot": "Plot 2.", "hooks": []},
    ],
    "best": 1,
}
fake_verdicts = {
    "verdicts": [
        {"n": 1, "hook": 3, "guess": "x", "wants": "payment", "lecture": False, "points": 9, "better": ""},
        {"n": 2, "hook": 1, "guess": "x", "wants": "home", "lecture": False, "points": 5, "better": ""},
        {"n": 3, "hook": 1, "guess": "x", "wants": "secret", "lecture": False, "points": 4, "better": ""},
    ]
}


def fake_hook_ask(system, user, images=(), tell=lambda t: None, cancelled=lambda: False, need="scenes", must_see=False, craft=False):
    return (fake_concepts if need == "concepts" else fake_verdicts), "mock"


ctx_hk = {"idea": "a tea seller", "language": "en", "mix": "everyday", "genres": ["emotional"], "brand": {}, "photos": 0, "seconds": 45, "auto": False, "world": "3d"}
with mock.patch.object(brains, "ask", side_effect=fake_hook_ask):
    picked_c = stories.concepts(ctx_hk)[0]
check("judge pick updates hook, opening, and answer together without being overruled",
      picked_c["hook"] == "I threw his brass coin away twice."
      and picked_c["opening"] == "Coin in bin."
      and picked_c["answer"] == "On Sunday I fished it out.",
      picked_c)

# 8. Fix 4 (5.3): Explainer vs story detection
for story_idea in (
    "a girl who wants to learn swimming",
    "a boy asks how to say sorry to his father",
    "tips a waiter gets on a rainy night",
):
    check(f"NOT an explainer: {story_idea}", not stories.explains({"idea": story_idea}), story_idea)
for exp_idea in (
    "explain why the sky is blue",
    "how does a fridge work",
    "why do we yawn",
    "పెరుగు ఎలా తోడుకుంటుంది",
):
    check(f"IS an explainer: {exp_idea}", stories.explains({"idea": exp_idea}), exp_idea)

sys.exit(1 if wrong else 0)
