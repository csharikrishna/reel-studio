"""Audio-aware timing reconciliation using actual speech durations and word timings.

Prefers adjusting optional pauses, holds, and transitions before ever suggesting
a structural trim. Never cuts a necessary plot beat just to hit an estimate.
"""
from .plan import TEMPO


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


def _is_protected_scene(index, total_scenes, scene):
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
):
    """Reconcile scene pauses, holds, and transitions against ACTUAL audio durations.

    Adjustment priority when over target:
      1. Optional pauses (protects dramatic silence pauses slightly more than filler)
      2. Scene rest gaps between lines
      3. End hold after the last spoken word
      4. Transition/cut duration
      5. Advisory note only (NEVER cuts a necessary plot beat)

    Adjustment priority when under target:
      1. End hold room
      2. Subtle pauses before dramatic beats / ending lines
      3. Advisory note if still significantly short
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
    rests = [d["rest"] if i < n - 1 else 0.0 for i in range(n)]
    lead = d["lead"] if n else 0.0
    end_hold = d["end"] if n else 0.0
    transition = d["cut"] if n > 1 else 0.0

    speech_total = sum(durations)
    # Cross-dissolve transitions overlap adjacent scenes in pipeline._draw(), so they do NOT add duration.
    original_total = lead + speech_total + sum(pauses) + sum(rests) + end_hold
    rate_info = speech_rate_report(word_timings, durations) if word_timings else []

    if not target_seconds or target_seconds <= 0 or n == 0:
        return {
            "status": "ok",
            "target_seconds": float(target_seconds) if target_seconds else None,
            "actual_speech_seconds": round(speech_total, 2),
            "original_total_seconds": round(original_total, 2),
            "reconciled_total_seconds": round(original_total, 2),
            "delta_seconds": 0.0,
            "tolerance_seconds": 0.0,
            "within_tolerance": True,
            "scene_pauses": [round(p, 3) for p in pauses],
            "scene_rests": [round(r, 3) for r in rests],
            "end_hold": round(end_hold, 3),
            "transition_seconds": round(transition, 3),
            "adjustments": [],
            "recommended_cuts": [],
            "speech_rates": rate_info,
            "notes": [],
        }

    target = float(target_seconds)
    tol = _tolerance(target)
    adjustments = []
    notes = []

    def current_total():
        return lead + speech_total + sum(pauses) + sum(rests) + end_hold

    # Check fast/slow speech rate hints.
    fast_scenes = [r["scene"] + 1 for r in rate_info if r["flag"] == "fast"]
    if fast_scenes:
        notes.append(f"Fast delivery detected in scene(s) {', '.join(map(str, fast_scenes))}; consider keeping pauses intact.")

    now = current_total()
    if abs(now - target) <= tol:
        return {
            "status": "ok",
            "target_seconds": target,
            "actual_speech_seconds": round(speech_total, 2),
            "original_total_seconds": round(original_total, 2),
            "reconciled_total_seconds": round(now, 2),
            "delta_seconds": round(now - target, 2),
            "tolerance_seconds": tol,
            "within_tolerance": True,
            "scene_pauses": [round(p, 3) for p in pauses],
            "scene_rests": [round(r, 3) for r in rests],
            "end_hold": round(end_hold, 3),
            "transition_seconds": round(transition, 3),
            "adjustments": [],
            "recommended_cuts": [],
            "speech_rates": rate_info,
            "notes": notes,
        }

    if now > target + tol:
        excess = now - target

        # 1. Trim optional pauses first (non-dramatic before dramatic).
        order = sorted(range(n), key=lambda i: (scenes[i].get("effect") == "silence", _is_protected_scene(i, n, scenes[i]), i))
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

        # 3. Trim ending hold down to min_hold.
        if excess > 0.05 and end_hold > min_hold:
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

        # 4. Trim transition/cross-fade duration down to min_transition.
        if excess > 0.05 and transition > min_transition:
            take = min(transition - min_transition, excess)
            old = transition
            transition = old - take
            excess -= take
            adjustments.append({
                "kind": "transition",
                "scene": None,
                "from": round(old, 3),
                "to": round(transition, 3),
                "saved": round(take, 3),
                "reason": "Tightened scene transitions.",
            })

        reconciled = current_total()
        within = abs(reconciled - target) <= tol
        if not within:
            still_over = round(reconciled - target, 1)
            notes.append(
                f"Still {still_over}s over {target:.1f}s after tightening pauses, rests, holds, and transitions "
                f"(actual speech is {speech_total:.1f}s). Keeping all plot beats intact; shorten wording rather than cutting a necessary scene."
            )
            # Never auto-cut necessary beats; only report if a caller inspects optional hints.
            status = "over_target"
        else:
            status = "adjusted"
            notes.append(
                f"Reconciled duration from {original_total:.1f}s to {reconciled:.1f}s "
                f"(target {target:.1f}s) by adjusting pauses/holds/transitions without cutting scenes."
            )

    else:
        deficit = target - now

        # 1. Extend end hold gently up to max_hold.
        if end_hold < max_hold:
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
                f"Reconciled duration from {original_total:.1f}s to {reconciled:.1f}s "
                f"(target {target:.1f}s) by adding gentle holds/pauses."
            )

    return {
        "status": status,
        "target_seconds": target,
        "actual_speech_seconds": round(speech_total, 2),
        "original_total_seconds": round(original_total, 2),
        "reconciled_total_seconds": round(current_total(), 2),
        "delta_seconds": round(current_total() - target, 2),
        "tolerance_seconds": tol,
        "within_tolerance": within,
        "scene_pauses": [round(p, 3) for p in pauses],
        "scene_rests": [round(r, 3) for r in rests],
        "end_hold": round(end_hold, 3),
        "transition_seconds": round(transition, 3),
        "adjustments": adjustments,
        "recommended_cuts": [],
        "speech_rates": rate_info,
        "notes": notes,
    }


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
