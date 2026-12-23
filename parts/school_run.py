"""A boy runs for the school bell, with moving arms and legs.

Learn here: `people.Figure` gives a whole person. `points` says where hands, elbows, knees and feet are, and every
number can be changed for each picture. This is how to make any body movement that the ready poses do not have."""
import math

from blender import kit, people, places, things
from blender.kit import clay, sheet

KIND = "film"
ABOUT = "a boy with a school bag runs along the street: late, in a hurry, chasing something"
SECONDS = 2.5
POSTER = 0.45
PLACE, TIME, LIGHT = None, "morning", "natural"
LOOK_AT = (0, 0, 1.4)


def build(text, colour, frames):
    places.sky("morning")
    sheet(80, 60, (0, 12, 0), clay((0.20, 0.17, 0.15), 0.9, 0.3, 6))
    houses = kit.group(lambda: [places.house(-9 + 3.3 * n, 7.0, ("yellow", "teal", "orange", "sky", "pink", "cream")[n % 6], 3.0, 4.6 + (n * 5) % 3, False, n) for n in range(10)])
    boy = people.Figure("boy", {"colour": colour or "sky", "skin": "brown"})
    boy.pose(boy.points("run"))                                      # the first pose dresses the figure
    kit.camera((0, -8.4, 2.0), (0, 0, 1.42), blur=0.4)
    bag = things.Thing("bag", "red")
    bag.handle.parent, bag.handle.location, bag.handle.scale = boy.handle, (0, 0.52, 0.66), (0.72,) * 3
    bag.handle.rotation_euler = (0, 0, math.pi)

    def move(t):
        step = t * 2 * math.pi * 5                                   # five double steps in the whole film
        spots = boy.points("run", (0.06, 0.10 * math.sin(step), 0.05 * math.cos(step)))
        for s in (-1, 1):
            swing = math.sin(step) * s
            hip = boy.hip
            spots[f"leg{s}"] = ((s * 0.18, 0, hip + 0.02), (s * 0.19, -0.26 * swing - 0.16, hip * 0.55), (s * 0.19, -0.42 * swing + 0.05, 0.20 + 0.20 * max(-swing, 0)))
            spots[f"foot{s}"] = (s * 0.20, -0.42 * swing, 0.13 + 0.22 * max(-swing, 0))
            x, y, z = spots[f"hand{s}"]
            spots[f"hand{s}"] = (x, 0.50 * swing - 0.12, z)
            spots[f"elbow{s}"] = (s * 0.56, 0.22 * swing + 0.16, boy.shoulder - 0.52)
        boy.pose(spots, "worried" if t < 0.6 else "shocked", (0, 0), False, "open" if int(t * 10) % 3 == 0 else None)
        boy.handle.location.z = 0.10 * abs(math.sin(step))
        boy.handle.rotation_euler = (0, 0, 0.55)                     # a little to the side, so that the steps are seen
        houses.location.x = -4.5 * t                                 # the street moves, the boy stays in the picture
    return move
