"""Coins rain into a clay pot, with real physics.

Learn here: `kit.physics` lets things fall, bounce and pile up. Place them in the air, name what they fall on, and
Blender does the rest. No movement is written by hand, so `build` returns nothing."""
import math
import random

from blender import kit, things
from blender.kit import box, clay, rod

KIND = "film"
ABOUT = "coins rain down and pile up around a clay pot: money, savings, profit, luck"
SECONDS = 4
POSTER = 0.95                                                       # the moment shown as the still picture
PLACE, TIME, LIGHT = "plain", "evening", "natural"


def build(text, colour, frames):
    chance, gold = random.Random(3), clay((0.85, 0.50, 0.13), 0.22, 0.06, 12, metal=1)
    floor = box((14, 14, 0.4), (0, 0, -0.2), gold, 0)                # only for the physics: the place has its own ground,
    floor.hide_render = True                                         # and two surfaces at the same height turn black
    kit.group(lambda: things.pot("", False), (0, 0.5, 0), size=2.0)
    block = rod(0.62, 1.45, (0, 0.5, 0.75), gold)                    # what the coins really hit: a simple hidden shape
    block.hide_render = True
    walls = [box((0.2, 5, 6), (s * 1.42, 0.5, 3), gold, 0) for s in (-1, 1)] + [box((4, 0.2, 6), (0, y, 3), gold, 0) for y in (-1.15, 1.9)]
    for wall in walls:                                               # invisible walls keep the coins in the picture
        wall.hide_render = True
    coins = []
    for n in range(46):
        a = chance.uniform(0, 2 * math.pi)
        r = chance.uniform(0.1, 1.0)
        coins.append(rod(0.24, 0.06, (r * math.cos(a), 0.3 + r * math.sin(a) * 0.7, 4.2 + 0.24 * n), gold, (chance.uniform(0, 3), chance.uniform(0, 3), 0)))
    kit.physics(coins, [floor, block, *walls], bounce=0.25)
    kit.camera((0.0, -8.6, 3.2), (0, 0.3, 1.25), blur=0.5)
