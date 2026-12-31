# System Overview

Reel Studio turns a plain-language story idea, real photos, or a declarative JSON plan into a finished vertical video with voice, word-timed captions, music, and quality checks.

## Architecture Docs Index

- [Module Boundaries](MODULE_BOUNDARIES.md) — responsibilities of each package and extracted module
- [Data Flow](DATA_FLOW.md) — end-to-end flow from idea/plan to `video.mp4` and `result.json`
- [Dependency Rules](DEPENDENCY_RULES.md) — layering, `bpy` isolation, and cycle-free import rules
- [ADR 0001: Incremental Modularization](decisions/0001-incremental-modularization.md) — why we extract focused helpers with compatibility re-exports

## High-Level Runtime Architecture

1. **Entrypoints:** `STUDIO.bat` / `STUDIO.command` / `studio.sh` invoke `studio/__main__.py` (CLI) or `studio/server.py` (local web UI).
2. **Core Python env (`runtime/env/`):** Hosts story writing, validation, TTS, depth/AI orchestration, ffmpeg rendering, and quality checks. Never imports `bpy`.
3. **Isolated Blender env (`runtime/blender/`):** Invoked as a subprocess by `studio/stage.py` running `studio/blender/worker.py`. Builds procedural clay geometry, runs headless checks (`check.py`), and renders Cycles stills/patches.
4. **Optional AI engines:** `runtime/WanGP` (big NVIDIA video engine) and `little.py` (`stable-diffusion.cpp`) run as separate processes with learned fallbacks tracked in `runtime/learned.json`.
5. **Extensions (`parts/`):** Drop-in Python files (`thing`, `person`, `place`, `pose`, `move`, `film`) discovered via AST metadata inspection without importing arbitrary code outside Blender.

## Related References

- [../ARCHITECTURE.md](../ARCHITECTURE.md) — directory layout, CLI reference, and log files
- [../TESTING.md](../TESTING.md) — test suites and CI guardrails
- [../reports/ARCHITECTURE_BASELINE.md](../reports/ARCHITECTURE_BASELINE.md) — measured baseline snapshot
- [../reports/DEPENDENCY_GRAPH.md](../reports/DEPENDENCY_GRAPH.md) — AST import & coupling audit
