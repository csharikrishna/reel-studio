# Quality Scorecard

Scores are strictly evidence-based. `Baseline` reflects the 3 audited projects (`where-the-night-goes`, `ten-years-of-unpaid-chai`, `glasses`). `Post-Swarm` reflects verified code changes, mocked unit tests, `basics.py`, Blender geometry tests, and `STUDIO.bat check-plan`. Live end-to-end re-renders with live LLM/TTS quota were **not** run during this swarm, so no score is inflated to 10/10 where live rendering or live model output remains untested.

| Dimension | Baseline (0–10) | Post-Swarm (0–10) | Evidence / Remaining Gap |
|---|---|---|---|
| Audio Peak Safety (`<= -1.0 dBTP`) | 5 | 8 | `limit_peak()` + `clamp_video_peak()` (`-c:v copy` + oversampled `alimiter`) verified in `test_timing.py` and `test_voice_continuity.py`; live re-render not yet run. |
| Explainer Factual Accuracy | 3 | 7 | Stricter `EXPLAIN`, `fact_flags()`, and `verify_facts()` catch V1's missing Rayleigh scattering & false warm-darkness ending (`test_fact_accuracy.py` 10/10). Live LLM accuracy not yet re-benchmarked. |
| Genre Purity (No Leaked Science) | 3 | 8 | `factual_prompt()`, `guard_genres()`, `guard_facts()` wired into `stories.concepts()` and `director._plan()` (`test_story_quality.py`, `test_generation_reliability.py`). |
| Mid-Video Title Hygiene | 3 | 9 | `director._plan()` clears `scene["title"]` for `idx > 0` unless `allow_scene_titles` is set; covered by unit test. |
| Multi-Character Framing & Prop Visibility | 3 | 8 | `scene._camera()` no longer crops multi-actor `medium`/`full` shots; Blender `test_framing.py` verified V1-S9, V3-S7, V1-S1; `check-plan` passed 16+12+12 scenes. Full video re-render not yet run. |
| Voice / Narrator Continuity | 4 | 8 | `director._teller()` auto-infers `narrator`; `dialogue.speaker_spans()` + `mouth_for_turns()` animate narrator mouth; fallback notes recorded (`test_voice_continuity.py` 15/15). |
| Ending Intelligence | 5 | 8 | `drama.findings()` detects verbatim/near-verbatim opening repeats, cheerful faces on sad lines, and unset narrator hints (`test_story_quality.py` 35/35). |
| Duration Budgeting (`calm` tempo) | 5 | 7 | `scene_count(..., tempo="calm")` lowers 45s calm target from 11 to 8 scenes; `pipeline.check_duration()` flags over/under (`test_timing.py` 13/13). Live calm video duration not yet re-measured. |
| Provider Reliability (LLM 503 / TTS 429) | 4 | 8 | `brains.py` cools down 503/overload/timeout (10m) & daily 429 (30m) with key-free `health()`; `voice.py` separates daily vs RPM 429 cooldowns. Mocked tests pass; live free-tier daily quota remains 10 req/day. |
| Location / Shot Variety | 5 | 7 | `director.py` + `stage_guide.py` enforce shot-size rhythm and warn on 3 identical consecutive shots; live LLM staging variety not yet re-benchmarked. |
| Telugu / Multilingual Hygiene | 5 | 8 | Corrupted Tamil regex `வివரி` fixed to `விவரி` (zero Telugu chars); Telugu callbacks allowed without false alarms; English mid-video title leakage prevented. |
