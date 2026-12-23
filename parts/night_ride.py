"""An auto rickshaw drives through the city at night, the camera flies along.

Learn here: use any object of the studio with `things.Thing`, make a street that is longer than the ride, and move
the camera inside `move`. Small shakes make a drive feel real."""
import math

from blender import kit, places, things
from blender.kit import box, clay, glow, sheet

KIND = "film"
ABOUT = "an auto rickshaw drives through the city at night, camera flying along: travel, late work, going home"
SECONDS = 3
POSTER = 0.55
PLACE, TIME, LIGHT = None, "night", "natural"                        # PLACE None: this film builds everything itself
LOOK_AT = (0, 4, 1.4)
WAY = 11.0


def build(text, colour, frames):
    places.sky("night")
    sheet(60, 80, (0, 20, 0), clay((0.045, 0.045, 0.055), 0.45, 0.25, 6))
    tones = ("blue", "maroon", "teal", "orange", "purple", "gold")
    for n in range(7):
        for s in (-1, 1):
            places.house(s * 5.0, 3.4 * n - 2, tones[(2 * n + (s > 0)) % 6], 3.0, 5.0 + (n * 7 + s) % 4, True, 10 * n + s)
        box((0.16, 1.3, 0.02), (0, 3.4 * n - 3, 0.012), glow((0.9, 0.8, 0.5), 0.5), 0)
        kit.point_light((-2.9 if n % 2 else 2.9, 3.4 * n - 2, 3.4), 190, (1, 0.62, 0.30), 0.2)
    ride = things.Thing("auto_rickshaw", colour or "green", True, face="happy")

    def move(t):
        y = WAY * (1 - t)                                            # towards the camera, because its face is in front
        ride.handle.location = (0.10 * math.sin(t * 9), y, 0.035 * abs(math.sin(t * 40)))
        ride.handle.rotation_euler = (0, 0.018 * math.sin(t * 23), 0.03 * math.sin(t * 9))
        ride.face.set("happy" if t < 0.5 else "laughing")
        kit.camera((1.7 - 2.2 * t, y - 9.6, 1.5 + 0.9 * t), (0, y, 1.45), blur=0.6)
    return move
