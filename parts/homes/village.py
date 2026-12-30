"""A lane in a village: mud houses, a well, palms and fields."""
import math

from blender import kit
from blender.kit import box, clay, glow, ring, rod, sheet, tube, turned
from blender.places import sky

KIND = "place"
ABOUT = "village lane: painted huts, a well, palms, green fields"
INSIDE = False


def build(time, weather):
    sky(time, weather=weather)
    sheet(90, 70, (0, 12, 0), clay((0.40, 0.25, 0.14), 0.45 if weather == "rain" else 0.98, 0.4, 7))
    sheet(90, 24, (0, 24, 0.03), clay((0.14, 0.34, 0.06), 0.95, 0.8, 30))
    straw, lit = clay((0.44, 0.29, 0.11), 1.0, 0.9, 40), time in ("evening", "night")
    for x, y, c, s in ((-2.7, 5.4, (0.62, 0.30, 0.16), 1.0), (3.2, 7.2, (0.30, 0.44, 0.52), 1.05)):
        def hut(c=c):
            turned([(0, 0), (1.55, 0), (1.55, 1.9), (0, 1.92)], clay(c, 0.97, 0.25, 6), steps=0)
            turned([(1.57, 0.02), (1.57, 0.28)], clay((0.74, 0.72, 0.66), 0.97, 0.1), steps=0)
            turned([(2.15, 1.70), (2.10, 1.86), (1.10, 2.75), (0.10, 3.45), (0, 3.48)], straw)
            box((0.82, 0.3, 1.45), (0.1, -1.48, 0.72), kit.wood(0.7), 0.04)
            box((0.42, 0.2, 0.42), (-0.85, -1.27, 1.12), glow((1, 0.6, 0.22), 3) if lit else clay((0.05, 0.05, 0.06), 0.8, 0), 0.03, (0, 0, -0.58))
        kit.group(hut, (x, y, 0), size=s)
    stone = clay((0.42, 0.40, 0.37), 0.95, 0.35, 5)
    ring(0.66, 0.20, (1.35, 3.2, 0.40), stone).scale = (1, 1, 2.2)
    for sx in (-1, 1):
        rod(0.06, 2.0, (1.35 + sx * 0.82, 3.2, 1.0), kit.wood(0.8))
    rod(0.07, 1.9, (1.35, 3.2, 1.95), kit.wood(0.8), (0, math.pi / 2, 0))
    leaf = clay((0.06, 0.26, 0.07), 0.8, 0.2)
    for x, y, h in ((-5.6, 9, 6.0), (0.5, 12, 7.0), (6.8, 11, 6.4)):
        tube([(x, y, 0), (x + 0.3, y, h / 2), (x + 0.1, y, h)], 0.17, kit.wood(0.9), [1.3, 1, 0.8])
        for k in range(9):
            a = math.pi * 2 * k / 9
            tube([(x + 0.1, y, h), (x + 0.1 + 0.95 * math.cos(a), y + 0.95 * math.sin(a), h + 0.35), (x + 0.1 + 1.8 * math.cos(a), y + 1.8 * math.sin(a), h - 0.55)], 0.19, leaf, [0.5, 1, 0.15])
