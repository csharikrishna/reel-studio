"""A house that is being built: pillars, bars, bricks, a crane far away."""
from blender.kit import box, clay, rod, sheet, tube, turned
from blender.places import sky

KIND = "place"
ABOUT = "a building site: concrete pillars with steel bars, bricks, crane"
INSIDE = False


def build(time, weather):
    sky(time, weather=weather)
    sheet(80, 60, (0, 10, 0), clay((0.30, 0.20, 0.13), 0.4 if weather == "rain" else 0.97, 0.45, 7))
    grey, steel, clay_red = clay((0.36, 0.35, 0.33), 0.92, 0.20, 6), clay((0.20, 0.12, 0.08), 0.5, 0.1, metal=0.6), clay((0.42, 0.13, 0.07), 0.95, 0.2)
    box((9, 3.4, 0.24), (0, 5.2, 3.05), grey, 0.04)
    for x in (-3.9, -1.35, 1.35, 3.9):
        for y in (3.7, 6.4):
            box((0.42, 0.42, 3.0), (x, y, 1.5), grey, 0.03)
            for dx in (-0.12, 0.12):
                for dy in (-0.12, 0.12):
                    rod(0.022, 1.0, (x + dx, y + dy, 3.6), steel)
    for row in range(6):                                           # a wall that is not finished
        for k in range(7 - row):
            box((0.42, 0.24, 0.19), (-0.98 + 0.45 * k - 0.22 * (row % 2) + 0.2 * (row // 2), 5.6, 0.10 + 0.21 * row), clay_red, 0.02)
    for row in range(4):
        for k in range(4):
            box((0.40, 0.55, 0.19), (-2.05 + 0.43 * k, 2.35 + 0.1 * (row % 2), 0.10 + 0.20 * row), clay_red, 0.02)
    turned([(0, 0), (1.05, 0), (0.55, 0.45), (0.10, 0.78), (0, 0.80)], clay((0.50, 0.40, 0.26), 1.0, 0.35, 12), (1.75, 2.5, 0))
    crane = clay((0.72, 0.36, 0.04), 0.6, 0.05)
    box((0.42, 0.42, 14), (5.2, 19, 7), crane, 0.02)
    box((13, 0.34, 0.34), (1.6, 19, 13.4), crane, 0.02)
    tube([(-3.0, 19, 13.2), (-3.0, 19, 9.6)], 0.05, clay((0.03, 0.03, 0.03), 0.6, 0))
    box((1.0, 0.5, 0.6), (-3.0, 19, 9.3), grey, 0.05)
