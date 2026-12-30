"""A yard with stacks of steel bars under a roof of metal sheets."""
from blender.kit import box, clay, rod, sheet
from blender.places import sky

KIND = "place"
ABOUT = "steel dealer's yard: racks full of steel bars, a tin roof"
INSIDE = False


def build(time, weather):
    sky(time, weather=weather)
    sheet(80, 60, (0, 10, 0), clay((0.27, 0.25, 0.23), 0.35 if weather == "rain" else 0.95, 0.22, 6))
    steel, post, roof = clay((0.26, 0.28, 0.32), 0.35, 0.08, metal=0.8), clay((0.06, 0.20, 0.36), 0.5, 0.06), clay((0.42, 0.44, 0.46), 0.45, 0.05, metal=0.5)
    box((9, 0.2, 4.6), (0, 6.6, 2.3), clay((0.42, 0.36, 0.28), 0.95, 0.15, 5), 0.03)
    for k in range(30):
        rod(0.12, 5.2, (-4.35 + 0.30 * k, 4.6, 4.75), roof, (1.40, 0, 0))
    for x in (-3.3, -1.1, 1.1, 3.3):
        box((0.16, 0.16, 4.5), (x, 3.0, 2.25), post, 0.02)
    for z in (0.95, 2.05, 3.15):
        box((6.9, 0.14, 0.14), (0, 3.0, z), post, 0.02)
        for k in range(24):
            for row in range(2 + (k * 7 + int(z)) % 2):            # the ends of the bars look at us
                rod(0.115, 2.6, (-3.05 + 0.265 * k, 4.2, z + 0.20 + 0.215 * row), steel, (1.5708, 0, 0))
    for row in range(3):
        for k in range(8 - row):
            rod(0.105, 5.4, (0, 2.0 + 0.21 * k + 0.10 * row, 0.11 + 0.18 * row), steel, (0, 1.5708, 0))
