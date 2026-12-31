# For coding assistants

Reel Studio turns an idea, photos or both into a finished short video. One plan file describes one video.

## Commands

`cmd /c STUDIO.bat <command>` on Windows, `./studio.sh <command>` on Mac and Linux.

| Command | What it does |
|---|---|
| `setup` | Downloads voice and camera models. Safe to repeat |
| `setup --3d` | Adds the 3D studio (Blender, about 330 MB). A 3D video also installs it by itself |
| `setup --light` | Adds the light AI engine for graphics cards from 4 GB, also AMD and Intel: pictures on this computer, about 5.5 GB. With `--clips` also short moving clips, about 8 GB more |
| `parts` | The extra 3D characters, objects, places, poses, movements and films. `parts NAME --new thing` starts a new one, `--check` builds and measures it without rendering, `--look` takes pictures |
| `import FOLDER` | Brings downloaded 3D models into the studio: a folder, a .zip or one file. Each gets its size, a clay look and, where one fits, a face. `--licence CC0` when no licence file lies next to them, `--source` where they come from, `--only car,tree`, `--turn 90` when they look to the side, `--height`, `--no-faces`, `--original-colours` |
| `find old scooter` | Searches everything the 3D studio has |
| `build NAME "what it is"` | Builds a new object, or with `--kind place` a place, from a recipe of simple shapes. With a connected model it works alone. Without: `--request` prints the task, `--recipe FILE` takes your answer |
| `series` | Series with regular characters. `series NAME` prints who they are and what happened, `series NAME --from projects/FOLDER` starts one |
| `packs` | Business packs, and what to ask the owner first |
| `share PROJECT` | Writes a compact `PROJECT-small.mp4` (540 wide, `libx264`, `crf 28`, `aac 96k`) for sending; leaves `video.mp4` intact |
| `learn VIDEO --views N --rating 1..5 --drop-second S` | Saves retention results in `learning.json` (gitignored); `--summary` prints what the writer reads |
| `check-plan plan.json` | Checks a 3D plan in seconds, without rendering. `--look` adds a small picture of every scene and checks face/prop visibility |
| `sample --3d` | Makes the 3D sample, a clock that lost its job |
| `setup --ai` | Adds the local AI engine (WanGP) for pictures and clips. Needs an NVIDIA card and about 60 GB |
| `test-ai` | Makes two real AI clips on this computer, measures them and prints the time for a reel |
| `check` | What is installed and what this computer can do, as JSON |
| `sample` | Makes the sample video |
| `create "idea"` | A complete video from an idea. Options below |
| `create "idea" --ideas` | Prints six story ideas, best first. The same command with `--story 2` makes the second one |
| `change projects/<folder> "wish"` | Changes a video in plain words. `--scene 3` limits it to one scene. Unchanged pictures, clips and voice are kept |
| `make plan.json` | Makes a video from a plan you wrote |
| `make projects/<folder>` | Makes that video again after its `plan.json` was changed |
| `voices [en, te, hi or ta]` | Voices that can be used now |
| `test-services` | One small free request to every connected service. Run it after keys were added |
| `test-key gemini` | Checks one saved key. Also `nvidia` |
| `set <name> <value>` | Settings, listed below |
| no command | Opens the app |

`make`, `create` and `change` print a JSON result. Exit code 0 means the finished file passed its checks.

**Options of `create`:** `--pack hospital|construction|restaurant|school|furniture` (the people, objects, places and rules of a trade), `--series NAME` (the next episode), `--idea-file idea.txt` (use this for Telugu, Hindi or Tamil text on Windows), `--language en|te|hi|ta`, `--genre` (one to three of `emotional`, `funny`, `dark`, `mystery`, `science`, `tech`, `ai`, `business`, for example `dark,science`), `--mix everyday|english|pure`, `--seconds 12..90` (leave it out and the director decides), `--world 3d|pictures` (clay figures from the 3D studio, or pictures; without it 3D is used for stories when it is installed), `--tempo calm|natural|brisk` (leave it out and the director decides), `--closing auto|yes|no` (a card with the brand; `auto` shows it only for business), `--captions auto|pop|box|clean|none`, `--letters spoken|roman`, `--shape 9:16|4:5|1:1|16:9`, `--photos a.jpg b.jpg`, `--use as_is|new_scenes|auto`, `--reference video.mp4`, `--wish "style"`, `--voice`, `--name`, `--tagline`, `--contact`, `--logo`, `--pictures-only`.

## Three ways to a picture

| The person gives | Use |
|---|---|
| Only an idea | `create "idea"`. Every picture is created |
| Real photos | `--photos ... --use as_is`. Photos are shown as they are |
| Real photos and wishes | `--photos ... --use new_scenes`. The real product is placed in new scenes. Needs the local AI engine or a Gemini budget |

## Without a key: you are the director

1. `create "idea" [options] --request` prints the director's instructions.
2. Follow them yourself. Look at the photos. Write the JSON answer to `answer.json`.
3. `create "idea" [the same options] --answer answer.json` makes the video.

## Keys and money

- Never ask for a key in the chat and never print one. The person types keys into the app's Settings. They are stored in `settings.json`.
- Never set `budget` above 0 yourself. It allows paid Gemini work and is the person's decision. It is the most one video may spend, in US dollars.

| Setting | Values |
|---|---|
| `gemini_key`, `nvidia_key`, `sarvam_key`, `pexels_key` | Entered by the person |
| `budget` | US dollars for one video. 0 keeps everything free. Above 0, facts for science, tech and AI stories are looked up with Google Search |
| `brain` | Who directs first: `auto`, `gemini`, `nvidia`, `ollama` |
| `pictures` | Who creates pictures first: `auto`, `local`, `nvidia`, `gemini`, `stock` |
| `clips` | Who creates moving clips: `auto`, `local`, `gemini`, `off` |
| `review` | `yes` or `no`: the director checks created pictures and replaces bad ones |
| `scene_sounds` | `yes` or `no`: quiet natural sounds of moving clips under the voice |
| `enlarge` | `yes` or `no`: small photos and pictures are made sharp first |
| `silent_test` | `true`: every new 3D story is watched once as pictures without words by a model that can see, and scenes that cannot be understood are staged again |
| `build_parts` | `true`: when a 3D story needs something new, the connected language model may build it, at most two things for a video |
| `stage_quality` | 3D scenes: `auto`, `draft`, `good`, `high` or `best` |
| `ai_upscale` | `yes` or `no`: local AI clips are made small and then enlarged with FlashVSR |
| `ai_goal` | Local AI video: `balanced`, `best` or `fast` |
| `accept_h3` | `yes` only after the person has read and accepted the MiniMax H3 licence. Never set it yourself |
| `ai_model`, `ai_size`, `ai_steps` | Leave these on `auto`. For tests: a WanGP id; a height such as `512p`; a number |
| `speech_url`, `speech_voice` | A voice server with an OpenAI-style address |
| `writer_url`, `writer_key`, `writer_model` | Any other OpenAI-compatible language model |

## Before you call it finished

1. Read `problems` and `notes`.
2. Look at frames from the start, middle and end, and at every created picture in `pictures/`.
3. Check facts. About a brand, nothing may go beyond what the person said or the photos show. Every note that begins with "Check before you post" is a claim about the real world: check it on the web and tell the person what you found.
4. Read the lines aloud once. Can a stranger retell the story in one sentence? Does the first line open a question about someone? Do the last two lines answer it in the simplest words? Take out what is heavy: a second idea, a clever fact, a long sentence.
5. Change the plan or use `change`. Do not change the code.

## The plan

Paths are relative to the plan file. Only `scenes` is required.

```json
{
  "title": "Name of the video",
  "language": "en",
  "shape": "9:16",
  "look": "warm",
  "music": "tender",
  "tempo": "calm",
  "voice": "auto",
  "voice_style": "Talking quietly to a friend, unhurried, smiling",
  "style": "Early morning light from the left, deep brown and brass tones, 50mm lens look",
  "brand": {"name": "", "tagline": "", "contact": "", "logo": "logo.png", "color": "#D9A441"},
  "scenes": [
    {"title": "Short heading", "say": "The spoken line.", "media": "photo.jpg", "camera": "push_in", "motion": "Steam rises from the cup. The camera slowly pushes in."},
    {"say": "The next line.", "picture": "Close-up of ...", "motion": "..."},
    {"say": "The product somewhere new.", "references": ["product.jpg"], "picture": "The exact product from the reference photo stands on ...", "motion": "..."}
  ],
  "captions": "auto",
  "letters": "spoken",
  "end": {"say": "Spoken closing line.", "title": "Business name", "button": "Phone or website"}
}
```

| Field | Values |
|---|---|
| `language` | `en`, `te`, `hi`, `ta` |
| `say` | The line as people really say it. For Telugu, Hindi and Tamil: everyday speech with the English words people use, English words in English letters and the rest in the native script: "నేను chair మీద కూర్చుంటా", not "నేను కుర్చీ మీద కూర్చుంటాను" |
| `roman` | The same line word for word in English letters. Used when `letters` is `roman` |
| `strong` | The one word of the line to highlight |
| `captions` | `auto` follows the look. `pop` coloured word, `box` word in a box, `clean` plain, `none` |
| `letters` | `spoken` as written in `say`, or `roman` for English letters |
| `cast` | For the video: one description of a person who appears several times. For a scene: `true` when that person is in it |
| `tempo` | `calm`: slower speech, rests between lines, soft changes, a long quiet ending. `natural`, or `brisk` for quick comedy and offers |
| `acting` | How this line is said, in English, 3 to 10 words: "almost a whisper, afraid". Different for every line. Gemini voices act it out, the others only change their speed a little |
| `pause` | Extra seconds of silence before the line, 0 to 2. Outside calm videos the music stops too when it is 0.5 or longer. Before the turn and before the last line |
| `effect` | `riser` builds tension until the scene ends, `silence` stops the music, `hit` is a deep hit and a jolt of the picture on the first word, `punch` lets the camera step closer on the `strong` word and stay there. At most three in a whole video, none in a calm one |
| `sound` | Quiet natural sounds of the place, in English, for AI clips |
| `look` | `warm` soft changes, `clean` slides, `bold` fast cuts |
| `music` | `tender` slow piano that grows and ends with the last word, `warm`, `upbeat`, `calm`, `tense`, `playful`, `curious`, `none`, or an audio file the person may use |
| `voice` | `auto`, `auto-male`, `none`, or an id from `voices` |
| `voice_style` | How the voice should sound. Used by Gemini voices |
| `style` | One look for all created pictures |
| `media` | A photo or clip, shown as it is |
| `picture` | What a created picture shows, in English, 45 to 90 words |
| `references` | Up to 4 real photos whose subject the created picture keeps |
| `take` | A number. A new one gives a new version of the created picture |
| `recording` | An audio file with this line spoken by the person |
| `camera` | `auto`, `push_in`, `pull_out`, `slide_left`, `slide_right`, `rise`, `orbit` |
| `motion` | What moves, then what the camera does. Small and physically simple |
| `visuals` | `auto`, or `photo` for camera moves only. For the video or one scene |
| `search` | Stock footage words, for a scene without a picture. Needs a Pexels key |

## 3D scenes

A plan with `players` and a `stage` in its scenes is a 3D film. No picture is described: the words of the form are all that exists. `studio/stage.py` lists them, and a wrong word is answered with the right ones.

```json
{"players": {"clock": {"type": "clock", "colour": "red"}, "raju": {"type": "boy", "colour": "sky", "extras": ["glasses"]}},
 "scenes": [{"say": "He made it. One minute early.",
   "stage": {"place": "classroom", "time": "morning", "light": "natural", "shot": "full",
     "people": [{"who": "raju", "pose": "shrug", "face": "worried"}],
     "then": {"on": "early", "people": [{"who": "raju", "pose": "cheer", "face": "laughing"}]}}}]}
```

`then` is what changes when the word in `on` is spoken. A stage can also be `{"film": "coin_rain"}`, one of the animated shots from `parts`.

**First the plot.** Read `STORY-GUIDE.md` before you write any story. `check-plan` prints lines that begin with `STORY`: weak points of the plot. Repair them before you think about pictures, and never make a video with three or more of them.

**Characters who speak:** `"say": "She said: “Eat. It is hot only once.”", "speaker": "ammamma"` in a scene. What stands in quotation marks is said by that player in a voice of their own, with a moving mouth; without quotation marks, the whole line. `"narrator": "bot"` in the plan says that a player tells the story. `"voices": {"raju": "story:6"}` is optional.

**More for a story, beside `players`:**

- `"sets": {"living": {"wall": "teal", "floor": "red_oxide", "rug": "none", "mirror": true, "decor": "diwali"}}` gives a place its own look. `"all"` is for every place. `decor` dresses it for diwali, christmas, birthday, wedding, sankranti, onam, holi, eid, independence or new_year.
- `"enters": "walk"` or `"run"` in a person lets them really come in from the side, `"leaves"` lets them go out at the end. In wide or full shots, standing poses only, `leaves` not together with `then`. It costs a few minutes to render, so twice in a video is enough.
- `"wishes": [{"name": "samosa_cart", "kind": "thing", "about": "...", "height": 2.5}]` names what does not exist yet. `check-plan` then says what is missing, what is similar, and how to build it.
- `"series": "house-number-seven"` makes the video an episode: when it is finished, the studio writes down what happened. Use the players and sets from `my-series/house-number-seven.json` unchanged.

**Read `3D-GUIDE.md` before you write a 3D story or build something new.** 16 complete stories are in `examples/`. New characters, objects, places, poses, movements and films are one Python file each in `parts/` or a folder in it, found by the studio by itself; 65 are there. For most objects and places a recipe (`build`) or a downloaded model (`import`) is quicker. Always run `check-plan` or `parts NAME --check` first and look at the pictures of `--look` before you render a video.

## How the local AI model is chosen

`hardware.py` holds the models, what each needs, and the order for each goal. It starts with the best one that fits the graphics card, its memory and the RAM. During work it adjusts:

- Not enough memory: the next smaller size, then the next lighter model
- Too slow (more than 12 minutes for a clip, 4 for `fast`, 40 for `best`): the remaining clips use the next setting
- Clips are made at a small size and then enlarged with FlashVSR in a separate step. If that does not work here, the small clips are used, and it is not tried again for two weeks
- Finished clips are kept after Stop or a crash
- Times and failures are kept in `runtime/learned.json`, so the next video starts with what works. Delete this file to start afresh, for example after adding RAM

## How it works

`stories.py` has a language model invent six stories and judge them → `director.py` has the best one written (`brains.py`), checks the answer and has it corrected once, then a second question watches it like a bored stranger, names the lines where people would leave, and repairs them with a native ear (`everyday.py`) → `plan.py` checks the plan → `voice.py` speaks all lines in one go, cuts them apart and times every word → `pictures.py` creates pictures and has the director look at them → `pipeline.py` sets scene lengths from the voice, on the beat of the music → `ai.py` (WanGP) or `cloud.py` (Gemini) makes clips, or `motion.py` moves a camera through the picture using estimated depth → `quality.py` rejects bad clips → `enlarge.py` sharpens small pictures → `render.py` draws captions, titles, changes and the end card, several frames at a time, and mixes the sound → `quality.py` checks the finished file.

`drama.py` checks the plot, `dialogue.py` gives every character a voice, `learning.py` reads optional `learning.json` results. `library.py` imports and finds 3D models, `builder.py` turns recipes into objects and places and fulfils the wishes of a story, `packs.py` and `series.py` add the trade and the memory to the brief. `parts.py` reads the folder `parts`, `workshop.py` holds the commands `parts` and `check-plan`, `studio/blender/check.py` measures without rendering. `stage.py` starts Blender (`studio/blender/`, in its own Python under `runtime/blender`) for 3D scenes and turns its pictures into movement. `little.py` runs stable-diffusion.cpp for small graphics cards; its log is `runtime/little.log`. The result's `voice_offset_ms` says how far the voice in the finished file is from the plan that captions and cuts follow: more than 80 is reported as a problem.

The big engine (WanGP with the Wan, LTX, Kandinsky and MiniMax models) goes first when it is installed. What it cannot make goes to the light engine, then to Gemini inside the budget, and else a camera moves through the picture. 3D scenes never go to a video model. When a service fails, the next one takes over, and the result's `notes` say so. WanGP runs as a separate program in `runtime/WanGP` with its own Python. Do not merge the two environments. Its log is `runtime/ai.log`. Errors from online services are in `runtime/services.log`, without keys.
