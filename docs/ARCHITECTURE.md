# Architecture & Technical Documentation

This document explains how **Reel Studio** turns a story idea or JSON plan into a finished vertical video.

## Pipeline Overview

```mermaid
flowchart LR
    A["Idea / JSON Plan"] --> B["stories.py / director.py"]
    B --> C["plan.py (validation)"]
    C --> D["voice.py (TTS + word timing)"]
    D --> E{"Visual mode"}
    E -->|"3D clay"| F["stage.py -> Blender (OPTIX/CUDA/Metal/CPU)"]
    E -->|"Photos / AI"| G["pictures.py -> ai.py / little.py / motion.py"]
    F --> H["render.py (captions, cuts, music, mix)"]
    G --> H
    H --> I["quality.py (loudness, sync, checks)"]
    I --> J["video.mp4 + cover.jpg"]
```

## Directory Layout

| Path | Purpose |
|---|---|
| `STUDIO.bat` / `STUDIO.command` / `studio.sh` | Cross-platform launchers (auto-bootstrap `uv`, Python venv, and dependencies) |
| `studio/` | Core application modules (`pipeline.py`, `mastering.py`, `stage.py`, `stage_guide.py`, `voice.py`, `voice_acting.py`, `voice_align.py`, `director.py`, `director_checks.py`, `continuity.py`, `timing.py`, `thumbnail.py`, `metadata.py`, `render.py`, `quality.py`, `parts.py`, `workshop.py`, `hardware.py`, `server.py`, `common.py`, `net.py`, `text.py`, `sfx.py`, `music.py`, `stock.py`, etc.) |
| `studio/blender/` | Blender 5.x Python scene builder (`kit.py`, `people.py`, `things.py`, `places.py`, `festival.py`, `model.py`, `recipe.py`, `interactions.py`, `scene.py`, `check.py`, `worker.py`, `extra.py`) |
| `parts/` | Drop-in 3D extensions (1 Python file per character, object, place, pose, move, or animated film). Auto-discovered at runtime |
| `examples/` | 16 complete reference JSON story plans |
| `parts/library/`, `parts/built/` | Imported 3D models, and things the studio built for a story |
| `packs/` | Business packs: people, objects, places, story ideas and claims to avoid for a trade |
| `my-series/` | Series: regular characters, their rooms, running jokes and what happened so far |
| `my-stories/` | User-authored and reference story plans (`fridge-scared-of-dark.json`, `i-lied-to-a-little-boy.json`, `not-a-brain-in-a-box.json`) |
| `assets/` | Bundled Anek fonts (Latin, Devanagari, Telugu, Tamil, Clay) and Real-ESRGAN ONNX upscaler |
| `sample/` | Sample photos, clips, and demo plans |
| `docs/architecture/` | Focused architecture docs: [System Overview](architecture/SYSTEM_OVERVIEW.md), [Module Boundaries](architecture/MODULE_BOUNDARIES.md), [Data Flow](architecture/DATA_FLOW.md), [Dependency Rules](architecture/DEPENDENCY_RULES.md), and [ADRs](architecture/decisions/0001-incremental-modularization.md) |
| `docs/TESTING.md` | Test suites, Blender vs non-Blender runs, and CI guardrails |
| `docs/reports/` | Historical audit, benchmark, and release reports (e.g., [ARCHITECTURE_BASELINE.md](reports/ARCHITECTURE_BASELINE.md), [DEPENDENCY_GRAPH.md](reports/DEPENDENCY_GRAPH.md), [REPOSITORY_STRUCTURE_AUDIT.md](reports/REPOSITORY_STRUCTURE_AUDIT.md)) |
| `docs/screenshots/` | Showcase renders from the 3D clay video |
| `runtime/` *(ignored)* | Isolated local environment: Blender, Python venv, voice models, AI engines, logs, and lookbooks |
| `projects/` *(ignored)* | Finished renders (`video.mp4`, `cover.jpg`, `plan.json`, `result.json`, scene cache) |
| `settings.json` *(ignored)* | User preferences and optional API keys |

## 3D Scene Engine (`studio/stage.py` + `studio/blender/`)

Each 3D video is defined declaratively as JSON with these sections:

- **`players`** — cast definitions (`type`, `colour`, `second`, `skin`, `hair`, `clothes`, `extras`)
- **`sets`** — how the places of this story look (`wall`, `floor`, `rug`, `mirror`, `decor` for festivals)
- **`wishes`** — objects and places that do not exist yet; the studio finds or builds them
- **`scenes`** — spoken lines (`say`, `strong`, `acting`, `pause`, `effect`) paired with a `stage` dictionary:
  - `place`, `time`, `weather`, `light` (`natural`, `lamp`, `dark`, `glow`, `spot`, `party`)
  - `shot` (`far`, `wide`, `full`, `medium`, `close`, `extreme`), `angle`, `focus`
  - `people` (up to 3 characters with `at`, `face`, `pose`, `holds`, `does`, `look`, `on`)
  - `things` (props with `what`, `at`, `size`, `colour`, `face`, `on`)
  - `then` — timed state change triggered on an exact spoken word in `on`
  - `enters` and `leaves` of a person — walking in or out for real, 12 pictures a second
  - `film` — procedural animated shot from `parts/` (e.g., `coin_rain`, `clay_words`, `growth_bars`, `night_ride`, `school_run`)

### Key Engineering Details

- **Check before rendering:** `check-plan` runs `studio/blender/check.py` to build geometry without ray-tracing, measuring bounding boxes to catch cut-off faces, floating/covered eyes, or misplaced props in seconds.
- **Lookbooks (`--look`):** Generates a single contact sheet (`runtime/looks/<name>.jpg`) with fast preview renders of every scene.
- **Incremental caching:** Rendered 3D scene frames are fingerprinted and cached inside the project directory; editing one scene only re-renders that scene.
- **Writing (`stories.py`, `director.py`, `drama.py`):** ideas (each with 3 hooks) → strangers choose idea & hook → script → optional fast fact check for explainers → plot check and at most two repairs → a bored listener checks clarity → the silent test (≤ 8 requests for a normal story). The best free Gemini model does the writing; fast models do the rest and take over when it is cooling down (30 min daily 429, ≤ 60 s busy/503, no lock on incomplete JSON).
- **Dialogue (`dialogue.py`):** a line is divided at its quotation marks, every voice reads its part, and the loudness of the voice moves the mouth 24 times a second between four rendered positions.
- **Automatic faces (`studio/blender/model.py`):** rays from the front find the largest even area of any model, and eyes and mouth then follow the real surface.
- **Recipes instead of code (`studio/builder.py`, `recipe.py`):** a language model describes a new object as a list of shapes. Every number is checked, Blender measures the result, the model corrects itself up to three times. Nothing a model writes is ever run as a program.
- **Walking:** a figure that enters or leaves is rendered in small pictures around it, over one picture of the place without it. The foot on the ground moves exactly as fast as the body, so nothing slides.
- **GPU auto-detection:** Blender automatically selects `OPTIX`, `CUDA`, `HIP`, `ONEAPI`, `METAL`, or falls back to CPU.

## Hardware & AI Engine Selection

`studio/hardware.py` inspects GPU vendor, VRAM, system RAM, and free disk space:

- **3D Clay Studio** — Works on any GPU (including 4 GB cards like GTX 1650 via `OPTIX`) and CPU fallback. Requires ~330 MB Blender download.
- **Light AI Engine (`setup --light`)** — `stable-diffusion.cpp` with `FLUX.2 Klein 4B` for local image generation on 4 GB+ GPUs (NVIDIA, AMD, Intel). Optional `--clips` adds `Wan 2.2 5B Turbo`.
- **Big AI Engine (`setup --ai`)** — Isolated `WanGP` environment for NVIDIA GPUs with 6 GB+ VRAM and 16–64 GB RAM (LTX 2.5 Distilled, Kandinsky 6 Lite, optional MiniMax H3).

## CLI Reference

| Command | Description |
|---|---|
| `setup` | Install core Python env, voice models, and camera models |
| `setup --3d` | Add Blender 3D studio (~330 MB) |
| `setup --light` | Add light AI picture engine (~5.5 GB) |
| `setup --ai` | Add WanGP local AI video engine (~60 GB, NVIDIA 6 GB+) |
| `check` | Print installed components, GPU/RAM/disk, and model advice as JSON |
| `parts` | List all discovered 3D extension parts |
| `parts --check` | Validate all 3D parts without rendering |
| `parts <name> --new <kind>` | Scaffold a new part (`thing`, `person`, `place`, `pose`, `move`, `film`) |
| `parts <name> --look` | Render multi-angle preview sheet for a part |
| `check-plan <plan.json> [--look]` | Validate a 3D plan and optionally render scene thumbnails |
| `import <folder or zip>` | Add downloaded 3D models with size, clay look, licence note and a face |
| `find <words>` | Search everything the 3D studio has |
| `build <name> "what it is"` | Build a new object or place from a recipe |
| `series [name]`, `packs` | Series with a memory, business packs |
| `make <plan.json> [--preview] [--quality draft\|auto\|final] [--share]` | Run pre-flight validation, build voice/3D/captions/music/MP4 (`--preview` stops at `runtime/looks/NAME.jpg`; `--quality` overrides one run in memory; `--share` also emits `PROJECT-small.mp4`) |
| `create "<idea>" [--preview] [--quality draft\|auto\|final] [--share]` | Generate a story plan from an idea and render it with the same per-run flags as `make` |
| `voices [en\|te\|hi\|ta]` | List available TTS voices |
| `set <key> <value>` | Configure settings (e.g. `stage_quality draft\|auto\|good\|high\|best`) |
| `test-services` | Verify connected API keys |
| `test-ai` | Benchmark local AI clip generation |

## Logs & Troubleshooting

| File | Contents |
|---|---|
| `runtime/blender.log` | Full Blender build & render tracebacks |
| `runtime/ai.log` | WanGP local AI engine logs |
| `runtime/little.log` | Light AI engine (`stable-diffusion.cpp`) logs |
| `runtime/services.log` | Online API errors (keys redacted) |
| `runtime/learned.json` | Cached benchmark timings and fallback decisions |

Delete `runtime/` to perform a clean reinstall without touching your `projects/` or `my-stories/`.
