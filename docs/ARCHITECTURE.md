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
| `studio/` | Core application modules (`pipeline.py`, `stage.py`, `voice.py`, `render.py`, `quality.py`, `parts.py`, `workshop.py`, `hardware.py`, etc.) |
| `studio/blender/` | Blender 5.x Python scene builder (`kit.py`, `people.py`, `things.py`, `places.py`, `check.py`) |
| `parts/` | Drop-in 3D extensions (1 Python file per character, object, place, pose, move, or animated film). Auto-discovered at runtime |
| `examples/` | 13 complete reference JSON story plans |
| `my-stories/` | User-authored story plans (includes `fridge-scared-of-dark.json`) |
| `assets/` | Bundled Anek fonts (Latin, Devanagari, Telugu, Tamil, Clay) and Real-ESRGAN ONNX upscaler |
| `sample/` | Sample photos, clips, and demo plans |
| `docs/screenshots/` | Showcase renders from the 3D clay video |
| `runtime/` *(ignored)* | Isolated local environment: Blender, Python venv, voice models, AI engines, logs, and lookbooks |
| `projects/` *(ignored)* | Finished renders (`video.mp4`, `cover.jpg`, `plan.json`, `result.json`, scene cache) |
| `settings.json` *(ignored)* | User preferences and optional API keys |

## 3D Scene Engine (`studio/stage.py` + `studio/blender/`)

Each 3D video is defined declaratively as JSON with two main sections:

- **`players`** — cast definitions (`type`, `colour`, `second`, `skin`, `hair`, `clothes`, `extras`)
- **`scenes`** — spoken lines (`say`, `strong`, `acting`, `pause`, `effect`) paired with a `stage` dictionary:
  - `place`, `time`, `weather`, `light` (`natural`, `lamp`, `dark`, `glow`, `spot`, `party`)
  - `shot` (`far`, `wide`, `full`, `medium`, `close`, `extreme`), `angle`, `focus`
  - `people` (up to 3 characters with `at`, `face`, `pose`, `holds`, `does`, `look`, `on`)
  - `things` (props with `what`, `at`, `size`, `colour`, `face`, `on`)
  - `then` — timed state change triggered on an exact spoken word in `on`
  - `film` — procedural animated shot from `parts/` (e.g., `coin_rain`, `clay_words`, `growth_bars`, `night_ride`, `school_run`)

### Key Engineering Details

- **Check before rendering:** `check-plan` runs `studio/blender/check.py` to build geometry without ray-tracing, measuring bounding boxes to catch cut-off faces, floating/covered eyes, or misplaced props in seconds.
- **Lookbooks (`--look`):** Generates a single contact sheet (`runtime/looks/<name>.jpg`) with fast preview renders of every scene.
- **Incremental caching:** Rendered 3D scene frames are fingerprinted and cached inside the project directory; editing one scene only re-renders that scene.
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
| `make <plan.json>` | Build voice, 3D scenes / visuals, captions, music, and final MP4 |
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
