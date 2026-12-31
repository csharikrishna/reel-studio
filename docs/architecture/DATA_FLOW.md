# Data Flow

```mermaid
flowchart TD
    IN["Idea / Photos / plan.json"] --> ST["stories.py (concepts, hooks, fact guards)"]
    ST --> DIR["director.py + director_checks.py (script, repairs, staging)"]
    DIR --> VAL["plan.py + stage_guide.py + drama.py + continuity.py"]
    VAL --> TTS["voice.py (voice_acting.py + voice_align.py) + dialogue.py"]
    VAL --> MODE{"Visual Mode"}
    MODE -->|"3D clay"| BPY["stage.py -> subprocess: studio/blender/worker.py"]
    MODE -->|"Photos / AI"| IMG["pictures.py -> ai.py / little.py / cloud.py / motion.py"]
    TTS --> PIPE["pipeline.py (CPU/GPU overlap, beat timing)"]
    BPY --> PIPE
    IMG --> PIPE
    PIPE --> REND["render.py (captions, cuts, SFX, music) + mastering.py"]
    REND --> QA["quality.py + metadata.py + thumbnail.py"]
    QA --> OUT["projects/<folder>/video.mp4, cover.jpg, thumbnail.jpg, story_metadata.json, story.json, result.json"]
```

## Key Data Contracts

1. **`plan.json`**: Authoritative declarative contract for one video (`title`, `language`, `shape`, `players`, `sets`, `scenes`, optional `series`/`wishes`). Paths inside a plan are relative to the plan file.
2. **Stage scene cache (`runtime/stage-cache/`)**: Fingerprinted per-scene PNG stills, depth maps, and animated patches shared across projects with LRU trimming.
3. **Speech + word timings**: Generated in parallel with GPU Blender rendering inside `pipeline.py` (separate `speech_notes` merged after both complete).
4. **Mastered audio**: Mixed with SFX/music and clamped via `mastering.py` targeting `<= -1.0 dBTP`.
5. **`result.json`**: Output manifest containing `problems`, `notes`, `voice_offset_ms`, `peak_db`, `took_seconds`, and `requests` counts.
