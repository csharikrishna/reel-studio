# Architecture Baseline Report (`6920744` Pre-Refactor Snapshot)

> **Historical baseline snapshot:** Captured at `6920744b07a141a9cacbcbe29027daa01c25a650` *before* the `refactor/architecture-maintainability` extractions. See [ARCHITECTURE_UPGRADE_FINAL.md](ARCHITECTURE_UPGRADE_FINAL.md) for post-refactor metrics.

Snapshot date: `2026-12-31`  
Repository: `H:\reelstudio\ReelStudio`  
Branch: `refactor/architecture-maintainability` (tracking `origin/main`)  
HEAD commit: `6920744b07a141a9cacbcbe29027daa01c25a650` (`Merge pull request #7 from csharikrishna/feature/film-intelligence-upgrade`)  
Audit scope: **Read-only Phase 0 baseline** (no source code, tests, docs, or `parts/built/` modified).

---

## 1. Repository State (Measured Now)

| Item | Value |
|---|---|
| Branch | `refactor/architecture-maintainability` |
| HEAD | `6920744b07a141a9cacbcbe29027daa01c25a650` |
| Recent history | `6920744` Merge PR #7 (`feature/film-intelligence-upgrade`); includes audit fixes `732dba8`..`5151595` |
| Local branches | `main`, `refactor/architecture-maintainability` (`origin/main` at same HEAD) |
| Working tree | Clean for tracked files; **1 untracked directory**: `parts/built/` (6 `.py` files + 6 `.pyc` files) |
| `studio/` Python files | **57** files (**16,349** lines total across `studio/` and `studio/blender/`) |
| `studio/web/` | 1 file (`index.html`, 57,051 bytes) |
| `tests/` Python files | **12** files (`basics.py` + 11 `test_*.py` suites) + 3 JSON fixtures under `tests/fixtures/` |
| `parts/` non-pycache files | **74** files across root (28 incl. 2 preview JPEGs & `_mesh.py`), `built/` (6), `construction/` (8), `furniture/` (5), `homes/` (2), `hospital/` (7), `library/` (7), `restaurant/` (6), `school/` (5) |
| `examples/` | 16 story plans + `README.md` |
| `my-stories/` | 3 user story plans |
| `my-series/` | 1 series (`house-number-seven.json`) |
| `packs/` | 5 business packs (`construction`, `furniture`, `hospital`, `restaurant`, `school`) |
| `scripts/` | 1 file (`indic_parler_server.py`, 4,929 bytes) |
| `projects/` *(gitignored)* | 13 local project folders (not read or modified) |

### Untracked Generated Parts (`parts/built/`)
Pre-existing untracked files present in the working tree (left untouched):
- `parts/built/blue_dupatta.py` (1,191 B)
- `parts/built/brass_gear.py` (1,752 B)
- `parts/built/cement_teapot.py` (798 B)
- `parts/built/planet_earth.py` (1,153 B)
- `parts/built/river_stone.py` (408 B)
- `parts/built/stone_wall.py` (1,430 B)
- Plus `__pycache__/*.cpython-311.pyc` (6 bytecode files)

---

## 2. Runtime Environment (Measured Now)

| Component | Path / Source | Version / Details |
|---|---|---|
| Core Python venv | `runtime\env\Scripts\python.exe` | **Python 3.11.15** |
| Blender Python venv | `runtime\blender\Scripts\python.exe` | **Python 3.11.15** (`bpy` installed as a wheel; no standalone `blender.exe` under `runtime\`) |
| Blender hardware cache | `runtime\blender.json` | **Blender 5.0.1**, device **`OPTIX`**, **`NVIDIA GeForce GTX 1650`**, warmup `24.2s` |
| FFmpeg | `ffmpeg` on `PATH` | **ffmpeg 9.1-full_build-www.gyan.dev** (gcc 16.2.0, MSYS2) |
| System Python | `python` on `PATH` | **Python 3.12.10** (not used by studio launchers) |
| Other `runtime/` items | `runtime\` | `blender/`, `cache/`, `env/`, `looks/`, `models/`, `python/`, `stage-cache/`, `blender.json`, `blender.log`, `services.log`, `uv.exe`, `uvw.exe`, `uvx.exe`, `wishes.json` |

---

## 3. Baseline Verification Evidence (Measured Now)

Commands executed directly against `H:\reelstudio\ReelStudio` on `6920744`:

| Check | Command | Result | Notes |
|---|---|---|---|
| Syntax / bytecode check | `runtime\env\Scripts\python.exe -m compileall -q studio parts scripts` | **PASS** (exit 0) | No syntax errors across `studio/`, `parts/`, `scripts/` |
| Core regression suite | `runtime\env\Scripts\python.exe tests\basics.py` | **PASS** (exit 0) | All 53 checks printed `ok` (all 16 `examples/` + 3 `my-stories/` plans, series, packs, parts discovery, cache invalidation, dialogue/mouth/drama checks) |

### Not Re-Run in Phase 0
To keep Phase 0 fast, read-only, and zero-quota, the following were **not** re-run in this audit:
- `tests/test_*.py` suites (11 additional test files)
- `runtime\blender\Scripts\python.exe tests\test_framing.py`
- `STUDIO.bat check-plan ...`
- End-to-end Blender video renders or live LLM/TTS API calls

---

## 4. Historical Merged-Main Metrics (Reported, NOT Re-Measured Here)

The metrics below come from existing tracked reports in this repository and represent earlier runs **prior to this Phase 0 audit**:

### 4.1 PR #6 Render Optimization (`docs/reports/render-opt.md`)
- Hardware reported: Windows 10, NVIDIA GeForce GTX 1650 (4096 MiB), Blender 5.0.1, Cycles OptiX (`stage_quality=auto` → `720×1280`, 28 samples), cold-cache render of 8-scene `the-stone-payment`.
- `main` baseline (1 worker): 3D render **`347.77 s`**, total **`422.35 s`**, peak VRAM `1035 MiB`, depth `360×640`.
- `render-opt` default (1 worker): 3D render **`285.20 s` (−18.0%)**, total **`355.72 s` (−15.8%)**, peak VRAM `1035 MiB`, depth `720×1280` single-pass compositor Z.
- Audio: `-15.1 LUFS`, `-1.1 dBTP`, `5 ms` voice offset.

### 4.2 PR #7 Film Intelligence A/B Benchmark (`artifacts/before-after/COMPARISON.md`)
- Comparison: `main` (`93da484`) vs `feature/film-intelligence-upgrade` using frozen `artifacts/before-after/benchmark_plan.json` (8 scenes, `gemini:Achird` cached speech).
- Baseline wall time: **`365 s`** (`23.73 MB`, `1080×1920 @ 30 fps`, `39.93 s`).
- Upgraded wall time: **`331 s` (−9.3%)** (`23.94 MB`, `1080×1920 @ 30 fps`, `39.93 s`).
- Audio: `-15.1 LUFS`, `-1.1 dBTP`, `5 ms` voice offset, `problems: []`.
- Reported CI/QA checks in PR #7: `compileall`, `tests/basics.py`, `test_cast_and_direction.py` (12/12), `test_fact_accuracy.py` (19/19), `test_film_intelligence.py` (37/37), `test_framing.py` (env & Blender), `test_generation_reliability.py`, `test_render_opt.py`, `test_story_quality.py`, `test_timing.py`, `test_voice_continuity.py` — all PASS.

### 4.3 Earlier Story-5 Swarm Reports (`docs/reports/BASELINE_REPORT.md`, `FINAL_BENCHMARK_REPORT.md`, `QUALITY_SCORECARD.md`)
- Documented baseline defects on `story-5` (`baf4480`) across 3 projects (`where-the-night-goes`, `ten-years-of-unpaid-chai`, `glasses`), including V1 `peak_db: 0.1` clipping, V1 calm duration `61.0s` (+35.6% vs `45s`), V2 genre leakage, V2/V3 narrator voice switching, multi-actor `focus` cropping, and corrupted Tamil regex in `studio/stories.py`.

---

## 5. Module Size Distribution (Measured Now)

Top 15 largest Python modules in `studio/`:

| Lines | Bytes | File |
|---:|---:|---|
| 1,175 | 74,095 | `studio/stage.py` |
| 1,120 | 66,745 | `studio/blender/scene.py` |
| 1,043 | 80,706 | `studio/director.py` |
| 820 | 45,649 | `studio/voice.py` |
| 754 | 44,827 | `studio/pipeline.py` |
| 553 | 38,492 | `studio/blender/people.py` |
| 482 | 30,782 | `studio/render.py` |
| 479 | 22,072 | `studio/thumbnail.py` |
| 458 | 21,492 | `studio/metadata.py` |
| 447 | 30,310 | `studio/blender/things.py` |
| 430 | 23,597 | `studio/server.py` |
| 401 | 20,875 | `studio/blender/kit.py` |
| 398 | 38,591 | `studio/stories.py` |
| 394 | 29,022 | `studio/drama.py` |
| 374 | 22,155 | `studio/ai.py` |

These top 5 files (`stage.py`, `blender/scene.py`, `director.py`, `voice.py`, `pipeline.py`) account for **4,912 / 16,349 lines (30.0%)** of the entire `studio/` codebase.
