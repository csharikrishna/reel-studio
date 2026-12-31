# Repository Structure Audit (`6920744` Pre-Refactor Snapshot)

> **Historical baseline snapshot:** Captured at `6920744b07a141a9cacbcbe29027daa01c25a650` *before* the `refactor/architecture-maintainability` extractions. See [ARCHITECTURE_UPGRADE_FINAL.md](ARCHITECTURE_UPGRADE_FINAL.md) for post-refactor metrics.

Snapshot date: `2026-12-31`  
Branch: `refactor/architecture-maintainability` (HEAD `6920744b07a141a9cacbcbe29027daa01c25a650`)  
Audit scope: **Read-only Phase 0 structural review** (no files moved or modified).

---

## 1. Actual Directory Tree (Top-Level & Key Subfolders)

```text
ReelStudio/
├── .agents/skills/reel-studio-3d/   # Agent skill instructions (SKILL.md)
├── .github/
│   ├── ISSUE_TEMPLATE/              # bug_report.yml, new_part_or_story.yml
│   ├── workflows/ci.yml             # compileall, launchers, tests/*.py, JSON & parts AST checks
│   └── PULL_REQUEST_TEMPLATE.md
├── artifacts/
│   └── before-after/                # Tracked comparison images/JSON/HTML/MD + ignored *.mp4 & cache/
├── assets/
│   ├── 3d/                          # Source 3D model packs (gltf/glb + textures + SOURCE.json)
│   ├── fonts/                       # Bundled Anek fonts (Latin/Devanagari/Tamil/Telugu/Clay + OFL.txt)
│   └── models/                      # photo-enlarger.onnx + license
├── docs/
│   ├── 3D-ASSETS.md
│   ├── ARCHITECTURE.md
│   ├── RENDER-OPTIMIZATION.md
│   ├── reports/                     # 10 historical markdown reports (5.2, 5.3, swarm, render-opt, benchmarks)
│   └── screenshots/                 # 9 JPGs + demo-reel.gif
├── examples/                        # 16 reference story plans + README.md
├── my-series/                       # 1 user series JSON (house-number-seven.json)
├── my-stories/                      # 3 user story JSONs
├── packs/                           # 5 trade/business packs JSON
├── parts/                           # Auto-discovered 3D extensions (Python modules)
│   ├── *.py                         # 25 parts + _mesh.py + 2 overview JPGs
│   ├── built/                       # UNTRACKED: 6 runtime-generated .py parts (+ __pycache__)
│   ├── construction/                # 8 parts
│   ├── furniture/                   # 5 parts
│   ├── homes/                       # 2 parts
│   ├── hospital/                    # 7 parts
│   ├── library/                     # 7 parts (wrappers referencing assets/3d/)
│   ├── restaurant/                  # 6 parts
│   └── school/                      # 5 parts
├── projects/                        # IGNORED: 13 local rendered video folders
├── runtime/                         # IGNORED: venv, blender wheel, models, caches, logs, uv.exe
├── sample/                          # Demo clock.json, plan.json, film/ clips, photos/
├── scripts/                         # indic_parler_server.py (optional standalone TTS server)
├── studio/                          # 46 top-level .py modules (flat namespace)
│   ├── blender/                     # 11 .py modules running inside Blender's Python
│   └── web/index.html               # Single-file web UI (57 KB)
├── tests/                           # 12 .py test files + fixtures/ (3 JSONs)
├── 3D-GUIDE.md                      # Root-level 3D authoring guide
├── AGENTS.md                        # Root-level contributor/agent instructions
├── CLAUDE.md                        # 15-byte redirect/stub
├── CONTRIBUTING.md
├── GET-STARTED.md
├── LICENSE / LICENSES.md
├── README.md
├── SETUP-PROMPT.md
├── STORY-GUIDE.md
├── STUDIO.bat / STUDIO.command / studio.sh
├── requirements.txt
└── settings.json                    # IGNORED: local config & API keys
```

---

## 2. Purpose of Major Folders

| Folder | Purpose | Status |
|---|---|---|
| `studio/` | Core app: CLI, HTTP server, LLM orchestration, story/drama/dialogue, TTS/timing, planning, 3D stage form/validation, AI/photo media, FFmpeg rendering, QA, publishing | **Overcrowded flat package** (46 modules, mixed layers) |
| `studio/blender/` | Blender 5.x scene builder, geometry/material kit, characters, props, places, festival dressing, model importer, recipe builder, geometry checker, worker | Well-scoped runtime boundary (`bpy`-only environment) |
| `studio/web/` | Local browser UI (`index.html`) served by `studio/server.py` | Clean isolation (single file) |
| `parts/` | Drop-in 3D extension plugins discovered dynamically by filename/AST headers | Clean plugin mechanism; mixes committed parts, preview images, and untracked `built/` |
| `assets/` | Bundled static runtime assets (fonts, ONNX upscaler, CC0 3D models) | Clean separation |
| `tests/` | Unit, regression, and Blender geometry checks run by CI (`tests/*.py`) and manually | Clean, though mixes script-style (`basics.py`) and `unittest` files |
| `scripts/` | Auxiliary server script (`indic_parler_server.py`) | Minimal and clear |
| `docs/` | Architecture docs, screenshots, and historical audit/benchmark reports | Clear, though some guides remain at repo root |
| `examples/`, `my-stories/`, `my-series/`, `packs/` | Declarative JSON story plans, series memory, and business packs | Clean data separation |
| `artifacts/` | Committed A/B benchmark artifacts (`before-after/`) alongside ignored `.mp4` & `cache/` | Mixes tracked documentation/images with large local render caches |
| `runtime/`, `projects/` | Ephemeral local environment, caches, logs, and rendered user outputs | Properly gitignored |

---

## 3. Mixed Responsibilities (Hotspot Files)

The 5 largest files (`stage.py`, `blender/scene.py`, `director.py`, `voice.py`, `pipeline.py`) combine multiple distinct concerns:

1. **`studio/stage.py` (1,175 lines)** — Mixes:
   - Static vocabulary/catalog definitions (`PLACES`, `SHOTS`, `POSES`, `SUPPORTED_ACTIONS`, `UNSUPPORTED_ACTIONS`, `OPENABLE`, etc.)
   - Declarative scene `form()` normalization & semantic validation
   - Hybrid rendering router (`route_scene`, `route_info`, `asset_capabilities`)
   - Subprocess orchestration/caching to invoke `studio/blender/worker.py`
2. **`studio/blender/scene.py` (1,120 lines)** — Mixes:
   - Camera framing & multi-actor composition logic
   - Lighting, world/weather, and Cycles/compositor Z-depth setup
   - Physical prop interaction animation (`drop`, `pick_up`, `put_down`, `pass`, `open`/`close`)
   - Actor pose/walking rendering & incremental frame reuse
3. **`studio/director.py` (1,043 lines)** — Mixes:
   - LLM system prompts & multi-stage generation workflow
   - Dialogue insertion and length-fitting coordination
   - Plan repair, title hygiene, and problem/validation aggregation
   - Cast/narrator inference (`_teller`)
4. **`studio/voice.py` (820 lines)** — Mixes:
   - Multi-provider TTS adapters (Gemini, Sarvam, Edge, Kokoro, Supertonic/`story:*`, local server)
   - Rate-limit/quota cooldown tracking (daily vs RPM 429s)
   - Performance metadata & spoken-text normalization (`en`/`te`/`hi`/`ta`)
   - Word-timing extraction & audio caching
5. **`studio/pipeline.py` (754 lines)** — Mixes:
   - End-to-end orchestration (CPU speech overlapped with GPU Blender render)
   - Duration/timing checks & FFmpeg peak clamping orchestration
   - Artifact persistence (`story.json`, `story_metadata.json`, `thumbnail.jpg`, `result.json`)
   - Progress reporting & note/problem aggregation

---

## 4. Overlapping, Duplicate, or Confusing Module Boundaries

| Area | Modules Involved | Issue |
|---|---|---|
| **Creation / Building** | `create.py`, `builder.py`, `workshop.py`, `parts.py`, `library.py` | Five different verbs for creating/managing assets or projects (`create.py` = idea→project folder; `builder.py` = LLM recipe→3D part; `workshop.py` = `parts`/`check-plan` CLI helpers; `parts.py` = plugin discovery/metadata; `library.py` = 3D model import/search). |
| **Story / Writing** | `stories.py`, `drama.py`, `director.py`, `continuity.py`, `everyday.py` | Story rules, factual accuracy, genre guards, dialogue validation, and directing rules span five modules with non-obvious ownership. |
| **Voice / Speech / Timing** | `voice.py`, `dialogue.py`, `storyteller.py`, `timing.py`, `cloud.py` | `storyteller.py` is specifically the offline Supertonic 3 engine (sounds like a story writer). `cloud.py` mixes images, clips, and cloud voices. |
| **Local AI / Media Generation** | `ai.py`, `little.py`, `wangp_worker.py`, `pictures.py`, `enlarge.py`, `motion.py`, `stock.py` | `ai.py` (WanGP) vs `little.py` (stable-diffusion.cpp) names reflect size rather than engine/domain. `pictures.py` dispatches across several of them. |
| **Network / LLM Transport** | `brains.py`, `net.py`, `cloud.py`, `selftest.py` | `brains.py` = LLM providers; `cloud.py` = multimodal cloud APIs; `net.py` = shared retry/HTTP helpers. |
| **Documentation Split** | Root (`3D-GUIDE.md`, `STORY-GUIDE.md`, `GET-STARTED.md`, `SETUP-PROMPT.md`, `AGENTS.md`, `CLAUDE.md`) vs `docs/` (`3D-ASSETS.md`, `ARCHITECTURE.md`, `RENDER-OPTIMIZATION.md`) | Guides are split between root and `docs/`. `CLAUDE.md` is a 15-byte pointer stub. |
| **Historical Reports** | `docs/reports/` (10 files) | Contains reports from multiple eras (`5.2.md`, `5.3.md`, `story-5` swarm, `render-opt.md`) without an index noting which metrics are superseded. |

---

## 5. Generated vs Tracked Files

| Path | Tracking State | Classification | Recommendation |
|---|---|---|---|
| `parts/built/*.py` | **Untracked** (6 files + 6 `.pyc`) | Runtime-generated story parts | Decide policy: either add `parts/built/` to `.gitignore` or promote reusable parts into tracked `parts/` categories. Do **not** leave stray untracked `.py` files ambiguously mixed with source plugins. |
| `parts/overview*.jpg` | Tracked (2 JPGs, ~917 KB) | Visual catalog images | Keep or move to `docs/screenshots/` if `parts/` is meant to be pure plugins. |
| `artifacts/before-after/` | **Partially tracked** | Committed benchmark summary + ignored `*.mp4` & `cache/` | Acceptable for PR evidence, but document clearly in `artifacts/README.md` or prune superseded benchmarks over time. |
| `runtime/` | Gitignored | Venv, Blender wheel, models, logs, caches | Correctly ignored. |
| `projects/` | Gitignored | User render outputs | Correctly ignored. |
| `settings.json`, `learning.json` | Gitignored | Local secrets/preferences | Correctly ignored. |

---

## 6. Unclear Naming

- `studio/little.py` → actually the `stable-diffusion.cpp` lightweight image/clip engine.
- `studio/storyteller.py` → actually the offline Supertonic 3 TTS engine (`en`/`hi`), not story writing.
- `studio/ai.py` → specifically the WanGP local video/image engine, not general AI utilities.
- `studio/create.py` → creates project folders and handles plain-language edit requests.
- `studio/workshop.py` → CLI backend for `parts` and `check-plan` commands.
- `studio/stage.py` vs `studio/stage_guide.py` → both live at top level; `stage_guide.py` is prompt/fault text derived from `stage.py`.
- `tests/basics.py` → doesn't follow the `test_*.py` convention used by the other 11 test files.

---

## 7. Misplaced Modules / Layering Concerns

1. **Publishing modules (`metadata.py`, `thumbnail.py`)** sit in the flat `studio/` root alongside core domain and infra modules; they form a self-contained post-render publishing step.
2. **Infrastructure & setup (`install.py`, `hardware.py`, `net.py`, `selftest.py`, `server.py`, `__main__.py`)** share the flat root with domain logic (`plan.py`, `stories.py`, `drama.py`, `continuity.py`, `timing.py`).
3. **Engine-specific subprocess workers** are inconsistent: `studio/blender/worker.py` lives under `blender/`, while `studio/wangp_worker.py` sits at the root of `studio/`.

---

## 8. Recommended Target Structure (Proposal Only — Do NOT Move Files Yet)

This is a **conceptual target layout** for incremental future cleanup once `DEPENDENCY_GRAPH.md` is reviewed. No files should be moved in a big-bang rename.

```text
studio/
├── __init__.py
├── __main__.py              # CLI entrypoint (thin)
├── common.py                # Paths, settings, JSON helpers
├── domain/                  # Pure Python, zero I/O or subprocesses
│   ├── plan.py
│   ├── stories.py
│   ├── drama.py
│   ├── everyday.py
│   ├── continuity.py
│   ├── dialogue.py
│   ├── timing.py
│   ├── packs.py
│   └── series.py
├── directing/               # LLM-driven story & staging orchestration
│   ├── director.py
│   ├── stage_guide.py
│   └── brains.py
├── staging/                 # 3D form, routing, and Blender bridge
│   ├── stage.py             # (split: schema/vocab vs routing vs worker client)
│   ├── parts.py
│   ├── library.py
│   ├── builder.py
│   └── workshop.py
├── blender/                 # Runs inside Blender Python (`bpy`)
│   └── (keep current structure; split scene.py camera/lighting/interactions)
├── audio/                   # TTS, music, SFX
│   ├── voice.py             # (split: provider adapters vs quota/cooldown)
│   ├── storyteller.py       # (alias/document as Supertonic 3)
│   ├── music.py
│   └── sfx.py
├── media/                   # Non-Blender visual generation & rendering
│   ├── pictures.py
│   ├── ai.py / wangp_worker.py
│   ├── little.py
│   ├── enlarge.py
│   ├── motion.py
│   ├── stock.py
│   ├── text.py
│   ├── render.py
│   └── quality.py
├── publishing/              # Post-render metadata & thumbnails
│   ├── metadata.py
│   └── thumbnail.py
├── infra/                   # Setup, hardware, networking, local API/UI
│   ├── hardware.py
│   ├── install.py
│   ├── net.py
│   ├── cloud.py
│   ├── selftest.py
│   ├── learning.py
│   ├── projects.py
│   ├── create.py
│   └── server.py
├── pipeline.py              # Thin orchestrator wiring domain/staging/audio/media/publishing
└── web/index.html
```

### Safe Incremental Migration Rule
1. Keep **backward-compatible imports** (or wait for full caller updates in dedicated small PRs) — `parts/`, `tests/`, and `STUDIO.bat` import `studio.*` directly.
2. Start by **splitting cohesive internals inside the top 5 hotspots** (informed by `DEPENDENCY_GRAPH.md`) before considering any folder moves.
3. Clarify gitignore policy for `parts/built/` and keep all PRs strictly verified by `compileall`, `tests/basics.py`, and the targeted `tests/test_*.py` suites.
