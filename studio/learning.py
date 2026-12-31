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


def record(video_id, *, title="", language="en", genre=(), seconds=None, views=None, drop_second=None, retention=None, rating=None, notes="", path=None):
    """Append a single feedback/retention entry atomically. Returns the saved entry."""
    if not video_id or not str(video_id).strip():
        raise ValueError("video_id must not be empty.")
    if rating is not None:
        rating = max(1, min(5, int(rating)))
    if retention is not None:
        retention = max(0.0, min(1.0, float(retention)))
    if views is not None:
        views = max(0, int(views))
    if drop_second is not None:
        drop_second = max(0.0, round(float(drop_second), 2))
    entry = {
        "video_id": str(video_id).strip()[:120],
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "title": str(title or "")[:120],
        "language": str(language or "en")[:8],
        "genre": [str(g)[:32] for g in (genre or ()) if str(g).strip()][:4],
        "seconds": round(float(seconds), 2) if seconds is not None else None,
        "views": views,
        "drop_second": drop_second,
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


def brief(path=None):
    """Short plain-English summary of learning.json for the writer, or '' when absent/empty."""
    entries = load(path)["entries"]
    if not entries:
        return ""
    stats = summary(path)
    parts = [f"PAST RESULTS ({stats['count']} videos)"]
    if stats["avg_rating"] is not None:
        parts.append(f"Average rating: {stats['avg_rating']}/5.")
    if stats["avg_retention"] is not None:
        parts.append(f"Average retention: {round(stats['avg_retention'] * 100)}%.")
    recent = entries[-5:]
    lines = []
    for e in recent:
        bits = [str(e.get("title") or e.get("video_id") or "video")]
        if e.get("genre"):
            bits.append("/".join(e["genre"]))
        if e.get("views") is not None:
            bits.append(f"{e['views']} views")
        if e.get("rating") is not None:
            bits.append(f"rating {e['rating']}/5")
        if e.get("drop_second") is not None:
            bits.append(f"people left at {e['drop_second']}s")
        if e.get("notes"):
            bits.append(f"note: {e['notes']}")
        lines.append("- " + ", ".join(bits))
    return "\n".join([" ".join(parts), *lines])
