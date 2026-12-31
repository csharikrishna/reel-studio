# 3D Rendering Optimization Guide

This document explains why Reel Studio's 3D clay renders take **~5–7 minutes per 9-scene video** on an `NVIDIA GeForce GTX 1650` (`4.0 GB` VRAM) while using only **0.3–0.5 GB of VRAM**, what is already optimized, and a concrete ranked roadmap for speeding up rendering without losing visual quality.

> **Status:** Reference & implemented PR #6 optimizations (covered by [`tests/test_render_opt.py`](../tests/test_render_opt.py)). Key optimizations now live in the codebase:
> - `studio/blender/scene.py`: `expose(folder, limit=2)` (capped exposure iterations), `_shoot_with_depth(folder, samples)` (single-pass compositor Z-depth extraction), `_change(..., previous_actors=None)` (reuses unchanged actor patches), `_render_setup(engine="cycles")` (supports optional `eevee`).
> - `studio/blender/worker.py`: automatic backend priority `OPTIX` -> `CUDA` -> `HIP` -> `METAL` -> `ONEAPI` -> `CPU`.
> - `studio/stage.py`: `QUALITY` presets (`draft`/`good`/`high`/`best`), `_trim_cache()` LRU eviction, and optional `stage_workers` (1–2 workers).
>
> Sections below retain the original pre-PR #6 baseline measurements and analysis for historical context.

---

## 1. Current Baseline & Hardware Reality

Measured on `H:\reelstudio\ReelStudio` (`Windows 10`, `NVIDIA GeForce GTX 1650` 4.0 GB VRAM, `15.8 GB` RAM, `Blender 5.0.1`, `stage_quality = auto` → `720×1280`, `28` samples, `OPTIX`):

| Run | Scenes | Render + Encode (`took_seconds`) | Notes |
| --- | ---: | ---: | --- |
| `20261231-121918-why-is-my-sky-black` | 9 | `381 s` (`6m 21s`) | `auto` 720×1280, `am_michael` |
| `20261231-122734-the-silent-payback` | 9 | `342 s` (`5m 42s`) | `auto` 720×1280, `am_michael` |
| `20261231-123441-late` | 9 | `417 s` (`6m 57s`) | `auto` 720×1280, `te-IN-MohanNeural` |

Final assembly (`"Drawing the video"` in `studio/pipeline.py` — `cv2.remap`, warps, captions, mixing, `h264_nvenc` encode) accounts for roughly **45–70 s** of the total; Blender Cycles accounts for the rest.

### Why VRAM stays at 0.3–0.5 GB

Low VRAM usage **does not** mean the GPU is idle:

- Procedural clay scenes are tiny in memory (simple procedural meshes, procedural shaders, no 4K PBR texture sets).
- Cycles only holds the current scene's geometry, one `720×1280` frame buffer, and the OptiX denoiser buffer in VRAM.
- On a GTX 1650 (Turing TU117, **no hardware RT cores**), Cycles is **compute-bound** (software ray tracing + AI denoising per pixel), **not memory-bound**.
- **Forcing more data into VRAM will not speed up Cycles.** Speedups come from fewer ray-traced render calls, fewer wasted samples, overlapping CPU work with GPU work, or switching to a rasterized renderer (`EEVEE Next`).

---

## 2. Where Every Scene Spends Its Time (Pre-PR #6 Baseline)

Each 3D scene runs serially inside one Blender process (`studio/blender/worker.py`, lines 73–87) and triggers multiple separate `bpy.ops.render.render(write_still=True)` calls (`studio/blender/scene.py`):

| Stage | File / Lines | Calls per Scene | Current Settings |
| --- | --- | --- | --- |
| Auto-exposure | `studio/blender/scene.py:486-499` (`expose`) | Up to **3 renders** | `10` samples each at tiny `%`, writes `tiny.png` and reads back from disk each pass |
| Main frame | `studio/blender/scene.py:579-583` (`still`) | **1 full render** | `720×1280`, `28` samples (`QUALITY["high"]`), OptiX denoise |
| Depth map | `studio/blender/scene.py:501-520` (`depth`) | **1 extra render** | `50%` res, `2` samples, swaps `material_override`, disables/re-enables DoF & denoise |
| Actor patches (`_act`) | `studio/blender/scene.py:604-625` (`_act`) | **1 blink + N moves per actor** | `patch_samples = max(samples * 2 // 3, 16)` → **18 samples** each at `high`. Currently `tilt` = **9 patches**, `breathe` = **5 patches**, `SPEAK` = **3 patches** |
| Walking (`_walk`) | `studio/blender/scene.py:627-693` (`_walk`) | **1 bare + 5–30 step patches** | `walk_samples = max(samples // 2, 16)` → **16 samples** each at `12 fps` |
| Mid-scene change (`_change`) | `studio/blender/scene.py:696-733` (`_change`) | **4 transition patches + full `_act()` rerun on every actor** (or full `Scene` rebuild + second `expose()` + `then.png` on light/switch changes) | `18` samples per patch; re-renders `b0`, `b1`, … even for actors whose state did not change |
| Serial worker loop | `studio/blender/worker.py:73-87` | 1 shot at a time | Scene 1 also absorbs OptiX kernel/shader warmup (which causes initial ETA spikes to 15–20 min before dropping) |

Every separate `bpy.ops.render.render()` pays fixed overhead: depsgraph/BVH sync, kernel dispatch, denoiser run, and PNG disk encode/write.

---

## 3. Already Optimized (Keep These)

- **Cycles matte-clay bounce limits** (`studio/blender/scene.py:444-456`): `max_bounces=4`, `diffuse_bounces=2`, `glossy_bounces=2`, `transmission_bounces=4`, `transparent_max_bounces=4`, `volume_bounces=0`, caustics disabled, `adaptive_threshold=0.05`, `sample_clamp_indirect=6`, PNG `compression=1`, `use_persistent_data=True`.
- **Backend order** (`studio/blender/worker.py:25-39`): `OPTIX` is tried first and already outperforms `CUDA` on this GTX 1650 after warmup.
- **Preset sample counts** (`studio/stage.py:392`): `QUALITY = {"draft": (432, 12), "good": (540, 24), "high": (720, 28), "best": (1080, 48)}`.
- **Shared cross-project stage cache** (`studio/stage.py:393-424`): `runtime/stage-cache/` with `2.5 GB` LRU eviction via `_trim_cache()`.
- **CPU/GPU overlap** (`studio/pipeline.py`): `_speech()` runs on a background thread while Blender renders 3D scenes on GPU.
- **Hardware video encoding**: `ffmpeg` uses `h264_nvenc` when available.

---

## 4. Optimization Roadmap (Historical Plan vs Implemented PR #6)

### Priority 1 — Zero-Loss Cycles Wins (Keep Exact Visual Quality)

#### A. Skip redundant `_act()` work inside `_change()`
- **Estimated gain:** **~25–40% faster** on scenes with `then`.
- **Quality impact:** **None.**
- **Problem:** In `studio/blender/scene.py:728-733`, `_change()` re-runs `_act(folder, f"b{number}", samples, actor, state)` for **every actor**, even when that actor's face, pose, held prop, light, and `does` move did not change between the start and end of the scene.
- **Plan:**
  - Compare each actor's effective state before and after `then` (`form` vs `later[actor.name]`) plus whether lighting/switches changed (`new_light or lit or switched`).
  - For unchanged actors in a pose-only `then` (no full rebuild), **reuse the `a{number}` patch metadata and PNG references** directly in `out["actors"]` instead of re-rendering `b{number}-blink` and `b{number}-move*`.
  - When `new_light or lit or switched` triggers a full `again = Scene(...)`, compute a fast exposure estimate from the previous scene's exposure offset (or cap `again.expose()` to 1 confirmation pass) instead of running up to 3 full `expose()` iterations from scratch.
- **Risk / Watch-outs:** Check `StageShot._state()` in `studio/stage.py` so reused patch paths resolve relative to the same scene cache folder (they do — both `a{n}` and `b{n}` live in the same `folder`).

#### B. Extract `depth` from the base render pass instead of a second render
- **Estimated gain:** **~10–15% faster** overall (removes 1 render call + material override swap per scene).
- **Quality impact:** **None** (potentially cleaner depth edges at full resolution).
- **Problem:** `depth()` (`studio/blender/scene.py:501-520`) runs a separate `bpy.ops.render.render()` with `layer.material_override = material`, then toggles DoF and denoising off and back on.
- **Plan:**
  - Enable `view_layer.use_pass_mist = True` (or `use_pass_z = True`) matching the current `self.sharp * 0.60` normalization.
  - Route the Mist/Z pass through Blender's compositor (`CompositorNodeOutputFile`) during the existing `base.png` render, saving `near.png` directly in the same pass.
  - Verify `near.png` polarity (white = near, black = far, matching `StageShot`) and value range against an existing Cycles `depth()` output before removing the override render.
  - Keep the old `depth()` path as a fallback if any Blender version/compositor setting differs.

#### C. Trim `expose()` overhead and disk round-trips
- **Estimated gain:** **~5–10% faster** per scene (especially noticeable on short scenes).
- **Quality impact:** **None** (exposure convergence stays within `±0.12` EV).
- **Problem:** `expose()` (`studio/blender/scene.py:486-499`) runs up to 3 renders at `10` samples each, writing and reloading `tiny.png` every iteration.
- **Plan:**
  - Lower `expose()` samples from `10` → `4–6` (an 80th-percentile luminance average across the center frame does not need denoised 10-sample accuracy).
  - Disable denoising during `expose()` (`use_denoising = False`), restoring it right after.
  - Cap iterations at `2` (or seed initial exposure per `(self.place, self.time, self.light)` from a cached table measured once).
  - Optional: read pixels straight from `bpy.data.images["Render Result"]` instead of writing/loading `tiny.png` (keep a quick check for `Render Result` availability in headless Blender 5.0).

---

### Priority 2 — Low-Risk Compute Wins (Minimal Visual Trade-off)

#### D. Right-size `patch_samples` for tiny animated patches
- **Estimated gain:** **~15–25% faster** on scenes with `tilt` (9 patches), `breathe` (5 patches), `SPEAK` (3 patches), or `blink`.
- **Quality impact:** **Negligible** (verify side-by-side crops before merging).
- **Problem:** `patch_samples = max(samples * 2 // 3, 16)` renders every tiny head/eye/mouth patch at **18 samples** (even higher than `draft` full frames!). Since Version 5.2 increased `tilt` from 5 → **9** opaque patches and `breathe` from 3 → **5** opaque patches, patch rendering became a much larger share of total scene time.
- **Plan:**
  - Test lowering `patch_samples` in `_act()` (and transition steps in `_change()`) to `max(samples // 2, 12)` — i.e., **14 samples** at `high` (720p) — and **10–12 samples** for fast `blink`/`breathe`/`tilt` patches.
  - Keep **full `samples` (`28`)** on `base.png` and `then.png`, and keep **opaque patches (`alpha 1.0`)** and **9 `tilt` / 5 `breathe` steps** untouched (per Version 5.2 fix — do not reintroduce double-face alpha blending).
  - Check PSNR and zoomed crops on a `close` + `tilt` scene (reusing `tilt_10fps.jpg` style comparison).
  - Do the same check for `_walk()`: compare `12` vs `16` samples on moving feet/faces (`12 fps` walking speed preserved).

#### E. Benchmark 2 parallel Blender worker processes (actually use spare VRAM)
- **Estimated gain:** **~15–30% faster** (overlaps CPU scene-building, depsgraph setup, `expose()` decode, and PNG writes on worker B while worker A ray-traces on GPU).
- **Quality impact:** **None.**
- **VRAM budget:** 2 workers × ~0.4–0.5 GB = **~1.0 GB / 4.0 GB** (comfortable headroom on GTX 1650).
- **Plan:**
  - In `studio/stage.py:render()`, partition `missing` shots across **2** `_run(...)` worker subprocesses when `total >= 4` and GPU VRAM `>= 3.5 GB` (keep **1** worker on CPU or `< 3.5 GB` VRAM, and never spawn 3+ workers on a 4 GB card).
  - Guard `KNOWN` writes and progress updates with a lock; aggregate `done`/`failed` events across workers cleanly.
  - **Benchmark first** against 1 worker on the same 9-scene plan (`why-is-my-sky-black` cold cache) — if GTX 1650 contention slows total wall time or hurts stability, keep behind a config flag (`stage_workers`, default `1`).
  - Note: first-time OptiX warmup still runs once per process, so gains only show up on multi-scene cold renders (`>= 4` scenes).

---

### Priority 3 — Major Architectural Option (Different Shading Look)

#### F. Optional `EEVEE Next` fast render engine
- **Estimated gain:** **~5–10× faster** (~30–60 s for a 9-scene video on GTX 1650).
- **Quality impact:** **Noticeably different look** (rasterized lighting/shadows/SSS instead of Cycles path tracing).
- **Plan (opt-in only — do not replace Cycles silently):**
  - Add a `stage_engine` setting (`cycles` default, `eevee` optional, or tie `eevee` to a fast preview mode).
  - Configure `BLENDER_EEVEE_NEXT` in `studio/blender/scene.py` (`_render_setup()`), testing transparency/glass (`lantern`, `glasses`), emissive screens (`robot`, `phone`), `glow`/`dark` lighting, and shadow softness (`expose()` calibration will likely need separate targets).
  - Render a 3×3 side-by-side comparison against Cycles on:
    - `my-stories/i-lied-to-a-little-boy.json` (glass/screens/close-ups)
    - `examples/eleven-minutes.json` (walking + indoor lighting)
    - `20261231-121918-why-is-my-sky-black` (outdoor moon + `spot`/`dark`)
  - Only promote as a default if the clay look holds up visually.

---

### Priority 4 — Minor / Trade-off Options

| Option | File | Expected Gain | Trade-off | Recommendation |
| --- | --- | --- | --- | --- |
| Use `stage_quality good` (`540×960`, 24s) | `studio/stage.py:392` | ~1.8–2× faster Cycles (44% fewer pixels) | Slight softening on thin lantern wires & eyebrows | User-selectable only; keep `auto` at `720×1280` |
| PNG `compression = 0` for local cache | `studio/blender/scene.py:456` | ~1–3% CPU | Larger temp PNGs in `runtime/stage-cache/` | Low priority |
| Cache `base.png` exposure seed by `(place, time, light)` | `studio/blender/scene.py:486` | Saves 1–2 tiny renders | May miss unusual dark props | Bundle with **C** |
| Switch `OPTIX` → `CUDA` | `studio/blender/worker.py:25` | **Slower** on GTX 1650 after warmup | Loses OptiX AI denoiser | Keep `OPTIX` |
| Force higher VRAM allocation | — | **0%** | None / wasteful | Skip |
| CPU optimization of `pipeline.py` `_draw()` | `studio/pipeline.py` | Saves part of the ~45–70 s final encode | Moderate complexity (parallel frame pool tuning) | Profile before touching |

---

## 5. Recommended Implementation Order

When picking this work up later, implement and benchmark **one change at a time** on a dedicated branch:

1. **A** — Reuse unchanged actor patches in `_change()` + lighter `again.expose()`.
2. **B** — Single-pass `base.png` + `near.png` via Mist/Z compositor output.
3. **C** — Lighter `expose()` (`4–6` samples, no denoise, max 2 passes).
4. **D** — Test `patch_samples = max(samples // 2, 12)` on `_act()`/`_change()` (and check `_walk()`).
5. **E** — Benchmark 2-worker `stage.render()` behind `stage_workers` flag.
6. **F** — Prototype `EEVEE Next` as an optional `stage_engine = eevee` mode with side-by-side renders.

Expected combined result on GTX 1650:
- **Cycles (A + B + C + D + E):** **~5–7 min → ~2.5–3.5 min** (same clay look).
- **EEVEE Next (F, opt-in):** **~5–7 min → ~30–60 s** (different shading look).

---

## 6. Verification & Benchmark Protocol

Before and after each optimization, run the exact same cold-cache test so numbers are comparable:

1. **Tests (must stay green):**
   ```powershell
   runtime\env\Scripts\python.exe -m compileall -q studio parts scripts
   runtime\env\Scripts\python.exe tests\basics.py
   runtime\env\Scripts\python.exe tests\test_framing.py
   runtime\blender\Scripts\python.exe tests\test_framing.py
   ```
2. **Cold-cache timing benchmark:**
   - Clear only the target scene folders (or render to a scratch cache directory) without deleting unrelated user data.
   - Time a fixed 9-scene plan (`20261231-121918-why-is-my-sky-black/plan.json` or `examples/eleven-minutes.json`) at `stage_quality = auto` (`720×1280`).
   - Record: total wall time, per-scene `done.seconds` from `worker.py`, peak VRAM (`nvidia-smi`), and final encode duration.
3. **Visual regression check:**
   - Compare before/after frames side by side (zoomed crops on faces, glasses, eyebrows, thin props like lantern wires, and `tilt` frames at 10 fps).
   - Measure PSNR on `base.png`, `near.png` (depth polarity & smoothness), and at least one `then` scene.
   - Verify no double faces, no exposed dark-scene crushing, and no lighting shifts.
4. **Update `studio/stage.py` `VERSION`:** bump `VERSION` only if an optimization intentionally changes rendered pixel output so stale cache folders invalidate cleanly.
