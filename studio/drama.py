"""Is this a story, or a list of true sentences? Measures what makes people swipe away.

No program can say that a story is good. But the ways in which short videos fail are few and can be counted: the first
line leaves nothing open, nobody wants anything, nothing leads to the next thing, characters appear once and vanish,
the words speak of a thing that nobody sees, and the end teaches instead of answering. Every finding is written so that
a writer, a person or a language model, can act on it."""
from difflib import SequenceMatcher
import re

from . import stage

LONG = 6                     # with fewer scenes there is no room for a plot, and nothing is measured
GENERAL = re.compile(r"^\W*(everyone|everybody|most people|people|humans|we all|many of us|nobody (knows|tells)|ai (is|can|will)|the truth (is|about)|imagine|think of|here'?s (how|why|what)|this is (how|why|what)|what if|there are|in \d{4}\b)", re.I)
LECTURE = re.compile(r"\b(people|humans|everyone|everybody|we all|most of us|you (can|should|need|must|bring|have to|get)|that('s| is) (why|how|because)|this (means|is why|is how)|think of|remember|in (short|fact|reality)|it is important|so use|just (a|an|the)? ?(tool|math|pattern)|works by|is like|are like|called an?)\b", re.I)
MORAL = re.compile(r"\b(superpower|great team|use (me|it|them|ai|this) (wisely|well)|real (magic|power|strength|goal)|be (kind|brave|yourself|careful)|the lesson|moral|always remember|never (forget|stop)|matters most|make a difference|so next time|that is why|it takes|together we|we make|in the end)\b", re.I)
HAPPENED = re.compile(r"\b(was|were|had|did|said|asked|told|came|went|took|gave|saw|heard|found|lost|left|ran|fell|got|made|knew|thought|felt|held|kept|put|sat|stood|woke|broke|bought|brought|began|ate|hid|let|met|paid|sent|spoke|threw|wrote|\w{3,}ed)\b", re.I)
WHEN = re.compile(r"\b(yesterday|last (night|week|month|year)|this morning|tonight|one (day|night|evening|morning)|every (night|morning|day|evening|sunday|year)|(on|last|until) (monday|tuesday|wednesday|thursday|friday|saturday|sunday)|minute \w+|at (six|seven|eight|nine|ten|eleven|twelve|midnight|noon)|then|years? ago|when i|the next)\b", re.I)
LEADS = {"en": r"\b(but|so|then|until|because|instead|suddenly|again|still|yet|only then|too late)\b", "hi": r"(लेकिन|मगर|पर |तो |इसलिए|फिर|तभी|जब|अचानक|क्योंकि|बल्कि|वरना|\bbut\b|\bso\b)", "te": r"(కానీ|కాని|అయితే|అందుకే|అప్పు|తర్వాత|తరువాత|ఇంకా|మళ్ళీ|మళ్లీ|ఇంతలో|రేపటి నుంచి|ఎందుకంటే|కాబట్టి|\bbut\b|\bso\b)", "ta": r"(ஆனா|அதனால|அப்புறம்|அப்போ|திடீர்|மறுபடி|ஏன்னா|அதனால்|ஆகையால்|\bbut\b|\bso\b)"}
SMALL = set("the a an and but so then of to in on at for with from by is are was were be been am do does did has have had it its i me my you your he she we they his her our their this that these those not no yes just very too as if when who what why how all one two three will would can could said says out up down back again there here about into over than more most now still never ever only really every each own same who whom".split())
NOT_A_THING = {"light", "watch", "book", "clock", "plate", "box", "sun", "moon", "star", "heart", "brain", "letter", "bill", "letters"}   # often meant in another way: "at six o'clock", "by heart"
ABSENT = re.compile(r"\b(no|not|never|nothing|without|where|gone|lost|missing|if|whose|than|like|\w+n't)\b", re.I)
CALM = {"calm", "happy", ""}
CHEERFUL_FACES = {"happy", "laughing", "excited", "smirk", "wink", "celebrating", "grin", "cheerful", "proud"}
SAD_WORDS = re.compile(
    r"\b(died|dead|death|funeral|grave|crying|cried|tears?|wept|weep|heartbroken|grief|grieving|passed away|alone|goodbye|gone forever|lost (him|her|my|our)|never came back|worst|sick|dying|pain|hurt|ashamed|sorry|regret)\b"
    r"|చనిపో|మరణ|ఏడ్|కన్నీ|అలసి|దుఃఖ"
    r"|मर गया|मर गई|मौत|रो रहा|रो रही|आंसू|दुख"
    r"|இறந்|அழு|கண்ணீர்|வலி",
    re.I,
)
RELIEF_WORDS = re.compile(
    r"\b(smiled?|laugh\w*|glad|warm|relief|relieved|safe|saved|found|home|happy|love|together|better|forgave|thank|grateful|not a lie|peace)\b",
    re.I,
)
ACTION_VERB = re.compile(
    r"\b(am|is|are|was|were|be|been|do|does|did|have|has|had|can|could|will|would|shall|should|may|might|must|"
    r"say|says|said|ask|asks|asked|tell|tells|told|pay|pays|paid|give|gives|gave|take|takes|took|make|makes|made|"
    r"come|comes|came|go|goes|went|run|runs|ran|walk|walks|walked|sit|sits|sat|stand|stands|stood|stay|stays|stayed|"
    r"leave|leaves|left|find|finds|found|lose|loses|lost|keep|keeps|kept|hold|holds|held|open|opens|opened|"
    r"look|looks|looked|see|sees|saw|hear|hears|heard|feel|feels|felt|know|knows|knew|think|thinks|thought|want|wants|wanted|"
    r"need|needs|needed|love|loves|loved|cry|cries|cried|smile|smiles|smiled|laugh|laughs|laughed|stop|stops|stopped|"
    r"wait|waits|waited|watch|watches|watched|call|calls|called|help|helps|helped|bring|brings|brought|buy|buys|bought|"
    r"eat|eats|ate|drink|drinks|drank|read|reads|write|writes|wrote|sleep|sleeps|slept|wake|wakes|woke|put|puts|set|sets|"
    r"work|works|worked|carve|carves|carved|grab|grabs|grabbed|hand|hands|handed|hide|hides|hid|lie|lies|lied|guess|guesses|guessed|"
    r"\w+ed|\w+ing)\b",
    re.I,
)
DANGLING_PARTICIPLE = re.compile(
    r"^\s*(made|built|carved|written|taken|given|found|lost|broken|spent|paid|saved|kept|left|done|sent|bought|brought|held|born)\b",
    re.I,
)
FILLER_ONLY_EN = re.compile(r"^\s*(um+|uh+|hmm+|er+|ah+|oh|well|anyway|so anyway|you know|actually|basically|like)\s*[.…?!]*\s*$", re.I)
FILLER_ONLY_INDIC = re.compile(r"^\s*(హ్మ్+|హమ్+|हम्म+|उम्म+|ஹ்ம்+|ம்ம்+)\s*[.…?!।]*\s*$")
ON_THE_NOSE_EN = re.compile(
    r"^\s*(i am|i'm|we are|we're|he is|he's|she is|she's)\s+"
    r"(holding|sitting|standing|walking|running|looking at|wearing|carrying|smiling|crying)\b",
    re.I,
)
QUOTE_SPAN = re.compile(r'[\u201c"]([^\u201d"]*)[\u201d"]')


def _is_indic(text, language="en"):
    return language in ("te", "hi", "ta") or bool(re.search(r"[\u0900-\u0dff]", str(text or "")))


def _normalize_name(name):
    return re.sub(r"[^\w]+", "_", str(name or "")).strip("_").lower()


def dialogue_context_issues(scene, speaker="", cast=None, language="en"):
    """Deterministic validation of a scene's dialogue context and speaker presence.

    Safe for English, Telugu, Hindi, and Tamil: English filler/visual-narration
    rules are never applied to Indic scripts. Returns a list of issue strings.
    """
    if not isinstance(scene, dict):
        return []
    issues = []
    who = _normalize_name(speaker or scene.get("speaker") or "")
    say = " ".join(str(scene.get("say") or "").split())
    lang = str(language or "en").lower()
    cast_map = {_normalize_name(k): v for k, v in cast.items()} if isinstance(cast, dict) else None

    # 1. Speaker existence & visual presence (all languages)
    if who:
        if cast_map is not None and who not in cast_map:
            issues.append(f"DIALOGUE. Speaker “{who}” is not in cast.")
        form = scene.get("stage") if isinstance(scene.get("stage"), dict) else None
        if form and not form.get("film"):
            visible = {_normalize_name(v) for v in _visible(form)}
            if who not in visible:
                issues.append(f"DIALOGUE. Speaker “{who}” speaks in this scene but is not visible in stage.")

    # 2. Quote integrity (all languages)
    if say:
        open_curly, close_curly = say.count("\u201c"), say.count("\u201d")
        straight = say.count('"')
        if open_curly != close_curly or straight % 2 == 1:
            issues.append(f"DIALOGUE. Unmatched quotation mark in “{say}”.")
        quotes = [q.strip() for q in QUOTE_SPAN.findall(say)]
        if any(not q for q in quotes):
            issues.append(f"DIALOGUE. Empty quotation marks in “{say}”.")
        spoken_parts = quotes if quotes else ([say] if who else [])
        for part in spoken_parts:
            if not part:
                continue
            if FILLER_ONLY_INDIC.match(part):
                issues.append(f"DIALOGUE. Spoken line “{part}” is filler only.")
            elif not _is_indic(part, lang):
                if FILLER_ONLY_EN.match(part):
                    issues.append(f"DIALOGUE. Spoken line “{part}” is filler only; reveal character, advance plot, or change a relationship.")
                elif ON_THE_NOSE_EN.match(part) and len(part.split()) <= 8:
                    issues.append(f"DIALOGUE. Spoken line “{part}” describes what the viewer already sees. Say what the character wants, hides, or feels instead.")
    elif who:
        issues.append(f"DIALOGUE. Speaker “{who}” has an empty spoken line.")
    return issues


def dialogue_plan_issues(plan, language="en"):
    """Validate dialogue context and speaker presence across all scenes in a plan."""
    if not isinstance(plan, dict):
        return []
    lang = str(plan.get("language") or language or "en").lower()
    cast = plan.get("players") if isinstance(plan.get("players"), dict) else None
    out = []
    for idx, scene in enumerate(plan.get("scenes") or [], 1):
        for issue in dialogue_context_issues(scene, cast=cast, language=lang):
            out.append(f"Scene {idx}: {issue}")
    return out


def story_arc_summary(plan, language="en"):
    """Deterministic summary of a plan's dramatic structure (backward-compatible diagnostic)."""
    if not isinstance(plan, dict):
        return {"has_engine": False, "has_hook": False, "has_turn": False, "has_payoff": False, "speaker_count": 0, "emotion_changes": 0, "motif_words": [], "language": str(language or "en")}
    scenes = [s for s in plan.get("scenes") or [] if isinstance(s, dict)]
    says = [" ".join(str(s.get("say") or "").split()) for s in scenes]
    forms = [s.get("stage") if isinstance(s.get("stage"), dict) else {} for s in scenes]
    lang = str(plan.get("language") or language or "en").lower()
    first = says[0] if says else ""
    ends = says[-2:] if says else []
    count = len(scenes)
    middle = scenes[count // 2:max(count - 1, count // 2 + 1)] if count >= 2 else []
    pause = lambda s: s.get("pause") if isinstance(s.get("pause"), (int, float)) and not isinstance(s.get("pause"), bool) else 0
    has_turn = any(pause(s) >= 0.4 or 0 < len(str(s.get("say") or "").split()) <= 3 or s.get("effect") in ("silence", "hit", "punch") or str(s.get("beat") or "") in ("turn", "quiet") for s in middle)
    first_core = _core(first, says[1] if len(says) > 1 else "")
    end_core = _core(*ends)
    motif_words = sorted(first_core & end_core) if (first_core and end_core) else []
    speakers = {_normalize_name(s.get("speaker")) for s in scenes if str(s.get("speaker") or "").strip()}
    # Track face transitions as a proxy for emotional progression across staged scenes
    face_seq = []
    for f in forms:
        people = [p for p in f.get("people") or [] if isinstance(p, dict)] if isinstance(f, dict) else []
        if people:
            face_seq.append(tuple(sorted((_normalize_name(p.get("who")), str(p.get("face") or "").lower()) for p in people)))
    emotion_changes = sum(1 for a, b in zip(face_seq, face_seq[1:]) if a != b)
    has_payoff = bool(motif_words or (len(forms) >= 2 and _returns(forms))) and not (len(says) >= 2 and _repeated_opening(first, says[-1]))
    return {
        "has_engine": bool(str(plan.get("engine") or "").strip()),
        "has_hook": bool(first and len(first.split()) <= 10 and not (lang == "en" and GENERAL.search(first))),
        "has_turn": has_turn,
        "has_payoff": has_payoff,
        "speaker_count": len(speakers),
        "emotion_changes": emotion_changes,
        "motif_words": motif_words[:8],
        "language": lang,
    }


def _words(text):
    return re.findall(r"[^\W\d_]+(?:'\w+)?", str(text).lower())


def _stem(word):
    word = re.sub(r"'\w+$", "", word)
    if re.search(r"[\u0900-\u0dff]", word):
        return word[:4]                                     # endings change in Indian languages, beginnings stay
    for end in ("ing", "ies", "ed", "es", "s"):
        if word.endswith(end) and len(word) - len(end) >= 3:
            return word[:-len(end)]
    return word


def _core(*texts):
    return {_stem(w) for t in texts for w in _words(t) if w not in SMALL and len(w) > 2}


def _list(items):
    return ", ".join(str(i) for i in items)


def _returns(forms):
    """Does the last picture come back to the first: the same place and somebody who was there?"""
    a, b = forms[0], forms[-1]
    return bool(a and a.get("place") and a.get("place") == b.get("place") and _visible(a) & _visible(b))


def _visible(form):
    """Names and kinds of everything that can be seen in a scene, also after its change."""
    then, out = form.get("then") if isinstance(form.get("then"), dict) else {}, set()
    for part in (form, then):
        for person in part.get("people") or []:
            if isinstance(person, dict):
                out |= {str(person.get("who") or "").lower(), str(person.get("holds") or "").lower()}
        for thing in part.get("things") or []:
            if isinstance(thing, dict):
                out.add(str(thing.get("what") or "").lower())
    return out - {"", "none"}


def _tokens(text):
    """Whitespace-preserving word tokens that keep Indic vowel marks intact."""
    cleaned = re.sub(r"[^\w\s\u0900-\u0dff']", " ", str(text or "").lower())
    return [t.strip("'") for t in cleaned.split() if t.strip("'")]


def _repeated_opening(first, last):
    """True when the ending line repeats the opening line verbatim or near-verbatim with no new meaning."""
    a, b = _tokens(first), _tokens(last)
    if len(a) < 4 or len(b) < 4:
        return False
    if a == b:
        return True
    new_words = {w for w in b if w not in a and w not in SMALL}
    if len(new_words) >= 2:
        return False
    ratio = SequenceMatcher(None, " ".join(a), " ".join(b)).ratio()
    core_a, core_b = _core(first), _core(last)
    new_core = core_b - core_a
    if ratio >= 0.90 and not new_core and not new_words:
        return True
    if core_a and len(core_a & core_b) / max(len(core_a | core_b), 1) >= 0.85 and not new_core and not new_words:
        return True
    return False


def _emotional_mismatch(scenes, forms):
    """Detect cheerful faces shown on clearly sad/grief lines (especially endings)."""
    for n, (scene, form) in enumerate(zip(scenes, forms), 1):
        say = " ".join(str(scene.get("say") or "").split())
        if not say or not SAD_WORDS.search(say) or RELIEF_WORDS.search(say):
            continue
        if not isinstance(form, dict) or form.get("film"):
            continue
        for person in form.get("people") or []:
            if not isinstance(person, dict):
                continue
            face = str(person.get("face") or "").lower()
            if face in CHEERFUL_FACES:
                who = str(person.get("who") or "character")
                return f"FACE. Scene {n} shows a cheerful face ({face}) on {who} during a sad line (“{say}”). Match the face to the feeling."
    return None


def _narrator_hint(plan, cast, speakers):
    """Warn when idea.narrator names a player who also speaks via speaker, but plan['narrator'] is unset."""
    if str(plan.get("narrator") or "").strip():
        return None
    idea = plan.get("idea") if isinstance(plan.get("idea"), dict) else {}
    desc = str(idea.get("narrator") or "").strip().lower()
    if not desc or not cast:
        return None
    speaker_set = {s for s in speakers if s}
    if not speaker_set:
        return None
    for name, info in cast.items():
        if name not in speaker_set:
            continue
        role = str(info.get("type") if isinstance(info, dict) else info or "").lower()
        tokens = {name}
        if role:
            tokens.add(role)
            if role == "man":
                tokens.add("seller")
        if any(re.search(rf"\b{re.escape(tok)}\b", desc) for tok in tokens if tok):
            return f"VOICES. idea.narrator describes “{name}”, who also has spoken lines, but \"narrator\" is not set. Set \"narrator\": \"{name}\" to keep one consistent voice."
    return None


def clarity_issues(plan, language="en"):
    """Detect cryptic fragment lines that hide WHO did WHAT and WHY (English only; Indic languages untouched)."""
    lang = str((plan.get("language") if isinstance(plan, dict) else "") or language or "en").lower()
    if lang != "en" or not isinstance(plan, dict):
        return []
    scenes = [s for s in plan.get("scenes") or [] if isinstance(s, dict)]
    says = [" ".join(str(s.get("say") or "").split()) for s in scenes]
    issues = []
    streak = 0
    for n, raw in enumerate(says, 1):
        if not raw:
            streak = 0
            continue
        # Strip surrounding quotes for word counting while keeping words intact
        plain = re.sub(r'[“”"\'…—–]', " ", raw)
        words = plain.split()
        if len(words) <= 3:
            streak += 1
            if streak >= 2:
                prev = says[n - 2]
                issues.append(f"CLARITY. Back-to-back short fragments in scenes {n - 1}–{n} (“{prev}” / “{raw}”). Keep complete sentences with WHO did WHAT.")
        else:
            streak = 0
        # Check for dangling participle fragments like "Made during unpaid night shifts."
        if len(words) <= 8 and DANGLING_PARTICIPLE.search(raw) and not re.search(r"\b(is|was|are|were|has|have|had)\b", raw, re.I):
            issues.append(f"CLARITY. Scene {n} (“{raw}”) is a subjectless fragment. Say who did it and why it matters.")
        # Check for verbless short fragments like "Swollen hands." or "Every evening at five."
        # Clear "No <thing>." beats (e.g. "No duck.") are allowed when a stranger knows what is meant.
        elif len(words) <= 5 and not raw.endswith("?"):
            has_verb = bool(ACTION_VERB.search(raw))
            clear_no_beat = len(words) in (2, 3) and words[0].lower() in ("no", "not")
            bare_two_word = len(words) == 2 and words[0].lower() not in {"he", "she", "i", "we", "they", "it", "you", "no", "pay", "run", "stop", "look", "wait", "eat", "come", "go"}
            if not clear_no_beat and (not has_verb or (bare_two_word and words[0].lower().endswith(("ed", "en", "ing")))):
                issues.append(f"CLARITY. Scene {n} (“{raw}”) lacks a clear subject or action verb. Say what happened in a full plain sentence.")
    return issues


def _meant(word, names):
    """The object of the studio that a spoken word means."""
    word = {"fridges": "fridge", "mobile": "phone", "telly": "tv", "television": "tv", "duck": "rubber_duck", "lamp": "lamp", "rickshaw": "auto_rickshaw", "auto": "auto_rickshaw"}.get(word, word)
    for name in (word, _stem(word)):
        if name in names and name not in NOT_A_THING:
            return name
    return None


def findings(plan, language="en", business=False):
    """What weakens the story of a plan or an answer, the most important first."""
    scenes = [s for s in plan.get("scenes") or [] if isinstance(s, dict)]
    says = [" ".join(str(s.get("say") or "").split()) for s in scenes]
    if len([s for s in says if s]) < LONG:
        return []
    language = plan.get("language") or language
    english, count, found = language == "en", len(scenes), []
    forms = [s["stage"] if isinstance(s.get("stage"), dict) else {} for s in scenes]
    staged = sum(bool(f) for f in forms) > count / 2

    # ---- the first three seconds
    first = says[0]
    if english and GENERAL.search(first):
        found.append(f"HOOK. The first line (“{first}”) is a general statement. Begin with one person and one thing that went wrong or cannot be, for example a confession: “Yesterday I lied to a little boy. Three times.”")
    elif len(first.split()) > 10:
        found.append(f"HOOK. The first line has {len(first.split())} words. Nobody waits for the end of it. Use at most 9.")
    if staged and forms[0] and not forms[0].get("film"):
        people = [p for p in forms[0].get("people") or [] if isinstance(p, dict)]
        moves = forms[0].get("then") or any(p.get("does") or p.get("enters") for p in people)
        if not moves and all(str(p.get("face") or "").lower() in CALM for p in people):
            found.append("HOOK. In the first picture everybody is calm and nothing moves. Show the trouble at once: a frightened, guilty or shocked face, somebody running in, or a \"then\" on a word of the first line.")

    # ---- a story or a lecture
    if english:
        taught = [n for n, s in enumerate(says, 1) if LECTURE.search(s) and not HAPPENED.search(s)]
        happens = [n for n, s in enumerate(says, 1) if HAPPENED.search(s) or WHEN.search(s)]
        if len(taught) >= 3 and len(taught) >= count * 0.22 or len(happens) < count * 0.25:
            where = f" Scenes {_list(taught)} explain." if taught else ""
            found.append(f"LECTURE. This explains a subject, nothing happens to anybody.{where} Choose one character who wants one thing today, and let the subject be the reason why it goes wrong. The viewer then understands it without being taught.")
    leads = [n for n, s in enumerate(says, 1) if re.search(LEADS.get(language, LEADS["en"]), s, re.I) or english and WHEN.search(s) or n < count and "?" in s]  # a question calls for the next scene
    if len(leads) < max(1, round(count / (6 if english else 9))):
        found.append("CHAIN. The scenes could stand in any order. Each one must happen because of the one before. Join them with “but” and “so”, and take out what can be taken out.")

    # ---- rhythm
    lengths = [len(s.split()) for s in says if s]
    if len(lengths) >= 8 and max(lengths) - min(lengths) <= 5 and min(lengths) >= 5:
        found.append(f"RHYTHM. Every line has {min(lengths)} to {max(lengths)} words. That sounds like reading aloud. Two or three lines of 1 to 4 words are welcome, above all at the turn and the end, as long as a stranger knows who and what is meant (“He ran.” / “No duck.” is good; “Swollen hands.” is bad).")

    # ---- literal clarity (only flag systemic fragmenting so single intentional punchlines stay fine)
    if english and lengths:
        clarity = clarity_issues(plan, language)
        avg_len = sum(lengths) / max(len(lengths), 1)
        if len(clarity) >= 2 and avg_len < 6.0 or any("subjectless fragment" in c for c in clarity):
            found.append(clarity[0])

    # ---- the turn and the end
    middle = scenes[count // 2:max(count - 1, count // 2 + 1)]
    pause = lambda s: s.get("pause") if isinstance(s.get("pause"), (int, float)) and not isinstance(s.get("pause"), bool) else 0
    if not any(pause(s) >= 0.4 or 0 < len(str(s.get("say") or "").split()) <= 3 or s.get("effect") in ("silence", "hit", "punch") or str(s.get("beat") or "") in ("turn", "quiet") for s in middle):
        found.append("TURN. In the second half no moment stands out. Where everything changes, give the line a \"pause\" of 0.5 to 1.2 before it, few words and a close-up.")
    ends = says[-2:]
    if not business and _repeated_opening(first, says[-1]):
        found.append(f"END. The last line (“{says[-1]}”) repeats the opening line almost word for word without adding a new meaning. Change or add a few words so the echo lands differently.")
    elif not business and english and any(MORAL.search(s) for s in ends):
        found.append(f"END. The end teaches (“{next(s for s in reversed(ends) if MORAL.search(s))}”). Take the lesson out. Let the last thing happen, and let the viewer draw it.")
    elif not business and not _core(first, says[1]) & _core(*ends) and not _returns(forms):
        found.append("END. Nothing of the first lines comes back at the end. Say a word or a sentence from the beginning again, now with another meaning.")
    if not staged:
        return found[:7]

    # ---- who is in it
    cast = {re.sub(r"[^\w]+", "_", str(n)).strip("_").lower(): v for n, v in (plan.get("players") or {}).items()} if isinstance(plan.get("players"), dict) else {}
    seen = {n: [i for i, f in enumerate(forms, 1) if n in _visible(f)] for n in cast}
    speakers = [str(s.get("speaker") or "").lower() for s in scenes]
    once = [n for n, where in seen.items() if len(where) == 1]
    if len(once) >= 2 and (len(once) > len(cast) / 3 or len(cast) > 5):
        found.append(f"CAST. {_list(n.capitalize() for n in once)} appear in one scene each. Viewers cannot care about somebody they see for four seconds. Tell it with two or three characters and let them stay.")
    for name, where in seen.items():
        faces = [str(p.get("face") or "calm") for f in forms for p in f.get("people") or [] if isinstance(p, dict) and str(p.get("who") or "").lower() == name]
        if len(faces) >= 5 and max(map(faces.count, faces)) > 0.6 * len(faces):
            same = max(faces, key=faces.count)
            found.append(f"FACE. {name.capitalize()} looks {same} in {faces.count(same)} of {len(faces)} scenes. What happens must be readable in the face: hope, doubt, shock, shame.")
            break
    if not any(speakers) and sum(len([p for p in f.get("people") or [] if isinstance(p, dict)]) >= 2 for f in forms) >= 3:
        found.append("VOICES. Two characters meet and only the narrator talks. Give the one or two most important sentences to them: \"speaker\": \"" + (next(iter(cast), "raju")) + "\", and their words in quotation marks. They get their own voice and their mouth moves with it.")
    narrator_warn = _narrator_hint(plan, cast, speakers)
    if narrator_warn:
        found.append(narrator_warn)
    mood_warn = _emotional_mismatch(scenes, forms)
    if mood_warn:
        found.append(mood_warn)

    # ---- words and pictures belong together
    names = {n for n in (*stage.THINGS, *stage.ALIVE, *stage.HELD)}
    lost, last = [], None
    for n, (scene, form) in enumerate(zip(scenes, forms), 1):
        if not form or form.get("film"):
            continue
        visible = _visible(form)
        kinds = visible | {str((cast.get(v) or {}).get("type") if isinstance(cast.get(v), dict) else cast.get(v) or "").lower() for v in visible}
        text = " ".join(s for s in re.split(r"(?<=[.?!…])\s+", f"{scene.get('say') or ''} {scene.get('roman') or ''}".lower()) if not ABSENT.search(s))  # what is missing cannot be seen
        for word in re.findall(r"\b(?:a|an|the|my|his|her|your|our|their|this|that|one) (?:\w+ )?([a-z]+)\b", text) + [w for w in _words(scene.get("strong")) if w in text]:
            thing = _meant(word, names)
            if thing and thing not in kinds and not any(thing in k or k in thing for k in kinds if len(k) > 2):
                lost.append((n, word))
                break
        who = str(scene.get("speaker") or "").lower()
        if who and who not in visible:
            last = last or (n, who)
    if last:
        found.append(f"PICTURE. In scene {last[0]} {last[1]} speaks and is not in the picture. Show the face, or the listener's face and \"{last[1]}\" beside it.")
    if lost:
        found.append("PICTURE. The words name something that nobody sees: " + _list(f"“{w}” in scene {n}" for n, w in lost[:4]) + ". Put it into the picture (\"holds\" or \"things\"), or say something else.")
    return found[:8]


def told(scene, cast=None):
    """What a 3D scene shows, in one line, for those who judge the words together with the picture."""
    form = scene.get("stage") if isinstance(scene.get("stage"), dict) else None
    if not form:
        return str(scene.get("picture") or "")[:160]
    if form.get("film"):
        return f"animated shot {form['film']}"
    person = lambda p: " ".join(str(v) for v in (p.get("who"), p.get("face"), p.get("pose"), p.get("holds") and f"holding {p['holds']}", p.get("does"), p.get("enters") and f"comes in, {p['enters']}", p.get("leaves") and f"goes out, {p['leaves']}") if v)
    people = "; ".join(person(p) for p in form.get("people") or [] if isinstance(p, dict))
    things = _list(t.get("what") for t in form.get("things") or [] if isinstance(t, dict))
    then = form.get("then") if isinstance(form.get("then"), dict) else {}
    change = f". On “{then.get('on')}”: " + "; ".join([person(p) for p in then.get("people") or [] if isinstance(p, dict)] + ([f"light {then['light']}"] if then.get("light") else [])) if then else ""
    return f"{form.get('shot') or 'wide'}, {form.get('place')} {form.get('time') or ''}: {people}{' with ' + things if things else ''}{change}"[:320]
