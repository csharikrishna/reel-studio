# Reel Studio — Architecture, Modularity & Maintainability Upgrade Report

**Status:** **ARCHITECTURE UPGRADE — READY FOR REVIEW**  
**Branch:** `refactor/architecture-maintainability`  
**Base (`main` / `origin/main`):** `6920744b07a141a9cacbcbe29027daa01c25a650`  
**Untracked preserved:** `parts/built/` (untouched, uncommitted)  
**Live LLM/TTS calls made:** None (0 API quota consumed)

---

## A. Executive Summary

Completed a production-safe, behavior-preserving modularization of Reel Studio on `refactor/architecture-maintainability` following a parallel Phase 0 read-only audit by 5 specialist swarm agents (`repo_auditor`, `dep_auditor`, `domain_arch`, `infra_arch`, `docs_guard`).

Five cohesive, zero-cycle modules were extracted with 100% re-export compatibility, server job locking and `Content-Length` validation were hardened, stale documentation counts/links were corrected, concise architecture docs + ADR-0001 + `docs/TESTING.md` were added, and a stdlib-only CI guardrail suite (`tests/test_architecture.py`) was introduced to prevent future regressions.

No existing public imports, HTTP routes, CLI commands, JSON plan schemas, Blender `bpy` isolation, or PR #6 Cycles/OptiX optimizations were broken.

---

## B. Before vs After

| Dimension | Before (`6920744`) | After (`refactor/architecture-maintainability`) |
|---|---|---|
| `studio/voice.py` | Mixed acting, emotion profiles, text prep, provider calls, quota cooldowns, silence splitting, and phoneme alignment (950 physical lines) | **517 physical lines** (**-433 net**); delegates to `studio/voice_acting.py` (260 lines) and `studio/voice_align.py` (219 lines) with full re-exports |
| `studio/pipeline.py` | Mixed pipeline orchestration with FFmpeg true-peak mastering and duration checks (839 physical lines) | **765 physical lines** (**-74 net**); delegates to `studio/mastering.py` (93 lines) with full re-exports |
| `studio/director.py` | Mixed LLM prompting/orchestration with pure validation/cleaning helpers (1,181 physical lines) | **946 physical lines** (**-235 net**); delegates domain checks/cleaners to `studio/director_checks.py` (300 lines) with full re-exports |
| `studio/blender/scene.py` | Mixed rigging/layout/camera/rendering with prop custody & interaction state machine (1,194 physical lines) | **985 physical lines** (**-209 net**); delegates prop ownership/interactions to `studio/blender/interactions.py` (252 lines) |
| `studio/server.py` | Unlocked `Studio.jobs` access in `cancel()`/`_work()` and unguarded `int(Content-Length)` | `Studio.jobs` guarded by `self.lock`; invalid/negative `Content-Length` returns HTTP `400` |
| Validation consistency | `stories.explains()` duplicated `factual_prompt()`; `stage_guide.faults()` re-read raw `scene["stage"]`; `director._fit_length()` imported private `timing._is_protected_scene` | Unified via `factual_prompt()`, normalized `form` reuse, and public `timing.is_protected_scene()` |
| Architecture guardrails | No automated `bpy` isolation, cycle, leaf-boundary, or doc-link tests | `tests/test_architecture.py` (stdlib-only, CI-ready, **13/13** passing incl. fixture tests & lazy-SCC allowlist) |
| Documentation | Stale counts in `README.md`, stale status in `docs/RENDER-OPTIMIZATION.md`, missing `docs/architecture/` & `docs/TESTING.md` | Accurate counts, updated status, `docs/architecture/` + ADR-0001 + `docs/TESTING.md` |

---

## C. Module Migration Table

| Original module | New responsibility / location | Compatibility retained | Verification |
|---|---|---|---|
| `studio/voice.py` (acting/text prep) | `studio/voice_acting.py` (`_EMOTION_PATTERNS`, `_EMOTION_PROFILES`, `_short`, `performance_for`, `map_performance`, `prepare_spoken_text`, `_mood`) | Re-exported in `studio/voice.py` | `test_voice_continuity.py`, `test_remediation.py`, `test_film_intelligence.py`, `basics.py` |
| `studio/voice.py` (alignment/DSP) | `studio/voice_align.py` (`split`, `_pauses`, `sounds`, `time_words`, `_envelope`, `_ends`, `_length`, `_spread`, `_place`, `match_words`, `_at`, `_trim`, `_plain`) | Re-exported in `studio/voice.py` | `test_voice_continuity.py`, `test_remediation.py`, `basics.py` |
| `studio/pipeline.py` (mastering/duration) | `studio/mastering.py` (`PEAK_CEILING_DB`, `limit_peak`, `_measure_true_peak`, `master_filter`, `clamp_video_peak`, `check_duration`) | Re-exported + thin `clamp_video_peak` mock-forwarding wrapper in `studio/pipeline.py` | `test_timing.py`, `test_voice_continuity.py`, `test_remediation.py` |
| `studio/director.py` (pure checks/cleaners) | `studio/director_checks.py` (`PACE`, `pace_of`, `SHOTS`, `is_business`, `BANNED`, `FAREWELL`, `FLAT`, `_digits`, `_numbers`, `_calm`, `_tidy`, `_cut`, `_pick`, `_caption_parts`, `_pause`, `_teller`, `_diversify_cast`, `_fix_dark_closeup`, `_dedupe_held_things`, `problems`) | Re-exported in `studio/director.py` (`director.brains.ask` and `director.FLAT` intact) | `test_story_quality.py`, `test_fact_accuracy.py`, `test_cast_and_direction.py`, `test_film_intelligence.py`, `test_remediation.py`, `basics.py` |
| `studio/blender/scene.py` (interactions) | `studio/blender/interactions.py` (`collect_prop_states`, `find_openable_props`, `assert_ownership_invariant`, `finalize_interaction`, `ownership`, `anchor_world`, `interaction_specs`, `step_interaction`) | Thin delegating methods on `Scene` | `tests/test_blender_interactions.py` (**42/42** in Blender `5.0.1`), `tests/test_framing.py` (**ALL OK**) |

---

## D. Architecture Improvements & Dependency Guardrails

- **Leaf module purity:** Zero imports from `pipeline`, `server`, `stage`, `director`, or `blender` inside leaf/extracted modules (`common`, `text`, `net`, `mastering`, `voice_acting`, `voice_align`).
- **Domain validation boundary:** `director_checks.py` is classified as a **domain validation module** (allowed deps: `continuity`, `drama`, `everyday`, `stage`, `stage_guide`, `stories`, `plan`; forbidden from importing `pipeline`, `server`, `director`, `blender`, `brains`, or `voice`).
- **Zero `bpy`/`bmesh`/`mathutils`/`bpy_extras` imports** outside `studio/blender/` (verified recursively across `studio/**/*.py`).
- **Zero top-level circular imports** across all `studio/**/*.py` (including `studio/blender/`), enforced by `tests/test_architecture.py`.
- **Known legacy lazy-import SCCs** (3 allowlisted in `tests/test_architecture.py` via `KNOWN_LEGACY_LAZY_SCCS`):
  1. `studio.ai`, `studio.hardware`, `studio.install`, `studio.little`
  2. `studio.blender.extra`, `studio.blender.scene`
  3. `studio.dialogue`, `studio.library`, `studio.parts`, `studio.plan`, `studio.stage`, `studio.voice`, `studio.voice_acting` *(via `from .plan import TEMPO`)*
- **Zero circular imports** between `studio/blender/scene.py` and `studio/blender/interactions.py`.

---

## E. Documentation Inventory

- **Updated:** `README.md` (16 example stories, 11 `assets/3d/` models = 4 Poly Haven + 7 Kenney, Indic Parler-TTS reference, links to `docs/architecture/SYSTEM_OVERVIEW.md` and `docs/TESTING.md`), `docs/ARCHITECTURE.md` (Film Intelligence + extracted modules, all 3 `my-stories/` entries, links to `docs/reports/` & `docs/TESTING.md`), `docs/RENDER-OPTIMIZATION.md` (updated status line reflecting merged PR #6).
- **Created:**
  - `docs/TESTING.md`
  - `docs/architecture/SYSTEM_OVERVIEW.md`
  - `docs/architecture/MODULE_BOUNDARIES.md`
  - `docs/architecture/DATA_FLOW.md`
  - `docs/architecture/DEPENDENCY_RULES.md`
  - `docs/architecture/decisions/0001-incremental-modularization.md`
  - `docs/reports/ARCHITECTURE_BASELINE.md`
  - `docs/reports/REPOSITORY_STRUCTURE_AUDIT.md`
  - `docs/reports/DEPENDENCY_GRAPH.md`
  - `docs/reports/ARCHITECTURE_UPGRADE_FINAL.md` (this file)
  - `tests/test_architecture.py`

---

## F. Test Evidence (Run After Final Remediation)

| Command | Exit | Result |
|---|---:|---|
| `runtime\env\Scripts\python.exe -m compileall -q studio parts scripts` | `0` | PASS |
| `runtime\env\Scripts\python.exe tests\basics.py` | `0` | PASS (53 checks) |
| `runtime\env\Scripts\python.exe tests\test_architecture.py` | `0` | PASS (**15/15**, incl. class-body imports and full/collapsed/shortcut reference-link fixtures) |
| `runtime\env\Scripts\python.exe tests\test_blender_interactions.py` | `0` | SKIP (`bpy` not in app venv) |
| `runtime\env\Scripts\python.exe tests\test_cast_and_direction.py` | `0` | PASS |
| `runtime\env\Scripts\python.exe tests\test_extraction_compatibility.py` | `0` | PASS (12 tests, 1 `bpy` test run under Blender below) |
| `runtime\env\Scripts\python.exe tests\test_fact_accuracy.py` | `0` | PASS |
| `runtime\env\Scripts\python.exe tests\test_film_intelligence.py` | `0` | PASS |
| `runtime\env\Scripts\python.exe tests\test_framing.py` | `0` | PASS |
| `runtime\env\Scripts\python.exe tests\test_generation_reliability.py` | `0` | PASS |
| `runtime\env\Scripts\python.exe tests\test_remediation.py` | `0` | PASS (**94/94**) |
| `runtime\env\Scripts\python.exe tests\test_render_opt.py` | `0` | PASS |
| `runtime\env\Scripts\python.exe tests\test_server_safety.py` | `0` | PASS (**10/10**, incl. atomic delete/enqueue exclusion, waiting-job delete block, pending-job-safe pruning, 5000-digit `Content-Length`) |
| `runtime\env\Scripts\python.exe tests\test_story_quality.py` | `0` | PASS |
| `runtime\env\Scripts\python.exe tests\test_timing.py` | `0` | PASS |
| `runtime\env\Scripts\python.exe tests\test_voice_continuity.py` | `0` | PASS |
| `runtime\blender\Scripts\python.exe tests\test_blender_interactions.py` | `0` | PASS (**44/44**, Blender `5.0.1`, incl. `Scene._anchor_world` patch seam) |
| `runtime\blender\Scripts\python.exe tests\test_framing.py` | `0` | PASS (**ALL OK**, Blender `5.0.1`) |
| `runtime\blender\Scripts\python.exe tests\test_extraction_compatibility.py SymbolParityTests.test_scene_method_parity_if_bpy_available` | `0` | PASS (**1/1**, Blender `5.0.1`) |

**Not re-run during this refactor:**
- Full cold-scene offline E2E `pipeline.make()` (last verified on `main@6920744`: `307 s`, `40.9 s`, `-15.2 LUFS`, `-1.3 dBTP`, `5 ms`, `24.2 MB`, `problems: []`).
- Live LLM/TTS A/B calls (intentionally skipped to conserve API quota).

---

## G. Remaining Deferred Technical Debt

1. **Lazy-import SCCs identified in `docs/reports/DEPENDENCY_GRAPH.md`** (non-blocking, 0 top-level cycles):
   - `dialogue, library, parts, plan, stage, voice, voice_acting` — defer extracting `studio/stage_vocab.py` and moving `TEMPO` to `common.py` for a follow-up PR.
   - `ai, hardware, install, little` — defer moving `download()` to `net.py`.
   - `blender.extra, blender.scene` — defer callback injection into `extra.load()`.
2. **`studio/server.py` inline `do_POST` dispatch table** — lock hardening, atomic delete guard, safe pruning, and strict `Content-Length` validation landed; replacing the 20-branch chain with a declarative route dict is deferred.
3. **`parts/built/` in `.gitignore`** — left untouched as an untracked user directory; decide explicitly whether to ignore or keep visible.
4. **Offline E2E & PR creation** — run when ready to open the PR into `main`.

---

## H. Git Status

- **Base commit (`main`):** `6920744b07a141a9cacbcbe29027daa01c25a650`
- **Branch:** `refactor/architecture-maintainability` (pushed to `origin/refactor/architecture-maintainability`, not merged into `main`)
- **Untracked preserved:** `parts/built/`
