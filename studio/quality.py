"""Checks that decide whether a clip or a finished video is good enough to show."""
import re
import subprocess

import cv2
import numpy as np

from .common import RATE, ffmpeg, quiet_window


def _frames(path, width=96, fps=6):
    done = subprocess.run([ffmpeg(), "-v", "error", "-nostdin", "-i", str(path), "-vf", f"fps={fps},scale={width}:{width}", "-pix_fmt", "bgr24", "-f", "rawvideo", "pipe:1"],
                          capture_output=True, **quiet_window())
    return np.frombuffer(done.stdout[:len(done.stdout) // (width * width * 3) * width * width * 3], np.uint8).reshape(-1, width, width, 3).astype(np.float32)


def duration(path):
    done = subprocess.run([ffmpeg(), "-hide_banner", "-nostdin", "-i", str(path)], capture_output=True, **quiet_window())
    found = re.search(rb"Duration: (\d+):(\d+):([\d.]+)", done.stderr)
    return int(found[1]) * 3600 + int(found[2]) * 60 + float(found[3]) if found else 0.0


def _likeness(a, b):
    """1 for the same picture, near 0 for unrelated ones. Ignores overall brightness."""
    a, b = (cv2.GaussianBlur(cv2.cvtColor(x, cv2.COLOR_BGR2GRAY), (0, 0), 2) for x in (a, b))
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / max(np.sqrt((a * a).sum() * (b * b).sum()), 1e-6))


def _still_there(start, last):
    """How well the centre of the photo can be found again in the last frame, wherever the camera went."""
    soft = lambda x: cv2.GaussianBlur(x, (0, 0), 1.0)
    centre, target, best = soft(start)[24:72, 24:72], soft(last), 0.0
    for scale in (0.8, 0.9, 1.0, 1.12, 1.25, 1.4, 1.6):
        piece = cv2.resize(centre, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
        best = max(best, float(cv2.matchTemplate(target, piece, cv2.TM_CCOEFF_NORMED).max()))
    return best


def clip_problem(path, start, seconds):
    """What is wrong with an AI clip, in a few words, or None when it is fine."""
    frames = _frames(path)
    if len(frames) < 6:
        return "it is empty or too short"
    if duration(path) < min(seconds, 5) * 0.55:
        return "it is too short"
    first = cv2.resize(start, (96, 96), interpolation=cv2.INTER_AREA).astype(np.float32)
    if first.std() > 8:
        if (frames.std(axis=(1, 2, 3)) < 0.25 * first.std()).any():
            return "part of it is blank"
        if _likeness(frames[0], first) < 0.75:
            return "it does not start from the photo"
        if _still_there(first, frames[-1]) < 0.62:  # measured: camera moves stay above 0.85, other pictures below 0.57
            return "the subject changed too much"
    change = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2, 3))
    if change.max() < 0.35:
        return "nothing moves"
    if change.max() > 26 and change.max() > 7 * np.median(change) + 6:
        return "it jumps or flickers"
    return None


def short_side(path):
    """The smaller side of a video in pixels, or 0."""
    done = subprocess.run([ffmpeg(), "-hide_banner", "-nostdin", "-i", str(path)], capture_output=True, **quiet_window())
    found = re.search(rb"Video:.*? (\d{2,5})x(\d{2,5})", done.stderr)
    return min(int(found[1]), int(found[2])) if found else 0


def larger_problem(large, small):
    """What is wrong with an enlarged clip compared with the clip it came from, or None."""
    if short_side(large) < 1.2 * short_side(small):
        return "the enlarged clip is not larger"
    if abs(duration(large) - duration(small)) > 0.4:
        return "the enlarged clip has another length"
    a, b = _frames(large, fps=2), _frames(small, fps=2)
    count = min(len(a), len(b))
    if not count or min(_likeness(a[i], b[i]) for i in range(count)) < 0.9 or np.abs(a[:count].mean(axis=(1, 2, 3)) - b[:count].mean(axis=(1, 2, 3))).max() > 14:
        return "the enlarged clip looks different"
    return None


def speech_lag(path, speech, total):
    """How many milliseconds the voice in the finished file is behind the plan that captions and cuts follow.
    `speech` is [(samples, start in seconds), ...]. None when it cannot be told."""
    step, rate = 0.005, 8000
    done = subprocess.run([ffmpeg(), "-v", "error", "-nostdin", "-i", str(path), "-vn", "-ac", "1", "-ar", str(rate), "-af", "highpass=f=180,lowpass=f=3400", "-f", "s16le", "-"], capture_output=True, **quiet_window())
    heard = np.frombuffer(done.stdout, "<i2").astype(np.float32)
    size = int(rate * step)
    if len(heard) < rate:
        return None
    level = np.sqrt((heard[:len(heard) // size * size].reshape(-1, size) ** 2).mean(axis=1))
    plan = np.zeros(int(total / step) + 400, np.float32)
    for samples, start in speech:
        part = int(RATE * step)
        loud = np.sqrt((samples[:len(samples) // part * part].reshape(-1, part) ** 2).mean(axis=1))
        at = int(round(start / step))
        plan[at:at + len(loud)] = loud[:len(plan) - at]
    count = min(len(level), len(plan))
    a, b = np.diff(np.log(level[:count] + 0.02 * level.max() + 1e-6)), np.diff(np.log(plan[:count] + 0.02 * plan.max() + 1e-6))
    reach = 80
    scores = [float((a[max(k, 0):count - 1 + min(k, 0)] * b[max(-k, 0):count - 1 - max(k, 0)]).sum()) for k in range(-reach, reach + 1)]
    best = int(np.argmax(scores))
    return round((best - reach) * step * 1000) if scores[best] > 3 * np.median(np.abs(scores)) else None


def inspect(path, expected_seconds, has_voice, speech=()):
    """Look at the finished file the way a viewer would. Returns (facts, problems)."""
    problems = []
    seconds = duration(path)
    frames = _frames(path, 64, 4)
    done = subprocess.run([ffmpeg(), "-hide_banner", "-nostdin", "-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, **quiet_window())
    text = done.stderr.decode("utf-8", "replace")
    loud = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", text)
    peak = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", text)
    loudness = float(loud[-1]) if loud else float("-inf")
    if abs(seconds - expected_seconds) > 0.5:
        problems.append(f"The video is {seconds:.1f} seconds long, not {expected_seconds:.1f}.")
    dark = float((frames.mean(axis=(1, 2, 3)) < 6).mean()) if len(frames) else 1.0
    if dark > 0.1:
        problems.append("Part of the video is black.")
    still = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2, 3)) if len(frames) > 1 else np.zeros(1)
    if len(still) > 6 and np.convolve(still < 0.02, np.ones(6), "valid").max() >= 6:
        problems.append("The picture stands still for more than a second.")
    if loudness < -40:
        problems.append("The video has no audible sound.")
    elif has_voice and not -19 < loudness < -10:
        problems.append(f"The sound level is unusual ({loudness:.1f} LUFS).")
    lag = speech_lag(path, speech, expected_seconds) if speech else None
    if lag is not None and abs(lag) > 80:
        problems.append(f"The voice is {abs(lag)} milliseconds {'behind' if lag > 0 else 'ahead of'} the captions.")
    if peak and float(peak[-1]) > 1.0:
        problems.append("The sound is too loud in one place and may crackle. Make the video once more.")
    return {"seconds": round(seconds, 1), "loudness_lufs": loudness, "peak_db": float(peak[-1]) if peak else None, "voice_offset_ms": lag, "megabytes": round(path.stat().st_size / 1e6, 1)}, problems
