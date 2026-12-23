"""A temple courtyard with a stone tower, a hanging bell and rows of lamps.

Learn here: a place outside begins with `sky` and a large ground. Repeat one shape with a loop to get detail cheaply,
and light the lamps only in the evening and at night."""
from blender import kit
from blender.kit import ball, box, clay, glow, rod, sheet, tube, turned
from blender.places import sky

KIND = "place"
ABOUT = "temple courtyard: stone tower, big bell, oil lamps"
INSIDE = False


def build(time, weather):
    sky(time, weather=weather)
    stone, pale, brass = clay((0.42, 0.29, 0.18), 0.95, 0.35, 7), clay((0.58, 0.44, 0.29), 0.95, 0.25, 7), clay((0.80, 0.50, 0.16), 0.25, 0.08, metal=1)
    sheet(80, 60, (0, 12, 0), clay((0.34, 0.25, 0.18), 0.9, 0.3, 5))
    for k in range(7):                                                   # the tower, each floor a little smaller
        wide = 6.4 - 0.78 * k
        box((wide, 3.0 - 0.3 * k, 0.86), (0, 9.0, 3.9 + 0.86 * k), stone if k % 2 else pale, 0.06)
        for n in range(5 - k // 2):
            ball(0.24, ((n - (4 - k // 2) / 2) * wide / (5.6 - k // 2), 7.45 + 0.15 * k, 3.98 + 0.86 * k), pale if k % 2 else stone, (1, 0.6, 1.25), detail=20)
    turned([(0.62, 0), (0.70, 0.2), (0.34, 0.6), (0.14, 0.8), (0.16, 1.0), (0, 1.35)], brass, (0, 9.0, 9.5), sides=32)
    box((7.4, 3.2, 3.5), (0, 9.0, 1.75), pale, 0.08)
    box((2.0, 0.4, 2.7), (0, 7.45, 1.35), clay((0.03, 0.018, 0.012), 0.9, 0), 0.05)
    for s in (-1, 1):
        rod(0.27, 4.3, (s * 2.75, 3.4, 2.15), pale)
        box((0.86, 0.86, 0.30), (s * 2.75, 3.4, 4.35), stone, 0.05)
        box((0.86, 0.86, 0.30), (s * 2.75, 3.4, 0.15), stone, 0.05)
    box((6.8, 0.6, 0.38), (0, 3.4, 4.65), stone, 0.05)
    tube([(1.55, 3.3, 4.5), (1.55, 3.3, 3.85)], 0.035, brass)
    turned([(0.36, 0), (0.31, 0.12), (0.25, 0.42), (0.13, 0.60), (0, 0.62)], brass, (1.55, 3.3, 3.25), sides=40)
    dark = time in ("evening", "night")
    for n in range(9):
        x = -2.4 + 0.6 * n
        turned([(0, 0), (0.07, 0), (0.13, 0.06), (0.12, 0.08), (0, 0.05)], clay((0.36, 0.12, 0.05), 0.8, 0.15), (x, 2.7, 0.0), sides=24)
        if dark:
            ball(0.045, (x, 2.7, 0.13), glow((1.0, 0.55, 0.18), 14), (0.7, 0.7, 1.5), detail=16)
    if dark:
        for x in (-1.6, 0, 1.6):
            kit.point_light((x, 2.3, 0.5), 45, (1, 0.55, 0.24), 0.15)
