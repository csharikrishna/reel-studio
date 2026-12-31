# Dependency Rules

These rules keep Reel Studio easy to test without Blender, GPUs, or live APIs. Some rules are enforced automatically by [`tests/test_architecture.py`](../../tests/test_architecture.py).

## Enforced Rules (CI)

1. **`bpy` isolation:** Only files under `studio/blender/` may import `bpy`, `bmesh`, `mathutils`, or `bpy_extras`. Core `studio/*.py` communicates with Blender solely via subprocess JSON commands in `studio/stage.py`.
2. **No top-level circular imports:** Top-level imports across all `studio/**/*.py` (including `studio/blender/`) must form a DAG (zero cycles). Known legacy lazy-import SCCs are explicitly allowlisted in `tests/test_architecture.py` (`KNOWN_LEGACY_LAZY_SCCS`) and tracked in [DEPENDENCY_GRAPH.md](../reports/DEPENDENCY_GRAPH.md); any new or expanded lazy SCC fails CI.
3. **Layer purity:**
   - **Leaf/extracted modules** (`common`, `text`, `net`, `mastering`, `voice_acting`, `voice_align`) must **not** import orchestration, presentation, or Blender modules (`pipeline`, `server`, `stage`, `director`, `blender`).
   - **Domain validation modules** (`director_checks`) may depend on domain modules (`continuity`, `drama`, `everyday`, `stage`, `stage_guide`, `stories`, `plan`), but must **not** import `pipeline`, `server`, `director`, `blender`, `brains`, or `voice`.
4. **Valid internal doc links:** Every relative inline/image/reference markdown link and heading fragment must resolve to an existing file or heading.

## Design Guidelines (Review Conventions)

- Prefer injecting callbacks or passing plain dicts over importing `server`, `pipeline`, or `stage` from domain helpers.
- When extracting code from a large module (`voice.py`, `pipeline.py`, `director.py`), keep thin re-exports in the original module so callers and tests remain backwards compatible.
- Never put live HTTP/TTS/LLM calls at module import time.
- Avoid adding new `globals().update()` calls or mutable uppercase globals.
