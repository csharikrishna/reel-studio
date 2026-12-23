"""Big clay letters drop in one after the other and settle.

Learn here: `kit.words` makes letters, `kit.pop` makes them arrive with a little bounce. The function that `build`
returns is called for every picture with t from 0 to 1."""
from blender import kit
from blender.things import paint

KIND = "film"
ABOUT = "a word of up to 12 English letters or digits drops in, letter by letter: a name, a price, a punchline"
TEXT = "REELS"                                                      # shown when the form has no "text"
SECONDS = 2.5
PLACE, TIME, LIGHT = "plain", "day", "natural"
TONES = ("red", "yellow", "teal", "orange", "pink")


def build(text, colour, frames):
    letters = [c for c in text.upper()[:16] if c.strip()][:12]
    rows = [letters] if len(letters) <= 5 else [letters[:(len(letters) + 1) // 2], letters[(len(letters) + 1) // 2:]]
    size = min(1.45, 3.9 / max(len(r) for r in rows))              # an upright picture is narrow: about 0.33 x the distance of the camera
    made = []
    for row, line in enumerate(rows):
        for n, letter in enumerate(line):
            goal = ((n - (len(line) - 1) / 2) * size * 0.78, 0, 2.2 + (len(rows) / 2 - row - 0.5) * size * 1.15)
            made.append((kit.words(letter, goal, size * 1.15, paint(colour, TONES[len(made) % 5], 0.45, 0.12), deep=0.30), goal))
    kit.camera((0, -10.5, 2.6), (0, 0, 2.15))

    def move(t):
        for n, (letter, goal) in enumerate(made):
            start = 0.62 * n / max(len(made), 1)
            k = kit.pop(t, start, start + 0.30)
            letter.location.z = goal[2] + (1 - k) * 5.0
            letter.rotation_euler.y = (1 - k) * (0.9 if n % 2 else -0.9)
    return move
