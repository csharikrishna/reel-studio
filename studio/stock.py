"""Optional stock footage from Pexels, for scenes without a photo. Needs a free Pexels key."""
import json
import urllib.error
import urllib.parse
import urllib.request

from .common import StudioError, fingerprint, web

ADDRESS = "https://api.pexels.com/videos/search"


def find(words, key, size, cache):
    """Download one fitting clip and return (file, credit), or None when nothing fits."""
    portrait = size[1] >= size[0]
    file = cache / f"stock-{fingerprint(words, portrait)}.mp4"
    credit_file = file.with_suffix(".txt")
    if file.is_file() and credit_file.is_file():
        return file, credit_file.read_text(encoding="utf-8")
    query = urllib.parse.urlencode({"query": words, "per_page": 15, "orientation": "portrait" if portrait else "landscape"})
    try:
        with _open(f"{ADDRESS}?{query}", {"Authorization": key}, 30) as reply:
            videos = json.load(reply).get("videos", [])
        for video in videos:
            if video.get("duration", 0) < 4:
                continue
            files = [f for f in video.get("video_files", []) if f.get("file_type") == "video/mp4" and min(f.get("width") or 0, f.get("height") or 0) >= 700]
            if files:
                best = min(files, key=lambda f: abs(min(f["width"], f["height"]) - 1080))
                with _open(best["link"], {}, 180) as reply:
                    data = reply.read()
                file.write_bytes(data)
                credit = f"{(video.get('user') or {}).get('name', 'Unknown')} on Pexels, {video.get('url', '')}"
                credit_file.write_text(credit, encoding="utf-8")
                return file, credit
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise StudioError("Pexels did not accept the key. Check it in Settings.") from exc
        raise StudioError(f"Pexels answered with an error ({exc.code}).") from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise StudioError(f"Pexels could not be reached ({exc}).") from exc
    return None


def _open(url, headers, timeout):
    return web(urllib.request.Request(url, headers={"User-Agent": "ReelStudio/2.2", **headers}), timeout)
