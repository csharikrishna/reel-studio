"""Text drawing with full shaping, so Telugu, Hindi and Tamil letters join correctly on every system."""
import threading
from functools import lru_cache

import cv2
import freetype
import numpy as np
import uharfbuzz as hb

from .common import FONTS

FAMILY = {"en": "AnekLatin", "te": "AnekTelugu", "hi": "AnekDevanagari", "ta": "AnekTamil"}


def _runs(text):
    """Split mixed text by script: "Fresh గా" is shaped as English and Telugu, each by its own rules."""
    runs, kind = [], None
    for ch in text:
        code = ord(ch)
        now = code // 128 if 0x0900 <= code < 0x0E00 else 0 if ch.isalpha() else None  # each Indian script has its own block of 128
        if not runs or (now is not None and kind is not None and now != kind):
            runs.append("")
            kind = now
        elif kind is None:
            kind = now
        runs[-1] += ch
    return runs


class Font:
    def __init__(self, language, weight, size):
        path = FONTS / f"{FAMILY[language]}-{weight}.ttf"
        self.size = size
        data = path.read_bytes()
        self.shaper = hb.Font(hb.Face(data))
        self.shaper.scale = (size * 64, size * 64)
        self.face = freetype.Face(str(path))
        self.face.set_char_size(size * 64)
        self.ascent = self.face.size.ascender / 64
        self.descent = -self.face.size.descender / 64
        self.turn = threading.RLock()  # a font draws for one thread at a time

    @lru_cache(maxsize=4096)
    def shape(self, text):
        glyphs = []
        for run in _runs(text):
            buffer = hb.Buffer()
            buffer.add_str(run)
            buffer.guess_segment_properties()
            with self.turn:
                hb.shape(self.shaper, buffer)
            glyphs += [(i.codepoint, p.x_offset / 64, p.y_offset / 64, p.x_advance / 64) for i, p in zip(buffer.glyph_infos, buffer.glyph_positions)]
        return glyphs

    @lru_cache(maxsize=4096)
    def width(self, text):
        return sum(g[3] for g in self.shape(text))

    @lru_cache(maxsize=1024)
    def mask(self, text, tracking=0.0):
        """Coverage image (0..255) with a margin of `size // 2` around the text's line box."""
        with self.turn:
            return self._mask(text, tracking)

    def _mask(self, text, tracking):
        margin = self.size // 2
        glyphs = self.shape(text)
        width = int(np.ceil(self.width(text) + tracking * len(glyphs))) + 2 * margin
        height = int(np.ceil(self.ascent + self.descent)) + 2 * margin
        canvas = np.zeros((height, width), np.uint8)
        pen = float(margin)
        for glyph, dx, dy, advance in glyphs:
            x = pen + dx
            self.face.set_transform(freetype.Matrix(0x10000, 0, 0, 0x10000), freetype.Vector(int((x % 1) * 64), 0))
            self.face.load_glyph(glyph, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING)
            slot = self.face.glyph
            bitmap = slot.bitmap
            if bitmap.width and bitmap.rows:
                pixels = np.array(bitmap.buffer, np.uint8).reshape(bitmap.rows, bitmap.pitch)[:, :bitmap.width]
                left, top = int(x) + slot.bitmap_left, int(round(margin + self.ascent - dy)) - slot.bitmap_top
                x0, y0 = max(left, 0), max(top, 0)
                x1, y1 = min(left + bitmap.width, width), min(top + bitmap.rows, height)
                if x1 > x0 and y1 > y0:
                    view = canvas[y0:y1, x0:x1]
                    np.maximum(view, pixels[y0 - top:y1 - top, x0 - left:x1 - left], out=view)
            pen += advance + tracking
        return canvas


@lru_cache(maxsize=64)
def font(language, weight, size):
    return Font(language, weight, int(size))


def wrap(text, face, width):
    lines = []
    for word in text.split():
        if lines and face.width(lines[-1] + " " + word) <= width:
            lines[-1] += " " + word
        else:
            lines.append(word)
    # Avoid one short word alone on the last line.
    if len(lines) > 1 and " " in lines[-2] and face.width(lines[-1]) < 0.50 * face.width(lines[-2]):
        head, tail = lines[-2].rsplit(" ", 1)
        if face.width(tail + " " + lines[-1]) <= width:
            lines[-2:] = [head, tail + " " + lines[-1]]
    return lines


def fit(text, language, weight, size, width, max_lines, smallest=34):
    """The largest font, up to `size`, that sets the text in `max_lines` lines."""
    while True:
        face = font(language, weight, size)
        lines = wrap(text, face, width)
        if size <= smallest or (len(lines) <= max_lines and all(face.width(l) <= width for l in lines)):
            return face, lines
        size = int(size * 0.93)


def paint(frame, mask, x, y, color, alpha=1.0, scale=1.0):
    """Blend a coverage mask onto a BGR frame. (x, y) is the mask's top left at scale 1."""
    if alpha <= 0.003:
        return
    height, width = mask.shape
    fraction_x, fraction_y = x - np.floor(x), y - np.floor(y)
    if scale != 1.0 or fraction_x > 0.02 or fraction_y > 0.02:
        w2, h2 = int(np.ceil(width * scale)) + 1, int(np.ceil(height * scale)) + 1
        x += width * (1 - scale) / 2
        y += height * (1 - scale) / 2
        matrix = np.float32([[scale, 0, x - np.floor(x)], [0, scale, y - np.floor(y)]])
        mask = cv2.warpAffine(mask, matrix, (w2, h2), flags=cv2.INTER_LINEAR)
    left, top = int(np.floor(x)), int(np.floor(y))
    x0, y0 = max(left, 0), max(top, 0)
    x1, y1 = min(left + mask.shape[1], frame.shape[1]), min(top + mask.shape[0], frame.shape[0])
    if x1 <= x0 or y1 <= y0:
        return
    region = frame[y0:y1, x0:x1]
    cover = mask[y0 - top:y1 - top, x0 - left:x1 - left]
    if alpha < 0.996:
        cover = cv2.convertScaleAbs(cover, alpha=alpha)
    cover = cv2.merge([cover, cover, cover])
    ink = cv2.multiply(cover, tuple(float(c) / 255 for c in color) + (0.0,)) if any(color) else 0
    frame[y0:y1, x0:x1] = cv2.add(cv2.multiply(region, cv2.bitwise_not(cover), scale=1 / 255), ink)


@lru_cache(maxsize=512)
def shadow(face, text, tracking, blur):
    mask = cv2.copyMakeBorder(face.mask(text, tracking), blur * 2, blur * 2, blur * 2, blur * 2, cv2.BORDER_CONSTANT)
    grown = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (blur | 1, blur | 1)))
    return cv2.GaussianBlur(grown, (0, 0), blur * 0.6)


def write(frame, face, text, x, baseline_top, color, alpha=1.0, scale=1.0, tracking=0.0, shade=0.55, blur=12):
    """Draw one line. (x, baseline_top) is the top left of the line box."""
    margin = face.size // 2
    if shade:
        paint(frame, shadow(face, text, tracking, blur), x - margin - 2 * blur, baseline_top - margin - 2 * blur + face.size * 0.04, (0, 0, 0), alpha * shade, scale)
    paint(frame, face.mask(text, tracking), x - margin, baseline_top - margin, color, alpha, scale)
