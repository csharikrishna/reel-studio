# Testing Guide

Reel Studio splits verification into fast Python tests (run in CI without Blender or GPUs) and headless Blender integration tests.

## Quick Commands (Windows PowerShell)

```powershell
# Syntax check across all Python code
runtime\env\Scripts\python.exe -m compileall -q studio parts scripts

# Architecture guardrails (no Blender required)
runtime\env\Scripts\python.exe tests\test_architecture.py

# Fast smoke suite (no Blender, voice, or GPU required)
runtime\env\Scripts\python.exe tests\basics.py

# Run all non-Blender tests
Get-ChildItem tests\*.py | ForEach-Object { runtime\env\Scripts\python.exe $_.FullName }

# Run real headless Blender tests
runtime\blender\Scripts\python.exe tests\test_blender_interactions.py
runtime\blender\Scripts\python.exe tests\test_framing.py
```

On macOS / Linux, replace `runtime\env\Scripts\python.exe` with `runtime/env/bin/python` (and likewise for Blender).

## Test Suites

| File | Scope | Blender needed? |
|---|---|---|
| `tests/test_architecture.py` | `bpy` isolation, top-level cycle detection, leaf-layer boundaries, internal markdown links | No |
| `tests/basics.py` | End-to-end smoke checks for plan validation, drama, text, timing, and studio helpers | No |
| `tests/test_story_quality.py` | Story quality, genre guards, hook engine, Tamil regex, ending intelligence | No |
| `tests/test_fact_accuracy.py` | Explainer factual verification (mocked, no live API calls) | No |
| `tests/test_cast_and_direction.py` | Cast diversity, speaker presence, prop checks, dark close-up handling | No |
| `tests/test_film_intelligence.py` | Continuity, timing reconciliation, metadata, thumbnails, hybrid routing | No |
| `tests/test_generation_reliability.py` | Provider cooldowns, director hygiene, `learning.json` helper | No |
| `tests/test_voice_continuity.py` | Voice continuity, narrator mouth sync, TTS quota cooldowns (mocked HTTP) | No |
| `tests/test_timing.py` | Duration target checks and audio true-peak clamping | No |
| `tests/test_remediation.py` | Regression tests for Film Intelligence remediation (P0–P3) | No |
| `tests/test_render_opt.py` | Render-opt settings, actor-patch reuse, parallel/engine wiring | No |
| `tests/test_server_safety.py` | `Studio.jobs` thread-safety, pending-job pruning, atomic delete/enqueue exclusion, strict HTTP `Content-Length` | No |
| `tests/test_extraction_compatibility.py` | Baseline symbol parity, `FAREWELL` regex, mock seams, `timing`/`stories`/`stage_guide` contracts | Partial (`Scene` parity runs under Blender) |
| `tests/test_framing.py` | Multi-person visibility, title safe band, continuity, quality settings | Partial (runs `bpy` checks under Blender) |
| `tests/test_blender_interactions.py` | Real headless Blender prop interactions, ownership, mixed `then` transitions | Yes (`SKIP` + exit 0 without `bpy`) |

## CI Coverage & Conventions

- GitHub Actions (`.github/workflows/ci.yml`) runs on Ubuntu without Blender or GPUs: syntax compilation, launcher checks, every `tests/*.py` script, story JSON validation, and AST checks on `parts/` metadata headers.
- Tests must **never** burn live paid API or Gemini TTS quota; mock HTTP calls instead.
- `tests/test_blender_interactions.py` exits `0` with `SKIP:` when `bpy` is absent. Run it locally with `runtime\blender\Scripts\python.exe` after touching `studio/blender/`.
- Never commit `settings.json`, `runtime/`, `projects/`, or API keys in fixtures.
