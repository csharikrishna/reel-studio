# Swarm Changelog

Branch: `story-5` | Base commit: `baf4480`  
All changes verified via `compileall`, `tests/basics.py`, 6 new unit test suites, and `STUDIO.bat check-plan`.

## `@framing` — Character Framing & Blender Engine
- `studio/blender/scene.py`: Fixed `_camera()` so setting `"focus"` on multi-actor `medium`/`full` shots frames all actors and visible held props (`_actor_span`). Added headroom on `close`+`low` shots and `Scene.visibility()`. Preserved `RATE = 12` walk speed.
- `studio/blender/people.py`: Fixed `self.clothes == "dress"` override check and added `"no_glasses"` handling in `look["extras"]`.
- `studio/render.py`: Adjusted vertical Scene 1 `hero=True` title band (`y=0.058..0.178` measured at 720x1280 and 1080x1920), capped at 2 lines.
- `studio/stage.py`: Added `"no_glasses"` to `EXTRAS` and pure-Python `check_visibility()` / `framing_issues()` helpers. Preserved `QUALITY["high"] == (720, 28)`.
- `tests/test_framing.py`: Added env + Blender geometry tests.

## `@stories` — Story Writer Intelligence & Factual Accuracy
- `studio/stories.py`: Fixed corrupted Tamil regex in `ASKS` (`வివரி` -> `விவரி`). Hardened `EXPLAIN` rules. Added `FACT_CHECK`, `fact_flags()`, `verify_facts()`, `factual_prompt()`, `guard_genres()`, `guard_facts()`, `HOOKS`, `generic_hook()`, `score_hook()`, `pick_hook()`, `generate_hooks()`. Updated `craft()`, `truth(genres, idea="")`, and `concepts()`.
- `studio/drama.py`: Added `_tokens()`, `_repeated_opening()`, `_emotional_mismatch()`, and `_narrator_hint()` wired into `findings()`.
- `tests/test_story_quality.py`, `tests/test_fact_accuracy.py`: Added 35 + 10 unit tests.

## `@voice` — Narration, Voice Continuity, AV Sync & Pipeline Audio
- `studio/dialogue.py`: Added `speaker_spans(turns, narrator="")` and `mouth_for_turns(audio, intervals)`.
- `studio/voice.py`: Added thread-safe in-memory daily vs 3-RPM 429 cooldowns (`is_daily_quota_error`, `is_rpm_quota_error`, `cooldown_remaining`, `mark_cooldown`, `clear_cooldowns`, `provider_status`) and key-free provider selection logging.
- `studio/pipeline.py`: Added `PEAK_CEILING_DB = -1.0`, `limit_peak()`, `clamp_video_peak()` (`-c:v copy` + oversampled `alimiter`), and `check_duration()`. Wired narrator mouth tracks in `_timeline()` and explicit fallback notes in `_speech()`. Preserved overlapped CPU `_speech()` + GPU `_created()`.
- `tests/test_voice_continuity.py`, `tests/test_timing.py`: Added 15 + 13 unit tests.

## `@director` — Cinematic Director, Provider Reliability & Learning
- `studio/brains.py`: Added `DAILY_COOLDOWN = 1800`, `BUSY_COOLDOWN = 600`, `cooldown_for()`, `_scrub()`, `health()`, `reset_health()`. Lowered non-final `craft` timeout from 180s to 90s.
- `studio/director.py`: Cleared `scene["title"]` for `index > 0` unless `allow_scene_titles` is set; auto-inferred `narrator` in `_teller()`; persisted `engine` and `retell` in `plan.json`; adjusted `scene_count()` for `calm` tempo; added cinematic direction rules; wired `@stories` helpers (`truth`, `generic_hook`, `fact_flags`, `guard_genres`, `guard_facts`).
- `studio/stage_guide.py`: Clarified when to leave `focus` empty, added shot-size rhythm / reaction / sparse `punch` guidance, and warned on 3 identical consecutive shots in `faults()`.
- `studio/learning.py` (new): Optional atomic `learning.json` helper (`load`, `record`, `summary`).
- `tests/test_generation_reliability.py`: Added 8 mocked unit tests.

## Round 2 — Reviewer Feedback Fixes (`sixty-days-of-tea`)

### `@stories`
- `studio/stories.py`: Rewrote `VIEWER` so `polish()` preserves WHO/WHAT/WHY, causal connectors, and 6–12 word natural sentences; forbids verbless 2-word fragments. Tightened `HOLD` literal clarity rule.
- `studio/drama.py`: Added `clarity_issues(plan, language="en")` (skips `te`/`hi`/`ta`) flagging back-to-back `<= 3`-word fragments, verbless cryptic lines, and dangling participle fragments; wired into `findings()`.
- `tests/test_story_quality.py`: Added Round-2 regression tests (44/44 ok).

### `@director`
- `studio/director.py`: Added anti-gutting clarity guard in `polish()` (rejects line drops `< 60%` or `< 4` words from `>= 6`, rejects full pass `< 75%` total words). Tuned `scene_count(..., tempo="calm")` to `round((seconds - 2.5) / 4.8)` (45s calm = 9 scenes) with explicit word-count range in `_brief()`. Added `_dedupe_held_things(form)` in `_plan()`.
- `studio/stage_guide.py`: Added guidance and `faults()` checks for `light: "dark"` on `close`/`extreme`, duplicate `holds`/`things`, unrenderable body details, and default ambient `does` motion.
- `tests/test_generation_reliability.py`: Updated & expanded tests (11/11 ok).

### `@framing`
- `studio/stage.py`: Raised `StageShot` parallax `strength` to `1.08`; added subtle continuous sinusoidal breathing/drift in `frame()`; upgraded `_move("slow", ...)` to soft continuous cross-blend alpha and `_soft()` easing ramps; added gentle `gamma = 1/1.12` lift on `light == "dark"` only when `mean_luma < 55.0`.
- `studio/blender/scene.py`: Pulled `"left"`/`"right"` ground props inward to `0.85x` in `_row()`.
- `tests/test_framing.py`: Added smooth motion, dark-shadow lift, and inward prop tests (env + Blender ok).

### `@voice`
- `studio/dialogue.py`: Upgraded `higher()` pitch shifting to vectorized Catmull-Rom cubic interpolation with 31-tap Blackman-windowed sinc anti-aliasing when `pitch > 1.02`. Added `_fade_edges(audio, ms=14.0)` raised-cosine fade-in/out in `join()` and tuned inter-segment gaps (`0.22s` before quote, `0.28s` after).
- `studio/voice.py`: Reordered `SIMPLE["en"]` so Kokoro (`af_heart`, `am_michael`, `bf_emma`) and Edge Neural (`en-IN-NeerjaNeural`, `en-IN-PrabhatNeural`) run before `story:*` on Gemini fallback. Clamped `_mood()` speed multipliers to `[0.90, 1.08]`.
- `studio/pipeline.py`: Extracted `master_filter()` adding `highpass=f=70` before oversampled true-peak limiting (`<= -1.0 dBTP`).
- `tests/test_voice_continuity.py`: Expanded to 20/20 ok.
