"""What makes people stay: genres, story ideas, and a viewer who is easily bored.

First several ideas are invented and judged, then the best one is written. Holding attention here means a real
question, rising stakes and an honest answer. A hook that lies brings one view and loses the person."""
import json
import re

from . import brains
from .common import StudioError

# label for the app, the craft for the director, music that fits, and whether it lives from true facts
GENRES = {
    "emotional": ("Emotional", "One person, one thing they cannot say. Small physical details carry the feeling (a plate still laid for two), never the name of the feeling. Hold back. The last line is simple and lands on something we saw at the beginning.", "tender", False),
    "funny": ("Funny", "Start from something everybody does and never admits. Take one absurd idea completely seriously and make it worse three times: normal, strange, impossible. The joke sits on the LAST word of the line. A short dry line after a long one. Never explain a joke, never announce that something is funny.", "playful", False),
    "dark": ("Dark humour", "A calm, polite voice tells something grim as if it were office news. The victim is time, death as an idea, bureaucracy, machines, habits or the narrator, never a group of people, a religion, a caste, a disability, a real tragedy or a real person. No suicide, no self-harm, no abuse, no harm to children. Under the joke lies one true and human thing, and the end touches it.", "tense", False),
    "mystery": ("Mystery", "Something small does not fit. Give a clue in every scene, let the viewer form a wrong theory, then break it. The solution was visible in the first picture. It is explained, never left open to look deep.", "tense", False),
    "science": ("Science", "One true fact that changes how an ordinary thing looks. Do not teach: let the viewer live through it, from inside the thing or in their own body. Turn every number into something a hand or a day can hold. The strongest fact comes at two thirds, not first.", "curious", True),
    "tech": ("Tech", "Not the features: the moment when it changes somebody's day, or goes wrong. A person wants something, the machine does exactly what was asked, and that is the problem. Explain how it works in one picture from everyday life.", "curious", True),
    "ai": ("AI", "A scene from the near present, not a lecture and no end-of-the-world talk. Show one person and one tool, what it can do that surprises, what it cannot do, and what that says about us. Do not promise jobs, income or miracles.", "curious", True),
    "business": ("My business", "The brand is not the hero. Its customer is, or the thing being made. Tell a true small moment in which the product or service matters, and name the brand only near the end. The viewer must enjoy it even if they never buy.", "warm", False),
}
# How fast each kind is told, when nobody chose: see plan.TEMPO
TEMPO_OF = {"emotional": "calm", "funny": "natural", "dark": "calm", "mystery": "calm", "science": "natural", "tech": "natural", "ai": "natural", "business": "natural"}
FACTUAL = tuple(k for k, v in GENRES.items() if v[3])

HOLD = """HOW TO KEEP PEOPLE WATCHING
People do not stay for information. They stay because they care about someone and need to know what happens to them.
1. ONE SMALL STORY, built like this before you write a line: WHO wants WHAT, today, and why it matters to them; what they are afraid to lose (STAKES); BUT something stands in the way; SO they do something, and it gets worse or stranger (escalation); BUT now it costs something (turning point); UNTIL one thing turns it round (climax and payoff). If nobody wants anything, it is not a story yet, however true and clever the lines are.
   Arc: setup -> conflict -> escalation -> turning point -> climax -> payoff. Every scene moves the story forward or changes a feeling.
   One character, one wish, one place, one feeling that grows. Plant one small motif (an object, a gesture, or a phrase) early and bring it back changed at the end so the central dramatic question is answered. Every scene must be literally clear to a first-time viewer watching with no backstory: say WHO did WHAT and WHY it matters. If you can take something out and the story still works, take it out. A clever fact, a second joke or a second idea makes it heavier, not better.
2. THE OPENING PICTURE is the strangest, tensest or most tender moment, already happening, understood in half a second without sound.
3. THE FIRST LINE has at most 8 plain words and opens a question about someone. What works: a clock ("I have one night to live."), a contradiction ("Every night, my grandmother sets two plates."), a confession, a threat to something we love, a normal thing that behaves wrongly. The first line must leave something open: a line that answers itself ("Everyone thinks I have a brain. I don't.") has already let the viewer go. What fails: a greeting, a topic, a definition, a general truth, "Did you know".
4. THE SECOND AND THIRD LINE say in the simplest words who this is and what is going on. Nobody watches on if they have to think about it.
5. THEN ONE THING HAPPENS, and everything follows from it. Every few lines something changes: closer, worse, warmer, too late. Join with "but" and "so", never with "and then". Test it: if two scenes can change places, one of them is not part of the story. Three tries that fail, each one worse, are stronger than one.
6. LEAVE ROOM. Say less than you know. After a line that hurts or warms, say nothing: the picture and the music carry it. Two or three lines of 1 to 4 words are welcome, above all at the turn and the end, as long as a stranger knows who and what is meant. "He ran." and "No duck." are good. "Swollen hands." is bad. The viewer must feel it before you go on.
7. THE TURN comes after about two thirds: something is lost, given, understood or suddenly funny. It was prepared by what we saw.
8. THE ENDING is the most important part. It is not a stop, a summary, a moral or a joke about the story. Build it in three small steps: the last thing that happens; a moment of quiet; then the first line comes back with a new meaning, in the fewest and simplest words of the whole film (first line "I have one night to live.", last line "I had one night. And I'm so glad it was hers."). After it, nothing is open, and one feeling stays.
The hook is a promise. Keep it, truthfully and completely."""

CLEAR = """HOW IT IS TOLD
Someone is telling this to one person, late in the evening. They are not reading. They remember it while they speak.
- One narrator from beginning to end ("narrator"): a person, an object or a witness with a reason to tell this. Say "I" where you can.
- Words a child of eight knows. Name things: "my mother", "the red bag", "Tuesday night". No riddles, no lines that sound deep and say nothing.
- Short sentences, mostly 3 to 9 words. One thought in each. Most scenes hold one or two of them.
- Speech, not writing: "And she stopped crying." "So I stayed." Sentences may begin with And, But and So. A repeated word is fine. Now and then a sentence breaks off or corrects itself.
- Characters speak for themselves. The one or two sentences that matter most are not reported, they are said, by the one who says them, in their own voice.
- Every line of dialogue must do one of three jobs: reveal character, advance the plot, or change a relationship. Never make a character merely describe what the viewer already sees, and never write filler lines just to sound chatty.
- Rhythm: lines of one to four words between longer ones. "He ran to the pond. He looked everywhere." – "No duck." A story in which every line is equally long puts people to sleep.
- Never explain a feeling. "She held on to her teddy bear", not "she was very anxious".
- Someone who has heard it once can retell it in one sentence. Write that sentence in "retell" before you write the scenes.
- "tempo": "calm" for tender, sad, quiet or eerie stories (the voice takes its time and rests after every line), "natural" for most others, "brisk" only for fast comedy and offers.
- "acting": how THIS line is said, in English, 3 to 10 words for a voice actor: "almost a whisper, afraid", "smiling to herself", "matter of fact, hiding that it hurts". It must change from line to line the way the feeling changes. Never the same twice in a row.
- "pause": extra seconds of silence before the line, 0 to 1.8. Use it before the turn and before the last line, and nowhere else more than once.
- "effect": "riser" builds tension until the scene ends, "silence" stops the music for this line, "hit" is a deep hit and a jolt of the picture, "punch" lets the camera step closer on the "strong" word and stay there: once, at the turn. For funny, eerie or loud stories, at most three. In a calm story leave it "" everywhere."""

EXPLAIN = """WHEN THE BRIEF ASKS TO EXPLAIN SOMETHING
People do not watch explanations, and they remember what happened to somebody. So never explain the subject: let it be the reason why something goes wrong for somebody we like. When the trouble is over, the viewer has understood it, and nobody has taught them.
- Find the ONE thing about the subject that people get wrong. Leave out all the rest.
- ACCURACY IS NON-NEGOTIABLE: the story MUST actually answer the core question accurately for the target age group. A metaphor may show the real mechanism, never replace it or contradict real science.
- Never end an explainer with a false poetic claim that contradicts the real reason.
- Find the everyday moment where exactly this hurts, embarrasses or saves somebody. The subject acts, as a character with a face or through what it does.
- Use one comparison at most, and only if it can be seen in the picture.
- Not one sentence may be true for everybody ("people", "you can", "AI is"). Every sentence is about this one, on this day.
WEAK, a lecture: "Everyone thinks I have a real brain. I really don't." "I pack millions of word patterns in one suitcase." "Sometimes I sound confident even when I guess wrong." "That is why humans still check every answer." "So use me wisely." (all true, and nobody waits for the next line)
STRONG, the same subject as a story, told by the robot: "Yesterday, I lied to a little boy. Three times." – "His duck was gone. He asked me." – “Where is my duck?” – "I have never seen his duck. But I have read a million stories about ducks." – "So I said: in the pond. Very sure." – "He ran." – "No duck." – "Under the bed, I said. Things are always under the bed." – "No duck." – "I wasn't looking, you see. I was guessing." – "Then his grandmother came. She doesn't guess. She looks." – “Did you wash it again?” – "Today he came back. He asked: “Do you know, or do you guess?”" – pause – "For the first time, I said: “I don't know. Let's look.”"
"""

EXAMPLE = """TWO EXAMPLES OF THE TELLING (lines only; your story is a different one)

Calm, emotional, about 55 seconds:
retell: A grandmother keeps a plate warm for her dead husband every night, and one night it feeds her grandson.
"Every night, my grandmother sets two plates." (warm, a little puzzled)
"One for her. One for grandpa." (simply)
"Grandpa died three years ago." (quietly, no drama)
"I asked her once. Why the second plate?" (curious, careful)
"She said: he was always late." (smiling)
"So she waits. Ten minutes. Every night." (slow, each word alone)
"Then, last week, I came home late. Really late." (tired, a little guilty)
"The house was dark. But the second plate was still there." (surprised, softer)
"It was still warm." (almost a whisper)
"She looked at me, and she smiled." (moved)
pause 1.2, "See? Someone always comes." (as she says it, gently)
Why it works: 60 words. Nothing is explained. One plate carries everything. The last line answers the first.

Natural, funny + AI, about 40 seconds:
retell: A man is watched by his smart fridge, unplugs it, and learns that the others have seen it.
"My fridge has stopped talking to me." "It's a smart fridge. It counts what I eat." "On Monday it asked: cake, again?" "So on Tuesday, I ate the cake in the dark." "But a fridge has a light." "It told my watch. My watch told my mother." "She called in four minutes." "So I pulled the plug." "Finally. Silence." pause 0.9, "Then the microwave said: I saw that." "I eat outside now."
Why it works: one small want, and it gets worse in steps. The joke is always the last word."""

FACTS = """FACTS
This story lives from true facts. Use only what is well established and what you are sure of, or what stands under FOUND FACTS. List every claim about the real world in "facts", with where a person can check it. Say "about" when a number is rounded. If you are not sure, leave it out: a smaller true fact is stronger than a big wrong one. Invented people and scenes are fine, invented facts are not."""

FICTION = """TRUE AND INVENTED
Characters, names and events may be invented, because this is plainly a story. Never invent facts about the real world, news, real people, the brand, its prices, its customers or its results. If a real-world claim appears, list it in "facts"."""


def clean(genres):
    """A list of at most three known genres from a list or a text such as "funny,science"."""
    if isinstance(genres, str):
        genres = genres.replace("+", ",").split(",")
    return list(dict.fromkeys(g for g in (str(x).strip().lower() for x in genres or []) if g in GENRES))[:3]


def craft(genres):
    """The part of the brief about genre."""
    if not genres:
        known = "\n".join(f"- {key}: {value[1]}" for key, value in GENRES.items())
        return f"GENRE\nChoose the genre, or mix two, that genuinely fit THIS subject, and write them in \"genre\". Do NOT add science, tech, or ai to a pure human drama or everyday story unless the brief asks for it.\n{known}"
    mixed = " Mix them for real: the subject comes from one, the tone from the other." if len(genres) > 1 else ""
    return f"GENRE: {' + '.join(genres)}.{mixed}\n" + "\n".join(f"- {key}: {GENRES[key][1]}" for key in genres)


def truth(genres, idea=""):
    """Select FACTS only for factual genres or explicitly factual prompts; otherwise FICTION."""
    if genres:
        return FACTS if any(g in FACTUAL for g in genres) else FICTION
    return FACTS if factual_prompt(idea) else FICTION


ROOM = """You are the writers' room of a studio whose short videos people watch to the end and send to friends. You invent stories, not advertisements and not lectures.

{hold}

YOUR TASK
Invent {count} stories for the brief. They must differ in who tells them, in the kind of opening and in the feeling at the end. The first idea that comes to mind is the one everybody has: throw it away.
Each one is so simple that a child could retell it, and has an ending that answers its first line. Each one can be shown in single still moments with a small camera move, needs no lip movement, no crowds and no famous people, and can be told by one voice.
Throw away every story in which nobody wants anything, that lists facts or advice, needs an explanation, carries more than one idea, or ends without being felt.
Then judge the rest as a bored person of 22 with the thumb on the screen: "stop" (do I stop?), "stay" (do I need to know the end?), "send" (whom do I send this to?), each from 1 to 10. Be harsh: 8 is rare. Choose the best.

Answer with one JSON object:
{{"concepts": [{{"title": "2 to 5 words", "genre": ["one or two of: {genres}"], "hook": "the best first line, at most 9 words", "opening": "its matching first picture, in English", "hooks": [{{"hook": "option 1, at most 9 words", "opening": "matching first picture", "answer": "matching last line"}}, {{"hook": "option 2", "opening": "matching first picture", "answer": "matching last line"}}, {{"hook": "option 3", "opening": "matching first picture", "answer": "matching last line"}}], "engine": "WHO wants WHAT today, BUT …, SO …, BUT …, UNTIL …", "stakes": "what the character risks losing if they fail", "motif": "one small object, gesture or phrase that returns changed", "plot": "the whole story in 3 to 5 plain sentences, with what changes everything", "answer": "the last two lines, word for word, and how they answer the first line", "feelings": ["two to four, in order, one growing out of the other"], "facts": [{{"claim": "a real-world claim it uses", "check": "where to check it"}}], "stop": 0, "stay": 0, "send": 0}}], "best": 1}}
Write title, hook, hooks (including each answer) and plot in {language}{mix}."""


def concepts(context, tell=lambda t: None, cancelled=lambda: False, images=(), count=6):
    """Invent and judge stories. Returns a list, best first."""
    from . import everyday
    from .plan import LANGUAGES
    language = context["language"]
    system = ROOM.format(hold=HOLD, count=count, genres=", ".join(GENRES), language=LANGUAGES[language], mix="" if language == "en" else ", as people talk today, with everyday English words in English letters")
    parts = [f"BRIEF\n{context['idea'] or ('Take the subject from the photos.' if context['photos'] else 'Free choice of subject. Take something ordinary that everyone has touched.')}", craft(context["genres"]), truth(context["genres"], context.get("idea") or "")]
    if context["brand"]:
        parts.append("WHO PUBLISHES IT\n" + "\n".join(f"{k}: {v}" for k, v in context["brand"].items()) + "\nThe story is not about them unless the brief says so.")
    if context.get("wish"):
        parts.append(f"WISHES\n{context['wish'][:1000]}")
    if context.get("series"):
        from . import series
        parts.append(series.brief(context["series"]))
    if context.get("pack"):
        from . import packs
        parts.append(packs.brief(context["pack"]))
    if context.get("found"):
        parts.append(f"FOUND FACTS\n{context['found']}")
    parts.append(f"LENGTH\n{'About ' + str(context['seconds']) + ' seconds.' if not context['auto'] else 'Between 30 and 75 seconds, as the story needs.'}")
    if context.get("world") == "3d":
        from . import stage
        stage.refresh()
        parts.append("HOW IT WILL BE SHOWN\nClay figures in a 3D studio. Only stories that can be told with these: people (" + stage.about(stage.PEOPLE) + "); objects and animals that can have a face and tell the story (" + stage.about(stage.ALIVE, context["idea"])
                     + "); places (" + stage.about(stage.PLACES) + "); at most four characters, best one or two; faces, poses, light and small movements, no fights, no crowds. One or two other objects or places can be built if the story lives from them: describe them in the plot." + (" All stories are about the regular characters." if context.get("series") else " At least two of the stories are told by an object."))
    if explains(context):
        parts.append(EXPLAIN)
    from . import learning
    learned = learning.brief()
    if learned:
        parts.append(learned)
    parts.append(everyday.rules(language, context["mix"]))
    tell("Inventing stories")
    answer, _ = brains.ask(system, "\n\n".join(parts), images, tell, cancelled, need="concepts", craft=True)
    found = [c for c in answer["concepts"] if isinstance(c, dict) and str(c.get("hook") or "").strip() and str(c.get("plot") or "").strip()] if isinstance(answer["concepts"], list) else []
    if not found:
        raise StudioError("The language model returned no usable stories. Try again.")
    best = answer.get("best")
    first = found[best - 1] if isinstance(best, int) and 1 <= best <= len(found) else None

    def score(item):
        points = [item.get(k) for k in ("stop", "stay", "send")]
        return sum(p for p in points if isinstance(p, (int, float)))
    ranked = sorted(found, key=lambda item: (item is not first, -score(item)))
    if len(ranked) > 2:
        ranked = _judged(ranked, tell, cancelled, language=language)
    # Only fall back to pick_hook() for items the judge did not assign a hook to.
    for item in ranked:
        if item.get("_judge_picked_hook"):
            continue
        raw_hooks = [h for h in (item.get("hooks") or []) if isinstance(h, dict) and h.get("hook")]
        if raw_hooks:
            best_hook = pick_hook(raw_hooks, language=language)
            if not best_hook["rejected"]:
                item["hook"] = best_hook["hook"]
                if best_hook["opening"]:
                    item["opening"] = best_hook["opening"]
                if best_hook.get("answer"):
                    item["answer"] = best_hook["answer"]
    out = []
    for item in ranked:
        cleaned = tidy(item)
        if not context.get("genres"):
            cleaned["genre"] = guard_genres(cleaned["genre"], context.get("idea") or "", context.get("genres") or ())
            cleaned["facts"], _ = guard_facts(cleaned["facts"], context.get("idea") or "", context.get("genres") or ())
        out.append(cleaned)
    return out


JUDGE = """You are three people who have never met: a tired student in bed, a mother in a bus, and a film editor who has seen everything. You did not write these stories, and nobody will be hurt by the truth.
For every story you first get its candidate first lines and matching first pictures (in "hooks", or "first_line"/"first_picture"). Pick the strongest non-generic hook number in "hook" (1-based) and decide there: would the thumb stop? Then read the plot.
- "guess": what you expected to happen after the first line. If it is what happens, the story is predictable.
- "wants": who wants what. If you cannot name it, write "nobody".
- "lecture": true when it explains, advises or lists instead of letting something happen.
- "points": 1 to 10. Above 7 only when you would send it to one certain person. At most 4 when "wants" is "nobody" or "lecture" is true.
- "better": one sentence, the one change that would make this story stronger.
Answer with one JSON object: {"verdicts": [{"n": 1, "hook": 1, "guess": "...", "wants": "...", "lecture": false, "points": 5, "better": "..."}]}"""


def _judged(ranked, tell, cancelled, language="en"):
    """Strangers judge the ideas and pick each idea's best hook (hook + opening + answer move together, no extra request)."""
    listed = [{"n": n, "first_line": i.get("hook"), "first_picture": i.get("opening"), "hooks": i.get("hooks") or [], "plot": i.get("plot"), "last_lines": i.get("answer")} for n, i in enumerate(ranked, 1)]
    tell("Three strangers choose the story")
    try:
        answer, _ = brains.ask(JUDGE, json.dumps(listed, ensure_ascii=False), (), tell, cancelled, need="verdicts")
    except StudioError:
        return ranked
    points = {}
    for verdict in answer["verdicts"] if isinstance(answer["verdicts"], list) else ():
        if isinstance(verdict, dict) and isinstance(verdict.get("points"), (int, float)) and verdict.get("n") in range(1, len(ranked) + 1):
            item = ranked[verdict["n"] - 1]
            weak = verdict.get("lecture") is True or str(verdict.get("wants") or "").strip().lower() in ("nobody", "no one", "nothing", "")
            points[verdict["n"]] = min(verdict["points"], 4) if weak else verdict["points"]
            item["better"] = str(verdict.get("better") or "")
            raw_hooks = [h for h in (item.get("hooks") or []) if isinstance(h, dict) and h.get("hook")]
            pick_n = verdict.get("hook")
            if isinstance(pick_n, int) and 1 <= pick_n <= len(raw_hooks):
                chosen = raw_hooks[pick_n - 1]
                if not generic_hook(chosen["hook"], language=language):
                    item["hook"] = str(chosen["hook"]).strip()
                    if str(chosen.get("opening") or "").strip():
                        item["opening"] = str(chosen["opening"]).strip()
                    if str(chosen.get("answer") or "").strip():
                        item["answer"] = str(chosen["answer"]).strip()
                    item["_judge_picked_hook"] = True
    if len(points) < len(ranked):
        return ranked
    return [item for _, item in sorted(enumerate(ranked, 1), key=lambda pair: (-points[pair[0]], pair[0]))]


ASKS = re.compile(r"\b(explain|explains|explaining|explainer|difference between|teach (?:me|us|how)|facts? about|benefits? of|tips (?:for|on|to)|myths? about)\b|^\W*(?:how to|what (?:is|are)|why (?:do|does|is|are))\b|\b(?:how (?:do|does|is|are|can)|why (?:do|does|is|are))\b|समझा|क्या है|कैसे|क्यों|అంటే ఏమిటి|ఎలా|ఎందుకు|விவரி|எப்படி|ஏன்", re.I)

SCIENCE_CLAIM = re.compile(
    r"\b(tannins?|absorption|molecules?|wavelengths?|scattering|atmosphere|photons?|gravity|electrons?|atoms?|neurons?|"
    r"journal|clinical|study|research|who report|britannica|nasa|harvard|mit|percent|%|increases? .* risk|blocks? iron|reduces? .* absorption)\b",
    re.I,
)

GENERIC_OPENERS = (
    (re.compile(r"^\s*(once upon a time)\b", re.I), "generic fairy-tale opener"),
    (re.compile(r"^\s*(one day|long ago|a long time ago|many years ago)\b", re.I), "generic time-filler opener"),
    (re.compile(r"^\s*(do you know why|did you know|have you ever wondered|ever wondered)\b", re.I), "generic quiz/trivia opener"),
    (re.compile(r"^\s*(today (i|we)('ll| will| am going to)|in this video|let me tell you|i want to tell you)\b", re.I), "meta/announcement opener"),
    (re.compile(r"^\s*(hello|hi|hey)\s+(everyone|everybody|friends|guys|all)\b", re.I), "greeting opener"),
    (re.compile(r"^\s*(everyone thinks|everybody knows|people always|in today'?s world)\b", re.I), "broad generalization opener"),
)

# Only unambiguous fairy-tale openers per Indic script (never English word lists on Indic text).
INDIC_GENERIC_OPENERS = {
    "te": ((re.compile(r"^\s*(ఒకప్పుడు|చాలా\s+కాలం\s+క్రితం)"), "generic fairy-tale opener"),),
    "hi": ((re.compile(r"^\s*(एक\s+बार\s+की\s+बात\s+है|बहुत\s+साल\s+पहले)"), "generic fairy-tale opener"),),
    "ta": ((re.compile(r"^\s*(ஒரு\s+காலத்தில்|பல\s+ஆண்டுகளுக்கு\s+முன்பு)"), "generic fairy-tale opener"),),
}

FACT_CHECK = """You are a strict fact-checker for short educational stories.
Read the user's question/brief and the story lines. Check:
1. Does the story actually answer the core question accurately for the target age group?
2. Are all real-world claims scientifically true? (Metaphors must not be stated as literal false science.)
3. Is the key mechanism missing or replaced by vague poetry?

Answer with one JSON object:
{"answered": true, "accurate": true, "missing": ["concise missing concept"], "issues": [{"claim": "exact line or claim", "problem": "what is wrong or misleading", "fix": "short plain-language correction"}], "correction": "one short plain-language sentence that fixes the biggest gap or error"}"""


def factual_prompt(text, requested_genres=()):
    """True when the user brief explicitly asks to explain something or requests a factual genre."""
    s = str(text or "").strip()
    return bool((s and ASKS.search(s)) or any(g in FACTUAL for g in clean(requested_genres)))


def guard_genres(chosen_genres, user_idea="", requested_genres=()):
    """Prevent non-factual drama prompts from leaking into science/tech/ai genres."""
    cleaned = clean(chosen_genres)
    requested = set(clean(requested_genres))
    if requested or factual_prompt(user_idea, requested_genres):
        return cleaned
    kept = [g for g in cleaned if g not in FACTUAL or g in requested]
    return kept or ["emotional"]


def guard_facts(facts, user_idea="", requested_genres=()):
    """Remove unrequested science/medical facts on pure fiction prompts. Returns (kept, dropped)."""
    items = [f for f in (facts or []) if isinstance(f, dict) and f.get("claim")]
    if factual_prompt(user_idea, requested_genres):
        return items, []
    kept, dropped = [], []
    for f in items:
        claim = f"{f.get('claim') or ''} {f.get('check') or ''}"
        if SCIENCE_CLAIM.search(claim):
            dropped.append(f)
        else:
            kept.append(f)
    return kept, dropped


def _story_text(plan_or_concept):
    """Extract combined spoken/plot text from a plan or concept dict."""
    if not isinstance(plan_or_concept, dict):
        return str(plan_or_concept or "")
    parts = [str(plan_or_concept.get("plot") or ""), str(plan_or_concept.get("hook") or ""), str(plan_or_concept.get("answer") or "")]
    for scene in plan_or_concept.get("scenes") or []:
        if isinstance(scene, dict):
            parts.append(str(scene.get("say") or ""))
    return " ".join(p for p in parts if p).strip()


def fact_flags(plan_or_concept, context=None):
    """Fast deterministic factual sanity check for explainers (no hard-coded topic answers)."""
    ctx = context if isinstance(context, dict) else {}
    idea = str(ctx.get("idea") or ((plan_or_concept.get("idea") or {}).get("text") if isinstance(plan_or_concept, dict) and isinstance(plan_or_concept.get("idea"), dict) else "") or "")
    flags = []
    if explains({**ctx, "idea": idea}) and isinstance(plan_or_concept, dict):
        facts = plan_or_concept.get("facts")
        if facts is None and isinstance(plan_or_concept.get("idea"), dict):
            facts = plan_or_concept["idea"].get("facts")
        if not facts:
            flags.append("FACT. Explainer has no grounded factual claim in \"facts\".")
    return flags


def verify_facts(plan_or_concept, context=None, tell=lambda t: None, cancelled=lambda: False):
    """Verify factual accuracy of an explainer via a fast model plus local grounded-claim check."""
    ctx = context if isinstance(context, dict) else {}
    idea = str(ctx.get("idea") or ((plan_or_concept.get("idea") or {}).get("text") if isinstance(plan_or_concept, dict) and isinstance(plan_or_concept.get("idea"), dict) else "") or "")
    local_flags = fact_flags(plan_or_concept, ctx)
    payload = {
        "brief": idea,
        "story": _story_text(plan_or_concept),
        "facts": (plan_or_concept.get("facts") if isinstance(plan_or_concept, dict) else None) or ((plan_or_concept.get("idea") or {}).get("facts") if isinstance(plan_or_concept, dict) and isinstance(plan_or_concept.get("idea"), dict) else []),
    }
    tell("Checking facts")
    try:
        answer, _ = brains.ask(FACT_CHECK, json.dumps(payload, ensure_ascii=False), (), tell, cancelled, need="answered", craft=False)
    except StudioError:
        return {"ok": not local_flags, "answered": None if not local_flags else False, "accurate": None if not local_flags else False, "missing": local_flags, "issues": [], "correction": local_flags[0] if local_flags else "", "skipped": True}
    answered = bool(answer.get("answered"))
    accurate = bool(answer.get("accurate"))
    missing = [str(x).strip() for x in (answer.get("missing") or []) if str(x).strip()] + local_flags
    issues = [i for i in (answer.get("issues") or []) if isinstance(i, dict)]
    correction = str(answer.get("correction") or "").strip()
    return {"ok": answered and accurate and not missing and not issues, "answered": answered, "accurate": accurate, "missing": missing, "issues": issues, "correction": correction, "skipped": False}


def generic_hook(text, language="en"):
    """Return a reason string if a hook uses a generic/cliche opener, else None. Skips English word lists for Indic languages."""
    s = " ".join(str(text or "").split())
    if not s:
        return "empty hook"
    if language in INDIC_GENERIC_OPENERS:
        for pattern, reason in INDIC_GENERIC_OPENERS[language]:
            if pattern.search(s):
                return reason
        return None
    if language != "en" or re.search(r"[\u0900-\u0dff]", s):
        return None
    for pattern, reason in GENERIC_OPENERS:
        if pattern.search(s):
            return reason
    return None


def score_hook(hook, opening="", answer="", language="en"):
    """Score a hook option (hook, opening, answer). Never uses English word lists for Telugu, Hindi, or Tamil."""
    text = " ".join(str(hook or "").split())
    visual = " ".join(str(opening or "").split())
    ending = " ".join(str(answer or "").split())
    reasons = []
    score = 5
    bad = generic_hook(text, language=language)
    if bad:
        return {"hook": text, "opening": visual, "answer": ending, "score": 0, "rejected": True, "reasons": [bad]}
    words = text.split()
    if len(words) <= 9:
        score += 2
    elif len(words) <= 12:
        reasons.append("slightly long (>9 words)")
    else:
        score -= 3
        reasons.append("too long (>12 words)")
    english = language == "en" and not re.search(r"[\u0900-\u0dff]", text)
    if english:
        if "?" in text or re.search(r"\b(never|only|last|worst|lied|secret|missing|gone|still|left|every night|every morning|before|until)\b", text, re.I):
            score += 2
        else:
            reasons.append("weak tension or open question")
        if re.search(r"\b(i|my|me|he|she|we|his|her|dadi|amma|grandma|mother|father|boy|girl|son|daughter|doctor|teacher)\b", text, re.I):
            score += 1
    elif "?" in text:
        score += 1
    if visual and len(visual.split()) >= 4:
        score += 1
    else:
        reasons.append("missing concrete first visual")
    return {"hook": text, "opening": visual, "answer": ending, "score": max(0, min(10, score)), "rejected": False, "reasons": reasons}


def pick_hook(candidates, language="en"):
    """Evaluate hook candidates (strings or dicts with hook/opening/answer) and return the strongest non-generic pick."""
    scored = []
    for item in candidates or []:
        if isinstance(item, dict):
            scored.append(score_hook(item.get("hook"), item.get("opening"), item.get("answer"), language=language))
        else:
            scored.append(score_hook(item, "", "", language=language))
    if not scored:
        return {"hook": "", "opening": "", "answer": "", "score": 0, "rejected": True, "reasons": ["no candidates"], "candidates": []}
    viable = [c for c in scored if not c["rejected"]]
    pool = viable if viable else scored
    best = max(pool, key=lambda c: (c["score"], len(c["opening"]) > 0, -len(c["hook"].split())))
    return {**best, "candidates": scored}


def explains(context):
    """Does the brief want something explained? Then the story has to carry it."""
    genres = context.get("genres") or (context.get("concept") or {}).get("genre") or []
    return bool(ASKS.search(context.get("idea") or "") or any(g in FACTUAL for g in genres))


def tidy(item):
    """A story idea with nothing but the expected, short, plain fields."""
    text = lambda key, limit: " ".join(str(item.get(key) or "").split())[:limit]
    facts = [{"claim": " ".join(str(f.get("claim") or "").split())[:300], "check": " ".join(str(f.get("check") or "").split())[:200]} for f in item.get("facts") or [] if isinstance(f, dict) and f.get("claim")][:8] if isinstance(item.get("facts"), list) else []
    feelings = item.get("feelings") if isinstance(item.get("feelings"), list) else []
    return {"title": text("title", 80), "genre": clean(item.get("genre")), "hook": text("hook", 160), "opening": text("opening", 500), "plot": text("plot", 1500), "engine": text("engine", 500), "stakes": text("stakes", 240), "motif": text("motif", 200), "better": text("better", 300), "answer": text("answer", 400),
            "feelings": [str(f)[:30] for f in feelings[:5]], "facts": facts}


def brief(concept):
    """The chosen story as the brief for the director."""
    facts = "\nFacts it uses: " + json.dumps(concept["facts"], ensure_ascii=False) if concept["facts"] else ""
    extra = (f"What is at stake: {concept['stakes']}\n" if concept.get("stakes") else "") + (f"Recurring motif to pay off: {concept['motif']}\n" if concept.get("motif") else "")
    return (f"THE STORY TO TELL\nThis one was chosen. Keep its idea, its first line (you may sharpen it), its twist and its end.\nTitle: {concept['title']}\nFirst line: {concept['hook']}\nOpening picture: {concept['opening']}\nPlot: {concept['plot']}\n" + (f"What drives it: {concept['engine']}\n" if concept.get("engine") else "") + extra + (f"A stranger who read it said: {concept['better']}\n" if concept.get("better") else "") +
            f"How the promise is kept: {concept['answer']}\nFeelings in order: {', '.join(concept['feelings'])}{facts}")


VIEWER = """FIRST, LISTEN AS A STRANGER
You are watching this on your phone for the first time with NO backstory. Go through the lines in order and hear them spoken. In "leaves", name every line where you would swipe away or feel confused, with the reason in a few words: I do not understand who this is, I cannot tell what just happened, this skips why it matters, this sounds read from a script, too many ideas, nothing changed, it explains what I should feel, it teaches me something, I know how this ends.
Then write "retell": what happened, in one plain sentence. If that is hard, the story is not clear, and you make it simpler and clearer.
Now repair for CLARITY, NOT by gutting the script. Keep most story lines as complete, natural spoken sentences of 6 to 12 words in English, Telugu, Hindi, or Tamil.
NEVER delete WHO did WHAT, WHY it matters, or causal connectors ("because", "so", "but", "after", "when", "since").
NEVER turn complete sentences into cryptic, verbless fragments (bad: "Swollen hands.", "Made during unpaid night shifts.", "Today, he left."). Two or three lines of 1 to 4 words are welcome, above all at the turn and the end, as long as a stranger knows who and what is meant ("He ran." and "No duck." are good; "Swollen hands." is bad).
Cut filler words and stiff phrasing, and replace confusing leaps with plain everyday speech so a stranger watching once immediately understands what is literally happening in front of them.
Check every quoted character line: it must reveal character, advance the plot, or change a relationship — never merely describe what is already visible on screen, and never be artificial filler.
"shows" is what the picture shows with a line: make sure the words match what can actually be seen. Keep the words in quotation marks for the one who speaks them, and keep every word that stands after “On” in "shows", because the picture changes on it.
Look longest at the first line (would a stranger need to know more?) and at the last two (do they answer the first line, in simple clear words, so that nothing more needs to be said?).

"""
