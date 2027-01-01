"""Regression checks for the Eleven Minutes story, film routing, and word-timed foley.

Run: runtime\\env\\Scripts\\python.exe tests\\test_eleven_minutes_story.py
These checks do not require Blender and do not replace a local render review.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio import parts, plan, sfx  # noqa: E402

wrong = []


def check(label, condition, detail=""):
    print(("ok     " if condition else "WRONG  ") + label + ("" if condition else f": {detail}"))
    if not condition:
        wrong.append(label)


def main():
    story_path = ROOT / "examples" / "eleven-minutes.json"
    raw = json.loads(story_path.read_text(encoding="utf-8"))
    checked = plan.check(raw, story_path.parent)

    expected_films = {"dosa_countdown", "dosa_bite"}
    film_scenes = [
        scene for scene in checked["scenes"]
        if isinstance(scene.get("stage"), dict) and scene["stage"].get("film")
    ]
    actual_films = {scene["stage"]["film"] for scene in film_scenes}
    check("the example plan validates", len(checked["scenes"]) == 8, str(len(checked["scenes"])))
    check("the story uses no more than two custom films", len(film_scenes) <= 2, str(actual_films))
    check("both custom films are referenced exactly once", actual_films == expected_films and len(film_scenes) == 2, str(actual_films))
    check("every spoken line is at most twelve words", max(len(s["say"].split()) for s in checked["scenes"]) <= 12)
    check("countdown preserves the one / three / six-minute sequence",
          "minute one" in raw["scenes"][2]["say"].lower()
          and "minute three" in raw["scenes"][2]["say"].lower()
          and "six minutes pass" in raw["scenes"][2]["say"].lower(),
          raw["scenes"][2]["say"])
    check("final line pays off with a bite", raw["scenes"][-1]["stage"].get("film") == "dosa_bite"
          and raw["scenes"][-1]["say"].startswith("Crunch."))
    check("the Yummy complaint stays in the dosa narrator's voice",
          not checked["scenes"][3]["speaker"])

    good, bad = parts.load()
    check("all custom part metadata loads without faults", not bad, str(bad))
    film_names = {name for name, facts in good.items() if facts.get("KIND") == "film"}
    check("the two films are discoverable", expected_films <= film_names, str(expected_films - film_names))
    obsolete_films = {"dosa_delivery", "dosa_photos", "dosa_time_lapse"}
    check("obsolete one-purpose film references are gone",
          not (obsolete_films & actual_films), str(actual_films))
    check("obsolete one-purpose film modules are removed",
          not (obsolete_films & set(good)), str(obsolete_films & set(good)))

    # The phone is a real, supported transition from Arjun to Ammamma.
    handover = checked["scenes"][5]["stage"]
    transfer = (handover.get("then") or {}).get("people") or []
    check("Ammamma's phone handover is validated as a pass",
          len(transfer) == 1 and transfer[0].get("action") == "pass"
          and transfer[0].get("target") == "phone" and transfer[0].get("to") == "ammamma",
          str(transfer))

    # Countdown film foley: three delivery footsteps, hot-food sizzle, three shutters, and clock ticks.
    countdown_scene = {
        "stage": {"film": "dosa_countdown"},
        "say": "Delivered at minute one. Photos at minute three. Six minutes pass.",
        "start": 2.0,
        "length": 5.3,
        "words": [
            ("Delivered", 0.1, 0.3), ("at", 0.3, 0.4), ("minute", 0.4, 0.6), ("one.", 0.6, 0.8),
            ("Photos", 1.35, 1.58), ("at", 1.58, 1.72), ("minute", 1.72, 1.9), ("three.", 1.9, 2.2),
            ("Six", 2.4, 2.6), ("minutes", 2.6, 2.9), ("pass.", 2.9, 3.2),
        ],
    }
    countdown_cues = sfx.cues_for_scene(countdown_scene)
    countdown_times = [at for _, at in countdown_cues]
    check("countdown film generates all ten intended foley cues", len(countdown_cues) == 10,
          str(countdown_times))
    check("countdown shutters are word-anchored to Photos",
          sum(1 for at in countdown_times if 3.35 <= at <= 4.20) == 3,
          str(countdown_times))
    expected_ticks = [2.0 + 5.3 * fraction for fraction in (0.70, 0.80, 0.90)]
    check("clock ticks are distributed across the last third of the scene",
          all(any(abs(at - expected) < 0.001 for at in countdown_times) for expected in expected_ticks),
          str(countdown_times))

    bite_scene = {
        "stage": {"film": "dosa_bite"},
        "say": "Crunch. Eleven minutes. Worth every crunch.",
        "start": 8.0,
        "length": 3.6,
        "words": [("Crunch.", 0.34, 0.62), ("Eleven", 0.86, 1.10)],
    }
    bite_cues = sfx.cues_for_scene(bite_scene)
    check("final bite film receives a crunch aligned to the word",
          len(bite_cues) == 1 and abs(bite_cues[0][1] - 8.34) < 0.001,
          str([at for _, at in bite_cues]))
    if bite_cues:
        check("crunch cue is stereo and non-empty",
              bite_cues[0][0].ndim == 2 and bite_cues[0][0].shape[0] == 2
              and bite_cues[0][0].shape[1] > 0)

    one, two = sfx.crunch(), sfx.crunch()
    check("crunch waveform is deterministic", one.shape == two.shape and (one == two).all())
    check("crunch waveform has no invalid values",
          bool((one == one).all()) and float(abs(one).max()) < 1.0)

    dosa_source = (ROOT / "parts" / "restaurant" / "dosa.py").read_text(encoding="utf-8")
    bite_source = (ROOT / "parts" / "restaurant" / "dosa_bite.py").read_text(encoding="utf-8")
    check("dosa model exposes a removable bite end", '["dosa_bite_end"] = True' in dosa_source)
    check("bite film removes the end and releases falling crumbs",
          'kit.show(bite_end, t < 0.20)' in bite_source and "crumb.location" in bite_source)
    check("bite uses a hand-held piece and opens the mouth at the bite",
          'hands["hand-1"] = ' in bite_source and 'mouth = "open" if 0.11 <= t <= 0.25' in bite_source)
    check("boy stands beside the table and reaches the dosa cleanly",
          "boy.handle.location = (1.12, -0.45, 0)" in bite_source
          and "bite_target = (0.98, -1.02, 2.16)" in bite_source
          and "kit.box((1.90, 1.38, 0.10)" in bite_source)

    countdown_source = (ROOT / "parts" / "restaurant" / "dosa_countdown.py").read_text(encoding="utf-8")
    check("steam is visible while fresh and fades during the clock transition",
          "puff.hide_render = False" in countdown_source
          and "puff.hide_render = fade >= 0.995" in countdown_source)
    check("steam wisps follow the dosa through the delivery hand-off",
          "puff.parent = dosa.handle" in countdown_source
          and "local_origin" in countdown_source)
    check("delivery waiter exits rather than running in place",
          "kit.show(kit.family(waiter.handle), t < 0.60)" in countdown_source)

    if wrong:
        raise SystemExit(f"{len(wrong)} Eleven Minutes regression checks failed: {wrong}")
    print("ALL ELEVEN MINUTES CHECKS OK")


if __name__ == "__main__":
    main()
