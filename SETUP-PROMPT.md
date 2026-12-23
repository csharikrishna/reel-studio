# Setup prompt

1. Extract the zip to a short folder such as `C:\AI\ReelStudio` (not OneDrive).
2. Open Claude Code, or another coding assistant, in that folder.
3. Paste everything below the line.

No assistant? Double-click `STUDIO.bat` (Mac: `STUDIO.command`, Linux: `studio.sh`). It installs itself, makes the sample video and opens the app.

---

Set up Reel Studio in this folder and put a finished sample video in front of me. Work on your own. Ask only where this prompt says so.

Read `AGENTS.md` first. Commands are shown for Windows. On Mac or Linux, replace `cmd /c STUDIO.bat` with `./studio.sh`.

**Part 1: a finished video, on any computer**

1. Run `cmd /c STUDIO.bat setup` with a timeout of at least 20 minutes. It brings its own Python and about 1.1 GB of files, all inside this folder. If a download breaks, run it again: it continues.
2. Run `cmd /c STUDIO.bat sample`. It is a one-minute story: one night in the life of a candle. It takes 2 to 6 minutes and prints a JSON result.
3. Check `problems` and `notes` in the result. Look at `cover.jpg` yourself. Then open `video.mp4` for me in my normal video player and tell me it is ready.
4. Run `cmd /c STUDIO.bat setup --3d`, then `cmd /c STUDIO.bat sample --3d`. It downloads Blender (about 330 MB) and films a second story with clay figures on this computer. It prints which device renders. With a graphics card expect minutes, with only a processor up to an hour: tell me the expected time that it prints, and if it is more than 30 minutes, ask me before you go on. Open the video for me.
5. Start the app in the background with `cmd /c STUDIO.bat` and give me its address.

**Part 2: a reel from an idea**

6. Ask me to add my free Gemini key and NVIDIA key in the app under Settings, and to press **Save and test everything**. Then run `cmd /c STUDIO.bat test-services` yourself. If a service failed, read `runtime/services.log`, look up that service's current official documentation, and tell me the cause. If its address, model name or a field has changed, correct only that in `studio/cloud.py` or `studio/brains.py` and test again. Never ask me for a key in this chat. If I have no key, follow "Without a key" in `AGENTS.md` and be the director yourself.
7. Ask me one question: which kind of video (emotional, funny, dark humour, mystery, science, tech, AI, or my business, up to three mixed), about what if I already know, and in which language? Then run `cmd /c STUDIO.bat create` with `--genre` and `--ideas`, show me the six stories in short, and let me choose. Leave the length to the director unless I name one.
8. Make my choice with the same command and `--story NUMBER` instead of `--ideas`, using the options in `AGENTS.md`. Read the lines first: they must sound like people talking today, with everyday English words where people use them, not like a textbook. The story must be simple enough for a child, and its last lines must answer its first. Look at every created picture and at frames of the video before you show it to me. Look up every claim marked "Check before you post" and tell me whether it holds. Open the video for me and tell me every note.

**Part 3: AI video, only if this computer can do it**

9. Run `cmd /c STUDIO.bat check`. Tell me in two sentences what my computer can do. If `ai_possible` is false but `light_possible` is true, ask me once whether you may add the light AI engine (about 5.5 GB, makes pictures here; `--clips` adds about 8 GB for short clips). After my yes run `cmd /c STUDIO.bat setup --light`, then `cmd /c STUDIO.bat test-ai` in the background, open the test picture for me and tell me how long it took. If it failed, read `runtime/little.log` and tell me the cause. Then stop here: steps 10 to 16 are for bigger graphics cards. If neither is possible, say why and stop here: Parts 1 and 2 are the complete product for this computer. Mention that Gemini can create clips online if I set a budget in Settings, and leave that decision to me.
10. If it is true, ask me once: AI video needs the free space shown as `ai_space_gb` and a long download. Continue only after my yes. Ask me to plug in the charger.
11. Run `cmd /c STUDIO.bat setup --ai` in the background and check on it. It can take an hour.
12. Run `cmd /c STUDIO.bat test-ai` in the background. The first run downloads the chosen model. It makes two real clips and measures them. Look at frames from the start, middle and end of both, open them for me, and tell me the model, the size, whether they were enlarged and the time for a reel with 6 scenes.
13. Run `cmd /c STUDIO.bat make "projects/<the sample's folder>"`. This makes the sample again with AI clips. Open it for me and tell me `ai_clips`, the time taken and every note.
14. If clips were rejected or failed, read the end of `runtime/ai.log` and tell me the cause. The studio changes to smaller sizes and lighter models by itself, so do not change the code. Fix only what is outside it: the driver, free disk space, other programs that use the graphics card.

**Part 4: more quality or more speed, only if I ask**

15. Explain my choices: `balanced`, `best` and `fast` in Settings. For `best`, tell me about MiniMax H3 and its licence, as written in `README.md`. I accept that licence myself in Settings, never you.
16. After my choice, run `test-ai` again and show me the new clips next to the earlier ones.

**Rules**
- Never set a budget or start paid work yourself.
- Do not install Python, Git or anything else on my system. Everything belongs in this folder.
- Apart from step 6, do not change the code, and never before you have read the error.
- Tell me plainly what failed or was not tried.
