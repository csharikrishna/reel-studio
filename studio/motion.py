"""Camera moves for still photos.

A small depth model (Depth Anything V2 Small, Apache 2.0) estimates what is near and far,
so the camera can really move through the photo instead of only zooming. It runs on any CPU."""
import cv2
import numpy as np

from .common import MODELS, StudioError, fingerprint

DEPTH_MODEL = MODELS / "depth_anything_v2_vits_dynamic.onnx"
_session = None

# start and end of (sideways, up, zoom); depth decides how much each point follows
PATHS = {
    "push_in": ((0.0, 0.10, 1.00), (0.0, -0.10, 1.13)),
    "pull_out": ((0.12, 0.0, 1.15), (-0.12, 0.05, 1.01)),
    "slide_left": ((0.85, 0.0, 1.05), (-0.85, 0.0, 1.09)),
    "slide_right": ((-0.85, 0.0, 1.05), (0.85, 0.0, 1.09)),
    "rise": ((0.0, 0.85, 1.05), (0.0, -0.70, 1.08)),
    "orbit": ((-0.80, 0.22, 1.03), (0.80, -0.18, 1.13)),
}
SEQUENCE = ("push_in", "orbit", "slide_left", "pull_out", "rise", "slide_right")


def load_photo(path):
    data = np.fromfile(str(path), np.uint8)  # imdecode also handles non-English paths on Windows
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        from PIL import Image, ImageOps
        try:
            with Image.open(path) as picture:
                image = cv2.cvtColor(np.array(ImageOps.exif_transpose(picture).convert("RGB")), cv2.COLOR_RGB2BGR)
        except OSError as exc:
            raise StudioError(f"{path.name} could not be opened as a photo.") from exc
    largest = max(image.shape[:2])
    if largest > 3200:
        image = cv2.resize(image, None, fx=3200 / largest, fy=3200 / largest, interpolation=cv2.INTER_AREA)
    if min(image.shape[:2]) < 200:
        raise StudioError(f"{path.name} is too small ({image.shape[1]}x{image.shape[0]}). Use a photo at least 600 pixels wide.")
    return image


def depth_of(image, cache):
    """Nearness from 0 (far) to 1 (near), at a reduced size. None when the model is missing."""
    global _session
    if not DEPTH_MODEL.is_file():
        return None
    file = cache / f"depth-{fingerprint(int(image.sum()), list(image.shape))}.npy"
    if file.is_file():
        return np.load(file)
    if _session is None:
        import onnxruntime
        onnxruntime.disable_telemetry_events()
        _session = onnxruntime.InferenceSession(str(DEPTH_MODEL), providers=["CPUExecutionProvider"])
    height, width = image.shape[:2]
    scale = 518 / min(height, width) if max(height, width) / min(height, width) < 1.8 else 700 / max(height, width)
    size = (max(14, round(width * scale / 14) * 14), max(14, round(height * scale / 14) * 14))
    small = cv2.cvtColor(cv2.resize(image, size, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    small = (small - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)
    result = _session.run(None, {_session.get_inputs()[0].name: small.transpose(2, 0, 1)[None].astype(np.float32)})[0]
    near = np.squeeze(result).astype(np.float32)
    low, high = np.percentile(near, (2, 98))
    near = np.clip((near - low) / max(high - low, 1e-6), 0, 1)
    # Let near objects own their edges, then soften: this hides the stretch behind them.
    near = cv2.dilate(near, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    near = cv2.GaussianBlur(near, (0, 0), 5)
    np.save(file, near)
    return near


def interest(image, near):
    """The point the eye goes to: near, detailed and contrasting areas, as x and y from 0 to 1."""
    small = cv2.resize(image, (96, 96), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype(np.float32)
    contrast = np.linalg.norm(lab - cv2.GaussianBlur(lab, (0, 0), 18), axis=2)
    weight = contrast / max(contrast.max(), 1e-6)
    if near is not None:
        weight = weight * (0.25 + cv2.resize(near, (96, 96)))
    yy, xx = np.mgrid[0:96, 0:96] / 95
    weight = weight ** 2 * np.exp(-((xx - 0.5) ** 2 + (yy - 0.5) ** 2) * 2.2)
    total = max(weight.sum(), 1e-6)
    return float((weight * xx).sum() / total), float((weight * yy).sum() / total)


def cover(image, size, focus=(0.5, 0.5), scale=1.0):
    """Crop and resize to fill `size`, keeping the focus point inside."""
    width, height = size
    h, w = image.shape[:2]
    factor = max(width / w, height / h) * scale
    cut_w, cut_h = width / factor, height / factor
    x = np.clip(focus[0] * w - cut_w / 2, 0, w - cut_w)
    y = np.clip(focus[1] * h - cut_h / 2, 0, h - cut_h)
    matrix = np.float32([[factor, 0, -x * factor], [0, factor, -y * factor]])
    method = cv2.INTER_AREA if factor < 0.75 else cv2.INTER_CUBIC
    if factor < 0.75:
        x0, y0, x1, y1 = int(x), int(y), int(np.ceil(x + cut_w)), int(np.ceil(y + cut_h))
        return cv2.resize(image[y0:y1, x0:x1], size, interpolation=method)
    return cv2.warpAffine(image, matrix, size, flags=method, borderMode=cv2.BORDER_REPLICATE)


def ease(t):
    """Starts and stops gently but never stands still: scenes are cut while the camera moves."""
    t = min(max(float(t), 0.0), 1.0)
    return 0.72 * t + 0.28 * (t * t * (3 - 2 * t))


class PhotoShot:
    """One camera move over one photo, drawn frame by frame."""

    def __init__(self, image, near, size, camera, focus, closer=1.0, strength=1.0):
        self.size = size
        margin = 1.07
        big = (int(size[0] * margin), int(size[1] * margin))
        self.image = cover(image, big, focus, closer)
        if near is not None:
            full = cv2.resize(near, (image.shape[1], image.shape[0]), interpolation=cv2.INTER_LINEAR)
            near = cover(full, big, focus, closer)
        self.path = PATHS[camera]
        self.grid = (size[0] // 6, size[1] // 6)
        gw, gh = self.grid
        self.x, self.y = np.meshgrid((np.arange(gw, dtype=np.float32) + 0.5) * 6 - 0.5, (np.arange(gh, dtype=np.float32) + 0.5) * 6 - 0.5)
        self.near = None if near is None else cv2.resize(near, (big[0] // 6, big[1] // 6), interpolation=cv2.INTER_AREA).astype(np.float32)
        self.reach = 0.030 * min(size) * strength
        self.offset = ((big[0] - size[0]) / 2, (big[1] - size[1]) / 2)
        glow = cv2.resize(self.image, (size[0] // 8, size[1] // 8), interpolation=cv2.INTER_AREA).astype(np.float32)
        bright = np.clip((glow.max(axis=2) - 205) / 50, 0, 1)
        share = float(bright.mean())
        # Small bright spots (flames, lamps, reflections) shimmer a little. Bright rooms do not.
        self.glow = cv2.GaussianBlur(glow * bright[..., None], (0, 0), 7) if 0.0004 < share < 0.05 else None

    def frame(self, t, seconds):
        a, b = self.path
        k = ease(t)
        sx, sy, zoom = (a[i] + (b[i] - a[i]) * k for i in range(3))
        width, height = self.size
        cx, cy = width / 2, height / 2
        dx, dy = (self.x - cx) / zoom, (self.y - cy) / zoom
        if self.near is None:
            map_x, map_y = cx + dx + sx * self.reach * 0.5, cy + dy + sy * self.reach * 0.5
        else:
            map_x, map_y = cx + dx, cy + dy
            depth_zoom = (zoom - 1) * 0.55
            for _ in range(3):  # find the source point whose own depth brings it here
                d = cv2.remap(self.near, (map_x + self.offset[0]) / 6, (map_y + self.offset[1]) / 6, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) - 0.45
                map_x = cx + dx * (1 - depth_zoom * d) + sx * self.reach * d
                map_y = cy + dy * (1 - depth_zoom * d) + sy * self.reach * d
        # Sample positions are exact at block centres; the resize below keeps them there.
        full_x = cv2.resize(map_x + self.offset[0], self.size, interpolation=cv2.INTER_LINEAR)
        full_y = cv2.resize(map_y + self.offset[1], self.size, interpolation=cv2.INTER_LINEAR)
        picture = cv2.remap(self.image, full_x, full_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if self.glow is not None:
            beat = 0.5 * np.sin(seconds * 9.1) + 0.3 * np.sin(seconds * 15.7 + 1) + 0.2 * np.sin(seconds * 23.9 + 2)
            layer = cv2.resize(self.glow * (0.20 + 0.13 * beat), self.size, interpolation=cv2.INTER_LINEAR)
            picture = cv2.add(picture, np.clip(layer, 0, 255).astype(np.uint8))
        return picture
