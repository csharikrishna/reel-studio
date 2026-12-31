# Dependency Graph & Coupling Audit — Reel Studio

> **Scope:** Read-only AST audit of all 57 Python files under `studio/` (46 files) and `studio/blender/` (11 files) at baseline commit `6920744`.
> **Post-refactor note (`refactor/architecture-maintainability`):** Five modules were extracted (`studio/voice_acting.py`, `studio/voice_align.py`, `studio/mastering.py`, `studio/director_checks.py` [domain validation], and `studio/blender/interactions.py`). `tests/test_architecture.py` enforces **0 top-level cycles** and allowlists the exact **3 legacy lazy-import SCCs**:
> 1. `studio.ai`, `studio.hardware`, `studio.install`, `studio.little`
> 2. `studio.blender.extra`, `studio.blender.scene`
> 3. `studio.dialogue`, `studio.library`, `studio.parts`, `studio.plan`, `studio.stage`, `studio.voice`, `studio.voice_acting` *(included via `from .plan import TEMPO`)*
> **Tooling:** AST analyzer run with `runtime\env\Scripts\python.exe`

---

## 1. Executive Summary

| Metric | Value | Notes |
| --- | ---: | --- |
| Total Python modules | **57** | 46 in `studio/`, 11 in `studio/blender/` |
| Total lines of code (LOC) | **18,640** | Top 5 modules hold 5,455 LOC (**29.3%**) |
| Internal import edges (all) | **231** | Top-level + lazy inside-function imports |
| Internal import edges (top-level) | **190** | Excludes `lazy_func` imports |
| Lazy internal import statements | **56** | Across 13 modules (incl. 18 in `__main__.py`) |
| Top-level circular import SCCs | **0** | Avoided solely via lazy inside-function imports |
| Full-graph circular import SCCs | **3** | Spanning **12 modules (21.1%)** |
| Shortest cycles (len 2–3, full graph) | **9** | Six 2-cycles and three 3-cycles |
| `global` keyword statements | **7** | Plus 1 `globals().update(...)` in `stage.py:75` |
| Dynamic import / `sys.path` sites | **4** | Excl. code-template string in `parts.py:208` |
| Subprocess worker boundaries | **6** | Blender worker, WanGP worker, storyteller, ffmpeg |

**Key takeaway:** Top-level imports form a DAG, so Python never raises `ImportError` on startup — but **three strongly connected components (SCCs) are masked by lazy inside-function imports**, creating hidden coupling loops centered on `studio.stage`, `studio.hardware`/`studio.little`, and `studio.blender.scene`. Five oversized modules (`stage.py`, `blender/scene.py`, `director.py`, `voice.py`, `pipeline.py`) absorb both high LOC and high fan-in/fan-out.

---

## 2. Architecture & Dependency Graph

### High-Level Layer & Edge Map

```mermaid
flowchart TD
    subgraph Entry["Entry / UI"]
        main["__main__ (303 LOC)"]
        server["server (487 LOC)"]
        create["create (132 LOC)"]
        workshop["workshop (233 LOC)"]
    end

    subgraph Orch["Orchestration & Direction"]
        pipeline["pipeline (839 LOC)"]
        director["director (1181 LOC)"]
        stories["stories (461 LOC)"]
        pictures["pictures (211 LOC)"]
        builder["builder (377 LOC)"]
    end

    subgraph Domain["Domain / Schema"]
        plan["plan (176 LOC)"]
        timing["timing"]
        continuity["continuity"]
        drama["drama (445 LOC)"]
        everyday["everyday"]
        quality["quality"]
    end

    subgraph StageCluster["3D Stage Host (SCC 1)"]
        stage["stage (1291 LOC)"]
        parts["parts (227 LOC)"]
        library["library"]
        dialogue["dialogue (221 LOC)"]
        voice["voice (950 LOC)"]
    end

    subgraph InfraCluster["AI & Hardware (SCC 2)"]
        ai["ai (416 LOC)"]
        little["little (368 LOC)"]
        install["install (212 LOC)"]
        hardware["hardware (235 LOC)"]
    end

    subgraph Blender["Blender Subprocess (SCC 3)"]
        worker["blender.worker"]
        bscene["blender.scene (1194 LOC)"]
        bextra["blender.extra (67 LOC)"]
        bplaces["blender.places"]
        bpeople["blender.people (585 LOC)"]
        bthings["blender.things (552 LOC)"]
        bkit["blender.kit (489 LOC)"]
    end

    subgraph Media["Media / Rendering"]
        render["render (563 LOC)"]
        motion["motion (155 LOC)"]
        enlarge["enlarge (102 LOC)"]
        cloud["cloud (229 LOC)"]
        brains["brains (306 LOC)"]
    end

    common["common (145 LOC) — fan-in 38"]

    server --> pipeline
    server --> create
    server --> stage
    server --> voice
    pipeline --> director
    pipeline --> render
    pipeline --> stage
    pipeline --> voice
    pipeline --> plan
    director --> builder
    director --> stage
    director --> voice
    director --> plan
    director --> stories
    builder --> stage
    builder --> library
    builder --> parts

    %% SCC 1 (dashed = lazy)
    plan -.->|"lazy:111"| stage
    voice -->|"top:21 (TEMPO)"| plan
    dialogue -->|"top:10"| voice
    dialogue -.->|"lazy:63"| stage
    dialogue -.->|"lazy:63"| parts
    stage -->|"top:19"| dialogue
    stage -->|"top:19"| parts
    stage -.->|"lazy:89"| library
    library -->|"top:14"| stage
    library -->|"top:14"| parts
    parts -.->|"lazy:24,102"| stage

    %% SCC 2 (dashed = lazy)
    ai -->|"top:16"| hardware
    install -->|"top:13"| ai
    install -->|"top:13"| hardware
    install -.->|"lazy:206"| little
    little -->|"top:21"| hardware
    little -.->|"lazy:107"| install
    hardware -.->|"lazy:116"| little

    %% SCC 3 (dashed = lazy)
    bscene -->|"top:13"| bextra
    bextra -.->|"lazy:24"| bscene
    bscene --> bplaces
    bscene --> bpeople
    bscene --> bthings
    bscene --> bkit

    %% Subprocess boundary
    stage ==>|"subprocess"| worker
    worker --> bscene
    pipeline --> common
    stage --> common
    voice --> common
    render --> common
```

---

## 3. Major Module Clusters

1. **Foundation & Shared Utilities:** `studio.common` (fan-in 38, fan-out 0), `studio.net`, `studio.text`, `studio.brains` (API keys, model routing, mutable health/cooldown state), `studio.cloud`.
2. **Entry Points & UI:** `studio.__main__` (CLI dispatcher, 18 lazy imports to keep startup fast), `studio.server` (HTTP API, fan-out 19, transitive 42), `studio.create`, `studio.workshop`, `studio.projects`.
3. **Orchestration & Storytelling:** `studio.pipeline` (render orchestrator, fan-out 22, transitive 37), `studio.director` (script/scene planning, fan-out 18), `studio.stories`, `studio.pictures`, `studio.drama`, `studio.everyday`, `studio.continuity`, `studio.series`, `studio.packs`, `studio.learning`, `studio.metadata`, `studio.thumbnail`.
4. **3D Stage Host (SCC 1):** `studio.stage`, `studio.parts`, `studio.library`, `studio.builder`, `studio.stage_guide`, `studio.dialogue`, `studio.voice`, `studio.plan`.
5. **Media, Audio & Post-Processing:** `studio.render`, `studio.motion`, `studio.enlarge`, `studio.music`, `studio.sfx`, `studio.stock`, `studio.storyteller`, `studio.timing`, `studio.quality`.
6. **Hardware, Installation & AI Backends (SCC 2):** `studio.hardware`, `studio.install`, `studio.ai`, `studio.little`, `studio.wangp_worker`, `studio.selftest`.
7. **Blender Subprocess Runtime (SCC 3):** `studio.blender.worker`, `scene`, `extra`, `kit`, `people`, `places`, `things`, `festival`, `model`, `recipe`, `check`. Isolated via `subprocess` and `bpy` imports; shares **zero** direct Python imports with the rest of `studio/` (only `sys.path.insert` in `blender/worker.py:11`).

---

## 4. Circular Imports (Exact `file:line`)

There are **0 top-level cycles**, because every cycle has at least one lazy inside-function import. However, **3 SCCs** exist in the full import graph (top-level + lazy):

### SCC 1 (6 modules): `dialogue`, `library`, `parts`, `plan`, `stage`, `voice`

| From | To | Location | Kind | Scope / Statement |
| --- | --- | --- | --- | --- |
| `studio.stage` | `studio.dialogue` | `studio/stage.py:19` | `top_level` | `from . import dialogue` |
| `studio.stage` | `studio.parts` | `studio/stage.py:19` | `top_level` | `from . import parts` |
| `studio.stage` | `studio.library` | `studio/stage.py:89` | `lazy_func` | `offer`: `from . import library` |
| `studio.dialogue` | `studio.voice` | `studio/dialogue.py:10` | `top_level` | `from . import voice` |
| `studio.dialogue` | `studio.parts` | `studio/dialogue.py:63` | `lazy_func` | `_sound_of`: `from . import parts` |
| `studio.dialogue` | `studio.stage` | `studio/dialogue.py:63` | `lazy_func` | `_sound_of`: `from . import stage` |
| `studio.library` | `studio.parts` | `studio/library.py:14` | `top_level` | `from . import parts` |
| `studio.library` | `studio.stage` | `studio/library.py:14` | `top_level` | `from . import stage` |
| `studio.parts` | `studio.stage` | `studio/parts.py:24` | `lazy_func` | `_read`: `from . import stage` |
| `studio.parts` | `studio.stage` | `studio/parts.py:102` | `lazy_func` | `load`: `from . import stage` |
| `studio.plan` | `studio.stage` | `studio/plan.py:111` | `lazy_func` | `check`: `from . import stage` |
| `studio.voice` | `studio.plan` | `studio/voice.py:21` | `top_level` | `from .plan import TEMPO` |

Shortest cycles inside SCC 1:
- `dialogue <-> stage` (`dialogue.py:63`, `stage.py:19`)
- `library <-> stage` (`library.py:14`, `stage.py:89`)
- `parts <-> stage` (`parts.py:24,102`, `stage.py:19`)
- `dialogue -> parts -> stage -> dialogue` (`dialogue.py:63`, `parts.py:24`, `stage.py:19`)
- `library -> parts -> stage -> library` (`library.py:14`, `parts.py:24`, `stage.py:89`)
- Long chain closing `plan` & `voice`: `voice -> plan -> stage -> dialogue -> voice`

### SCC 2 (4 modules): `ai`, `hardware`, `install`, `little`

| From | To | Location | Kind | Scope / Statement |
| --- | --- | --- | --- | --- |
| `studio.ai` | `studio.hardware` | `studio/ai.py:16` | `top_level` | `from . import hardware` |
| `studio.hardware` | `studio.little` | `studio/hardware.py:116` | `lazy_func` | `report`: `from . import little` |
| `studio.install` | `studio.ai` | `studio/install.py:13` | `top_level` | `from . import ai` |
| `studio.install` | `studio.hardware` | `studio/install.py:13` | `top_level` | `from . import hardware` |
| `studio.install` | `studio.little` | `studio/install.py:206` | `lazy_func` | `status`: `from . import little` |
| `studio.little` | `studio.hardware` | `studio/little.py:21` | `top_level` | `from . import hardware` |
| `studio.little` | `studio.install` | `studio/little.py:107` | `lazy_func` | `install`: `from .install import download` |

Shortest cycles inside SCC 2:
- `hardware <-> little` (`hardware.py:116`, `little.py:21`)
- `install <-> little` (`install.py:206`, `little.py:107`)
- `hardware -> little -> install -> hardware` (`hardware.py:116`, `little.py:107`, `install.py:13`)

### SCC 3 (2 modules): `blender.extra`, `blender.scene`

| From | To | Location | Kind | Scope / Statement |
| --- | --- | --- | --- | --- |
| `studio.blender.scene` | `studio.blender.extra` | `studio/blender/scene.py:13` | `top_level` | `from . import extra` |
| `studio.blender.extra` | `studio.blender.scene` | `studio/blender/extra.py:24` | `lazy_func` | `load`: `from . import scene` |

---

## 5. Top Coupling Hotspots

### Target Hotspots (Detailed AST Counts)

| Module | LOC | Funcs | Cls | Fan-in (all/top) | Fan-out (all/top) | Transitive Out | Lazy Int. | Ext Mods | `global` | Mut Vars |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `studio.pipeline` | 839 | 36 | 1 | 2 / 1 | **22 / 21** | **37** | 4 | **14** | 0 | 0 |
| `studio.server` | 487 | 40 | 3 | 1 / 0 | **19 / 19** | **42** | 0 | **13** | 0 | 0 |
| `studio.director` | 1,181 | 45 | 0 | 2 / 2 | **18 / 15** | 24 | **7** | 5 | 0 | 0 |
| `studio.stage` | **1,291** | **55** | 4 | **18 / 12** | 6 / 5 | 12 | 1 | **13** | 0 | 1 (+`globals()`) |
| `studio.voice` | 950 | 48 | 0 | 6 / 5 | 6 / 6 | 12 | 0 | **11** | **2** | 2 |
| `studio.blender.scene` | **1,194** | **53** | 4 | 2 / 1 | 5 / 5 | 7 | 0 | 8 | 0 | 0 |
| `studio.render` | 563 | 34 | **7** | 2 / 1 | 5 / 5 | 20 | 0 | 8 | 0 | 2 (`lru_cache`) |
| `studio.builder` | 377 | 16 | 0 | 2 / 2 | 5 / 5 | 13 | 0 | 3 | 0 | 0 |
| `studio.plan` | 176 | 6 | 0 | **9 / 8** | 2 / 1 | 12 | 1 | 2 | 0 | 0 |

### Highest Fan-In Modules (All Imports)

| Rank | Module | Fan-in (all) | Fan-in (top) | Fan-out (all) | LOC |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | `studio.common` | 38 | 38 | 0 | 145 |
| 2 | `studio.stage` | 18 | 12 | 6 | 1,291 |
| 3 | `studio.brains` | 12 | 10 | 2 | 306 |
| 4 | `studio.plan` | 9 | 8 | 2 | 176 |
| 5 | `studio.blender.kit` | 8 | 8 | 0 | 489 |
| 6 | `studio.blender.people` | 7 | 7 | 1 | 585 |
| 7 | `studio.parts` | 7 | 6 | 2 | 227 |
| 8 | `studio.blender.things` | 6 | 6 | 3 | 552 |
| 9 | `studio.little` | 6 | 3 | 5 | 368 |
| 10 | `studio.motion` | 6 | 5 | 1 | 155 |
| 11 | `studio.series` | 6 | 3 | 2 | 153 |
| 12 | `studio.voice` | 6 | 5 | 6 | 950 |

### Highest Fan-Out Modules (All Imports)

| Rank | Module | Fan-out (all) | Fan-out (top) | Transitive Out | Lazy Int. | LOC |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | `studio.pipeline` | 22 | 21 | 37 | 4 | 839 |
| 2 | `studio.server` | 19 | 19 | 42 | 0 | 487 |
| 3 | `studio.director` | 18 | 15 | 24 | 7 | 1,181 |
| 4 | `studio.__main__` | 16 | 2 | 44 | 18 | 303 |
| 5 | `studio.create` | 12 | 12 | 31 | 1 | 132 |
| 6 | `studio.workshop` | 12 | 9 | 18 | 3 | 233 |
| 7 | `studio.pictures` | 9 | 9 | 29 | 0 | 211 |
| 8 | `studio.stories` | 8 | 2 | 17 | 6 | 461 |

---

## 6. Dependency Inversions

1. **Domain schema depends on heavy runtime host (`plan.py:111 -> stage`).**  
   `plan.py` is otherwise pure schema/validation (2 stdlib imports: `pathlib`, `re`), yet `check()` lazily imports `stage` to validate `players` and `sets` (`stage.players()`, `stage.sets()`). This pulls `stage` (1,291 LOC, `cv2`, `numpy`, `subprocess`, `dialogue`, `parts`, `enlarge`, `motion`) into the transitive closure of `plan` (transitive out = 12).
2. **TTS provider layer depends on plan schema (`voice.py:21 -> plan`).**  
   `voice.py` imports only a single constant: `from .plan import TEMPO`. That single edge closes the 6-module SCC between `voice`, `plan`, `stage`, and `dialogue`.
3. **Part-file metadata reader depends on `stage` (`parts.py:24,102 -> stage`).**  
   `parts.py` only reads `stage.CORE`, `stage.LOOKS`, and `stage.players(..., fresh=False)`, yet `stage` imports `parts` at module top level (`stage.py:19`).
4. **Dialogue casting depends on `stage` & `parts` (`dialogue.py:63 -> parts, stage`).**  
   `_sound_of()` only needs `parts.load()`, `stage.THINGS`, and heights to pick voice pitch/sex — while `stage` imports `dialogue` at top level (`stage.py:19`).
5. **Hardware capability probe depends on AI engine installer (`hardware.py:116 -> little`).**  
   `hardware.report()` asks `little.possible()`, inverting the base hardware layer to depend on a higher-level engine module.
6. **Model engine (`little.py:107`) depends on installer UI/orchestrator (`install.download`).**  
   A shared HTTP download helper lives in `install.py` instead of `net.py`/`common.py`.
7. **Blender plugin loader depends on scene (`blender/extra.py:24 -> blender/scene`).**  
   `extra.load()` needs scene hooks to register loaded part modules, while `scene.py:13` imports `extra` at top level.

---

## 7. Hidden / Dynamic Imports & Subprocess Boundaries

### Dynamic Import & `sys.path` Sites
- `studio/blender/extra.py:28-31`: `importlib.util.spec_from_file_location(f"part_{name}", Path(file))` + `sys.modules[f"part_{name}"] = module` + `rules.loader.exec_module(module)` (dynamic plugin loader inside Blender).
- `studio/blender/worker.py:11`: `sys.path.insert(0, str(Path(__file__).resolve().parent.parent))` to import sibling modules inside Blender's bundled Python.
- `studio/wangp_worker.py:14`: `engine = sys.modules.get("wgp")` (runtime hook into WanGP host process).
- `studio/parts.py:208`: `__import__("math")` inside a generated code-template string (not executed directly by `parts.py`).

### Subprocess Boundaries
- `studio/stage.py:617` & `857`: spawns `studio/blender/worker.py` (`--look` and render job JSON).
- `studio/ai.py:338`: spawns `wangp_worker.py` with WanGP cwd, jobs file, and events file.
- `studio/install.py:142`: probes CUDA availability via `ai.python() -c "import torch;..."`.
- `studio/storyteller.py:39`: self-checks via `sys.executable -m studio.storyteller`.
- `studio/render.py:415`: invokes `ffmpeg` for scene audio filtering.

### Notable Lazy Import Clusters (56 total)
- `studio/__main__.py` (18 lazy imports) — intentional CLI startup optimization.
- `studio/director.py` (7 lazy imports) — `learning` (`:429`), `timing` (`:819,839`), `quality` (`:1157`), `common` (`:1179`).
- `studio/stories.py` (6 lazy imports) — `everyday` (`:137`), `plan` (`:138`), `series` (`:147`), `packs` (`:150`), `stage` (`:156`), `learning` (`:162`).
- `studio/pipeline.py` (4 lazy imports) — `common` (`:45`), `series` (`:308,354`).
- `studio/workshop.py` (3 lazy imports) — `brains` (`:101`), `series` (`:125`), `packs` (`:150`).

---

## 8. Global Mutable State

### Dynamic Global Rebinding (High Risk)
- **`studio/stage.py:75`** — `globals().update(PEOPLE=..., PLACES=..., THINGS=..., ALIVE=..., HELD=..., POSES=..., MOVES=..., FILMS=...)` inside `refresh()`.  
  Any module that binds `from .stage import THINGS` instead of `stage.THINGS` silently observes a stale snapshot after parts are reloaded.

### `global` Keyword Declarations (7 total)
| File:Line | Function | Variable(s) | Purpose |
| --- | --- | --- | --- |
| `studio/common.py:119` | `web` | `_secure` | Cached SSL context |
| `studio/common.py:131` | `ffmpeg` | `_ffmpeg` | Cached ffmpeg binary path |
| `studio/enlarge.py:20` | `_run` | `_session` | Cached ONNX Runtime session |
| `studio/motion.py:45` | `depth_of` | `_session` | Cached depth ONNX session |
| `studio/storyteller.py:48` | `_load` | `_engine, _tried` | Lazy TTS engine init flag |
| `studio/voice.py:752` | `_offline` | `_kokoro` | Cached Kokoro TTS model |
| `studio/voice.py:780` | `_reader` | `_tokens` | Cached tokenizer |

### Module-Level Mutable Containers, Locks & Caches
- `studio/brains.py`: `_tired` (`dict`, L147), `_daily_locked` (`set`, L148), `_health` (`dict`, L149), `_counts` (`dict`, L150) — process-wide mutable provider state.
- `studio/voice.py`: `_cooldowns` (`dict`, L49), `_cooldown_lock` (`Lock`, L50).
- `studio/common.py`: `_lock` (`Lock`, L69).
- `studio/parts.py`: `_kept` (`list`, L15) — mtime-keyed cache mutated via `_kept[:] = ...`.
- `studio/stage.py`: `_loaded` (`list`, L65) — tracks last `parts.load()` dict identity.
- `studio/library.py`: `_same` (`dict`, L284).
- `studio/blender/kit.py`: `_made` (`dict`, L12).
- `studio/blender/places.py`: `STYLE` (`dict`, L77) — **uppercase dict mutated at runtime**.
- `@lru_cache` memoization: `hardware.nvidia` (L70), `render._pill` (L386), `render.encoder` (L507), `text.font` (L91), `text.shadow` (L147), `thumbnail._face_cascade` (L25).

---

## 9. Recommended Dependency Direction

Target a strict acyclic layering (arrows point downward only):

```text
Layer 4: Entry / UI         __main__, server, create, workshop
              │
Layer 3: Orchestration      pipeline, director, stories, pictures, builder
              │
Layer 2: Engines / I/O      stage (runner), render, voice, ai, little, install, library
              │
Layer 1: Pure Schema/Data   plan, stage_vocab (extracted CORE/TEMPO/validation), parts_reader, dialogue_cast
              │
Layer 0: Foundation         common, net (incl. download), hardware (pure probe), text
```

**Blender subprocess** remains strictly isolated: `blender.worker` -> `blender.scene` -> `blender.registry` (extracted) <- `blender.extra`, `blender.places`, `blender.people`, `blender.things`, `blender.kit`.

---

## 10. Specific High-Value Extractions

Ordered by ROI (minimum new files, maximum cycle/hotspot elimination):

1. **Extract `studio/stage_vocab.py` (pure constants + form validators)** — *breaks SCC 1 completely*
   - Move `CORE` (`PEOPLE`, `ALIVE`, `THINGS`, `HELD`, `PLACES`, `POSES`, `MOVES`), `LOOKS`, `SHAPES`/`SPOTS`/enums, and pure validation helpers (`players()`, `sets()`) out of `studio/stage.py` (1,291 LOC).
   - Return/store dynamic part extensions in a single mutable/immutable catalog object rather than `globals().update(...)` at `stage.py:75`.
   - **Result:** `plan.py:111`, `parts.py:24,102`, `dialogue.py:63`, and `library.py:14` no longer import `stage.py` (which carries `cv2`, `numpy`, and `subprocess`).

2. **Move `TEMPO` (or pass it as a parameter/config) out of `plan.py` into `common.py` or `voice.py`** — *cuts `voice.py:21 -> plan.py`*
   - `voice.py` only needs `TEMPO` from `plan.py`. Moving that 4-line dict to `common.py` (or a small timing/constants section) severs the `voice -> plan` edge completely.

3. **Move `download()` from `install.py` into `net.py`** — *breaks `little.py:107 -> install.py` in SCC 2*
   - `download()` is a generic resumable HTTP download utility. Moving it to `net.py` removes the `little -> install` cycle edge with zero abstraction overhead.

4. **Invert `hardware.report()` -> `little.possible()`** — *breaks `hardware.py:116 -> little.py` in SCC 2*
   - Keep `hardware.py` a pure Layer 0 probe (GPU, RAM, disk, CPU). Compute `light_possible` / `light_advice` in `little.py` or the caller (`server.py` / `install.py`).

5. **Extract a narrow registration callback / `Registry` in `blender/extra.py`** — *breaks SCC 3*
   - Instead of `extra.py:24` lazily importing `blender/scene.py`, pass the scene callback/targets into `extra.load(listed, ...)` from `scene.py`.

6. **Split `studio/voice.py` (950 LOC) and `studio/director.py` (1,181 LOC) by responsibility (Phase 1+)**
   - `voice.py`: separate provider backends (`gemini`/`sarvam`/`kokoro`/`edge_tts`/`storyteller`) from cooldown state & audio alignment/segmentation.
   - `director.py`: split prompt/brief assembly from post-generation scene repair/timing fit (and eliminate the 7 lazy imports).
   - `stage.py`: after extracting `stage_vocab.py`, separate Blender subprocess runner/cache from camera/motion clip assembly.
   - `pipeline.py` (839 LOC, fan-out 22): keep as a thin stage runner with explicit phase functions rather than calling 22 modules inline.
