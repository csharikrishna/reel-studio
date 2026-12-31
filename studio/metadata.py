"""Deterministic publishing metadata builder for finished Reel Studio videos.

Produces a clean, grounded ``story_metadata.json`` package from ``plan``,
optional ``result``, and optional ``timeline``. An optional ``enhancer`` hook
can refine the draft with an LLM, but it is never required and any failure
falls back cleanly to the deterministic output.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Callable

from .common import write_json

logger = logging.getLogger(__name__)

# Generic marketing filler phrases to strip from descriptions/hooks.
_FLUFF_PATTERNS = (
    r"\bare you tired of\b[^.!?]*[.!?]?",
    r"\blook no further\b[^.!?]*[.!?]?",
    r"\bin today['’]s (?:fast[- ]paced )?world\b[, ]*",
    r"\bdon['’]t forget to (?:like|share|subscribe|follow)\b[^.!?]*[.!?]?",
    r"\b(?:like|share|comment|subscribe|follow) for more\b[^.!?]*[.!?]?",
    r"\byou won['’]t believe what happens next\b[.!?]*",
    r"\bwatch till the end\b[.!?]*",
    r"\bmust[- ]watch\b[!.]*",
    r"\bgame[- ]changer\b[!.]*",
    r"\bunlock the secret\b[^.!?]*[.!?]?",
)

# Tags that are unrelated viral stuffing, platform-spam, or "trending" claims.
_BANNED_TAGS = {
    "fyp", "foryou", "foryoupage", "viral", "viralshorts", "viralvideo",
    "trending", "trendingnow", "trendingreels", "trendingshorts", "trend",
    "explore", "explorepage", "reels", "reel", "reelsinstagram", "shorts",
    "youtubeshorts", "tiktok", "instagood", "photooftheday", "follow",
    "followme", "followforfollow", "like", "likeforlike", "likes",
    "sub4sub", "subscribe", "mustwatch", "mindblowing", "omg", "clickbait",
    "boost", "algorithm", "share", "comment", "love", "happy", "best",
}

_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "so", "because", "if", "when",
    "while", "of", "in", "on", "at", "to", "for", "from", "with", "by",
    "into", "out", "up", "down", "off", "over", "under", "about", "after",
    "before", "between", "through", "during", "is", "am", "are", "was",
    "were", "be", "been", "being", "have", "has", "had", "do", "does",
    "did", "will", "would", "could", "should", "may", "might", "must",
    "can", "that", "this", "these", "those", "it", "its", "he", "him",
    "his", "she", "her", "hers", "they", "them", "their", "we", "us",
    "our", "you", "your", "i", "me", "my", "who", "what", "where", "why",
    "how", "all", "each", "every", "some", "any", "no", "not", "only",
    "own", "same", "than", "too", "very", "just", "now", "then", "there",
    "here", "more", "most", "other", "such", "as", "until", "gets", "get",
    "got", "make", "makes", "made", "takes", "take", "took", "gives",
    "give", "gave", "says", "said", "man", "woman", "one", "two", "three",
    "story", "video", "realizes", "finds", "actually", "along",
}

_LANGUAGE_NAMES = {
    "en": "english",
    "te": "telugu",
    "hi": "hindi",
    "ta": "tamil",
}

_MAX_HASHTAGS = 10
_MAX_KEYWORDS = 14


def _clean_text(value: Any) -> str:
    """Collapse whitespace and strip surrounding quotes/spaces."""
    if value is None:
        return ""
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text.strip(" \t\r\n")


def _strip_fluff(text: str) -> str:
    """Remove generic marketing fluff phrases without hurting natural sentences."""
    cleaned = text
    for pattern in _FLUFF_PATTERNS:
        cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+([,.!?])", r"\1", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned


def _sentence_list(text: str) -> list[str]:
    if not text:
        return []
    parts = re.split(r"(?<=[.!?।])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _normalize_tag(raw: Any) -> str:
    """Normalize a hashtag candidate to a lowercase token without leading '#'."""
    text = _clean_text(raw).lstrip("#").lower()
    # Keep Unicode letters and digits only (supports Indic scripts cleanly).
    text = re.sub(r"[^\w\u0900-\u0dff]", "", text)
    text = text.replace("_", "")
    return text


def _is_clean_tag(tag: str) -> bool:
    if not tag or len(tag) < 3 or len(tag) > 32:
        return False
    if tag in _BANNED_TAGS:
        return False
    if "trending" in tag or "viral" in tag or "clickbait" in tag:
        return False
    if tag.isdigit():
        return False
    return True


def _extract_tokens(text: str) -> list[str]:
    words = re.findall(r"[\w\u0900-\u0dff]+", text.lower())
    out: list[str] = []
    for w in words:
        w = w.strip("_")
        if len(w) >= 3 and w not in _STOPWORDS and not w.isdigit():
            out.append(w)
    return out


def _derive_title(plan: dict) -> str:
    title = _clean_text(plan.get("title"))
    if title:
        return title
    for scene in plan.get("scenes") or []:
        if isinstance(scene, dict) and _clean_text(scene.get("title")):
            return _clean_text(scene["title"])
    idea = plan.get("idea") if isinstance(plan.get("idea"), dict) else {}
    idea_text = _clean_text(idea.get("text"))
    if idea_text:
        words = idea_text.split()[:6]
        return " ".join(words).title()
    return "Untitled Story"


def _derive_hook(plan: dict, title: str) -> str:
    post = plan.get("post") if isinstance(plan.get("post"), dict) else {}
    caption = _strip_fluff(_clean_text(post.get("caption")))
    if caption:
        first = _sentence_list(caption)
        if first and len(first[0]) <= 140:
            return first[0]
        if len(caption) <= 140:
            return caption
    scenes = plan.get("scenes") or []
    for scene in scenes:
        if isinstance(scene, dict):
            line = _clean_text(scene.get("say"))
            if line:
                return line if len(line) <= 140 else line[:137].rstrip() + "..."
    retell = _strip_fluff(_clean_text(plan.get("retell")))
    if retell:
        return retell if len(retell) <= 140 else retell[:137].rstrip() + "..."
    return title


def _derive_description(plan: dict, hook: str) -> str:
    idea = plan.get("idea") if isinstance(plan.get("idea"), dict) else {}
    retell = _strip_fluff(_clean_text(plan.get("retell")))
    idea_story = _strip_fluff(_clean_text(idea.get("story")))
    post = plan.get("post") if isinstance(plan.get("post"), dict) else {}
    post_caption = _strip_fluff(_clean_text(post.get("caption")))

    # Prefer the cleanest concrete premise first.
    premise = retell or idea_story
    parts: list[str] = []
    if hook and hook.lower() not in (premise.lower() if premise else ""):
        parts.append(hook)
    if premise:
        parts.append(premise)
    elif post_caption:
        parts.append(post_caption)

    if not parts:
        # Build from first couple of spoken lines.
        lines = [_clean_text(s.get("say")) for s in (plan.get("scenes") or []) if isinstance(s, dict) and _clean_text(s.get("say"))]
        if lines:
            parts.append(" ".join(lines[:2]))

    description = " ".join(parts).strip()
    # Keep short description tight and readable.
    if len(description) > 360:
        sents = _sentence_list(description)
        acc: list[str] = []
        for s in sents:
            if len(" ".join(acc + [s])) <= 360:
                acc.append(s)
            else:
                break
        description = " ".join(acc) if acc else description[:357].rstrip() + "..."
    return description


def _derive_long_description(plan: dict, description: str) -> str:
    idea = plan.get("idea") if isinstance(plan.get("idea"), dict) else {}
    post = plan.get("post") if isinstance(plan.get("post"), dict) else {}
    paragraphs: list[str] = []
    if description:
        paragraphs.append(description)

    # Pull grounded story notes if present (e.g. "Story: ...").
    story_note = ""
    for note in idea.get("notes") or []:
        text = _clean_text(note)
        if text.lower().startswith("story:"):
            candidate = _strip_fluff(text.split(":", 1)[1].strip())
            if candidate and candidate.lower() not in description.lower():
                story_note = candidate
                break
    if story_note:
        # Strip an arbitrary internal working title if it's a short prefix before the first sentence.
        sents = _sentence_list(story_note)
        if len(sents) > 1 and len(sents[0].split()) <= 4:
            story_note = " ".join(sents[1:])
        if story_note and story_note.lower() not in description.lower():
            paragraphs.append(story_note)
    elif post.get("caption"):
        caption = _strip_fluff(_clean_text(post["caption"]))
        if caption and caption.lower() not in description.lower():
            paragraphs.append(caption)

    # Grounded closing line from the last spoken scene if it adds something distinct.
    scenes = [s for s in (plan.get("scenes") or []) if isinstance(s, dict)]
    if scenes:
        last_line = _clean_text(scenes[-1].get("say"))
        if last_line and last_line.lower() not in " ".join(paragraphs).lower():
            paragraphs.append(f'Final line: "{last_line}"')

    return "\n\n".join(p for p in paragraphs if p).strip()


def _derive_hashtags(plan: dict, title: str) -> list[str]:
    tags: list[str] = []
    seen: set[str] = set()

    def add(raw: Any) -> None:
        tag = _normalize_tag(raw)
        if _is_clean_tag(tag) and tag not in seen and len(tags) < _MAX_HASHTAGS:
            seen.add(tag)
            tags.append(tag)

    # 1. Grounded author/director hashtags (filtered for spam).
    post = plan.get("post") if isinstance(plan.get("post"), dict) else {}
    for raw_tag in post.get("hashtags") or []:
        add(raw_tag)

    # 2. Title slug tag if concise and meaningful.
    title_tokens = _extract_tokens(title)
    if 1 <= len(title_tokens) <= 3:
        add("".join(title_tokens))

    # 3. Genres from the story idea.
    idea = plan.get("idea") if isinstance(plan.get("idea"), dict) else {}
    for genre in idea.get("genre") or []:
        add(genre)

    # 4. Story-specific props/places present in the actual scenes.
    for scene in plan.get("scenes") or []:
        stage = scene.get("stage") if isinstance(scene, dict) and isinstance(scene.get("stage"), dict) else None
        if not stage:
            continue
        for thing in stage.get("things") or []:
            if isinstance(thing, dict) and thing.get("what"):
                raw_what = str(thing["what"]).replace("_", " ").split()
                if 1 <= len(raw_what) <= 2:
                    add("".join(raw_what))
        for person in stage.get("people") or []:
            if isinstance(person, dict) and person.get("holds"):
                raw_holds = str(person["holds"]).replace("_", " ").split()
                if 1 <= len(raw_holds) <= 2:
                    add("".join(raw_holds))

    # 5. Language tag when non-English.
    lang = _clean_text(plan.get("language") or "en").lower()
    if lang in _LANGUAGE_NAMES and lang != "en":
        add(_LANGUAGE_NAMES[lang] + "stories")

    return tags[:_MAX_HASHTAGS]


def _derive_keywords(plan: dict, title: str, description: str, hashtags: list[str]) -> list[str]:
    keywords: list[str] = []
    seen: set[str] = set()

    def add(raw: Any) -> None:
        phrase = _clean_text(raw).lower()
        phrase = re.sub(r"[^\w\s\u0900-\u0dff-]", "", phrase).strip()
        if not phrase or len(phrase) < 3 or phrase in _BANNED_TAGS or phrase in seen:
            return
        if "trending" in phrase or "viral" in phrase:
            return
        if len(keywords) < _MAX_KEYWORDS:
            seen.add(phrase)
            keywords.append(phrase)

    idea = plan.get("idea") if isinstance(plan.get("idea"), dict) else {}
    add(title)
    for genre in idea.get("genre") or []:
        add(f"{genre} story")
    for token in _extract_tokens(title):
        add(token)
    for token in _extract_tokens(_clean_text(idea.get("text"))):
        add(token)

    # Places and key objects that actually appear in scenes.
    for scene in plan.get("scenes") or []:
        stage = scene.get("stage") if isinstance(scene, dict) and isinstance(scene.get("stage"), dict) else None
        if not stage:
            continue
        if stage.get("place"):
            add(str(stage["place"]).replace("_", " "))
        for thing in stage.get("things") or []:
            if isinstance(thing, dict) and thing.get("what"):
                add(str(thing["what"]).replace("_", " "))
        for person in stage.get("people") or []:
            if isinstance(person, dict) and person.get("holds"):
                add(str(person["holds"]).replace("_", " "))

    lang = _clean_text(plan.get("language") or "en").lower()
    if lang in _LANGUAGE_NAMES:
        add(f"{_LANGUAGE_NAMES[lang]} short story")

    for token in _extract_tokens(description):
        add(token)
    for tag in hashtags:
        if len(keywords) < _MAX_KEYWORDS and tag not in seen:
            add(tag)

    return keywords[:_MAX_KEYWORDS]


def _derive_duration(plan: dict, result: dict | None, timeline: list[dict] | None) -> float | None:
    if isinstance(result, dict):
        check = result.get("check") if isinstance(result.get("check"), dict) else {}
        seconds = check.get("seconds")
        if isinstance(seconds, (int, float)) and seconds > 0:
            return round(float(seconds), 1)
    if timeline:
        total = 0.0
        found = False
        for entry in timeline:
            if isinstance(entry, dict) and isinstance(entry.get("length"), (int, float)):
                total += float(entry["length"])
                found = True
        if found and total > 0:
            return round(total, 1)
    idea = plan.get("idea") if isinstance(plan.get("idea"), dict) else {}
    target = plan.get("seconds") or idea.get("seconds")
    if isinstance(target, (int, float)) and target > 0:
        return round(float(target), 1)
    return None


def _grounded_terms(plan: dict, deterministic_tags: list[str], deterministic_kw: list[str]) -> set[str]:
    """Build a set of grounded tokens from the actual story plan (supports EN and Indic scripts)."""
    chunks: list[str] = [
        _clean_text(plan.get("title")),
        _clean_text(plan.get("retell")),
        _clean_text(plan.get("language")),
    ]
    idea = plan.get("idea") if isinstance(plan.get("idea"), dict) else {}
    chunks.append(_clean_text(idea.get("text")))
    chunks.append(_clean_text(idea.get("story")))
    for g in idea.get("genre") or []:
        chunks.append(_clean_text(g))
    lang = _clean_text(plan.get("language") or "en").lower()
    if lang in _LANGUAGE_NAMES:
        chunks.append(_LANGUAGE_NAMES[lang])
    for name, info in (plan.get("players") or {}).items() if isinstance(plan.get("players"), dict) else ():
        chunks.append(str(name))
        if isinstance(info, dict) and info.get("type"):
            chunks.append(str(info["type"]))
    post = plan.get("post") if isinstance(plan.get("post"), dict) else {}
    for h in post.get("hashtags") or []:
        chunks.append(_clean_text(h))
    for scene in plan.get("scenes") or []:
        if not isinstance(scene, dict):
            continue
        chunks.append(_clean_text(scene.get("say")))
        st = scene.get("stage") if isinstance(scene.get("stage"), dict) else {}
        if st.get("place"):
            chunks.append(str(st["place"]).replace("_", " "))
        for t in st.get("things") or []:
            if isinstance(t, dict) and t.get("what"):
                chunks.append(str(t["what"]).replace("_", " "))
        for p in st.get("people") or []:
            if isinstance(p, dict) and p.get("holds"):
                chunks.append(str(p["holds"]).replace("_", " "))
    grounded: set[str] = set()
    for ch in chunks:
        for tok in _extract_tokens(ch):
            grounded.add(tok)
            grounded.add(_normalize_tag(tok))
    for t in deterministic_tags:
        grounded.add(_normalize_tag(t))
    for k in deterministic_kw:
        for tok in _extract_tokens(k):
            grounded.add(tok)
    grounded.discard("")
    return grounded


def _is_grounded(phrase: str, grounded: set[str]) -> bool:
    """Strict token-level grounding: every meaningful token in `phrase` must match the story evidence.

    Rejects mixed grounded/ungrounded compound phrases such as 'quantum tea' or 'crypto chai'."""
    tokens = _extract_tokens(phrase)
    if not tokens:
        norm = _normalize_tag(phrase)
        return bool(norm and norm in grounded)
    return all(t in grounded or _normalize_tag(t) in grounded for t in tokens)


def _text_is_grounded(text: str, grounded: set[str]) -> bool:
    """Verify enhanced free-form text (title/hook/description) stays anchored in the story."""
    tokens = _extract_tokens(text)
    if not tokens:
        return False
    hits = sum(1 for t in tokens if t in grounded or _normalize_tag(t) in grounded)
    return hits >= 1 and (hits / len(tokens)) >= 0.25


def build_metadata(
    plan: dict,
    result: dict | None = None,
    timeline: list[dict] | None = None,
    thumbnail_path: str | Path | None = None,
    enhancer: Callable[[dict, dict], dict | None] | None = None,
) -> dict:
    """Build a clean, deterministic publishing metadata dictionary.

    Args:
        plan: Parsed or validated ``plan.json`` dictionary.
        result: Optional render result dictionary (``result.json``).
        timeline: Optional list of timeline scene dicts from ``pipeline``.
        thumbnail_path: Optional path to the generated thumbnail image.
        enhancer: Optional callback ``(draft_metadata, plan) -> dict | None``
            to refine copy using an LLM. Errors are swallowed safely and all
            returned hashtags are re-filtered.

    Returns:
        Dictionary ready to serialize as ``story_metadata.json``.
    """
    plan = plan if isinstance(plan, dict) else {}
    title = _derive_title(plan)
    hook = _derive_hook(plan, title)
    description = _derive_description(plan, hook)
    long_description = _derive_long_description(plan, description)
    hashtags = _derive_hashtags(plan, title)
    keywords = _derive_keywords(plan, title, description, hashtags)
    language = _clean_text(plan.get("language") or "en").lower() or "en"
    duration_seconds = _derive_duration(plan, result, timeline)
    aspect_ratio = _clean_text(plan.get("shape") or "9:16") or "9:16"

    thumb: str | None = None
    if thumbnail_path is not None:
        thumb = str(thumbnail_path)
    elif isinstance(result, dict) and result.get("cover"):
        thumb = str(result["cover"])

    metadata: dict[str, Any] = {
        "title": title,
        "hook": hook,
        "description": description,
        "long_description": long_description,
        "hashtags": hashtags,
        "keywords": keywords,
        "language": language,
        "duration_seconds": duration_seconds,
        "aspect_ratio": aspect_ratio,
        "thumbnail_path": thumb,
    }

    if enhancer is not None:
        grounded = _grounded_terms(plan, metadata["hashtags"], metadata["keywords"])
        try:
            enhanced = enhancer(dict(metadata), plan)
            if isinstance(enhanced, dict):
                for key in ("title", "hook", "description", "long_description"):
                    val = _strip_fluff(_clean_text(enhanced.get(key)))
                    if val and _text_is_grounded(val, grounded):
                        metadata[key] = val
                if isinstance(enhanced.get("hashtags"), list):
                    clean_tags: list[str] = []
                    seen: set[str] = set()
                    for raw in enhanced["hashtags"]:
                        tag = _normalize_tag(raw)
                        if _is_clean_tag(tag) and _is_grounded(tag, grounded) and tag not in seen and len(clean_tags) < _MAX_HASHTAGS:
                            seen.add(tag)
                            clean_tags.append(tag)
                    if clean_tags:
                        metadata["hashtags"] = clean_tags
                if isinstance(enhanced.get("keywords"), list):
                    clean_kw: list[str] = []
                    seen_kw: set[str] = set()
                    for raw in enhanced["keywords"]:
                        kw = re.sub(r"[^\w\s\u0900-\u0dff-]", "", _clean_text(raw).lower()).strip()
                        if not kw or len(kw) < 3 or len(kw) > 40 or kw in _BANNED_TAGS:
                            continue
                        if "trending" in kw or "viral" in kw or "clickbait" in kw:
                            continue
                        if not _is_grounded(kw, grounded):
                            continue
                        if kw not in seen_kw and len(clean_kw) < _MAX_KEYWORDS:
                            seen_kw.add(kw)
                            clean_kw.append(kw)
                    if clean_kw:
                        metadata["keywords"] = clean_kw
        except Exception as exc:
            # Never break publishing metadata generation if optional LLM enhancement fails.
            logger.warning("Metadata enhancer failed; keeping deterministic metadata: %s: %s", type(exc).__name__, exc)

    return metadata


def write_metadata(folder: str | Path, metadata: dict, filename: str = "story_metadata.json") -> Path:
    """Atomically write ``metadata`` as formatted JSON inside ``folder``."""
    target = Path(folder) / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    write_json(target, metadata)
    return target
