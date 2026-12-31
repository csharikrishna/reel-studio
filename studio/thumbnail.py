"""Strongest-frame thumbnail selection and optional clean title rendering.

Selects an actual rendered frame from the finished video (never fabricating
events, characters, or objects absent from the video), avoids blank/dim/fade
frames and awkwardly cropped faces, preserves aspect ratio, and optionally
renders crisp readable title typography using the repository's fonts.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from . import text as text_render
from .common import StudioError

_JPEG_QUALITY = 92
_MAX_TITLE_CHARS = 56


@lru_cache(maxsize=1)
def _face_cascade() -> cv2.CascadeClassifier | None:
    try:
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        cascade = cv2.CascadeClassifier(cascade_path)
        return None if cascade.empty() else cascade
    except Exception:
        return None


def _detect_faces(frame_bgr: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Detect frontal faces in a BGR frame (returns list of x, y, w, h in frame coords)."""
    cascade = _face_cascade()
    if cascade is None:
        return []
    h, w = frame_bgr.shape[:2]
    scale = min(1.0, 480.0 / max(w, h, 1))
    small = cv2.resize(frame_bgr, (max(int(w * scale), 1), max(int(h * scale), 1)), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    faces = cascade.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=4, minSize=(24, 24))
    if len(faces) == 0:
        return []
    inv = 1.0 / scale
    return [(int(x * inv), int(y * inv), int(fw * inv), int(fh * inv)) for (x, y, fw, fh) in faces]


def _skin_or_subject_presence(hsv: np.ndarray) -> float:
    """Rough ratio of warm/skin-like foreground pixels (helpful for stylized 3D characters)."""
    h, w = hsv.shape[:2]
    # Cover central-to-upper area where subjects normally stand/sit.
    roi = hsv[int(h * 0.12):int(h * 0.85), int(w * 0.08):int(w * 0.92)]
    if roi.size == 0:
        return 0.0
    # Broad warm skin tones in OpenCV HSV (0-28 hue, modest-to-high saturation & value).
    mask = (
        (roi[:, :, 0] <= 28)
        & (roi[:, :, 1] >= 45) & (roi[:, :, 1] <= 210)
        & (roi[:, :, 2] >= 55) & (roi[:, :, 2] <= 245)
    )
    return float(np.mean(mask))


def _edge_density(gray: np.ndarray) -> float:
    edges = cv2.Canny(gray, 60, 150)
    return float(np.mean(edges > 0))


def _scene_bonus(scene: dict | None) -> float:
    """Small grounded preference for character/action beats when timeline/plan is known."""
    if not isinstance(scene, dict):
        return 0.0
    if scene.get("end"):
        return -100.0
    bonus = 0.0
    stage = scene.get("stage") if isinstance(scene.get("stage"), dict) else None
    if stage:
        people = stage.get("people") or []
        if people:
            bonus += 10.0
            if len(people) >= 2:
                bonus += 4.0
        if any(isinstance(p, dict) and p.get("holds") for p in people):
            bonus += 6.0
        if stage.get("things"):
            bonus += 3.0
        shot = str(stage.get("shot") or "").lower()
        if shot in ("medium", "close"):
            bonus += 6.0
        elif shot == "full":
            bonus += 3.0
    elif scene.get("cast"):
        bonus += 8.0
    if scene.get("strong"):
        bonus += 2.0
    if scene.get("title"):
        # First scene has a baked-in hero title; strongly prefer clean story beats.
        bonus -= 22.0
    return bonus


def score_frame(
    frame_bgr: np.ndarray,
    scene: dict | None = None,
    position_frac: float = 0.5,
    total_duration: float | None = None,
) -> dict[str, Any]:
    """Score a candidate video frame for thumbnail quality.

    Higher ``score`` indicates a clearer, sharper, better-exposed frame with
    visible subject presence and no fade/blank/crop defects.
    """
    if frame_bgr is None or frame_bgr.size == 0:
        return {"score": -999.0, "reason": "empty", "faces": [], "brightness": 0.0, "contrast": 0.0, "sharpness": 0.0}

    h, w = frame_bgr.shape[:2]
    # Work on a downscaled copy for fast deterministic scoring.
    scale = min(1.0, 480.0 / max(w, h, 1))
    small = cv2.resize(frame_bgr, (max(int(w * scale), 1), max(int(h * scale), 1)), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)

    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    saturation = float(np.mean(hsv[:, :, 1]))
    edges = _edge_density(gray)
    warm_ratio = _skin_or_subject_presence(hsv)

    # Detect blank/dim/blown-out frames.
    penalty = 0.0
    if brightness < 22 or contrast < 12:
        penalty += 120.0  # effectively blank / faded to black
    elif brightness < 55:
        penalty += (55.0 - brightness) * 1.4
    elif brightness > 225:
        penalty += (brightness - 225.0) * 1.8

    # Penalize pure fade-in / fade-out windows.
    if total_duration and total_duration > 4.0:
        sec_pos = position_frac * total_duration
        if sec_pos < 0.7:
            penalty += 25.0
        elif total_duration - sec_pos < 1.3:
            penalty += 35.0
    elif position_frac < 0.04 or position_frac > 0.94:
        penalty += 20.0

    # Mild preference for healthy exposure & color richness.
    exposure_score = max(0.0, 22.0 - abs(brightness - 118.0) * 0.22)
    contrast_score = min(contrast, 80.0) * 0.35
    sharp_score = min(sharpness, 900.0) * 0.032
    color_score = min(saturation, 160.0) * 0.12
    edge_score = min(edges, 0.25) * 80.0

    # Central framing detail vs outer border (prefers subjects inside safe area).
    ch0, ch1 = int(gray.shape[0] * 0.16), int(gray.shape[0] * 0.80)
    cw0, cw1 = int(gray.shape[1] * 0.12), int(gray.shape[1] * 0.88)
    center_var = float(np.std(gray[ch0:ch1, cw0:cw1])) if ch1 > ch0 and cw1 > cw0 else contrast
    center_score = min(center_var / max(contrast, 1.0), 1.5) * 8.0

    # Face detection with edge-crop penalty.
    faces = _detect_faces(frame_bgr)
    face_score = 0.0
    for (fx, fy, fw, fh) in faces:
        area_frac = (fw * fh) / float(w * h)
        if area_frac < 0.008:
            continue
        face_score += min(area_frac * 240.0, 22.0)
        # Penalize faces touching/cropped at image borders.
        margin_x = int(w * 0.03)
        margin_y = int(h * 0.03)
        if fx <= margin_x or fy <= margin_y or fx + fw >= w - margin_x or fy + fh >= h - margin_y:
            penalty += 28.0
    face_score = min(face_score, 32.0)

    # Warm subject presence (helps when stylized characters aren't caught by Haar).
    subject_score = min(warm_ratio, 0.35) * 35.0

    scene_pts = _scene_bonus(scene)
    total = exposure_score + contrast_score + sharp_score + color_score + edge_score + center_score + face_score + subject_score + scene_pts - penalty

    # Determine upper vs lower band busyness so title overlay avoids covering the subject.
    upper_busy = float(np.std(gray[: int(gray.shape[0] * 0.28), :]))
    lower_busy = float(np.std(gray[int(gray.shape[0] * 0.70):, :]))

    return {
        "score": round(total, 2),
        "brightness": round(brightness, 1),
        "contrast": round(contrast, 1),
        "sharpness": round(sharpness, 1),
        "faces": faces,
        "upper_busy": round(upper_busy, 1),
        "lower_busy": round(lower_busy, 1),
        "scene_bonus": round(scene_pts, 1),
        "penalty": round(penalty, 1),
    }


def _candidate_timestamps(duration: float, timeline: list[dict] | None, plan: dict | None, samples: int) -> list[tuple[float, dict | None]]:
    """Build (timestamp_sec, scene_dict) pairs to inspect from the video."""
    if duration <= 0:
        return [(0.0, None)]

    candidates: list[tuple[float, dict | None]] = []
    if timeline:
        for entry in timeline:
            if not isinstance(entry, dict) or entry.get("end"):
                continue
            start = float(entry.get("start") or 0.0)
            length = float(entry.get("length") or 0.0)
            if length <= 0.4:
                continue
            # Sample inside the clear body of each scene (after transition, before cut).
            candidates.append((min(max(start + length * 0.38, 0.1), max(duration - 0.15, 0.0)), entry))
            if length >= 2.2:
                candidates.append((min(max(start + length * 0.68, 0.1), max(duration - 0.15, 0.0)), entry))
    else:
        scenes = (plan or {}).get("scenes") if isinstance(plan, dict) else None
        lo = min(0.8, duration * 0.06)
        hi = max(lo + 0.1, duration - min(1.4, duration * 0.10))
        count = max(samples, 6)
        times = np.linspace(lo, hi, count)
        for t in times:
            scene = None
            if isinstance(scenes, list) and scenes:
                idx = min(int((float(t) / max(duration, 0.01)) * len(scenes)), len(scenes) - 1)
                scene = scenes[idx] if isinstance(scenes[idx], dict) else None
            candidates.append((float(t), scene))

    if not candidates:
        candidates.append((duration * 0.45, None))
    return candidates


def _clean_source_candidates(timeline: list[dict] | None) -> list[tuple[Path, dict]]:
    """Collect caption-free source images (3D base.png / media) from timeline entries."""
    out: list[tuple[Path, dict]] = []
    if not timeline:
        return out
    for entry in timeline:
        if not isinstance(entry, dict) or entry.get("end"):
            continue
        stage_folder = entry.get("stage_folder")
        if stage_folder:
            base = Path(stage_folder) / "base.png"
            if base.is_file():
                out.append((base, entry))
                continue
        media = entry.get("media")
        if media:
            p = Path(media)
            if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                out.append((p, entry))
    return out


def _fit_cover_preserving_aspect(img_bgr: np.ndarray, target_w: int, target_h: int) -> np.ndarray:
    """Resize/crop ``img_bgr`` to ``(target_w, target_h)`` WITHOUT stretching.

    Centers the crop around detected faces when present, otherwise around center-upper
    composition (preserving heads/eyes)."""
    h, w = img_bgr.shape[:2]
    if target_w <= 0 or target_h <= 0 or (w == target_w and h == target_h):
        return img_bgr
    src_aspect = w / float(max(h, 1))
    dst_aspect = target_w / float(max(target_h, 1))
    if abs(src_aspect - dst_aspect) <= 0.01:
        interp = cv2.INTER_AREA if target_w < w else cv2.INTER_CUBIC
        return cv2.resize(img_bgr, (target_w, target_h), interpolation=interp)
    # Compute crop box matching dst_aspect inside the source image.
    if src_aspect > dst_aspect:
        crop_h = h
        crop_w = max(1, int(round(h * dst_aspect)))
    else:
        crop_w = w
        crop_h = max(1, int(round(w / dst_aspect)))
    faces = _detect_faces(img_bgr)
    if faces:
        cx = sum(fx + fw * 0.5 for fx, _, fw, _ in faces) / len(faces)
        cy = sum(fy + fh * 0.5 for _, fy, _, fh in faces) / len(faces)
    else:
        cx = w * 0.5
        cy = h * 0.44
    x0 = int(np.clip(round(cx - crop_w * 0.5), 0, max(w - crop_w, 0)))
    y0 = int(np.clip(round(cy - crop_h * 0.5), 0, max(h - crop_h, 0)))
    cropped = img_bgr[y0:y0 + crop_h, x0:x0 + crop_w]
    interp = cv2.INTER_AREA if target_w < crop_w else cv2.INTER_CUBIC
    return cv2.resize(cropped, (target_w, target_h), interpolation=interp)


def select_best_frame(
    video_path: str | Path,
    plan: dict | None = None,
    timeline: list[dict] | None = None,
    samples: int = 16,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Return the strongest frame, preferring caption-free scene renders when available."""
    path = Path(video_path)
    if not path.is_file():
        raise StudioError(f"Video file not found for thumbnail: {path}")

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise StudioError(f"Could not open video for thumbnail: {path}")

    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0
        duration = frame_count / fps if fps > 0 and frame_count > 0 else 0.0
        vid_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        vid_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

        best_frame: np.ndarray | None = None
        best_info: dict[str, Any] = {"score": -9999.0}

        # Prefer caption-free rendered base frames (no burned-in subtitles or baked hero titles).
        clean_sources = _clean_source_candidates(timeline)
        if clean_sources:
            total_clean = max(len(clean_sources), 1)
            for idx, (img_path, scene) in enumerate(clean_sources):
                raw = cv2.imread(str(img_path))
                if raw is None or raw.size == 0:
                    continue
                if vid_w > 0 and vid_h > 0 and (raw.shape[1] != vid_w or raw.shape[0] != vid_h):
                    frame = _fit_cover_preserving_aspect(raw, vid_w, vid_h)
                else:
                    frame = raw
                start = float(scene.get("start") or 0.0)
                length = float(scene.get("length") or 0.0)
                ts = start + length * 0.5
                frac = ts / duration if duration > 0 else (idx + 0.5) / total_clean
                # Clean source images have no baked hero title, so clear the title penalty while scoring.
                clean_scene = {k: v for k, v in scene.items() if k != "title"}
                info = score_frame(frame, scene=clean_scene, position_frac=frac, total_duration=duration)
                info["timestamp_seconds"] = round(ts, 2)
                info["frame_index"] = -1
                info["source"] = str(img_path)
                info["caption_free"] = True
                if info["score"] > best_info["score"]:
                    best_frame = frame
                    best_info = info
            if best_frame is not None:
                return best_frame, best_info

        for ts, scene in _candidate_timestamps(duration, timeline, plan, samples):
            frame_idx = int(np.clip(round(ts * fps), 0, max(int(frame_count) - 1, 0))) if frame_count > 0 else 0
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            frac = ts / duration if duration > 0 else 0.5
            info = score_frame(frame, scene=scene, position_frac=frac, total_duration=duration)
            info["timestamp_seconds"] = round(ts, 2)
            info["frame_index"] = frame_idx
            info["caption_free"] = False
            if info["score"] > best_info["score"]:
                best_frame = frame
                best_info = info

        if best_frame is None:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, fallback = cap.read()
            if not ok or fallback is None:
                raise StudioError(f"Could not decode any frame from video: {path}")
            best_frame = fallback
            best_info = score_frame(fallback, position_frac=0.0, total_duration=duration)
            best_info["timestamp_seconds"] = 0.0
            best_info["frame_index"] = 0
            best_info["caption_free"] = False

        return best_frame, best_info
    finally:
        cap.release()


def _choose_title_zone(frame_bgr: np.ndarray, info: dict[str, Any] | None = None) -> str:
    """Pick 'top' or 'bottom' to minimize overlap with faces and busy subject regions."""
    h = frame_bgr.shape[0]
    faces = (info or {}).get("faces") or []
    top_hits = sum(1 for (_, fy, _, fh) in faces if fy < h * 0.34)
    bot_hits = sum(1 for (_, fy, _, fh) in faces if fy + fh > h * 0.66)
    if top_hits != bot_hits:
        return "bottom" if top_hits > bot_hits else "top"
    upper_busy = (info or {}).get("upper_busy")
    lower_busy = (info or {}).get("lower_busy")
    if upper_busy is not None and lower_busy is not None:
        return "top" if upper_busy <= lower_busy else "bottom"
    return "bottom"


def _apply_scrim(frame: np.ndarray, zone: str, band_frac: float = 0.34, strength: float = 0.68) -> np.ndarray:
    """Apply a smooth dark gradient scrim on the chosen edge for title legibility."""
    h, w = frame.shape[:2]
    band = max(int(h * band_frac), 1)
    out = frame.astype(np.float32)
    ramp = np.linspace(0.0, 1.0, band, dtype=np.float32) ** 1.35
    if zone == "top":
        alpha = (1.0 - strength * (1.0 - ramp))[:, None, None]
        out[:band] *= alpha
    else:
        alpha = (1.0 - strength * ramp)[:, None, None]
        out[h - band:] *= alpha
    return np.clip(out, 0, 255).astype(np.uint8)


def _accent_color(frame_bgr: np.ndarray, plan: dict | None = None) -> tuple[int, int, int]:
    brand = (plan or {}).get("brand") if isinstance(plan, dict) else None
    hex_col = brand.get("color") if isinstance(brand, dict) else None
    if isinstance(hex_col, str) and len(hex_col) == 7 and hex_col.startswith("#"):
        try:
            return (int(hex_col[5:7], 16), int(hex_col[3:5], 16), int(hex_col[1:3], 16))
        except ValueError:
            pass
    # Warm gold accent bar complements dark scrims reliably.
    return (88, 196, 248)


def render_title_overlay(
    frame_bgr: np.ndarray,
    title: str,
    language: str = "en",
    accent_bgr: tuple[int, int, int] = (88, 196, 248),
    safe_zone: str = "auto",
    info: dict[str, Any] | None = None,
) -> np.ndarray:
    """Render clean, readable title typography with safe margins and visual hierarchy."""
    clean = " ".join(str(title or "").split()).strip()
    if not clean:
        return frame_bgr
    if len(clean) > _MAX_TITLE_CHARS:
        clean = clean[: _MAX_TITLE_CHARS - 3].rstrip() + "..."

    lang = language if language in text_render.FAMILY else "en"
    out = frame_bgr.copy()
    h, w = out.shape[:2]

    zone = safe_zone if safe_zone in ("top", "bottom") else _choose_title_zone(out, info)
    out = _apply_scrim(out, zone, band_frac=0.36 if h >= w else 0.42, strength=0.72)

    safe_x = int(w * 0.08)
    safe_y = int(h * 0.07)
    max_width = max(w - 2 * safe_x, 120)

    target_size = max(44, min(int(w * (0.095 if h >= w else 0.068)), 112))
    face, lines = text_render.fit(clean, lang, "ExtraBold", target_size, max_width, max_lines=2, smallest=36)
    line_height = int(face.size * 1.18)
    block_height = len(lines) * line_height
    bar_height = max(6, int(h * 0.0045))
    bar_gap = max(14, int(face.size * 0.24))

    if zone == "top":
        start_y = safe_y + bar_height + bar_gap
        bar_y = safe_y
    else:
        start_y = h - safe_y - block_height
        bar_y = start_y - bar_gap - bar_height

    # Subtle accent bar anchored with the title block.
    bar_width = min(int(w * 0.14), max_width)
    bar_x = (w - bar_width) // 2
    cv2.rectangle(out, (bar_x, bar_y), (bar_x + bar_width, bar_y + bar_height), accent_bgr, -1)

    for idx, line in enumerate(lines):
        line_w = face.width(line)
        x = (w - line_w) / 2.0
        y = start_y + idx * line_height
        text_render.write(
            out,
            face,
            line,
            x,
            y,
            (255, 255, 255),
            alpha=0.98,
            shade=0.58,
            blur=max(8, int(face.size * 0.14)),
        )

    return out


def build_thumbnail(
    video_path: str | Path,
    folder: str | Path,
    plan: dict | None = None,
    timeline: list[dict] | None = None,
    title: str | None = None,
    filename: str = "thumbnail.jpg",
    draw_title: bool = True,
    also_cover: bool = False,
) -> Path:
    """Select the strongest frame from ``video_path`` and write ``folder/filename``.

    Args:
        video_path: Rendered MP4 video path.
        folder: Output directory (created if missing).
        plan: Optional plan dictionary (used for language, title, brand accent, scene context).
        timeline: Optional timeline list (used to sample peak story moments and skip end cards).
        title: Optional title text override. Pass ``""`` to suppress overlay.
            When ``None``, falls back to ``plan["title"]``.
        filename: Output filename inside ``folder`` (default: ``"thumbnail.jpg"``).
        draw_title: Whether to render clean title typography on the thumbnail.
        also_cover: If True, also writes ``folder/cover.jpg`` with the same image.

    Returns:
        Path to the written thumbnail JPEG.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    frame, info = select_best_frame(video_path, plan=plan, timeline=timeline)

    language = str((plan or {}).get("language") or "en").lower()
    chosen_title = ""
    if draw_title:
        if title is not None:
            chosen_title = title.strip()
        elif isinstance(plan, dict) and plan.get("title"):
            chosen_title = str(plan["title"]).strip()

    if chosen_title:
        # Skip overlay only if the frame came from the video with a baked-in opening title.
        is_hero_frame = bool(
            not info.get("caption_free")
            and info.get("timestamp_seconds", 99.0) < 4.5
            and isinstance(plan, dict)
            and (plan.get("scenes") or [{}])[0].get("title")
        )
        if not is_hero_frame:
            frame = render_title_overlay(
                frame,
                chosen_title,
                language=language,
                accent_bgr=_accent_color(frame, plan),
                safe_zone="auto",
                info=info,
            )

    out_path = folder / filename
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, _JPEG_QUALITY])
    if not ok:
        raise StudioError("Failed to encode thumbnail JPEG.")
    out_path.write_bytes(buf.tobytes())

    if also_cover and filename != "cover.jpg":
        (folder / "cover.jpg").write_bytes(buf.tobytes())

    return out_path
