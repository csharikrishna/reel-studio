"""People, and anything else with a face. One figure keeps the same looks in every picture.

A figure stands at its handle and looks towards -y. Its pose is a set of points (hands, feet, head) that can be
blended with another pose, so every movement between two poses comes for free."""
import math

import bpy

from . import kit
from .kit import ball, clay, gather, tube, turned

SKIN = {"light": (0.66, 0.40, 0.27), "wheat": (0.50, 0.27, 0.15), "brown": (0.40, 0.20, 0.105), "dark": (0.20, 0.095, 0.05)}
COLOURS = {
    "yellow": (0.72, 0.36, 0.045), "red": (0.55, 0.035, 0.035), "blue": (0.045, 0.14, 0.42), "green": (0.05, 0.26, 0.10), "pink": (0.68, 0.16, 0.27), "white": (0.74, 0.70, 0.63),
    "orange": (0.72, 0.20, 0.03), "purple": (0.22, 0.07, 0.36), "teal": (0.03, 0.28, 0.29), "maroon": (0.25, 0.02, 0.045), "brown": (0.22, 0.10, 0.045), "grey": (0.23, 0.23, 0.25),
    "black": (0.018, 0.017, 0.02), "cream": (0.68, 0.55, 0.36), "sky": (0.22, 0.45, 0.66), "gold": (0.70, 0.42, 0.09),
}
HAIR = {"black": (0.012, 0.009, 0.010), "brown": (0.05, 0.022, 0.012), "grey": (0.30, 0.29, 0.28), "white": (0.72, 0.70, 0.66)}
# type: hips, shoulders, head centre (heights when standing), width, hair style, hair colour, clothes, colour of the upper and lower part
TYPES = {
    "girl": (0.62, 1.36, 1.97, 1.0, "braids", "black", "dress", "yellow", "yellow"),
    "boy": (0.62, 1.36, 1.97, 1.0, "short", "black", "shirt", "sky", "brown"),
    "woman": (1.02, 1.98, 2.60, 1.04, "bun", "black", "saree", "teal", "maroon"),
    "man": (1.02, 1.98, 2.60, 1.12, "side", "black", "shirt", "blue", "grey"),
    "grandma": (0.88, 1.80, 2.40, 1.06, "bun", "white", "saree", "purple", "cream"),
    "grandpa": (0.90, 1.82, 2.43, 1.06, "bald", "white", "kurta", "cream", "white"),
    "toddler": (0.46, 1.10, 1.70, 0.92, "wisp", "black", "tshirt", "orange", "sky"),
    "teen_girl": (0.86, 1.72, 2.34, 0.98, "ponytail", "black", "salwar", "pink", "cream"),
    "teen_boy": (0.88, 1.76, 2.38, 1.02, "spiky", "black", "hoodie", "red", "blue"),
}
# eyes, inner and outer end of the brows (up is +), mouth: shape, width, lift of the corners, opening
FACES = {
    "calm": ("open", 0, 0, ("line", 0.10, 0.010, 0)), "happy": ("open", 0.02, 0.0, ("line", 0.15, 0.060, 0)), "laughing": ("arc", 0.04, 0.02, ("open", 0.15, 0.05, 0.085)),
    "sad": ("open", 0.055, -0.05, ("line", 0.10, -0.045, 0)), "crying": ("shut", 0.07, -0.05, ("open", 0.11, -0.05, 0.05)), "scared": ("wide", 0.075, -0.02, ("wave", 0.12, -0.02, 0)),
    "surprised": ("wide", 0.07, 0.06, ("open", 0.07, 0.0, 0.085)), "angry": ("open", -0.085, 0.045, ("line", 0.12, -0.05, 0)), "annoyed": ("half", -0.03, 0.0, ("line", 0.11, -0.012, 0)),
    "proud": ("shut", 0.03, 0.03, ("line", 0.15, 0.055, 0)), "sleepy": ("half", 0.01, -0.03, ("line", 0.07, 0.0, 0)), "asleep": ("shut", 0, 0, ("line", 0.11, 0.032, 0)),
    "worried": ("open", 0.065, -0.03, ("wave", 0.09, -0.01, 0)), "thinking": ("open", 0.055, -0.04, ("side", 0.09, 0.02, 0)), "love": ("arc", 0.03, 0.0, ("line", 0.15, 0.065, 0)),
    "smirk": ("half", 0.0, 0.045, ("side", 0.13, 0.055, 0)), "shocked": ("wide", 0.09, 0.07, ("open", 0.11, 0.0, 0.13)), "talking": ("open", 0.015, 0, ("open", 0.10, 0.01, 0.05)),
    "excited": ("wide", 0.06, 0.04, ("open", 0.16, 0.06, 0.11)), "bored": ("half", -0.005, -0.02, ("line", 0.09, -0.02, 0)), "confused": ("open", 0.08, -0.03, ("side", 0.08, -0.02, 0)), "shy": ("open", 0.05, -0.03, ("line", 0.085, 0.030, 0)),
    "relieved": ("shut", 0.05, -0.02, ("open", 0.08, 0.03, 0.035)), "disgusted": ("half", -0.06, 0.03, ("wave", 0.11, -0.04, 0)), "wink": ("wink", 0.02, 0.02, ("line", 0.16, 0.065, 0)), "determined": ("open", -0.055, 0.02, ("line", 0.09, 0.012, 0)),
}
WEAR = {}   # people from the folder parts: what they wear
LEGS = {}   # poses from the folder parts that also move the legs
LOOKS = {"camera": (0, 0), "left": (-1, 0), "right": (1, 0), "up": (0, 1), "down": (0, -1)}


def _mix(a, b, t):
    if isinstance(a, dict):
        return {k: _mix(a[k], b.get(k, a[k]), t) for k in a}
    if isinstance(a, (tuple, list)):
        return tuple(_mix(x, y, t) for x, y in zip(a, b))
    return a + (b - a) * t if isinstance(a, (int, float)) and isinstance(b, (int, float)) else (a if t < 0.5 else b)


class Face:
    """Eyes, brows and mouth on any surface. `depth(x, z)` tells how far out the surface is at a place."""

    def __init__(self, depth, size=1.0, brows=None, lips=(0.17, 0.045, 0.03), cheeks=(0.62, 0.20, 0.13), scale=1.0):
        self.depth, self.size = depth, size
        self.dark, self.white = kit.ink(), kit.glow((1, 0.93, 0.82), 1.5)
        self.parts, u = [], size
        add = self.parts.append
        self.eyes, self.sparks, self.arcs, self.lids = [], [], [], []
        for _ in (-1, 1):
            self.eyes.append(ball(0.088 * u, (0, 0, 0), self.dark))
            self.sparks.append(ball(0.024 * u, (0, 0, 0), self.white, detail=16))
            self.arcs.append(tube([(0, 0, 0)] * 3, 0.017 * u, self.dark))
            self.lids.append(tube([(0, 0, 0)] * 3, 0.020 * u, self.dark))
        self.brows = [tube([(0, 0, 0)] * 3, 0.0165 * u, brows or self.dark) for _ in (-1, 1)]
        lip = clay(lips, 0.5, 0)
        self.line, self.hole = tube([(0, 0, 0)] * 5, 0.0140 * u, lip), ball(1, (0, 0, 0), clay((0.05, 0.010, 0.012), 0.5, 0))
        self.tongue = ball(1, (0, 0, 0), clay((0.55, 0.12, 0.12), 0.45, 0), detail=24)
        self.tears = [ball(0.036 * u, (0, 0, 0), kit.clay((0.55, 0.75, 0.95), 0.05, 0, clear=0.6), detail=20) for _ in (-1, 1)]
        for things in (self.eyes, self.sparks, self.arcs, self.lids, self.brows, self.tears, [self.line, self.hole, self.tongue]):
            for thing in things:
                add(thing)
        if cheeks:
            for s in (-1, 1):
                x, z = s * 0.345 * u, -0.17 * u
                add(ball(0.085 * u, (x, self.depth(x, z) + 0.022 * u, z), clay(cheeks, 0.7, 0), (1, 0.35, 0.72), (0, 0, s * 0.6 if scale else 0)))

    def put(self, x, z, out=0.0):
        return (x, self.depth(x, z) - out, z)

    def set(self, name, look=(0, 0), blink=False, mouth=None):
        u, (eyes, inner, outer, (shape, wide, lift, gap)) = self.size, FACES.get(name, FACES["calm"])
        if mouth == "open":
            shape, gap, wide = "open", max(gap, 0.05), min(wide, 0.115)
        elif mouth == "half":
            shape, gap, wide = "open", 0.022, min(max(wide, 0.085), 0.125)
        elif mouth == "shut" and shape == "open":
            shape, gap = "line", 0
        if blink and eyes in ("open", "wide", "half"):
            eyes = "shut"
        dx, dz = look[0] * 0.035 * u, look[1] * 0.030 * u
        both = eyes
        for n, s in enumerate((-1, 1)):
            eyes = ("open" if n == 0 or blink else "arc") if both == "wink" else both
            if blink and both == "wink":
                eyes = "shut" if n == 0 else "arc"
            x, z = s * 0.215 * u + dx, -0.02 * u + dz
            big = {"wide": 1.22, "half": 0.95}.get(eyes, 1.0)
            opened = eyes in ("open", "wide", "half")
            kit.show([self.eyes[n], self.sparks[n]], opened)
            kit.show([self.arcs[n]], not opened)
            kit.show([self.lids[n]], eyes == "half")
            kit.show([self.tears[n]], name == "crying")
            self.eyes[n].location = self.put(x, z, -0.020 * u)
            self.eyes[n].scale = [0.088 * u * k * big for k in (0.82, 0.42, 1.12 if eyes != "half" else 0.72)]
            up = 0.052 * big if eyes != "half" else 0.022
            self.sparks[n].location = self.put(x + 0.024 * u + dx * 0.4, z + up * u, 0.016 * u + 0.012 * u * (big - 1))
            self.sparks[n].scale = [0.024 * u * big] * 3
            self.tears[n].location = self.put(s * 0.285 * u, -0.215 * u, 0.012 * u)
            self.tears[n].scale = [0.036 * u * k for k in (0.85, 0.7, 1.35)]
            bow = 0.046 if eyes == "arc" else -0.044
            ends = 0.0 if eyes == "arc" else 0.0
            kit.bend(self.arcs[n], [self.put(x - 0.088 * u, z + ends, 0.010 * u), self.put(x, z + bow * u, 0.014 * u), self.put(x + 0.088 * u, z + ends, 0.010 * u)])
            kit.bend(self.lids[n], [self.put(x - 0.092 * u, z + 0.055 * u, 0.022 * u), self.put(x, z + 0.070 * u, 0.032 * u), self.put(x + 0.092 * u, z + 0.055 * u, 0.022 * u)])
            high = 0.205 + (0.03 if eyes == "wide" else 0)
            kit.bend(self.brows[n], [self.put(s * 0.135 * u, (high + inner) * u, 0.012 * u), self.put(s * 0.215 * u, (high + 0.018 + (inner + outer) / 2) * u, 0.014 * u), self.put(s * 0.300 * u, (high - 0.027 + outer) * u, 0.012 * u)])
        z = -0.262 * u
        opened = shape == "open" and gap > 0
        kit.show([self.hole, self.tongue], opened)
        kit.show([self.line], not opened)
        if opened:
            self.hole.location, self.hole.scale = self.put(0, z - 0.02 * u, -0.018 * u), (wide * u, 0.034 * u, (gap + 0.012) * u)
            self.tongue.location, self.tongue.scale = self.put(0, z - (0.02 + gap * 0.55) * u, -0.004 * u), (wide * 0.62 * u, 0.026 * u, gap * 0.42 * u)
        else:
            corners = {"wave": (0.012, -0.014, 0.014, -0.012, 0.010), "side": (-0.010, -0.012, -0.004, lift * 0.45, lift)}.get(shape)
            if corners is None:
                corners = (lift * 0.75, -lift * 0.12, -lift * 0.42, -lift * 0.12, lift * 0.75)
            kit.bend(self.line, [self.put(wide * k * u, z + c * u, 0.010 * u) for k, c in zip((-1, -0.52, 0, 0.52, 1), corners)])


def _round(x, z):
    """The surface of a head."""
    return -math.sqrt(max(0.60 ** 2 - x * x - z * z * 0.98, 0.01)) * 0.985


class Figure:
    def __init__(self, kind="girl", look=None):
        look = look or {}
        kind = kind if kind in TYPES else "girl"
        self.wear = WEAR.get(kind)
        if self.wear:
            look = {**(getattr(self.wear, "LOOK", None) or {}), **look}
        row = kind
        self.kind = kind = self.wear.BASE if self.wear else kind
        self.hip, self.shoulder, self.head_z, self.width, style, hair, clothes, top, bottom = TYPES[row]
        self.adult = self.hip > 0.8
        self.style, self.clothes = look.get("hair_style") or style, look.get("clothes") or clothes
        self.skin = kit.skin(SKIN.get(look.get("skin"), SKIN["wheat"]), 0.54, 0.04, soft=0.36)
        self.hair = clay(HAIR.get(look.get("hair"), HAIR[hair]), 0.45, 0.35, 26, stretch=(6, 6, 1))
        self.top = kit.cloth(COLOURS.get(look.get("colour"), COLOURS[top]), 0.86, 0.22, 34, sheen=0.40)
        self.bottom = kit.cloth(COLOURS.get(look.get("second"), COLOURS[bottom] if not (self.clothes == "dress" and look.get("colour")) else COLOURS[look["colour"]] if look["colour"] in COLOURS else COLOURS[bottom]), 0.86, 0.22, 34, sheen=0.38)
        self.cream, self.shoe = clay((0.72, 0.66, 0.58), 0.9, 0.12, 8), clay((0.05, 0.028, 0.018), 0.5, 0.1)
        defaults = {"grandpa": ["glasses", "moustache"], "grandma": ["glasses", "bindi"], "woman": ["bindi"], "man": ["moustache"]}.get(kind, [])
        if isinstance(look.get("extras"), list):
            raw_extras = list(look["extras"])
            if "no_glasses" in raw_extras:
                others = [e for e in raw_extras if e not in ("glasses", "no_glasses")]
                self.extras = [e for e in (others or defaults) if e not in ("glasses", "no_glasses")]
            else:
                self.extras = raw_extras
        else:
            self.extras = defaults
        self.base = "stand"
        self._head()
        self.body = None

    # ---------------------------------------------------------- the head

    def _head(self):
        before = set(bpy.data.objects)
        ball(0.62, (0, 0, 0), self.skin, (1, 0.95, 0.98), detail=56)
        for s in (-1, 1):
            ball(0.10, (s * 0.62, -0.02, -0.06), self.skin, (0.5, 1, 1.2))
        ball(0.052, (0, -0.605, -0.115), self.skin, detail=24)
        hair = self.hair
        covered = {"turban", "scarf", "helmet"} & set(self.extras)
        style = "plain" if covered and self.style != "bald" else self.style   # nothing pokes through the cloth
        if style == "bald":
            for s in (-1, 1):
                for a, z, r in ((0.10, -0.02, 0.17), (0.32, 0.02, 0.19), (0.50, -0.06, 0.18)):
                    ball(r, (s * (0.60 - a * 0.42), a * 0.95, z), hair, (0.75, 1, 1.1))
            ball(0.26, (0, 0.52, -0.08), hair, (1.3, 0.6, 0.8))
        else:
            ball(0.665, (0, 0.105, 0.075), hair, (1.03, 0.98, 1.0), detail=56)
            if style in ("braids", "bun", "long"):
                for s in (-1, 1):
                    ball(0.30, (s * 0.27, -0.37, 0.44), hair, (1.15, 0.62, 0.55), (0, s * 0.42, s * 0.35))
            if style == "short":
                for x, y, z, r, t in ((-0.34, -0.36, 0.40, 0.24, -0.3), (-0.06, -0.44, 0.47, 0.25, 0.0), (0.24, -0.41, 0.43, 0.25, 0.3), (0.44, -0.24, 0.34, 0.20, 0.5)):
                    ball(r, (x, y, z), hair, (1.1, 0.62, 0.62), (0, t, 0))
            if style == "side":
                ball(0.40, (0.14, -0.33, 0.47), hair, (1.15, 0.55, 0.46), (0, 0.30, 0.10))
                ball(0.22, (-0.36, -0.30, 0.42), hair, (0.9, 0.62, 0.62), (0, -0.55, -0.35))
            if style == "spiky":
                for k in range(11):
                    a = math.pi * (k + 0.5) / 11
                    x, y = 0.50 * math.cos(a), -0.42 * math.sin(a) + 0.10
                    for back, tall in ((0.0, 0.30 + 0.12 * (k % 2)), (0.32, 0.24 + 0.10 * ((k + 1) % 2))):
                        tube([(x * 0.92, y + back, 0.46), (x * 1.02 + 0.03, y + back - 0.09, 0.50 + tall * 0.62), (x * 1.10 + 0.12, y + back - 0.17, 0.52 + tall)], 0.125, hair, [1.25, 0.85, 0.05])
            if style == "wisp":
                tube([(0, -0.10, 0.68), (0.04, -0.16, 0.86), (0.16, -0.20, 0.90)], 0.07, hair, [1.2, 0.9, 0.3])
            if style in ("ponytail", "puffs"):
                for s in (-1, 1):
                    ball(0.30, (s * 0.27, -0.37, 0.44), hair, (1.15, 0.62, 0.55), (0, s * 0.42, s * 0.35))
                band = clay(COLOURS["red"], 0.6, 0.05)
                if style == "ponytail":
                    kit.ring(0.10, 0.045, (0.10, 0.60, 0.42), band, (1.2, 0, 0))
                    tube([(0.10, 0.62, 0.44), (0.42, 0.82, 0.30), (0.74, 0.62, -0.20), (0.70, 0.42, -0.72)], 0.17, hair, [0.7, 1.15, 1.1, 0.25])
                else:
                    for s in (-1, 1):
                        kit.ring(0.12, 0.045, (s * 0.52, 0.08, 0.46), band, (0, s * 0.7, 0))
                        ball(0.27, (s * 0.66, 0.08, 0.62), hair, detail=30)
            if style == "curly":
                for k in range(26):
                    a, h = k * 2.4, 0.20 + 0.52 * ((k * 7) % 26) / 26
                    r = math.sqrt(max(0.46 - h * h, 0.02))
                    if r * math.sin(a) > -0.42 or h > 0.42:
                        ball(0.17, (r * math.cos(a), r * math.sin(a) * 0.95 + 0.05, h), hair, detail=24)
            if style == "bun":
                ball(0.27, (0, 0.66, 0.10), hair, (1, 0.85, 0.95))
            if style == "long":
                ball(0.50, (0, 0.36, -0.42), hair, (1.12, 0.55, 1.35))
                for s in (-1, 1):
                    ball(0.17, (s * 0.60, 0.05, -0.42), hair, (0.72, 1, 2.5))
            if style == "braids":
                for s in (-1, 1):
                    knots = [(s * (0.60 + 0.02 * k), 0.10 - 0.012 * k, -0.22 - 0.150 * k) for k in range(6)]
                    for k, at in enumerate(knots):
                        ball(0.135 - 0.011 * k, at, hair, (1, 1, 0.88), detail=28)
                    x, y, z = knots[-1]
                    band = clay(COLOURS["red"], 0.6, 0.05)
                    kit.ring(0.075, 0.035, (x, y, z - 0.08), band)
                    ball(0.075, (x, y, z - 0.17), hair, (1, 1, 1.3), detail=24)
                    for side in (-1, 1):
                        ball(0.075, (x + side * 0.085, y - 0.05, z - 0.08), band, (1.1, 0.5, 0.7), (0, side * 0.4, 0), detail=24)
        if "beard" in self.extras:
            ball(0.36, (0, -0.33, -0.44), hair, (1.12, 0.72, 0.80))
        if "moustache" in self.extras:
            for s in (-1, 1):
                tube([(0, -0.625, -0.180), (s * 0.10, -0.612, -0.200), (s * 0.20, -0.560, -0.180)], 0.036, hair, [1, 1, 0.35])
        if "glasses" in self.extras:
            frame = clay((0.03, 0.02, 0.015), 0.35, 0)
            for s in (-1, 1):
                kit.ring(0.135, 0.013, (s * 0.215, -0.640, -0.02), frame, (math.pi / 2, 0, s * 0.22))
                tube([(s * 0.345, -0.60, 0.0), (s * 0.55, -0.32, 0.0), (s * 0.63, 0.0, 0.0)], 0.011, frame)
            tube([(-0.085, -0.665, 0.0), (0, -0.675, 0.015), (0.085, -0.665, 0.0)], 0.012, frame)
        if "bindi" in self.extras:
            ball(0.026, (0, -0.600, 0.135), clay((0.55, 0.01, 0.02), 0.5, 0), (1, 0.4, 1), detail=20)
        if "cap" in self.extras:
            cloth = clay(COLOURS["red"], 0.8, 0.15, 30)
            ball(0.70, (0, 0.06, 0.16), cloth, (1.0, 1.0, 0.92))
            ball(0.36, (0, -0.62, 0.30), cloth, (1.15, 1, 0.16), (0.12, 0, 0))
        if "crown" in self.extras:
            gold = clay((0.80, 0.50, 0.12), 0.25, 0.05, metal=1)
            kit.ring(0.36, 0.045, (0, 0.02, 0.62), gold)
            for k in range(7):
                a = 2 * math.pi * k / 7
                ball(0.075, (0.36 * math.cos(a), 0.02 + 0.36 * math.sin(a), 0.78), gold, (0.8, 0.8, 2.0), detail=20)
        if "turban" in self.extras:
            cloth = clay(COLOURS["orange"], 0.9, 0.2, 20)
            ball(0.66, (0, 0.10, 0.38), cloth, (1.02, 1.0, 0.76))
            for z, r, lean in ((0.38, 0.60, 0.10), (0.53, 0.56, -0.12), (0.67, 0.46, 0.10), (0.79, 0.31, -0.08)):
                kit.ring(r, 0.115, (0, 0.08, z), cloth, (0.18, lean, 0))
        if "scarf" in self.extras:                               # over the head, open around the face
            cloth = clay(COLOURS["teal"], 0.95, 0.2, 26)
            ball(0.74, (0, 0.17, 0.06), cloth, (1.02, 0.98, 1.02), detail=48)
            tube([(-0.42, -0.42, 0.40), (0, -0.52, 0.52), (0.42, -0.42, 0.40), (0.62, -0.26, 0.0), (0.44, -0.34, -0.42), (0, -0.40, -0.60), (-0.44, -0.34, -0.42), (-0.62, -0.26, 0.0), (-0.42, -0.42, 0.40)], 0.085, cloth)
        if "helmet" in self.extras:
            shell = clay(COLOURS["yellow"], 0.35, 0.03)
            turned([(0.68, 0.0), (0.70, 0.05), (0.66, 0.22), (0.54, 0.40), (0.32, 0.53), (0, 0.58)], shell, (0, 0.06, 0.36))
            kit.ring(0.70, 0.05, (0, 0.0, 0.38), shell, (0.05, 0, 0))
            tube([(0, -0.56, 0.60), (0, -0.28, 0.88), (0, 0.10, 0.96), (0, 0.50, 0.82)], 0.075, shell)
        if "flowers" in self.extras:                              # jasmine in the hair
            for k in range(9):
                a = math.pi * k / 8
                ball(0.075, (0.42 * math.cos(a), 0.55 + 0.06 * math.sin(a), 0.36 + 0.30 * math.sin(a)), clay((0.80, 0.78, 0.68), 0.9, 0.1), detail=14)
            for s in (-1, 1):
                ball(0.085, (s * 0.55, -0.02, 0.36), clay((0.80, 0.78, 0.68), 0.9, 0.1), detail=14)
        if "earrings" in self.extras:
            for s in (-1, 1):
                kit.ring(0.055, 0.018, (s * 0.635, -0.05, -0.23), clay((0.80, 0.50, 0.12), 0.25, 0, metal=1), (math.pi / 2, 0, 0.4 * s))
        if "headphones" in self.extras:
            dark = clay((0.04, 0.04, 0.05), 0.4, 0.03)
            tube([(-0.68, 0.02, 0.0), (-0.52, 0.02, 0.56), (0, 0.02, 0.78), (0.52, 0.02, 0.56), (0.68, 0.02, 0.0)], 0.05, dark)
            for s in (-1, 1):
                ball(0.19, (s * 0.68, -0.01, -0.05), clay(COLOURS["red"], 0.4, 0.05), (0.55, 1, 1.15), detail=28)
        brows = self.hair if self.style != "bald" else clay(HAIR["white"], 0.6, 0.1)
        if self.wear and hasattr(self.wear, "head"):
            self.wear.head(self)
        self.face = Face(_round, brows=brows)
        self.mouth_y = 0.0
        self.head = gather(set(bpy.data.objects) - before, name="head")

    # ---------------------------------------------------------- the body

    def _low(self):
        return 0.60 if self.clothes == "dress" else 0.30 if self.clothes == "saree" else 0.18

    def dress(self, base):
        """The clothes for standing, sitting on the floor or on a seat. They are made again when that changes."""
        self.base = base
        before = set(bpy.data.objects)
        w, adult = self.width, self.adult
        floor = base == "floor"
        if base == "lie":
            return self._bed(before)
        hip = self._low() if floor else (0.86 if adult else 0.66) if base == "seat" else self.hip
        rise = self.shoulder - self.hip
        top = hip + rise
        self.lift = top - self.shoulder  # how much lower everything above the hips is
        skirt = self.clothes in ("dress", "saree")
        kurta = self.clothes in ("kurta", "salwar")
        open_, plain = self.clothes in ("jacket", "waistcoat"), self.clothes in ("tshirt", "hoodie")
        self.limbs = {}
        if self.clothes == "dress":
            if floor:
                turned([(0, 0), (1.02, 0), (1.08, 0.10), (0.86, 0.50), (0.52, top - 0.44), (0.38, top - 0.14), (0.22, top), (0, top + 0.02)], self.top)
            else:
                low = hip - 0.26
                turned([(0, low + 0.06), (0.60 * w, low), (0.64 * w, low + 0.05), (0.50 * w, hip + 0.18), (0.40 * w, hip + 0.42), (0.36 * w, top - 0.16), (0.21, top), (0, top + 0.02)], self.top)
        elif self.clothes == "saree":
            if floor:
                turned([(0, 0), (1.06, 0), (1.12, 0.10), (0.88, 0.42), (0.50, 0.80), (0.44, 0.92), (0, 0.94)], self.top)
            elif base == "seat":
                turned([(0, hip - 0.16), (0.52, hip - 0.14), (0.55, hip), (0.46, hip + 0.30), (0, hip + 0.34)], self.top)
                ball(0.44, (0, -0.42, hip - 0.02), self.top, (1.05, 1.25, 0.60))
                turned([(0, 0.05), (0.50, 0.05), (0.52, 0.12), (0.44, hip * 0.6), (0.42, hip + 0.02), (0, hip + 0.06)], self.top, (0, -0.72, 0))
            else:
                turned([(0, 0.04), (0.60, 0.03), (0.63, 0.10), (0.50, 0.55), (0.45, hip), (0.42, hip + 0.28), (0, hip + 0.32)], self.top)
            turned([(0, hip + 0.18), (0.40 * w, hip + 0.20), (0.36 * w, hip + 0.42), (0.385 * w, top - 0.22), (0.31 * w, top - 0.06), (0.17, top + 0.02), (0, top + 0.03)], self.bottom)
            self._pallu(hip, top, w)
        else:
            long = kurta
            low = hip - (0.42 if long and base == "stand" else 0.10)
            flare = 0.50 if long else 0.40
            turned([(0, low + 0.03), (flare * w, low), ((flare + 0.02) * w, low + 0.05), (0.395 * w, hip + 0.22), (0.385 * w, top - 0.26), (0.32 * w, top - 0.07), (0.19, top + 0.01), (0, top + 0.02)], self.top)
            if open_:                                             # a light shirt shows between the two sides of the coat
                ball(0.24, (0, -0.285 * w, hip + 0.56 * rise), self.cream, (0.66, 0.62, 1.60 * rise / 0.96), detail=36)
                for s in (-1, 1):
                    tube([(s * 0.05, -0.41 * w, hip + 0.16 * rise), (s * 0.15, -0.40 * w, hip + 0.60 * rise), (s * 0.17, -0.29 * w, top - 0.05)], 0.050, self.top)
                if self.clothes == "jacket":
                    ball(0.055, (0, -0.415 * w, top - 0.17), self.bottom, (1, 0.7, 0.9), detail=20)
                    tube([(0, -0.430 * w, top - 0.22), (0, -0.452 * w, hip + 0.36 * rise)], 0.040, self.bottom, [0.8, 1.3])
            if self.clothes == "tshirt":                          # a stripe across the chest
                turned([(0.388 * w, hip + 0.42 * rise), (0.402 * w, hip + 0.44 * rise), (0.404 * w, hip + 0.60 * rise), (0.386 * w, hip + 0.62 * rise)], self.cream, steps=0)
            if self.clothes == "hoodie":
                kit.ring(0.27, 0.085, (0, 0.03, top + 0.02), self.top, (0.18, 0, 0))
                ball(0.22, (0, -0.31 * w, hip + 0.26 * rise), self.top, (1.25, 0.5, 0.62), detail=32)
                for s in (-1, 1):
                    tube([(s * 0.09, -0.30, top - 0.06), (s * 0.10, -0.405 * w, top - 0.30)], 0.016, self.cream)
            if self.clothes == "salwar":                          # the scarf: a loop at the neck, both ends over the back
                for s in (-1, 1):
                    tube([(0, -0.415 * w, top - 0.34), (s * 0.20, -0.33 * w, top - 0.10), (s * 0.27, 0.02, top + 0.03), (s * 0.24, 0.36 * w, top - 0.30), (s * 0.24, 0.46 * w, hip + 0.10)], 0.075, self.bottom, [1, 1, 1, 1.2, 1.5])
            for k in range(0 if plain or open_ or self.clothes == "salwar" else 3 if long else 4):
                z = top - 0.16 - 0.15 * k
                ball(0.022, (0, -0.372 * w - 0.012 + 0.05 * (k == 0), z), self.cream, detail=16)
        if self.clothes != "saree":
            turned([(0.19, top - 0.05), (0.31 * w, top - 0.09), (0.28, top + 0.01), (0.17, top + 0.05)], self.cream if self.clothes == "dress" else self.top)
        turned([(0.13, top - 0.05), (0.13, top + 0.20)], self.skin, steps=0)
        legs = self.bottom if not skirt else self.skin
        if self.clothes == "kurta" and self.kind == "grandpa" and not floor and base == "stand":  # a dhoti
            turned([(0, 0.10), (0.36, 0.09), (0.40, 0.14), (0.42, hip * 0.6), (0.40, hip), (0, hip + 0.05)], self.bottom)
        hidden = (self.clothes == "saree") or (self.clothes == "dress" and floor)
        for s in (-1, 1):
            if not hidden:
                self.limbs[f"leg{s}"] = tube([(0, 0, 0)] * 3, 0.135 if self.clothes != "dress" else 0.10, legs, [1.1, 1, 0.92])
            self.limbs[f"foot{s}"] = ball(0.16, (0, 0, 0), self.shoe if base != "floor" else self.skin, (0.85, 1.35, 0.75))
            self.limbs[f"arm{s}"] = tube([(0, 0, 0)] * 4, 0.118, self.top if self.clothes != "saree" else self.skin, [1.02, 1.0, 0.92, 0.84])
            if self.clothes == "saree":
                self.limbs[f"sleeve{s}"] = tube([(0, 0, 0)] * 2, 0.138, self.bottom)
            self.limbs[f"hand{s}"] = ball(0.118, (0, 0, 0), self.skin)
        if self.wear and hasattr(self.wear, "body"):
            self.wear.body(self, hip, top)
        self.body = gather(set(bpy.data.objects) - before, name="body")
        if not hasattr(self, "handle"):
            self.handle = gather([self.body, self.head], name="figure")
        else:
            self.body.parent = self.handle

    def _bed(self, before):
        """Asleep on the side, under a blanket, face to the camera."""
        blanket = clay((0.09, 0.17, 0.27), 0.95, 0.4, 30)
        ball(0.62, (-1.02, 0.18, 0.22), self.cream, (1.55, 1.05, 0.42), (0, 0.05, 0.06))
        long = 1.25 if self.adult else 1.0
        ball(1.0, (0.95 * long, 0.35, 0.36), blanket, (1.55 * long, 0.80, 0.66), (0, 0.03, 0))
        ball(0.62, (-0.02, 0.20, 0.46), blanket, (1.0, 0.92, 0.72))
        ball(0.5, (2.15 * long, 0.30, 0.24), blanket, (1.0, 0.9, 0.6))
        tube([(-0.25, -0.30, 0.42), (-0.45, -0.62, 0.26), (-0.72, -0.70, 0.16)], 0.115, self.top, [1, 1, 0.85])
        ball(0.105, (-0.80, -0.72, 0.15), self.skin)
        self.lift, self.limbs = 0.80 - self.head_z, {}
        self.body = gather(set(bpy.data.objects) - before, name="body")
        if not hasattr(self, "handle"):
            self.handle = gather([self.body, self.head], name="figure")
        else:
            self.body.parent = self.handle

    def _pallu(self, hip, top, w):
        """The end of a saree: a band over the left shoulder, falling down the back."""
        def radius(z):
            t = (z - hip) / (top - hip)
            return (0.455 - 0.03 * t if t < 0.75 else 0.43 - 0.55 * (t - 0.75)) * w
        points, faces, across = [], [], 7
        path = [(math.radians(-20 - 95 * t), hip + 0.14 + (top - hip - 0.06) * t ** 1.05) for t in (k / 14 for k in range(15))]
        path += [(math.radians(-115 - 65 * t), top + 0.09 - 0.05 * t) for t in (k / 5 for k in range(1, 6))]
        path += [(math.radians(-186), top - 0.02 - (top - hip) * t) for t in (k / 7 for k in range(1, 8))]
        for angle, z in path:
            for k in range(across):
                zz = z + 0.40 * (k / (across - 1) - 0.5) * (1 if z < top - 0.12 else 0.55)
                r = max(radius(min(max(zz, hip), top + 0.02)) + 0.030 + 0.012 * math.sin(k * 2.1), 0.17)
                points.append((-r * math.sin(angle) * -1, -r * math.cos(angle), zz))
        for i in range(len(path) - 1):
            for k in range(across - 1):
                p = i * across + k
                faces.append((p, p + 1, p + across + 1, p + across))
        mesh = bpy.data.meshes.new("pallu")
        mesh.from_pydata(points, [], faces)
        for face in mesh.polygons:
            face.use_smooth = True
        mesh.materials.append(self.top)
        band = kit._link(bpy.data.objects.new("pallu", mesh))
        shell = band.modifiers.new("shell", "SOLIDIFY")
        shell.thickness = 0.035
        soft = band.modifiers.new("soft", "SUBSURF")
        soft.levels = soft.render_levels = 1

    # ---------------------------------------------------------- poses

    def points(self, pose, head=(0, 0, 0)):
        """Where hands, elbows, knees and feet go for a pose. Everything is a number, so poses can be blended."""
        base, hands = POSES.get(pose, POSES["stand"])
        lift = {"floor": self._low(), "seat": 0.86 if self.adult else 0.66}.get(base, self.hip) - self.hip
        top, head_z, w = self.shoulder + lift, self.head_z + lift, self.width
        spots = {"base": base, "up": 0.0, "lean": 0.0, "turn": 0.0, "head": tuple(head)}
        for s in (-1, 1):
            x, y, z, out = hands(s, top, head_z, self.hip + lift)
            if self.hip < 0.5:                                    # short arms
                x, y, z = x * 0.88, y * 0.88 - 0.04, top + (z - top) * 0.74
            hand = (x, y, z)
            root = (s * 0.31 * w, -0.02, top - 0.13)
            mid = tuple((a + b) / 2 for a, b in zip(root, hand))
            reach = math.dist(root, hand)
            slack = math.sqrt(max((0.94 if self.adult else 0.80) ** 2 - reach ** 2, 0.0)) * 0.42
            spots[f"root{s}"], spots[f"hand{s}"] = root, hand
            spots[f"elbow{s}"] = (mid[0] + s * slack * out, mid[1] + 0.10 * slack, mid[2] - slack * (1.15 - out * 0.6))
        hip = self.hip + lift
        if base == "floor":
            for s in (-1, 1):
                if self.clothes == "dress":
                    spots[f"leg{s}"] = ((s * 0.2, -0.3, 0.15), (s * 0.3, -0.7, 0.15), (s * 0.36, -0.95, 0.13))
                    spots[f"foot{s}"] = (s * 0.36, -1.02, 0.13)
                elif self.clothes == "saree":
                    spots[f"leg{s}"] = ((0, 0, 0),) * 3
                    spots[f"foot{s}"] = (s * 0.22, -0.98, 0.09)
                else:
                    spots[f"leg{s}"] = ((s * 0.20, 0.0, 0.18), (s * 0.80, -0.42, 0.24), (s * -0.02, -0.74, 0.13 + 0.05 * (s > 0)))
                    spots[f"foot{s}"] = (s * -0.12, -0.80, 0.13 + 0.06 * (s > 0))
        elif base == "seat":
            for s in (-1, 1):
                spots[f"leg{s}"] = ((s * 0.19, -0.05, hip + 0.02), (s * 0.23, -0.72, hip + 0.02), (s * 0.23, -0.76, 0.16))
                spots[f"foot{s}"] = (s * 0.23, -0.84, 0.11)
        else:
            step = {"walk": 0.34, "run": 0.5}.get(pose, 0.0)
            for s in (-1, 1):
                back = max(s * step, 0) * 0.30
                spots[f"leg{s}"] = ((s * 0.18, 0.0, hip + 0.02), (s * 0.19, -s * step * 0.55 - 0.05 * bool(step), hip * 0.52), (s * 0.19, s * step, 0.16 + back))
                spots[f"foot{s}"] = (s * 0.20, s * step - 0.06, 0.11 + back)
        if pose in LEGS and base == "stand":
            for s in (-1, 1):
                knee, foot = LEGS[pose](s, hip)
                spots[f"leg{s}"] = ((s * 0.18, 0.0, hip + 0.02), tuple(knee), (foot[0], foot[1] + 0.06, foot[2] + 0.05))
                spots[f"foot{s}"] = tuple(foot)
        return spots

    def stride(self, spots, phase, run=False, free=True):
        """One moment of walking, `phase` from 0 to 2 pi is two steps. The foot on the ground moves back as fast as the
        body moves forward, so nothing slides. Returns the points and how high the body is."""
        long, high = self.reach(run), 0.34 if run else 0.20
        hip = self.hip
        for s in (-1, 1):
            a = (phase + (0 if s > 0 else math.pi)) % (2 * math.pi)
            if a < math.pi:
                y, z = -long + 2 * long * a / math.pi, 0.0
            else:
                y, z = long * math.cos(a - math.pi), high * math.sin(a - math.pi)
            if self.clothes in ("saree", "dress"):               # small steps under a skirt
                y, z = y * (0.40 if self.clothes == "saree" else 0.7), z * 0.3
            spots[f"leg{s}"] = ((s * 0.18, 0.0, hip + 0.02), (s * 0.19, y * 0.5 - 0.06 - z * 0.9, hip * 0.52 + z * 0.55), (s * 0.19, y + 0.06, 0.16 + z))
            spots[f"foot{s}"] = (s * 0.20, y, 0.11 + z)
            if free:                                              # the arms swing against the legs
                root = spots[f"root{s}"]
                hand = (s * 0.47, -y * (1.0 if run else 0.75) - 0.12, root[2] - (0.50 if run else 0.70) * (1.0 if self.adult else 0.86) + abs(y) * 0.12)
                spots[f"hand{s}"] = hand
                spots[f"elbow{s}"] = (s * 0.56, (root[1] + hand[1]) / 2 + 0.16, (root[2] + hand[2]) / 2 - 0.06)
        return spots, (0.13 if run else 0.045) * abs(math.sin(phase if run else phase + math.pi / 2))

    def anchors(self):
        """Local-space interaction anchors computed from the current pose spots."""
        spots = getattr(self, "spots", None) or self.points("stand")
        lift = getattr(self, "lift", 0.0)
        hl = tuple(spots.get("hand-1", (-0.35, -0.5, self.shoulder + lift - 0.45)))
        hr = tuple(spots.get("hand1", (0.35, -0.5, self.shoulder + lift - 0.45)))
        mid = tuple((a + b) * 0.5 for a, b in zip(hl, hr))
        hip_z = self.hip + lift
        return {
            "head": (0.0, -0.03, self.head_z + lift),
            "chest": (0.0, -0.35, (self.shoulder + hip_z) * 0.5 + 0.15),
            "hip": (0.0, 0.0, hip_z),
            "seat_contact": (0.0, 0.0, hip_z - 0.08),
            "feet": (0.0, 0.0, 0.0),
            "hand_left": hl,
            "hand_right": hr,
            "hold_one_hand": (hl[0], hl[1] - 0.12, hl[2]),
            "hold_two_hand": (mid[0], mid[1] + 0.02, mid[2]),
        }

    def reach(self, run=False):
        """Half the length of a step."""
        return (0.42 if self.adult else 0.30 if self.hip > 0.5 else 0.20) * (1.35 if run else 1.0)

    def pose(self, spots, face="calm", look=(0, 0), blink=False, mouth=None):
        if self.body is None or spots["base"] != self.base:
            if self.body is not None:
                for thing in kit.family(self.body):
                    bpy.data.objects.remove(thing)
            self.dress(spots["base"])
        if self.base == "lie":
            self.head.location, self.head.rotation_euler = (-0.92, 0.02, 0.80 + spots["up"]), (0.10 + spots["head"][0] * 0.3, math.radians(-74), 0.06)
            self.face.set(face, look, blink, mouth)
            self.spots = spots
            return
        for s in (-1, 1):
            kit.bend(self.limbs[f"arm{s}"], [spots[f"root{s}"], tuple((a * 0.45 + b * 0.55) for a, b in zip(spots[f"root{s}"], spots[f"elbow{s}"])), spots[f"elbow{s}"], spots[f"hand{s}"]])
            if f"sleeve{s}" in self.limbs:
                root, elbow = spots[f"root{s}"], spots[f"elbow{s}"]
                kit.bend(self.limbs[f"sleeve{s}"], [root, tuple(a + (b - a) * 0.62 for a, b in zip(root, elbow))])
            self.limbs[f"hand{s}"].location = spots[f"hand{s}"]
            if f"leg{s}" in self.limbs:
                kit.bend(self.limbs[f"leg{s}"], spots[f"leg{s}"])
            self.limbs[f"foot{s}"].location = spots[f"foot{s}"]
        nod, turn, tilt = spots["head"]
        self.head.location = (0, -0.03 - 0.05 * max(nod, 0), self.head_z + self.lift)
        self.head.rotation_euler = (nod, tilt, turn)
        self.face.set(face, look, blink, mouth)
        self.spots = spots


def _pair(x, y, z, out=1.0):
    return lambda s, top, head, hip: (s * x, y, top + z, out)


POSES = {
    # name: (base, hand position for side s, with heights of shoulders, head and hips, and how far the elbow goes out)
    "stand": ("stand", _pair(0.52, -0.10, -0.88)),
    "sleep": ("lie", _pair(0.3, -0.3, -0.5)),
    "walk": ("stand", lambda s, top, head, hip: (s * 0.50, s * -0.42, top - 0.72, 0.6)),
    "run": ("stand", lambda s, top, head, hip: (s * 0.50, s * -0.55, top - 0.42, 0.7)),
    "wave": ("stand", lambda s, top, head, hip: (0.86, -0.28, top + 0.66, 0.8) if s > 0 else (-0.52, -0.10, top - 0.88, 1)),
    "point": ("stand", lambda s, top, head, hip: (0.62, -0.82, top + 0.10, 0.4) if s > 0 else (-0.52, -0.10, top - 0.88, 1)),
    "cheer": ("stand", _pair(0.78, -0.22, 0.72, 0.9)),
    "shock": ("stand", lambda s, top, head, hip: (s * 0.56, -0.44, head - 0.24, 1.0)),
    "hide": ("stand", lambda s, top, head, hip: (s * 0.215, -0.69, head - 0.03, 1.0)),
    "think": ("stand", lambda s, top, head, hip: (0.16, -0.66, head - 0.46, 0.7) if s > 0 else (-0.10, -0.52, top - 0.52, 0.8)),
    "hips": ("stand", lambda s, top, head, hip: (s * 0.42, -0.14, hip + 0.16, 1.5)),
    "shrug": ("stand", _pair(0.86, -0.42, -0.30, 0.5)),
    "crossed": ("stand", lambda s, top, head, hip: (s * -0.20, -0.52 - 0.05 * (s > 0), top - 0.44 + 0.08 * (s > 0), 1.1)),
    "hold": ("stand", _pair(0.25, -0.68, -0.42, 0.9)),
    "give": ("stand", _pair(0.22, -0.92, -0.18, 0.6)),
    "pray": ("stand", _pair(0.075, -0.62, -0.18, 1.0)),
    "hug": ("stand", _pair(0.34, -0.72, -0.12, 1.1)),
    "sit": ("floor", _pair(0.27, -0.72, -0.56, 0.9)),
    "sit_hold": ("floor", _pair(0.25, -0.76, -0.50, 0.9)),
    "sit_wave": ("floor", lambda s, top, head, hip: (0.86, -0.28, top + 0.62, 0.8) if s > 0 else (-0.42, -0.60, top - 0.62, 1)),
    "sit_hide": ("floor", lambda s, top, head, hip: (s * 0.215, -0.69, head - 0.03, 1.0)),
    "sit_think": ("floor", lambda s, top, head, hip: (0.16, -0.66, head - 0.46, 0.7) if s > 0 else (-0.24, -0.66, top - 0.62, 0.8)),
    "sit_cheer": ("floor", _pair(0.78, -0.22, 0.70, 0.9)),
    "chair": ("seat", _pair(0.27, -0.62, -0.62, 0.8)),
    "chair_hold": ("seat", _pair(0.25, -0.70, -0.44, 0.9)),
    "chair_type": ("seat", _pair(0.24, -0.86, -0.52, 0.8)),
    "chair_think": ("seat", lambda s, top, head, hip: (0.16, -0.66, head - 0.46, 0.7) if s > 0 else (-0.24, -0.70, top - 0.56, 0.8)),
    "chair_cheer": ("seat", _pair(0.78, -0.22, 0.70, 0.9)),
}
