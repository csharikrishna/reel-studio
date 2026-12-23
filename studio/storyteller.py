"""The storyteller voices: Supertonic 3, offline, on any processor, in English and Hindi.

They speak lower, slower and with more melody than the other offline voices, in full sound quality, and they can
take a breath. Written after the MIT licensed code of Supertone and sherpa-onnx; the model has the OpenRAIL-M licence."""
import json
import os
import re
import subprocess
import sys
import unicodedata

import numpy as np

from .common import MODELS, ROOT, WINDOWS, StudioError, fingerprint, quiet_window

FOLDER = MODELS / "supertonic-3"
FILES = ("duration_predictor.int8.onnx", "text_encoder.int8.onnx", "vector_estimator.int8.onnx", "vocoder.int8.onnx", "tts.json", "unicode_indexer.bin", "voice.bin")
STEPS = 14
_engine = None
_tried = False


def installed():
    return all((FOLDER / name).is_file() for name in FILES)


def works():
    """Speak one line in a separate process, once on every computer. On an unusual processor the voice could
    crash, and that must not take the studio with it: another voice is used then."""
    import onnxruntime
    here, note = f"{onnxruntime.__version__} {os.environ.get('PROCESSOR_IDENTIFIER', '')}", FOLDER / "tried.json"
    try:
        known = json.loads(note.read_text(encoding="utf-8"))
        if known["here"] == here:
            return bool(known["works"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        fine = subprocess.run([sys.executable, "-m", "studio.storyteller"], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=240, **quiet_window()).returncode == 0
    except subprocess.TimeoutExpired:
        return False  # perhaps only busy: try again next time
    note.write_text(json.dumps({"here": here, "works": fine}), encoding="utf-8")
    return fine


def _load():
    global _engine, _tried
    if _engine is None:
        if not installed():
            raise StudioError("The storyteller voice is not installed yet. Run setup again.")
        if not _tried:
            if not works():
                raise StudioError("The storyteller voice does not run on this processor.")
            _tried = True
        import onnxruntime
        onnxruntime.disable_telemetry_events()
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = max(1, min(8, (os.cpu_count() or 2)))
        options.log_severity_level = 3
        nets = [onnxruntime.InferenceSession(str(FOLDER / name), options, providers=["CPUExecutionProvider"]) for name in FILES[:4]]
        data = (FOLDER / "voice.bin").read_bytes()
        shape = np.frombuffer(data[:48], "<i8")
        values = np.frombuffer(data[48:], "<f4")
        cut = int(np.prod(shape[:3]))
        config = json.loads((FOLDER / "tts.json").read_text(encoding="utf-8"))
        _engine = (nets, values[:cut].reshape(shape[:3]), values[cut:].reshape(shape[3:]), np.frombuffer((FOLDER / "unicode_indexer.bin").read_bytes(), "<i4"), config)
    return _engine


def _symbols(text, language, index):
    text = unicodedata.normalize("NFKD", text.replace("´", "'").replace("‑", "-"))
    for old, new in (("–", "-"), ("—", "-"), ("“", '"'), ("”", '"'), ("‘", "'"), ("’", "'"), ("…", "..."), ("@", " at "), ("&", " and ")):
        text = text.replace(old, new)
    text = re.sub(r"\s+([,.!?;:])", r"\1", re.sub(r"[_\[\]|/#\\]", " ", text))
    text = re.sub(r"\s+", " ", text).strip()
    if not re.search(r"[.!?;:,'\")\]}>।]$", text):
        text += "."
    codes = [index[ord(c)] if ord(c) < len(index) else -1 for c in f"<{language}>{text}</{language}>"]
    return np.array([[c for c in codes if c >= 0]], np.int64)


def speak(text, voice, language, speed=1.0, take=0):
    """One or more sentences as (mono samples, rate). `take` gives another reading of the same words."""
    (length_net, text_net, flow_net, sound_net), styles, rhythms, index, config = _load()
    ids = _symbols(text, language, index)
    seen = np.ones((1, 1, ids.shape[1]), np.float32)
    style, rhythm = styles[voice:voice + 1], rhythms[voice:voice + 1]
    rate = config["ae"]["sample_rate"]
    chunk = config["ae"]["base_chunk_size"] * config["ttl"]["chunk_compress_factor"]
    seconds = float(np.ravel(length_net.run(None, {"text_ids": ids, "style_dp": rhythm, "text_mask": seen})[0])[0]) / speed
    count = max(1, int(np.ceil(seconds * rate / chunk)))
    meaning = text_net.run(None, {"text_ids": ids, "style_ttl": style, "text_mask": seen})[0]
    mask = np.ones((1, 1, count), np.float32)
    chance = np.random.default_rng(int(fingerprint(text, voice, take)[:8], 16))
    latent = chance.standard_normal((1, config["ttl"]["latent_dim"] * config["ttl"]["chunk_compress_factor"], count)).astype(np.float32)
    for step in range(STEPS):
        latent = flow_net.run(None, {"noisy_latent": latent, "text_emb": meaning, "style_ttl": style, "latent_mask": mask, "text_mask": seen,
                                     "current_step": np.array([step], np.float32), "total_step": np.array([STEPS], np.float32)})[0]
    return np.ravel(sound_net.run(None, {"latent": latent})[0])[:int(seconds * rate)].astype(np.float32), rate


if __name__ == "__main__":  # the trial for works()
    if WINDOWS:
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x8007)  # no error window
    _tried = True
    trial, _ = speak("This is a short trial.", 2, "en")
    sys.exit(0 if len(trial) > 20000 and 0.02 < float(np.abs(trial).max()) < 4 else 1)
