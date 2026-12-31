"""Unit tests for provider reliability, director plan hygiene, calm budgeting, and learning.json.

Mocks all HTTP/LLM calls so no live Gemini quota is consumed."""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studio import brains, director, learning, plan, stage_guide, stories
from studio.net import ServiceError


class TestBrainsReliability(unittest.TestCase):
    def setUp(self):
        brains.reset_health()

    def tearDown(self):
        brains.reset_health()

    def test_cooldown_for_503_and_daily_429(self):
        err_503 = ServiceError("Gemini answered with error 503. It said: UNAVAILABLE", "busy")
        self.assertEqual(brains.cooldown_for(err_503), brains.BUSY_COOLDOWN)

        err_slow = ServiceError("Gemini did not answer within 90 seconds.", "slow")
        self.assertEqual(brains.cooldown_for(err_slow), brains.BUSY_COOLDOWN)

        err_daily = ServiceError("The free limit of Gemini is used up for now.", "quota")
        err_daily.daily = True
        self.assertEqual(brains.cooldown_for(err_daily), brains.DAILY_COOLDOWN)

        err_key = ServiceError("Bad key", "key")
        self.assertEqual(brains.cooldown_for(err_key), 0)

        err_incomplete = ServiceError("Gemini gave an incomplete answer.", "incomplete")
        self.assertEqual(brains.cooldown_for(err_incomplete), 0)
        self.assertLessEqual(brains.BUSY_COOLDOWN, 60)

    def test_all_models_locked_still_tries_soonest_first(self):
        fake_brain = brains.Brain("Gemini", "https://example.test/v1", "SECRET-KEY", ("m-late", "m-soon"))
        fake_brain.offered = lambda timeout=20: ["m-late", "m-soon"]
        calls = []

        def fake_chat(brain, model, system, user, images, cancelled, patient, craft=False):
            calls.append(model)
            if len(calls) <= 2:
                raise ServiceError("503 unavailable", "busy")
            return {"scenes": [{"say": "Recovered."}]}

        with mock.patch.object(brains, "available", return_value=[fake_brain]), \
             mock.patch.object(brains, "_chat", side_effect=fake_chat):
            # First call fails on both models, locking both.
            with self.assertRaises(ServiceError):
                brains.ask("sys", "user")
            self.assertEqual(len(calls), 2)
            # Push m-late further into the future so m-soon frees soonest.
            now = time.monotonic()
            brains._tired["m-late"] = now + 1800
            brains._tired["m-soon"] = now + 30
            # Next call must NOT skip the provider; it must try m-soon first and succeed.
            answer, who = brains.ask("sys", "user")
            self.assertEqual(who, "Gemini, m-soon")
            self.assertEqual(calls[2], "m-soon")
            self.assertIn("scenes", answer)

    def test_incomplete_answer_does_not_lock_best_writer(self):
        fake_brain = brains.Brain("Gemini", "https://example.test/v1", "SECRET-KEY", ("gemini-3.5-flash",))
        fake_brain.offered = lambda timeout=20: ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash"]
        calls = []
        fail_once = [True]

        def fake_chat(brain, model, system, user, images, cancelled, patient, craft=False):
            calls.append(model)
            if fail_once[0]:
                fail_once[0] = False
                return {"wrong_key": []}  # missing `need="scenes"` -> incomplete answer
            return {"scenes": [{"say": "Good."}]}

        with mock.patch.object(brains, "available", return_value=[fake_brain]), \
             mock.patch.object(brains, "_chat", side_effect=fake_chat):
            _, who1 = brains.ask("sys", "user", craft=True)
            self.assertEqual(who1, "Gemini, gemini-3.6-flash")
            self.assertEqual(calls, ["gemini-3.8-flash", "gemini-3.6-flash"])
            # Next craft call must ask gemini-3.8-flash again (no lock!)
            calls.clear()
            _, who2 = brains.ask("sys", "user", craft=True)
            self.assertEqual(who2, "Gemini, gemini-3.8-flash")
            self.assertEqual(calls, ["gemini-3.8-flash"])

    def test_locked_non_daily_models_tried_last_after_other_provider_fails(self):
        gem = brains.Brain("Gemini", "https://gem.test/v1", "G-SECRET", ("gemini-fast", "gemini-daily"))
        gem.offered = lambda timeout=20: ["gemini-fast", "gemini-daily"]
        nv = brains.Brain("NVIDIA", "https://nv.test/v1", "N-SECRET", ("nv-model",))
        nv.offered = lambda timeout=20: ["nv-model"]
        now = time.monotonic()
        brains._tired["gemini-fast"] = now + 50
        brains._tired["gemini-daily"] = now + 1800
        brains._daily_locked.add("gemini-daily") if hasattr(brains, "_daily_locked") else None
        calls = []

        def fake_chat(brain, model, system, user, images, cancelled, patient, craft=False):
            calls.append((brain.name, model))
            if brain.name == "NVIDIA":
                raise ServiceError("NVIDIA answered with error 503", "busy")
            return {"scenes": [{"say": "Saved by Gemini."}]}

        with mock.patch.object(brains, "available", return_value=[gem, nv]), \
             mock.patch.object(brains, "_chat", side_effect=fake_chat):
            answer, who = brains.ask("sys", "user")
            self.assertEqual(who, "Gemini, gemini-fast")
            self.assertEqual(calls, [("NVIDIA", "nv-model"), ("Gemini", "gemini-fast")])
            self.assertIn("scenes", answer)

    def test_503_puts_model_on_cooldown_and_falls_back(self):
        fake_brain = brains.Brain("Gemini", "https://example.test/v1", "SUPER-SECRET-KEY-123", ("gemini-3.5-flash",))
        fake_brain.offered = lambda timeout=20: ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash"]
        calls = []

        def fake_chat(brain, model, system, user, images, cancelled, patient, craft=False):
            calls.append(model)
            if model == "gemini-3.8-flash":
                raise ServiceError("Gemini answered with error 503 using SUPER-SECRET-KEY-123", "busy")
            return {"scenes": [{"say": "Hi."}]}, None

        # _chat returns a dict directly
        def fake_chat_dict(brain, model, system, user, images, cancelled, patient, craft=False):
            calls.append(model)
            if model == "gemini-3.8-flash":
                raise ServiceError("Gemini answered with error 503 using SUPER-SECRET-KEY-123", "busy")
            return {"scenes": [{"say": "Hi."}]}

        with mock.patch.object(brains, "available", return_value=[fake_brain]), \
             mock.patch.object(brains, "_chat", side_effect=fake_chat_dict):
            answer, who = brains.ask("sys", "user", craft=True)
            self.assertEqual(who, "Gemini, gemini-3.6-flash")
            self.assertIn("scenes", answer)
            self.assertEqual(calls, ["gemini-3.8-flash", "gemini-3.6-flash"])

            # Second call should skip gemini-3.8-flash while it is cooling down!
            calls.clear()
            answer2, who2 = brains.ask("sys", "user", craft=True)
            self.assertEqual(who2, "Gemini, gemini-3.6-flash")
            self.assertEqual(calls, ["gemini-3.6-flash"])

        snap = brains.health()
        self.assertIn("gemini-3.8-flash", snap)
        self.assertTrue(snap["gemini-3.8-flash"]["cooling_down"])
        self.assertGreater(snap["gemini-3.8-flash"]["remaining_cooldown_s"], 0)
        self.assertNotIn("SUPER-SECRET-KEY-123", json.dumps(snap))
        self.assertIn("[key]", snap["gemini-3.8-flash"]["last_error"])
        self.assertEqual(snap["gemini-3.6-flash"]["ok"], 2)


class TestDirectorHygiene(unittest.TestCase):
    def _base_context(self, world="3d", tempo="natural", seconds=45):
        return {
            "language": "en",
            "mix": "everyday",
            "auto": False,
            "photos": 0,
            "count": 4,
            "seconds": seconds,
            "use": "auto",
            "can_create": True,
            "can_change": True,
            "facts": "",
            "brand": {},
            "idea": "a tea seller and a customer",
            "wish": "",
            "genres": ["emotional"],
            "world": world,
            "tempo": tempo,
            "fixed_tempo": True,
            "closing": False,
            "concept": None,
            "found": "",
            "study": None,
            "pack": None,
            "series": None,
        }

    def test_mid_video_titles_cleared(self):
        answer = {
            "title": "Ten Years of Chai",
            "retell": "A seller learns why his regular never paid.",
            "engine": "WHO wants WHAT, BUT ..., UNTIL ...",
            "narrator": "The tea seller telling his own story.",
            "voice": "male",
            "voice_style": "Quiet and warm.",
            "players": {"seller": {"type": "man"}, "doctor": {"type": "man"}},
            "scenes": [
                {"say": "He never paid.", "title": "Should be replaced", "stage": {"place": "shop", "shot": "close", "people": [{"who": "seller", "face": "calm"}]}},
                {"say": "Every morning.", "title": "Tannins reduce dietary iron absorption (AJCN)", "stage": {"place": "shop", "shot": "medium", "people": [{"who": "seller", "face": "calm"}]}},
                {"say": "Then he left.", "title": "Visual impairment increases elderly fall risk", "stage": {"place": "street", "shot": "wide", "people": [{"who": "doctor", "face": "sad"}]}},
            ],
        }
        c = self._base_context()
        built = director._plan(answer, c, photos=())
        self.assertEqual(built["scenes"][0]["title"], "Ten Years of Chai")
        self.assertEqual(built["scenes"][1]["title"], "")
        self.assertEqual(built["scenes"][2]["title"], "")
        self.assertEqual(built["narrator"], "seller")
        self.assertEqual(built["engine"], "WHO wants WHAT, BUT ..., UNTIL ...")
        self.assertEqual(built["retell"], "A seller learns why his regular never paid.")

        # Validate the produced plan passes plan.check()
        checked = plan.check(built, ROOT)
        self.assertEqual(checked["narrator"], "seller")

    def test_teller_explicit_and_inferred(self):
        cast = {"seller": {"type": "man"}, "boy": {"type": "boy"}, "grandma": {"type": "grandma"}}
        self.assertEqual(director._teller({"narrator_is": "boy", "narrator": "The seller speaks"}, cast), "boy")
        self.assertEqual(director._teller({"narrator": "The tea seller remembering it"}, cast), "seller")
        self.assertEqual(director._teller({"narrator": "the tea seller"}, cast), "seller")
        self.assertEqual(director._teller({"narrator": "the boy himself"}, cast), "boy")
        self.assertEqual(director._teller({"narrator": "The young boy himself"}, cast), "boy")
        self.assertEqual(director._teller({"narrator": "the grandmother, years later"}, cast), "grandma")
        self.assertEqual(director._teller({"narrator": "Both the seller and the boy"}, cast), "")
        self.assertEqual(director._teller({"narrator": "An unseen storyteller"}, cast), "")
        # Mentions of another player MUST return ""
        self.assertEqual(director._teller({"narrator": "a neighbour who watches the boy"}, cast), "")
        self.assertEqual(director._teller({"narrator": "a warm storyteller who loves the boy"}, cast), "")
        self.assertEqual(director._teller({"narrator": "an old friend of grandma"}, cast), "")
        self.assertEqual(director._teller({"narrator": "his mother, talking about the boy"}, cast), "")

    def test_calm_tempo_scene_budget(self):
        calm_45 = director.scene_count(45, tempo="calm")
        natural_45 = director.scene_count(45, tempo="natural")
        self.assertLess(calm_45, natural_45)
        self.assertEqual(calm_45, 9)
        self.assertEqual(natural_45, 11)

    def test_stage_guide_flags_three_identical_shots(self):
        answer = {
            "players": {"boy": {"type": "boy"}},
            "scenes": [
                {"say": "One.", "stage": {"place": "room", "shot": "medium", "people": [{"who": "boy", "face": "calm"}]}},
                {"say": "Two.", "stage": {"place": "bedroom", "shot": "medium", "people": [{"who": "boy", "face": "sad"}]}},
                {"say": "Three.", "stage": {"place": "bedroom", "shot": "medium", "people": [{"who": "boy", "face": "happy"}]}},
                {"say": "Four.", "stage": {"place": "bedroom", "shot": "medium", "people": [{"who": "boy", "face": "angry"}]}},
                {"say": "Five.", "stage": {"place": "bedroom", "shot": "close", "people": [{"who": "boy", "face": "calm"}]}},
                {"say": "Six.", "stage": {"place": "bedroom", "shot": "wide", "people": [{"who": "boy", "face": "proud"}]}},
            ],
        }
        faults = stage_guide.faults(answer)
        self.assertTrue(any("3 identical shots" in f for f in faults), f"Expected 3-identical-shots warning, got: {faults}")

    def test_genre_and_fact_guards_wired_in_plan(self):
        answer = {
            "title": "Unpaid Chai",
            "genre": ["emotional", "science"],
            "facts": [{"claim": "Tannins reduce dietary iron absorption", "check": "AJCN"}],
            "voice": "male",
            "voice_style": "Quiet.",
            "players": {"seller": {"type": "man"}},
            "scenes": [
                {"say": "He never paid.", "stage": {"place": "shop", "shot": "close", "people": [{"who": "seller", "face": "calm"}]}},
            ],
        }
        c = self._base_context()
        c["genres"] = []  # free genre prompt
        built = director._plan(answer, c, photos=())
        self.assertNotIn("science", built["idea"]["genre"])
        self.assertEqual(built["idea"]["facts"], [])

    def test_polish_rejects_destructive_gutting(self):
        original_lines = [
            "Every morning for ten years, a quiet man walked into my tiny tea shop.",
            "He ordered one hot glass of chai and sat silently by the corner window.",
            "He never brought coins, yet I poured his tea without ever asking for money.",
            "One rainy Monday he stopped coming, and I finally worried where he had gone.",
            "His daughter brought a heavy parcel that afternoon wrapped in faded brown cloth.",
            "Inside was a brass kettle he forged during his unpaid night shifts just for me.",
        ]
        answer = {
            "title": "Sixty Days of Tea",
            "viewer": "adults",
            "retell": "A seller keeps pouring tea for a quiet man who repays him with a handmade kettle.",
            "voice": "male",
            "voice_style": "Warm.",
            "players": {"seller": {"type": "man"}},
            "scenes": [
                {"say": line, "acting": f"tone {i}", "stage": {"place": "shop", "shot": "medium" if i % 2 else "close", "people": [{"who": "seller", "face": "calm"}]}}
                for i, line in enumerate(original_lines, 1)
            ],
        }
        gutted = {
            "lines": [
                {"n": 1, "say": "Today, he left."},
                {"n": 2, "say": "Pay me."},
                {"n": 3, "say": "No coins."},
                {"n": 4, "say": "Rain fell."},
                {"n": 5, "say": "Swollen hands."},
                {"n": 6, "say": "Night shift kettle."},
            ]
        }
        c = self._base_context()
        with mock.patch.object(brains, "ask", return_value=(gutted, "mock")):
            result = director.polish(answer, c)
        self.assertEqual([s["say"] for s in result["scenes"]], original_lines)

    def test_polish_rejects_single_fragment_but_keeps_clear_edit(self):
        answer = {
            "title": "Tea Shop",
            "viewer": "adults",
            "retell": "A seller pours tea every day.",
            "voice": "male",
            "voice_style": "Warm.",
            "players": {"seller": {"type": "man"}},
            "scenes": [
                {"say": "Every morning he sat beside the window with tired hands.", "acting": "warm", "stage": {"place": "shop", "shot": "close", "people": [{"who": "seller", "face": "calm"}]}},
                {"say": "He quietly smiled and pushed his empty cup across the table.", "acting": "soft", "stage": {"place": "shop", "shot": "medium", "people": [{"who": "seller", "face": "calm"}]}},
            ],
        }
        mixed = {
            "lines": [
                {"n": 1, "say": "Swollen hands."},  # gutted: < 4 words from >= 6 -> rejected
                {"n": 2, "say": "He smiled softly and pushed his empty cup toward me."},  # clear edit -> kept
            ]
        }
        c = self._base_context()
        with mock.patch.object(brains, "ask", return_value=(mixed, "mock")):
            result = director.polish(answer, c)
        self.assertEqual(result["scenes"][0]["say"], answer["scenes"][0]["say"])
        self.assertEqual(result["scenes"][1]["say"], mixed["lines"][1]["say"])

    def test_dedupe_held_things_and_stage_guide_faults(self):
        answer = {
            "title": "Kettle",
            "voice": "male",
            "voice_style": "Warm.",
            "players": {"seller": {"type": "man"}},
            "scenes": [
                {
                    "say": "He held up the heavy cup for me to see.",
                    "stage": {
                        "place": "shop",
                        "shot": "close",
                        "light": "dark",
                        "people": [{"who": "seller", "face": "calm", "holds": "cup"}],
                        "things": [{"what": "cup", "at": "right"}, {"what": "table", "at": "left"}],
                    },
                },
            ],
        }
        c = self._base_context()
        built = director._plan(answer, c, photos=())
        things_left = [t["what"] for t in built["scenes"][0]["stage"]["things"]]
        self.assertEqual(things_left, ["table"])

        faults = stage_guide.faults(answer)
        self.assertTrue(any("already in a character's hand" in f for f in faults), f"Expected duplicate prop fault: {faults}")
        self.assertTrue(any("too dim" in f for f in faults), f"Expected dark close-up fault: {faults}")


class TestLearningHelper(unittest.TestCase):
    def test_safe_noop_when_absent_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "learning.json"
            self.assertEqual(learning.load(path), {"version": 1, "entries": []})
            self.assertEqual(learning.summary(path)["count"], 0)
            self.assertIsNone(learning.summary(path)["avg_rating"])

            entry = learning.record(
                "vid-1",
                title="Chai",
                language="en",
                genre=["emotional"],
                seconds=43.2,
                retention=0.68,
                rating=5,
                notes="Strong twist.",
                path=path,
            )
            self.assertEqual(entry["rating"], 5)
            learning.record("vid-2", genre=["emotional", "funny"], retention=0.52, rating=3, path=path)

            s = learning.summary(path)
            self.assertEqual(s["count"], 2)
            self.assertAlmostEqual(s["avg_retention"], 0.6, places=4)
            self.assertAlmostEqual(s["avg_rating"], 4.0, places=2)
            self.assertEqual(s["by_genre"]["emotional"]["count"], 2)
            self.assertEqual(s["by_genre"]["funny"]["count"], 1)

        # 2. HOOKS and generate_hooks are deleted (hooks live inside ROOM / concepts(), zero extra requests)
        self.assertFalse(hasattr(stories, "HOOKS"))
        self.assertFalse(hasattr(stories, "generate_hooks"))

        # 3. learning.json CLI fields (views, drop_second) + brief() + .gitignore
        with tempfile.TemporaryDirectory() as tmp:
            lpath = Path(tmp) / "learning.json"
            self.assertEqual(learning.brief(lpath), "")
            learning.record("v1", genre=["emotional"], views=1200, drop_second=9.5, rating=5, notes="Strong twist", path=lpath)
            brief = learning.brief(lpath)
            self.assertIn("1200", brief)
            self.assertIn("9.5", brief)
            self.assertIn("emotional", brief)
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("learning.json", gitignore)

    def test_normal_story_at_most_8_requests(self):
        calls = []
        concept_resp = {
            "concepts": [
                {
                    "title": f"Idea {i}",
                    "genre": ["emotional"],
                    "hook": f"He waited at the gate {i}.",
                    "opening": "Boy at gate looking worried.",
                    "hooks": [
                        {"hook": "Once upon a time.", "opening": "A street."},
                        {"hook": f"He waited at the gate {i}.", "opening": "Boy at gate looking worried."},
                        {"hook": "Every morning he left early.", "opening": "Empty desk."},
                    ],
                    "engine": "Boy wants his mother to see him win, but he is late.",
                    "plot": "He runs every morning and arrives just in time.",
                    "answer": "He stayed at the gate. And she smiled.",
                    "feelings": ["worry", "warmth"],
                    "facts": [],
                    "stop": 7, "stay": 7, "send": 6,
                }
                for i in range(1, 4)
            ],
            "best": 1,
        }
        verdicts_resp = {"verdicts": [{"n": i, "guess": "late", "wants": "approval", "lecture": False, "points": 8 - i, "hook": 2, "better": ""} for i in range(1, 4)]}
        script_resp = {
            "title": "At the Gate",
            "genre": ["emotional"],
            "retell": "A boy waits at the gate so his mother sees him arrive on time.",
            "engine": "Boy wants his mother to see him, but he drops his bag, until she waves.",
            "narrator": "the boy himself",
            "voice": "male",
            "voice_style": "Warm and steady.",
            "players": {"boy": {"type": "boy"}, "amma": {"type": "woman"}},
            "scenes": [
                {"say": "He waited at the gate every morning.", "speaker": "", "acting": "quiet", "stage": {"place": "street", "shot": "close", "people": [{"who": "boy", "face": "worried"}]}},
                {"say": "But today the bus never came.", "speaker": "", "acting": "tense", "stage": {"place": "street", "shot": "medium", "people": [{"who": "boy", "face": "sad"}, {"who": "amma", "face": "calm"}]}},
                {"say": "So he started running toward school.", "speaker": "", "acting": "urgent", "stage": {"place": "street", "shot": "wide", "people": [{"who": "boy", "face": "determined"}]}},
                {"say": "Amma saw him and called: “Slow down.”", "speaker": "amma", "acting": "gentle", "pause": 0.6, "stage": {"place": "street", "shot": "medium", "people": [{"who": "boy", "face": "surprised"}, {"who": "amma", "face": "happy"}]}},
                {"say": "He reached her before the bell.", "speaker": "", "acting": "relieved", "stage": {"place": "street", "shot": "close", "people": [{"who": "boy", "face": "relieved"}]}},
                {"say": "He waited at the gate, smiling now.", "speaker": "", "acting": "warm", "pause": 0.8, "stage": {"place": "street", "shot": "close", "people": [{"who": "boy", "face": "happy"}]}},
            ],
        }

        def fake_ask(system, user, images=(), tell=lambda t: None, cancelled=lambda: False, need="scenes", must_see=False, craft=False):
            calls.append(need)
            if need == "concepts":
                return concept_resp, "mock"
            if need == "verdicts":
                return verdicts_resp, "mock"
            if need == "lines":
                return {"lines": []}, "mock"
            if need == "seen":
                return {"seen": [], "story": "boy waits", "lost": []}, "mock"
            if need == "better":
                return {"better": []}, "mock"
            return json.loads(json.dumps(script_resp)), "mock"

        with tempfile.TemporaryDirectory() as tmp:
            fake_pic = Path(tmp) / "p1.jpg"
            fake_pic.write_bytes(b"jpg")
            stills_ret = ({i: fake_pic for i in range(1, 7)}, {})
            prepared = director.prepare("a boy waits at the gate for his mother", seconds=30, world="3d")
            with mock.patch.object(brains, "ask", side_effect=fake_ask), \
                 mock.patch.object(director.stage, "stills", return_value=stills_ret):
                director.direct(prepared)
        self.assertLessEqual(len(calls), 8, f"Normal story used {len(calls)} requests (limit 8): {calls}")

    def test_brains_tracks_request_counts_and_plan_stores_them(self):
        brains.reset_health()
        fake_brain = brains.Brain("Gemini", "https://example.test/v1", "SKEY", ("m1", "m2"))
        fake_brain.offered = lambda timeout=20: ["m1", "m2"]
        def flaky(brain, model, system, user, images, cancelled, patient, craft=False):
            if model == "m1":
                raise ServiceError("503", "busy")
            return {"scenes": [{"say": "ok"}]}
        with mock.patch.object(brains, "available", return_value=[fake_brain]), \
             mock.patch.object(brains, "_chat", side_effect=flaky):
            brains.ask("sys", "user")
        c = brains.counts()
        self.assertEqual(c["ok"], 1, c)
        self.assertEqual(c["attempts"], 2, c)
        self.assertEqual(c["failed"], 1, c)


if __name__ == "__main__":
    unittest.main()
