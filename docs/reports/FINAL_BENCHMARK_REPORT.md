# Final Benchmark & Verification Report

Branch: `story-5` | Base commit: `baf4480`  
Verification run by `@qa` on Windows PowerShell 5.1 (no live LLM/TTS quota spent).

## Verification Pass/Fail Matrix

| Check | Command | Result | Details |
|---|---|---|---|
| Syntax / Bytecode | `runtime\env\Scripts\python.exe -m compileall -q studio parts scripts` | PASS | Exit 0 |
| Core Regression Suite | `runtime\env\Scripts\python.exe tests\basics.py` | PASS | Exit 0 (all checks ok, including all 19 stories + series) |
| Framing & Overlay (env) | `runtime\env\Scripts\python.exe tests\test_framing.py` | PASS | Exit 0 (title band `y=0.058..0.178` at 720x1280 & 1080x1920) |
| Framing & Geometry (Blender) | `runtime\blender\Scripts\python.exe tests\test_framing.py` | PASS | Exit 0 (V1-S9, V3-S7, V1-S1, `no_glasses`, `salwar`, `RATE=12`) |
| Story Quality & Drama | `runtime\env\Scripts\python.exe tests\test_story_quality.py` | PASS | Exit 0 (35/35 ok) |
| Fact Accuracy | `runtime\env\Scripts\python.exe tests\test_fact_accuracy.py` | PASS | Exit 0 (10/10 ok) |
| Voice Continuity & Quota | `runtime\env\Scripts\python.exe tests\test_voice_continuity.py` | PASS | Exit 0 (15/15 ok) |
| Timing & Peak Clamp | `runtime\env\Scripts\python.exe tests\test_timing.py` | PASS | Exit 0 (13/13 ok) |
| Generation Reliability | `runtime\env\Scripts\python.exe tests\test_generation_reliability.py` | PASS | Exit 0 (8/8 ok) |
| Plan Check 1 | `cmd /c STUDIO.bat check-plan my-stories/i-lied-to-a-little-boy.json` | PASS | Exit 0 (16 scenes, 0 story issues, all faces in picture) |
| Plan Check 2 | `cmd /c STUDIO.bat check-plan examples/eleven-minutes.json` | PASS | Exit 0 (12 scenes, 0 story issues, all faces in picture) |
| Plan Check 3 | `cmd /c STUDIO.bat check-plan my-stories/not-a-brain-in-a-box.json` | PASS | Exit 0 (12 scenes buildable; 7 story issues correctly flagged incl. `LECTURE`, `HOOK`, `END`, `VOICES`) |

## Baseline vs Post-Swarm Coverage of Confirmed Defects

| # | Baseline Defect | Fix Owner | Verified Via |
|---|---|---|---|
| 1 | V1 audio clipping (`peak_db: 0.1`) | `@voice` | `limit_peak()` + `clamp_video_peak()` unit tests |
| 2 | V1 weak sky-blue explanation & false `"stay warm"` ending | `@stories`, `@director` | `EXPLAIN`, `fact_flags()` flags V1 `plan.json`, mocked `verify_facts()` |
| 3 | V2 drama leaked `science` genre & AJCN tannins claim | `@stories`, `@director` | `guard_genres()` & `guard_facts()` unit tests |
| 4 | V2 S4 & V3 S5 mid-video fact-card title leakage | `@director` | `_plan()` clears `title` for `idx > 0` |
| 5 | V2/V3 missing `narrator` binding & voice switching | `@director`, `@voice` | `_teller()` inference + `speaker_spans()` / `mouth_for_turns()` |
| 6 | V2 S11 verbatim repeated opening line | `@stories` | `drama._repeated_opening()` unit tests |
| 7 | Multi-actor `focus` cropping co-actors & held props | `@framing` | Blender geometry checks on V1-S9 & V3-S7 + `check-plan` |
| 8 | Scene 1 title overlapping eyes/glasses on close+low | `@framing` | `render.Words.title()` pixel band `y=0.058..0.178` + V1-S1 headroom |
| 9 | Corrupted Tamil regex in `stories.py` | `@stories` | Pure Tamil `விவரி` verified, zero Telugu codepoints |
| 10 | `brains.py` 503 stall & `voice.py` daily 429 retry waste | `@director`, `@voice` | Mocked HTTP 503/429 cooldown tests + key scrubbing |
| 11 | `calm` tempo 61.0s vs 45s target (+35.6%) | `@director`, `@voice` | `scene_count(..., tempo="calm")` + `check_duration()` |

## Remaining Gaps / Out-of-Scope Items
- **No live end-to-end video re-renders** were run in this swarm (no live Gemini LLM/TTS quota spent). Visual inspection of freshly rendered frames for V1/V2/V3 prompts remains a follow-up manual run.
- **V3 missing asset**: `"Reading glasses"` does not exist yet in the 3D parts library (outside swarm scope).
- **Gemini TTS free-tier cap**: Free tier still enforces 10 req/day and 3 req/min; the swarm prevents wasted retries and stalls via cooldowns, but does not change external API limits.
- **Pre-existing untracked folder**: `parts/built/` was present before the swarm began and was left untouched.
- **Git hygiene**: Changes are uncommitted on `story-5`; no push or merge performed. `settings.json`, `runtime/`, and `projects/` were never modified or printed.

## Round 2 Verification Pass/Fail Matrix

| Check | Result | Details |
|---|---|---|
| `compileall -q studio parts scripts` | PASS | Exit 0 |
| `tests\basics.py` | PASS | Exit 0 (all ok) |
| `tests\test_framing.py` (env) | PASS | Exit 0 (smooth motion, dark lift, title band) |
| `tests\test_framing.py` (blender) | PASS | Exit 0 (V1-S9/V3-S7/V1-S1, inward prop, `no_glasses`, `salwar`, `RATE=12`) |
| `tests\test_story_quality.py` | PASS | Exit 0 (44/44 ok) |
| `tests\test_fact_accuracy.py` | PASS | Exit 0 (10/10 ok) |
| `tests\test_voice_continuity.py` | PASS | Exit 0 (20/20 ok) |
| `tests\test_timing.py` | PASS | Exit 0 (13/13 ok) |
| `tests\test_generation_reliability.py` | PASS | Exit 0 (11/11 ok) |
| `STUDIO.bat check-plan my-stories/i-lied-to-a-little-boy.json` | PASS | Exit 0 (16 scenes ok; emits `ADVICE` for Scene 10 `dark` extreme shot) |
| `STUDIO.bat check-plan examples/eleven-minutes.json` | PASS | Exit 0 (12 scenes ok; emits `ADVICE` for Scene 8 `dark` extreme shot) |
| `STUDIO.bat check-plan my-stories/not-a-brain-in-a-box.json` | PASS | Exit 0 (12 scenes buildable; 7 story issues correctly flagged) |

*Note: Round 2 adds 12 files modified (`1058 insertions(+), 85 deletions(-)`) + `studio/learning.py` + 6 test suites. Live end-to-end video re-render remains the next manual verification step.*
