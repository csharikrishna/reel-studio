"""Audio peak mastering and duration verification helpers."""
import re
import subprocess

import numpy as np

from .common import RATE, ffmpeg, quiet_window, run_ffmpeg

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


def clamp_video_peak(path, target_db=PEAK_CEILING_DB, notes=None, *, measure_fn=None, ffmpeg_fn=None):
    """Ensure the finished video's audio true peak is <= ``target_db`` dBTP.

    Re-encodes only the audio stream (``-c:v copy``) with a gentle high-pass rumble
    cut and oversampled true-peak limiter if the measured peak exceeds ``target_db``.
    Returns the final peak.
    """
    measure = measure_fn or _measure_true_peak
    encode = ffmpeg_fn or run_ffmpeg
    peak = measure(path)
    if peak is None or peak <= target_db:
        return peak
    tmp = path.with_suffix(".peak.mp4")
    try:
        encode(
            "-i", path, "-c:v", "copy",
            "-af", master_filter(target_db),
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            tmp,
        )
        tmp.replace(path)
        fixed_peak = measure(path)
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
