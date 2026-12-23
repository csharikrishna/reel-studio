"""A bright room at a doctor's.

Learn here: a room is `room`, `window` and furniture along the back wall (y 2.2 to 3.4). Keep x -2.5 to 2.5 free
at y 0: the characters stand there."""
from blender.kit import ball, box, clay, rod, tube
from blender.places import frame, room, window

KIND = "place"
ABOUT = "doctor's room: bed, eye chart, medicine shelf, window"
INSIDE = True


def build(time, weather):
    white, steel = clay((0.74, 0.74, 0.70), 0.6, 0.05), clay((0.55, 0.56, 0.58), 0.25, 0.05, metal=1)
    room((0.34, 0.50, 0.50), clay((0.52, 0.52, 0.48), 0.5, 0.04, 6))
    window(time, -1.7, 3.6, weather=weather)
    box((3.0, 1.0, 0.22), (1.9, 2.5, 1.02), clay((0.10, 0.34, 0.36), 0.8, 0.12), 0.09)     # the examination bed
    box((0.70, 0.90, 0.20), (3.0, 2.5, 1.22), white, 0.09)
    for x in (0.55, 3.25):
        for y in (2.1, 2.9):
            rod(0.045, 0.92, (x, y, 0.46), steel)
    box((1.05, 0.05, 1.45), (0.55, 3.42, 3.55), white, 0.02)                               # the eye chart: smaller and smaller
    for line in range(5):
        for n in range(line + 1):
            box(((0.26 - 0.045 * line), 0.02, 0.17 - 0.026 * line), (0.55 + (n - line / 2) * (0.33 - 0.045 * line), 3.38, 4.05 - 0.25 * line), clay((0.02, 0.02, 0.03), 0.8, 0), 0.004)
    box((1.9, 0.42, 0.07), (2.5, 3.2, 2.75), white, 0.02)
    for n, c in enumerate(((0.55, 0.05, 0.05), (0.75, 0.42, 0.05), (0.05, 0.24, 0.45), (0.06, 0.30, 0.14), (0.60, 0.20, 0.30))):
        rod(0.12, 0.34, (1.8 + 0.34 * n, 3.15, 2.96), clay(c, 0.25, 0.03))
        rod(0.095, 0.09, (1.8 + 0.34 * n, 3.15, 3.17), white)
    tube([(-3.1, 2.9, 0.05), (-3.1, 2.9, 3.6), (-2.85, 2.9, 3.7)], 0.030, steel)           # a drip stand
    ball(0.17, (-2.85, 2.9, 3.45), clay((0.70, 0.85, 0.92), 0.05, 0, clear=0.6), (0.8, 0.5, 1.5), detail=28)
    frame(3.0, 4.35, "green", 0.8, 0.8)
