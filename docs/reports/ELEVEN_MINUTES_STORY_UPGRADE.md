# Eleven Minutes — story and production upgrade

This PR upgrades the reusable 3D example plan. It does not overwrite an existing MP4 or generated render.

## Story and shot structure

- The eleven-minute idea is tied to the dosa's crispness window.
- The eight-scene story keeps the countdown legible: delivery at minute one, photos at minute three, six minutes passing, and the minute-nine loss of crunch.
- The phone-photo montage, clock movement and disappearing steam share one continuous custom shot. The final bite is the second custom shot, following the 3D guide's two-film limit.
- Ammamma's phone handover uses the stage system's supported `pass` transition.
- Dialogue is kept to twelve words or fewer per scene.

## Two custom Blender film parts

| Part | Purpose |
|---|---|
| `dosa_countdown` | A waiter brings in the dosa, Arjun photographs it from three angles, and a clock/steam time-lapse shows six minutes passing. |
| `dosa_bite` | The boy's left hand lifts a crisp piece to his mouth in time with the opening spoken “Crunch”; the piece disappears, the dosa's marked end cap/rim is hidden to expose a visible bite notch, and crumbs fall. |

The dosa model adds toasted detail near its ends, away from the expression/face surface. Its bite-end pieces are tagged so the final shot can remove the correct pieces without changing unrelated geometry.

## Sound design

Procedural foley is generated offline:
- delivery footsteps and a quiet hot-food sizzle;
- three shutter clicks anchored to the word "Photos";
- three clock ticks during the time-lapse;
- a deterministic crunch anchored to the first spoken "Crunch."

## Automated checks

`tests/test_eleven_minutes_story.py` checks:
- plan validation, line lengths, eight-scene structure and the two-film limit;
- successful metadata discovery for both custom films;
- the phone-transfer action and its receiver;
- expected foley cue count and word timing;
- the visible bite-end markers and crumb animation wiring.

The full repository CI also compiles Python modules, runs every `tests/*.py` script, validates story JSON files and checks every part's metadata header.

## Local visual review still required

The local Blender 5.0.1 runtime should render a draft and inspect the waiter leaving after the handoff, delivery/plate contact, phone position and three camera angles, clock readability, steam fade, bite notch, moving crumbs, captions, and final mix. CI cannot verify these rendered properties. Keep the PR in draft until that review passes.

## Local handoff commands

Run from the repository root on Windows:

```bat
cmd /c STUDIO.bat check-plan examples/eleven-minutes.json
cmd /c STUDIO.bat check-plan examples/eleven-minutes.json --look
cmd /c STUDIO.bat set stage_quality draft
cmd /c STUDIO.bat make examples/eleven-minutes.json
```

Open the render path printed by `make` and inspect the frames around the countdown and bite. Once the composition is corrected, rerun with `stage_quality auto` for the full render. Do not modify `parts/built/`; it is generated output.
