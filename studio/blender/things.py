"""Objects. Each one stands on the ground at its own zero point and looks towards -y. Any of them can get a face."""
import math

import bpy

from . import kit
from .kit import ball, box, clay, glow, ring, rod, tube, turned, wood
from .people import COLOURS, Face


def paint(name, other="red", rough=0.45, bump=0.08):
    return clay(COLOURS.get(name, COLOURS[other]), rough, bump, 22)


STEEL, BRASS, BLACK, PAPER = ((0.55, 0.56, 0.58), 0.28, 0.06), ((0.80, 0.50, 0.16), 0.24, 0.10), ((0.02, 0.02, 0.024), 0.35, 0.03), ((0.78, 0.74, 0.66), 0.85, 0.06)


def _m(spec, metal=0):
    if metal:
        return kit.metal(spec[0], spec[1], spec[2])
    return clay(spec[0], spec[1], spec[2], 12)


OPENABLE = {"box", "gift", "book", "laptop", "fridge", "oven"}


def teddy(c, on):
    fur, light = kit.cloth((0.23, 0.115, 0.05), 0.95, 0.6, 40, sheen=0.55), kit.cloth((0.50, 0.33, 0.19), 0.95, 0.5, 40, sheen=0.45)
    ball(0.27, (0, 0, 0.27), fur, (1, 0.85, 1.08))
    ball(0.22, (0, -0.02, 0.66), fur)
    ball(0.10, (0, -0.19, 0.62), light, (1, 0.8, 0.8))
    ball(0.032, (0, -0.27, 0.65), kit.ink(), detail=20)
    for s in (-1, 1):
        ball(0.082, (s * 0.165, 0, 0.83), fur)
        ball(0.05, (s * 0.165, -0.055, 0.83), light)
        ball(0.10, (s * 0.25, -0.06, 0.40), fur, (1, 1, 1.5), (0, s * 0.5, 0))
        ball(0.115, (s * 0.17, -0.20, 0.10), fur, (1, 1.5, 1))
        ball(0.024, (s * 0.08, -0.205, 0.72), kit.ink(), detail=20)


def candle(c, on, tall=1.0):
    wax = clay((0.95, 0.80, 0.56), 0.36, 0.10, 7, soft=0.55)
    r, h = 0.30, tall
    turned([(0, 0), (r * 0.96, 0), (r, 0.03), (r * 1.005, h * 0.5), (r, h - 0.07), (r * 0.97, h + 0.01), (r * 0.90, h + 0.035), (r * 0.80, h + 0.01), (r * 0.66, h - 0.055), (r * 0.35, h - 0.075), (0, h - 0.08)], wax)
    turned([(0, 0), (0.46, 0), (0.44, 0.03), (0.30, 0.05)], wax)
    rod(0.011, 0.16, (0.004, 0, h), clay((0.012, 0.01, 0.01), 0.9, 0), (0.06, 0.10, 0))
    if on:
        kit.flame((0.012, 0, h + 0.045))
        kit.soft_light((-0.9, -1.9, 0.9), (0, 0, h * 0.45), 0.5, 7, (1, 0.50, 0.20))
        kit.point_light((0, -0.05, h + 0.35), 24, (1, 0.52, 0.20), 0.10)


def diya(c, on):
    mud = kit.stone((0.36, 0.12, 0.05), 0.8, 0.18, 16)
    turned([(0, 0), (0.16, 0), (0.30, 0.10), (0.36, 0.20), (0.33, 0.21), (0.24, 0.12), (0, 0.09)], mud)
    turned([(0, 0.15), (0.29, 0.15)], clay((0.5, 0.28, 0.05), 0.05, 0), steps=0)
    if on:
        kit.flame((0, -0.20, 0.16), 0.8, 14)
        kit.point_light((0, -0.25, 0.45), 16, (1, 0.52, 0.20), 0.08)


def phone(c, on):
    box((0.52, 0.06, 1.02), (0, 0, 0.51), _m(BLACK), 0.05)
    box((0.46, 0.012, 0.94), (0, -0.030, 0.51), glow((0.13, 0.36, 0.95), 0.9) if on else clay((0.006, 0.006, 0.008), 0.04, 0), 0.03)
    box((0.17, 0.02, 0.24), (-0.13, 0.035, 0.83), clay((0.05, 0.05, 0.06), 0.3, 0), 0.03)
    for z in (0.88, 0.78):
        ball(0.045, (-0.13, 0.045, z), clay((0.02, 0.03, 0.07), 0.05, 0), (1, 0.5, 1), detail=16)
    if on:
        kit.soft_light((0, -0.08, 0.51), (0, -3, 0.75), 0.6, 13, (0.50, 0.72, 1.0))


def cup(c, on):
    glaze = kit.ceramic(COLOURS.get(c, COLOURS["teal"]), 0.22, 0.04, 20, coat=0.55)
    turned([(0, 0), (0.17, 0), (0.20, 0.03), (0.24, 0.42), (0.235, 0.44), (0.21, 0.43), (0.18, 0.08), (0, 0.06)], glaze)
    turned([(0, 0.35), (0.21, 0.35)], clay((0.30, 0.13, 0.05), 0.08, 0), steps=0)
    ring(0.12, 0.030, (0.29, 0, 0.23), glaze, (math.pi / 2, 0, 0))


def glass(c, on):  # a small tea glass
    turned([(0, 0), (0.12, 0), (0.14, 0.02), (0.125, 0.14), (0.16, 0.36), (0.15, 0.36), (0.115, 0.14), (0.12, 0.04), (0, 0.03)], kit.glass((0.95, 0.97, 0.97), 0.03, 1.45, 0.9))
    turned([(0, 0.035), (0.112, 0.04), (0.112, 0.14), (0.138, 0.28), (0, 0.28)], clay((0.36, 0.16, 0.06), 0.15, 0), steps=0)


def plate(c, on):
    turned([(0, 0), (0.30, 0), (0.42, 0.05), (0.44, 0.07), (0.40, 0.065), (0.28, 0.03), (0, 0.03)], _m(STEEL, 1))
    for x, y, r, tone in ((0.0, 0.02, 0.19, (0.78, 0.74, 0.66)), (0.21, -0.12, 0.09, (0.62, 0.26, 0.03)), (-0.21, -0.10, 0.09, (0.10, 0.26, 0.05))):
        ball(r, (x, y, 0.05), clay(tone, 0.85, 0.6, 30), (1, 1, 0.6))


def tiffin(c, on):
    metal = _m(STEEL, 1)
    for k in range(3):
        turned([(0, 0), (0.25, 0), (0.27, 0.02), (0.27, 0.22), (0.25, 0.24), (0, 0.24)], metal, (0, 0, k * 0.25))
    turned([(0.28, 0.75), (0.25, 0.80), (0.06, 0.83), (0, 0.83)], metal)
    tube([(-0.30, 0, 0.1), (-0.31, 0, 0.8), (-0.12, 0, 1.0), (0.12, 0, 1.0), (0.31, 0, 0.8), (0.30, 0, 0.1)], 0.022, metal)


def book(c, on):
    cover = paint(c, "red", 0.6)
    box((0.62, 0.13, 0.84), (0, 0, 0.42), cover, 0.03)
    box((0.56, 0.10, 0.80), (0.035, 0, 0.42), _m(PAPER), 0.01)
    box((0.36, 0.01, 0.10), (0, -0.068, 0.60), clay(COLOURS["gold"], 0.4, 0), 0.004)


def letter(c, on):
    box((0.82, 0.03, 0.54), (0, 0, 0.27), _m(PAPER), 0.012)
    for s in (-1, 1):
        tube([(s * 0.40, -0.018, 0.53), (0, -0.024, 0.24)], 0.008, clay((0.5, 0.44, 0.35), 0.9, 0))
    ball(0.055, (0, -0.02, 0.24), paint("red"), (1, 0.4, 1), detail=24)


def gift(c, on):
    ribbon = clay(COLOURS["gold"], 0.35, 0.05)
    box((0.72, 0.72, 0.62), (0, 0, 0.31), paint(c, "red", 0.55), 0.04)
    box((0.78, 0.78, 0.12), (0, 0, 0.63), paint(c, "red", 0.55), 0.03)
    box((0.13, 0.80, 0.72), (0, 0, 0.345), ribbon, 0.01)
    box((0.80, 0.13, 0.72), (0, 0, 0.345), ribbon, 0.01)
    for s in (-1, 1):
        ring(0.12, 0.035, (s * 0.12, 0, 0.80), ribbon, (math.pi / 2, s * 0.5, 0))


def ball_(c, on):
    ball(0.26, (0, 0, 0.26), paint(c, "red", 0.4, 0.2), detail=48)
    ring(0.255, 0.012, (0, 0, 0.26), _m(PAPER), (math.pi / 2, 0.4, 0.3))


def balloon(c, on):
    ball(0.42, (0, 0, 2.3), paint(c, "red", 0.18, 0.0), (1, 1, 1.15), detail=56)
    tube([(0, 0, 1.80), (0.06, 0, 1.2), (-0.03, 0, 0.6), (0, 0, 0.0)], 0.007, _m(PAPER))


def kite(c, on):
    box((0.72, 0.02, 0.72), (0, 0, 0.62), paint(c, "pink", 0.8), 0.004, (0, math.pi / 4, 0))
    tube([(0, 0.01, 0.12), (0, 0.01, 1.12)], 0.012, wood())
    tube([(0, 0, 0.10), (0.12, 0, -0.15), (-0.05, 0, -0.42)], 0.02, paint("yellow"))


def lamp(c, on):
    turned([(0, 0), (0.22, 0), (0.23, 0.04), (0.06, 0.09), (0.04, 0.2), (0.10, 0.34), (0.04, 0.50), (0.035, 0.72)], _m(BRASS, 1))
    shade = clay((0.80, 0.62, 0.40), 0.8, 0.1, 30, clear=0.25) if not on else glow((1, 0.62, 0.30), 2.4)
    turned([(0.40, 0.70), (0.22, 1.16)], shade, steps=0, thick=0.015)
    if on:
        kit.point_light((0, 0, 0.92), 120, (1, 0.66, 0.34), 0.14)


def clock(c, on):  # an alarm clock with bells
    body = paint(c, "red", 0.35)
    rod(0.40, 0.24, (0, 0, 0.52), body, (math.pi / 2, 0, 0))
    rod(0.34, 0.02, (0, -0.125, 0.52), _m(PAPER), (math.pi / 2, 0, 0))
    for k in range(12):
        a = math.pi * k / 6
        ball(0.018 if k % 3 else 0.030, (0.28 * math.sin(a), -0.136, 0.52 + 0.28 * math.cos(a)), kit.ink(), (1, 0.4, 1), detail=16)
    if not c.endswith("face"):
        tube([(0, -0.145, 0.52), (-0.10, -0.145, 0.66)], 0.017, kit.ink())
        tube([(0, -0.150, 0.52), (0.13, -0.150, 0.70)], 0.012, kit.ink())
    for s in (-1, 1):
        ball(0.15, (s * 0.23, 0, 0.94), _m(BRASS, 1), (1, 1, 0.75), (0, s * 0.45, 0))
        tube([(s * 0.22, 0, 0.18), (s * 0.30, 0, 0.0)], 0.038, _m(BRASS, 1))
    tube([(-0.10, 0, 1.06), (0, 0, 1.13), (0.10, 0, 1.06)], 0.022, _m(BRASS, 1))


def wall_clock(c, on):
    rod(0.46, 0.10, (0, 0, 0.46), wood(1.4), (math.pi / 2, 0, 0))
    rod(0.39, 0.03, (0, -0.045, 0.46), _m(PAPER), (math.pi / 2, 0, 0))
    tube([(0, -0.07, 0.46), (0.0, -0.07, 0.74)], 0.014, kit.ink())
    tube([(0, -0.07, 0.46), (-0.18, -0.07, 0.56)], 0.018, kit.ink())


def laptop(c, on):
    metal = _m(STEEL)
    box((1.10, 0.74, 0.05), (0, 0, 0.025), metal, 0.02)
    box((0.94, 0.36, 0.01), (0, 0.08, 0.053), _m(BLACK), 0.005)
    box((1.10, 0.04, 0.74), (0, 0.44, 0.40), metal, 0.02, (-0.22, 0, 0))
    box((1.02, 0.012, 0.66), (0, 0.412, 0.40), glow((0.24, 0.50, 1.0), 1.1) if on else _m(BLACK), 0.01, (-0.22, 0, 0))
    if on:
        kit.soft_light((0, 0.36, 0.45), (0, -2, 0.9), 0.9, 22, (0.6, 0.78, 1))


def bag(c, on):
    cloth = kit.cloth(COLOURS.get(c, COLOURS["blue"]), 0.88, 0.22, 28, sheen=0.45)
    box((0.80, 0.42, 0.95), (0, 0, 0.48), cloth, 0.16)
    box((0.62, 0.16, 0.42), (0, -0.24, 0.30), cloth, 0.07)
    tube([(-0.16, 0, 0.93), (0, 0, 1.10), (0.16, 0, 0.93)], 0.035, _m(BLACK))
    tube([(-0.28, -0.325, 0.46), (0.28, -0.325, 0.46)], 0.012, kit.metal(COLOURS["gold"], 0.32, 0.04))


def fridge(c, on):
    coat = paint(c, "cream", 0.32, 0.03)
    box((1.36, 1.10, 3.10), (0, 0, 1.55), coat, 0.12)
    box((1.38, 0.02, 0.025), (0, -0.55, 2.10), _m(BLACK), 0.004)
    for z in (1.55, 2.52):
        tube([(-0.54, -0.56, z - 0.24), (-0.54, -0.66, z - 0.20), (-0.54, -0.66, z + 0.20), (-0.54, -0.56, z + 0.24)], 0.030, _m(STEEL, 1))
    if on:
        box((0.26, 0.02, 0.06), (0.0, -0.555, 2.98), glow((0.3, 0.9, 1.0), 3.0), 0.01)


def oven(c, on):  # a microwave
    box((1.30, 0.80, 0.82), (0, 0, 0.41), paint(c, "grey", 0.35, 0.03), 0.07)
    box((0.84, 0.02, 0.60), (-0.16, -0.405, 0.41), glow((1.0, 0.62, 0.25), 1.6) if on else _m(BLACK), 0.03)
    for k in range(3):
        rod(0.055, 0.04, (0.47, -0.41, 0.22 + 0.19 * k), _m(STEEL), (math.pi / 2, 0, 0))


def washer(c, on):
    box((1.35, 1.10, 1.60), (0, 0, 0.80), paint(c, "white", 0.32, 0.03), 0.09)
    ring(0.42, 0.055, (0, -0.56, 0.72), _m(STEEL), (math.pi / 2, 0, 0))
    ball(0.40, (0, -0.52, 0.72), clay((0.10, 0.20, 0.30), 0.05, 0), (1, 0.22, 1))


def tv(c, on):
    box((2.30, 0.12, 1.34), (0, 0, 0.80), _m(BLACK), 0.03)
    box((2.18, 0.02, 1.22), (0, -0.065, 0.80), glow((0.16, 0.38, 0.95), 1.0) if on else clay((0.006, 0.006, 0.008), 0.05, 0), 0.01)
    box((0.80, 0.34, 0.05), (0, 0, 0.03), _m(BLACK), 0.02)
    rod(0.05, 0.16, (0, 0, 0.10), _m(BLACK))
    if on:
        kit.soft_light((0, -0.1, 0.80), (0, -4, 0.9), 1.6, 60, (0.5, 0.7, 1))


def robot(c, on):
    metal, joint = paint(c, "sky", 0.35, 0.06), _m(STEEL, 1)
    box((0.92, 0.62, 0.86), (0, 0, 0.86), metal, 0.16)
    box((1.10, 0.76, 0.82), (0, 0, 1.82), metal, 0.22)
    rod(0.14, 0.18, (0, 0, 1.36), joint)
    box((0.90, 0.03, 0.62), (0, -0.375, 1.82), clay((0.012, 0.016, 0.024), 0.08, 0), 0.12)
    rod(0.022, 0.26, (0, 0, 2.34), joint)
    ball(0.075, (0, 0, 2.50), glow((1.0, 0.25, 0.12), 5) if on else paint("red"))
    ball(0.055, (0.22, -0.32, 1.02), glow((0.3, 1.0, 0.5), 4) if on else paint("green"), (1, 0.5, 1), detail=20)
    for s in (-1, 1):
        rod(0.13, 0.12, (s * 0.60, 0, 1.82), joint, (0, math.pi / 2, 0))
        tube([(s * 0.46, 0, 1.12), (s * 0.72, -0.10, 0.90), (s * 0.60, -0.36, 0.72)], 0.075, joint)
        ball(0.13, (s * 0.59, -0.42, 0.70), metal)
        tube([(s * 0.22, 0, 0.46), (s * 0.22, 0, 0.14)], 0.10, joint)
        ball(0.19, (s * 0.22, -0.06, 0.10), metal, (0.95, 1.35, 0.6))


def bulb(c, on):
    ball(0.26, (0, 0, 0.62), glow((1, 0.75, 0.36), 9) if on else clay((0.9, 0.92, 0.9), 0.03, 0, clear=0.9), (1, 1, 1.08))
    turned([(0.10, 0.02), (0.13, 0.10), (0.12, 0.26), (0.17, 0.42)], _m(STEEL, 1))
    if on:
        kit.point_light((0, -0.4, 0.75), 60, (1, 0.72, 0.38), 0.2)


def plant(c, on):
    turned([(0, 0), (0.24, 0), (0.32, 0.42), (0.35, 0.44), (0.30, 0.44), (0, 0.38)], clay((0.40, 0.14, 0.06), 0.8, 0.12))
    for k in range(9):
        a, h = k * 2.4, 0.75 + 0.09 * (k % 4)
        ball(0.17, (0.26 * math.cos(a), 0.26 * math.sin(a), h), clay(COLOURS["green"], 0.6, 0.15), (0.55, 0.9, 1.5), (0.55 * math.sin(a), 0.55 * math.cos(a), a), detail=24)


def flower(c, on):
    tube([(0, 0, 0), (0.03, 0, 0.45), (0, -0.04, 0.85)], 0.022, clay(COLOURS["green"], 0.7, 0.1))
    for k in range(6):
        a = math.pi * k / 3
        ball(0.12, (0.14 * math.cos(a), -0.06, 0.90 + 0.14 * math.sin(a)), paint(c, "pink", 0.6), (1, 0.45, 1), detail=24)
    ball(0.085, (0, -0.10, 0.90), paint("yellow"), (1, 0.6, 1), detail=24)


def mango(c, on):
    ball(0.28, (0, 0, 0.30), clay((0.80, 0.38, 0.03), 0.42, 0.06, second=(0.70, 0.14, 0.03), scale=1.6), (0.92, 0.85, 1.15), (0, 0.22, 0), 48)
    tube([(0.06, 0, 0.62), (0.10, 0, 0.72)], 0.018, wood())
    ball(0.10, (0.20, 0, 0.72), clay(COLOURS["green"], 0.5, 0.1), (1.3, 0.25, 0.55), (0, -0.4, 0), detail=24)


def cake(c, on):
    turned([(0, 0), (0.52, 0), (0.54, 0.03), (0.54, 0.36), (0.50, 0.42), (0, 0.42)], paint(c, "pink", 0.6))
    for k in range(10):
        a = math.pi * k / 5
        ball(0.075, (0.46 * math.cos(a), 0.46 * math.sin(a), 0.43), _m(PAPER), detail=20)
    rod(0.030, 0.34, (0, 0, 0.58), paint("blue"))
    if on:
        kit.flame((0, 0, 0.74), 0.55, 9)


def coin(c, on):
    rod(0.26, 0.05, (0, 0, 0.26), _m(BRASS, 1), (math.pi / 2, 0, 0))
    ring(0.215, 0.012, (0, -0.028, 0.26), _m(BRASS, 1), (math.pi / 2, 0, 0))


def money(c, on):
    for k in range(5):
        box((0.80, 0.36, 0.035), (0.01 * (k % 2), 0, 0.02 + 0.04 * k), clay((0.30, 0.42, 0.26), 0.85, 0.06), 0.008, (0, 0, 0.05 * (k % 3 - 1)))
    box((0.12, 0.38, 0.22), (0, 0, 0.11), _m(PAPER), 0.01)


def key(c, on):
    ring(0.15, 0.040, (0, 0, 0.72), _m(BRASS, 1), (math.pi / 2, 0, 0))
    rod(0.036, 0.52, (0, 0, 0.32), _m(BRASS, 1))
    for z in (0.10, 0.20):
        box((0.14, 0.05, 0.06), (0.08, 0, z), _m(BRASS, 1), 0.01)


def umbrella(c, on):
    turned([(0.95, 1.60), (0.86, 1.86), (0.55, 2.10), (0, 2.22)], paint(c, "red", 0.7), sides=10, thick=0.02)
    rod(0.022, 2.1, (0, 0, 1.20), _m(BLACK))
    tube([(0, 0, 0.18), (0, 0, 0.05), (0.08, 0, 0.0), (0.15, 0, 0.07)], 0.032, wood(1.4))


def bat(c, on):
    box((0.24, 0.09, 1.05), (0, 0, 0.53), clay((0.55, 0.34, 0.15), 0.6, 0.15, 3, stretch=(1, 1, 8)), 0.05)
    rod(0.045, 0.48, (0, 0, 1.26), paint(c, "red"))


def camera_(c, on):
    box((0.70, 0.30, 0.46), (0, 0, 0.23), _m(BLACK), 0.05)
    rod(0.17, 0.22, (0, -0.24, 0.23), _m(STEEL, 1), (math.pi / 2, 0, 0))
    ball(0.13, (0, -0.32, 0.23), clay((0.02, 0.03, 0.08), 0.02, 0), (1, 0.4, 1))


def carton(c, on):
    box((0.92, 0.80, 0.70), (0, 0, 0.35), clay((0.42, 0.26, 0.13), 0.9, 0.08), 0.015)
    box((0.14, 0.82, 0.72), (0, 0, 0.35), clay((0.62, 0.47, 0.28), 0.4, 0), 0.004)


def pot(c, on):  # a clay water pot
    turned([(0, 0), (0.18, 0), (0.42, 0.22), (0.44, 0.40), (0.28, 0.62), (0.17, 0.70), (0.22, 0.80), (0.19, 0.80), (0.14, 0.70), (0.2, 0.5), (0, 0.4)], kit.stone((0.38, 0.13, 0.055), 0.78, 0.16, 18, second=(0.48, 0.18, 0.08)))


def dog(c, on):
    fur, pale = paint(c, "gold", 0.9, 0.5), clay(COLOURS["cream"], 0.9, 0.4, 30)
    ball(0.40, (0, 0.24, 0.44), fur, (0.85, 1.15, 1.05))
    ball(0.40, (0, -0.16, 1.10), fur, (1.05, 0.92, 0.95))
    ball(0.17, (0, -0.52, 1.00), pale, (1.1, 0.8, 0.78))
    ball(0.055, (0, -0.655, 1.055), kit.ink(), (1.3, 0.8, 0.9), detail=24)
    for s in (-1, 1):
        ball(0.17, (s * 0.38, -0.08, 1.14), clay((0.16, 0.075, 0.03), 0.95, 0.5, 30), (0.45, 0.85, 1.55), (0, s * -0.30, 0))
        ball(0.12, (s * 0.20, -0.30, 0.16), fur, (1, 1.15, 1.6))
        ball(0.13, (s * 0.20, -0.40, 0.08), pale, (1, 1.4, 0.65))
        ball(0.18, (s * 0.32, 0.36, 0.18), fur, (0.9, 1.4, 1))
    tube([(0, 0.62, 0.42), (0.12, 0.88, 0.62), (0.24, 0.90, 0.92)], 0.075, fur, [1, 0.8, 0.55])


def cat(c, on):
    fur = paint(c, "grey", 0.9, 0.5)
    ball(0.34, (0, 0.18, 0.38), fur, (0.88, 1.05, 1.15))
    ball(0.36, (0, -0.10, 0.96), fur, (1.10, 0.92, 0.92))
    ball(0.030, (0, -0.435, 0.92), clay((0.60, 0.20, 0.20), 0.5, 0), (1.3, 0.7, 0.8), detail=20)
    for s in (-1, 1):
        turned([(0.15, 0), (0.08, 0.17), (0, 0.27)], fur, (s * 0.24, -0.08, 1.20), sides=24)
        ball(0.10, (s * 0.15, -0.30, 0.10), fur, (1, 1.4, 0.8))
        for k in (-1, 1):
            tube([(s * 0.12, -0.41, 0.88), (s * 0.42, -0.42, 0.88 + 0.05 * k)], 0.005, _m(PAPER))
    tube([(0, 0.46, 0.20), (0.36, 0.50, 0.14), (0.50, 0.18, 0.12)], 0.065, fur, [1, 0.9, 0.7])


def chair(c, on):
    timber = wood(1.5)
    box((0.86, 0.80, 0.10), (0, 0, 0.72), timber, 0.03)
    for x in (-0.36, 0.36):
        rod(0.045, 0.70, (x, -0.33, 0.35), timber)
        rod(0.045, 1.70, (x, 0.34, 0.85), timber)
    for z in (1.15, 1.52):
        box((0.78, 0.05, 0.16), (0, 0.34, z), timber, 0.02)


def table(c, on):
    timber = wood(1.3)
    box((2.30, 1.10, 0.12), (0, 0, 1.06), timber, 0.03)
    for x in (-1.0, 1.0):
        for y in (-0.42, 0.42):
            rod(0.065, 1.02, (x, y, 0.51), timber)


def tree(c, on):
    tube([(0, 0, 0), (0.06, 0, 1.2), (-0.04, 0, 2.3)], 0.22, wood(0.9), [1.2, 0.9, 0.7])
    leaf = clay(COLOURS["green"], 0.85, 0.5, 9)
    for x, y, z, r in ((0, 0, 3.2, 1.0), (-0.8, 0.1, 2.75, 0.72), (0.8, -0.1, 2.8, 0.74), (0.3, -0.3, 3.8, 0.7), (-0.4, 0.2, 3.85, 0.62)):
        ball(r, (x, y, z), leaf, detail=32)


# name: (builder, height, where the face goes: centre height, how far out, size)
THINGS = {
    "teddy": (teddy, 0.92, None), "candle": (candle, 1.35, (0.42, 0.30, 0.50)), "diya": (diya, 0.40, None), "phone": (phone, 1.02, (0.56, 0.038, 0.52)), "cup": (cup, 0.45, (0.27, 0.225, 0.40)),
    "glass": (glass, 0.37, None), "plate": (plate, 0.18, None), "tiffin": (tiffin, 1.0, (0.45, 0.27, 0.46)), "book": (book, 0.84, (0.44, 0.072, 0.55)), "letter": (letter, 0.54, None), "gift": (gift, 0.92, (0.34, 0.41, 0.60)),
    "ball": (ball_, 0.52, None), "balloon": (balloon, 2.75, (2.36, 0.40, 0.66)), "kite": (kite, 1.15, (0.66, 0.018, 0.60)), "lamp": (lamp, 1.18, None), "clock": (clock, 1.13, (0.56, 0.14, 0.62)), "wall_clock": (wall_clock, 0.92, (0.48, 0.07, 0.70)),
    "laptop": (laptop, 0.78, (0.42, -0.34, 0.60)), "bag": (bag, 1.10, (0.68, 0.225, 0.62)), "fridge": (fridge, 3.10, (2.68, 0.56, 1.02)), "oven": (oven, 0.82, (0.44, 0.42, 0.72)), "washer": (washer, 1.60, (0.92, 0.62, 0.90)), "tv": (tv, 1.47, (0.88, 0.08, 1.15)),
    "robot": (robot, 2.58, (1.88, 0.40, 0.86)), "bulb": (bulb, 0.90, (0.66, 0.25, 0.48)), "plant": (plant, 1.25, (0.24, 0.33, 0.52)), "flower": (flower, 1.05, None), "mango": (mango, 0.78, (0.34, 0.235, 0.50)), "cake": (cake, 0.95, (0.22, 0.54, 0.60)),
    "coin": (coin, 0.52, (0.29, 0.03, 0.46)), "money": (money, 0.22, None), "key": (key, 0.92, None), "umbrella": (umbrella, 2.22, None), "bat": (bat, 1.50, None), "camera": (camera_, 0.46, None), "box": (carton, 0.70, (0.38, 0.41, 0.70)), "pot": (pot, 0.80, (0.40, 0.44, 0.70)),
    "dog": (dog, 1.50, (1.17, None, 0.80)), "cat": (cat, 1.45, (0.99, None, 0.78)), "chair": (chair, 1.70, None), "table": (table, 1.12, None), "tree": (tree, 4.5, None),
}
ROUND = {"candle": 0.30, "cup": 0.225, "tiffin": 0.27, "plant": 0.33, "cake": 0.54, "pot": 0.44, "mango": 0.26, "balloon": 0.42, "bulb": 0.26}  # round bodies: their radius at the face
PLAY_SIZE = {"phone": 1.7, "clock": 1.6, "cup": 2.6, "mango": 1.9, "bulb": 1.7, "candle": 1.25, "laptop": 1.5, "book": 1.6, "coin": 2.6, "tiffin": 1.5, "camera": 2.0, "bag": 1.3, "pot": 1.4, "gift": 1.3, "box": 1.3}  # small things are larger when they play a part
FIT = set()   # their face follows the real surface, whatever its shape
LIT = {"robot", "phone", "tv", "laptop"}  # as a character: switched on unless the form says otherwise
BURNING = {"candle", "diya"}              # as an object: the same
FLOOR = {"chair", "table", "tree", "washer", "dog", "tv"}  # never put on a table
HAND = {"teddy": 0.95, "umbrella": 1.0, "balloon": 0.9, "book": 0.85, "letter": 0.95, "laptop": 0.7, "gift": 0.72, "box": 0.72, "cake": 0.72, "phone": 0.62, "candle": 0.52, "bag": 0.7, "pot": 0.72, "kite": 0.9, "clock": 0.68, "cat": 0.62, "dog": 0.62, "plant": 0.7}

# Reusable asset metadata: local dimensions (w, d, h), origin, and interaction anchors.
ASSET_META = {
    "cup": {"dims": (0.60, 0.48, 0.45), "origin": (0, 0, 0), "anchors": {"grip": (0.29, 0, 0.23), "hold": (0, 0, 0.22), "top": (0, 0, 0.45), "base": (0, 0, 0)}},
    "glass": {"dims": (0.32, 0.32, 0.37), "origin": (0, 0, 0), "anchors": {"hold": (0, 0, 0.18), "top": (0, 0, 0.37), "base": (0, 0, 0)}},
    "plate": {"dims": (0.88, 0.88, 0.18), "origin": (0, 0, 0), "anchors": {"hold": (0, 0, 0.08), "top": (0, 0, 0.05), "base": (0, 0, 0)}},
    "book": {"dims": (0.62, 0.13, 0.84), "origin": (0, 0, 0), "anchors": {"hold": (0, 0, 0.42), "lid": (-0.31, -0.065, 0.42), "top": (0, 0, 0.84), "base": (0, 0, 0)}},
    "letter": {"dims": (0.82, 0.04, 0.54), "origin": (0, 0, 0), "anchors": {"hold": (0, 0, 0.27), "base": (0, 0, 0)}},
    "gift": {"dims": (0.78, 0.78, 0.92), "origin": (0, 0, 0), "anchors": {"hold": (0, 0, 0.35), "lid": (0, 0, 0.63), "top": (0, 0, 0.92), "base": (0, 0, 0)}},
    "box": {"dims": (0.92, 0.80, 0.70), "origin": (0, 0, 0), "anchors": {"hold": (0, 0, 0.35), "lid": (0, 0, 0.70), "top": (0, 0, 0.70), "base": (0, 0, 0)}},
    "laptop": {"dims": (1.10, 0.90, 0.78), "origin": (0, 0, 0), "anchors": {"hold": (0, 0, 0.05), "lid": (0, 0.37, 0.05), "top": (0, 0, 0.06), "base": (0, 0, 0)}},
    "fridge": {"dims": (1.38, 1.18, 3.10), "origin": (0, 0, 0), "anchors": {"door": (-0.68, -0.55, 1.55), "base": (0, 0, 0)}},
    "oven": {"dims": (1.30, 0.84, 0.82), "origin": (0, 0, 0), "anchors": {"door": (-0.58, -0.40, 0.41), "top": (0, 0, 0.82), "base": (0, 0, 0)}},
    "chair": {"dims": (0.86, 0.80, 1.70), "origin": (0, 0, 0), "anchors": {"seat": (0, 0, 0.77), "back": (0, 0.34, 1.15), "base": (0, 0, 0)}},
    "table": {"dims": (2.30, 1.10, 1.12), "origin": (0, 0, 0), "anchors": {"surface": (0, 0, 1.12), "top": (0, 0, 1.12), "base": (0, 0, 0)}},
    "bag": {"dims": (0.80, 0.42, 1.10), "origin": (0, 0, 0), "anchors": {"grip": (0, 0, 1.05), "hold": (0, 0, 0.50), "base": (0, 0, 0)}},
    "phone": {"dims": (0.52, 0.08, 1.02), "origin": (0, 0, 0), "anchors": {"hold": (0, 0, 0.51), "base": (0, 0, 0)}},
    "pot": {"dims": (0.88, 0.88, 0.80), "origin": (0, 0, 0), "anchors": {"hold": (0, 0, 0.40), "top": (0, 0, 0.80), "base": (0, 0, 0)}},
    "tiffin": {"dims": (0.62, 0.54, 1.00), "origin": (0, 0, 0), "anchors": {"grip": (0, 0, 1.00), "hold": (0, 0, 0.50), "base": (0, 0, 0)}},
    "coin": {"dims": (0.52, 0.06, 0.52), "origin": (0, 0, 0), "anchors": {"hold": (0, 0, 0.26), "base": (0, 0, 0)}},
    "key": {"dims": (0.30, 0.08, 0.92), "origin": (0, 0, 0), "anchors": {"grip": (0, 0, 0.72), "hold": (0, 0, 0.46), "base": (0, 0, 0)}},
}


def asset_meta(name):
    """Return reusable metadata dict for a prop name (dimensions, origin, anchors, interaction flags)."""
    entry = THINGS.get(name)
    h = entry[1] if entry else 0.6
    base = ASSET_META.get(name) or {"dims": (0.5, 0.5, h), "origin": (0, 0, 0), "anchors": {"hold": (0, 0, h * 0.5), "top": (0, 0, h), "base": (0, 0, 0)}}
    return {
        "name": name,
        "dimensions": base["dims"],
        "origin": base["origin"],
        "anchors": dict(base["anchors"]),
        "holdable": name in HAND or (entry is not None and h <= 1.2 and name not in FLOOR),
        "openable": name in OPENABLE,
        "sittable": name == "chair",
        "floor_only": name in FLOOR,
        "has_face": bool(entry and entry[2] is not None),
    }


class Thing:
    """One object in the picture, with a face if it plays a part."""

    def __init__(self, name, colour="", on=False, face=None, tall=None, state=None):
        build, self.height, spot = THINGS[name]
        self.name, self.face, before = name, None, set(bpy.data.objects)
        self.meta = asset_meta(name)
        self.anchors = dict(self.meta["anchors"])
        self.state = state if state in ("open", "closed") else ("open" if name == "laptop" else "closed")
        self._art = []
        if name == "candle" and tall:
            build(colour, on, tall)
            self.height = tall + 0.35
            spot = (tall * 0.46, 0.30, min(0.50, tall * 0.62))
        else:
            build(colour + (" face" if face and name == "clock" else ""), on)
        created = set(bpy.data.objects) - before
        if name in OPENABLE:
            self._prepare_open_close(created)
        if (face or name in ("dog", "cat")) and spot:
            z, out, size = spot
            inside = set(bpy.data.objects)
            bend = ROUND.get(name)
            if out is None:
                r = 0.40 if name == "dog" else 0.365
                surface = lambda x, h, r=r: -math.sqrt(max(r * r - x * x * 0.9 - h * h, 0.004)) * 0.94 - (0.13 if name == "dog" else 0.07)
                if name == "dog":  # the mouth lies on the snout
                    plain = surface
                    surface = lambda x, h, plain=plain: min(plain(x, h), -0.52 - 0.136 * math.sqrt(max(1 - (x / 0.187) ** 2 - ((h + 0.17) / 0.133) ** 2, 0.0)) if abs(x) < 0.187 and abs(h + 0.17) < 0.133 else 0)
            elif name in FIT:
                from .model import Surface
                front, seen = Surface(inside - before), {}

                def surface(x, h, z=z, o=out, size=size):
                    key = (round(x, 4), round(h, 4))
                    if key not in seen:  # the nearest of a few places around it, so that nothing sinks into a dent
                        near = [front.at(x + dx * size, z + h + dz * size) for dx, dz in ((0, 0), (0.05, 0), (-0.05, 0), (0, 0.05), (0, -0.05))]
                        near = [y for y in near if y is not None and y < -o + 0.45 * size]
                        seen[key] = min(near) if near else -o
                    return seen[key]
            elif bend:
                surface = lambda x, h, r=bend, o=out: -math.sqrt(max(r * r - x * x, 0.002)) - (o - r)
            else:
                surface = lambda x, h, o=out: -o
            bright = clay((0.75, 0.85, 1.0), 0.4, 0) if name == "robot" else None
            self.face = Face(surface, size, cheeks=None if name in ("robot", "dog", "cat", "phone", "tv", "laptop") else (0.62, 0.20, 0.13), scale=0, lips=(0.17, 0.045, 0.03) if name != "robot" else (0.35, 0.6, 1.0), brows=bright)
            if name in ("robot", "phone", "tv", "laptop"):  # a face on a dark screen shines
                shine = glow((0.45, 0.80, 1.0), 3.2) if name == "robot" else kit.ink()
                mouth = [self.face.line] + ([self.face.hole, self.face.tongue] if name == "robot" else [])  # a drawn mouth opens in light, too
                for part in self.face.eyes + self.face.arcs + self.face.lids + self.face.brows + mouth:
                    part.data.materials.clear()
                    part.data.materials.append(shine)
            holder = kit.gather(set(bpy.data.objects) - inside, (0, 0, z), name="face")
            self.face_z = z
            self.face_size = size
            holder["face"] = 1
        self.handle = kit.gather(set(bpy.data.objects) - before, name=name)
        if state in ("open", "closed"):
            self.set_state(state)
        self.mood = face or "calm"
        if self.face:
            self.face.set(self.mood)

    def _prepare_open_close(self, created):
        """Record simple articulated parts for open/close state transforms."""
        parts = [p for p in created if p.type == "MESH"]
        if not parts:
            return
        if self.name == "gift":
            # Lid and bow sit above z=0.58.
            self._art = [(p, tuple(p.location), tuple(p.rotation_euler)) for p in parts if p.location.z >= 0.58]
        elif self.name == "laptop":
            # Lid + screen sit at z >= 0.30.
            self._art = [(p, tuple(p.location), tuple(p.rotation_euler)) for p in parts if p.location.z >= 0.30]
        elif self.name in ("box", "book", "fridge", "oven"):
            # Simple flap/door proxy parts created as thin sheets at the front/top.
            if self.name == "box":
                flap = box((0.92, 0.40, 0.03), (0, -0.20, 0.71), clay((0.46, 0.29, 0.15), 0.88, 0.08), 0.01)
                self._art = [(flap, tuple(flap.location), tuple(flap.rotation_euler))]
            elif self.name == "fridge":
                door = box((1.34, 0.04, 2.04), (0, -0.56, 1.04), clay((0.72, 0.62, 0.46), 0.32, 0.03), 0.03)
                door.hide_render = True
                self._art = [(door, tuple(door.location), tuple(door.rotation_euler))]
            elif self.name == "oven":
                door = box((0.84, 0.03, 0.60), (-0.16, -0.41, 0.41), clay((0.18, 0.18, 0.20), 0.35, 0.02), 0.02)
                door.hide_render = True
                self._art = [(door, tuple(door.location), tuple(door.rotation_euler))]
            elif self.name == "book":
                # Open state splits a cream page leaf slightly forward.
                leaf = box((0.58, 0.02, 0.80), (0, -0.08, 0.42), _m(PAPER), 0.006)
                leaf.hide_render = True
                self._art = [(leaf, tuple(leaf.location), tuple(leaf.rotation_euler))]

    def set_state(self, state, amount=None):
        """Set open/closed transform on articulated props. `amount` in [0, 1] overrides binary state."""
        if self.name not in OPENABLE or not self._art:
            return
        if amount is None:
            amount = 1.0 if state == "open" else 0.0
            self.state = "open" if state == "open" else "closed"
        t = min(max(float(amount), 0.0), 1.0)
        for obj, loc, rot in self._art:
            if self.name == "gift":
                obj.location = (loc[0], loc[1] + 0.12 * t, loc[2] + 0.28 * t)
                obj.rotation_euler = (rot[0] - 0.35 * t, rot[1], rot[2])
            elif self.name == "box":
                obj.location = (loc[0], loc[1] - 0.18 * t, loc[2] + 0.22 * t)
                obj.rotation_euler = (rot[0] + 1.05 * t, rot[1], rot[2])
            elif self.name == "laptop":
                # amount=1 => upright open screen (default), amount=0 => closed flat onto keyboard
                obj.location = (loc[0], loc[1] - 0.34 * (1.0 - t), loc[2] - 0.32 * (1.0 - t))
                obj.rotation_euler = (rot[0] + 1.35 * (1.0 - t), rot[1], rot[2])
            elif self.name == "fridge":
                obj.hide_render = t < 0.05
                obj.location = (loc[0] - 0.48 * t, loc[1] - 0.46 * t, loc[2])
                obj.rotation_euler = (rot[0], rot[1], rot[2] - 1.15 * t)
            elif self.name == "oven":
                obj.hide_render = t < 0.05
                obj.location = (loc[0], loc[1] - 0.28 * t, loc[2] - 0.24 * t)
                obj.rotation_euler = (rot[0] + 1.10 * t, rot[1], rot[2])
            elif self.name == "book":
                obj.hide_render = t < 0.05
                obj.location = (loc[0] - 0.24 * t, loc[1] - 0.14 * t, loc[2])
                obj.rotation_euler = (rot[0], rot[1], rot[2] + 0.65 * t)
