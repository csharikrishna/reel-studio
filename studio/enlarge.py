"""Makes small pictures sharp at video size, on any CPU.

A small Real-ESRGAN network (general x4 v3, BSD-3-Clause) rebuilds edges and texture and removes JPEG dirt.
A quarter of the plain picture stays in the result, so labels, skin and fabric keep their real look."""
import os
import time

import cv2
import numpy as np

from .common import ASSETS, fingerprint

MODEL = ASSETS / "models" / "photo-enlarger.onnx"
TILE, EDGE = 256, 16
WORTH, PATIENCE = 1.2, 75  # enlarge when it must grow at least this much, and only if it takes less than this many seconds
_session = None


def _run(tile):
    global _session
    if _session is None:
        import onnxruntime
        onnxruntime.disable_telemetry_events()
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = max(1, (os.cpu_count() or 2) - 1)
        _session = onnxruntime.InferenceSession(str(MODEL), options, providers=["CPUExecutionProvider"])
    out = _session.run(None, {"x": tile[None, :, :, ::-1].transpose(0, 3, 1, 2).astype(np.float32) / 255})[0][0]
    return (np.clip(out.transpose(1, 2, 0)[:, :, ::-1], 0, 1) * 255 + 0.5).astype(np.uint8)


def enlarge(image, factor, cache, tell=lambda part: None):
    """The picture `factor` times larger. Falls back to plain resizing when that is enough or the computer is too slow."""
    height, width = image.shape[:2]
    size = (round(width * factor), round(height * factor))
    plain = cv2.resize(image, size, interpolation=cv2.INTER_LANCZOS4)
    if factor < WORTH or not MODEL.is_file():
        return plain
    file = cache / f"large-{fingerprint('large-1', hash_of(image), list(size))}.png"
    if file.is_file():
        found = cv2.imdecode(np.fromfile(str(file), np.uint8), cv2.IMREAD_COLOR)
        if found is not None:
            return found
    out = np.zeros((size[1], size[0], 3), np.uint8)
    padded = cv2.copyMakeBorder(image, EDGE, EDGE, EDGE, EDGE, cv2.BORDER_REFLECT_101)
    places = [(x, y) for y in range(0, height, TILE) for x in range(0, width, TILE)]
    began = time.monotonic()
    for number, (x, y) in enumerate(places):
        w, h = min(TILE, width - x), min(TILE, height - y)
        big = _run(padded[y:y + h + 2 * EDGE, x:x + w + 2 * EDGE])
        x0, y0, x1, y1 = round(x * factor), round(y * factor), round((x + w) * factor), round((y + h) * factor)
        # Map the tile into the result with exact positions, so neighbours meet without a seam.
        step = 4 / factor
        shift = lambda start, corner: (start + 0.5) * step - 0.5 - (corner - EDGE) * 4
        soft = cv2.GaussianBlur(big, (0, 0), 0.35 * step) if step > 1.3 else big
        part = cv2.warpAffine(soft, np.float32([[step, 0, shift(x0, x)], [0, step, shift(y0, y)]]), (x1 - x0, y1 - y0), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        out[y0:y1, x0:x1] = part
        spent = time.monotonic() - began
        if number == 1 and spent / 2 * len(places) > PATIENCE:
            return plain
        tell((number + 1) / len(places))
    out = cv2.addWeighted(out, 0.75, plain, 0.25, 0)
    file.write_bytes(cv2.imencode(".png", out, [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tobytes())
    return out


def part_of(image, box, factor, sharp=True):
    """A part of a picture at its exact place in the `factor` times larger one: (pixels, x, y). For patches that
    must fit a picture made by `enlarge` without a visible edge."""
    height, width = image.shape[:2]
    x, y, w, h = box
    x0, y0, x1, y1 = round(x * factor), round(y * factor), round((x + w) * factor), round((y + h) * factor)
    out = np.zeros((y1 - y0, x1 - x0, 3), np.uint8)
    padded = cv2.copyMakeBorder(image, EDGE, EDGE, EDGE, EDGE, cv2.BORDER_REFLECT_101)
    use = sharp and factor >= WORTH and MODEL.is_file()
    for ty in range(y, y + h, TILE):
        for tx in range(x, x + w, TILE):
            tw, th = min(TILE, x + w - tx), min(TILE, y + h - ty)
            small = padded[ty:ty + th + 2 * EDGE, tx:tx + tw + 2 * EDGE]
            a, b, c, d = round(tx * factor), round(ty * factor), round((tx + tw) * factor), round((ty + th) * factor)

            def place(source, times, method):
                step = times / factor
                shift = lambda start, corner: (start + 0.5) * step - 0.5 - (corner - EDGE) * times
                return cv2.warpAffine(source, np.float32([[step, 0, shift(a, tx)], [0, step, shift(b, ty)]]), (c - a, d - b), flags=method | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
            plain = place(small, 1, cv2.INTER_LANCZOS4)
            if use:
                big = _run(small)
                if 4 / factor > 1.3:
                    big = cv2.GaussianBlur(big, (0, 0), 0.35 * 4 / factor)
                plain = cv2.addWeighted(place(big, 4, cv2.INTER_CUBIC), 0.75, plain, 0.25, 0)
            out[b - y0:d - y0, a - x0:c - x0] = plain
    return out, x0, y0


def read(path):
    """A picture from any folder: OpenCV's own reader fails on Windows when the path has non-English letters."""
    return cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)


def hash_of(image):
    import hashlib
    return hashlib.sha256(image.tobytes()).hexdigest()
