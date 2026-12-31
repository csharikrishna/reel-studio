# Dependency Rules

These rules keep Reel Studio easy to test without Blender, GPUs, or live APIs. Some rules are enforced automatically by [`tests/test_architecture.py`](../../tests/test_architecture.py).

## Enforced Rules (CI)

1. **`bpy` isolation:** Only files under `studio/blender/` may import `bpy`, `bmesh`, `mathutils`, or `bpy_extras`. Core `studio/*.py` communicates with Blender solely via subprocess JSON commands in `studio/stage.py`.
2. **No top-level circular imports:** Top-level imports across `studio.*` must form a DAG (zero cycles). Lazy imports inside functions are tracked as technical debt in [DEPENDENCY_GRAPH.md](../reports/DEPENDENCY_GRAPH.md).
3. **Leaf module purity:** Leaf/extracted modules (`common`, `text`, `net`, `mastering`, `voice_acting`, `voice_align`) must **not** import orchestration, presentation, or Blender modules (`pipeline`, `server`, `stage`, `director`, `blender`).
4. **Valid internal doc links:** Every relative markdown link across root, `docs/`, `examples/`, `.agents/`, and `.github/` must resolve to an existing file.

## Design Guidelines (Review Conventions)

- Prefer injecting callbacks or passing plain dicts over importing `server`, `pipeline`, or `stage` from domain helpers.
- When extracting code from a large module (`voice.py`, `pipeline.py`, `director.py`), keep thin re-exports in the original module so callers and tests remain backwards compatible.
- Never put live HTTP/TTS/LLM calls at module import time.
- Avoid adding new `globals().update()` calls or mutable uppercase globals.
