# Reel Studio

**Turn an idea, your photos, or a simple JSON story into a finished vertical video — including real 3D clay-animated films rendered locally with Blender.**

Script, voice, 3D characters, expressive lighting, animated poses, word-timed captions, music, and quality checks — all running on your own computer. Supports **English, Telugu, Hindi, and Tamil**.

![3D Clay Studio](https://img.shields.io/badge/3D_Studio-Blender_5_Clay_Animation-orange)
![Languages](https://img.shields.io/badge/Languages-EN%20%7C%20TE%20%7C%20HI%20%7C%20TA-blue)
![Offline Ready](https://img.shields.io/badge/Offline-No_API_Key_Required-green)
![License](https://img.shields.io/badge/License-MIT_%2F_GPL--3.0_(Blender)-lightgrey)
![Contributions Welcome](https://img.shields.io/badge/Contributions-Welcome-brightgreen)

<p align="center">
  <img src="docs/screenshots/demo-reel.gif" alt="Reel Studio 3D clay animation preview" width="280">
</p>

---

## Real 3D Clay Animation — Showcase

Every frame below is **real 3D clay geometry rendered locally by Blender** (Cycles / `OPTIX` on an `NVIDIA GeForce GTX 1650`, 4 GB VRAM) — not a 2D slideshow and not an AI video generator.

From the included original 3D story [`my-stories/fridge-scared-of-dark.json`](my-stories/fridge-scared-of-dark.json) (*"Scared of the dark"* — 37.1 s, 11 scenes, rendered at full quality in 610 s with zero API keys):

| Hook (Spotlight) | Daytime & Props | Lights Out (Darkness) |
| :---: | :---: | :---: |
| ![Fridge in spotlight](docs/screenshots/01-hook-spotlight.jpg) | ![Maya holding mango](docs/screenshots/03-mango-moment.jpg) | ![Shocked fridge in dark](docs/screenshots/04-midnight-dark.jpg) |
| *Moody spotlight close-up & word-timed captions* | *Bright daylight, clay mango & matching expressions* | *Dynamic lighting switches to pitch dark on cue* |

| Action & Physics | Candlelight Clay Glow | Warm Resolution |
| :---: | :---: | :---: |
| ![Cat jumping awake](docs/screenshots/05-cat-wakes-up.jpg) | ![Maya holding glowing diya](docs/screenshots/06-diya-glow.jpg) | ![Warm lamp gift ending](docs/screenshots/07-lamp-gift.jpg) |
| *Mid-air jump with real cast shadows* | *Subsurface clay lighting from a glowing diya* | *Warm bedside lamp illuminates both characters* |

### New in 5.3: stories as strong as the pictures

- **Smaller files + `share` command:** `h264_nvenc` tuned to `cq 28`, `maxrate 6M` (`25.1 MB` for 38 s vs `77.5 MB`, ~`29.5 MB` for 45 s, zero visible loss). `STUDIO.bat share PROJECT` writes `PROJECT-small.mp4` (`540` wide, `libx264`, `crf 28`, `aac 96k`) for sending.
- **Persistent fact checking:** fact findings pass through both repair rounds, are re-checked after repair on a fast model, and anything still wrong becomes a `"Do not post before you correct this: ..."` note in the app and `result.json`.
- **Paired hooks & endings:** each of the 3 hook options carries its own matching `answer`; judge picks move `hook`, `opening`, and `answer` together without being overruled or using English word lists on Telugu/Hindi/Tamil.
- **Stricter story guards:** unseen narrators/speakers, same-type twin characters (auto-diversified), missing non-narrator dialogue, named places/vehicles (`auto`, `shop`, `school`), dim dark close-ups (auto-lifted to `lamp`), and >4 s duration mismatches are caught and corrected by code.
- **Request counts:** `result.json` now records `"requests": {"ok", "failed", "attempts"}`.

### New in 5.2: sharper reliability, opaque movement & verified facts

- **Smarter model lock:** daily limits cool down for 30 min, 503/timeouts for at most 60 s, incomplete JSON never locks the best writer, and `ask()` never skips all providers.
- **No double faces:** moved head/breathing patches are always opaque (`alpha 1.0`), with 9 tilt and 5 breathe in-between renders.
- **Strict narrator matching:** only matches when the narrator description *is* the player (`"the boy himself"`, `"the tea seller"`, `"the grandmother, years later"`).
- **Verified explainers:** `verify_facts()` runs once on a fast model for explainer briefs, without hard-coded topic rules or single-word science triggers.
- **One short-line rule:** two or three clear lines of 1 to 4 words are welcome (`"He ran."`, `"No duck."`); cryptic verbless fragments (`"Swollen hands."`) are flagged.
- **Connected tools:** 3 hooks + opening pictures live inside the existing ideas request (zero extra calls, ≤ 8 requests per normal story), `learn` saves views/rating/drop-off into `learning.json`, and `check-plan` reports frame visibility and composition checks.

### New in 5.0: stories that people want to see the end of

- **The plot comes first.** Every story starts from one sentence: WHO wants WHAT, BUT …, SO …, UNTIL …. A brief that asks to *explain* something becomes a story in which the subject makes something go wrong for somebody.
- **A plot check** finds what makes people swipe: a first line that leaves nothing open, a lecture, scenes that could stand in any order, characters who appear once, words without their picture, an end that teaches. `check-plan` shows the findings as `STORY`.
- **Strangers judge.** Six ideas are invented, and a second, strict reader who did not write them chooses.
- **Characters speak.** `"speaker"` gives a line to a character, with a voice of their own. Mouths follow the sound of the voice.
- **The silent test.** A model that does not know the story watches the pictures without words. Scenes that it does not understand are staged again.
- **The camera steps closer** on the word that matters (`"effect": "punch"`).

Read [`STORY-GUIDE.md`](STORY-GUIDE.md), and compare [`not-a-brain-in-a-box.json`](my-stories/not-a-brain-in-a-box.json) (a lecture) with [`i-lied-to-a-little-boy.json`](my-stories/i-lied-to-a-little-boy.json) (the same subject as a story).

### New in 4.0: it no longer runs out of things to show

- **Any 3D model becomes a character.** `import` a folder or .zip of free models: the studio sizes them, gives them the clay look and finds a place for eyes and a mouth. Licences are checked and written down.
- **Stories may wish.** When the writer needs a samosa cart that does not exist, the studio searches its library, or builds it from a recipe, checks it and keeps it for later.
- **Rooms, festivals, people.** Every video gets its own walls and floors. Places can be dressed for Diwali, Sankranti, Holi, Onam, Eid, Christmas, weddings, birthdays and more. New ages, clothes, hair, turbans, scarves and faces. People really walk in and out.
- **Series.** Regular characters with a personality, the same rooms, running jokes, and a memory of what happened. [`my-series/house-number-seven.json`](my-series/house-number-seven.json) is ready for its first episode.
- **Business packs.** Hospital, construction and steel, restaurant, school, furniture: with their people, objects, places, story ideas, and rules about what must not be claimed.

<p align="center">
  <img src="docs/screenshots/festivals.jpg" alt="The same girl in homes dressed for Diwali, Christmas, a birthday, a wedding, Sankranti and Eid" width="760">
</p>
<p align="center">
  <img src="docs/screenshots/walking-in.jpg" alt="Four moments of a waiter who runs in with a dosa" width="560">
</p>

### Built-in 3D Characters, Props, Places & Films

65 drop-in 3D parts in [`parts/`](parts/), 11 of them real CC0 models:

<p align="center">
  <img src="parts/overview.jpg" alt="Reel Studio 3D parts overview" width="760">
</p>

New in 4.0:

<p align="center">
  <img src="parts/overview-4.jpg" alt="Parts that are new in version 4: people, objects and places for five trades, and imported models" width="760">
</p>

#### Real CC0 3D Props

Any `.glb`, `.gltf`, `.obj`, `.fbx` or `.usd` model, or a whole .zip of them (Quaternius, Kenney, Poly Haven, Poly Pizza, or TRELLIS and Hunyuan3D on Hugging Face), comes in with one command or in the app under Settings — see [`docs/3D-ASSETS.md`](docs/3D-ASSETS.md).

<p align="center">
  <img src="docs/screenshots/cc0-parts.jpg" alt="CC0 imported 3D parts: brass_diya, lantern, suitcase, rubber_duck" width="760">
</p>

- **9 base people + 11 roles:** toddler, girl, boy, teenagers, woman, man, grandma, grandpa + astronaut, doctor, nurse, police, builder, engineer, chef, waiter, teacher, student, carpenter
- **70+ objects & living characters:** tooth, brain, heart, steel bar, cement bag, concrete mixer, dosa, biryani pot, pencil, globe, sofa, wardrobe, ambulance, trucks, houses, fridge, cat, dog, robot, alarm clock, phone, kettle, trophy, rocket, cow, elephant, auto rickshaw, mango, diya, lamp, cake, umbrella, **`brass_diya`**, **`lantern`**, **`suitcase`**, **`rubber_duck`**, and more
- **22 places:** bedroom, living room, kitchen, classroom, office, street, shop, rooftop, park, plain, beach, clinic, moon, temple, building site, steel yard, restaurant, playground, hospital ward, showroom, old Indian home, village
- **5 animated procedural films:** `clay_words`, `coin_rain`, `growth_bars`, `night_ride`, `school_run`

---

## Quick Start

### 1. Launch (App UI)

- **Windows:** double-click `STUDIO.bat`
- **macOS:** right-click `STUDIO.command`, then **Open**
- **Linux:** `./studio.sh`

On first launch, Reel Studio installs an isolated Python environment and voice models (~1.1 GB) inside `runtime/`. Nothing is installed globally — delete the folder to uninstall completely.

### 2. Render a 3D Clay Video from the Command Line

```bash
# Install the 3D studio (downloads Blender, ~330 MB)
cmd /c STUDIO.bat setup --3d

# Verify hardware and all 3D parts
cmd /c STUDIO.bat check
cmd /c STUDIO.bat parts --check

# Validate a 3D story plan and generate a visual lookbook (takes seconds)
cmd /c STUDIO.bat check-plan my-stories/fridge-scared-of-dark.json --look

# Render a fast draft first, then inspect
cmd /c STUDIO.bat set stage_quality draft
cmd /c STUDIO.bat make my-stories/fridge-scared-of-dark.json

# Render at full quality (uses your GPU automatically when available)
cmd /c STUDIO.bat set stage_quality auto
cmd /c STUDIO.bat make my-stories/fridge-scared-of-dark.json
```

> On macOS and Linux, replace `cmd /c STUDIO.bat` with `./studio.sh`.

---

## How the 3D Studio Works

A 3D video is just a declarative JSON plan — no Blender GUI or manual keyframing needed. Every scene specifies `place`, `time`, `light`, `shot`, `people`, `things`, and an optional `then` event that triggers a face/pose/light change on an exact spoken word:

```json
{
  "title": "Scared of the dark",
  "language": "en",
  "shape": "9:16",
  "music": "playful",
  "tempo": "natural",
  "voice": "story:5",
  "players": {
    "fridge": { "type": "fridge", "colour": "cream" },
    "maya": { "type": "girl", "colour": "yellow" },
    "cat": { "type": "cat", "colour": "orange" }
  },
  "scenes": [
    {
      "say": "So I hum loud enough to wake the cat.",
      "stage": {
        "place": "kitchen",
        "time": "night",
        "light": "lamp",
        "shot": "full",
        "people": [
          { "who": "fridge", "at": "left", "face": "angry", "does": "tremble" },
          { "who": "cat", "at": "right", "face": "shocked", "look": "fridge", "does": "jump" }
        ],
        "then": {
          "on": "cat",
          "people": [{ "who": "cat", "face": "annoyed" }]
        }
      }
    }
  ]
}
```

- **Same character, every scene:** Deterministic 3D clay assets ensure perfect character consistency.
- **Built-in foley & SFX:** Procedural clay pops, jumps/boings, switch clicks, glowing sparkles, and gentle rain ambience trigger automatically on `then`, `does: "jump"`, `light: "glow"`, and `weather: "rain"` (toggle via `scene_sounds`).
- **External 3D models:** `import` brings in `.glb`, `.gltf`, `.obj`, `.fbx`, OpenUSD files or a whole .zip, with size, clay look, licence note and a face that follows the real surface
- **One-click OpenRouter & optional local Indic Parler-TTS:** Use the OpenRouter preset in Settings for script directing, or run [`scripts/indic_parler_server.py`](scripts/indic_parler_server.py) for expressive offline EN/HI/TE/TA voices with acting prompts.
- **Check before you render:** `check-plan --look` detects cut-off faces, bad framing, and invalid words in seconds.
- **Incremental caching:** Editing one scene only re-renders that scene.
- **Zero keys needed for 3D:** Built-in offline storyteller voices and music work out of the box.

16 complete story examples live in [`examples/`](examples/) — see [`examples/README.md`](examples/README.md).

---

## Visual Modes & Hardware Compatibility

| Mode | Hardware Needed | Cost | Notes |
|---|---|---|---|
| **3D Clay Studio** | Any GPU (4 GB+ NVIDIA/AMD/Intel/Apple) or CPU | Free | ~330 MB Blender download. Works great on GTX 1650 (4 GB VRAM) |
| **Light AI Engine** (`setup --light`) | 4 GB+ GPU, ~12 GB RAM | Free | `FLUX.2 Klein 4B` pictures (~5.5 GB). Optional `Wan 2.2 5B Turbo` clips (~8 GB) |
| **Big AI Engine** (`setup --ai`) | NVIDIA 6 GB+ VRAM, 16–64 GB RAM, 50–75 GB disk | Free | `WanGP`: LTX 2.5 Distilled, Kandinsky 6 Lite, optional MiniMax H3 |
| **Camera Moves (Photos)** | Any computer | Free | Depth-based parallax camera motion using Depth Anything V2 Small |
| **Gemini Cloud Clips** | Gemini key + user-set budget | Paid | Optional; disabled by default (`budget = 0`) |

### Voices & Languages

| Voice | Languages | Mode |
|---|---|---|
| Your own recording | All | Microphone |
| Storyteller (Supertonic 3) | English, Hindi | Offline |
| Kokoro | English, Hindi | Offline |
| Microsoft Edge TTS | Telugu, Hindi, Tamil, English | Online (free) |
| Gemini / Sarvam | Telugu, Hindi, Tamil, English | API key |
| Maya 2 (self-hosted) | Telugu, Hindi, Tamil, English+ | Local server |
| Indic Parler-TTS ([`scripts/indic_parler_server.py`](scripts/indic_parler_server.py)) | Telugu, Hindi, Tamil, English | Local server (optional) |

Native scripts and Romanized captions (`letters: "roman"`) are both supported using bundled Anek fonts.

---

## Documentation

| Guide | What it covers |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Pipeline diagram, directory layout, CLI reference, logs & troubleshooting |
| [`docs/architecture/SYSTEM_OVERVIEW.md`](docs/architecture/SYSTEM_OVERVIEW.md) | Architecture map: module boundaries, data flow, dependency rules & ADRs |
| [`docs/TESTING.md`](docs/TESTING.md) | How to run unit, Blender, and architecture guardrail tests |
| [`docs/3D-ASSETS.md`](docs/3D-ASSETS.md) | Importing `.glb`/`.gltf`/`.obj`/`.fbx` CC0 & AI-generated 3D assets + OpenRouter setup |
| [`3D-GUIDE.md`](3D-GUIDE.md) | Complete manual for writing 3D stories and building new Blender parts |
| [`AGENTS.md`](AGENTS.md) | Command and plan schema reference for coding assistants |
| [`GET-STARTED.md`](GET-STARTED.md) | End-to-end prompt for creating your first original 3D reel |
| [`examples/README.md`](examples/README.md) | Guide to all 16 bundled example stories |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | How to add new 3D parts, stories, fixes, and pull requests |
| [`LICENSES.md`](LICENSES.md) | Licensing for Reel Studio code, Blender (`bpy`), fonts, and optional AI models |

---

## Contributing

Contributions are very welcome! You can contribute:

- **New 3D characters, objects, places, poses, moves, and animated films** in [`parts/`](parts/)
- **Original story plans** in [`examples/`](examples/) or [`my-stories/`](my-stories/)
- **Engine, caption, voice, and UI improvements** in [`studio/`](studio/)
- **Documentation, guides, and bug reports**

Quick workflow for new 3D parts:

```bash
cmd /c STUDIO.bat parts my_prop --new thing
cmd /c STUDIO.bat parts my_prop --check
cmd /c STUDIO.bat parts my_prop --look
```

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request — make sure to run `--check`, inspect `--look` images, and never commit `settings.json`, `runtime/`, or `projects/`.

---

## Troubleshooting

- **Download interrupted?** Re-run `STUDIO.bat setup --3d`; downloads resume automatically.
- **3D render error?** Inspect `runtime/blender.log`.
- **Service / API error?** Check `runtime/services.log` (keys are never logged).
- **Start fresh?** Delete the `runtime/` folder; your stories (`my-stories/`) and videos (`projects/`) are preserved.

---

## License & Attribution

See [LICENSE](LICENSE) and [LICENSES.md](LICENSES.md) for full details.

- Reel Studio's core code, sample photos, and generated music/SFX are licensed under the **MIT License**.
- Files in `studio/blender/` and `parts/` use Blender's Python API (`bpy`) and should be redistributed under **GPL 3.0** or a compatible license. Rendered videos belong entirely to you.
- Bundled fonts (Anek family) are under the SIL Open Font License ([`assets/fonts/OFL.txt`](assets/fonts/OFL.txt)), `photo-enlarger.onnx` (Real-ESRGAN) is BSD 3-Clause ([`assets/models/photo-enlarger-LICENSE.txt`](assets/models/photo-enlarger-LICENSE.txt)), and the 11 CC0 3D models in `assets/3d/` are from [Poly Haven](https://polyhaven.com) (4) and [Kenney](https://kenney.nl) (7).
