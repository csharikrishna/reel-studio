"""What makes people stay: genres, story ideas, and a viewer who is easily bored.

First several ideas are invented and judged, then the best one is written. Holding attention here means a real
question, rising stakes and an honest answer. A hook that lies brings one view and loses the person."""
import json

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
1. ONE SMALL STORY. One character, one wish, one place, one feeling that grows. If you can take something out and the story still works, take it out. A clever fact, a second joke or a second idea makes it heavier, not better.
2. THE OPENING PICTURE is the strangest, tensest or most tender moment, already happening, understood in half a second without sound.
3. THE FIRST LINE has at most 8 plain words and opens a question about someone. What works: a clock ("I have one night to live."), a contradiction ("Every night, my grandmother sets two plates."), a confession, a threat to something we love, a normal thing that behaves wrongly. What fails: a greeting, a topic, a definition, a general truth, "Did you know".
4. THE SECOND AND THIRD LINE say in the simplest words who this is and what is going on. Nobody watches on if they have to think about it.
5. THEN ONE THING HAPPENS, and everything follows from it. Every few lines something changes: closer, worse, warmer, too late. Join with "but" and "so", never with "and then".
6. LEAVE ROOM. Say less than you know. After a line that hurts or warms, say nothing: the picture and the music carry it. The viewer must feel it before you go on.
7. THE TURN comes after about two thirds: something is lost, given, understood or suddenly funny. It was prepared by what we saw.
8. THE ENDING is the most important part. It is not a stop, a summary, a moral or a joke about the story. Build it in three small steps: the last thing that happens; a moment of quiet; then the first line comes back with a new meaning, in the fewest and simplest words of the whole film (first line "I have one night to live.", last line "I had one night. And I'm so glad it was hers."). After it, nothing is open, and one feeling stays.
The hook is a promise. Keep it, truthfully and completely."""

CLEAR = """HOW IT IS TOLD
Someone is telling this to one person, late in the evening. They are not reading. They remember it while they speak.
- One narrator from beginning to end ("narrator"): a person, an object or a witness with a reason to tell this. Say "I" where you can.
- Words a child of eight knows. Name things: "my mother", "the red bag", "Tuesday night". No riddles, no lines that sound deep and say nothing.
- Short sentences, mostly 3 to 9 words. One thought in each. Most scenes hold one or two of them.
- Speech, not writing: "And she stopped crying." "So I stayed." Sentences may begin with And, But and So. A repeated word is fine. Now and then a sentence breaks off or corrects itself.
- Never explain a feeling. "She held on to her teddy bear", not "she was very anxious".
- Someone who has heard it once can retell it in one sentence. Write that sentence in "retell" before you write the scenes.
- "tempo": "calm" for tender, sad, quiet or eerie stories (the voice takes its time and rests after every line), "natural" for most others, "brisk" only for fast comedy and offers.
- "acting": how THIS line is said, in English, 3 to 10 words for a voice actor: "almost a whisper, afraid", "smiling to herself", "matter of fact, hiding that it hurts". It must change from line to line the way the feeling changes. Never the same twice in a row.
- "pause": extra seconds of silence before the line, 0 to 1.8. Use it before the turn and before the last line, and nowhere else more than once.
- "effect": "riser" builds tension until the scene ends, "silence" stops the music for this line, "hit" is a deep hit and a jolt of the picture. For funny, eerie or loud stories, at most three. In a calm story leave it "" everywhere."""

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
        return f"GENRE\nChoose the genre, or mix two, that tells THIS subject best, and write them in \"genre\". An unexpected mix (dark + science, funny + business) is often the strongest.\n{known}"
    mixed = " Mix them for real: the subject comes from one, the tone from the other." if len(genres) > 1 else ""
    return f"GENRE: {' + '.join(genres)}.{mixed}\n" + "\n".join(f"- {key}: {GENRES[key][1]}" for key in genres)


def truth(genres):
    return FACTS if not genres or any(g in FACTUAL for g in genres) else FICTION


ROOM = """You are the writers' room of a studio whose short videos people watch to the end and send to friends. You invent stories, not advertisements and not lectures.

{hold}

YOUR TASK
Invent {count} stories for the brief. They must differ in who tells them, in the kind of opening and in the feeling at the end. The first idea that comes to mind is the one everybody has: throw it away.
Each one is so simple that a child could retell it, and has an ending that answers its first line. Each one can be shown in single still moments with a small camera move, needs no lip movement, no crowds and no famous people, and can be told by one voice.
Throw away every story that needs an explanation, carries more than one idea, or ends without being felt.
Then judge the rest as a bored person of 22 with the thumb on the screen: "stop" (do I stop?), "stay" (do I need to know the end?), "send" (whom do I send this to?), each from 1 to 10. Be harsh: 8 is rare. Choose the best.

Answer with one JSON object:
{{"concepts": [{{"title": "2 to 5 words", "genre": ["one or two of: {genres}"], "hook": "the first line, at most 9 words", "opening": "the first picture, in English", "plot": "the whole story in 3 to 5 plain sentences, with what changes everything", "answer": "the last two lines, word for word, and how they answer the first line", "feelings": ["two to four, in order, one growing out of the other"], "facts": [{{"claim": "a real-world claim it uses", "check": "where to check it"}}], "stop": 0, "stay": 0, "send": 0}}], "best": 1}}
Write title, hook and plot in {language}{mix}."""


def concepts(context, tell=lambda t: None, cancelled=lambda: False, images=(), count=6):
    """Invent and judge stories. Returns a list, best first."""
    from . import everyday
    from .plan import LANGUAGES
    language = context["language"]
    system = ROOM.format(hold=HOLD, count=count, genres=", ".join(GENRES), language=LANGUAGES[language], mix="" if language == "en" else ", as people talk today, with everyday English words in English letters")
    parts = [f"BRIEF\n{context['idea'] or ('Take the subject from the photos.' if context['photos'] else 'Free choice of subject. Take something ordinary that everyone has touched.')}", craft(context["genres"]), truth(context["genres"])]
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
    parts.append(everyday.rules(language, context["mix"]))
    tell("Inventing stories")
    answer, _ = brains.ask(system, "\n\n".join(parts), images, tell, cancelled, need="concepts")
    found = [c for c in answer["concepts"] if isinstance(c, dict) and str(c.get("hook") or "").strip() and str(c.get("plot") or "").strip()] if isinstance(answer["concepts"], list) else []
    if not found:
        raise StudioError("The language model returned no usable stories. Try again.")
    best = answer.get("best")
    first = found[best - 1] if isinstance(best, int) and 1 <= best <= len(found) else None

    def score(item):
        points = [item.get(k) for k in ("stop", "stay", "send")]
        return sum(p for p in points if isinstance(p, (int, float)))
    ranked = sorted(found, key=lambda item: (item is not first, -score(item)))
    return [tidy(item) for item in ranked]


def tidy(item):
    """A story idea with nothing but the expected, short, plain fields."""
    text = lambda key, limit: " ".join(str(item.get(key) or "").split())[:limit]
    facts = [{"claim": " ".join(str(f.get("claim") or "").split())[:300], "check": " ".join(str(f.get("check") or "").split())[:200]} for f in item.get("facts") or [] if isinstance(f, dict) and f.get("claim")][:8] if isinstance(item.get("facts"), list) else []
    feelings = item.get("feelings") if isinstance(item.get("feelings"), list) else []
    return {"title": text("title", 80), "genre": clean(item.get("genre")), "hook": text("hook", 160), "opening": text("opening", 500), "plot": text("plot", 1500), "answer": text("answer", 400),
            "feelings": [str(f)[:30] for f in feelings[:5]], "facts": facts}


def brief(concept):
    """The chosen story as the brief for the director."""
    facts = "\nFacts it uses: " + json.dumps(concept["facts"], ensure_ascii=False) if concept["facts"] else ""
    return (f"THE STORY TO TELL\nThis one was chosen. Keep its idea, its first line (you may sharpen it), its twist and its end.\nTitle: {concept['title']}\nFirst line: {concept['hook']}\nOpening picture: {concept['opening']}\nPlot: {concept['plot']}\n"
            f"How the promise is kept: {concept['answer']}\nFeelings in order: {', '.join(concept['feelings'])}{facts}")


VIEWER = """FIRST, LISTEN AS A STRANGER
You are in bed, phone in your hand, tired, thumb ready. Go through the lines in order and hear them spoken. In "leaves", name every line at which you would swipe away, with the reason in a few words: I do not understand who this is, this sounds read from a script, too many words, too many ideas, nothing changed, it explains what I should feel.
Then write "retell": what happened, in one plain sentence. If that is hard, the story is not clear, and you make it simpler.
Now repair. Most repairs are cuts: take out half sentences, adjectives, second ideas. Break long sentences into short ones. Use the words people use at home. Never add words to make a line prettier.
Look longest at the first line (would a stranger need to know more?) and at the last two (do they answer the first line, in the simplest words, so that nothing more needs to be said?).

"""
