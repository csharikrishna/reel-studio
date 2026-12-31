"""Pure numpy/phoneme alignment, pause detection, and line-splitting helpers for speech audio."""
import re
import unicodedata

import numpy as np

from .common import RATE

_tokens = None


def _default_phonemes(text, language):
    """Fallback phonemizer when no shared Kokoro tokenizer is supplied."""
    global _tokens
    if _tokens is None:
        from kokoro_onnx.tokenizer import Tokenizer
        _tokens = Tokenizer()
    return re.sub(r"\([a-z-]{2,7}\)", "", _tokens.phonemize(text, language)).strip()


def _envelope(audio, rate):
    step = rate // 100
    count = max(1, len(audio) // step)
    return np.sqrt(np.mean(np.pad(audio, (0, step))[:count * step].reshape(count, step) ** 2, axis=1))


def _trim(audio, rate):
    level = _envelope(audio, rate)
    loud = np.flatnonzero(level > 0.02 * max(level.max(), 1e-6))
    if not len(loud):
        return audio
    step = rate // 100
    return audio[max(0, (loud[0] - 3) * step):(loud[-1] + 6) * step]


def _pauses(level, shortest):
    """Quiet stretches inside a recording as (start, end) in hundredths of a second."""
    silent = level < 0.045 * np.percentile(level, 95)
    result, start = [], None
    for index, value in enumerate(np.append(silent, False)):
        if value and start is None:
            start = index
        elif not value and start is not None:
            if index - start >= shortest and start > 5 and index < len(level) - 5:
                result.append((start, index))
            start = None
    return result


def sounds(text):
    """About how long a text takes to say, counted in letters that are heard."""
    total = 0.0
    for ch in unicodedata.normalize("NFC", text):
        kind = unicodedata.category(ch)
        if kind == "Nd":
            total += 4
        elif kind[0] == "L":
            total += 1.0 if ord(ch) < 0x0900 else 1.6
        elif kind[0] == "M":
            total += 0.5 if ch not in "\u094d\u0c4d\u0bcd" else -0.4  # a joined consonant is shorter
        elif ch in ".,?!;:।":
            total += 0.6
    return max(total, 1.0)


def split(audio, lines):
    """Cut one recording into its lines. Returns None when the cuts would be a guess.

    Every pause is a possible cut. The best set has long pauses near the places where the
    amount of text says a line, or a sentence inside a line, should end."""
    if len(lines) == 1:
        return [_trim(audio, RATE)]
    level = _envelope(audio, RATE)
    pauses = _pauses(level, 14)
    need = len(lines) - 1
    if len(pauses) < need:
        return None
    speech = np.ones(len(level) + 1)
    for a, b in pauses:
        speech[a:b] = 0
    spoken = np.concatenate([[0], np.cumsum(speech[:len(level)])])
    ranked = sorted((b - a for a, b in pauses), reverse=True)
    clear = len(ranked) > need and ranked[need - 1] > 1.35 * ranked[need]  # the pauses between lines stand out
    if clear:
        pauses = [p for p in pauses if p[1] - p[0] >= ranked[need - 1]]
    pieces = [[t for t in re.split(r"(?<=[.?!।])\s+", line) if re.search(r"\w", t)] or [line] for line in lines]
    if clear or len(pauses) < sum(map(len, pieces)) - 1:
        pieces = [[line] for line in lines]
    units = [t for group in pieces for t in group]
    line_ends = set(np.cumsum([len(group) for group in pieces]) - 1)
    weight = [sounds(t) + 4 for t in units]  # every sentence, however short, takes a moment to start and end
    wanted = np.cumsum(weight) / sum(weight) * spoken[-1]
    scale = 0.30 * spoken[-1] / len(lines)
    longest = max(b - a for a, b in pauses)
    cost = [[((spoken[a] - want) / scale) ** 2 - (2.2 if n in line_ends else 1.1) * (b - a) / longest for a, b in pauses] for n, want in enumerate(wanted[:-1])]
    best, back = cost[0], []
    for row in cost[1:]:
        now, link, lowest, where = [], [], np.inf, -1
        for column, value in enumerate(row):
            now.append(lowest + value)
            link.append(where)
            if best[column] < lowest:
                lowest, where = best[column], column
        best = now
        back.append(link)
    column = int(np.argmin(best))
    if not np.isfinite(best[column]):
        return None
    chosen = [column]
    for link in reversed(back):
        column = link[column]
        chosen.append(column)
    chosen = [pauses[c] for n, c in enumerate(reversed(chosen)) if n in line_ends]
    step = RATE // 100
    edges = [0] + [(a + b) // 2 * step for a, b in chosen] + [len(audio)]
    parts = [_trim(audio[a:b], RATE) for a, b in zip(edges, edges[1:])]
    speed = [len(part) / RATE / (sounds(line) + 4) for part, line in zip(parts, lines)]
    middle = float(np.median(speed))
    return parts if all(0.55 < s / middle < 1.7 for s in speed) else None


def _ends(word, last=False):
    return last or bool(re.search(r"[,;:.?!।…]$", word))


def _length(sounds_, ends):
    """How long a word takes, from its sounds. Fitted to 480 words of three voices and checked on other lines:
    stressed and long vowels take longer, and every speaker slows down before a pause."""
    vowels = len(re.findall("[aeiouæɑɒɔəɛɜɪʊʌɐᵻɚɝ]", sounds_))
    others = len(re.sub(r"[^\w]|[aeiouæɑɒɔəɛɜɪʊʌɐᵻɚɝːˈˌ]", "", sounds_))
    return max(1.05 * vowels + others + 0.3 * sounds_.count("ː") + 0.8 * sounds_.count("ˈ") + 0.8 * ends, 0.6)


def _spread(sentence, audio, rate, language, phonemize=None):
    """Place each word in time by the sounds the offline voice makes for it."""
    phon = phonemize or _default_phonemes
    words, weights = sentence.split(), []
    for n, word in enumerate(words):
        ends = _ends(word, n == len(words) - 1)
        try:
            weights.append(_length(phon(word, language), ends))
        except Exception:  # an odd symbol: its length is a fair estimate
            weights.append(len(word) + 0.8 * ends)
    return _place(words, weights, audio, rate)


def _place(words, weights, audio, rate):
    """Share the time between words by weight, then snap to the real pauses."""
    level = _envelope(audio, rate)
    pauses = [(a / 100, b / 100) for a, b in _pauses(level, 12)]
    total = len(audio) / rate
    quiet = sum(b - a for a, b in pauses)
    breaks = [i for i, word in enumerate(words[:-1]) if re.search(r"[,;:.?!।–—-]$", word)]
    anchors = [(0, 0.0, 0.0)]
    share = np.cumsum([0] + weights) / sum(weights)

    def expected(part):  # the moment when this share of the speech, without its pauses, has been said
        moment = part * (total - quiet)
        for a, b in pauses:
            if moment < a - 1e-6:
                break
            moment += b - a
        return moment

    for index in breaks:
        guess = expected(share[index + 1])
        near = [p for p in pauses if abs((p[0] + p[1]) / 2 - guess) < 0.7 and p[0] > anchors[-1][2]]
        if near:
            best = min(near, key=lambda p: abs((p[0] + p[1]) / 2 - guess))
            anchors.append((index + 1, best[0], best[1]))
    anchors.append((len(words), total, total))
    result = []
    for (first, _, begin), (last, finish, _) in zip(anchors, anchors[1:]):
        edges = begin + np.cumsum([0] + weights[first:last]) / sum(weights[first:last]) * (finish - begin)
        result += [(words[first + i], float(edges[i]), float(edges[i + 1])) for i in range(last - first)]
    return result


def time_words(text, audio, phonemize=None):
    """Word times for speech that came without them."""
    words = text.split()
    if words and not re.search(r"[\u0900-\u0dff]", text):  # English: count what is really pronounced
        return _spread(text, audio, RATE, "en-us", phonemize=phonemize)
    return _place(words, [sounds(w) + 0.8 + 0.8 * _ends(w, n == len(words) - 1) for n, w in enumerate(words)], audio, RATE)


def _plain(text):
    return "".join(c for c in unicodedata.normalize("NFC", text).lower() if unicodedata.category(c)[0] in "LMN")


def match_words(text, marks, total):
    """Give the words as written the times of the words as spoken."""
    words = text.split()
    spoken = [(_plain(t), a, b) for t, a, b in marks if _plain(t)]
    if not spoken:
        edges = np.linspace(0, total, len(words) + 1)
        return [(w, float(edges[i]), float(edges[i + 1])) for i, w in enumerate(words)]
    # Walk both texts by their share of characters: this survives numbers and joined words.
    lengths = np.cumsum([0] + [max(len(t), 1) for t, _, _ in spoken]) / sum(max(len(t), 1) for t, _, _ in spoken)
    plain = [max(len(_plain(w)), 0) for w in words]
    share = np.cumsum([0] + plain) / max(sum(plain), 1)
    exact = len(spoken) == sum(1 for p in plain if p)
    result, index = [], 0
    for position, word in enumerate(words):
        if not plain[position]:
            time = result[-1][2] if result else spoken[0][1]
            result.append((word, time, time))
        elif exact:
            result.append((word, spoken[index][1], spoken[index][2]))
            index += 1
        else:
            result.append((word, _at(share[position], lengths, spoken), _at(share[position + 1], lengths, spoken, True)))
    return result


def _at(share, lengths, spoken, ending=False):
    index = int(np.clip(np.searchsorted(lengths, share, side="left" if ending else "right") - 1, 0, len(spoken) - 1))
    inside = (share - lengths[index]) / max(lengths[index + 1] - lengths[index], 1e-9)
    return float(spoken[index][1] + np.clip(inside, 0, 1) * (spoken[index][2] - spoken[index][1]))
