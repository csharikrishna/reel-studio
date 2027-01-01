"""A boy photographs his dosa from overhead and side angles, without taking a bite."""
from mathutils import Vector

from blender import kit, people, things

KIND = "film"
ABOUT = "a boy takes too many overhead and side photographs of a dosa instead of eating it"
SECONDS = 3.2
PLACE, TIME, LIGHT = "restaurant", "day", "natural"
LOOK_AT = (-0.25, -0.55, 1.25)
POSTER = 0.78


def _aim(camera, eye, target):
    camera.location = eye
    camera.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()


def build(text, colour, frames):
    dosa = things.Thing("dosa", face="annoyed")
    dosa.handle.location = (-0.60, -0.70, 1.10)

    boy = people.Figure("teen_boy", {"skin": "brown", "colour": "red"})
    boy.handle.location = (1.05, -0.05, 0)
    pose = boy.points("hold")
    left, right = pose["hand-1"], pose["hand1"]
    mid = tuple((a + b) / 2 for a, b in zip(left, right))
    boy.pose(pose, "excited")

    phone = things.Thing("phone")
    phone.handle.parent = boy.handle
    phone.handle.location = (mid[0] + 0.12, mid[1] - 0.18, mid[2] - 0.37)
    phone.handle.scale = (0.72, 0.72, 0.72)

    camera = kit.camera((0.0, -5.5, 4.7), (-0.45, -0.65, 1.15), lens=58)
    flash = kit.point_light((0.75, -0.85, 1.95), 0, (1.0, 0.86, 0.62), 0.18)

    def move(t):
        if t < 0.43:
            u = kit.ease(t, 0.04, 0.34)
            eye = (0.1, -5.2 + 0.25 * u, 5.0)
            target = (-0.50, -0.65, 1.05)
            flash.data.energy = 0 if t < 0.31 or t > 0.39 else 220
            dosa.face.set("confused")
        elif t < 0.78:
            u = kit.ease(t, 0.45, 0.72)
            eye = (2.5 - 0.25 * u, -6.4, 2.55)
            target = (-0.15, -0.55, 1.32)
            flash.data.energy = 0 if t < 0.68 or t > 0.75 else 220
            dosa.face.set("annoyed")
        else:
            u = kit.ease(t, 0.78, 1.0)
            eye = (1.55, -6.0 + 0.30 * u, 2.1)
            target = (0.8, -0.35, 1.75)
            flash.data.energy = 0
            dosa.face.set("angry")
        _aim(camera, eye, target)
        boy.pose(pose, "excited" if t < 0.78 else "smirk", look=(-0.4, 0.0))

    return move
