# The 3D studio: guide for coding agents

Clay figures, built with Blender on this computer. Most videos need only the first line of this table.

| You want | You write | Look at |
|---|---|---|
| A new story | A plan file, JSON, no code | `examples/*.json`, `examples/README.md` |
| An object or a place that does not exist | Nothing, a recipe, or a Python file: see part 2 | pictures: `parts/overview.jpg`, `parts/overview-4.jpg` |
| A person, pose, movement or animated shot that does not exist | One Python file in `parts/` | `parts/*.py` |

Never change `studio/` for a story or a new object. Commands below are for Windows; on Mac and Linux write `./studio.sh` instead of `cmd /c STUDIO.bat`.

## The fast way of working

Check first, look at thumbnails, render last. A check takes seconds, a film minutes to an hour.

```
cmd /c STUDIO.bat check-plan my-story.json           builds every scene without rendering: words, rules, is every face in the picture
cmd /c STUDIO.bat check-plan my-story.json --look    also a small picture of every scene: runtime/looks/my-story.jpg
cmd /c STUDIO.bat set stage_quality draft
cmd /c STUDIO.bat make my-story.json                 the video, quick and rough
cmd /c STUDIO.bat set stage_quality auto             then make it again in full quality
```

`FAULTY` must be repaired. `ADVICE` is about the story and is usually right. Scenes that did not change are kept, so a second `make` only renders what is new.

---

# 1. Stories

Copy the example that is closest and change it. A plan is `players` (who plays) and `scenes` (what is said, and a form for the picture).

```json
{"title": "The cow runs this street", "language": "en", "music": "playful", "tempo": "brisk", "voice": "story:5",
 "voice_style": "A cow with the calm of a big boss",
 "players": {"cow": {"type": "cow"}, "boy": {"type": "boy", "colour": "sky", "extras": ["glasses"]}},
 "scenes": [
  {"say": "I do not block the road. I manage it.", "acting": "calm, a boss", "strong": "manage",
   "stage": {"place": "street", "time": "day", "shot": "close", "people": [{"who": "cow", "face": "proud"}]}},
  {"say": "Nobody had ever tried that.", "acting": "truly surprised", "pause": 0.4,
   "stage": {"place": "street", "time": "day", "shot": "close", "people": [{"who": "cow", "face": "thinking"}],
             "then": {"on": "ever", "people": [{"who": "cow", "face": "love"}]}}},
  {"say": "Half price today.", "stage": {"film": "clay_words", "text": "50% OFF", "colour": "red"}}]}
```

| Field of `stage` | What it does |
|---|---|
| `place`, `time`, `weather`, `light` | Where and when. `light`: natural, lamp, dark, glow, spot, party |
| `shot`, `angle`, `focus` | far, wide, full, medium, close, extreme. `focus` is the name of the one the camera is on |
| `people` | At most 3, better 1 or 2: `who`, `at` (left, center, right), `face`, `look`, `pose`, `holds`, `does`, `on`, and `enters` or `leaves` (walk, run) |
| `things` | Objects without a part: `what`, `at` (left, right, front, back, table, sky), `size`, `colour`, `on` |
| `then` | What changes when the word in `on` is spoken. `on` must be copied exactly from `say` |
| `film` | An animated shot instead of all of the above, with `colour` and `text` |

Beside `players`, a plan may have `sets` (wall, floor, rug, mirror and festival decoration for each place), `wishes` (what does not exist yet) and `series`. `AGENTS.md` shows all of them.

**Walking** is rendered as 12 pictures a second, only around the figure. Give it to the one moment that matters: somebody arrives, somebody goes. It needs a wide or full shot.

### Asset anchors, interactions, and routing modes

- **Anchors & grounding:** Reusable props expose metadata (`studio/blender/things.py`: `asset_meta(name)`, `Thing.anchors` such as `grip`, `hold`, `top`, `base`, `lid`, `door`, `seat`, `surface`). Figures expose `Figure.anchors()` (`head`, `chest`, `hip`, `seat_contact`, `feet`, `hand_left`, `hand_right`, `hold_one_hand`, `hold_two_hand`). `kit.ground(handle, z=0.0)` snaps a handle's lowest mesh point to a surface.
- **Materials:** `studio/blender/kit.py` provides lightweight, texture-free clay-stylized helpers: `ceramic()`, `glass()`, `metal()`, `cloth()`, `stone()`, `skin()`, and `wood()`.
- **Supported interactions** (`action` on `people`/`then.people`, or `state` on `things`/`then.things`):
  - `hold` — snap a prop to hand anchors
  - `pick_up` / `put_down` — move a prop between ground/table surface and hand anchor
  - `drop` — fall from hand anchor to ground with a small settle bounce
  - `pass` — transfer a prop along an arc from one character to another (`to` optional)
  - `open` / `close` — animate simple articulated props (`box`, `gift`, `book`, `laptop`, `fridge`, `oven`)
  - `sit` / `stand` — grounded floor/chair contact or standing stance (cannot combine `sit` with `enters`/`leaves`)
- **Unsupported interactions** (flagged by `stage.form()` and never silently faked): `fight`, `punch`, `kick`, `climb`, `swim`, `fly`, `drive`, `cook`, `pour`, `cut`, `break`, `smash`, `throw_catch`, `carry_person`, `ride`, `hug_lift`, `kiss`, `write`, `eat_bite`, `drink_sip`, `dance_partner`, `fold`, `tie`, `sew`.
- **Hybrid routing (`stage.route_scene(form)` / `stage.route_info(form)`):**
  - `hybrid_still` — default fast path: parallax still + blink/talk/expression/pose patches
  - `object_anim` — simple physical prop transforms/states (`pick_up`, `put_down`, `drop`, `pass`, `open`, `close`, light/prop switch)
  - `full_3d` — full-body `enters`/`leaves` walking/running sequences or custom `film` parts

A wrong word is answered with all the right ones. `cmd /c STUDIO.bat parts` lists what the folder `parts` adds. `AGENTS.md` explains the other fields of a plan.

**What makes these stories work**

- One character, one wish, one problem. The last line answers the first.
- The picture shows what the words leave out. The words stay calm, the picture shows the disaster.
- The joke lands on a word: put a `then` on it. Use one in a third of the scenes.
- Close-up for the first scene, the turn and the end. Never the same shot twice in a row.
- 8 to 14 scenes, at most 12 words each. At most two films in a video.
- `effect` and `pause` are spices: one or two in a video.

---

# 2. New things

**First look:** `cmd /c STUDIO.bat find old scooter` searches everything the studio has. Then take the quickest way that is good enough.

## A model from the internet: `import`

```
cmd /c STUDIO.bat import C:\Downloads\FarmAnimals.zip --source https://quaternius.com
```

A folder, a .zip or one .glb, .gltf, .fbx, .obj or .usd file. Every model gets a height guessed from its name, a clay look, a note about its licence in `assets/3d/NAME/SOURCE.json`, a small file in `parts/library/`, and a face where an even place for one is found. Models without a licence that allows everything are left out; `--licence CC0` says that you have checked it. Look with `parts NAME --look`. If a model looks to the side, delete its two folders and import it again with `--turn 90`; if it is too large or too small, change `HEIGHT` in its file and nothing else.

**The place of the face is a guess**, usually a good one. If it sits badly, for example on the headlights of a car, change `FACE` in its file: `at` is the height of the eyes, `size` how large the face is, `out` how far in front of the middle. Then `parts NAME --check` and `--look`.

## A recipe: `build`

```
cmd /c STUDIO.bat build samosa_cart "a small samosa cart with two wheels and a red roof" --request
cmd /c STUDIO.bat build samosa_cart --recipe answer.json
```

The first command prints the task: a list of simple shapes as JSON, no programming. The second one checks every number, builds it, measures it (does something hang in the air, is there room for a face?) and says what to correct. The result is a file in `parts/built/`. `--kind place` builds a place.

## A file: `parts NAME --new KIND`

For people, poses, movements and films, and for things that need loops, light or special surfaces.

```
cmd /c STUDIO.bat parts samosa --new thing       writes parts/samosa.py, small and already working
   ... change it ...
cmd /c STUDIO.bat parts samosa --check           builds it without rendering and measures it, about 3 seconds
cmd /c STUDIO.bat parts samosa --look            also pictures from its important sides: runtime/looks/samosa.jpg
```

That is all. The file name is the name of the part. Files may lie in `parts/` or in a folder in it. The director, the app and every plan know it at once, no list has to be changed. A faulty part is left out and named by `parts`; it cannot break anything else.

**Always look at the picture before you call it finished.** The check finds what can be measured. It cannot see that a red collar under a face looks like a second mouth.

## The six kinds

The head of the file is plain data: literal values only, because the studio reads it without running it.

| KIND | Must have | May have |
|---|---|---|
| `thing` | `ABOUT`, `HEIGHT`, `build(colour, on)` | `FACE` (with `"round": radius` for a round belly, or `"fit": True` to follow any surface), `ALIVE`, `HAND` (size when held), `PLAY_SIZE`, `ON`, `FLOOR` (never on a table) |
| `person` | `ABOUT`, `BASE` (girl, boy, woman, man, grandma, grandpa, toddler, teen_girl, teen_boy) | `LOOK`, `head(figure)`, `body(figure, hip, top)` |
| `place` | `ABOUT`, `build(time, weather)` | `INSIDE` |
| `pose` | `ABOUT`, `hands(side, top, head, hip)` | `BASE` (stand, floor, seat), `legs(side, hip)` |
| `move` | `ABOUT`, `STEPS`, `ORDER` | |
| `film` | `ABOUT`, `SECONDS`, `build(text, colour, frames)` | `PLACE`, `TIME`, `LIGHT`, `LOOK_AT`, `POSTER`, `TEXT`, `CUES` |

`ABOUT` is what the director reads to decide whether to use it. Say what it is, and what `on` does.

## Which file teaches what

| File | Learn from it |
|---|---|
| `kettle.py` | The simplest object: turned shapes and tubes, a face on a round belly |
| `trophy.py` | Metal, mirrored handles |
| `rocket.py` | Glowing things, a light that switches on |
| `auto_rickshaw.py` | A large object from simple shapes |
| `cow.py`, `elephant.py` | Animals; tubes that get thinner |
| `doctor.py`, `police.py`, `astronaut.py` | Clothes, hats and equipment on a figure |
| `clinic.py`, `restaurant/restaurant.py` | A room |
| `construction/steel_yard.py`, `homes/village.py` | Places outside with many repeated things |
| `hospital/tooth.py`, `furniture/sofa.py` | A face on a shape that is neither flat nor round |
| `temple.py`, `beach.py`, `moon.py` | Places outside: sky, ground, repeated shapes, random stones |
| `facepalm.py`, `dance.py` | Poses with hands, and with legs |
| `groove.py` | A movement as pure data |
| `growth_bars.py` | The easiest film: scale and move in a function |
| `clay_words.py` | Letters that drop in |
| `coin_rain.py` | Real physics |
| `night_ride.py` | A moving camera, using other parts |
| `school_run.py` | A whole body moved by hand |

## Measures

- x is right, y is away from the camera, z is up. A thing stands at (0, 0, 0) and looks towards **-y**.
- A child is 2.7 high, an adult 3.3. A head has the radius 0.62. A cup is 0.45, a chair 1.7.
- An upright picture is as wide as **0.33 x the distance of the camera**, and as high as 0.58 x that distance.
- Characters stand at y 0 between x -2.5 and 2.5. The back wall of a room is at y 3.5.
- The lower third of the picture belongs to the captions.

## The tools: `from blender import kit`

| Tool | Makes |
|---|---|
| `ball(radius, at, material, size=(1,1,1), turn=(0,0,0), detail=40)` | A ball, or an egg with `size` |
| `box(size, at, material, round_=0.04, turn=...)` | A box with soft edges |
| `turned(profile, material, at, sides=72, squash=1, steps=8)` | A shape from a potter's wheel. `profile` is a list of (radius, height) from bottom to top. `steps=0` keeps corners |
| `tube(points, radius, material, widths=None)` | A soft rope through points |
| `rod(radius, length, at, material, turn=...)`, `ring(radius, width, at, material, turn=...)` | A cylinder, a ring. Upright and flat; turn by `(math.pi / 2, 0, 0)` to face the camera |
| `sheet(width, height, at, material, turn=...)` | A flat surface: ground, wall, sky |
| `group(build, at, turn, size)` | Everything the function `build` makes, on one handle |
| `clay(colour, rough=0.6, bump=0.12, scale=14, soft=0, metal=0, second=None, clear=0)` | The material. `soft` for skin and wax, `metal=1`, `clear` for glass, `second` mixes in a colour |
| `glow(colour, strength)`, `wood()`, `ink()` | Shining, wood, deep black |
| `point_light(at, power, colour)`, `soft_light(at, to, size, power, colour)`, `spot_light(at, to, power, colour, angle)` | Lamps |

Colours are (red, green, blue) from 0 to 1 and look lighter than you expect: 0.5 is bright. `from blender.things import paint, COLOURS`: `paint(colour, "red")` is the colour the form asks for, or red.

Everything else in Blender works too: `import bpy`.

**Only for films**

| Tool | Does |
|---|---|
| `camera(at, to, lens=62, blur=0)` | Places the camera. Call it again in `move` to fly |
| `words(text, at, size, material, deep=0.16, width=0)` | Thick clay letters: English letters, digits, ₹ |
| `physics(falling, standing, bounce=0.35, weight=0.3)` | Things fall and pile up. Use simple hidden shapes to fall on |
| `key(thing, "location", frame, value)` | A classic Blender keyframe |
| `ease(t, start, end)`, `pop(t, start, end)` | Soft change from 0 to 1; `pop` overshoots a little |

A film has 12 pictures a second. `build` makes everything once and may return `move(t)`, which is called for every picture with t from 0 to 1. Other objects: `things.Thing("cow", face="happy")` (its handle is `.handle`, its face `.face.set("sad")`). Whole people: `people.Figure("boy")`, see `school_run.py`. A film costs 12 full pictures for each second: keep it at 2 to 4 seconds. Optional `CUES` is a plain-data list of procedural foley dicts (`sound` in `pop`, `boing`, `click`, `shutter`, `crunch`, `sparkle`, `sizzle`, `step`; keys `at`, `word`, `offsets`, `count`, `every`, `fractions`, `seconds`, `heavy`, `max_fraction`).

## When something is wrong

| You see | Reason |
|---|---|
| `the left eye is covered` | The face lies inside the body: make `out` in `FACE` larger, or move away what is in front |
| `the left eye floats` | `out` is too large, or the body is too narrow there: make `size` smaller |
| `it sinks into the ground` | The lowest point must be at z 0 |
| `something stands where the characters play` | Move it behind y 1.2 or beyond x 2.5 |
| `moving things are cut off` | Too wide for an upright picture. See Measures |
| A surface is black or flickers | Two surfaces lie at exactly the same place. Move one by 0.01 |
| Letters with holes | Use `kit.words`, not another font |
| `HEAD must be ...`, `... needs a FACE` | The head of the file: literal values only, no calculation |
| Something else | `runtime/blender.log` has the full message and the line |

## Authoritative action contract

- **Initial `people[].action`:** only `hold`, `sit`, and `stand`. Transition actions placed on initial `people` are rejected with a validation fault.
- **Mid-scene `then.people[].action`:** `pick_up`, `put_down`, `drop`, `pass`, `open`, and `close` (plus `hold`, `sit`, `stand`).
- **Exact target rules:**
  - `hold`, `pick_up`, `put_down`, `drop`, and `pass` require an exact holdable prop in `target` or `holds` (or already held by that character).
  - `pass` requires at least 2 players in the scene and a valid receiver in `to` (inferred automatically only in a 2-person scene).
  - `open` and `close` require an exact openable prop (`box`, `gift`, `book`, `laptop`, `fridge`, `oven`) present in the scene or held by a character.
- **Mixed `then` transitions:** lighting changes, `on` switches, `open`/`close` prop states, poses, and physical interactions execute together in a single `then` transition without discarding ownership or prop states.
- **Ownership & parenting:** `drop`/`put_down` clear the giver's ownership and detach the prop onto the ground/table; `pick_up` and `pass` transfer the same prop instance to the new holder without duplicating objects.

## Rules

- Original figures only. No characters, logos or mascots of others, and no likeness of real people.
- Children stay children: innocent, dressed, safe.
- Do not copy code from Blender add-ons with unclear licences.
