# Before / After Comparison (`main` @ `93da484` vs `feature/film-intelligence-upgrade`)

Benchmark story: **`The Stone Payment`** (frozen from `projects/20261231-143939-the-stone-payment/plan.json` into `artifacts/before-after/benchmark_plan.json`).  
Audio: Identical cached `gemini:Achird` speech clips (zero paid Gemini TTS quota spent).  
Hardware: Windows 10, NVIDIA GeForce GTX 1650 (4096 MiB), Blender 5.0.1, Cycles OptiX (`stage_quality = auto` -> `720×1280`, 28 samples).

---

## 1. Video Locations

| Run | Path | Size | Duration | Resolution / FPS |
|---|---|---|---|---|
| **Baseline** (`main` @ `93da484`) | `artifacts/before-after/baseline/video.mp4` | `23.73 MB` (`23,732,751 B`) | `39.93 s` (1198 frames) | `1080×1920` @ `30.0 fps` |
| **Upgraded** (`feature/film-intelligence-upgrade`) | `artifacts/before-after/upgraded/video.mp4` | `23.94 MB` (`23,936,495 B`) | `39.93 s` (1198 frames) | `1080×1920` @ `30.0 fps` |

## 2. Side-by-Side Contact Sheets

- Baseline 4×2 sheet: `artifacts/before-after/baseline/contact_sheet.jpg`
- Upgraded 4×2 sheet: `artifacts/before-after/upgraded/contact_sheet.jpg`
- Side-by-side comparison (Top = `BASE S1..S8`, Bottom = `UP S1..S8`): `artifacts/before-after/side_by_side.jpg`
- Side-by-side preview video (local, gitignored): `artifacts/before-after/side_by_side.mp4` (`2.91 MB`)
- Interactive HTML comparison viewer: `artifacts/before-after/index.html`

## 3. Scene-by-Scene Breakdown (Frozen Input `benchmark_plan.json`)

| Scene | Line | Place / Shot | Hybrid Routing (`stage.route_scene`) | Upgraded QA / Semantic Observations |
|---|---|---|---|---|
| S1 | `"He drinks my tea and pays with a stone."` | `shop`, `close`, `lamp` | `hybrid_still` | Clean opening hook + title |
| S2 | `"Keep the change, Gopal..."` | `shop`, `medium`, `then` | `hybrid_still` | `customer` speaks; `cup` -> `river_stone` swap |
| S3 | `"I'm sorry, friend..."` | `shop`, `medium` | `hybrid_still` | **Unchanged frozen defect**: `visitor` boy introduced for 1 scene |
| S4 | `"I followed him to give them back."` | `street`, `wide`, `walk` | `full_3d` | `timing.py` flags fast delivery in S4 |
| S5 | `"But near the road, he dropped to his knees."` | `street`, `medium` | `hybrid_still` | `stage_guide.semantic_issues()` catches unsupported `"dropped to his knees"`; actually picked by `thumbnail.py` in this run |
| S6 | `"He was stacking the stones into a wall."` | `street`, `medium`, `low` | `hybrid_still` | `stone_wall` + `river_stone`; **selected caption-free for `thumbnail.jpg`** |
| S7 | `"A truck passed, but no dust hit my tea."` | `shop`, `wide`, `lamp` | `hybrid_still` | `stage_guide.semantic_issues()` catches indoor `truck_red` passing |
| S8 | `"Now he drinks my tea. I count his stones."` | `shop`, `medium`, `lamp` | `hybrid_still` | Warm resolution |

*Note: Because the same frozen `plan.json` was rendered for fair A/B comparison, story-level issues in S3/S5/S7 are preserved visually in both renders and are now **detected** by the new validators on future `director` runs.*

## 4. Story & Dialogue Intelligence

- **Upgraded (`stories.py`, `drama.py`, `director.py`)**:
  - Added stakes, explicit dramatic arc (setup -> conflict -> escalation -> turning point -> climax -> payoff), recurring motifs/payoffs, and dialogue job rules.
  - Added `drama.dialogue_context_issues()`, `drama.dialogue_plan_issues()`, and `drama.story_arc_summary()`.
  - Fixed `director._add_dialogue()` to only assign lines to characters present in `stage.people` (preventing off-scene or unintroduced characters like S3's `visitor`).
  - Added Indic-safe `INDIC_GENERIC_OPENERS` (`te`/`hi`/`ta`) and multilingual `LEADS` connectors.
- **Verified**: `my-stories/i-lied-to-a-little-boy.json` and `examples/late-again-telugu.json` return **0** `drama.findings()` and **0** `dialogue_plan_issues()`.

## 5. Narration & Audio Timing

| Metric | Baseline | Upgraded |
|---|---|---|
| Voice | `gemini:Achird` | `gemini:Achird` |
| Loudness | `-15.1 LUFS` | `-15.1 LUFS` |
| True Peak | `-1.1 dBTP` | `-1.1 dBTP` |
| Voice Offset | `5 ms` | `5 ms` |
| Duration Reconciliation | Basic `±3s` warning only | `studio/timing.py` adds speech-rate & hold reconciliation notes (`"Fast delivery detected in scene(s) 4"`, `"Still 6.9s under 45.0s after adding gentle holds and pauses (actual speech is 25.9s)"`) |

- **New performance controls**: `voice.performance_for()`, `voice.map_performance()` (all 5 providers), `voice.prepare_spoken_text()` (`te`/`hi`/`ta`/`en`), and `dialogue.character_identity()`.
- **Plot-beat safety**: `timing.reconcile_timing()` never recommends cutting a necessary plot beat to hit target duration (`recommended_cuts == []`).

## 6. 3D Assets, Props, Lighting & Interactions

- Upgraded procedural material helpers (`kit.ceramic`, `kit.glass`, `kit.metal`, `kit.cloth`, `kit.stone`, `kit.skin`), `kit.ground()`, `ASSET_META`, `PLACE_ANCHORS`, and `Figure.anchors()`.
- End-to-end physical interaction support (`hold`, `pick_up`, `put_down`, `drop`, `pass`, `open`/`close` on `box`/`gift`/`book`/`laptop`/`fridge`/`oven`, `sit`/`stand`), with 24 explicitly flagged `UNSUPPORTED_ACTIONS` (never silently faked).
- Hybrid routing via `stage.route_scene(form)` -> `"hybrid_still"` | `"object_anim"` | `"full_3d"`.
- Both baseline and upgraded renders completed with `problems: []`.

## 7. Thumbnail (`thumbnail.jpg` vs `cover.jpg`)

| Artifact | Selection Method | Details |
|---|---|---|
| **Baseline `cover.jpg`** | Fixed timestamp (`min(1.6, total / 3)`) | `123 KB`, grabs early frame regardless of composition |
| **Upgraded `thumbnail.jpg`** | `studio/thumbnail.py` (`select_best_frame` preferring caption-free `base.png` + `render_title_overlay`) | Picks the highest-scoring **caption-free** two-character frame (S6 `base.png`: Gopal watching grandpa build the `stone_wall` holding a `river_stone`, `score=125.49`), with clean top scrim, gold accent bar, zero face overlap, and **zero burned-in subtitles** |

## 8. Publishing Metadata (`story_metadata.json`)

- **Baseline**: No `story_metadata.json` generated.
- **Upgraded**: `artifacts/before-after/upgraded/story_metadata.json` generated automatically via `studio/metadata.py` with `title`, `hook`, `description`, `long_description`, grounded `hashtags` (zero spam/`viral`/`trending` tags), `keywords`, `language`, `duration_seconds`, `aspect_ratio`, and `thumbnail_path`.

## 9. Render Performance, Resolution & VRAM

| Metric | Baseline (`93da484`) | Upgraded (`feature/film-intelligence-upgrade`) |
|---|---|---|
| **Total wall time** | `365 s` (`6m 05s`) | **`331 s` (`5m 31s`, −9.3%)** |
| **3D resolution** | `720×1280` (28 samples) | `720×1280` (28 samples) |
| **Output video** | `1080×1920` @ `30 fps` | `1080×1920` @ `30 fps` |
| **MP4 size** | `23.73 MB` | `23.94 MB` |
| **PR #6 optimizations** | Active | Preserved (`_shoot_with_depth`, `_change` reuse, `expose(limit=2)`, `patch_samples`/`walk_samples`, `12 fps` walking, Cycles OptiX default) |

## 10. Known Defects & Remaining Gaps

- **No regressions found**: `compileall`, `tests/basics.py`, all 8 Python test suites (including new `tests/test_film_intelligence.py`), and Blender `tests/test_framing.py` all pass with exit 0.
- **Frozen benchmark story flaws**: Because A/B rendering reused the frozen `benchmark_plan.json`, S3 (`visitor`), S5 (`dropped to his knees`), and S7 (`truck_red` inside `shop`) remain in the rendered pixels of both videos; they are now flagged deterministically during generation.
- **Fresh LLM-generated story benchmark**: Not run in this pass to avoid burning live Gemini LLM/TTS quota.
- **Large media files**: `artifacts/before-after/**/*.mp4` are retained locally for inspection and should remain untracked (not committed to git).
