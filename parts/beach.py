"""A beach with palms, a boat and the sea.

Learn here: soft hills and water are flat balls and sheets. Things far away need no detail."""
import math

from blender import kit
from blender.kit import ball, box, clay, sheet, tube
from blender.places import sky

KIND = "place"
ABOUT = "beach: sea, palms, a small boat"
INSIDE = False


def palm(x, y, size, lean):
    def build():
        tube([(0, 0, 0), (lean * 0.35, 0, 1.6), (lean, 0, 3.5)], 0.17, clay((0.22, 0.13, 0.07), 0.9, 0.5, 8), [1.3, 0.9, 0.7])
        leaf = clay((0.06, 0.26, 0.08), 0.75, 0.2)
        for k in range(8):
            a = math.pi * k / 4 + 0.2
            tube([(lean, 0, 3.5), (lean + 0.75 * math.cos(a), 0.75 * math.sin(a), 3.85), (lean + 1.55 * math.cos(a), 1.55 * math.sin(a), 3.15)], 0.16, leaf, [0.5, 1.0, 0.15])
        for k in range(3):
            ball(0.16, (lean + 0.18 * math.cos(2.1 * k), -0.12 + 0.18 * math.sin(2.1 * k), 3.30), clay((0.20, 0.10, 0.04), 0.8, 0.3), detail=20)
    kit.group(build, (x, y, 0), size=size)


def build(time, weather):
    sky(time, weather=weather)
    sheet(80, 24, (0, -1.0, 0), clay((0.66, 0.46, 0.26), 0.95, 0.5, 9))
    for x, y, r in ((-4.6, 6.0, 2.6), (4.9, 6.6, 3.0)):
        ball(r, (x, y, -r * 0.55), clay((0.66, 0.46, 0.26), 0.95, 0.5, 9), (1.5, 0.8, 0.8), detail=40)
    sheet(90, 24, (0, 21.5, 0.03), clay((0.03, 0.20, 0.27), 0.12, 0.35, 1.2))
    for n in range(3):                                                    # foam where the waves end
        tube([(-14, 9.7 + 1.5 * n, 0.05), (-5, 9.4 + 1.5 * n, 0.05), (3, 9.9 + 1.5 * n, 0.05), (14, 9.5 + 1.5 * n, 0.05)], 0.09, clay((0.80, 0.84, 0.84), 0.9, 0.4))
    palm(-2.9, 4.2, 1.25, 0.7)
    palm(3.5, 5.2, 1.45, -0.8)
    hull = clay((0.55, 0.06, 0.05), 0.5, 0.1)
    ball(1.0, (2.0, 12.5, 0.15), hull, (1.7, 0.7, 0.42), detail=40)
    tube([(2.0, 12.5, 0.4), (2.0, 12.5, 3.0)], 0.05, clay((0.22, 0.13, 0.07), 0.9, 0.2))
    box((1.3, 0.04, 1.5), (2.7, 12.5, 2.0), clay((0.74, 0.68, 0.58), 0.9, 0.1), 0.01)
