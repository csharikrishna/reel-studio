# Swarm Architecture

Branch: `story-5` (base commit `baf4480` — *Version 5.0: plots, hooks and speaking characters*)  
Environment: Windows PowerShell 5.1, `runtime\env\Scripts\python.exe`, Blender runtime (`runtime\blender\Scripts\python.exe`)

## Pipeline Overview

```
idea / prompt
  -> studio/stories.py      (story drafting, genres, hook engine, factual accuracy checks)
  -> studio/drama.py        (ending intelligence, picture-word checks, continuity findings)
  -> studio/director.py     (scene plan generation, camera/shot rhythm, narrator inference)
       via studio/brains.py (LLM provider chain, cooldown/backoff, health tracking)
       + studio/stage_guide.py (framing & stage direction guidance)
       + studio/plan.py     (plan schema normalization)
       + studio/learning.py (optional retention/rating log — new)
  -> studio/dialogue.py     (speaker/narrator voice continuity, timing budget checks)
  -> studio/voice.py        (TTS provider chain, quota cooldowns, fallback notes)
  -> studio/blender/scene.py & people.py (3D staging, multi-actor camera framing, outfits)
  -> studio/stage.py        (composition/visibility helpers, stage constraints)
  -> studio/render.py       (overlays, title placement, final composition)
  -> studio/pipeline.py     (overlapped CPU _speech() + GPU _created(), ffmpeg mix & true-peak clamp)
```

## File Ownership & Swarm Boundaries

| Agent | Role | Owned Files | Must Not Edit |
|---|---|---|---|
| `@framing` | Character Framing & Blender Engine (Agent 03) | `studio/blender/scene.py`, `studio/blender/people.py`, `studio/render.py`, `studio/stage.py`, `tests/test_framing.py` | Story, director, voice, pipeline, plan |
| `@stories` | Story Writer Intelligence & Factual Accuracy (Agents 01 & 05) | `studio/stories.py`, `studio/drama.py`, `tests/test_story_quality.py`, `tests/test_fact_accuracy.py` | Director, brains, blender, render, stage, voice, pipeline, plan |
| `@voice` | Narration, Voice Continuity, AV Sync & Pipeline Audio (Agents 04 & 06) | `studio/dialogue.py`, `studio/voice.py`, `studio/pipeline.py`, `tests/test_voice_continuity.py`, `tests/test_timing.py` | Stories, drama, director, brains, blender, render, stage, plan |
| `@director` | Cinematic Director, Provider Reliability & Learning (Agents 02, 07 & 09) | `studio/director.py`, `studio/brains.py`, `studio/stage_guide.py`, `studio/plan.py`, `studio/learning.py`, `tests/test_generation_reliability.py` | Stories, drama, blender, render, stage, dialogue, voice, pipeline |
| `@qa` | Independent QA Verifier, Audit Documenter & Final Reviewer (Agents 08 & 10) | `SWARM_STATUS.md`, `SWARM_ARCHITECTURE.md`, `BASELINE_REPORT.md`, `SWARM_TASKS.md`, `QUALITY_SCORECARD.md`, `CHANGELOG_SWARM.md`, `FINAL_BENCHMARK_REPORT.md` | All `studio/*` and `tests/*` |

## Cross-Agent Interfaces

1. `@stories` publishes new helper signatures (hook evaluator, fact check, genre guard) on the board for `@director` to wire into `studio/director.py`.
2. `@framing` preserves backwards compatibility across existing plans and the 66 non-private part scripts under `parts/` (note: untracked `parts/built/` existed pre-swarm from baseline generation).
3. `@voice` keeps CPU `_speech()` overlapped with GPU Blender `_created()` in `studio/pipeline.py` with clean `speech_notes` merging and explicit fallback notes.
4. `@qa` verifies diffs, runs `compileall`, `tests/basics.py`, all new `tests/test_*.py` suites, and `STUDIO.bat check-plan` on key stories before signing off.

## Security & Repo Hygiene

- Never print, log, or commit `settings.json`, `runtime/`, `projects/`, or API keys.
- Unit tests mock HTTP 429/503 responses and do not burn live Gemini TTS/LLM quota.
- Do not push or merge branches during swarm execution.
