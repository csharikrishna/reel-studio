"""A boy takes a real bite: a crisp piece reaches his mouth and the dosa is visibly notched."""
import math

from blender import kit, people, things
from blender.kit import ball, clay

KIND = "film"
ABOUT = "a boy lifts a crisp piece of dosa to his mouth and leaves a clear bite missing from its end"
SECONDS = 3.6
PLACE, TIME, LIGHT = "restaurant", "day", "natural"
LOOK_AT = (0.10, -0.55, 1.60)
POSTER = 0.92


def build(text, colour, frames):
    dosa = things.Thing("dosa", face="relieved")
    dosa.handle.location = (-0.35, -0.72, 1.08)
    bite_end = [obj for obj in kit.family(dosa.handle) if obj.get("dosa_bite_end")]

    boy = people.Figure("teen_boy", {"skin": "brown", "colour": "red"})
    boy.handle.location = (0.80, -0.02, 0)
    hands = boy.points("hold")
    hands["hand1"] = (0.42, -0.72, 1.95)
    hands["elbow1"] = (0.43, -0.42, 1.62)
    rest_hand, rest_elbow = hands["hand1"], hands["elbow1"]

    crisp = clay((0.76, 0.39, 0.075), 0.78, 0.28, 7, second=(0.48, 0.16, 0.035))
    piece = ball(0.14, (0.38, -1.08, 1.58), crisp, (1.35, 0.68, 0.48), detail=28)
    piece_base_scale = tuple(piece.scale)
    camera = kit.camera((0.0, -7.8, 2.7), (0.12, -0.40, 1.50), lens=62)
    bite_start = (0.38, -1.08, 1.58)
    bite_target = (0.80, -0.72, 2.10)

    crumb_material = clay((0.34, 0.095, 0.018), 0.92, 0.12, 5)
    crumbs = [
        ball(0.035, (0.43, -1.08, 1.62), crumb_material, detail=12),
        ball(0.026, (0.48, -1.02, 1.55), crumb_material, detail=12),
        ball(0.022, (0.40, -1.12, 1.52), crumb_material, detail=12),
    ]
    for crumb in crumbs:
        crumb.hide_render = True
    crumb_origins = [tuple(crumb.location) for crumb in crumbs]

    def move(t):
        approach = kit.ease(t, 0.22, 0.70)
        piece.location = tuple(a + (b - a) * approach for a, b in zip(bite_start, bite_target))
        piece.rotation_euler.y = 0.35 * math.sin(t * math.pi * 2)

        hand_mix = kit.ease(t, 0.12, 0.70)
        hands["hand1"] = (
            rest_hand[0] + ((piece.location.x - boy.handle.location.x) - rest_hand[0]) * hand_mix,
            rest_hand[1] + ((piece.location.y - boy.handle.location.y - 0.10) - rest_hand[1]) * hand_mix,
            rest_hand[2] + ((piece.location.z - 0.06) - rest_hand[2]) * hand_mix,
        )
        target_elbow = (hands["hand1"][0] * 0.55, -0.38, 1.62)
        hands["elbow1"] = tuple(a + (b - a) * hand_mix for a, b in zip(rest_elbow, target_elbow))

        bite = kit.ease(t, 0.72, 0.83)
        piece.scale = tuple(max(0.0005, value * (1 - bite)) for value in piece_base_scale)
        kit.show(bite_end, t < 0.78)  # expose the open end of the dosa at the exact bite
        for n, (crumb, origin) in enumerate(zip(crumbs, crumb_origins)):
            fall = kit.ease(t, 0.74 + n * 0.025, 0.96)
            crumb.hide_render = t < 0.74 or t > 0.985
            crumb.location = (origin[0] + (n - 1) * 0.10 * fall,
                              origin[1] - 0.08 * fall,
                              origin[2] - 0.30 * fall)
            crumb.rotation_euler = (fall * 0.8, fall * (n - 1) * 0.6, fall * 1.1)

        face = "excited" if t < 0.70 else ("laughing" if t > 0.88 else "happy")
        mouth = "open" if 0.66 <= t <= 0.85 else "shut"
        boy.pose(hands, face, look=(-0.25, 0.10), mouth=mouth)
        dosa.face.set("relieved" if t > 0.70 else "worried")
        camera.location.x = 0.12 * math.sin(t * math.pi)

    return move
