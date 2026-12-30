"""A school yard with a slide, a swing and the school behind."""
import math

from blender import kit, things
from blender.kit import box, clay, rod, sheet, tube
from blender.places import sky

KIND = "place"
ABOUT = "school playground: slide, swing, school building, trees"
INSIDE = False


def build(time, weather):
    sky(time, weather=weather)
    sheet(90, 70, (0, 12, 0), clay((0.42, 0.24, 0.12), 0.97, 0.35, 8))
    wall, roof = clay((0.62, 0.48, 0.26), 0.95, 0.12, 5), clay((0.42, 0.10, 0.06), 0.9, 0.15)
    box((13, 3, 4.4), (0, 13, 2.2), wall, 0.05)
    box((13.6, 3.6, 0.3), (0, 13, 4.5), roof, 0.05)
    for k in range(8):
        box((0.85, 0.1, 1.2), (-5.4 + 1.55 * k, 11.47, 2.5), clay((0.07, 0.16, 0.24), 0.15, 0), 0.03)
    red, blue, steel = clay((0.58, 0.05, 0.04), 0.4, 0.05), clay((0.05, 0.18, 0.48), 0.4, 0.05), clay((0.70, 0.42, 0.05), 0.4, 0.05)
    tube([(1.0, 3.0, 0.16), (1.35, 3.1, 0.30), (2.15, 3.3, 1.75), (2.6, 3.3, 1.95)], 0.24, red, [1, 1, 1, 0.9])     # the slide
    for x in (2.55, 3.05):
        rod(0.055, 2.9, (x, 3.3, 1.45), blue)
    for z in (0.45, 0.85, 1.25, 1.65):
        rod(0.04, 0.5, (2.8, 3.3, z), blue, (0, math.pi / 2, 0))
    for x in (-3.0, -0.85):                                                                                          # the swing
        for s in (-1, 1):
            tube([(x, 3.6 + 0.7 * s, 0), (x, 3.6, 3.1)], 0.065, steel)
    rod(0.07, 2.4, (-1.92, 3.6, 3.1), steel, (0, math.pi / 2, 0))
    for x in (-2.25, -1.60):
        tube([(x, 3.6, 3.1), (x, 3.45, 0.85)], 0.018, kit.ink())
    box((0.85, 0.34, 0.08), (-1.92, 3.45, 0.82), red, 0.03)
    for x, y, s in ((-5.2, 8.0, 1.5), (5.4, 8.5, 1.6)):
        kit.group(lambda: things.tree("", False), (x, y, 0), size=s)
