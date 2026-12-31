# Render Optimization Benchmark Report (`main` vs `render-opt`)

Measured on `H:\reelstudio\ReelStudio` (`Windows 10`, `NVIDIA GeForce GTX 1650` `4096 MiB`, driver `621.47`, `8` logical CPU cores, `15.8 GB` RAM, `Blender 5.0.1`, `stage_quality = auto` → `720×1280`, `28` samples, `OPTIX`).

**Identical input for every run:** `projects/20261231-143939-the-stone-payment/plan.json` (8 scenes: `close+tilt` 9 steps, `then=True`, 2-person dialogue, `street` 12 fps walking, `truck_red`, `river_stone`, `stone_wall`), rendered cold-cache into isolated scratch directories and assembled with the exact same `gemini:Achird` audio track (`cq 28, maxrate 6M`).

---

## 1. Summary Comparison

| Metric | `main` (`baseline_main`) | **`render-opt` (`cycles_opt_1w`, default)** | `render-opt` (`cycles_opt_2w`) | `render-opt` (`eevee_1w`, no RT) |
| --- | ---: | ---: | ---: | ---: |
| **3D Render (cold cache)** | `347.77 s` (`5m 48s`) | **`285.20 s` (`4m 45s`, −18.0%)** | `287.84 s` (`+2.6 s` vs 1w) | `400.70 s` (`+15.2%` slower) |
| **Assemble + NVENC encode** | `74.58 s` | **`70.52 s`** | — | `76.49 s` |
| **Total (render + encode)** | `422.35 s` (`7m 02s`) | **`355.72 s` (`5m 56s`, −15.8%)** | — | `477.19 s` (`7m 57s`) |
| **Peak VRAM** | `1035 MiB` | **`1035 MiB`** | `2055 MiB` | `181 MiB` |
| **Avg GPU utilization** | `83.4%` | **`87.6%`** | `97.5%` (contended) | `3.3%` (headless GL/SW stall) |
| **Depth map (`near.png`)** | `360×640` (extra render) | **`720×1280` (single-pass)** | `720×1280` | `720×1280` |
| **MP4 size (`39.9 s`)** | `23.4 MB` | **`23.6 MB`** | — | `24.4 MB` |
| **Audio (`LUFS` / peak / offset)** | `-15.1` / `-1.1 dBTP` / `5 ms` | **`-15.1` / `-1.1 dBTP` / `5 ms`** | — | `-15.1` / `-1.1 dBTP` / `5 ms` |
| **Problems** | `[]` | **`[]`** | — | `[]` |

---

## 2. Per-Scene Cold-Cache Render Time (`OPTIX` vs `EEVEE`)

| Scene | Content | `main` (1w) | **`cycles_opt_1w`** | Change | `cycles_opt_2w` | `eevee_1w` |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| S1 | `shop`, `close`, `lamp`, `tilt` (9 steps) + warmup | `95.1 s` | **`81.3 s`** | **−14.5%** | `154.1 s` | `131.3 s` |
| S2 | `shop`, `medium`, **`then=True`**, `breathe`+`talk` | `60.7 s` | **`39.7 s`** | **−34.6%** | `90.0 s` | `51.4 s` |
| S3 | `shop`, `medium`, `talk`+`shake` | `20.9 s` | **`17.8 s`** | **−14.8%** | `33.1 s` | `23.1 s` |
| S4 | `street`, `wide`, **`walk=True`** (12 fps) | `46.7 s` | **`40.5 s`** | **−13.3%** | `90.6 s` | `56.1 s` |
| S5 | `street`, `medium`, `breathe` | `36.1 s` | **`30.4 s`** | **−15.8%** | `57.1 s` | `36.9 s` |
| S6 | `street`, `medium`, `breathe` | `28.7 s` | **`24.8 s`** | **−13.6%** | `49.9 s` | `33.5 s` |
| S7 | `shop`, `wide`, `lamp`, `truck_red`, `stone_wall` | `23.7 s` | **`19.4 s`** | **−18.1%** | `39.4 s` | `29.8 s` |
| S8 | `shop`, `medium`, `lamp`, `nod`+`breathe` | `33.1 s` | **`29.4 s`** | **−11.2%** | `55.3 s` | `36.4 s` |
| **Total wall** | **8 scenes** | **`347.77 s`** | **`285.20 s`** | **−18.0%** | `287.84 s` | `400.70 s` |

---

## 3. Quality Comparison (Frames, Depth, Audio)

- **`cycles_opt_1w` vs `main` (`baseline_main`):**
  - **S1:** `base.png` **`65.04 dB`** (`mean 79.5 → 79.5`), `a0-move0` **`47.03 dB`**
  - **S2:** `base.png` **`65.32 dB`** (`mean 126.6 → 126.6`), `then` actors reused `a0-blink.png` instead of re-rendering `b0-blink.png` + `b0-move0..4`, `a0-move0` **`48.05 dB`**
  - **S6:** `base.png` **`62.59 dB`** (`mean 124.3 → 124.4`), `a0-move0` **`47.49 dB`**
  - **S3:** `base.png` **`49.75 dB`**, `a0-move0` **`44.54 dB`**
  - **S4, S5, S7, S8:** `base.png` `33.54–35.44 dB` (mean shifted `±4–5` from `expose(limit=2)` stopping one pass earlier — visually indistinguishable side by side; S7 slightly brighter/cleaner)
  - **Depth (`near.png`):** All 8 scenes upgraded from `360×640` override render to **full `720×1280` single-pass compositor Z output** (`40.44–44.91 dB`, mean identical within `0.1`).
  - **Audio:** Identical (`-15.1 LUFS`, `-1.1 dBTP`, `5 ms` voice offset, `gemini:Achird`).
  - **Final encoded MP4 frame PSNR (`video.mp4`):**
    - `t=2.0 s`: `opt` **`40.64 dB`** | `eevee` `23.72 dB`
    - `t=8.0 s`: `opt` **`36.85 dB`** | `eevee` `17.35 dB`
    - `t=18.0 s`: `opt` **`33.45 dB`** | `eevee` `22.96 dB`
    - `t=26.5 s`: `opt` **`41.15 dB`** | `eevee` `23.69 dB`
    - `t=34.0 s`: `opt` **`34.09 dB`** | `eevee` `22.68 dB`
    - `t=38.0 s`: `opt` **`31.22 dB`** | `eevee` `22.42 dB`
- **`eevee_1w` vs `main`:**
  - `base.png` **`17.08–24.90 dB`** — visibly flatter shading, cooler teal walls in S2, less clay subsurface warmth, and noisier jar speculars in S7, while running **40% slower** than `cycles_opt_1w` on headless Windows (`bpy==5.0.1`).
  - First run with `use_raytracing=True` and 28 TAA samples was even slower (`S1: 163.6 s`, `S2: 77.0 s`, `S3: 37.9 s`, GPU util `2%`), so raytracing was turned off and TAA capped at `12`.

---

## 4. What Was Kept as Default vs Opt-In

1. **Enabled by default (`studio/blender/scene.py`):**
   - **Priority 1A:** Reuse unchanged actor patches in `_change()` (skips re-rendering `b{n}-blink` and `b{n}-move*`), plus exposure-seeded `again.expose(folder, limit=2)` on light/switch changes.
   - **Priority 1B:** Single-pass Blender 5.0 compositor Z depth (`_shoot_with_depth()` using `fo.format.media_type = "IMAGE"` + `NodeGroupOutput` so both `base.png` and `near.png` save cleanly; falls back to legacy `depth()` if needed).
   - **Priority 1C:** Lighter non-denoised `expose()` (`5` samples, `limit=2`).
   - **Priority 2D:** `patch_samples = max(samples // 2, 12)` (`14` at `high`) and `walk_samples = max(samples * 3 // 7, 12)` (`12` at `high`), keeping full `28` samples on `base.png`/`then.png`, opaque `alpha 1.0`, `9` `tilt` steps, `5` `breathe` steps, and `12 fps` walking.
2. **Kept opt-in (`studio/common.py`, `studio/stage.py`):**
   - `stage_workers: 1` (default) — `2` workers showed zero wall-time gain (`287.84 s` vs `285.20 s`) and doubled VRAM (`2055 MiB` vs `1035 MiB`) on this compute-bound GTX 1650. May help on faster GPUs with slower CPU setup.
   - `stage_engine: "cycles"` (default) — `"eevee"` is wired for experimentation, but is both slower and flatter than Cycles OptiX on headless Windows `bpy==5.0.1`.

---

## 5. Docker Evaluation (`dockerize or not?`)

Docker CLI **`29.9.2`** is installed on this laptop, **but the Docker Desktop daemon is not running** (`dockerDesktopLinuxEngine` unavailable), so no Docker image was built or benchmarked here.

- **Verdict for Windows + GTX 1650 (`4 GB`): Do NOT Dockerize for local rendering.**
  - WSL2 + NVIDIA Container Toolkit adds virtualization/IPC overhead and duplicates `~4–5 GB` (`bpy==5.0.1` + Python + FFmpeg + Kokoro + Playwright/deps) without speeding up a compute-bound GPU.
  - Headless Linux `BLENDER_EEVEE` also needs extra EGL/X11 libs (`libegl1`, `libgl1`, `libxrender1`, etc.), whereas native Windows runs Cycles OptiX directly.
- **When Docker *is* worth adding:** Cloud Linux GPU workers (RunPod, Modal, Vast.ai, CI), multi-node rendering, or standardized server deployments. If needed later, start from `nvidia/cuda:12.4.1-runtime-ubuntu22.04`, install `ffmpeg`, `python3.11`, `requirements.txt`, `bpy==5.0.1`, mount `runtime/stage-cache/` and `projects/` as volumes, and run Cycles OptiX (not EEVEE).
