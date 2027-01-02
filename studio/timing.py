"""Audio-aware timing reconciliation using actual speech durations and word timings.

Prefers adjusting optional pauses, holds, and transitions before ever suggesting
a structural trim. Never cuts a necessary plot beat just to hit an estimate.
Shares exact lead/rest/GOES_ON/end-hold/rounding math with ``pipeline._timeline()``.
"""
import math
import re

from .plan import TEMPO

GOES_ON = re.compile(r"^(and|but|so|because|then|or|కానీ|అందుకే|మరి|అప్పుడు|और|लेकिन|इसलिए|फिर|पर|ஆனா|அதனால|அப்புறம்)\b", re.I)
SILENT_SCENE, SHORTEST, END_CARD = 2.6, 1.7, 3.0


def read_time(text):
    return max(SILENT_SCENE, 0.9 + 0.36 * len(str(text or "").split()))


def _film_min_seconds(scene):
    """Return the declared SECONDS floor for a custom `film` scene, or 0.0."""
    stage = scene.get("stage") if isinstance(scene, dict) else None
    film = stage.get("film") if isinstance(stage, dict) else None
    if not film:
        return 0.0
    from . import parts
    facts = parts.load()[0].get(str(film)) or {}
    secs = facts.get("SECONDS")
    return float(secs) if isinstance(secs, (int, float)) and secs > 0 else 0.0


def scene_lead(index, tempo="natural", pause=0.0):
    t = TEMPO.get(tempo) or TEMPO["natural"]
    base = 0.12 if index == 0 and tempo == "brisk" else 0.45 if index == 0 and tempo == "calm" else float(t["lead"])
    return base + max(0.0, float(pause or 0.0))


def _step_for(tempo, beat):
    if not beat or beat <= 0:
        return None
    step = float(beat) / 2.0
    if tempo == "calm":
        step /= 2.0
    return step


def estimate_timeline(scenes, durations, tempo="natural", beat=None, has_end_card=False, end_speech_duration=0.0, pauses=None, rests=None, end_hold=None):
    """Exact shared timing model matching ``pipeline._timeline()``.

    Returns ``(raw_total, rounded_total, scene_lengths)``.
    Cross-dissolve transitions overlap adjacent scenes and do NOT add to total duration."""
    t = TEMPO.get(tempo) or TEMPO["natural"]
    step = _step_for(tempo, beat)
    n = len(scenes or ())
    raw_total = 0.0
    rounded_total = 0.0
    lengths = []
    for i, scene in enumerate(scenes or ()):
        say = str(scene.get("say") or "")
        title = str(scene.get("title") or "")
        dur = max(float(durations[i]), 0.0) if i < len(durations or ()) else 0.0
        pause = max(0.0, float(pauses[i])) if pauses is not None and i < len(pauses) else max(0.0, float(scene.get("pause") or 0.0))
        if rests is not None and i < len(rests):
            scene_rest = max(0.0, float(rests[i]))
        elif scene.get("rest") is not None:
            scene_rest = max(0.0, float(scene["rest"]))
        else:
            scene_rest = float(t["rest"])
        if dur > 0.0:
            lead = scene_lead(i, tempo, pause)
            following = str(scenes[i + 1].get("say") or "") if i + 1 < n else ""
            if i == n - 1 and not has_end_card and end_hold is not None:
                tail = max(0.0, float(end_hold))
            elif i == n - 1 and not has_end_card and scene.get("end_hold") is not None:
                tail = max(0.0, float(scene["end_hold"]))
            else:
                tail = scene_rest * (0.6 if GOES_ON.match(following) else 1.0)
                if i == n - 1 and not has_end_card:
                    tail += float(t["end"]) - scene_rest
            length = lead + dur + tail
        elif say:
            length = read_time(say) + pause
            if i == n - 1 and not has_end_card:
                length += max(0.0, float(end_hold)) if end_hold is not None else (float(scene["end_hold"]) if scene.get("end_hold") is not None else (float(t["end"]) - float(t["rest"])))
        else:
            length = read_time(title)
            if i == n - 1 and not has_end_card:
                length += max(0.0, float(end_hold)) if end_hold is not None else (float(scene["end_hold"]) if scene.get("end_hold") is not None else (float(t["end"]) - float(t["rest"])))
        film_secs = _film_min_seconds(scene)
        if film_secs > 0.0:
            length = max(length, film_secs)
        raw_total += length
        if step is not None:
            rlen = math.ceil(max(length, SHORTEST) / step - 0.05) * step
        else:
            rlen = max(length, SHORTEST)
        lengths.append(rlen)
        rounded_total += rlen
    if has_end_card:
        card_len = END_CARD
        if end_speech_duration and end_speech_duration > 0:
            card_len = max(card_len, 0.55 + float(end_speech_duration) + 0.9)
        raw_total += card_len
        if beat and beat > 0:
            rounded_total += math.ceil(card_len / float(beat) - 0.05) * float(beat)
        else:
            rounded_total += card_len
    return raw_total, rounded_total, lengths


def _tolerance(target_seconds):
    """Acceptable +/- seconds around target (3s for ~45s, 8% for longer videos)."""
    if not target_seconds or target_seconds <= 0:
        return 0.0
    return max(3.0, round(float(target_seconds) * 0.08, 2))


def _tempo_defaults(tempo):
    t = TEMPO.get(tempo) or TEMPO["natural"]
    return {
        "lead": float(t["lead"]),
        "rest": float(t["rest"]),
        "breath": float(t["breath"]),
        "cut": float(t["cut"]) if t["cut"] is not None else 0.35,
        "end": float(t["end"]),
    }


def speech_rate_report(word_timings, durations):
    """Inspect per-scene word timings vs actual audio durations.

    Returns a list of dicts: ``{"scene", "words", "duration", "wps", "flag"}``.
    """
    report = []
    count = max(len(durations or ()), len(word_timings or ()))
    for i in range(count):
        dur = max(float(durations[i]), 0.0) if word_timings is None or i < len(durations) else 0.0
        marks = word_timings[i] if word_timings and i < len(word_timings) else ()
        words = len(marks)
        wps = round(words / dur, 2) if dur > 0.05 and words > 0 else 0.0
        flag = "ok"
        if words >= 4 and wps > 3.8:
            flag = "fast"
        elif words >= 4 and 0 < wps < 1.2:
            flag = "slow"
        report.append({"scene": i, "words": words, "duration": round(dur, 3), "wps": wps, "flag": flag})
    return report


def is_protected_scene(index, total_scenes, scene):
    """True for scenes that carry essential dramatic beats (hook, turn, climax, payoff, end)."""
    if index == 0 or index >= total_scenes - 2:
        return True
    if scene.get("required") or scene.get("plot_beat"):
        return True
    beat = str(scene.get("beat") or "").strip().lower()
    if beat in ("hook", "turn", "climax", "answer", "last", "payoff"):
        return True
    if scene.get("effect") in ("hit", "silence", "riser", "punch"):
        return True
    return False


_is_protected_scene = is_protected_scene


def reconcile_timing(
    scenes,
    durations,
    target_seconds,
    tempo="natural",
    word_timings=None,
    min_pause=0.05,
    min_rest=0.18,
    min_hold=0.6,
    min_transition=0.2,
    max_pause=1.5,
    max_hold=3.5,
    beat=None,
    has_end_card=False,
    end_speech_duration=0.0,
):
    """Reconcile scene pauses, holds, and transitions against ACTUAL audio durations.

    Uses ``estimate_timeline()`` so the reconciler models the EXACT same lead,
    ``GOES_ON`` rest, closing-card, and beat-step rounding rules as ``pipeline._timeline()``.
    """
    scenes = list(scenes or ())
    durations = [max(float(d), 0.0) for d in (durations or ())]
    n = len(scenes)
    d = _tempo_defaults(tempo)

    # Align durations defensively if caller passed fewer/more entries.
    if len(durations) < n:
        durations += [0.0] * (n - len(durations))
    elif len(durations) > n:
        durations = durations[:n]

    pauses = [max(0.0, float(s.get("pause") or 0.0)) for s in scenes]
    rests = [float(s["rest"]) if s.get("rest") is not None else (d["rest"] if i < n - 1 else 0.0) for i, s in enumerate(scenes)]
    # When a closing card is present, the final scene does NOT consume end_hold.
    end_hold = 0.0 if has_end_card else (float(scenes[-1]["end_hold"]) if n and scenes[-1].get("end_hold") is not None else d["end"]) if n else 0.0
    transition = d["cut"] if n > 1 else 0.0

    speech_total = sum(durations)
    rate_info = speech_rate_report(word_timings, durations) if word_timings else []

    def totals():
        return estimate_timeline(scenes, durations, tempo=tempo, beat=beat, has_end_card=has_end_card, end_speech_duration=end_speech_duration, pauses=pauses, rests=rests, end_hold=None if has_end_card else end_hold)

    raw_orig, orig_total, _ = totals()

    def pack(status, notes=(), adjustments=(), within=True, target_val=None):
        raw_now, now_total, _ = totals()
        t_val = float(target_val) if target_val else None
        tol_val = _tolerance(t_val) if t_val else 0.0
        return {
            "status": status,
            "target_seconds": t_val,
            "actual_speech_seconds": round(speech_total, 2),
            "original_total_seconds": round(orig_total, 2),
            "raw_reconciler_estimate_seconds": round(raw_now, 2),
            "reconciled_total_seconds": round(now_total, 2),
            "rounding_delta_seconds": round(now_total - raw_now, 2),
            "delta_seconds": round(now_total - t_val, 2) if t_val else 0.0,
            "tolerance_seconds": tol_val,
            "within_tolerance": within,
            "scene_pauses": [round(p, 3) for p in pauses],
            "scene_rests": [round(r, 3) for r in rests],
            "end_hold": None if has_end_card else round(end_hold, 3),
            "transition_seconds": round(transition, 3),
            "adjustments": list(adjustments),
            "recommended_cuts": [],
            "speech_rates": rate_info,
            "notes": list(notes),
        }

    if not target_seconds or target_seconds <= 0 or n == 0:
        return pack("ok", within=True, target_val=None)

    target = float(target_seconds)
    tol = _tolerance(target)
    adjustments = []
    notes = []

    def current_total():
        return totals()[1]

    # Check fast/slow speech rate hints.
    fast_scenes = [r["scene"] + 1 for r in rate_info if r["flag"] == "fast"]
    if fast_scenes:
        notes.append(f"Fast delivery detected in scene(s) {', '.join(map(str, fast_scenes))}; consider keeping pauses intact.")

    now = current_total()
    if abs(now - target) <= tol:
        return pack("ok", notes=notes, adjustments=[], within=True, target_val=target)

    if now > target + tol:
        excess = now - target

        # 1. Trim optional pauses first (non-dramatic before dramatic).
        order = sorted(range(n), key=lambda i: (scenes[i].get("effect") == "silence", is_protected_scene(i, n, scenes[i]), i))
        for i in order:
            if excess <= 0.05:
                break
            floor = max(min_pause, 0.25 if scenes[i].get("effect") == "silence" else min_pause)
            if pauses[i] > floor:
                take = min(pauses[i] - floor, excess)
                old = pauses[i]
                pauses[i] = old - take
                excess -= take
                adjustments.append({
                    "kind": "pause",
                    "scene": i,
                    "from": round(old, 3),
                    "to": round(pauses[i], 3),
                    "saved": round(take, 3),
                    "reason": "Trimmed optional pre-line pause before touching plot beats.",
                })

        # 2. Trim inter-scene rest gaps down to min_rest.
        if excess > 0.05:
            for i in range(n - 1):
                if excess <= 0.05:
                    break
                if rests[i] > min_rest:
                    take = min(rests[i] - min_rest, excess)
                    old = rests[i]
                    rests[i] = old - take
                    excess -= take
                    adjustments.append({
                        "kind": "rest",
                        "scene": i,
                        "from": round(old, 3),
                        "to": round(rests[i], 3),
                        "saved": round(take, 3),
                        "reason": "Tightened breathing gap between scenes.",
                    })

        # 3. Trim ending hold down to min_hold (only when there is no closing card).
        if not has_end_card and excess > 0.05 and end_hold > min_hold:
            take = min(end_hold - min_hold, excess)
            old = end_hold
            end_hold = old - take
            excess -= take
            adjustments.append({
                "kind": "hold",
                "scene": n - 1,
                "from": round(old, 3),
                "to": round(end_hold, 3),
                "saved": round(take, 3),
                "reason": "Shortened ending hold to stay near target duration.",
            })

        # 4. Trim transition/cross-fade duration down to min_transition (tightens pacing; does not change length).
        if excess > 0.05 and transition > min_transition:
            take = min(transition - min_transition, excess)
            old = transition
            transition = old - take
            adjustments.append({
                "kind": "transition",
                "scene": None,
                "from": round(old, 3),
                "to": round(transition, 3),
                "saved": round(take, 3),
                "reason": "Tightened scene transitions for brisker pacing.",
            })

        reconciled = current_total()
        within = abs(reconciled - target) <= tol
        if not within:
            still_over = round(reconciled - target, 1)
            notes.append(
                f"Still {still_over}s over {target:.1f}s after tightening pauses, rests, holds, and transitions "
                f"(actual speech is {speech_total:.1f}s). Keeping all plot beats intact; shorten wording rather than cutting a necessary scene."
            )
            status = "over_target"
        else:
            status = "adjusted"
            notes.append(
                f"Reconciled duration from {orig_total:.1f}s to {reconciled:.1f}s "
                f"(target {target:.1f}s) by adjusting pauses/holds/transitions without cutting scenes."
            )

    else:
        deficit = target - now

        # 1. Extend end hold gently up to max_hold (only when there is no closing card).
        if not has_end_card and end_hold < max_hold:
            give = min(max_hold - end_hold, deficit)
            old = end_hold
            end_hold = old + give
            deficit -= give
            adjustments.append({
                "kind": "hold",
                "scene": n - 1,
                "from": round(old, 3),
                "to": round(end_hold, 3),
                "saved": round(-give, 3),
                "reason": "Added gentle ending hold so the final line lands.",
            })

        # 2. Add subtle natural pauses before turning points / ending line.
        if deficit > 0.05:
            candidates = [i for i in range(n) if i == n - 1 or scenes[i].get("effect") in ("silence", "hit", "punch")]
            if not candidates and n >= 3:
                candidates = [n // 2, n - 1]
            for i in candidates:
                if deficit <= 0.05:
                    break
                if pauses[i] < max_pause:
                    give = min(max_pause - pauses[i], deficit, 0.6)
                    old = pauses[i]
                    pauses[i] = old + give
                    deficit -= give
                    adjustments.append({
                        "kind": "pause",
                        "scene": i,
                        "from": round(old, 3),
                        "to": round(pauses[i], 3),
                        "saved": round(-give, 3),
                        "reason": "Added natural breathing pause before key beat.",
                    })

        reconciled = current_total()
        within = abs(reconciled - target) <= tol
        if not within:
            still_under = round(target - reconciled, 1)
            notes.append(
                f"Still {still_under}s under {target:.1f}s after adding gentle holds and pauses "
                f"(actual speech is {speech_total:.1f}s). Consider enriching a beat if more runtime is needed."
            )
            status = "under_target"
        else:
            status = "adjusted"
            notes.append(
                f"Reconciled duration from {orig_total:.1f}s to {reconciled:.1f}s "
                f"(target {target:.1f}s) by adding gentle holds/pauses."
            )

    return pack(status, notes=notes, adjustments=adjustments, within=within, target_val=target)


def apply_reconciliation(scenes, report):
    """Return a shallow-copied list of scenes with reconciled pause, rest, end_hold, and transition values applied."""
    if not isinstance(report, dict):
        return [dict(s) for s in scenes]
    pauses = report.get("scene_pauses") or []
    rests = report.get("scene_rests") or []
    end_hold = report.get("end_hold")
    transition = report.get("transition_seconds")
    total = len(scenes)
    out = []
    for i, scene in enumerate(scenes):
        copy = dict(scene)
        if i < len(pauses):
            copy["pause"] = round(float(pauses[i]), 3)
        if i < len(rests):
            copy["rest"] = round(float(rests[i]), 3)
        if i == total - 1 and end_hold is not None:
            copy["end_hold"] = round(float(end_hold), 3)
        if transition is not None and total > 1:
            copy["transition"] = round(float(transition), 3)
        out.append(copy)
    return out
