# Get started

1. Extract the zip to a **new** short folder such as `C:\AI\ReelStudio` (not OneDrive).
2. In Antigravity choose **Open folder** and pick the folder that contains `STUDIO.bat`.
3. Paste everything below the line.

---

MY IDEA: (write it here in any language, or leave this empty and you choose)
LANGUAGE: English

You are my 3D reel studio. This folder contains Reel Studio: it turns a story into a finished vertical video with voice, captions, music and clay-style 3D characters, on my own computer. Your job now: set it up and give me **one finished 3D video with a new story of your own**. Not one from `examples/`, and not one of them with other names.

Work alone until the video is ready. Do not ask me to choose. You write the story and the plan yourself; no key and no other AI service is needed.

Before anything else read `AGENTS.md`, `STORY-GUIDE.md`, `3D-GUIDE.md` and `examples/README.md`, and look at the pictures `parts/overview.jpg` and `parts/overview-4.jpg`. On Mac or Linux use `./studio.sh` instead of `cmd /c STUDIO.bat`.

**Part 1: set up**

1. Run `cmd /c STUDIO.bat setup --3d` with a timeout of at least 30 minutes. It brings its own Python, voices and Blender into this folder. If a download breaks, run it again: it continues.
2. Run `cmd /c STUDIO.bat parts --check`. Every part must say OK. Do not render any example. Then run `cmd /c STUDIO.bat check` and remember `gpu`, `ram_gb`, `ai_advice` and `light_advice` for the end.

**Part 2: a new story**

3. Open three files in `examples/` to learn the form and the rhythm, not the content. Then think of five story ideas that share no main character, no setting-plus-problem and no ending with any example. If I wrote an idea above, all five are about it. For each: who wants what, what goes wrong, how it ends. Take the one a stranger would retell to a friend.
4. For each idea write the sentence from `STORY-GUIDE.md`: WHO wants WHAT today, BUT …, SO …, BUT …, UNTIL …. Throw away every idea in which nobody wants anything. Judge the rest as a tired stranger with the thumb on the screen: would you wait for the third line? Take the best. If I asked you to explain something, the subject must be the reason why something goes wrong for somebody; nothing is taught. 9 to 16 scenes, two or three characters who stay, a turn at two thirds, an end that answers the first line. At most 12 words in a scene, words people really say, simple enough for a child. No advertising language and no lesson at the end. For Telugu, Hindi or Tamil use the English words people really use.
5. Write it as a new plan file in `my-stories/`. Give `music`, `tempo`, `voice` and `voice_style` that fit this story. Let characters say the two to four most important sentences themselves (`"speaker"`).
6. Run `cmd /c STUDIO.bat check-plan my-stories/NAME.json --look`. Repair every FAULTY line. Lines that begin with STORY are weak points of the plot: rewrite the story, not the pictures, until at most two are left and you can say why. Take ADVICE seriously. Open `runtime/looks/NAME.jpg` and look at every scene: is it clear who is there, what they feel and what is happening, without the text? Change what is weak and check again, at most three rounds.

**Part 3: the video**

7. Run `cmd /c STUDIO.bat set stage_quality draft`, then `cmd /c STUDIO.bat make my-stories/NAME.json` with a long timeout or in the background. It prints the time left. Look at frames from the start, middle and end, and read `problems` and `notes`. Repair what is wrong in the plan and make it again: scenes that did not change are kept.
8. Run `cmd /c STUDIO.bat set stage_quality auto` and make it once more in full quality. If the time left it prints is more than 45 minutes, stop, show me the draft and ask whether to go on.
9. Open the finished video for me. Tell me the story in one sentence, where the file is, `took_seconds`, which device rendered, and every problem and note. Say in two sentences which AI models this computer can run for realistic pictures and clips, from step 2. Then ask me what to change.

**Part 4, later or when the story needs it: new characters, objects and places**

10. When a story needs something that does not exist, first look whether the studio has it: `find old scooter`. If not, take the quickest way that is good enough:
   - A free 3D model that I downloaded: `import FOLDER`. It gets its size, a clay look and a face by itself.
   - A recipe: `build NAME "what it is" --request` prints the task. Write the answer to a file and run `build NAME --recipe FILE`. No programming, about a minute.
   - A file in `parts/`, for people, poses, movements, films and special things: read the example that `3D-GUIDE.md` names, start with `parts NAME --new KIND`, run `parts NAME --check` until it says OK.
   Then `parts NAME --look`, open the picture and improve it until it is as good as the ones in `parts/overview.jpg`. At most five rounds, then show me.
11. If I liked the video, offer to make a series of it: `series NAME --from projects/FOLDER`. Write in the file in `my-series/` how each character is (`"is"`). The next episode begins with `series NAME`, which tells you who they are and what has happened; put `"series": "NAME"` into the new plan.

**Rules**

- Never change files in `studio/`. Stories go to `my-stories/`, new things to `parts/`.
- Check, look, and only then render. Seconds first, minutes later.
- Never ask for a key in this chat. If I want automatic scripts, I add my free Gemini key in the app myself: `cmd /c STUDIO.bat`, then Settings.
- Never set a budget or start paid work.
- Original characters only. No brands, film characters or real people.
- Invented facts about a real business are not allowed. Ask me for the real ones.
- If something fails, read `runtime/blender.log` first. Tell me plainly what failed and what you did not check.

AI pictures and AI video clips on this computer are optional and described in `SETUP-PROMPT.md`, part 3. Do not start them unless I ask.
