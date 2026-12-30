"""A calm hospital room with a bed, a curtain and a monitor."""
from blender.kit import ball, box, clay, glow, rod, tube
from blender.places import room, window

KIND = "place"
ABOUT = "hospital room: bed, curtain, monitor with a heartbeat, window"
INSIDE = True


def build(time, weather):
    white, steel = clay((0.76, 0.76, 0.72), 0.7, 0.06), clay((0.55, 0.56, 0.58), 0.25, 0.05, metal=1)
    room((0.42, 0.56, 0.56), clay((0.50, 0.52, 0.50), 0.35, 0.03, 6))
    window(time, 1.35, 3.6, weather=weather)
    box((3.0, 1.5, 0.30), (-1.45, 2.45, 0.92), white, 0.12)
    ball(0.42, (-2.40, 2.40, 1.18), clay((0.78, 0.78, 0.74), 0.95, 0.1), (0.8, 1.3, 0.45))
    box((1.9, 1.52, 0.16), (-0.95, 2.44, 1.06), clay((0.10, 0.34, 0.42), 0.95, 0.25, 24), 0.08)
    for x in (-2.85, -0.05):
        box((0.08, 1.5, 0.95), (x, 2.45, 0.95), steel, 0.03)
        for y in (1.85, 3.05):
            rod(0.05, 0.8, (x, y, 0.40), steel)
    cloth = clay((0.10, 0.40, 0.44), 0.95, 0.2, 8)
    for k in range(9):
        tube([(-3.9 + 0.17 * k, 3.05 + 0.05 * (k % 2), 0.35), (-3.9 + 0.17 * k, 3.05 + 0.05 * (k % 2), 4.3)], 0.105, cloth)
    rod(0.03, 4.0, (-2.6, 3.05, 4.36), steel, (0, 1.5708, 0))
    rod(0.04, 2.3, (0.45, 2.9, 1.15), steel)
    box((0.85, 0.24, 0.66), (0.45, 2.85, 2.55), clay((0.16, 0.17, 0.19), 0.5, 0.03), 0.06)
    box((0.70, 0.02, 0.50), (0.45, 2.72, 2.55), clay((0.01, 0.03, 0.03), 0.2, 0), 0.02)
    tube([(0.14, 2.70, 2.52), (0.32, 2.70, 2.52), (0.38, 2.70, 2.68), (0.45, 2.70, 2.38), (0.51, 2.70, 2.52), (0.76, 2.70, 2.52)], 0.012, glow((0.2, 1.0, 0.45), 5))
