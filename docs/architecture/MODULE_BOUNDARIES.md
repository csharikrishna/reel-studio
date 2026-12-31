# Module Boundaries

Reel Studio keeps `studio/` modules organized by responsibility while preserving stable public imports through re-exports.

## Layers

| Layer | Modules | Responsibility |
|---|---|---|
| **Foundation (leaf)** | `common.py`, `text.py`, `net.py` | Shared settings/paths/logging, text normalization, HTTP helpers. Zero imports from upper layers. |
| **Pure helpers & extracted cores** | `voice_acting.py`, `voice_align.py`, `mastering.py`, `continuity.py`, `drama.py`, `timing.py`, `metadata.py`, `thumbnail.py` | Emotion/acting mapping, numpy word alignment, true-peak audio mastering & duration checks, continuity analysis, metadata/thumbnail helpers. |
| **Domain validation** | `director_checks.py` | Pure plan/staging checks and cleaners (`problems()`, `BANNED`, `FLAT`, `FAREWELL`, `_teller()`, `_diversify_cast()`, `_fix_dark_closeup()`, `_dedupe_held_things()`). Allowed domain deps (`continuity`, `drama`, `everyday`, `stage`, `stage_guide`, `stories`, `plan`); forbidden from importing `pipeline`, `server`, `director`, `blender`, `brains`, or `voice`. |
| **Domain & schema** | `stories.py`, `plan.py`, `dialogue.py`, `stage_guide.py`, `parts.py`, `library.py`, `packs.py`, `series.py`, `learning.py` | Story concept generation/guards, plan schema validation, speaker splitting/voices, semantic stage validation, 3D part/asset discovery. |
| **Providers & adapters** | `brains.py`, `cloud.py`, `voice.py`, `pictures.py`, `stock.py`, `music.py`, `sfx.py`, `enlarge.py`, `motion.py`, `ai.py`, `little.py`, `hardware.py`, `install.py` | LLM/TTS/image/video/SFX integrations, local GPU detection, isolated subprocess adapters. |
| **Orchestration & rendering** | `director.py`, `stage.py`, `builder.py`, `workshop.py`, `render.py`, `quality.py`, `pipeline.py` | End-to-end story writing, Blender subprocess management, recipe building, frame/caption/audio assembly, post-render checks. |
| **Presentation & CLI** | `server.py`, `create.py`, `__main__.py`, `selftest.py` | Local web UI HTTP server, CLI dispatch, startup diagnostics. |
| **Blender engine (isolated)** | `studio/blender/*.py` (`kit.py`, `people.py`, `things.py`, `places.py`, `festival.py`, `model.py`, `recipe.py`, `interactions.py`, `scene.py`, `check.py`, `worker.py`, `extra.py`) | Executed only inside `runtime/blender/`. Owns all `bpy`, `bmesh`, and `mathutils` usage. |

## Recently Extracted Modules

- **`studio/voice_acting.py`** — emotion patterns/profiles, `performance_for`, `map_performance`, `prepare_spoken_text` (re-exported by `voice.py`).
- **`studio/voice_align.py`** — pure numpy pause/sound/word-timing alignment helpers (re-exported by `voice.py`).
- **`studio/mastering.py`** — `PEAK_CEILING_DB`, true-peak limiting/clamping, and `check_duration` (re-exported by `pipeline.py`).
- **`studio/director_checks.py`** — domain validation module holding pure plan/staging checks and cleaners such as `BANNED`, `FLAT`, `FAREWELL`, `problems()`, `_teller()`, `_diversify_cast()`, `_fix_dark_closeup()`, `_dedupe_held_things()` (re-exported by `director.py`).
- **`studio/blender/interactions.py`** — transactional prop interaction and ownership state machine used by `Scene` in `studio/blender/scene.py`.
