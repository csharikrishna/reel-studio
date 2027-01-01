"""One six-second shot: delivery, phone photos, then a six-minute steam-and-clock time-lapse."""
import math

import bpy
from mathutils import Vector

from blender import kit, people, things
from blender.kit import ball, clay, ring, rod

KIND = "film"
ABOUT = "a waiter delivers a fresh dosa, a boy photographs it, then its steam fades as six minutes pass"
SECONDS = 6.0
PLACE, TIME, LIGHT = "restaurant", "day", "natural"
LOOK_AT = (-0.25, -0.55, 1.55)
POSTER = 0.26


def _blend(a, b, t):
    """Interpolate a Figure pose without changing its discrete base."""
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


def _aim(camera, eye, target):
    camera.location = eye
    camera.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()


def build(text, colour, frames):
    waiter = people.Figure("waiter", {"skin": "brown"})
    run_pose, hold_pose = waiter.points("run"), waiter.points("hold")
    # A waiter keeps both hands under the serving plate while running.
    for key in ("hand-1", "hand1", "elbow-1", "elbow1"):
        run_pose[key] = hold_pose[key]
    waiter.pose(run_pose, "excited")
    waiter.handle.location = (-2.15, -0.05, 0)

    dosa = things.Thing("dosa", face="happy")
    dosa.handle.parent = waiter.handle
    dosa.handle.location = (0.0, -0.78, 1.16)
    dosa.handle.scale = (0.76, 0.76, 0.76)

    # A dedicated service table sits exactly beneath the delivery hand-off point.
    table_wood = kit.wood(1.15)
    kit.box((2.0, 1.45, 0.10), (-0.73, -0.78, 1.10), table_wood, 0.055)
    for x in (-1.56, 0.10):
        for y in (-1.31, -0.25):
            kit.box((0.11, 0.11, 1.10), (x, y, 0.55), table_wood, 0.035)

    boy = people.Figure("teen_boy", {"skin": "brown", "colour": "red"})
    boy_pose = boy.points("hold")
    boy.pose(boy_pose, "excited", look=(-1, 0))
    boy.handle.location = (1.05, -0.05, 0)

    phone = things.Thing("phone")
    phone.handle.parent = boy.handle
    left, right = boy_pose["hand-1"], boy_pose["hand1"]
    mid = tuple((a + b) / 2 for a, b in zip(left, right))
    phone.handle.location = (mid[0] + 0.12, mid[1] - 0.18, mid[2] - 0.28)
    phone.handle.scale = (0.72, 0.72, 0.72)

    # A simple restaurant clock is hidden until the photo montage is over.
    clock_centre = (0.42, 0.18, 2.68)
    clock_face = ball(0.43, clock_centre, clay((0.84, 0.79, 0.69), 0.88, 0.04), (1, 0.12, 1), detail=40)
    clock_ring = ring(0.45, 0.035, (clock_centre[0], 0.10, clock_centre[2]),
                      clay((0.48, 0.31, 0.15), 0.42, 0.02, metal=0.6), (math.pi / 2, 0, 0))
    marks = []
    for n in range(12):
        angle = n * math.pi / 6
        marks.append(ball(0.022, (clock_centre[0] + 0.35 * math.sin(angle), 0.105,
                                  clock_centre[2] + 0.35 * math.cos(angle)),
                          clay((0.13, 0.09, 0.05), 0.8, 0), detail=12))
    minute_hand = rod(0.016, 0.31, (clock_centre[0], 0.075, clock_centre[2]),
                      clay((0.12, 0.08, 0.05), 0.8, 0), (0, 0, 0))
    hour_hand = rod(0.023, 0.21, (clock_centre[0], 0.06, clock_centre[2]),
                    clay((0.12, 0.08, 0.05), 0.8, 0), (0, 0, 0))
    hub = ball(0.04, (clock_centre[0], 0.045, clock_centre[2]),
               clay((0.60, 0.36, 0.12), 0.5, 0), detail=20)
    clock_parts = [clock_face, clock_ring, *marks, minute_hand, hour_hand, hub]
    kit.show(clock_parts, False)

    steam_material = clay((0.90, 0.93, 0.96), 0.98, 0.01, 8, clear=0.22)
    wisps = []
    for n in range(6):
        radius = 0.055 + 0.008 * (n % 2)
        world_origin = (-1.08 + 0.14 * n, -1.00, 2.08 + 0.05 * (n % 3))
        # Parent steam to the dosa so it travels with the waiter and stays over the plate after hand-off.
        local_origin = ((world_origin[0] + 0.73) / 0.76,
                        (world_origin[1] + 0.83) / 0.76,
                        (world_origin[2] - 1.16) / 0.76)
        puff = ball(radius, (0, 0, 0), steam_material, (0.75, 0.55, 1.35), detail=20)
        puff.parent = dosa.handle
        puff.location = local_origin
        puff.scale = tuple(value / 0.76 for value in puff.scale)
        base_scale = tuple(puff.scale)
        puff.hide_render = False
        wisps.append((puff, local_origin, base_scale, n * 0.055))

    camera = kit.camera((0.0, -8.8, 2.8), (0.0, 0.0, 1.55), lens=58)
    flash = kit.point_light((0.75, -0.85, 1.95), 0, (1.0, 0.86, 0.62), 0.18)

    released = [False]
    def move(t):
        # Delivery: approach, set the dosa down, and leave the boy with his subject.
        arrive = kit.ease(t, 0.02, 0.30)
        depart = kit.ease(t, 0.36, 0.56)
        waiter.handle.location.x = -2.15 + 1.42 * arrive - 2.35 * depart
        waiter.handle.location.z = 0.035 * abs(math.sin(t * math.pi * 12)) * (1 - depart)
        pose_mix = kit.ease(t, 0.16, 0.30)
        pose_mix = pose_mix * (1 - kit.ease(t, 0.34, 0.52))
        waiter.pose(_blend(run_pose, hold_pose, pose_mix), "excited" if t < 0.34 else "proud")
        kit.show(kit.family(waiter.handle), t < 0.60)

        if t >= 0.31 and not released[0]:
            bpy.context.view_layer.update()
            world_matrix = dosa.handle.matrix_world.copy()
            dosa.handle.parent = None
            dosa.handle.matrix_world = world_matrix
            released[0] = True

        # Two deliberate angles: a near-overhead food shot, then a side phone shot.
        if t < 0.32:
            eye, target = (0.0, -8.8, 2.8), (0.0, 0.0, 1.55)
        elif t < 0.48:
            eye, target = (0.1, -5.2, 5.0), (-0.55, -0.65, 1.30)
        elif t < 0.65:
            eye, target = (2.5, -6.4, 2.55), (-0.15, -0.55, 1.32)
        elif t < 0.72:
            eye, target = (1.8, -6.2, 2.65), (0.45, -0.55, 1.55)
        else:
            eye, target = (0.1, -6.8, 3.0), (-0.28, -0.36, 1.95)
        _aim(camera, eye, target)

        # Camera-flash pulses are short; their matching shutter sounds are word-timed in SFX.
        flash.data.energy = 240 if 0.385 <= t <= 0.405 or 0.535 <= t <= 0.555 or 0.675 <= t <= 0.695 else 0
        boy.pose(boy_pose, "excited" if t < 0.55 else "confused", look=(-0.35, 0.05))
        dosa.face.set("happy" if t < 0.31 else "annoyed" if t < 0.72 else "worried")

        # Six minutes pass on the clock; the visible steam fades rather than merely cutting away.
        time_progress = kit.ease(t, 0.72, 1.0)
        kit.show(clock_parts, t >= 0.72)
        minute_hand.rotation_euler.y = 0.63 * time_progress
        hour_hand.rotation_euler.y = 0.0525 * time_progress
        for puff, origin, base_scale, delay in wisps:
            fade = kit.ease(t, 0.73 + delay, 0.95 + delay * 0.35)
            puff.hide_render = fade >= 0.995
            puff.location = (origin[0] + (0.06 / 0.76) * math.sin(t * 5 + delay * 8),
                             origin[1], origin[2] + (0.20 / 0.76) * fade)
            puff.scale = tuple(max(0.0005, value * (1 - fade)) for value in base_scale)

    return move
