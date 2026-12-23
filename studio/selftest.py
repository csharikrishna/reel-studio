"""One small, free, real request to every connected service, so a problem is found before a video is made."""
import time

import cv2
import numpy as np

from . import brains, cloud, voice
from .common import RATE, StudioError, settings

LINE = {"te": "నేను chair మీద కూర్చుని coffee తాగుతున్నా.", "ta": "நான் chair-ல உக்காந்து coffee குடிக்கிறேன்.", "en": "Hello. This is a short test."}
SHEET = "Answer with one JSON object: {\"colour\": \"the main colour of the picture in one English word\"}"


def _director(brain):
    red = cv2.imencode(".jpg", np.full((96, 96, 3), (40, 40, 210), np.uint8))[1].tobytes()
    models = [m for m in brain.models if m in brain.offered()] or list(brain.models)
    problem = None
    for model in models[:3]:
        sees = bool(brains.SEES.search(model))
        try:
            answer = brains._chat(brain, model, "You answer in JSON.", SHEET if sees else "Answer with one JSON object: {\"colour\": \"red\"}", [("Picture", red)] if sees else (), lambda: False, False)
            return f"{model} answers" + (" and can see pictures" if sees and "red" in str(answer.get("colour", "")).lower() else "")
        except StudioError as exc:
            problem = exc
    raise problem or StudioError("No model is available.")


def _speaks(audio):
    seconds = len(audio) / RATE
    if not 0.8 < seconds < 15:
        raise StudioError(f"the voice sample is {seconds:.1f} seconds long, which is not right")
    return f"{seconds:.1f} seconds of clear sound"


def _picture():
    data = cloud.nvidia_picture("Close-up of a brass oil lamp on a wooden table, warm evening light from the left, soft dark background.", "1:1", 7, lambda: False)
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None or image.std() < 6:
        raise StudioError("the picture was empty")
    return f"created a picture, {image.shape[1]} x {image.shape[0]}"


def run(tell=lambda text, part=0: None):
    """Returns a list of {name, ok, text, seconds}. Paid services are named, not called."""
    tests = [(f"Director: {b.name}", lambda b=b: _director(b)) for b in brains.available()]
    if brains.key("nvidia"):
        tests.append(("Pictures: NVIDIA", _picture))
    if brains.key("gemini"):
        tests += [("Voice: Gemini, Telugu", lambda: _speaks(voice._request([(LINE["te"], "warm and natural")], "gemini:Sulafat", "te", "natural", lambda: False)))]
    if brains.key("sarvam"):
        tests.append(("Voice: Sarvam, Telugu", lambda: _speaks(voice._request([(LINE["te"], "")], "sarvam:neha", "te", "natural", lambda: False))))
    if settings()["speech_url"]:
        tests.append(("Voice: your voice server", lambda: _speaks(voice._request([(LINE["en"], "")], "server:default", "en", "natural", lambda: False))))
    tests += [(f"Voice: Microsoft, {name}", lambda code=code, who=who: _speaks(voice._edge(LINE[code], who)[0])) for code, name, who in (("te", "Telugu", "te-IN-ShrutiNeural"), ("ta", "Tamil", "ta-IN-PallaviNeural"))]
    results = []
    for number, (name, work) in enumerate(tests):
        tell(f"Testing {name}", number / len(tests))
        began = time.monotonic()
        try:
            text, ok = work(), True
        except StudioError as exc:
            text, ok = str(exc), False
        except Exception as exc:  # a service that changed its answers must not hide the other results
            text, ok = f"unexpected answer ({type(exc).__name__}: {exc})", False
        results.append({"name": name, "ok": ok, "text": text, "seconds": round(time.monotonic() - began, 1)})
    if brains.key("gemini"):
        results.append({"name": "Pictures and clips: Gemini", "ok": None, "text": "not tested, because each request costs money", "seconds": 0})
    return results
