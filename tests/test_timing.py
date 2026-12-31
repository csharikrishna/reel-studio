"""Unit tests for target vs actual duration checks and audio true-peak clamping.

Run: runtime\\env\\Scripts\\python.exe tests\\test_timing.py
"""
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from studio import pipeline  # noqa: E402

wrong = []


def check(name, good, why=""):
    print(("ok     " if good else "WRONG  ") + name + ("" if good else f": {why}"))
    if not good:
        wrong.append(name)


# 1. check_duration with 45s target (42.0-48.0s tolerance)
ok1, note1 = pipeline.check_duration(45.0, 45.0)
check("45.0s matches 45s target", ok1 and note1 is None, (ok1, note1))

ok2, note2 = pipeline.check_duration(43.2, 45.0)
check("43.2s (baseline V2) passes 45s tolerance", ok2 and note2 is None, (ok2, note2))

ok3, note3 = pipeline.check_duration(47.1, 45.0)
check("47.1s (baseline V3) passes 45s tolerance", ok3 and note3 is None, (ok3, note3))

ok4, note4 = pipeline.check_duration(61.0, 45.0)
check(
    "61.0s (baseline V1) flags over target",
    not ok4 and note4 and "over" in note4 and "61.0s" in note4 and "45.0s" in note4,
    (ok4, note4),
)

ok5, note5 = pipeline.check_duration(31.5, 45.0)
check(
    "31.5s flags under target",
    not ok5 and note5 and "under" in note5 and "31.5s" in note5,
    (ok5, note5),
)

ok6, note6 = pipeline.check_duration(60.0, None)
check("None target skips duration check", ok6 and note6 is None, (ok6, note6))

ok7, note7 = pipeline.check_duration(60.0, 0)
check("zero target skips duration check", ok7 and note7 is None, (ok7, note7))

# 2. Longer target scales tolerance (8%)
ok8, note8 = pipeline.check_duration(96.0, 90.0)
check("96.0s passes 90s target with 8% tolerance", ok8 and note8 is None, (ok8, note8))

ok9, note9 = pipeline.check_duration(105.0, 90.0)
check("105.0s flags over 90s target", not ok9 and note9 and "over" in note9, (ok9, note9))

# 3. clamp_video_peak skips re-encoding when peak <= -1.0 dBTP
fake_video = Path(__file__).resolve().parent / "_fake_peak_test.mp4"
with mock.patch.object(pipeline, "_measure_true_peak", return_value=-1.3) as m_peak, \
     mock.patch.object(pipeline, "run_ffmpeg") as m_ff:
    notes = []
    res = pipeline.clamp_video_peak(fake_video, -1.0, notes)
    check(
        "clamp_video_peak skips ffmpeg when peak is already -1.3 dBTP",
        res == -1.3 and not m_ff.called and not notes,
        (res, m_ff.called, notes),
    )

# 4. clamp_video_peak runs oversampled true-peak limiter when peak > -1.0 dBTP (e.g. V1's 0.1 dB)
with mock.patch.object(pipeline, "_measure_true_peak", side_effect=[0.1, -1.8]), \
     mock.patch.object(pipeline, "run_ffmpeg") as m_ff, \
     mock.patch.object(Path, "replace") as m_rep, \
     mock.patch.object(Path, "unlink"):
    notes = []
    res = pipeline.clamp_video_peak(fake_video, -1.0, notes)
    args = m_ff.call_args[0] if m_ff.called else ()
    check(
        "clamp_video_peak clamps 0.1 dBTP with -c:v copy and alimiter",
        res == -1.8 and m_ff.called and "-c:v" in args and "copy" in args and m_rep.called and any("0.1 dBTP" in n and "-1.8 dBTP" in n for n in notes),
        (res, args, notes),
    )

# 5. limit_peak handles silence / empty arrays safely
check("limit_peak handles empty array", pipeline.limit_peak(np.zeros(0, np.float32)).size == 0)
check("limit_peak handles all-zero array", float(np.max(np.abs(pipeline.limit_peak(np.zeros((2, 100), np.float32))))) == 0.0)

# 4. Smaller nvenc CARD & share() command
from studio import render  # noqa: E402

card = list(render.CARD)
cq = int(card[card.index("-cq") + 1])
maxrate = card[card.index("-maxrate") + 1]
check("CARD cq is tuned smaller than 20", 23 <= cq <= 29, cq)
check("CARD maxrate is <= 8M", int(maxrate.rstrip("Mm")) <= 8, maxrate)
check("render.share() exists", hasattr(render, "share"))
if hasattr(render, "share"):
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        proj = Path(tmp) / "my-proj"
        proj.mkdir()
        vid = proj / "video.mp4"
        vid.write_bytes(b"fake-video")
        seen_args = []
        with mock.patch.object(render, "run_ffmpeg", side_effect=lambda *args: (seen_args.append(args), Path(args[-1]).write_bytes(b"small"))):
            out_path = render.share(proj)
        check("share writes PROJECT-small.mp4 alongside project", out_path.name == "my-proj-small.mp4" and out_path.is_file(), out_path)
        check("share leaves video.mp4 untouched", vid.read_bytes() == b"fake-video")
        joined = " ".join(str(a) for a in seen_args[0])
        check("share uses 540 wide libx264 crf 28 aac 96k", "scale=540:" in joined and "libx264" in joined and "-crf 28" in joined and "96k" in joined, joined)

sys.exit(1 if wrong else 0)
