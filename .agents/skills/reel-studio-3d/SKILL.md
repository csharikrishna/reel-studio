---
name: reel-studio-3d
description: Makes 3D clay-animation reels with this Reel Studio folder. Use for any request for a 3D story, a clay video or reel, a new Blender character, object, place, pose or animated shot, or to change one.
---

# 3D reels with Reel Studio

Work in the folder that contains `STUDIO.bat`. Read `3D-GUIDE.md` once before you start: it has the measures, all tools and the table of errors.

## A new story

1. Read `STORY-GUIDE.md`, then `my-stories/i-lied-to-a-little-boy.json`. Read `examples/README.md` and open the example that is closest to the wish.
2. Run `cmd /c STUDIO.bat parts` to see the extra characters, places and films.
3. Invent six different plots, each as WHO wants WHAT, BUT …, SO …, UNTIL …. Throw away those that explain, teach or could happen to anybody. Tell the person the best one in four sentences and wait for a yes, unless they told you to go on alone.
4. Write the plan as a new JSON file in `my-stories/`.
5. `cmd /c STUDIO.bat check-plan my-stories/NAME.json --look`. Repair every FAULTY line. `STORY` lines are weak points of the plot: rewrite the story until at most two are left and you can say why. Open `runtime/looks/NAME.jpg` and look at every scene. Cover the words: can you still tell what happens?
6. `cmd /c STUDIO.bat set stage_quality draft`, then `make my-stories/NAME.json`. Look at frames, read `problems` and `notes`.
7. After the person likes it: `set stage_quality auto` and `make` again.

## Something that does not exist yet

1. Is it really needed? `cmd /c STUDIO.bat find WORDS` shows what is there. An existing object in another colour is quicker.
2. For an object or a place, use a recipe: `build NAME "what it is" --request`, answer it as a JSON file, `build NAME --recipe FILE`, then `parts NAME --look`. A model that the person downloaded comes in with `import FOLDER`.
3. For people, poses, movements and films, go on here.
4. Read the file in `parts/` that `3D-GUIDE.md` names for this kind.
5. `cmd /c STUDIO.bat parts NAME --new KIND` (thing, person, place, pose, move or film), then change the file.
6. `cmd /c STUDIO.bat parts NAME --check` until it says OK.
7. `cmd /c STUDIO.bat parts NAME --look`, open `runtime/looks/NAME.jpg`, look at it honestly, improve it, at most five rounds.
8. Use it in a plan by its name.

## An episode of a series

1. `cmd /c STUDIO.bat series` lists them, `series NAME` prints who the characters are, what happened and the running jokes.
2. Copy `players` and `sets` unchanged from `my-series/NAME.json` into the new plan (only the characters you need) and add `"series": "NAME"`.
3. Write a new small trouble. Somebody who sees only this episode must understand it. When the video is finished, the studio adds the episode by itself.

## A video for a business

1. `cmd /c STUDIO.bat packs` names the trades and what to ask first. Ask the person for these facts, and use nothing else about the business.
2. The file in `packs/` lists the fitting people, objects and places, and what must not be claimed. These rules count more than a good line.

## Rules

- Do not change anything in `studio/`. New things belong in `parts/`, stories in `my-stories/`.
- Check and look before you render. Never start a full-quality render that takes more than 30 minutes without asking.
- Never ask for API keys in the chat and never print one. Never set a budget.
- Say plainly what failed and what you did not look at.
