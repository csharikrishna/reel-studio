"""Six minutes pass: the clock advances while the dosa's steam disappears."""
import math

from blender import kit, things
from blender.kit import ball, clay, ring, rod

KIND = "film"
ABOUT = "a dosa loses its steam as a restaurant clock advances through six minutes"
SECONDS = 2.8
PLACE, TIME, LIGHT = "restaurant", "day", "natural"
LOOK_AT = (0.0, -0.45, 1.65)
POSTER = 0.92


def build(text, colour, frames):
    dosa = things.Thing("dosa", face="worried")
    dosa.handle.location = (-0.55, -0.72, 1.10)

    clock_centre = (1.20, 0.18, 2.45)
    face = ball(0.48, clock_centre, clay((0.83, 0.77, 0.64), 0.85, 0.04), (1, 0.12, 1), detail=48)
    ring(0.50, 0.045, clock_centre, clay((0.52, 0.34, 0.16), 0.42, 0.02, metal=0.65), (math.pi / 2, 0, 0))
    for n in range(12):
        angle = n * math.pi / 6
        ball(0.025, (clock_centre[0] + 0.39 * math.sin(angle), 0.035, clock_centre[2] + 0.39 * math.cos(angle)),
             clay((0.12, 0.09, 0.06), 0.8, 0), detail=12)
    minute_hand = rod(0.018, 0.34, (clock_centre[0], 0.025, clock_centre[2]), clay((0.12, 0.08, 0.05), 0.8, 0), (0, 0, 0))
    hour_hand = rod(0.026, 0.22, (clock_centre[0], 0.0, clock_centre[2]), clay((0.12, 0.08, 0.05), 0.8, 0), (0, 0, 0))
    hub = ball(0.045, (clock_centre[0], -0.035, clock_centre[2]), clay((0.60, 0.36, 0.12), 0.5, 0), detail=24)

    steam_material = clay((0.88, 0.91, 0.94), 0.98, 0.01, 8, clear=0.35)
    wisps = []
    for n in range(6):
        x = -0.85 + 0.15 * n
        z = 1.82 + 0.07 * (n % 3)
        puff = ball(0.085 + 0.012 * (n % 2), (x, -0.70, z), steam_material, (0.75, 0.55, 1.35), detail=20)
        wisps.append((puff, (x, -0.70, z), n * 0.09))

    camera = kit.camera((0.0, -8.4, 3.25), (0.0, -0.30, 1.60), lens=58)

    def move(t):
        minute_hand.rotation_euler.y = 0.63 * t
        hour_hand.rotation_euler.y = 0.052 * t
        for puff, origin, delay in wisps:
            age = min(max((t - delay) / max(0.88 - delay, 0.05), 0.0), 1.0)
            puff.location = (origin[0] + 0.10 * math.sin(t * 5 + delay * 8), origin[1], origin[2] + 0.44 * age)
            size = max(0.001, (1.0 - age) * (0.75 + 0.25 * math.sin(t * 8 + delay)))
            puff.scale = (size, size * 0.72, size * 1.35)
        dosa.face.set("worried" if t < 0.55 else "sad")
        camera.location.x = 0.12 * math.sin(t * math.pi * 0.5)

    return move
