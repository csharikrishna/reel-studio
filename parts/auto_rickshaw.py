"""An auto rickshaw, seen from the front.

Learn here: a large object is only a list of simple ones. Build the big shapes first, then what makes it typical:
the yellow roof, the round front, one wheel in the middle."""
import math

from blender import kit
from blender.kit import ball, box, clay, glow, ring, rod, tube
from blender.things import paint

KIND = "thing"
ABOUT = "an auto rickshaw with a yellow roof; on: its headlight shines"
HEIGHT = 2.97
FACE = {"at": 1.00, "out": 1.35, "size": 0.80, "round": 0.92}    # on the round front, under the glass
ALIVE = True
FLOOR = True                                                     # never put on a table


def build(colour, on):
    coat, roof, black = paint(colour, "green", 0.32, 0.04), clay((0.80, 0.42, 0.03), 0.55, 0.12), clay((0.02, 0.02, 0.024), 0.55, 0.05)
    box((2.06, 1.7, 0.92), (0, 0.55, 0.92), coat, 0.24)                 # the back
    ball(0.98, (0, -0.42, 1.02), coat, (0.92, 0.94, 0.72), detail=56)   # the round front
    box((1.62, 0.10, 0.92), (0, -0.52, 2.10), clay((0.10, 0.17, 0.22), 0.04, 0), 0.05, (-0.16, 0, 0))   # the glass
    for s in (-1, 1):
        tube([(s * 0.86, -0.62, 1.42), (s * 0.90, -0.44, 2.10), (s * 0.92, -0.20, 2.62)], 0.055, black)
        tube([(s * 0.96, 1.25, 1.2), (s * 0.96, 1.25, 2.6)], 0.055, black)
        ball(0.12, (s * 1.12, -0.62, 1.72), black, (0.6, 0.5, 1.2))     # mirrors
        rod(0.40, 0.22, (s * 0.90, 1.0, 0.40), black, (0, math.pi / 2, 0))
        rod(0.17, 0.24, (s * 0.90, 1.0, 0.40), clay((0.6, 0.6, 0.62), 0.3, 0.05, metal=1), (0, math.pi / 2, 0))
        ball(0.075, (s * 0.66, -1.12, 1.18), glow((1.0, 0.45, 0.08), 3 if on else 0.4), (1, 0.5, 1))
    box((2.12, 2.25, 0.34), (0, 0.40, 2.80), roof, 0.16)
    rod(0.36, 0.20, (0, -0.86, 0.36), black, (0, math.pi / 2, 0))       # one wheel in front
    ball(0.15, (0, -0.98, 1.60), glow((1, 0.86, 0.60), 8) if on else clay((0.75, 0.75, 0.72), 0.1, 0), (1, 0.6, 1))
    ring(0.15, 0.028, (0, -1.04, 1.60), clay((0.6, 0.6, 0.62), 0.3, 0, metal=1), (math.pi / 2, 0, 0))
    if on:
        kit.spot_light((0, -1.3, 1.6), (0, -6, 0), 900, (1, 0.86, 0.6), 50)
