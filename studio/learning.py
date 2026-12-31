"""Optional, inspectable learning.json helper for retention metrics and human ratings.

All operations are safe no-ops when the file is absent and never touch or corrupt video plans."""
import json
import os
import time
from pathlib import Path

from .common import ROOT

DEFAULT_PATH = ROOT / "learning.json"
EMPTY = {"version": 1, "entries": []}


def _target(path):
    return Path(path) if path is not None else DEFAULT_PATH


def load(path=None):
    """Read learning.json, or return an empty structure when absent or unreadable."""
    file = _target(path)
    if not file.is_file():
        return {"version": 1, "entries": []}
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"version": 1, "entries": []}
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        return {"version": 1, "entries": []}
    return {"version": int(data.get("version") or 1), "entries": list(data["entries"])}


def record(video_id, *, title="", language="en", genre=(), seconds=None, retention=None, rating=None, notes="", path=None):
    """Append a single feedback/retention entry atomically. Returns the saved entry."""
    if not video_id or not str(video_id).strip():
        raise ValueError("video_id must not be empty.")
    if rating is not None:
        rating = max(1, min(5, int(rating)))
    if retention is not None:
        retention = max(0.0, min(1.0, float(retention)))
    entry = {
        "video_id": str(video_id).strip()[:120],
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "title": str(title or "")[:120],
        "language": str(language or "en")[:8],
        "genre": [str(g)[:32] for g in (genre or ()) if str(g).strip()][:4],
        "seconds": round(float(seconds), 2) if seconds is not None else None,
        "retention": round(retention, 4) if retention is not None else None,
        "rating": rating,
        "notes": str(notes or "").strip()[:500],
    }
    data = load(path)
    data["entries"].append(entry)
    file = _target(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_suffix(file.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, file)
    return entry


def summary(path=None):
    """Aggregate stats for recorded videos; returns zeros cleanly when learning.json is absent."""
    entries = load(path)["entries"]
    if not entries:
        return {"count": 0, "avg_retention": None, "avg_rating": None, "by_genre": {}}
    retentions = [float(e["retention"]) for e in entries if isinstance(e.get("retention"), (int, float))]
    ratings = [float(e["rating"]) for e in entries if isinstance(e.get("rating"), (int, float))]
    by_genre = {}
    for entry in entries:
        for g in entry.get("genre") or ():
            bucket = by_genre.setdefault(str(g), {"count": 0, "ratings": [], "retentions": []})
            bucket["count"] += 1
            if isinstance(entry.get("rating"), (int, float)):
                bucket["ratings"].append(float(entry["rating"]))
            if isinstance(entry.get("retention"), (int, float)):
                bucket["retentions"].append(float(entry["retention"]))
    genre_stats = {
        g: {
            "count": b["count"],
            "avg_rating": round(sum(b["ratings"]) / len(b["ratings"]), 2) if b["ratings"] else None,
            "avg_retention": round(sum(b["retentions"]) / len(b["retentions"]), 4) if b["retentions"] else None,
        }
        for g, b in sorted(by_genre.items())
    }
    return {
        "count": len(entries),
        "avg_retention": round(sum(retentions) / len(retentions), 4) if retentions else None,
        "avg_rating": round(sum(ratings) / len(ratings), 2) if ratings else None,
        "by_genre": genre_stats,
    }
