"""The director: turns an idea into a complete plan.

A language model gets the brief, the brand, the photos (it can see them), craft rules and worked
examples. Its answer is checked by plain code. If something is wrong, it gets one chance to repair it."""
import json
import re

import cv2
import numpy as np

from . import brains, builder, continuity, dialogue, drama, everyday, packs, series as serial, stage, stage_guide, stories, voice
from .common import RUNTIME, SHAPES, StudioError, settings
from .motion import load_photo
from .plan import CAMERAS, EFFECTS, LANGUAGES, LOOKS, MUSIC, TEMPO

PACE = {"en": 2.5, "hi": 2.6, "te": 2.0, "ta": 1.95}  # spoken words per second in a short video


def pace_of(c):
    """Spoken words per second of video: a calm story leaves almost half of the time to the pictures."""
    return PACE[c["language"]] * TEMPO[c["tempo"]]["pace"]


SHOTS = ("wide", "medium", "close", "detail")

SYSTEM = """You are the writer, director and director of photography of short films for phones. People watch them to the end because they want to know what happens. You plan a video that a small production system then makes exactly as you describe: a voice speaks your lines, an image model paints your pictures, a video model animates them, captions and music are added. Nobody corrects your plan, so every field must work as written.

@@HOLD@@

@@CLEAR@@

TELLING IT IN PICTURES
Someone who watches without sound must still understand the story.
- "thread": one object, person or place that the eye can follow from the first to the last picture, and how it changes on the way.
- Each picture shows what the words do NOT say: the cause, the consequence, a face, a hand, a detail from before or after. Never just the noun that was spoken.
- The opening picture is the one you would put on a cinema poster. Something is already happening in it, and something in it is wrong, in danger or unexplained.
- "shot": motivated by dramatic purpose — never random alternation, never the same twice in a row, and never three identical shots in a row. Use wide to establish a new place or time shift, medium/two-shot for interaction, close/extreme for emotion, hooks, turns, and endings, and detail for something the viewer would have missed.
- Camera & eyeline: motivate low angle (authority, awe, triumph) and high angle (vulnerability, loneliness); keep consistent screen direction and eyelines across cuts; use camera moves with purpose (push_in for tension, pull_out for isolation/reveal, rise for hope, orbit for a turn). After an important line or reveal, cut to a listener reaction shot before moving on. Use "effect": "punch" only on the single biggest reveal word (at most once or twice in a video). Vary angles, lighting and locations when the story turns so it never feels stuck on one static backdrop.
- "cast": if the same person appears in several pictures, describe them once: age, build, face, hair, skin tone, exact clothes. Set "cast": true in those scenes and write "the same woman" there, without describing her again. Otherwise "cast" is "".

THE SPOKEN LINES ("say")
- Write the way someone tells it to one friend. Read it aloud in your head. Short words. Contractions. Then take out every word the ear does not miss.
- Vary the rhythm: a four-word line after a long one lands.
- Never use: "Are you tired of", "Look no further", "In today's world", "Unlock", "Elevate", "Game-changer", "Introducing", "Discover the", "Say goodbye to", exclamation marks, emojis, hashtags, or words like best, No. 1, guaranteed.
- Write numbers and abbreviations the way they are spoken.
- Telugu, Hindi and Tamil: think in the language, never translate from English. Write the everyday mix described under HOW THE LINES SHOULD SOUND. Use the respectful form of address.
- "strong": the one word in the line that carries its meaning, copied exactly. It is highlighted in the captions.
- "roman": the same line word for word in English letters, as people type on WhatsApp. For English lines leave it empty.

TRUTH
- About the brand: only facts from the brief or visible in the photos. Never invent its prices, numbers, years, awards, offers, customer quotes, ingredients or results.
- The brief says under FACTS or TRUE AND INVENTED what else may be made up.
- Never present an invented story as news, and never make a claim in the first line that the video does not keep.
- Health, money and legal topics: no promises of cures or results. Inform, and invite people to ask a professional.
- Do not put real, named people in pictures, and never present created people as the brand's own customers, staff or doctors.

THE PICTURES ("picture")
Written in English for an image model. 45 to 90 words, one still moment, in this order: shot size and angle; the subject with material, colour, age or texture; what is happening right now; the place with two or three real details; the light and its direction; lens and depth of field; mood. Name the people's region and clothing if the audience is local (for example a South Indian family in a Tirupati home), so it does not look like a foreign stock photo.
- The subject sits in the middle of the frame. The lower third stays simple, because captions go there. In scene 1, and in any scene with a title, the top quarter also stays simple (sky, wall, shadow, soft background), because the title goes there. Vertical framing.
- No text, signs, screens with words, logos, labels or watermarks in the picture. Words are added by the studio.
- Avoid what image models get wrong: many hands, crowds, mirrors, writing, complicated tools in use.
- "style" is one shared description of 25 to 50 words for the whole video: colours, light, lens, film feel. It is added to every picture, so all pictures look shot on the same day. Do not repeat it inside the pictures.

THE MOVEMENT ("motion")
For a video model that starts from the picture. One or two sentences, 15 to 40 words: one small, physically possible action of the subject, one natural detail in the surroundings (steam, cloth, leaves, light, hair), one slow camera move. Nothing new enters the frame. No cuts, no fast action, no transformation, no talking people.

REAL PHOTOS
Photos you receive are numbered. They show the real product, place or people, so they are the most valuable pictures in the video.
- "photo": the number, and "picture": "" shows the photo exactly as it is.
- "photo": the number, and a "picture" text creates a NEW picture around the same real subject. Say where it now stands and how it is lit, and write "the exact product from the reference photo" or "the exact place from the reference photo". Never describe a change to the product itself. Never do this with a photo of a person: show people as they are.
- "photo": null creates a completely new picture from the text.

THE SOUND ("sound")
In English, a few words: the quiet natural sounds of the place in the picture, for example "coffee dripping, a distant pressure cooker". No music and no voices.

VOICE STYLE ("voice_style")
One English sentence that directs the voice actor: who they are talking to, feeling, pace, where to lift or slow down.

Answer with one JSON object and nothing else."""
SYSTEM = SYSTEM.replace("@@HOLD@@", stories.HOLD).replace("@@CLEAR@@", stories.CLEAR)

SHAPE = """{
  "viewer": "who this is for and what they feel now",
  "genre": ["one or two of: emotional, funny, dark, mystery, science, tech, ai, business"],
  "retell": "the whole story in one plain sentence",
  "narrator": "who tells it, and why they care",
  "engine": "WHO wants WHAT today, BUT ..., SO ..., BUT ..., UNTIL ...",
  "question": "what the viewer needs to know after the first line, and in which scene they learn it",
  "hooks": ["three", "different", "first lines"],
  "facts": [{"claim": "every claim about the real world", "check": "where a person can check it"}],
  "seconds": 45,
  "thread": "what the eye follows, and how it changes",
  "cast": "",
  "title": "2 to 6 words shown big on the first scene, in {language}. Not the same words as the first line.",
  "look": "warm | clean | bold",
  "music": "tender | warm | upbeat | calm | tense | playful | curious",
  "voice": "female | male",
  "tempo": "calm | natural | brisk",
  "voice_style": "...",
  "style": "...",
  "scenes": [
    {"beat": "hook | build | quiet | turn | answer | last", "feeling": "one word", "acting": "how this line is said", "pause": 0, "effect": "", "say": "...", "roman": "...", "strong": "...", "title": "", "photo": null, "shot": "wide | medium | close | detail", "cast": false, "picture": "...", "motion": "...", "sound": "...", "camera": "push_in | pull_out | slide_left | slide_right | rise | orbit", "search": "3 plain English words to find stock footage"}
  ],
  "end": {"say": "one short spoken invitation, or empty when the brief asks for no closing card", "button": "what to do now, at most 5 words"},
  "post": {"caption": "Instagram caption in {language}, 2 to 4 short sentences, first sentence works alone", "hashtags": ["8 to 12, specific, without #"]}
}
Leave scene "title" empty ("") on all scenes after scene 1 unless the brief explicitly asks for an on-screen fact card."""

EXAMPLE = """EXAMPLE OF THE PICTURES (a small advertisement, English, no photos: learn how pictures, movement and sound are described)
Brief: Filter coffee powder from a small roaster. Roasted in small batches every morning. Home delivery in the city.
{"viewer": "someone at home who misses the coffee their grandmother made", "hooks": ["Your kitchen used to smell like this.", "That coffee powder is older than your milk.", "When did you last smell your coffee before tasting it?"], "seconds": 15, "thread": "The brass filter: alive, then forgotten behind a packet, then the reason beans are roasted again.", "cast": "", "title": "Roasted this morning", "look": "warm", "music": "warm", "voice": "female", "voice_style": "Talking quietly to a close friend across a kitchen table, unhurried and smiling, a small pause before the last words of each line.", "style": "Early morning in a South Indian home, low golden window light from the left, deep brown and brass tones with soft green, 50mm lens look, gentle film grain, natural skin and real wear on every surface.", "scenes": [
{"say": "Your kitchen used to smell like this.", "roman": "", "strong": "smell", "shot": "detail", "cast": false, "sound": "slow coffee drips, a soft hiss of steam", "title": "", "photo": null, "picture": "Extreme close-up at table height of dark coffee dripping through the lower chamber of an old brass South Indian filter, a single glossy drop about to fall, warm steam curling up past the dented rim, a blurred steel tumbler and folded cotton cloth behind it, low sun from the left catching the edge of the brass, very shallow depth of field, intimate and still.", "motion": "One drop swells and falls into the filter while thin steam curls upward. The light flickers softly on the brass. The camera pushes in very slowly.", "camera": "push_in", "search": "filter coffee brass"},
{"say": "Then coffee started coming in packets.", "roman": "", "strong": "packets", "shot": "medium", "cast": false, "sound": "a quiet room, one clock", "title": "", "photo": null, "picture": "Medium shot from slightly above of a tired kitchen shelf holding a plain folded foil packet closed with a rubber band, beside an empty steel tumbler, flat grey window light, dust in the air, faded green wall with one old nail, the packet in the upper half of the frame and bare wood below, a quiet and slightly lonely feeling, 35mm lens, deep focus.", "motion": "Dust drifts slowly through the grey light and the rubber band relaxes a little. The camera slides gently to the right.", "camera": "slide_right", "search": "old kitchen shelf"},
{"say": "We still roast ours every single morning.", "roman": "", "strong": "every", "shot": "close", "cast": false, "sound": "beans tumbling in an iron drum, a low fire", "title": "Small batches, every morning", "photo": null, "picture": "Close-up side view of dark coffee beans tumbling at the open mouth of a small iron roasting drum, a wisp of blue smoke rising, the edge of a worn wooden scoop on the left, warm fire glow from below mixed with cool dawn light from a doorway behind, 85mm lens, shallow depth of field, busy and alive but uncluttered below.", "motion": "The beans roll over each other as smoke rises and thins in the dawn light. The camera rises slowly.", "camera": "rise", "search": "coffee beans roasting"}
], "end": {"say": "Tell us your street. We will bring tomorrow's batch.", "button": "Message us to order"}, "post": {"caption": "...", "hashtags": ["..."]}}

WEAK, NEVER WRITE LIKE THIS
say: "Are you tired of boring coffee? Try our best premium quality coffee!" (a cliche, no picture in the mind, an empty claim)
picture: "A beautiful cup of coffee on a table, high quality, 4k, realistic" (no moment, no light, no place)
motion: "The cup spins, a man walks in and drinks it, then the shop appears" (three actions, new people, a change of place)"""


def _for_stage(text=""):
    """The same instructions for the 3D studio: forms instead of picture descriptions."""
    head, rest = SYSTEM.split("THE PICTURES (\"picture\")", 1)
    tail = rest[rest.index("VOICE STYLE (\"voice_style\")"):]
    head = head.replace("an image model paints your pictures, a video model animates them, captions", "a 3D studio builds and films your scenes, captions")
    lines = [line for line in head.split("\n") if not line.startswith(("- \"cast\":", "- \"shot\":", "- Do not put real, named"))]
    system = "\n".join(lines) + stage_guide.manual(text) + "\n\n" + tail
    top, scenes = SHAPE.split("  \"scenes\": [\n", 1)
    shape = top.replace("  \"cast\": \"\",\n", "  \"players\": {\"short name\": {\"type\": \"...\"}},\n  \"sets\": {\"place\": {\"wall\": \"...\"}},\n  \"wishes\": [],\n").replace("  \"style\": \"...\",\n", "") + "  \"scenes\": [\n" + stage_guide.FORM + "\n" + scenes[scenes.index("  ],"):]
    return system, shape


def small(image, side=768):
    scale = min(1.0, side / max(image.shape[:2]))
    image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else image
    return cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()


def system_for(c):
    return _for_stage(_subject(c))[0] if c["world"] == "3d" else SYSTEM


def _subject(c):
    """What the story is about, in words: with it the studio offers the fitting things of a large library first."""
    return f"{c['idea'][:600]} {(c.get('concept') or {}).get('plot', '')} {packs.words(c['pack']) if c.get('pack') else ''}"


def _wishes(answer, c, tell=lambda t: None, cancelled=lambda: False):
    """In a 3D story: find or build what is missing, before anything is checked."""
    if c["world"] == "3d":
        if c.get("series"):
            serial.dress(c["series"], answer)
        c.setdefault("granted", []).extend(n for n in builder.grant(answer, lambda text, part=0: tell(text), cancelled, may_build=c.get("built", 0) < 1) if n not in c.get("granted", []))
        c["built"] = c.get("built", 0) + 1


LONGEST, MOST = 90, 24  # seconds and scenes


def scene_count(seconds, photos=0, keep_photos=False, tempo=None):
    if tempo == "calm":
        count = max(3, min(MOST - 2, round((seconds - 2.5) / 4.8)))
    else:
        count = max(3, min(MOST - 2, round((seconds - 2) / 3.9)))
    return max(count, min(photos, 12)) if keep_photos else count


def prepare(idea, language="en", seconds=0, brand=None, photos=(), use="auto", can_create=True, can_change=True, wish="", study=None, mix="everyday", genres=(), closing=None, concept=None, tempo=None, world=None, pack=None, series=None):
    """Everything the director needs to know. Returns (context, request, photos and frames to look at).

    `photos` are files; `use` is as_is, new_scenes or auto. `study` describes a reference video. `genres` are names
    from stories.GENRES, `concept` is a story idea that was already chosen, `closing` says whether a card with the
    brand ends the video (None: only for business). `pack` is a trade from the folder packs, `series` a name from my-series.
    With seconds=0 the director decides how long the story needs."""
    genres = stories.clean(genres)
    auto, seconds = not seconds, seconds or (30 if genres == ["business"] else 45)
    idea = re.sub(r"[ \t]+", " ", idea or "").strip()[:4000]
    if not idea and not photos and not concept and not pack and not series and not [g for g in genres if g != "business"]:
        raise StudioError("Say in a few words what the video is about, choose a genre, or add photos.")
    brand = {k: v for k, v in (brand or {}).items() if v and k in ("name", "tagline", "contact")}
    resolved_tempo = tempo if tempo in TEMPO else stories.TEMPO_OF[genres[0]] if genres else "calm"
    count = scene_count(seconds, len(photos), use == "as_is", tempo=resolved_tempo)
    if study and study.get("cuts"):
        count = max(3, min(MOST - 2, round((seconds - 2) / min(max(study["cuts"], 2.2), 6))))
        count = max(count, min(len(photos), 12)) if use == "as_is" else count
    context = {"language": language, "mix": mix, "auto": auto, "photos": len(photos), "count": count, "seconds": seconds, "use": use, "can_create": can_create, "can_change": can_change,
               "facts": " ".join([idea, wish, *map(str, brand.values())]), "brand": brand, "idea": idea, "wish": wish, "genres": genres, "world": world if world in ("3d", "pictures") else "pictures", "tempo": resolved_tempo, "fixed_tempo": tempo in TEMPO, "closing": closing, "concept": stories.tidy(concept) if concept else None, "found": "", "study": study, "pack": pack or None, "series": series or None}
    images = [(f"Photo {n}", small(load_photo(p))) for n, p in enumerate(photos[:12], 1)]
    if study:
        images += [(f"Reference video, frame {n} of {len(study['frames'])}", small(f, 512)) for n, f in enumerate(study["frames"], 1)]
    return context, _brief(context), images


def direct(prepared, photos=(), tell=lambda t: None, cancelled=lambda: False):
    """Ask the language model for the plan. Returns (plan, notes)."""
    context, request, images = prepared
    brains.reset_counts()
    notes = []
    if not context["concept"] and len(context["idea"]) < 900:  # a long text usually is the story already
        try:
            context["concept"] = stories.concepts(context, tell, cancelled, images[:6])[0]
        except StudioError:
            pass  # the director can also invent alone
    request = _brief(context)  # it now also holds the chosen story and the facts that were found
    if context["concept"]:
        notes.append(f"Story: {context['concept']['title']}. {context['concept']['plot'][:400]}")
    tell("Writing the story")
    answer, who = brains.ask(system_for(context), request, images, tell, cancelled, craft=True)
    _settle_length(answer, context)
    _wishes(answer, context, tell, cancelled)
    fact_wrong = []
    fact_notes = []
    if stories.explains(context):
        checked = stories.verify_facts(answer, context, tell, cancelled)
        if checked.get("skipped"):
            notes.append("Check the facts before you post: automatic fact verification could not answer.")
        elif not checked.get("ok"):
            fact_wrong = _fact_findings(checked)
    before_repair = json.dumps(answer, ensure_ascii=False)
    answer, _ = _repair(answer, request, context, images, tell, cancelled, extra=fact_wrong)
    if stories.explains(context) and (fact_wrong or json.dumps(answer, ensure_ascii=False) != before_repair):
        rechecked = stories.verify_facts(answer, context, tell, cancelled)
        if rechecked.get("skipped"):
            if fact_wrong:
                fact_notes.append(f"Do not post before you correct this: {'; '.join(fact_wrong)}")
        elif not rechecked.get("ok"):
            left_facts = _fact_findings(rechecked)
            if left_facts:
                fact_notes.append(f"Do not post before you correct this: {'; '.join(left_facts)}")
    answer = polish(answer, context, tell, cancelled)
    answer = _add_dialogue(answer, context, tell, cancelled)
    answer = _fit_length(answer, context, tell, cancelled)
    answer = silent(answer, context, tell, cancelled)
    left = problems(answer, context)
    if context["auto"]:
        notes.append(f"The director chose about {context['seconds']} seconds for this story.")
    built_plan = _plan(answer, context, photos)
    req_counts = brains.counts()
    built_plan["idea"]["requests"] = req_counts
    return built_plan, [f"Directed by {who}."] + notes + fact_notes + context.get("granted", []) + _claims(answer) + _remarks(left)


def _fact_findings(checked):
    """Turn a verify_facts() result into actionable correction lines."""
    out = []
    for item in checked.get("missing") or []:
        out.append(f"FACT. Missing explanation: {item}")
    for issue in checked.get("issues") or []:
        if isinstance(issue, dict) and (issue.get("problem") or issue.get("fix")):
            out.append(f"FACT. {issue.get('claim') or 'Claim'}: {issue.get('problem') or ''} {issue.get('fix') or ''}".strip())
    if checked.get("correction") and not out:
        out.append(f"FACT. Fix: {checked['correction']}")
    elif checked.get("correction"):
        out.append(f"FACT. Correction: {checked['correction']}")
    return out


def _claims(answer):
    """Real-world claims in the script, for the person to check before posting."""
    facts = answer.get("facts") if isinstance(answer.get("facts"), list) else []
    return [f"Check before you post: {_cut(f.get('claim'), 220)}" + (f" ({_cut(f.get('check'), 120)})" if f.get("check") else "") for f in facts[:6] if isinstance(f, dict) and str(f.get("claim") or "").strip()]


def is_business(answer, c):
    genres = c["genres"] or stories.clean(answer.get("genre"))
    return "business" in genres


def _settle_length(answer, c):
    """When the director chose the length, the checks follow that choice."""
    scenes = answer.get("scenes")
    if not c["fixed_tempo"]:
        c["tempo"] = _pick(answer.get("tempo"), TEMPO, c["tempo"])
    if not c["auto"] or not isinstance(scenes, list):
        return
    try:
        seconds = int(float(answer.get("seconds") or 45))
    except (TypeError, ValueError):
        seconds = 45
    c["seconds"] = min(max(seconds, 20), LONGEST)
    c["count"] = min(max(len(scenes), scene_count(c["seconds"], tempo=c["tempo"]) - 2, 3), scene_count(c["seconds"], c["photos"], c["use"] == "as_is", tempo=c["tempo"]) + 3, MOST)


def polish(answer, c, tell=lambda t: None, cancelled=lambda: False):
    """A second pair of ears: a native dialogue writer goes through the lines. The better version stays."""
    scenes = [s for s in answer["scenes"] if isinstance(s, dict)]
    lines = [{"n": n, "beat": s.get("beat", ""), "say": s.get("say", ""), "who_speaks": s.get("speaker") or "narrator", "shows": drama.told(s) if c["world"] == "3d" else _cut(s.get("picture"), 140)} for n, s in enumerate(scenes, 1)]
    text = f"WHAT THE VIDEO IS ABOUT\n{c['idea'][:1500]}\n\nFOR WHOM\n{str(answer.get('viewer') or '')[:300]}\n\nTHE STORY\n{str(answer.get('retell') or '')[:400]}\n\nTOLD BY\n{str(answer.get('narrator') or '')[:200]}\n\nTITLE\n{answer.get('title')}\n\nLINES\n{json.dumps(lines, ensure_ascii=False)}\n\nINVITATION\n{(answer.get('end') or {}).get('say', '')}"
    tell("Watching it like a bored stranger")
    try:
        better, _ = brains.ask(stories.VIEWER + everyday.editor(c["language"], LANGUAGES[c["language"]], c["mix"]), text, (), tell, cancelled, need="lines", craft=True)
    except StudioError:
        return answer  # the lines are already usable
    fresh = json.loads(json.dumps(answer))
    fresh["scenes"] = [s for s in fresh["scenes"] if isinstance(s, dict)]
    new = {i.get("n"): i for i in better["lines"] if isinstance(i, dict)} if isinstance(better["lines"], list) else {}
    before = len(problems(answer, c))
    if isinstance(better.get("retell"), str) and better["retell"].strip():
        fresh["retell"] = better["retell"]
    total_before = sum(len(str(s.get("say") or "").split()) for s in fresh["scenes"])
    for number, scene in enumerate(fresh["scenes"], 1):
        line = new.get(number)
        if not line or not str(line.get("say") or "").strip():
            continue
        old_say = str(scene.get("say") or "")
        new_say = _calm(str(line["say"]))
        old_words = len(old_say.split())
        new_words = len(new_say.split())
        # Anti-gutting clarity guard: never chop a clear sentence into a cryptic fragment.
        if old_words and (new_words < 0.6 * old_words or (old_words >= 6 and new_words < 4)):
            continue
        if scene.get("speaker") and dialogue.QUOTE.search(old_say) and not dialogue.QUOTE.search(str(line["say"])):
            continue                                            # it would no longer be clear who says what
        old = dict(scene)
        scene.update(say=new_say, roman=str(line.get("roman") or ""), strong=str(line.get("strong") or ""))
        if len(problems(fresh, c)) > before:  # this line got worse: keep the first version
            scene.clear()
            scene.update(old)
    total_after = sum(len(str(s.get("say") or "").split()) for s in fresh["scenes"])
    if total_before > 0 and total_after < 0.75 * total_before:
        return answer  # polish gutted the script's clarity/length: keep the original draft
    for key, value in (("title", better.get("title")), ("end", better.get("end"))):
        if isinstance(value, str) and value.strip():
            old = json.loads(json.dumps(fresh.get(key)))
            fresh[key] = _calm(value) if key == "title" else {**(fresh.get("end") if isinstance(fresh.get("end"), dict) else {}), "say": _calm(value)}
            if len(problems(fresh, c)) > before:
                fresh[key] = old
    return fresh


WATCH = """You see the pictures of a short clay animation film, numbered in their order. There is no sound and no text. Say only what you can really see, do not be kind and do not guess what was meant.
Answer with one JSON object: {"seen": [{"n": 1, "seen": "who, doing what, feeling what, in at most 15 words"}], "story": "what you think happens, in two or three sentences", "lost": ["where you could not follow, or saw nothing new, with the number"]}"""

STAGE = """You are the director of this film. Somebody watched its pictures without the sound and told what they saw. Compare it with the story.
Where the pictures do not carry the line, where a feeling cannot be read in the face, or where two pictures say the same, stage the scene anew. Change only the "stage" of the scenes that need it, at most half of them, and leave the lines alone. Use only the words of the form below. A word in "on" must stand in that scene's line.

{manual}

Answer with one JSON object: {{"better": [{{"n": 3, "why": "a few words", "stage": {{...the complete form of this scene...}}}}]}}. If everything can be read, "better" is []."""


def silent(answer, c, tell=lambda t: None, cancelled=lambda: False):
    """Watch the film without sound: small pictures of all scenes go to a model that does not know the story. Where it
    does not understand them, the scenes are staged anew. Needs a model that can see, and costs a minute."""
    if c["world"] != "3d" or not settings()["review"] or not settings()["silent_test"]:
        return answer
    scenes = [s for s in answer["scenes"] if isinstance(s, dict)]
    cast = stage.players(answer.get("players"))[0]
    forms = {n: stage.form(s["stage"], cast)[0] for n, s in enumerate(scenes, 1) if isinstance(s.get("stage"), dict)}
    try:
        tell("Watching it without sound")
        pictures, _ = stage.stills(forms, cast, SHAPES["9:16"], RUNTIME / "looks", cancelled=cancelled)
        if len(pictures) < len(scenes) * 0.7:
            return answer
        shown = [(f"Picture {n}", pictures[n].read_bytes()) for n in sorted(pictures)]
        seen, _ = brains.ask(WATCH, "These are the pictures.", shown, tell, cancelled, need="seen", must_see=True)
        script = [{"n": n, "line": s.get("say"), "stage": s.get("stage")} for n, s in enumerate(scenes, 1)]
        text = f"THE STORY\n{answer.get('retell')}\n\nPLAYERS\n{json.dumps(answer.get('players'), ensure_ascii=False)}\n\nSCENES\n{json.dumps(script, ensure_ascii=False)}\n\nWHAT THE SILENT VIEWER SAW\n{json.dumps(seen, ensure_ascii=False)[:9000]}"
        better, _ = brains.ask(STAGE.format(manual=stage_guide.manual(_subject(c))), text, (), tell, cancelled, need="better", craft=True)
    except StudioError:
        return answer                                            # the film is complete without this test
    fresh = json.loads(json.dumps(answer))
    fresh["scenes"] = [s for s in fresh["scenes"] if isinstance(s, dict)]
    count = 0
    for item in better["better"][:len(scenes) // 2 + 1] if isinstance(better["better"], list) else ():
        if not isinstance(item, dict) or not isinstance(item.get("stage"), dict) or item.get("n") not in range(1, len(scenes) + 1):
            continue
        before, scene = len(problems(fresh, c)), fresh["scenes"][item["n"] - 1]
        old, scene["stage"] = scene["stage"], item["stage"]
        if len(problems(fresh, c)) > before:                     # not better after all
            scene["stage"] = old
        else:
            count += 1
    if count:
        c.setdefault("granted", []).append(f"Watched without sound: {count} scenes were staged more clearly.")
    return fresh


def _remarks(found):
    """The leftover problems that a person should know about, in words for a person."""
    remarks = []
    weak = [t for t in found if re.match(r"[A-Z]{3,9}\. ", t)]
    remarks += [f"The story could be stronger. {t}" for t in weak[:2]]
    for text in found:
        numbers = re.match(r"These numbers are not in the brief: (.+?)\.", text)
        if numbers:
            remarks.append(f"Please check: the script uses {numbers[1]}, which your brief does not mention.")
        elif "must be written in" in text:
            remarks.append(f"Please check: {text.split(':')[0].lower()} is not written in the chosen language.")
        elif "is not used" in text or "are not used" in text:
            remarks.append("Not every photo found a place in the story.")
    return remarks


def accept(prepared, text, photos=(), tell=lambda t: None, cancelled=lambda: False):
    """Use an answer that came from somewhere else: a chat window or a coding assistant."""
    context = prepared[0]
    answer = _tidy(brains.parse(text, "The answer"))
    if not isinstance(answer.get("scenes"), list) or not any(isinstance(s, dict) and str(s.get("say") or "").strip() for s in answer["scenes"]):
        raise StudioError("The answer has no scenes. Copy the complete answer, from the first { to the last }.")
    staged = any(isinstance(s, dict) and isinstance(s.get("stage"), dict) for s in answer["scenes"])
    context["world"] = "3d" if staged else "pictures"  # the answer decides, whatever was chosen in the app
    _settle_length(answer, context)
    _wishes(answer, context, tell, cancelled)
    return _plan(answer, context, photos), context.get("granted", []) + _remarks(problems(answer, context))


def _brief(c):
    idea, brand, wish, study = c["idea"], c["brand"], c["wish"], c["study"]
    pace = pace_of(c)
    words = round((c["seconds"] - 3) * pace)
    each = max(4, round(words / c["count"]))
    parts = [f"BRIEF\n{idea or ('Take the subject from the photos.' if c['photos'] else 'Free choice.')}"]
    parts.append("BRAND\n" + ("\n".join(f"{k}: {v}" for k, v in brand.items()) if brand else "No brand name was given. Do not make one up."))
    if wish:
        parts.append(f"WISHES FOR STYLE\n{wish[:1000]}")
    if c.get("series"):
        parts.append(serial.brief(c["series"]))
    if c.get("pack"):
        parts.append(packs.brief(c["pack"]))
    if c["concept"]:
        parts.append(stories.brief(c["concept"]))
    else:
        parts.append("Before you write, invent six different stories for this brief in your head, throw away the obvious one, and take the one a stranger would send to a friend.")
    if stories.explains(c):
        parts.append(stories.EXPLAIN)
    from . import learning
    learned = learning.brief()
    if learned:
        parts.append(learned)
    parts.append(stories.craft(c["genres"]))
    parts.append(stories.truth(c["genres"], c["idea"]))
    if c["found"]:
        parts.append(f"FOUND FACTS\n{c['found']}")
    card = c["closing"] if c["closing"] is not None else None if not c["genres"] else "business" in c["genres"]
    parts.append("CLOSING CARD\n" + ("A card with the brand follows the story. Write \"end\"." if card else "If you choose the genre business, a card with the brand follows and you write \"end\". Otherwise there is no card." if card is None
                                     else "There is no closing card. The last scene is the end of the film. Set \"end\" to {}. Do not ask people to follow, like, buy or call."))
    if c["auto"]:
        least = f" Every photo needs its own scene, so at least {min(c['photos'], 12)} scenes." if c["use"] == "as_is" and c["photos"] else ""
        length = ("You decide the length and write it in \"seconds\". A story needs room: 35 to 60 for most, up to 80 when the plot turns more than twice. An advertisement for a business: 25 to 40. Never under 20. Take the time to make people care, then cut every line that a stranger would not miss. "
                  f"One scene for every 4 to 5 seconds. Spoken words in total: at most {pace:.1f} for every second{'' if c['fixed_tempo'] else ' in this tempo (calm: ' + format(PACE[c['language']] * TEMPO['calm']['pace'], '.1f') + ', natural: ' + format(PACE[c['language']] * TEMPO['natural']['pace'], '.1f') + ', brisk: ' + format(PACE[c['language']], '.1f') + ')'}. Fewer is better.{least}")
    else:
        lo_words = max(20, round((c["seconds"] - 5) * 1.65))
        hi_words = max(lo_words + 12, round((c["seconds"] - 2) * 2.15))
        calm_note = f" Calm tempo uses longer pauses, so target about {lo_words} to {hi_words} spoken words in total using complete, clear sentences (never cryptic fragments)." if c["tempo"] == "calm" else ""
        length = f"Length: about {c['seconds']} seconds, the same number in \"seconds\". Exactly {c['count']} scenes. About {words} spoken words in total, around {each} per scene, never more than {max(each + 8, 16)} in one scene.{calm_note}"
    parts.append(f"FORMAT\nLanguage: {LANGUAGES[c['language']]}. {length}" + (f" Tempo: {c['tempo']}." if c["fixed_tempo"] else ""))
    if c["photos"]:
        how = {"as_is": "Show every photo exactly as it is (\"picture\": \"\"), each in its own scene, best one first or where it hits hardest.",
               "new_scenes": "Create new pictures around the real subject of the photos: set \"photo\" and write \"picture\". You may show one photo exactly as it is.",
               "auto": "Mix: show the strongest photos as they are, and create new pictures around the real subject where that tells the story better."}[c["use"]]
        if not c["can_change"]:
            how = "This computer cannot create new pictures from photos. A scene with a photo shows it exactly as it is (\"picture\": \"\")."
        parts.append(f"PHOTOS\n{c['photos']} photo(s) follow as Photo 1 to Photo {c['photos']}. {how}")
    if not c["can_create"] and c["world"] != "3d":
        parts.append("NO PICTURE MAKER\nNew pictures cannot be created now. " + ("Use every scene's \"photo\"." if c["photos"] else "Set \"photo\" to null, still write \"picture\", and give a precise \"search\" for stock footage."))
    if study:
        parts.append(f"REFERENCE VIDEO\nFrames from a video the person likes follow, in order. A shot there lasts about {study['cuts']:.1f} seconds. Learn its structure, framing, light, colours and pace, and use them for this brief. Never copy its people, products, words, logos or brand.")
    parts.append(everyday.rules(c["language"], c["mix"]))
    parts.append(stories.EXAMPLE)
    parts.append(stage_guide.example() if c["world"] == "3d" else EXAMPLE)
    parts.append("YOUR ANSWER HAS THIS FORM\n" + (_for_stage()[1] if c["world"] == "3d" else SHAPE).replace("{language}", LANGUAGES[c["language"]]))
    return "\n\n".join(parts)


# ------------------------------------------------------------------ checks

BANNED = re.compile(r"are you tired of|look no further|in today'?s world|\bunlock\b|\belevate\b|game.?changer|say goodbye|#\w|!|[\U0001F300-\U0001FAFF\u2600-\u27BF]", re.I)


FAREWELL = re.compile(r"(the moral|because in the end|never forget|follow (me|us|for)|subscribe|like and|share this|thanks for|what do you think|comment below)", re.I)
FLAT = re.compile(r"^\W*(hi\b|hello|hey guys|welcome|today (we|i)('ll| will| are| am)|did you know|in this (video|reel)|have you ever wondered|let me tell you|once upon a time|हेलो|नमस्ते|आज हम|क्या आप जानते|నమస్తే|నమస్కారం|ఈ వీడియో|ఈరోజు మనం|மக்களே|வணக்கம்|இன்னைக்கு நாம)", re.I)


def problems(answer, c):
    """Everything wrong with an answer, in words the model can act on."""
    found = []
    scenes = answer.get("scenes")
    if not isinstance(scenes, list) or not scenes or not all(isinstance(s, dict) for s in scenes):
        return ["\"scenes\" must be a list of scene objects."]
    if abs(len(scenes) - c["count"]) > (1 if c["count"] > 4 else 0):
        found.append(f"There are {len(scenes)} scenes. Give exactly {c['count']}.")
    if not all(str(answer.get(k) or "").strip() for k in ("title", "voice_style") + (() if c["world"] == "3d" else ("style",))):
        found.append("title, style and voice_style must not be empty." if c["world"] != "3d" else "title and voice_style must not be empty.")
    if len(str(answer.get("title") or "")) > 45:
        found.append("The title is too long for the screen. Use at most 6 short words.")
    longest = max(round((c["seconds"] - 3) * pace_of(c) / c["count"]) + 8, 15)
    used = []
    for n, scene in enumerate(scenes, 1):
        say, picture, motion = (str(scene.get(k) or "").strip() for k in ("say", "picture", "motion"))
        photo = scene.get("photo")
        if not say:
            found.append(f"Scene {n}: \"say\" is empty.")
        elif len(say.split()) > longest or len(say) > 300:
            found.append(f"Scene {n}: \"say\" has {len(say.split())} words. Use at most {longest}.")
        if BANNED.search(say):
            found.append(f"Scene {n}: \"say\" contains a cliche, an exclamation mark, an emoji or a hashtag. Write it like a person talking.")
        if say and everyday.wrong_script(say, c["language"], c["mix"]):
            found.append(f"Scene {n}: \"say\" must be written in {LANGUAGES[c['language']]} script, with only the English words in English letters.")
        for word, people_say in everyday.bookish(say, c["language"], c["mix"])[:3]:
            found.append(f"Scene {n}: \"{word}\" is a word from books. People say: {people_say}.")
        if n == 1 and len(say.split()) > 11:
            found.append("Scene 1: the first line is too long to stop anyone. Use at most 9 words.")
        if n == 1 and (FLAT.search(say) or stories.generic_hook(say, c["language"])):
            found.append("Scene 1: the first line is a greeting, a topic or a general truth. Begin in the middle of the trouble, with a question the viewer must see answered.")
        if c["world"] == "3d":
            continue
        shot = str(scene.get("shot") or "").strip().lower()
        if photo is None and shot in SHOTS and n > 1 and isinstance(scenes[n - 2], dict) and str(scenes[n - 2].get("shot") or "").strip().lower() == shot and scenes[n - 2].get("photo") is None:
            found.append(f"Scene {n}: the same shot size as before ({shot}). Change it, and the beginning of the picture description with it.")
        if photo is not None and (not isinstance(photo, int) or not 1 <= photo <= c["photos"]):
            found.append(f"Scene {n}: \"photo\" is {photo!r}, but " + (f"only photos 1 to {c['photos']} exist." if c["photos"] else "there are no photos. Use null."))
        elif photo is None and c["can_create"] and len(picture.split()) < 25:
            found.append(f"Scene {n}: \"picture\" is too thin. Describe shot, subject, moment, place, light and lens in 45 to 90 words.")
        elif photo is not None:
            used.append(photo)
            if picture and not c["can_change"]:
                found.append(f"Scene {n}: a photo can only be shown as it is here. Set \"picture\" to \"\".")
        if len(picture) > 1150 or len(motion) > 580:
            found.append(f"Scene {n}: \"picture\" or \"motion\" is too long.")
        if (picture or photo is not None) and not motion:
            found.append(f"Scene {n}: \"motion\" is empty.")
    if c["world"] == "3d":
        found += stage_guide.faults(answer)
        found += continuity.check_continuity(answer)[:3]
    spoken = sum(len(str(s.get("say") or "").split()) for s in scenes)
    room = (c["seconds"] - 3) * pace_of(c)
    if spoken > 1.25 * room:
        found.append(f"All lines together have {spoken} words. {c['seconds']} seconds hold about {round(room)}. The telling would feel rushed. Cut words, or a scene that nobody would miss.")
    if c["seconds"] >= 25 and len(scenes) >= 6:
        acting = [str(s.get("acting") or "").strip().lower() for s in scenes]
        if len(set(acting) - {""}) < 0.5 * len(scenes):
            found.append("The lines would all be spoken in the same way. Give every scene its own \"acting\": how this line is said, changing with the feeling.")
        sentences = [w for s in scenes for w in re.split(r"(?<=[.?!।…])\s+", str(s.get("say") or "").strip()) if w]
        if sentences and sum(len(w.split()) for w in sentences) / len(sentences) > (9.5 if c["language"] == "en" else 8):
            found.append("The sentences are too long for the ear. Break them up: mostly 3 to 9 words, one thought in each.")
        last = str(scenes[-1].get("say") or "")
        if len(last.split()) > 12:
            found.append("The last line is too long to be an ending. Say it in the fewest and simplest words, and let it answer the first line.")
        elif FAREWELL.search(last) and not is_business(answer, c):
            found.append("The last line is a moral, a summary or a request to the viewer. End inside the story: the first line comes back with a new meaning.")
    if stories.explains(c):
        found += stories.fact_flags(answer, c)
    if c["use"] != "as_is":
        found += drama.findings(answer, c["language"], is_business(answer, c))
    if not str(answer.get("retell") or "").strip():
        found.append("\"retell\" is empty. If the story cannot be told in one plain sentence, it is not clear yet.")
    if c["world"] != "3d" and not str(answer.get("thread") or "").strip():
        found.append("\"thread\" is empty. Name the object, person or place that the eye follows through the pictures.")
    if c["photos"] and c["use"] != "new_scenes" and c["count"] >= c["photos"]:
        missing = [str(p) for p in range(1, c["photos"] + 1) if p not in used]
        if missing:
            found.append(f"Photo {', '.join(missing)} is not used. Use every photo at least once.")
    elif c["photos"] and not used:
        found.append("The photos are not used at all.")
    said = " ".join([str(s.get("say") or "") + " " + str(s.get("title") or "") for s in scenes] + [str(answer.get("title") or ""), str((answer.get("end") or {}).get("say") or "")])
    # In a story, numbers may be invented. About a business they may not, and claims about the world stand in "facts".
    invented = sorted(_numbers(said) - _numbers(c["facts"]) - _numbers(json.dumps(answer.get("facts") or "", ensure_ascii=False))) if is_business(answer, c) else []
    if invented:
        found.append(f"These numbers are not in the brief: {', '.join(invented)}. Remove them, do not invent facts.")
    return found


def _digits(text):
    return "".join(str(ord(ch) - ord(z)) if (z := next((b for b in "౦०௦" if ord(b) <= ord(ch) <= ord(b) + 9), None)) else ch for ch in text)


def _repair(answer, request, c, images, tell, cancelled, again=True, extra=()):
    """Ask once for a corrected version (and once more if needed), keeping whichever version is better."""
    answer = _tidy(answer)
    base_wrong = problems(answer, c)
    extra_list = list(extra or ())
    wrong = base_wrong + extra_list
    if not wrong:
        return answer, []
    tell("Improving the plan")
    ask = f"{request}\n\nYOU ANSWERED\n{json.dumps(answer, ensure_ascii=False)}\n\nCORRECT THESE POINTS\n- " + "\n- ".join(wrong) + "\n\nKeep everything that was good. Answer with the complete corrected JSON object."
    try:
        better = _tidy(brains.ask(system_for(c), ask, images, tell, cancelled, craft=True)[0])
        _settle_length(better, c)
        _wishes(better, c, tell, cancelled)
        remaining = problems(better, c)
        # Never accept a repair that makes the plot worse by more than one finding.
        plot_ok = len(remaining) <= len(base_wrong) + 1
        improved = len(remaining) + len(extra_list) < len(wrong) or (extra_list and plot_ok and json.dumps(better, ensure_ascii=False) != json.dumps(answer, ensure_ascii=False))
        if plot_ok and (len(remaining) < len(base_wrong) or improved):
            answer, base_wrong = better, remaining
            if again and len(base_wrong) > 2:                    # it helps, so once more (still carrying fact findings)
                return _repair(answer, request, c, images, tell, cancelled, again=False, extra=extra_list)
    except StudioError:
        pass  # the first version is still usable
    if not isinstance(answer.get("scenes"), list) or not any(str(s.get("say") or "").strip() for s in answer["scenes"] if isinstance(s, dict)):
        raise StudioError("The language model did not return a usable plan. Try again, or choose another model in Settings.")
    return answer, base_wrong


def _tidy(answer):
    """Fix what needs no judgement: list wrappers, number words, stray marks."""
    answer = answer.get("plan", answer) if isinstance(answer.get("plan"), dict) else answer
    for scene in answer.get("scenes") if isinstance(answer.get("scenes"), list) else []:
        if not isinstance(scene, dict):
            continue
        photo = scene.get("photo")
        if isinstance(photo, str):
            number = re.search(r"\d+", photo)
            scene["photo"] = int(number[0]) if number else None
        elif isinstance(photo, list):
            scene["photo"] = next((p for p in photo if isinstance(p, int)), None)
        elif isinstance(photo, bool) or photo == 0:
            scene["photo"] = None
        if isinstance(scene.get("say"), str):
            scene["say"] = _calm(scene["say"])
    return answer


def _calm(text):
    """No quotes around the line and no exclamation marks, which make voices shout."""
    text = text.strip()
    if re.fullmatch(r'["“][^"“”]*["”]?|[^"“”]*["”]', text):         # around the whole line; inside, they say who speaks
        text = text.strip('"“”')
    text = re.sub(r"\.{3,}", "…", text).replace("!", ".")
    return re.sub(r"([.?…।])\.+", r"\1", text)


def _cut(text, limit):
    """Shorten to whole sentences or words, never in the middle of a word."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(text) <= limit:
        return text
    short = text[:limit].rsplit(" ", 1)[0]
    stop = max(short.rfind(m) for m in ".?।,;")
    return short[:stop + 1].rstrip(",;") if stop > limit * 0.55 else short


def _pick(value, allowed, default):
    word = str(value or "").split("|")[0].strip().lower()
    return word if word in allowed else default


def _caption_parts(scene, say, language):
    """The word to highlight and the line in English letters, only if they really belong to the line."""
    strong, roman = _cut(scene.get("strong"), 40), _cut(scene.get("roman"), 320)
    plain = lambda t: re.sub(r"[^\w\u0900-\u0dff]", "", t.lower())
    if plain(strong) not in [plain(w) for w in say.split()]:
        strong = ""
    if language == "en" or re.search(r"[\u0900-\u0dff]", roman):
        roman = ""
    return {"strong": strong, "roman": roman}


def _pause(value):
    try:
        return round(min(max(float(value or 0), 0.0), 1.8), 2)
    except (TypeError, ValueError):
        return 0.0


_TYPE_ALIASES = {"grandmother": "grandma", "nani": "grandma", "dadi": "grandma", "ammamma": "grandma", "nayanamma": "grandma", "grandfather": "grandpa", "nana": "grandpa", "dada": "grandpa", "thatha": "grandpa"}
_NOT_PLAYER_HEAD = re.compile(r"\b(of|about|for|watching|who|both|and|storyteller|narrator|voice|witness|observer|stranger|somebody|someone|unseen|omniscient)\b", re.I)


def _teller(answer, cast):
    """The player whose voice is the narrator's, when the narrator IS one of them.

    Honours explicit `narrator_is` first; otherwise matches only the head subject phrase of `narrator`
    (e.g. "the boy himself", "the tea seller", "the grandmother, years later"). Mentions in clauses
    like "a neighbour who watches the boy" or "an old friend of grandma" return ""."""
    if not cast:
        return ""
    explicit = re.sub(r"[^\w]+", "_", str(answer.get("narrator_is") or "")).strip("_").lower()
    if explicit in cast:
        return explicit
    text = str(answer.get("narrator") or "").strip().lower()
    if not text:
        return ""
    # Keep only the head noun phrase before commas or subordinate/participial clauses.
    head = re.split(r"[,;:.—–()]|\b(?:who|that|which|remembering|reflecting|looking|talking|telling|speaking|watching|recalling|confessing|sitting|standing|waiting|thinking|years later|long after)\b", text, maxsplit=1)[0].strip()
    if not head or _NOT_PLAYER_HEAD.search(head):
        return ""
    words = [w for w in re.findall(r"[a-z0-9_]+", head) if w not in ("the", "a", "an", "this", "himself", "herself", "itself", "themselves")]
    if not words:
        return ""
    candidates = {w for w in words} | {_TYPE_ALIASES[w] for w in words if w in _TYPE_ALIASES}
    # Prefer matching the actual head noun (last word of the subject phrase) or full phrase.
    last = words[-1]
    last_forms = {last, _TYPE_ALIASES.get(last, last)}
    key_hits = [k for k in cast if k.replace("_", " ") == " ".join(words) or k in last_forms]
    if len(key_hits) == 1:
        return key_hits[0]
    if len(key_hits) > 1:
        return ""
    type_hits = [k for k, look in cast.items() if str((look or {}).get("type") or "").replace("_", " ").strip().lower() in last_forms or str((look or {}).get("type") or "").strip().lower() in candidates and last in (str((look or {}).get("type") or "").split("_"))]
    return type_hits[0] if len(type_hits) == 1 else ""


def _estimate_seconds(answer, c):
    """Approximate finished duration in seconds from word count, pauses, and tempo rests."""
    scenes = [s for s in answer.get("scenes") or [] if isinstance(s, dict)]
    if not scenes:
        return 0.0
    pace = max(pace_of(c), 0.5)
    tempo = TEMPO[c["tempo"]]
    total = 0.0
    for s in scenes:
        words = len(str(s.get("say") or "").split())
        total += words / pace + _pause(s.get("pause")) + tempo["lead"] + tempo["rest"]
    return total


def _present_in_scene(scene):
    """Return lowercase list of character names actually present in a scene's `stage.people`."""
    form = scene.get("stage") if isinstance(scene.get("stage"), dict) else {}
    out = []
    for p in (form.get("people") or []):
        if isinstance(p, dict) and p.get("who"):
            who = str(p["who"]).strip().lower()
            if who and who not in out:
                out.append(who)
    return out


def _add_dialogue(answer, c, tell=lambda t: None, cancelled=lambda: False):
    """When two characters meet and 0 lines are spoken by a non-narrator, ask once for 2 short lines.

    Only assigns dialogue to characters ALREADY present in that scene's `stage.people` — never
    invents unintroduced characters, never assigns off-screen speakers, and never adds filler."""
    if c["world"] != "3d":
        return answer
    cast = stage.players(answer.get("players"))[0]
    scenes = [s for s in answer.get("scenes") or [] if isinstance(s, dict)]
    if len(cast) < 2:
        return answer
    narrator = _teller(answer, cast)
    meetings = [n for n, s in enumerate(scenes, 1) if len(_present_in_scene(s)) >= 2]
    if len(meetings) < 2:
        return answer
    non_narr = sum(1 for s in scenes if (sp := str(s.get("speaker") or "").strip().lower()) in cast and sp != narrator)
    if non_narr > 0:
        return answer
    other = [n for n in cast if n != narrator]
    if not other:
        return answer
    # Only offer scenes where a non-narrator cast member is actually on screen.
    eligible = []
    for n, s in enumerate(scenes, 1):
        present_other = [p for p in _present_in_scene(s) if p in cast and p != narrator]
        if present_other:
            eligible.append({"n": n, "say": s.get("say"), "present": present_other})
    if not eligible:
        return answer
    tell("Adding character dialogue")
    prompt = (
        f"Pick up to two scenes below and rewrite them so a character ALREADY PRESENT in that scene "
        f"({', '.join(other)}) speaks one short, natural line in quotation marks that advances the story or reveals character. "
        f"NEVER invent new characters and NEVER assign a speaker not listed in that scene's 'present' list. "
        f"Return JSON: {{\"lines\": [{{\"n\": {eligible[0]['n']}, \"speaker\": \"{eligible[0]['present'][0]}\", \"say\": \"...\"}}]}}.\n\n"
        f"SCENES\n{json.dumps(eligible, ensure_ascii=False)}"
    )
    try:
        reply, _ = brains.ask("You add up to two natural spoken lines for an on-screen supporting character. Answer JSON only.", prompt, (), tell, cancelled, need="lines", craft=False)
    except StudioError:
        return answer
    fresh = json.loads(json.dumps(answer))
    fresh_scenes = [s for s in fresh.get("scenes") or [] if isinstance(s, dict)]
    for item in (reply.get("lines") or [])[:2]:
        if not isinstance(item, dict):
            continue
        idx = item.get("n")
        spk = str(item.get("speaker") or "").strip().lower()
        say = _calm(str(item.get("say") or "").strip())
        if not (isinstance(idx, int) and 1 <= idx <= len(fresh_scenes) and spk in cast and spk != narrator and say):
            continue
        target = fresh_scenes[idx - 1]
        present_here = _present_in_scene(target)
        if spk not in present_here:
            continue  # reject off-screen or unintroduced speaker assignment
        old_spk, old_say = target.get("speaker", ""), target.get("say", "")
        target["speaker"] = spk
        target["say"] = say
        bad = drama.dialogue_context_issues(target, speaker=spk, cast=cast, language=c["language"])
        if bad:
            target["speaker"], target["say"] = old_spk, old_say
    return fresh


def _fit_length(answer, c, tell=lambda t: None, cancelled=lambda: False):
    """Audio/pause-aware length fit: adjusts optional pauses BEFORE ever considering cutting a scene.

    Never cuts a necessary plot beat (hook, turn/climax, or ending) solely from a word-count estimate.
    When `studio.timing.reconcile_timing` exists, delegates timing adjustment guidance safely."""
    if c.get("auto") or c.get("world") != "3d":
        return answer
    scenes = [s for s in answer.get("scenes") or [] if isinstance(s, dict)]
    if len(scenes) < 3:
        return answer
    est = _estimate_seconds(answer, c)
    diff = est - c["seconds"]
    if abs(diff) <= 4.0:
        return answer
    fresh = json.loads(json.dumps(answer))
    fresh_scenes = [s for s in fresh["scenes"] if isinstance(s, dict)]
    if diff < -4.0:
        tell("Adding one scene for length")
        prompt = f"The story is about {est:.0f}s but needs about {c['seconds']}s. Write ONE clear connecting scene (JSON: {{\"scene\": {{...}}}}) matching the existing players and places.\n\nPLAYERS\n{json.dumps(fresh.get('players'), ensure_ascii=False)}\n\nSCENES\n{json.dumps(fresh_scenes, ensure_ascii=False)}"
        try:
            reply, _ = brains.ask("You add one clear story scene that fits between existing scenes. Answer JSON only.", prompt, (), tell, cancelled, need="scene", craft=False)
            new_scene = reply.get("scene")
            if isinstance(new_scene, dict) and str(new_scene.get("say") or "").strip():
                fresh_scenes.insert(max(len(fresh_scenes) - 1, 1), new_scene)
                fresh["scenes"] = fresh_scenes
        except StudioError:
            return answer
        return fresh
    # Over target: FIRST try audio-aware pause/rest trimming via studio.timing before cutting any scene.
    reconciled = False
    try:
        from . import timing as _timing
        pace = max(pace_of(c), 0.5)
        tempo = TEMPO[c["tempo"]]
        approx_durs = [len(str(s.get("say") or "").split()) / pace for s in fresh_scenes]
        rec = _timing.reconcile_timing(fresh_scenes, approx_durs, c["seconds"], tempo=c["tempo"])
        if isinstance(rec, dict):
            fresh_scenes = _timing.apply_reconciliation(fresh_scenes, rec)
            fresh["scenes"] = fresh_scenes
            reconciled = True
    except Exception as exc:
        c.setdefault("granted", []).append(f"Pre-TTS timing estimate fallback: {exc}")
    if not reconciled:
        for idx, s in enumerate(fresh_scenes):
            p = _pause(s.get("pause"))
            if p > 0.0:
                s["pause"] = round(max(0.0, p - 0.35), 2)
    est_after = _estimate_seconds(fresh, c)
    if est_after - c["seconds"] <= 4.0:
        return fresh
    # Identify genuinely unprotected middle scenes using the authoritative timing protection rule.
    from . import timing as _timing
    optional_indices = [
        i + 1 for i, s in enumerate(fresh_scenes)
        if 1 <= i <= len(fresh_scenes) - 2 and not _timing._is_protected_scene(i, len(fresh_scenes), s)
    ]
    if not optional_indices:
        c.setdefault("granted", []).append(
            f"Length conflict: estimated {est_after:.0f}s vs target {c['seconds']}s, but every scene is a protected story beat; kept all scenes intact."
        )
        return fresh
    # Only ask to cut an optional middle scene if trimming optional pauses still leaves it > 4s over target.
    tell("Tightening one optional scene for length")
    prompt = (
        f"The story is about {est_after:.0f}s even after trimming optional pauses, and needs about {c['seconds']}s. "
        f"If one of these optional middle scenes ({', '.join(map(str, optional_indices))}) is genuinely redundant, return {{\"cut\": N}}. "
        f"If EVERY scene is a necessary plot beat, return {{\"cut\": null}} so nothing essential is lost."
    )
    try:
        reply, _ = brains.ask("You tighten a short film without ever cutting a necessary plot beat. Answer JSON only.", prompt, (), tell, cancelled, need="cut", craft=False)
        cut_n = reply.get("cut")
        if isinstance(cut_n, int) and cut_n in optional_indices:
            del fresh_scenes[cut_n - 1]
            fresh["scenes"] = fresh_scenes
    except StudioError:
        return fresh
    return fresh


_ALT_COLOURS = ("blue", "maroon", "teal", "orange", "green", "brown", "yellow", "purple", "grey")
_ALT_CLOTHES = ("shirt", "kurta", "jacket", "tshirt", "waistcoat", "hoodie")
_LIT_SOURCES = {"lamp", "candle", "diya", "bulb", "lantern", "phone", "tv", "laptop"}


def _diversify_cast(cast):
    """Ensure two human players of the same type always differ in colour AND clothes/hair."""
    seen = {}
    for name, look in cast.items():
        ptype = look.get("type")
        if ptype not in stage.PEOPLE:
            continue
        if ptype not in seen:
            seen[ptype] = [look]
            continue
        used_cols = {l.get("colour") or "blue" for l in seen[ptype]}
        used_cloth = {l.get("clothes") or "" for l in seen[ptype]}
        if not look.get("colour") or look.get("colour") in used_cols:
            look["colour"] = next((col for col in _ALT_COLOURS if col not in used_cols), "maroon")
        if all(look.get(k) == prev.get(k) for k in ("clothes", "hair_style", "hair") for prev in seen[ptype]):
            look["clothes"] = next((cl for cl in _ALT_CLOTHES if cl not in used_cloth), "kurta")
        seen[ptype].append(look)
    return cast


def _fix_dark_closeup(form):
    """Convert dim light='dark' close-ups without a visible light source to 'lamp'."""
    if not isinstance(form, dict):
        return form
    if form.get("shot") in ("close", "extreme") and form.get("light") == "dark":
        sources = {str(t.get("what") or "").lower() for t in form.get("things") or [] if isinstance(t, dict)}
        sources |= {str(p.get("holds") or "").lower() for p in form.get("people") or [] if isinstance(p, dict) and p.get("holds")}
        if not (sources & _LIT_SOURCES):
            form["light"] = "lamp"
    return form


def _dedupe_held_things(form):
    """Never duplicate a prop in `things` when a character in the same scene already `holds` it."""
    if not isinstance(form, dict):
        return form
    held = {str(p.get("holds") or "").strip().lower() for p in form.get("people") or [] if isinstance(p, dict) and p.get("holds")}
    if held and isinstance(form.get("things"), list):
        form["things"] = [t for t in form["things"] if not (isinstance(t, dict) and str(t.get("what") or "").strip().lower() in held)]
    return form


def _plan(answer, c, photos):
    scenes, cast = [], _diversify_cast(stage.players(answer.get("players"))[0]) if c["world"] == "3d" else {}
    for scene in answer["scenes"][:MOST]:
        if not isinstance(scene, dict):
            continue
        number = scene.get("photo")
        photo = str(photos[number - 1]) if isinstance(number, int) and 1 <= number <= len(photos) else None
        picture = _cut(scene.get("picture"), 1150)
        if photo and not c["can_change"]:
            picture = ""
        entry = {"say": _cut(scene.get("say"), 300), "title": _cut(scene.get("title"), 48), "picture": picture, "motion": _cut(scene.get("motion"), 580),
                 "camera": _pick(scene.get("camera"), CAMERAS, "auto"), "search": _cut(scene.get("search"), 70), "sound": _cut(scene.get("sound"), 150), "cast": scene.get("cast") is True,
                 "pause": _pause(scene.get("pause")), "effect": _pick(scene.get("effect"), EFFECTS, "") if c["tempo"] != "calm" or scene.get("effect") == "silence" else "", "acting": _cut(scene.get("acting"), 115)}
        entry.update(_caption_parts(scene, entry["say"], c["language"]))
        if photo:
            entry.update({"references": [photo]} if picture else {"media": photo})
        elif c["world"] == "3d":
            built_stage = _fix_dark_closeup(_dedupe_held_things(stage.form(scene.get("stage") or {}, cast)[0]))
            entry.update(picture="", motion="", search="", speaker=_speaker(scene, cast), stage=built_stage)
        if entry["say"] or entry["title"]:
            scenes.append(entry)
    allow_mid_titles = bool(c.get("allow_scene_titles"))
    for idx, entry in enumerate(scenes):
        if idx == 0:
            entry["title"] = _cut(answer.get("title"), 48)
        elif not allow_mid_titles:
            entry["title"] = ""
    end, brand, post = answer.get("end") or {}, c["brand"], answer.get("post") or {}
    genres = c["genres"] or stories.clean(answer.get("genre")) or (c["concept"] or {}).get("genre") or []
    genres = stories.guard_genres(genres, c["idea"], c["genres"])
    if not (c["closing"] if c["closing"] is not None else "business" in genres):
        end = None  # a story ends with its last line
    tags = [re.sub(r"[#\s]", "", str(t)) for t in post.get("hashtags") or []] if isinstance(post, dict) else []
    narrator_name = _teller(answer, cast)
    engine_text = _cut(answer.get("engine"), 300)
    retell_text = _cut(answer.get("retell"), 400)
    raw_facts = [f for f in answer.get("facts") or [] if isinstance(f, dict)][:8] if isinstance(answer.get("facts"), list) else []
    kept_facts, _ = stories.guard_facts(raw_facts, c["idea"], c["genres"])
    plan = {
        "title": _cut(answer.get("title"), 100) or "My video", "idea": {"text": c["idea"], "seconds": c["seconds"], "chosen": c["auto"], "genre": genres, "story": retell_text, "narrator": _cut(answer.get("narrator"), 200), "facts": kept_facts, "thread": _cut(answer.get("thread"), 300), **({"joke": _cut(answer.get("joke"), 200)} if c.get("series") and answer.get("joke") else {})}, "mix": c["mix"],
        "cast": _cut(answer.get("cast"), 400), "language": c["language"],
        "look": _pick(answer.get("look"), LOOKS, "warm"), "music": _pick(answer.get("music"), MUSIC, stories.GENRES[genres[-1]][2] if genres else "warm"),
        "voice": "auto-male" if _pick(answer.get("voice"), ("male", "female"), "female") == "male" else "auto", "voice_style": _cut(answer.get("voice_style"), 290), "tempo": c["tempo"],
        **({"players": cast} if cast else {}),
        **({"narrator": narrator_name} if narrator_name else {}),
        **({"engine": engine_text} if engine_text else {}),
        **({"retell": retell_text} if retell_text else {}),
        **({"sets": answer["sets"]} if c["world"] == "3d" and isinstance(answer.get("sets"), dict) else {}),
        "style": _cut(answer.get("style"), 680), "scenes": scenes,
        "end": {"say": _cut(end.get("say"), 190), "title": brand.get("name", ""), "button": brand.get("contact") or _cut(end.get("button"), 40)} if isinstance(end, dict) else {},
        "post": {"caption": str(post.get("caption") or "").strip()[:2000], "hashtags": [t for t in tags if t][:15]} if isinstance(post, dict) else {},
    }
    if c["world"] == "3d":
        stage.vary(plan)
        if c.get("series"):
            plan["series"] = serial.name_of(c["series"])
        # Wire structured directing cards into scene camera choices where the writer left them "auto".
        try:
            pkg = continuity.annotate_direction(plan)
            for scene, card in zip(plan["scenes"], pkg["cards"]):
                if scene.get("camera") in ("", "auto", None) and card.get("camera", {}).get("move") in CAMERAS:
                    scene["camera"] = card["camera"]["move"]
            if pkg.get("issues"):
                plan.setdefault("idea", {}).setdefault("notes", [])
                for issue in pkg["issues"][:3]:
                    note = f"Continuity: {issue}"
                    if note not in plan["idea"]["notes"]:
                        plan["idea"]["notes"].append(note)
        except Exception as exc:
            plan.setdefault("idea", {}).setdefault("notes", []).append(f"Direction card annotation skipped: {exc}")
    return plan


# ----------------------------------------------------------------- changes

CHANGE = """The person has a finished plan and wants a change. Change what they ask for and what must follow from it. Copy everything else exactly, letter by letter: unchanged scenes keep their finished pictures, clips and voice, changed ones are made again.
Every scene has a number "n". Keep "n" for a scene that stays, even if you move it or edit it. Use "n": null for a new scene. Leave a scene out to delete it."""


def _speaker(scene, cast):
    name = str(scene.get("speaker") or "").strip().lower()
    return name if name in cast else ""


def _merge(old, scene, can_change, language="en", cast=None):
    """One scene after a change. What stayed the same keeps its picture, clip and recording."""
    entry = json.loads(json.dumps(old))
    for key, limit in (("say", 300), ("title", 48), ("picture", 1150), ("motion", 580), ("search", 70), ("sound", 150), ("acting", 115)):
        if key in scene and _cut(scene[key], limit) != old.get(key, ""):
            entry[key] = _cut(scene[key], limit)
    if isinstance(scene.get("stage"), dict) and cast is not None:
        form = stage.form(scene["stage"], cast)[0]
        if form["people"] or form["things"] or not old.get("stage"):
            entry.update(stage=form, picture="", motion="")
            entry.pop("media", None)
            entry.pop("references", None)
    entry["camera"] = _pick(scene.get("camera"), CAMERAS, old.get("camera", "auto"))
    if "pause" in scene:
        entry["pause"] = _pause(scene["pause"])
    if "effect" in scene:
        entry["effect"] = _pick(scene["effect"], EFFECTS, "")
    if "speaker" in scene:
        entry["speaker"] = _speaker(scene, cast or {})
    if isinstance(scene.get("cast"), bool):
        entry["cast"] = scene["cast"]
    if entry.get("say") != old.get("say"):
        entry.pop("recording", None)
        entry.update(_caption_parts(scene if scene.get("roman") != old.get("roman") else {**scene, "roman": ""}, entry.get("say", ""), language))
    if entry.get("media") and entry.get("picture") and not old.get("picture"):  # the photo now stands in a new picture
        if can_change:
            entry["references"] = [entry.pop("media")]
        else:
            entry["picture"] = ""
    return entry


SHORTEN = re.compile(r"remove|delete|\bcut\b|short|drop|without|fewer|\bless\b|only (one|two|three|\d)|తీసె|తగ్గి|చిన్న|हटा|निकाल|छोट|कम |நீக்|குறை|சின்ன", re.I)


def change(plan, wish, can_change=True, only=None, tell=lambda t: None, cancelled=lambda: False):
    """Change an existing plan by an instruction in plain words. Returns (plan, notes)."""
    wish = (wish or "").strip()[:2000]
    if not wish:
        raise StudioError("Say what should be different.")
    language = plan.get("language") or "en"
    mix = plan.get("mix") or "everyday"
    compact = {k: plan.get(k) for k in ("title", "look", "music", "tempo", "voice_style", "style", "cast")}
    male = plan.get("voice") == "auto-male" or any(v[0] == plan.get("voice") and v[2] == "male" for v in voice.catalog(language))
    compact["voice"] = "male" if male else "female"
    compact["scenes"] = [{"n": n, "say": s.get("say", ""), "title": s.get("title", ""), "shows": "photo as it is" if s.get("media") else "new picture around a real photo" if s.get("references") else "new picture",
                          "picture": s.get("picture", ""), "motion": s.get("motion", ""), "camera": s.get("camera", "auto"), "search": s.get("search", ""), "sound": s.get("sound", ""), "cast": bool(s.get("cast")), "pause": s.get("pause", 0), "effect": s.get("effect", ""), "acting": s.get("acting", ""), "roman": s.get("roman", ""), "strong": s.get("strong", "")} for n, s in enumerate(plan["scenes"], 1)]
    staged = any(s.get("stage") for s in plan["scenes"])
    if staged:
        compact["players"], compact["sets"] = plan.get("players") or {}, plan.get("sets") or {}
        compact.pop("cast"), compact.pop("style")
        for small_scene, s in zip(compact["scenes"], plan["scenes"]):
            for key in ("picture", "motion", "search", "cast", "shows"):
                small_scene.pop(key, None)
            small_scene["stage"] = s.get("stage") or {}
    compact["end"] = {k: (plan.get("end") or {}).get(k, "") for k in ("say", "button")}
    compact["post"] = plan.get("post") or {}
    where = f"\nThe change is about scene {only}. Leave all other scenes exactly as they are." if only else ""
    idea = plan.get("idea") or {}
    request = f"{CHANGE}\n\nORIGINAL BRIEF\n{idea.get('text', '')}\n\nPLAN\n{json.dumps(compact, ensure_ascii=False)}\n\nCHANGE\n{wish}{where}\n\n{everyday.rules(language, mix)}\n\nThe language stays {LANGUAGES[language]} unless the change says otherwise; then also return \"language\": \"en\", \"te\", \"hi\" or \"ta\".\nAnswer with the complete plan as one JSON object in the same form."
    tell("Planning the change")
    answer, who = brains.ask(_for_stage(f"{wish} {(plan.get('idea') or {}).get('text', '')[:400]}")[0] if staged else SYSTEM, request, (), tell, cancelled)
    answer = _tidy(answer)
    granted = builder.grant(answer, lambda text, part=0: tell(text), cancelled) if staged else []
    cast = stage.players({**(plan.get("players") or {}), **(answer.get("players") if isinstance(answer.get("players"), dict) else {})})[0] if staged else None
    if not isinstance(answer.get("scenes"), list) or not answer["scenes"]:
        raise StudioError("The language model did not return a usable plan. Try again in other words.")
    fresh, notes = json.loads(json.dumps(plan)), [f"Changed by {who}.", *granted]
    if staged:
        fresh["players"] = cast
        if isinstance(answer.get("sets"), dict):
            fresh["sets"] = stage.sets(answer["sets"])[0]
    count = len(plan["scenes"])
    found = [s for s in answer["scenes"][:MOST] if isinstance(s, dict)]
    if only:  # nothing outside this scene may change, whatever the model sent back
        if not 1 <= only <= count:
            raise StudioError(f"There is no scene {only}.")
        scene = next((s for s in found if s.get("n") == only), found[0] if len(found) == 1 else None)
        if scene is None:
            raise StudioError("The language model did not return this scene. Try again in other words.")
        fresh["scenes"][only - 1] = _merge(plan["scenes"][only - 1], scene, can_change, language, cast)
        return fresh, notes + _new_numbers(fresh, plan, wish)
    numbers = [s.get("n") for s in found]
    if len(found) < 0.6 * count and all(isinstance(n, int) and 1 <= n <= count for n in numbers) and not SHORTEN.search(wish):
        # Some models send back only what they changed. Nobody asked for the rest to go.
        found = [next((s for s in found if s["n"] == n), {"n": n}) for n in range(1, count + 1)]
    fresh["scenes"], kept = [], set()
    for scene in found:
        number = scene.get("n")
        known = isinstance(number, int) and 1 <= number <= count
        entry = _merge(plan["scenes"][number - 1] if known else {}, scene, can_change, language, cast)
        if any(entry.get(k) for k in ("say", "title", "media", "picture", "stage")):
            fresh["scenes"].append(entry)
            kept.add(number)
    if not fresh["scenes"]:
        raise StudioError("The change would leave an empty video. Try again in other words.")
    gone = [str(n) for n in range(1, count + 1) if n not in kept]
    if gone:
        notes.append(f"Scene {', '.join(gone)} of the earlier version was removed. Undo brings it back.")
    for key, limit in (("title", 100), ("voice_style", 290), ("style", 680), ("cast", 400)):
        if answer.get(key):
            fresh[key] = _cut(answer[key], limit)
    first, before = fresh["scenes"][0], plan["scenes"][0].get("title", "")
    if fresh.get("title") != plan.get("title") and first.get("title", "") == before == _cut(plan.get("title"), 48):
        first["title"] = _cut(fresh["title"], 48)  # the headline on screen follows a new title
    fresh["look"] = _pick(answer.get("look"), LOOKS, plan.get("look", "warm"))
    fresh["tempo"] = _pick(answer.get("tempo"), TEMPO, plan.get("tempo") or "natural")
    if plan.get("music") in (*MUSIC, None):  # the person's own music file stays
        fresh["music"] = _pick(answer.get("music"), MUSIC, plan.get("music") or "warm")
    if plan.get("voice") != "none" and _pick(answer.get("voice"), ("male", "female"), compact["voice"]) != compact["voice"]:
        fresh["voice"] = "auto" if male else "auto-male"
    if answer.get("language") in LANGUAGES and answer["language"] != language:
        fresh["language"], fresh["voice"] = answer["language"], "auto-male" if _pick(answer.get("voice"), ("male", "female"), compact["voice"]) == "male" else "auto"
    if isinstance(answer.get("end"), dict) and fresh.get("end"):
        fresh["end"]["say"] = _cut(answer["end"].get("say", fresh["end"].get("say")), 190)
        if answer["end"].get("button") and answer["end"]["button"] != compact["end"]["button"]:
            fresh["end"]["button"] = _cut(answer["end"]["button"], 40)
    if isinstance(answer.get("post"), dict) and answer["post"].get("caption"):
        fresh["post"] = answer["post"]
    return fresh, notes + _new_numbers(fresh, plan, wish)


def _new_numbers(fresh, plan, wish):
    """Numbers that appear in the script after a change, but nowhere in what the person said."""
    def spoken(p):
        return " ".join(f"{s.get('say', '')} {s.get('title', '')}" for s in p["scenes"]) + " " + str((p.get("end") or {}).get("say", ""))
    known = " ".join([spoken(plan), wish, str((plan.get("idea") or {}).get("text", "")), *map(str, (plan.get("brand") or {}).values())])
    new = _numbers(spoken(fresh)) - _numbers(known)
    return [f"Please check: the script uses {', '.join(sorted(new))}, which your brief does not mention."] if new else []


def _numbers(text):
    return {n.lstrip("0") or "0" for n in re.findall(r"\d+", re.sub(r"(?<=\d),(?=\d)", "", _digits(text)))}


# ------------------------------------------------------------------ review

REVIEW = """You check pictures before they go into a video. The sheet shows created pictures with their scene numbers. Real photos of the subject may follow.
Reject a picture only for a fault a viewer would notice at once on a phone: a wrong or missing main subject, broken hands or faces, extra limbs, melted objects, garbled letters, or a real product whose shape, colour or label no longer matches its photo. Small imperfections and matters of taste are fine.
For each rejected picture write a better "picture" description of 45 to 90 English words that avoids the fault, for example with a simpler composition or without hands.
Answer with one JSON object: {"rejected": [{"scene": 3, "fault": "six fingers on the left hand", "picture": "..."}]}. An empty list means all pictures are good."""


def review(sheet, wanted, photos=(), tell=lambda t: None, cancelled=lambda: False):
    """Look at created pictures. Returns {scene number: (fault, better description)}."""
    text = "What each scene should show:\n" + "\n".join(f"Scene {n}: {p}" for n, p in wanted.items())
    images = [("Created pictures", small(sheet, 1536))] + [(f"Real photo for scene {n}", small(load_photo(p), 512)) for n, p in list(photos)[:4]]
    answer, _ = brains.ask(REVIEW, text, images, tell, cancelled, need="rejected", must_see=True)
    result = {}
    for item in answer.get("rejected") or []:
        if isinstance(item, dict) and str(item.get("scene", "")).isdigit() and int(item["scene"]) in wanted:
            result[int(item["scene"])] = (_cut(item.get("fault"), 160) or "it looked wrong", _cut(item.get("picture"), 1150))
    return result


# --------------------------------------------------------- reference videos

def study_video(path):
    """Frames and pace of a video the person likes. Everything is measured on this computer."""
    from .quality import _frames, duration
    length = duration(path)
    if length < 1:
        raise StudioError("The reference video could not be read. Use an MP4 or MOV file.")
    if length > 600:
        raise StudioError("The reference video is longer than 10 minutes. Use a short one.")
    frames = _frames(path, 64, 5)
    change = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2, 3)) if len(frames) > 1 else np.zeros(1)
    limit = max(18.0, 4 * float(np.median(change)) + 8)
    cuts = [i + 1 for i in np.flatnonzero(change > limit)]
    cuts = [c for n, c in enumerate(cuts) if n == 0 or c - cuts[n - 1] > 2]
    starts = [0.0] + [c / 5 for c in cuts]
    ends = starts[1:] + [length]
    middles = [(a + b) / 2 for a, b in zip(starts, ends)]
    if len(middles) < 6:  # few cuts: look at even steps instead
        middles = [length * (n + 0.5) / 6 for n in range(6)]
    chosen = [middles[int(i)] for i in np.linspace(0, len(middles) - 1, min(len(middles), 8))]
    return {"frames": [f for f in (_still(path, t) for t in chosen) if f is not None], "cuts": length / len(starts), "seconds": length}


def _still(path, at):
    import subprocess
    from .common import ffmpeg, quiet_window
    done = subprocess.run([ffmpeg(), "-v", "error", "-nostdin", "-ss", f"{at:.2f}", "-i", str(path), "-frames:v", "1", "-vf", "scale='min(720,iw)':-2", "-f", "image2pipe", "-c:v", "mjpeg", "pipe:1"], capture_output=True, **quiet_window())
    return cv2.imdecode(np.frombuffer(done.stdout, np.uint8), cv2.IMREAD_COLOR) if done.stdout else None
