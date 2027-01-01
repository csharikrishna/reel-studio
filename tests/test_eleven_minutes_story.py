"""Regression tests for the Eleven Minutes dosa short and its custom 3D-film foley.

Run: runtime\\env\\Scripts\\python.exe tests\\test_eleven_minutes_story.py
No Blender render or paid service is required for these checks.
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

    expected_films = {"dosa_delivery", "dosa_photos", "dosa_time_lapse", "dosa_bite"}
    actual_films = {
        scene.get("stage", {}).get("film")
        for scene in checked["scenes"]
        if isinstance(scene.get("stage"), dict) and scene["stage"].get("film")
    }
    check("the example plan validates", len(checked["scenes"]) == 12, str(len(checked["scenes"])))
    check("all four custom dosa films are referenced", actual_films == expected_films, str(actual_films))
    check("the story carries a clear causal engine", bool(raw.get("engine") and raw.get("retell")))
    check("the countdown connects minute 3 to minute 9", "Six minutes pass" in raw["scenes"][7]["say"] and "Minute nine" in raw["scenes"][8]["say"])
    check("the ending explicitly pays off with a bite", raw["scenes"][-1]["stage"].get("film") == "dosa_bite" and raw["scenes"][-1]["say"].startswith("Crunch."))

    good, bad = parts.load()
    check("all custom film parts pass metadata loading", not bad, str(bad))
    check("all four custom film modules are discoverable", expected_films <= {name for name, facts in good.items() if facts.get("KIND") == "film"})

    # The final crunch is aligned to the spoken word even though the scene uses a custom film.
    bite_scene = {
        "stage": {"film": "dosa_bite"},
        "say": "Crunch. Eleven minutes. Worth every crunch.",
        "start": 2.0,
        "length": 3.6,
        "words": [("Crunch.", 0.34, 0.62), ("Eleven", 0.86, 1.10)],
    }
    bite_cues = sfx.cues_for_scene(bite_scene)
    check("custom bite film receives its signature crunch cue", len(bite_cues) == 1 and abs(bite_cues[0][1] - 2.34) < 0.001, str([at for _, at in bite_cues]))
    if bite_cues:
        check("crunch cue is stereo and non-empty", bite_cues[0][0].ndim == 2 and bite_cues[0][0].shape[0] == 2 and bite_cues[0][0].shape[1] > 0)

    photo_scene = {
        "stage": {"film": "dosa_photos"},
        "say": "One photo from above. One from the side.",
        "start": 5.0,
        "length": 3.2,
        "words": [
            ("One", 0.1, 0.2), ("photo", 0.3, 0.5), ("from", 0.5, 0.7), ("above.", 0.75, 0.9),
            ("One", 1.0, 1.1), ("from", 1.1, 1.3), ("the", 1.3, 1.4), ("side.", 1.5, 1.7),
        ],
    }
    photo_cues = sfx.cues_for_scene(photo_scene)
    check("photo montage gets two shutter sounds", len(photo_cues) == 2, str([at for _, at in photo_cues]))
    check("shutters align to the two narrated angles", len(photo_cues) == 2 and abs(photo_cues[0][1] - 5.75) < 0.001 and abs(photo_cues[1][1] - 6.50) < 0.001, str([at for _, at in photo_cues]))

    delivery_cues = sfx.cues_for_scene({"stage": {"film": "dosa_delivery"}, "start": 0.0, "length": 3.0})
    clock_cues = sfx.cues_for_scene({"stage": {"film": "dosa_time_lapse"}, "start": 0.0, "length": 2.8})
    check("delivery film has three footsteps plus hot-food sizzle", len(delivery_cues) == 4 and abs(delivery_cues[-1][1] - 0.48) < 0.001)
    check("time-lapse film has three clock ticks", len(clock_cues) == 3)
    one, two = sfx.crunch(), sfx.crunch()
    check("crunch waveform is deterministic", one.shape == two.shape and (one == two).all())
    check("crunch waveform has no invalid values", bool((one == one).all()) and float(abs(one).max()) < 1.0)

    if wrong:
        raise SystemExit(f"{len(wrong)} Eleven Minutes regression checks failed: {wrong}")
    print("ALL ELEVEN MINUTES CHECKS OK")


if __name__ == "__main__":
    main()
