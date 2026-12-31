"""From plan to finished video: voice, pictures, timing, drawing, sound, check."""
import hashlib
import json
import logging
import math
import os
import re
import time
import wave
from collections import deque
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

from . import ai, brains, cloud, continuity, dialogue, enlarge, little, metadata as meta_mod, motion, music, pictures as makers, plan as plans, quality, render, sfx, stage, stock, thumbnail as thumb_mod, timing as timing_mod, voice
from .common import FPS, RATE, SHAPES, Cancelled, StudioError, fingerprint, run_ffmpeg, settings, write_json

logger = logging.getLogger(__name__)

GOES_ON = re.compile(r"^(and|but|so|because|then|or|కానీ|అందుకే|మరి|అప్పుడు|और|लेकिन|इसलिए|फिर|पर|ஆனா|அதனால|அப்புறம்)\b", re.I)  # this line continues the last one
SILENT_SCENE, SHORTEST, END_CARD = 2.6, 1.7, 3.0
LONG_SHOT = 4.4                 # a photo held longer than this gets a second, closer camera
PEAK_CEILING_DB = -1.0          # target maximum true peak (dBTP) for exported audio


def limit_peak(mixed, ceiling_db=PEAK_CEILING_DB):
    """Apply a clean peak safety clamp targeting <= ``ceiling_db`` dBFS.

    Uses uniform gain attenuation rather than harsh per-sample clipping when the
    mix exceeds the ceiling, keeping dynamics intact and preventing 0+ dB peaks.
    """
    if mixed is None or not mixed.size:
        return mixed
    ceiling = float(10.0 ** (ceiling_db / 20.0))
    peak = float(np.max(np.abs(mixed)))
    if peak <= ceiling or peak <= 0.0:
        return mixed
    return (mixed * (ceiling / peak)).astype(np.float32)


def _measure_true_peak(path):
    """Measure true peak (dBTP) of a media file using ffmpeg ebur128. Returns float or None."""
    import subprocess
    from .common import ffmpeg, quiet_window
    done = subprocess.run(
        [ffmpeg(), "-hide_banner", "-nostdin", "-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, **quiet_window(),
    )
    text = done.stderr.decode("utf-8", "replace")
    peaks = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", text)
    if not peaks or peaks[-1] == "-inf":
        return None
    try:
        return float(peaks[-1])
    except ValueError:
        return None


def master_filter(target_db=PEAK_CEILING_DB):
    """Build ffmpeg mastering filter: gentle 70 Hz rumble cut + oversampled true-peak limiter."""
    # Leave ~1.0 dB headroom below target_db so AAC encoding cannot overshoot above target_db.
    limit_linear = round(10.0 ** ((target_db - 1.0) / 20.0), 4)
    return f"highpass=f=70,aresample=192000,alimiter=limit={limit_linear}:attack=2:release=60:level=false,aresample={RATE}"


def clamp_video_peak(path, target_db=PEAK_CEILING_DB, notes=None):
    """Ensure the finished video's audio true peak is <= ``target_db`` dBTP.

    Re-encodes only the audio stream (``-c:v copy``) with a gentle high-pass rumble
    cut and oversampled true-peak limiter if the measured peak exceeds ``target_db``.
    Returns the final peak.
    """
    peak = _measure_true_peak(path)
    if peak is None or peak <= target_db:
        return peak
    tmp = path.with_suffix(".peak.mp4")
    try:
        run_ffmpeg(
            "-i", path, "-c:v", "copy",
            "-af", master_filter(target_db),
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            tmp,
        )
        tmp.replace(path)
        fixed_peak = _measure_true_peak(path)
        if notes is not None:
            notes.append(f"Audio true-peak limiter applied: clamped {peak:.1f} dBTP down to {fixed_peak if fixed_peak is not None else target_db:.1f} dBTP.")
        return fixed_peak
    finally:
        tmp.unlink(missing_ok=True)


def check_duration(actual_seconds, target_seconds, tolerance=None):
    """Compare actual vs target duration. Returns ``(ok, note_or_none)``.

    For a 45s target, the default tolerance is ±3.0s (42.0–48.0s).
    For longer targets (>45s), tolerance scales to ``max(3.0, target * 0.08)``.
    """
    if target_seconds is None or target_seconds <= 0:
        return True, None
    tol = tolerance if tolerance is not None else (3.0 if target_seconds <= 45 else max(3.0, round(target_seconds * 0.08, 1)))
    low, high = target_seconds - tol, target_seconds + tol
    if low <= actual_seconds <= high:
        return True, None
    diff = actual_seconds - target_seconds
    direction = "over" if diff > 0 else "under"
    return False, f"Duration check: video is {actual_seconds:.1f}s, {diff:+.1f}s {direction} the {target_seconds:.1f}s target (expected {low:.1f}-{high:.1f}s)."


class Progress:
    """Turns the steps of a job into one bar from 0 to 1."""

    def __init__(self, tell=None, cancelled=None):
        self.tell = tell or (lambda text, part: None)
        self.stopped = cancelled or (lambda: False)
        self.low, self.high = 0.0, 1.0

    def stage(self, low, high):
        self.low, self.high = low, high

    def say(self, text, part=0.0):
        if self.stopped():
            raise Cancelled()
        self.tell(text, self.low + (self.high - self.low) * min(max(part, 0), 1))


def _open(folder):
    try:
        raw = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise StudioError(f"There is no plan.json in {folder}.") from exc
    except ValueError as exc:
        raise StudioError(f"plan.json is not valid JSON: {exc}") from exc
    plan = plans.check(raw, folder)
    plan["notes"] = [str(n) for n in (raw.get("idea") or {}).get("notes") or []] if isinstance(raw.get("idea"), dict) else []
    (folder / "cache").mkdir(exist_ok=True)
    return plan, SHAPES[plan["shape"]]


def _created(plan, folder, size, progress, budget, notes):
    """Create the pictures the plan asks for and note what every scene shows, for the storyboard."""
    forms = {i: s["stage"] for i, s in enumerate(plan["scenes"]) if s["stage"]}
    for index, form in forms.items():
        info = stage.route_info(form)
        plan["scenes"][index]["route"] = info
        if info["unsupported"]:
            raise StudioError(f"Scene {index + 1} requests unsupported 3D action(s): {', '.join(info['unsupported'])}.")
    built = stage.render(forms, plan["players"], size, stage.CACHE, progress.say, progress.stopped, notes)
    for index, place in built.items():
        plan["scenes"][index].update(stage_folder=place, media=place / "base.png", picture="", references=[])
    made = makers.create(plan, folder, size, progress.say, progress.stopped, budget, notes)
    story = []
    for index, scene in enumerate(plan["scenes"]):
        if index in made:
            scene["media"] = made[index]
        elif not scene["media"] and scene["references"]:
            scene["media"] = scene["references"][0]
        file = scene["media"]
        story.append({"file": file.relative_to(folder).as_posix() if file and folder in file.parents else None, "made": index in made})
    write_json(folder / "story.json", {"scenes": story, "notes": notes})


def storyboard(folder, tell=None, cancelled=None):
    """Only the pictures, so they can be looked at and changed before the video is made."""
    folder = folder.resolve()
    progress = Progress(tell, cancelled)
    plan, size = _open(folder)
    notes = plan["notes"]
    _created(plan, folder, size, progress, cloud.Budget(folder), notes)
    progress.say("The pictures are ready", 1)
    return {"notes": notes}


def make(folder, tell=None, cancelled=None):
    """Render `folder`/plan.json. Returns a dictionary that describes the result."""
    began = time.monotonic()
    folder = folder.resolve()
    progress = Progress(tell, cancelled)
    plan, size = _open(folder)
    cache, notes, budget = folder / "cache", plan["notes"], cloud.Budget(folder)

    has_stage = any(s["stage"] for s in plan["scenes"])
    if has_stage:
        # Voice synthesis runs on CPU while Blender renders 3D scenes on the GPU.
        speech_notes = []
        voice_progress = Progress(lambda text, part: None, progress.stopped)
        progress.stage(0.0, 0.26)
        with ThreadPoolExecutor(max_workers=1) as pool:
            voice_job = pool.submit(_speech, plan, cache, voice_progress, speech_notes)
            beat = music.beat_seconds(plan["music"] if isinstance(plan["music"], str) else "warm")
            _created(plan, folder, size, progress, budget, notes)
            speech, end_speech = voice_job.result()
        notes += speech_notes
    else:
        progress.stage(0.0, 0.08)
        speech, end_speech = _speech(plan, cache, progress, notes)
        beat = music.beat_seconds(plan["music"] if isinstance(plan["music"], str) else "warm")
        progress.stage(0.08, 0.26)
        _created(plan, folder, size, progress, budget, notes)
    timeline, total = _timeline(plan, speech, end_speech, beat)
    raw_head = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    target_seconds = raw_head.get("seconds") or ((raw_head.get("idea") or {}).get("seconds") if isinstance(raw_head.get("idea"), dict) else None)
    timing_summary = None
    if target_seconds:
        try:
            target_f = float(target_seconds)
            pre_total = total
            if speech:
                speech_durs = [len(speech[i][0]) / RATE if i in speech else 0.0 for i in range(len(plan["scenes"]))]
                word_timings = [timeline[i]["words"] for i in range(len(plan["scenes"]))]
                rec = timing_mod.reconcile_timing(plan["scenes"], speech_durs, target_f, tempo=plan["tempo"], word_timings=word_timings)
                # Apply reconciled pauses, rests, end_hold, and transitions and REBUILD the timeline.
                if rec.get("adjustments"):
                    plan["scenes"] = timing_mod.apply_reconciliation(plan["scenes"], rec)
                    timeline, total = _timeline(plan, speech, end_speech, beat)
                timing_summary = {
                    "target_seconds": target_f,
                    "pre_reconciled_seconds": round(pre_total, 2),
                    "reconciled_seconds": round(rec.get("reconciled_total_seconds", total), 2),
                    "final_seconds": round(total, 2),
                    "status": rec.get("status", "ok"),
                    "adjustments": len(rec.get("adjustments") or ()),
                }
                for rn in rec.get("notes") or []:
                    if rn not in notes:
                        notes.append(rn)
            dur_ok, dur_note = check_duration(total, target_f)
            if not dur_ok and dur_note:
                notes.append(dur_note)
        except Exception as exc:
            logger.warning("Timing reconciliation failed: %s", exc, exc_info=True)
            notes.append(f"Timing reconciliation skipped due to error: {exc}")
    if has_stage:
        try:
            for ci in continuity.check_continuity(raw_head)[:3]:
                msg = f"Continuity: {ci}"
                if msg not in notes:
                    notes.append(msg)
        except Exception as exc:
            logger.warning("Continuity check failed: %s", exc, exc_info=True)
            notes.append(f"Continuity check skipped due to error: {exc}")

    progress.stage(0.26, 0.32)
    pictures = [_picture(scene, size, cache, progress, number, len(timeline), notes) for number, scene in enumerate(timeline, 1)]
    accent = _accent(plan["brand"]["color"], pictures)

    progress.stage(0.32, 0.74)
    clips = _clips(plan, timeline, pictures, size, cache, budget, progress, notes)
    used_ai = len(clips)
    progress.stage(0.74 if used_ai else 0.32, 0.96)
    shots = _shots(plan, timeline, pictures, clips, size, accent)

    output = folder / "video.mp4"
    draft = folder / "rendering.mp4"
    try:
        sound = _sound(plan, timeline, total, beat, cache, clips)
        codec = render.encoder()
        try:
            _draw(plan, timeline, shots, total, size, accent, sound, draft, progress, codec)
        except StudioError:
            if codec == render.PLAIN:
                raise
            _draw(plan, timeline, shots, total, size, accent, sound, draft, progress, render.PLAIN)  # the card gave up half way
        progress.stage(0.96, 1.0)
        progress.say("Checking the finished video")
        clamp_video_peak(draft, PEAK_CEILING_DB, notes)
        facts, problems = quality.inspect(draft, total, bool(speech or end_speech), [e["speech"] for e in timeline if e["speech"]])
        cover = folder / "cover.jpg"
        run_ffmpeg("-ss", f"{min(1.6, total / 3):.2f}", "-i", draft, "-frames:v", 1, "-q:v", 3, "-update", 1, cover)
        draft.replace(output)
        thumb_path = cover
        try:
            thumb_path = thumb_mod.build_thumbnail(output, folder, plan=raw_head, timeline=timeline, title=plan.get("title"))
        except Exception as exc:
            notes.append(f"Thumbnail selection fell back to cover.jpg: {exc}")
    finally:
        draft.unlink(missing_ok=True)
        for shot in {id(s): s for scene in shots for _, s in scene}.values():
            clip = getattr(getattr(shot, "inner", shot), "clip", None)
            if clip is not None:
                clip.store.close()
    raw = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    req_counts = (raw.get("idea") or {}).get("requests") if isinstance(raw.get("idea"), dict) else None
    result = {
        "video": str(output), "cover": str(cover), "thumbnail": str(thumb_path), "scenes": len(plan["scenes"]), "ai_clips": used_ai, "spent_usd": round(budget.spent, 2),
        "voice": plan["voice"] if speech or end_speech else "none", "took_seconds": round(time.monotonic() - began),
        **({"requests": req_counts} if req_counts else {}),
        **({"timing": timing_summary} if timing_summary else {}),
        "check": facts, "problems": problems, "notes": notes,
    }
    try:
        meta = meta_mod.build_metadata(raw, result=result, timeline=timeline, thumbnail_path=str(thumb_path))
        meta_path = meta_mod.write_metadata(folder, meta)
        result["metadata"] = str(meta_path)
    except Exception as exc:
        notes.append(f"Metadata generation skipped: {exc}")
    if raw.get("series"):
        from . import series
        series.remember(raw["series"], raw)
    progress.say("Done", 1)
    return result


# ------------------------------------------------------------------- voice

def _speech(plan, cache, progress, notes):
    """Voice for every scene and the closing card: own recordings first, then the narrator, then every character.
    Returns {scene: (samples, words, who speaks when)} and the same for the card."""
    end = plan["end"]["say"] if plan["end"] else ""
    spoken = {}
    for i, s in enumerate(plan["scenes"]):
        if s["recording"]:
            audio, words = voice.recording(s["recording"], s["say"], cache)
            spoken[i] = (audio, words, [(s["speaker"], 0.0, len(audio) / RATE)])
    lines = {i: [(s["speaker"] if theirs else "", text) for theirs, text in dialogue.parts(s["say"], s["speaker"])] for i, s in enumerate(plan["scenes"]) if s["say"] and i not in spoken}
    lines = {i: parts for i, parts in lines.items() if parts}
    if end:
        lines[-1] = [("", end)]
    if plan["voice"] == "none" or not lines:
        return spoken, None
    acting = {i: plan["scenes"][i]["acting"] if i >= 0 else "" for i in lines}
    made, narrator = {}, plan["narrator"]

    def read(who, wanted, slower=1.0, pitch=1.0):
        """All lines of one voice. `who` are the names that use it."""
        mine = [(i, n) for i, parts in lines.items() for n, (name, _) in enumerate(parts) if name in who]
        if not mine:
            return wanted
        parts, used, remarks = voice.record([dialogue.spoken(lines[i][n][1]) for i, n in mine], wanted, plan["language"], plan["voice_style"] if "" in who else "", cache, [acting[i] for i, _ in mine], plan["tempo"], progress.say, progress.stopped, slower)
        notes.extend(r for r in remarks if r not in notes)
        if used != wanted and wanted not in ("auto", "auto-male", "") and not any(used.split(":")[-1] in r for r in remarks):
            label_who = "Narrator" if "" in who else next(iter(who)).capitalize()
            fallback_note = f"{label_who} voice fell back from {wanted} to {used}."
            if fallback_note not in notes:
                notes.append(fallback_note)
        made.update({key: dialogue.higher(*part, pitch) for key, part in zip(mine, parts)})
        return used

    try:
        plan["voice"] = read({"", narrator}, plan["voice"])
        assigned_cast = dialogue.cast(plan["players"], narrator, plan["voices"], plan["voice"], plan["language"])
        plan["voice_identities"] = {}
        if narrator:
            plan["voice_identities"][narrator] = dialogue.character_identity(narrator, (plan.get("players") or {}).get(narrator), plan["voice"], 1.0)
        for name, (wanted, pitch) in assigned_cast.items():
            if name == narrator:
                continue
            simple = voice.maker(wanted) not in ("gemini", "sarvam", "server")
            pitch = pitch if simple else min(max(pitch, 0.95), 1.10)
            try:
                used = read({name}, wanted, pitch if simple else 1.0, pitch)
                plan["voice_identities"][name] = dialogue.character_identity(name, (plan.get("players") or {}).get(name), used, pitch)
            except voice.Cancelled:
                raise
            except StudioError as exc:
                notes.append(f"{name.capitalize()} is spoken by the narrator: {exc}")
                used = read({name}, plan["voice"])
                plan["voice_identities"][name] = {**dialogue.character_identity(name, (plan.get("players") or {}).get(name), used, 1.0), "fallback_to_narrator": True}
    except voice.Cancelled:
        raise
    except StudioError as exc:
        # One missing voice must not cost the whole video.
        notes.append(f"Made without a voice: {exc}")
        return spoken, None
    for i, parts in lines.items():
        spoken[i] = dialogue.join([(name, text, *made[(i, n)]) for n, (name, text) in enumerate(parts)])
    return {i: v for i, v in spoken.items() if i >= 0}, spoken.get(-1)


def _read_time(text):
    return max(SILENT_SCENE, 0.9 + 0.36 * len(text.split()))


def _span(turns, who):
    """From when to when somebody speaks in a line."""
    mine = [(a, b) for name, a, b in turns if name == who]
    return min(a for a, _ in mine), max(b for _, b in mine)


def _timeline(plan, speech, end_speech, beat):
    """Scene lengths follow the voice, rounded up to the music's half beat so cuts land on it."""
    step, tempo = beat / 2, plans.TEMPO[plan["tempo"]]
    if plan["tempo"] == "calm":
        step /= 2  # the breath of the voice matters more than the beat
    timeline, now = [], 0.0
    last_idx = len(plan["scenes"]) - 1
    for index, scene in enumerate(plan["scenes"]):
        entry = {**scene, "index": index, "start": now, "words": [], "speech": None, "turn": 0.0, "mouths": {}}
        scene_rest = float(scene["rest"]) if scene.get("rest") is not None else tempo["rest"]
        scene_end_hold = float(scene["end_hold"]) if scene.get("end_hold") is not None else None
        if index in speech:
            audio, words, turns = speech[index]
            lead = (0.12 if index == 0 and plan["tempo"] == "brisk" else 0.45 if index == 0 and plan["tempo"] == "calm" else tempo["lead"]) + scene["pause"]
            following = plan["scenes"][index + 1]["say"] if index + 1 < len(plan["scenes"]) else ""
            if index == last_idx and not plan["end"] and scene_end_hold is not None:
                # Reconciled end_hold replaces the trailing rest cleanly (no double-counting).
                tail = scene_end_hold
            else:
                tail = scene_rest * (0.6 if GOES_ON.match(following) else 1.0)
                if index == last_idx and not plan["end"]:
                    tail += tempo["end"] - scene_rest
            length = lead + len(audio) / RATE + tail
            entry["said"] = now + lead + len(audio) / RATE
            entry["speech"] = (audio, now + lead)
            entry["words"] = [(w, a + lead, b + lead) for w, a, b in words]
            speaker_turns = dialogue.speaker_spans(turns, plan.get("narrator") or "")
            entry["mouths"] = {"*": (lead, dialogue.mouth(audio)), **{who: (lead, dialogue.mouth_for_turns(audio, intervals)) for who, intervals in speaker_turns.items() if who}}
            entry["turn"] = lead  # the moment when the first word falls
        elif scene["say"]:
            length = _read_time(scene["say"]) + scene["pause"]
            if index == last_idx and not plan["end"] and scene_end_hold is not None:
                length += scene_end_hold
            elif index == last_idx and not plan["end"]:
                length += tempo["end"] - tempo["rest"]
            words = scene["say"].split()
            edges = np.linspace(0.3 + scene["pause"], length - 0.4, len(words) + 1)
            entry["words"] = [(w, float(edges[i]), float(edges[i + 1])) for i, w in enumerate(words)]
        else:
            length = _read_time(scene["title"])
            if index == last_idx and not plan["end"] and scene_end_hold is not None:
                length += scene_end_hold
            elif index == last_idx and not plan["end"]:
                length += tempo["end"] - tempo["rest"]
        length = math.ceil(max(length, SHORTEST) / step - 0.05) * step
        entry["length"] = length
        now += length
        timeline.append(entry)
    if plan["end"]:
        length = END_CARD
        entry = {"say": plan["end"]["say"], "title": "", "media": None, "camera": "push_in", "motion": "", "search": "", "sound": "", "roman": "", "strong": "", "pause": 0.0, "effect": "", "turn": 0.0, "visuals": "photo", "index": len(timeline),
                 "start": now, "words": [], "speech": None, "end": True, "mouths": {}}
        if end_speech:
            entry["speech"] = (end_speech[0], now + 0.55)
            length = max(length, 0.55 + len(end_speech[0]) / RATE + 0.9)
        entry["length"] = math.ceil(length / beat - 0.05) * beat
        now += entry["length"]
        timeline.append(entry)
    return timeline, now


# ---------------------------------------------------------------- pictures

def _picture(scene, size, cache, progress, number, count, notes):
    """Load what a scene shows: a photo with its depth, a clip, or nothing."""
    if scene.get("end"):
        return {"kind": "none"}
    progress.say(f"Studying the pictures ({number} of {count})", number / count)
    media = scene["media"]
    if scene.get("stage_folder"):
        return {"kind": "stage", "image": motion.load_photo(media), "near": None, "focus": (0.5, 0.5)}
    if media is None and scene["search"] and settings()["pexels_key"]:
        try:
            found = stock.find(scene["search"], settings()["pexels_key"], size, cache)
            if found:
                media = found[0]
                notes.append(f"Scene {number}: stock footage by {found[1]}")
            else:
                notes.append(f"Scene {number}: no stock footage was found for {scene['search']!r}.")
        except StudioError as exc:
            notes.append(f"Scene {number}: {exc}")
    if media is None:
        return {"kind": "none"}
    if media.suffix.lower() in plans.VIDEOS:
        still = cache / f"still-{fingerprint(str(media), media.stat().st_mtime)}.jpg"
        if not still.is_file():
            run_ffmpeg("-i", media, "-frames:v", 1, "-q:v", 2, "-update", 1, still)
        return {"kind": "clip", "file": media, "image": motion.load_photo(still)}
    image = motion.load_photo(media)
    near = motion.depth_of(image, cache)
    focus = motion.interest(image, near)
    if settings()["enlarge"]:
        image, near, focus = _sharp(image, near, focus, size, cache, lambda part: progress.say(f"Making small pictures sharp ({number} of {count})", (number - 1 + part) / count))
    return {"kind": "photo", "image": image, "near": near, "focus": focus}


def _sharp(image, near, focus, size, cache, tell):
    """A picture that is too small for the frame is rebuilt at the size it needs, only the part that will be seen."""
    height, width = image.shape[:2]
    if _wide(image, size):
        x, y, w, h = 0, 0, width, height
        factor = _card_box(image, size)[2] * 1.07 / width
    else:
        factor = max(size[0] / width, size[1] / height) * 1.07
        w, h = min(width, math.ceil(size[0] * 1.07 / factor)), min(height, math.ceil(size[1] * 1.07 / factor))
        x, y = int(np.clip(focus[0] * width - w / 2, 0, width - w)), int(np.clip(focus[1] * height - h / 2, 0, height - h))
    if factor < enlarge.WORTH:
        return image, near, focus
    part = enlarge.enlarge(image[y:y + h, x:x + w].copy(), min(factor * 1.12, 4), cache, tell)  # a little spare for the closer camera
    if near is not None:
        full = cv2.resize(near, (width, height), interpolation=cv2.INTER_LINEAR)
        near = cv2.resize(full[y:y + h, x:x + w], (max(w // 2, 16), max(h // 2, 16)), interpolation=cv2.INTER_AREA)
    return part, near, ((focus[0] * width - x) / w, (focus[1] * height - y) / h)


def _accent(color, pictures):
    """The brand's colour, or the strongest warm-bright colour in the photos, made readable on dark."""
    if color:
        bgr = np.uint8([[[int(color[i:i + 2], 16) for i in (5, 3, 1)]]])
    else:
        images = [cv2.resize(p["image"], (64, 64), interpolation=cv2.INTER_AREA) for p in pictures if "image" in p]
        if not images:
            return (60, 185, 245)
        hsv = cv2.cvtColor(np.concatenate(images), cv2.COLOR_BGR2HSV).reshape(-1, 3).astype(np.float32)
        weight = (hsv[:, 1] / 255) ** 1.5 * (hsv[:, 2] / 255) ** 1.5
        histogram = np.bincount((hsv[:, 0] / 10).astype(int), weight, 18)
        chosen = (hsv[:, 0] / 10).astype(int) == int(histogram.argmax())
        hue = np.average(hsv[chosen, 0], weights=weight[chosen] + 1e-6)
        bgr = cv2.cvtColor(np.uint8([[[hue, 170, 240]]]), cv2.COLOR_HSV2BGR)
    h, s, v = (int(c) for c in cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[0, 0])
    # Captions sit on a darkened picture: keep the hue, but guarantee enough light.
    while True:
        b, g, r = (float(c) for c in cv2.cvtColor(np.uint8([[[h, s, v]]]), cv2.COLOR_HSV2BGR)[0, 0])
        if 0.114 * b + 0.587 * g + 0.299 * r >= 150 or (v >= 250 and s <= 40):
            return (b, g, r)
        v, s = min(v + 8, 250), s if v < 240 else max(s - 8, 40)


def _wide(image, size):
    """True when filling the frame would cut away too much of the picture."""
    have, need = image.shape[1] / image.shape[0], size[0] / size[1]
    return min(have, need) / max(have, need) < 0.52


def _card_box(image, size, titled=False):
    width = int(size[0] * 0.90) // 2 * 2
    ratio = image.shape[1] / image.shape[0]
    height = int(min(width / ratio, size[1] * (0.62 if size[1] > size[0] else 0.76))) // 2 * 2
    width = int(min(width, height * ratio)) // 2 * 2
    return (size[0] - width) // 2, int(size[1] * (0.485 if titled and size[1] > size[0] else 0.42) - height / 2), width, height


def _camera(scene, number):
    return scene["camera"] if scene["camera"] != "auto" else motion.SEQUENCE[number % len(motion.SEQUENCE)]


def _clips(plan, timeline, pictures, size, cache, budget, progress, notes):
    """Turn pictures into moving clips: on this computer, or with paid Gemini inside the budget."""
    wanted = [s for s, p in zip(timeline, pictures) if p["kind"] == "photo" and s["visuals"] != "photo"]
    choice = settings()["clips"]
    if not wanted or choice == "off":
        return {}
    engines = [engine for engine, ready in ((ai, ai.installed()), (little, little.installed("clips"))) if ready]  # the big one first
    local = bool(engines) and choice in ("auto", "local")
    paid = bool(brains.key("gemini")) and budget.left() >= 3 * cloud.CLIP_PRICE and (choice == "gemini" or choice == "auto" and not local)
    if not local and not paid:
        if choice == "gemini":
            notes.append("Gemini clips need a Gemini key and a budget in Settings. Camera moves were used.")
        elif choice == "local" or any(s["visuals"] == "ai" for s in wanted):
            notes.append("AI video was requested, but the AI engine is not installed. Camera moves were used. To install it, run setup with the AI option.")
        return {}
    requests = []
    for scene in wanted:
        picture = pictures[scene["index"]]
        frame = _card_box(picture["image"], size)[2:] if _wide(picture["image"], size) else size
        camera = _camera(scene, scene["index"])
        requests.append({"id": scene["index"] + 1, "image": motion.cover(picture["image"], frame, picture["focus"]), "prompt": ai.prompt_for(scene, camera), "shows": scene["picture"], "sound": scene["sound"], "seconds": scene["length"] + 0.5})
    if not local:
        return _cloud_clips(requests, cache, budget, progress, notes)
    clips, problems = {}, []
    for engine in engines:  # what the big engine could not make goes to the light one
        waiting = [r for r in requests if r["id"] not in clips]
        if not waiting:
            break
        try:
            made, faults = engine.make_clips(waiting, cache, progress.say, progress.stopped)
        except StudioError as exc:
            made, faults = {}, [f"{exc} Camera moves were used instead."]
        clips.update(made)
        if made and problems:  # these scenes have a clip after all
            problems = [p for p in problems if "Camera moves" not in p and not any(p.startswith(f"Scene {n}:") for n in made)]
            problems.append(f"{len(made)} clip(s) were made with the light AI engine instead.")
        problems += faults
    ready = {number - 1: file for number, file in clips.items()}
    missing = [r for r in requests if r["id"] not in clips]
    if missing and choice == "auto" and brains.key("gemini") and budget.left() >= 3 * cloud.CLIP_PRICE:
        notes.append(f"{len(missing)} clip(s) could not be made on this computer and were given to Gemini.")
        ready.update(_cloud_clips(missing, cache, budget, progress, notes))
    else:
        notes += problems
    return ready


def _extended(image, size):
    """The whole picture inside a larger frame. The added edges are soft and are cut away again later,
    so square and 4:5 videos keep everything the picture shows."""
    scale = min(size[0] / image.shape[1], size[1] / image.shape[0])
    width, height = min(round(image.shape[1] * scale), size[0]), min(round(image.shape[0] * scale), size[1])
    picture = cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
    x, y = (size[0] - width) // 2, (size[1] - height) // 2
    if x <= 4 and y <= 4:
        return motion.cover(image, size)
    whole = cv2.copyMakeBorder(picture, y, size[1] - height - y, x, size[0] - width - x, cv2.BORDER_REFLECT_101)
    whole = cv2.resize(cv2.GaussianBlur(cv2.resize(whole, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA), (0, 0), 8), size, interpolation=cv2.INTER_LINEAR)
    whole[y:y + height, x:x + width] = picture
    return whole


def _cloud_clips(requests, cache, budget, progress, notes):
    clips, done = {}, [0]

    def work(request):
        wide = request["image"].shape[1] > request["image"].shape[0]
        picture = _extended(request["image"], (1280, 720) if wide else (720, 1280))
        data = cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes()
        text = request["prompt"] + (f" Quiet natural sound: {request['sound'].rstrip('.')}. No speech, no music." if request["sound"] else " Silent, no speech, no music.")
        file = cache / f"clip-{fingerprint('cloud-2', text, round(request['seconds'], 1), hashlib.sha256(data).hexdigest())}.mp4"
        weak = file.with_suffix(".weak.mp4")
        if weak.is_file() and not file.is_file():  # paid for once and not good: do not pay for the same again
            notes.append(f"Scene {request['id']}: an earlier Gemini clip was not good enough. Change the movement text to try again. A camera move was used.")
            return
        if not file.is_file():
            draft = file.with_suffix(".new.mp4")
            try:
                draft.write_bytes(cloud.gemini_clip(text, data, "16:9" if wide else "9:16", request["seconds"], budget, progress.stopped))
                fault = quality.clip_problem(draft, picture, 3)
                if fault:
                    draft.replace(weak)
                    raise StudioError(fault)
                draft.replace(file)
            except StudioError as exc:
                notes.append(f"Scene {request['id']}: no usable clip from Gemini ({exc}). A camera move was used.")
                return
        clips[request["id"] - 1] = file
        done[0] += 1
        progress.say(f"Creating moving clips with Gemini ({done[0]} of {len(requests)})", done[0] / len(requests))

    progress.say("Creating moving clips with Gemini, one or two minutes each", 0)
    with ThreadPoolExecutor(3) as pool:
        for future in [pool.submit(work, request) for request in requests]:
            future.result()
    return clips


def _melt(plan, timeline=None):
    """Seconds that two pictures share at a scene change."""
    if timeline:
        for scene in timeline:
            if scene.get("transition") is not None:
                return float(scene["transition"])
    for scene in plan.get("scenes") or ():
        if scene.get("transition") is not None:
            return float(scene["transition"])
    return plans.TEMPO[plan["tempo"]]["cut"] or render.CUT[plan["look"]]


def _shots(plan, timeline, pictures, clips, size, accent):
    """For every scene a list of (start inside the scene, shot). Long photo scenes get two cameras."""
    shots = []
    melt = _melt(plan, timeline)
    for scene, picture in zip(timeline, pictures):
        length = scene["length"] + melt
        if picture["kind"] == "none":
            shots.append([(0.0, render.ColorShot(size, accent, scene["index"]))])
            continue
        image = picture["image"]
        if picture["kind"] == "stage":
            route = scene.get("route") or stage.route_info(scene.get("stage"))
            shot_obj = stage.shot(scene["stage_folder"], scene, size, _camera(scene, scene["index"]), route=route)
            shots.append([(0.0, shot_obj)])
            continue
        wide = _wide(image, size)
        box = _card_box(image, size, bool(scene["title"])) if wide else (0, 0, *size)
        inner_size = box[2:]
        clip = clips.get(scene["index"]) or (picture["file"] if picture["kind"] == "clip" else None)
        if clip:
            parts = [(0.0, render.ClipShot(render.read_clip(clip, inner_size, length, created=scene["index"] in clips), length))]
        else:
            camera = _camera(scene, scene["index"])
            parts = [(0.0, motion.PhotoShot(image, picture["near"], inner_size, camera, picture["focus"]))]
            last = scene is timeline[-1] and not plan["end"]  # the ending is one long, quiet look
            if scene["length"] > (7.0 if plan["tempo"] == "calm" else LONG_SHOT) and not wide and not last:
                middle = scene["length"] / 2
                gaps = [w[1] - 0.06 for w in scene["words"][1:]] or [middle]
                cut = min(gaps, key=lambda g: abs(g - middle))
                if 1.4 < cut < scene["length"] - 1.4:
                    second = "orbit" if camera != "orbit" else "push_in"
                    parts.append((cut, motion.PhotoShot(image, picture["near"], inner_size, second, picture["focus"], closer=1.34)))
        if wide:
            small = motion.cover(image, (size[0] // 8, size[1] // 8), picture.get("focus", (0.5, 0.5)))
            backdrop = cv2.resize(cv2.GaussianBlur(small, (0, 0), 9), size, interpolation=cv2.INTER_CUBIC)
            parts = [(at, render.CardShot(shot, cv2.convertScaleAbs(backdrop, alpha=0.62), size, box)) for at, shot in parts]
        shots.append(parts)
    return shots


# ------------------------------------------------------------------ output

def _sound(plan, timeline, total, beat, cache, clips):
    track = None
    if plan["music"] in music.MOODS:
        track = music.compose(plan["music"], total, timeline[1]["start"] if len(timeline) > 1 else 0, (timeline[-1].get("said") or total - 3) + 0.15)
    elif plan["music"] != "none":
        done = run_ffmpeg("-stream_loop", -1, "-i", plan["music"], "-t", total, "-af", f"loudnorm=I=-18:TP=-2,afade=t=out:st={max(total - 1.8, 0):.2f}:d=1.8", "-ar", RATE, "-ac", 2, "-f", "f32le", "pipe:1")
        track = np.frombuffer(done.stdout, "<f4").reshape(-1, 2).T.copy()
    cuts = [s["start"] for s in timeline[1:]]
    air = music.whoosh() * {"warm": 0.045, "clean": 0.05, "bold": 0.10}[plan["look"]]
    moves = [(air, cut - 0.20) for cut in cuts] if plan["music"] != "none" and plan["tempo"] != "calm" else []
    silences = []
    for scene in timeline:
        at = scene["start"] + scene["turn"]
        if scene["effect"] == "hit":
            moves.append((music.hit() * 0.34, at - 0.03))
        elif scene["effect"] == "riser":
            long = min(scene["length"], 2.6)
            moves.append((music.riser(long) * 0.20, scene["start"] + scene["length"] - long))
        elif scene["effect"] == "silence":
            silences.append((max(scene["start"] - 0.05, 0), scene["start"] + scene["length"] - 0.1))
        elif scene["pause"] >= 0.5 and plan["tempo"] != "calm":
            silences.append((max(scene["start"] - 0.05, 0), at - 0.05))
    cuts_quiet = {round(b, 2) for b, _ in silences}
    moves = [(sound, at) for sound, at in moves if sound is not air or round(at + 0.15, 2) not in cuts_quiet]
    places = []
    if settings()["scene_sounds"]:
        places += sfx.cues(timeline)
        for scene in timeline:
            if scene["sound"] and scene["index"] in clips:
                heard = render.scene_sound(clips[scene["index"]], min(scene["length"] + 0.15, total - scene["start"]))
                if heard is not None:
                    places.append((heard, scene["start"]))
    mixed = limit_peak(render.mix(total, [s["speech"] for s in timeline if s["speech"]], track, moves, places, silences), PEAK_CEILING_DB)
    file = cache / "sound.wav"
    with wave.open(str(file), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((np.clip(mixed, -1, 1).T * 32767).astype("<i2").tobytes())
    return file


def _scene_picture(parts, now, length):
    index = max(i for i, (at, _) in enumerate(parts) if now >= at or i == 0)
    at, shot = parts[index]
    until = parts[index + 1][0] if index + 1 < len(parts) else length
    return shot.frame((now - at) / max(until - at, 0.1), now)


def _word(scene):
    """When the word falls that this line is about: its strong word, else the change in the picture, else its last word."""
    plain = lambda t: re.sub(r"[^\w\u0900-\u0dff]", "", str(t).lower())
    for word, start, _ in scene["words"]:
        if plain(scene["strong"]) and plain(word) == plain(scene["strong"]):
            return start
    if (scene.get("stage") or {}).get("then"):
        return stage.moment(scene)
    return scene["words"][-1][1] if scene["words"] else scene["length"] / 2


def _logo(file, size):
    if file is None:
        return None
    from PIL import Image
    with Image.open(file) as picture:
        picture = picture.convert("RGBA")
        picture.thumbnail((int(size[0] * 0.42), int(size[1] * 0.14)), Image.LANCZOS)
        return cv2.cvtColor(np.array(picture), cv2.COLOR_RGBA2BGRA)


def _draw(plan, timeline, shots, total, size, accent, sound, target, progress, codec):
    """Draw every frame and send it to the file. Several frames are drawn at once, one per processor core."""
    look, letters = plan["look"], plan["letters"] if plan["language"] != "en" else "spoken"
    overlap = _melt(plan, timeline)
    change = "warm" if plan["tempo"] == "calm" else look  # calm stories melt from one picture into the next
    fade = 0 if plan["end"] or plan["tempo"] == "brisk" else 1.6 if plan["tempo"] == "calm" else 1.0  # a story closes its eyes at the end
    written = plan["captions"] != "none"
    words = render.Words(size, plan["language"], look, accent, "clean" if plan["captions"] == "auto" and plan["tempo"] == "calm" else plan["captions"], letters)
    finish = render.Finish(size, look, words=written)
    closing_finish = render.Finish(size, look, words=False)
    logo = _logo(plan["brand"]["logo"], size)
    script = "roman" if letters == "roman" else plan["language"]
    captions = [render.caption_groups(render.caption_words(s["words"], s["strong"], s["roman"], plan["language"], letters), script) if written else [] for s in timeline]
    ends = np.cumsum([s["length"] for s in timeline])
    closing = backdrop = None
    if timeline[-1].get("end"):  # the last picture, blurred and darkened, stays behind the brand
        index = len(timeline) - 1
        last = _scene_picture(shots[index - 1], timeline[index - 1]["length"], timeline[index - 1]["length"]) if index else shots[index][0][1].frame(0, 0)
        small = cv2.GaussianBlur(cv2.resize(last, (size[0] // 8, size[1] // 8), interpolation=cv2.INTER_AREA), (0, 0), 7)
        closing = cv2.convertScaleAbs(cv2.resize(small, size, interpolation=cv2.INTER_CUBIC), alpha=0.30)
        backdrop = render.ColorShot(size, accent, index)

    def draw(number):
        now = number / FPS
        index = min(int(np.searchsorted(ends, now, side="right")), len(timeline) - 1)
        scene = timeline[index]
        local = now - scene["start"]
        if scene.get("end"):
            zoom = 1.04 + 0.05 * local / scene["length"]
            matrix = np.float32([[zoom, 0, size[0] * (1 - zoom) / 2], [0, zoom, size[1] * (1 - zoom) / 2]])
            picture = cv2.add(cv2.warpAffine(closing, matrix, size, flags=cv2.INTER_LINEAR), backdrop.frame(0, local))
        else:
            picture = _scene_picture(shots[index], local, scene["length"] + overlap)
        if index and local < overlap:
            before = timeline[index - 1]
            old = _scene_picture(shots[index - 1], before["length"] + local, before["length"] + overlap)
            if before["effect"] == "punch":
                old = render.closer(old, before["length"] + local - _word(before), size, calm=plan["tempo"] == "calm")
            picture = render.blend(old, picture, (local + 1 / FPS) / overlap, change, size)
        if scene["effect"] == "punch":
            picture = render.closer(picture, local - _word(scene), size, calm=plan["tempo"] == "calm")
        elif scene["effect"] == "hit" and local >= scene["turn"] - 0.03:
            picture = render.jolt(picture, local - scene["turn"] + 0.03, size)
        elif index == 0 and now < 0.5 and plan["tempo"] != "calm":
            picture = render.arrive(picture, now, size)
        picture = (closing_finish if scene.get("end") else finish).apply(picture, number)
        if scene.get("end"):
            words.end_card(picture, plan["end"], plan["brand"], logo, local - 0.1)
        else:
            if scene["title"]:
                words.title(picture, scene["title"], local + (0.80 if index == 0 else -overlap * 0.6), scene["length"] + (0.80 if index == 0 else 0), hero=index == 0)
            words.captions(picture, captions[index], local)
        if fade and total - now < fade:
            k = (total - now) / fade
            picture = cv2.convertScaleAbs(picture, alpha=k * k * (3 - 2 * k))
        return render.to_yuv(picture)

    frames = int(round(total * FPS))
    hands = min(max(os.cpu_count() or 2, 2), 8)
    threads = cv2.getNumThreads()
    writer = render.Writer(target, size, sound, codec)
    pool = ThreadPoolExecutor(hands)
    waiting, began = deque(), time.monotonic()
    try:
        cv2.setNumThreads(1)  # whole frames are shared out, not parts of one frame
        for number in range(frames + hands * 2):
            if number < frames:
                waiting.append(pool.submit(draw, number))
            if number >= hands * 2 and waiting:
                writer.write(waiting.popleft().result())
            done = number - hands * 2
            if done >= 0 and done % 10 == 0:
                left = (time.monotonic() - began) / (done + 1) * (frames - done)
                progress.say(f"Drawing the video, about {_minutes(left)} left" if done > 60 else "Drawing the video", min(done / frames, 1))
        while waiting:
            writer.write(waiting.popleft().result())
        writer.close()
    except BaseException:
        for item in waiting:
            item.cancel()
        writer.abort()
        raise
    finally:
        pool.shutdown(wait=True)
        cv2.setNumThreads(threads)


def _minutes(seconds):
    return f"{math.ceil(seconds / 60)} min" if seconds > 75 else f"{max(5, int(math.ceil(seconds / 5) * 5))} seconds"
