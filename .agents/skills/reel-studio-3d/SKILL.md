---
name: reel-studio-3d
description: Makes 3D clay-animation reels with this Reel Studio folder. Use for any request for a 3D story, a clay video or reel, a new Blender character, object, place, pose or animated shot, or to change one.
---

# 3D reels with Reel Studio

Work in the folder that contains `STUDIO.bat`. Read `3D-GUIDE.md` once before you start: it has the measures, all tools and the table of errors.

## A new story

1. Read `examples/README.md` and open the two examples that are closest to the wish.
2. Run `cmd /c STUDIO.bat parts` to see the extra characters, places and films.
3. Tell the person the story in four sentences and wait for a yes, unless they told you to go on alone.
4. Write the plan as a new JSON file in `my-stories/`.
5. `cmd /c STUDIO.bat check-plan my-stories/NAME.json --look`. Repair every FAULTY line. Open `runtime/looks/NAME.jpg` and look at every scene.
6. `cmd /c STUDIO.bat set stage_quality draft`, then `make my-stories/NAME.json`. Look at frames, read `problems` and `notes`.
7. After the person likes it: `set stage_quality auto` and `make` again.

## Something that does not exist yet

1. Is it really needed? An existing object in another colour is quicker.
2. Read the file in `parts/` that `3D-GUIDE.md` names for this kind.
3. `cmd /c STUDIO.bat parts NAME --new KIND` (thing, person, place, pose, move or film), then change the file.
4. `cmd /c STUDIO.bat parts NAME --check` until it says OK.
5. `cmd /c STUDIO.bat parts NAME --look`, open `runtime/looks/NAME.jpg`, look at it honestly, improve it, at most five rounds.
6. Use it in a plan by its name.

## Rules

- Do not change anything in `studio/`. New things belong in `parts/`, stories in `my-stories/`.
- Check and look before you render. Never start a full-quality render that takes more than 30 minutes without asking.
- Never ask for API keys in the chat and never print one. Never set a budget.
- Say plainly what failed and what you did not look at.
