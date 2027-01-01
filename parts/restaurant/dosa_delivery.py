"""A waiter hurries a fresh, steaming dosa to a waiting customer."""
import math

from blender import kit, people, things

KIND = "film"
ABOUT = "a waiter rushes a fresh dosa to a waiting customer in a warm family restaurant"
SECONDS = 3.0
PLACE, TIME, LIGHT = "restaurant", "day", "natural"
LOOK_AT = (0, 0, 1.45)
POSTER = 0.88


def _blend(a, b, t):
    out = {}
    for key, value in a.items():
        other = b.get(key, value)
        if isinstance(value, (tuple, list)) and isinstance(other, (tuple, list)):
            out[key] = tuple(x + (y - x) * t for x, y in zip(value, other))
        elif isinstance(value, (int, float)) and isinstance(other, (int, float)):
            out[key] = value + (other - value) * t
        else:
            out[key] = other if t >= 0.5 else value
    return out


def build(text, colour, frames):
    waiter = people.Figure("waiter", {"skin": "brown"})
    run_pose, hold_pose = waiter.points("run"), waiter.points("hold")
    # Keep both hands supporting the serving plate while the legs run.
    for key in ("hand-1", "hand1", "elbow-1", "elbow1"):
        run_pose[key] = hold_pose[key]
    waiter.handle.location = (-2.15, -0.05, 0)
    waiter.pose(run_pose, "excited")

    dosa = things.Thing("dosa", face="happy")
    dosa.handle.parent = waiter.handle
    dosa.handle.location = (0.0, -0.78, 1.16)
    dosa.handle.scale = (0.76, 0.76, 0.76)

    customer = people.Figure("teen_boy", {"skin": "brown", "colour": "red"})
    customer.handle.location = (1.55, 0.15, 0)
    customer.pose(customer.points("stand"), "love", look=(-1, 0))

    camera = kit.camera((0.0, -9.0, 2.75), (0.0, 0.15, 1.55), lens=58)

    def move(t):
        arrive = kit.ease(t, 0.04, 0.78)
        waiter.handle.location.x = -2.15 + 1.15 * arrive
        waiter.handle.location.z = 0.045 * abs(math.sin(t * math.pi * 14)) * (1 - arrive)
        waiter.handle.rotation_euler.z = 0.025 * math.sin(t * math.pi * 8) * (1 - arrive)
        pose_mix = kit.ease(t, 0.54, 0.82)
        waiter.pose(_blend(run_pose, hold_pose, pose_mix), "excited" if t < 0.80 else "proud")
        dosa.face.set("happy" if t < 0.78 else "wink")
        customer.pose(customer.points("stand"), "love" if t < 0.82 else "excited", look=(-1, 0))
        camera.location.x = -0.18 + 0.12 * kit.ease(t, 0.55, 1.0)

    return move
