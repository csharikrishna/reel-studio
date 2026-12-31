"""Draws every frame of the finished video and mixes its sound."""
import re
import subprocess
import tempfile
import threading
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from . import everyday, hardware, text
from .common import FPS, RATE, StudioError, ffmpeg, quiet_window, run_ffmpeg
from .quality import duration

CUT = {"warm": 0.42, "clean": 0.34, "bold": 0.26}  # seconds that two scenes overlap


# ------------------------------------------------------------------- video in

def read_clip(path, size, seconds, start=0.0, created=False):
    """Decode a clip to exactly `size` at the video's frame rate, filling the frame.

    AI models draw 24 frames a second. Repeating some of them to reach 30 makes slow camera moves stutter. When a
    created clip is long enough, every frame is shown once, a quarter faster. Otherwise new frames are blended in."""
    width, height = size
    rate = f"fps={FPS}"
    if created:
        rate = f"setpts=N/{FPS}/TB,fps={FPS}" if duration(path) * 24 / FPS >= seconds else f"framerate=fps={FPS}:interp_start=0:interp_end=255:scene=100"
    command = [ffmpeg(), "-v", "error", "-nostdin", "-ss", f"{start:.3f}", "-i", str(path), "-t", f"{seconds + 0.2:.3f}", "-an", "-vf",
               f"{rate},scale={width}:{height}:force_original_aspect_ratio=increase:flags=lanczos,crop={width}:{height}", "-pix_fmt", "bgr24", "-f", "rawvideo", "pipe:1"]
    # Frames go through a file: a full-size clip would not fit in a small laptop's memory.
    store = tempfile.TemporaryFile()
    done = subprocess.run(command, stdout=store, stderr=subprocess.PIPE, **quiet_window())
    count = store.tell() // (width * height * 3)
    if done.returncode or not count:
        store.close()
        raise StudioError(f"{Path(path).name} could not be read as a video.")
    return Clip(store, count, size)


class Clip:
    def __init__(self, store, count, size):
        self.store, self.count, self.size = store, count, size
        self.bytes = size[0] * size[1] * 3
        self.turn = threading.Lock()  # several frames are drawn at the same time

    def frame(self, index):
        with self.turn:
            self.store.seek(int(np.clip(index, 0, self.count - 1)) * self.bytes)
            data = self.store.read(self.bytes)
        return np.frombuffer(data, np.uint8).reshape(self.size[1], self.size[0], 3).copy()


class ClipShot:
    """Plays a clip for as long as the scene needs: slowed a little if short, never frozen."""

    def __init__(self, clip, seconds):
        self.clip, self.seconds = clip, seconds
        self.speed = min(1.0, max(clip.count / FPS / max(seconds, 0.1), 0.6))

    def frame(self, t, _):
        position = t * self.seconds * FPS * self.speed
        last = self.clip.count - 1
        if position > last:  # still too short: play it back and forth
            position = last - abs((position % (2 * last)) - last) if last else 0
        index = int(position)
        part = position - index
        first = self.clip.frame(index)
        return first if part < 0.02 or index >= last else cv2.addWeighted(first, 1 - part, self.clip.frame(index + 1), part, 0)


class CardShot:
    """A wide photo or clip shown whole, as a card over a soft copy of itself."""

    def __init__(self, inner, backdrop, size, box):
        self.inner, self.size, self.box = inner, size, box
        x, y, w, h = box
        self.backdrop = backdrop
        mask = np.zeros((h * 2, w * 2), np.uint8)
        radius = 56
        cv2.rectangle(mask, (radius, 0), (w * 2 - radius, h * 2), 255, -1)
        cv2.rectangle(mask, (0, radius), (w * 2, h * 2 - radius), 255, -1)
        for cx in (radius, w * 2 - radius - 1):
            for cy in (radius, h * 2 - radius - 1):
                cv2.circle(mask, (cx, cy), radius, 255, -1)
        self.mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_AREA)
        shade = np.zeros((size[1] // 4, size[0] // 4), np.float32)
        shade[(y + 26) // 4:(y + h + 26) // 4, x // 4:(x + w) // 4] = 1
        shade = cv2.resize(cv2.GaussianBlur(shade, (0, 0), 12), size)
        self.backdrop = (self.backdrop * (1 - 0.55 * shade[..., None])).astype(np.uint8)

    def frame(self, t, seconds):
        zoom = 1.06 + 0.06 * t
        matrix = np.float32([[zoom, 0, self.size[0] * (1 - zoom) / 2], [0, zoom, self.size[1] * (1 - zoom) / 2]])
        out = cv2.warpAffine(self.backdrop, matrix, self.size, flags=cv2.INTER_LINEAR)
        x, y, w, h = self.box
        cover = cv2.merge([self.mask] * 3)
        inner = cv2.multiply(self.inner.frame(t, seconds), cover, scale=1 / 255)
        out[y:y + h, x:x + w] = cv2.add(cv2.multiply(out[y:y + h, x:x + w], 255 - cover, scale=1 / 255), inner)
        return out


class ColorShot:
    """A slowly moving backdrop in the brand's colour, for scenes without any picture."""

    def __init__(self, size, color, seed=0):
        self.size, self.color, self.seed = size, np.float32(color), seed

    def frame(self, t, seconds):
        w, h = self.size[0] // 12, self.size[1] // 12
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        light = np.zeros((h, w), np.float32)
        for i in range(3):
            cx = w * (0.5 + 0.42 * np.sin(seconds * 0.35 + i * 2.1 + self.seed))
            cy = h * (0.42 + 0.32 * np.cos(seconds * 0.28 + i * 1.7 + self.seed * 2))
            light += np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * (w * (0.35 + 0.08 * i)) ** 2)) * (0.55, 0.35, 0.3)[i]
        picture = np.float32([26, 20, 18]) + light[..., None] * self.color * 0.62
        return np.clip(cv2.resize(picture, self.size, interpolation=cv2.INTER_CUBIC), 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------- finish

class Finish:
    """Contrast curve, soft dark edges and fine grain, so different sources look like one film."""

    def __init__(self, size, look, words=True):
        x = np.arange(256, dtype=np.float32) / 255
        curve = x + {"warm": 0.10, "clean": 0.05, "bold": 0.16}[look] * np.sin(2 * np.pi * (x - 0.5)) * 0.5 * (1 - abs(2 * x - 1) * 0.3)
        tint = {"warm": (0.965, 1.0, 1.03), "clean": (1.005, 1.0, 1.0), "bold": (1.0, 1.0, 1.01)}[look]
        self.table = np.stack([np.clip(curve * g * 255 + 0.5, 0, 255) for g in tint], axis=1).astype(np.uint8)[None]
        w, h = size
        yy, xx = np.mgrid[0:h // 4, 0:w // 4].astype(np.float32)
        r = np.sqrt(((xx / (w / 4) - 0.5) * 1.05) ** 2 + ((yy / (h / 4) - 0.5) * 0.95) ** 2)
        fall = {"warm": 0.34, "clean": 0.14, "bold": 0.28}[look]
        edge = 1 - fall * np.clip((r - 0.34) / 0.40, 0, 1) ** 2
        if words:  # captions need a calmer, darker area: it deepens smoothly towards the bottom
            v = np.clip((yy / (h / 4) - 0.50) / 0.30, 0, 1)
            edge *= 1 - (0.34 if look != "clean" else 0.26) * v * v * (3 - 2 * v)
        self.edge = cv2.merge([cv2.resize((edge * 255).astype(np.uint8), size, interpolation=cv2.INTER_LINEAR)] * 3)
        random = np.random.default_rng(5)
        self.grain = [np.clip(random.normal(0, 2.1, (h, w, 1)) + 8, 0, 16).astype(np.uint8).repeat(3, axis=2) for _ in range(4)]
        self.level = np.full((h, w, 3), 8, np.uint8)

    def apply(self, picture, number):
        picture = cv2.multiply(cv2.LUT(picture, self.table), self.edge, scale=1 / 255)
        return cv2.subtract(cv2.add(picture, self.grain[number % 4]), self.level)


def jolt(picture, since, size):
    """The picture jumps closer and shakes for a moment: this just changed everything."""
    k = max(0.0, 1 - since / 0.42) ** 2.2
    if k < 0.004:
        return picture
    zoom, w, h = 1 + 0.115 * k, *size
    x, y = 9 * k * np.sin(since * 71) * w / 1080, 9 * k * np.cos(since * 57) * w / 1080
    return cv2.warpAffine(picture, np.float32([[zoom, 0, w * (1 - zoom) / 2 + x], [0, zoom, h * (1 - zoom) / 2 + y]]), size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def closer(picture, since, size, calm=False):
    """The camera steps closer on one word, and stays there: look at this."""
    if since <= 0:
        return picture
    k = min(since / (0.9 if calm else 0.16), 1.0)
    zoom, w, h = 1 + (0.10 if calm else 0.17) * (1 - (1 - k) ** 3), *size
    return cv2.warpAffine(picture, np.float32([[zoom, 0, w * (1 - zoom) / 2], [0, zoom, h * 0.42 * (1 - zoom)]]), size, flags=cv2.INTER_LINEAR)


def arrive(picture, now, size):
    """The first half second: the picture snaps into place instead of fading in."""
    k = max(0.0, 1 - now / 0.5) ** 3
    if k < 0.004:
        return picture
    zoom, w, h = 1 + 0.22 * k, *size
    return cv2.warpAffine(picture, np.float32([[zoom, 0, w * (1 - zoom) / 2], [0, zoom, h * (1 - zoom) / 2]]), size, flags=cv2.INTER_LINEAR)


def blend(old, new, k, look, size):
    """Scene change. k runs from 0 to 1."""
    k = float(np.clip(k, 0, 1))
    s = k * k * (3 - 2 * k)
    w, h = size
    if look == "warm":  # the old scene swells and melts into the new one
        zoom = 1 + 0.10 * s
        matrix = np.float32([[zoom, 0, w * (1 - zoom) / 2], [0, zoom, h * (1 - zoom) / 2]])
        return cv2.addWeighted(cv2.warpAffine(old, matrix, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT), 1 - s, new, s, 0)
    if look == "clean":  # the new scene slides over the old one
        s = 1 - (1 - k) ** 3
        edge = int(h * (1 - s))
        out = np.empty_like(old)
        lift = int(h * 0.18 * s)
        if edge:
            out[:edge] = cv2.convertScaleAbs(old[lift:lift + edge], alpha=1 - 0.45 * s) if lift + edge <= h else 0
        out[edge:] = new[:h - edge]
        return out
    # bold: a fast sideways whip with motion blur
    s = k ** 2 * 2 if k < 0.5 else 1 - (1 - k) ** 2 * 2
    joined = np.roll(np.concatenate([old, new], axis=1), -int(w * s), axis=1)[:, :w]
    amount = int(150 * np.sin(np.pi * k)) | 1
    return cv2.blur(joined, (amount, 1)) if amount > 3 else joined


# ------------------------------------------------------------------------ words

# Words that belong to the one before them ("chair మీద", "phone पर") or to the one after them ("the chair").
_FOLLOW = {"te": "మీద లో కి కు గా తో ని ను నుంచి వరకు కోసం కూడా లేదు కాదు దగ్గర తర్వాత", "hi": "में पर का की के को से ने तक है हैं हो था थी थे भी ही नहीं वाला वाली वाले", "ta": "தான் கூட இல்ல மேல கிட்ட இருந்து",
           "roman": "meeda lo ki ku ga gaa tho to ni nu nunchi varaku kosam kuda ledu kaadu mein me par pe ka ki ke ko se ne tak hai hain bhi hi nahi nahin wala wali wale dhaan thaan illa mela", "en": ""}
_FOLLOW = {k: set(v.split()) for k, v in _FOLLOW.items()}
_ACTIONS = {"te": ("చే", "అవు", "అయ"), "hi": ("कर", "कीज", "की", "हो"), "ta": ("பண்", "ஆக"), "roman": ("chey", "chest", "kar", "kij", "pann", "panr"), "en": ()}  # "order చేయండి" stays together
_LEAD = set("a an the to of in on at for with and or but our your my his her their is are was i we you it no not so every one "
            "ఆ ఈ ఒక ఒక్క మీ మా నా ప్రతి वो ये यह इस उस एक हर मेरा मेरी आपका आपकी हमारा हमारी அந்த இந்த ஒரு எங்க உங்க என் "
            "aa ee oka okka mee maa naa prathi wo vo ye yeh ek har mera meri aapka aapki hamara hamari andha indha oru enga unga".split())
_LETTERS = {"en": 18, "te": 14, "hi": 17, "ta": 15, "roman": 18}


def caption_words(words, strong="", roman="", language="en", letters="spoken"):
    """(text, start, end, is it the word that matters) for the captions, in the script the person chose."""
    plain = lambda t: re.sub(r"[^\w\u0900-\u0dff]", "", t.lower())
    marked = next((n for n, w in enumerate(words) if plain(strong) and plain(w[0]) == plain(strong)), -1)
    result = [(w, a, b, n == marked) for n, (w, a, b) in enumerate(words)]
    if letters != "roman" or language == "en" or not words:
        return result
    written = roman.split()
    if len(written) != len(words):  # no spelling from the director, or not word for word: spell it here
        written = [everyday.roman(w[0], language) for w in words]
    return [(w.replace("।", "."), a, b, m) for w, (_, a, b, m) in zip(written, result)]


def caption_groups(words, language):
    """Groups of one to four words that break where a speaker breathes and never tear apart what belongs together.

    All ways to divide the line are compared, and the one with the lowest cost wins."""
    limit, count = _LETTERS[language], len(words)
    plain = [re.sub(r"[^\w\u0900-\u0dff]", "", w[0].lower()) for w in words]
    best = [(0.0, 0)] + [(float("inf"), 0)] * count
    for end in range(1, count + 1):
        for start in range(max(0, end - 4), end):
            group = words[start:end]
            length = sum(len(w[0]) for w in group) + len(group) - 1
            if length > limit and len(group) > 1:
                continue
            cost = 0.55 + 1.6 * max(0.0, 0.75 - length / limit) ** 2
            if group[-1][2] - group[0][1] < 0.45:
                cost += 0.8  # too short to read
            for i in range(start, end - 1):  # breaks that this group ignores
                cost += 6 if words[i][0][-1:] in ".!?।" else 1.4 if words[i][0][-1:] in ",;:" else 0
                cost += 3 if words[i + 1][1] - words[i][2] > 0.4 else 0
            if end < count and words[end - 1][0][-1:] not in ".!?।,;:":
                cost += 0.2
                if plain[end] in _FOLLOW[language] or plain[end].startswith(_ACTIONS[language]) or plain[end - 1] in _LEAD:
                    cost += 1.6
            if best[start][0] + cost < best[end][0]:
                best[end] = (best[start][0] + cost, start)
    groups, end = [], count
    while end:
        groups.insert(0, words[best[end][1]:end])
        end = best[end][1]
    return groups


STYLES = {"warm": "pop", "clean": "clean", "bold": "box"}  # what "auto" means for each look


class Words:
    """Everything written on screen for one plan."""

    def __init__(self, size, language, look, accent, style="auto", letters="spoken"):
        self.size, self.language, self.look = size, language, look
        self.accent = tuple(float(c) for c in accent)
        self.unit = min(size) / 1080
        self.tall = size[1] > size[0] * 1.3
        self.style = STYLES[look] if style == "auto" else style
        self.letters = "en" if letters == "roman" else language  # which font the captions use
        light = 0.114 * self.accent[0] + 0.587 * self.accent[1] + 0.299 * self.accent[2]
        self.on_accent = (24, 20, 18) if light > 128 else (255, 255, 255)

    def _faces(self, group):
        """Fonts, positions and width of one group. The word that matters is set a little larger."""
        big = int((92 if self.tall else 72) * self.unit)
        width = self.size[0] * 0.80  # clear of the buttons at the right edge in Instagram and YouTube
        while True:
            faces = [text.font(self.letters, "ExtraBold", int(big * (1.16 if w[3] and self.style != "box" else 1))) for w in group]
            space = faces[0].width(" ") * (1.75 if self.style == "box" else 1.35)
            widths = [f.width(w[0]) for f, w in zip(faces, group)]
            total = sum(widths) + space * (len(group) - 1)
            if total <= width or big <= 30:
                return faces, widths, space, total, big
            big = max(int(big * min(width / total, 0.97)), 30)

    def captions(self, frame, groups, now):
        for index, group in enumerate(groups):
            begin = group[0][1] - 0.09  # a word must be there when it is heard, never after
            until = groups[index + 1][0][1] - 0.09 if index + 1 < len(groups) else group[-1][2] + 0.35
            if not begin <= now < min(until, group[-1][2] + 0.6):
                continue
            faces, widths, space, total, big = self._faces(group)
            x = (self.size[0] - total) / 2
            line = self.size[1] * (0.70 if self.tall else 0.80) + big * 0.33  # all words stand on this line
            age = now - begin
            pop = 1 - (1 - min(age / 0.16, 1)) ** 3
            alpha = min(age / 0.08, 1)
            started = [i for i, word in enumerate(group) if word[1] - 0.09 <= now]
            speaking = started[-1] if started and now < group[started[-1]][2] + 0.10 else -1
            for position, (word, face) in enumerate(zip(group, faces)):
                active, current = position < len(started), position == speaking
                color, scale, lift, shade = (255, 255, 255), 1.0, (1 - pop) * 22 * self.unit, 0.72
                if self.style == "clean":
                    color = self.accent if word[3] else color
                    seen = alpha
                else:
                    seen = alpha if active else alpha * 0.80
                    scale = 0.86 + 0.14 * pop
                    if self.style == "pop":
                        color = self.accent if current or (word[3] and active) else color
                        scale *= 1.045 if current else 1
                    elif current:
                        grow = 1 - (1 - min(max((now - word[1] + 0.09) / 0.10, 0), 1)) ** 3
                        pad_x, pad_y = space * 0.36, big * 0.10
                        high = face.ascent + face.descent * 0.78 + 1.3 * pad_y
                        text.paint(frame, _pill(int(widths[position] + 2 * pad_x), int(high), 0.26), x - pad_x, line - face.ascent - pad_y * 0.75 + lift, self.accent, alpha, 0.90 + 0.10 * grow)
                        color, shade = self.on_accent, 0
                    elif word[3] and active:
                        color = self.accent
                text.write(frame, face, word[0], x, line - face.ascent + lift, color, seen, scale, shade=shade, blur=int(14 * self.unit) | 1)
                x += widths[position] + space

    def title(self, frame, words, now, length, hero):
        """A heading at the top. The first scene gets a bolder version kept in the upper safe band above faces."""
        if not words:
            return
        size = int((104 if hero else 72) * self.unit * (1 if self.tall else 0.8))
        width = self.size[0] * 0.84
        face, lines = text.fit(words, self.language, "ExtraBold", size, width, 2 if (hero and self.tall) else (3 if hero else 2))
        gone = np.clip((now - (length - 0.35)) / 0.3, 0, 1)
        leading = (face.ascent + face.descent) * (0.84 if self.language == "en" else 0.96)
        top = self.size[1] * (0.068 if (self.tall and hero) else 0.115 if self.tall else 0.06)
        left = self.size[0] * 0.08
        bar = 1 - (1 - np.clip(now / 0.45, 0, 1)) ** 3
        if bar > 0:
            x, y = int(left), int(top - 18 * self.unit)
            cv2.rectangle(frame, (x, y), (x + int(110 * self.unit * bar * (1 - gone)), y + int(9 * self.unit)), self.accent, -1, cv2.LINE_AA)
        for index, line in enumerate(lines):
            k = 1 - (1 - np.clip((now - 0.12 - index * 0.10) / 0.5, 0, 1)) ** 3
            text.write(frame, face, line, left, top + index * leading + (1 - k) * 46 * self.unit, (255, 255, 255), float(k * (1 - gone)), shade=0.68, blur=int(18 * self.unit) | 1)

    def end_card(self, frame, end, brand, logo, now):
        """Name, tagline and contact, centred."""
        unit, (width, height) = self.unit, self.size
        rise = lambda delay: float(1 - (1 - np.clip((now - delay) / 0.55, 0, 1)) ** 3)
        y = height * (0.37 if self.tall else 0.27)
        if logo is not None:
            h, w = logo.shape[:2]
            k = rise(0.05)
            x0, y0 = int((width - w) / 2), int(y - h - 30 * unit + (1 - k) * 40 * unit)
            region = frame[max(y0, 0):y0 + h, x0:x0 + w]
            part = logo[-region.shape[0]:]
            cover = part[..., 3:].astype(np.float32) / 255 * k
            region[:] = (region * (1 - cover) + part[..., :3] * cover).astype(np.uint8)
        if end["title"]:
            face, lines = text.fit(end["title"], self.language, "ExtraBold", int(140 * unit), width * 0.86, 2)
            for index, line in enumerate(lines):
                k = rise(0.12 + index * 0.08)
                text.write(frame, face, line, (width - face.width(line)) / 2, y + (1 - k) * 50 * unit, (255, 255, 255), k, shade=0.4, blur=int(18 * unit) | 1)
                y += (face.ascent + face.descent) * 0.92
        k = rise(0.30)
        half = int(70 * unit * k)
        cv2.rectangle(frame, (width // 2 - half, int(y + 22 * unit)), (width // 2 + half, int(y + 31 * unit)), self.accent, -1, cv2.LINE_AA)
        y += 62 * unit
        if brand["tagline"]:
            face, lines = text.fit(brand["tagline"], self.language, "SemiBold", int(58 * unit), width * 0.86, 1, smallest=int(46 * unit))
            k = rise(0.38)
            for line in lines:
                text.write(frame, face, line, (width - face.width(line)) / 2, y + (1 - k) * 36 * unit, (238, 238, 238), k, shade=0.4, blur=int(14 * unit) | 1)
                y += (face.ascent + face.descent) * 0.98
        if end["button"]:
            face, (line, *_) = text.fit(end["button"], self.language, "ExtraBold", int(60 * unit), width * 0.72, 1)
            k = rise(0.55)
            w, h = face.width(line) + 108 * unit, face.ascent + face.descent + 44 * unit
            x0, y0 = (width - w) / 2, y + 60 * unit + (1 - k) * 40 * unit
            mask = _pill(int(w), int(h))
            text.paint(frame, mask, x0, y0, self.accent, k)
            text.write(frame, face, line, (width - face.width(line)) / 2, y0 + h / 2 - face.ascent + face.size * 0.33, self.on_accent, k, shade=0)


@lru_cache(maxsize=64)
def _pill(width, height, round_=0.5):
    """A rectangle with round corners. 0.5 makes the ends half circles."""
    w, h = width * 4, height * 4
    mask, radius = np.zeros((h, w), np.uint8), int(min(w, h) * round_)
    cv2.rectangle(mask, (radius, 0), (w - radius, h), 255, -1)
    cv2.rectangle(mask, (0, radius), (w, h - radius), 255, -1)
    for cx in (radius, w - radius - 1):
        for cy in (radius, h - radius - 1):
            cv2.circle(mask, (cx, cy), radius, 255, -1)
    return cv2.resize(mask, (width, height), interpolation=cv2.INTER_AREA)


# ------------------------------------------------------------------------ sound

VOICE = ("highpass=f=75,equalizer=f=260:t=q:w=1.0:g=-1.8,equalizer=f=3800:t=q:w=1.1:g=1.6,equalizer=f=10500:t=q:w=0.8:g=1.0,"
         "deesser=i=0.18:m=0.4,acompressor=threshold=0.10:ratio=2.2:attack=9:release=150:makeup=1.72")


def polish(voice):
    """What a sound engineer does to a voice: no rumble, less boom, clearer words, softer S, an even level."""
    done = run_ffmpeg("-f", "f32le", "-ar", RATE, "-ac", 1, "-i", "pipe:0", "-af", VOICE, "-f", "f32le", "pipe:1", data=voice.astype("<f4").tobytes())
    result = np.frombuffer(done.stdout, "<f4")
    if len(result) < len(voice):
        result = np.pad(result, (0, len(voice) - len(result)))
    return result[:len(voice)].copy()


def scene_sound(path, seconds):
    """The natural sounds of a clip as quiet stereo, exactly `seconds` long. None when there is nothing to hear."""
    done = subprocess.run([ffmpeg(), "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0?", "-af", "highpass=f=90,lowpass=f=9000", "-ar", str(RATE), "-ac", "2", "-f", "f32le", "pipe:1"], capture_output=True, **quiet_window())
    sound = np.frombuffer(done.stdout[:len(done.stdout) // 8 * 8], "<f4").reshape(-1, 2).T.copy()
    need, join = int(seconds * RATE), int(0.35 * RATE)
    if sound.shape[1] < RATE // 2:
        return None
    loud = float(np.sqrt(np.mean(sound ** 2)))
    if loud < 1e-4:
        return None
    sound = np.clip(sound * min(0.020 / loud, 12), -0.12, 0.12)
    while sound.shape[1] < need:  # too short: go on with itself, joined softly
        join = min(join, sound.shape[1] // 3)
        fade = np.linspace(0, 1, join, dtype=np.float32)
        sound = np.concatenate([sound[:, :-join], sound[:, -join:] * (1 - fade) + sound[:, :join] * fade, sound[:, join:]], axis=1)
    sound = sound[:, :need]
    edge = np.linspace(0, 1, int(0.18 * RATE), dtype=np.float32)
    sound[:, :len(edge)] *= edge
    sound[:, -len(edge):] *= edge[::-1]
    return sound


def mix(total, speech, track, moves, places=(), silences=()):
    """Voice up front, the sounds of the place under it, and music that steps back while someone speaks."""
    size = int(total * RATE)
    voice = np.zeros(size, np.float32)
    for samples, start in speech:
        at = int(start * RATE)
        end = min(size, at + len(samples))
        loud = np.sqrt(np.mean(samples ** 2)) + 1e-6
        voice[at:end] += samples[:end - at] * (0.11 / loud)
    if speech:
        voice = polish(voice)
    out = np.zeros((2, size), np.float32)
    step = RATE // 50
    level = np.abs(np.pad(voice, (0, step))[:(size // step + 1) * step]).reshape(-1, step).max(axis=1)
    talking = (level > 0.02).astype(np.float32)
    # Duck a little before the voice starts, recover slowly after it ends.
    spread = np.array([talking[max(0, i - 22):i + 9].max() for i in range(len(talking))])
    kernel = np.hanning(17)
    smooth = np.convolve(np.pad(spread, 8, mode="edge"), kernel / kernel.sum(), mode="valid")
    quiet = lambda amount: np.interp(np.arange(size), np.arange(len(smooth)) * step, 1 - amount * smooth).astype(np.float32)
    if track is not None:
        music = track[:, :size]
        level = quiet(0.70)
        for begin, end in silences:  # the music holds its breath, and comes back softly
            edge = (np.arange(size) / RATE).astype(np.float32)
            level = level * np.clip(np.maximum((begin - edge) / 0.09, (edge - end) / 0.35), 0, 1)
        out[:, :music.shape[1]] += music * 0.42 * level[:music.shape[1]]
    if places:
        gain = quiet(0.45)
        for sound, start in places:
            at = int(start * RATE)
            end = min(size, at + sound.shape[1])
            out[:, at:end] += sound[:, :end - at] * gain[at:end]
    if silences:  # a quiet room, never dead air: a real silence sounds like a fault
        air = np.random.default_rng(9).standard_normal((2, size)).astype(np.float32)
        kernel = np.hanning(75).astype(np.float32)
        out += np.stack([np.convolve(side, kernel / np.sqrt((kernel ** 2).sum()), mode="same") for side in air]) * 0.0016
    for sound, start in moves:
        at = max(0, int(start * RATE))
        end = min(size, at + sound.shape[1])
        out[:, at:end] += sound[:, :end - at]
    return out + voice


# ------------------------------------------------------------------ writing the file

# Measured on uncompressed frames: practically the quality of "faster" at the same number, in little more than half the time.
PLAIN = ("-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-profile:v", "high")
# Measured on 1080x1920 clay frames (face/caption/dark): cq 28 maxrate 6M cuts 77.5 MB -> 25.1 MB (29.5 MB / 45 s) at 42.4-43.6 dB PSNR with no visible loss.
CARD = ("-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", "28", "-b:v", "0", "-maxrate", "6M", "-bufsize", "9M", "-spatial-aq", "1", "-profile:v", "high")


def share(project):
    """Write a compact sharing copy (PROJECT-small.mp4: 540 wide, libx264, crf 28, aac 96k). Leaves video.mp4 intact."""
    folder = Path(project).resolve()
    src = folder / "video.mp4" if folder.is_dir() else folder
    if not src.is_file():
        raise StudioError(f"Video not found: {src}")
    name = folder.name if folder.is_dir() else src.stem
    dst = (folder.parent if folder.is_dir() else src.parent) / f"{name}-small.mp4"
    run_ffmpeg(
        "-i", src,
        "-vf", "scale=540:-2:flags=lanczos",
        "-c:v", "libx264", "-preset", "medium", "-crf", "28", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "96k",
        "-movflags", "+faststart",
        dst,
    )
    return dst


@lru_cache(maxsize=1)
def encoder():
    """The graphics card writes the file when it really can, which leaves the processor free for drawing."""
    if hardware.nvidia():
        try:
            run_ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=0.3", *CARD, "-pix_fmt", "yuv420p", "-f", "null", "-")
            return CARD
        except StudioError:
            pass
    return PLAIN


class Writer:
    """Sends frames to ffmpeg, together with the finished sound."""

    def __init__(self, path, size, audio_file, codec=PLAIN):
        self.size = size
        self.log = tempfile.TemporaryFile()
        width, height = size
        self.process = subprocess.Popen(
            [ffmpeg(), "-hide_banner", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{width}x{height}", "-r", str(FPS), "-colorspace", "bt709", "-color_range", "tv", "-i", "pipe:0", "-i", str(audio_file),
             "-map", "0:v", "-map", "1:a", *codec, "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
             "-af", "acompressor=threshold=-18dB:ratio=1.8:attack=15:release=200,loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.84:attack=2:release=60:level=false", "-ar", str(RATE), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(path)],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self.log, **quiet_window())

    def write(self, frame):
        """`frame` comes from `to_yuv`."""
        try:
            self.process.stdin.write(frame)
        except OSError as exc:
            raise StudioError(f"ffmpeg stopped while writing the video: {self._tail()}") from exc

    def _tail(self):
        self.log.seek(0)
        return self.log.read().decode("utf-8", "replace")[-500:]

    def close(self):
        self.process.stdin.close()
        if self.process.wait():
            raise StudioError(f"ffmpeg could not finish the video: {self._tail()}")
        self.log.close()

    def abort(self):
        self.process.kill()
        self.process.wait()
        self.log.close()


_BT709 = np.float32([[0.0620, 0.6142, 0.1826, 16], [0.4392, -0.3386, -0.1006, 128], [-0.0403, -0.3989, 0.4392, 128]])


def to_yuv(picture):
    """BGR to the 4:2:0 layout ffmpeg wants, with HD colours (OpenCV's own conversion uses SD ones)."""
    height, width = picture.shape[:2]
    luma = cv2.transform(picture, _BT709[:1])
    small = cv2.transform(cv2.resize(picture, (width // 2, height // 2), interpolation=cv2.INTER_AREA), _BT709[1:])
    return luma.tobytes() + small[..., 0].tobytes() + small[..., 1].tobytes()
