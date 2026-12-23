"""The surface of the moon with the earth in the sky.

Learn here: a place may ignore the time of day. `glow` with a low force makes a planet, a random generator with a
fixed number makes stars and stones that are the same in every scene."""
import math
import random

from blender.kit import ball, clay, glow, ring, sheet

KIND = "place"
ABOUT = "the moon: grey dust, craters, stars, the earth in the black sky"
INSIDE = False


def build(time, weather):
    chance = random.Random(11)
    dust = clay((0.30, 0.30, 0.32), 1.0, 0.7, 7)
    sheet(120, 60, (0, 34, 22), glow((0.004, 0.006, 0.016), 1), (math.pi / 2, 0, 0))
    sheet(90, 60, (0, 14, 0), dust)
    for _ in range(130):
        ball(chance.uniform(0.03, 0.09), (chance.uniform(-17, 17), 33, chance.uniform(3, 33)), glow((0.9, 0.94, 1.0), chance.choice((2, 4, 8))), detail=12)
    ball(2.3, (3.4, 31, 17.0), glow((0.07, 0.24, 0.62), 1.6), (1, 0.4, 1), detail=56)
    for dx, dz, r in ((-0.7, 0.6, 0.85), (0.8, -0.3, 0.70), (-0.2, -1.2, 0.55)):
        ball(r, (3.4 + dx, 30.2, 17.0 + dz), glow((0.10, 0.36, 0.14), 1.4), (1.2, 0.2, 0.8), detail=28)
    for x, y, r in ((-3.2, 4.5, 1.1), (2.9, 6.0, 1.5), (-1.0, 9.0, 1.9), (6.0, 10.0, 1.6)):   # craters
        ring(r, 0.24, (x, y, 0.02), dust)
    for x, y, r in ((-7, 17, 4.5), (6, 20, 6.0), (0, 24, 5.0)):
        ball(r, (x, y, -r * 0.55), dust, (1.6, 0.8, 0.85), detail=40)
    for _ in range(22):
        ball(chance.uniform(0.06, 0.24), (chance.uniform(-6, 6), chance.uniform(1.6, 8), 0.04), dust, (1.2, 1, 0.75), detail=16)
