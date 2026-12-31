# Baseline Report (Pre-Swarm Audit)

Branch: `story-5` | Base commit: `baf4480`  
Pre-existing untracked path: `parts/built/` (generated during baseline runs).  
Audited from `plan.json` and `result.json` of 3 baseline projects under `projects/`.

## Baseline Summary Table

| Metric | V1: `where-the-night-goes` | V2: `ten-years-of-unpaid-chai` | V3: `glasses` |
|---|---|---|---|
| Folder | `20261230-222446-where-the-night-goes` | `20261230-225221-ten-years-of-unpaid-chai` | `20261230-230802-glasses` |
| Prompt (`idea.text`) | `"explain why the sky is blue"` | `"a tea seller and a customer who never pays"` | `"a boy is late for school every day"` |
| Language / Tempo | `en` / `calm` | `en` / `calm` | `te` / `calm` |
| Target vs Actual Duration | `45s` -> **`61.0s` (+35.6%)** | `45s` -> `43.2s` (-4.0%) | `45s` -> `47.1s` (+4.7%) |
| Scenes | 11 | 11 | 11 |
| Director Used | `gemini-3.6-flash` | `gemini-3.6-flash` | `gemini-3.6-flash` |
| Final Voice | `gemini:Sulafat` | `story:5` (fallback) | `te-IN-MohanNeural` (fallback) |
| Loudness (LUFS) | `-14.3` | `-15.1` | `-14.8` |
| Peak (dB) | **`0.1` (clipping!)** | `-1.3` | `-1.3` |
| Voice Offset (ms) | `5` | `5` | `5` |
| File Size (MB) | `123.9` | `87.7` | `95.4` |
| Total Time (s) | `754` | `325` | `232` |
| `problems` in `result.json` | `[]` | `[]` | `[]` |

## Confirmed Defects Evidenced by Baseline Artifacts

### 1. Audio Clipping (V1)
- V1 `result.json` reports `"peak_db": 0.1`, exceeding `0.0 dB` (no true-peak limiter / `-1.0 dBTP` clamp).

### 2. Factual Accuracy & Weak Explainer Answer (V1)
- V1 prompt asked to `"explain why the sky is blue"`.
- `plan.json` scenes mention `"Molecules, wavelengths, scattering"` in passing (S6) and `"The threads scattered the sun"` (S9), but never explain that shorter blue wavelengths scatter more than red light in the atmosphere.
- Final line (S11): `"The dark stays outside so we stay warm."` — scientifically inaccurate closure.
- `idea.facts` contains a generic Britannica note about daylight obscuring stars, not Rayleigh scattering wavelength preference.

### 3. Genre Leakage & Unrequested Science Card (V2)
- Pure drama prompt (`"a tea seller and a customer who never pays"`) tagged itself `"genre": ["emotional", "science"]`.
- `plan.json` S4 inserts `"Tannins block iron."` into dialogue and sets mid-video title `"Tannins reduce dietary iron absorption (AJCN)"`.
- `idea.facts` cites American Journal of Clinical Nutrition for a fictional chai-stall drama.

### 4. Mid-Video Fact-Card Title Leakage (V2 & V3)
- V2 S4 has `"title": "Tannins reduce dietary iron absorption (AJCN)"`.
- V3 S5 (Telugu story) has English `"title": "Visual impairment increases elderly fall risk"`.
- Only Scene 1 should carry a title card unless explicitly requested.

### 5. Narrator / Speaker Voice Continuity (V2 & V3)
- Neither V2 nor V3 records a top-level `narrator` field in `plan.json` despite first-person narration (`idea.narrator` describes the tea seller in V2 and the schoolboy in V3).
- V2 mixes `"speaker": ""` (S1–S3, S5–S9, S11) with `"speaker": "seller"` (S10).
- V3 mixes `"speaker": "boy"` (S1) with `"speaker": ""` (S2–S11).
- Without explicit narrator-to-player binding, the voice switches between narration and quoted line.

### 6. Ending Intelligence (V2)
- V2 S11 repeats S1 verbatim: `"My worst customer had thirty minutes left."` with no reframing or new meaning.

### 7. Multi-Character Framing & Prop Cropping (V1, V2, V3)
- Plans routinely set `"focus"` on a single character in 2- or 3-person `medium`/`full` shots:
  - V1 S2 (`wide`, `focus: grandma`), S4 (`medium`, `focus: grandma`), S7 (`medium`, `focus: girl`), S9 (`medium`, `focus: grandma`), S11 (`medium`, `focus: grandma`).
  - V2 S1 (`close`, 2 people, `focus: seller`), S2 (`medium`, `focus: seller`), S4 (`medium`, `focus: doctor`), S8 (`medium`, `focus: doctor`), S9 (`medium`, `focus: girl`), S10 (`close`, 2 people, `focus: seller`).
  - V3 S2 (`medium`, `focus: boy`), S6 (`medium`, `focus: boy`), S7 (`full`, `focus: boy`), S8 (`wide`, 3 people, `focus: teacher`), S9 (`medium`, `focus: teacher`), S10 (`medium`, `focus: boy`).
- Single-actor framing with `focus` set crops out co-actors and held props (e.g., `blue_dupatta` in V1, doctor in V2, teacher/grandma in V3).

### 8. Missing Asset / Picture-Word Mismatch (V3)
- V3 `result.json` notes: `"Reading glasses does not exist yet and was left out."`
- V3 `result.json` notes: `"The story could be stronger. PICTURE. The words name something that nobody sees: “glasses” in scene 4."`

### 9. Scene Duration Budgeting on `calm` Tempo (V1)
- V1 requested `45s` with `"tempo": "calm"` and produced `61.0s` (+35.6%).

### 10. TTS Free-Tier Quota Exhaustion (V2 & V3)
- Both V2 and V3 logged Gemini TTS 429 daily exhaustion on `gemini-3.8-flash-lite-tts` (`limit: 10 requests per day on Free Tier`, retry in ~14h), falling back to `story:5` (V2) and `te-IN-MohanNeural` (V3).

### 11. Single-Location Stagnation (V1)
- All 11 scenes in V1 stay on `"place": "rooftop"`, `"time": "day"`, `"weather": "clear"`, `"light": "natural"`.

## Note on Defects Verified by Briefing (Not Directly Visible in `plan.json`/`result.json`)
- Corrupted Tamil regex in `studio/stories.py` line ~202 (`வివரி`) — owned by `@stories` for direct code fix & test.
- `studio/brains.py` HTTP 503 stall (~8–12 min per video on `gemini-3.8-flash` before falling back to `gemini-3.6-flash`) — owned by `@director` (not stored in `result.json` beyond `took_seconds: 754` and final `Directed by Gemini, gemini-3.6-flash.`).
- Scene 1 title overlay overlapping eyes/forehead/glasses on close+low shots (visual check in `studio/render.py`) — owned by `@framing`.
