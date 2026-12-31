# ADR 0001: Incremental Modularization with Compatibility Re-Exports

- **Status:** Accepted
- **Date:** 2026-12-31

## Context

Reel Studio's `studio/` package grew rapidly across versions 4.0–5.3 and the Film Intelligence upgrade (`6920744`). Several modules (`stage.py`, `blender/scene.py`, `director.py`, `voice.py`, `pipeline.py`) accumulated multiple responsibilities (domain logic, LLM/TTS adapters, DSP, subprocess IO, and orchestration).

A big-bang directory move would break external scripts, docs, tests, and contributor workflows, and would risk regressing Blender OptiX performance (PR #6) or story/voice quality (PR #7).

## Decision

1. **Keep the flat `studio/` package layout** for now and extract focused, cohesive sibling modules (`voice_acting.py`, `voice_align.py`, `mastering.py`, `director_checks.py`, `blender/interactions.py`).
2. **Preserve backwards compatibility** by re-exporting extracted symbols from their original module (`voice.py`, `pipeline.py`, `director.py`, `Scene`).
3. **Lock down boundaries with lightweight stdlib tests** (`tests/test_architecture.py`) running in CI without Blender or GPUs.
4. **Fix concrete safety bugs inline** where isolated (e.g., `server.py` lock discipline and `Content-Length` validation; `stage_guide.faults()` reusing normalized `form`).

## Consequences

- Zero breaking changes for existing callers, CLI launchers, or test suites.
- Smaller, independently readable modules with clear dependency directions.
- Future refactors can safely break remaining lazy SCCs documented in [DEPENDENCY_GRAPH.md](../../reports/DEPENDENCY_GRAPH.md).
