# Contributing to Reel Studio

Thank you for helping improve **Reel Studio**! Whether you are contributing a new 3D clay character, a short story plan, a bug fix, or better documentation, this guide walks you through everything.

## Ways to Contribute

1. **New 3D parts (`parts/`)** — characters, objects, places, poses, movements, or animated film shots.
2. **Example stories (`examples/` or `my-stories/`)** — original JSON story plans that show off the 3D studio across genres and languages (`en`, `te`, `hi`, `ta`).
3. **Documentation & guides** — clearer tutorials, translations, and troubleshooting tips.
4. **Core engine fixes (`studio/`)** — pipeline, rendering, caption timing, hardware detection, and UI improvements.
5. **Bug reports & feature requests** — reproducible issues with your OS, GPU/VRAM, RAM, and `runtime/blender.log` (or `runtime/services.log` — never paste API keys).

## Local Setup

Clone the repository and install the base + 3D studio:

```bash
# Windows
cmd /c STUDIO.bat setup --3d

# macOS / Linux
./studio.sh setup --3d
```

Verify the environment and built-in 3D parts:

```bash
cmd /c STUDIO.bat check
cmd /c STUDIO.bat parts --check
```

## Contributing a New 3D Part

Read [3D-GUIDE.md](3D-GUIDE.md) first for coordinate conventions, character heights, camera framing math, and `from blender import kit` helpers.

1. Scaffold a new part file (`thing`, `person`, `place`, `pose`, `move`, or `film`):

   ```bash
   cmd /c STUDIO.bat parts samosa --new thing
   ```

2. Edit `parts/samosa.py`. Keep the metadata header (`ABOUT`, `KIND`, etc.) as plain literal values so the studio can inspect it without executing the module.
3. Run the fast structural check (no rendering, takes seconds):

   ```bash
   cmd /c STUDIO.bat parts samosa --check
   ```

4. Generate preview renders and **visually inspect** `runtime/looks/samosa.jpg`:

   ```bash
   cmd /c STUDIO.bat parts samosa --look
   ```

5. Fix any clipped, floating, sinking, or visually awkward geometry before submitting a pull request. Attach the `--look` preview image in your PR description.

## Contributing a New Story Plan

1. Check [examples/README.md](examples/README.md) for format and pacing examples.
2. Create a JSON plan in `examples/` (or test in `my-stories/` first).
3. Validate the plan and inspect every scene thumbnail:

   ```bash
   cmd /c STUDIO.bat check-plan my-stories/your-story.json --look
   ```

4. Fix every `FAULTY` line and review every `ADVICE` line. Open `runtime/looks/your-story.jpg` to verify framing and expressions.
5. Render a fast draft before testing full quality:

   ```bash
   cmd /c STUDIO.bat set stage_quality draft
   cmd /c STUDIO.bat make my-stories/your-story.json
   ```

## Contribution Rules & Quality Checklist

- **Original work only:** No copyrighted characters, brand logos, mascots, or likenesses of real people.
- **No fabricated facts:** Stories may invent fictional characters, never real-world claims about businesses or science.
- **Keep child characters safe and wholesome.**
- **Never commit secrets or large binaries:** Make sure `settings.json`, `runtime/`, `projects/`, and large `.mp4` renders stay untracked (see `.gitignore`).
- **Keep PRs focused:** One part, one story, or one logical fix per pull request.
- **Check licensing:** Read [LICENSES.md](LICENSES.md). Files under `studio/blender/` and `parts/` interact with Blender's Python API (`bpy`) and must be shared under **GPL 3.0** or a compatible license.

## Pull Request Checklist

- [ ] `parts --check` passes (`OK`) for all modified or added 3D parts.
- [ ] `check-plan <file> --look` reports zero `FAULTY` lines for any story plan changes.
- [ ] Visual preview (`--look` image or draft frames) inspected and attached to the PR.
- [ ] No API keys, `settings.json`, `runtime/`, or rendered `projects/` included in the diff.
- [ ] Licensing matches [LICENSES.md](LICENSES.md).

## Reporting Issues

When opening an issue, please include:

- OS & version (Windows / macOS / Linux)
- Output of `STUDIO.bat check` (hardware summary)
- Command you ran and the error output
- Relevant tail of `runtime/blender.log`, `runtime/ai.log`, or `runtime/services.log` (double-check no secrets are included)
