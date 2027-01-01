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
CUES = [
    {"sound": "crunch", "word": "crunch", "at": 0.28, "max_fraction": 0.2},
]


def build(text, colour, frames):
    # Support table beneath the dosa plate so it never floats in mid-air; keep boy clear of its right edge.
    table_wood = kit.wood(1.15)
    kit.box((1.90, 1.38, 0.10), (-0.42, -0.72, 1.03), table_wood, 0.055)
    for tx in (-1.20, 0.36):
        for ty in (-1.22, -0.22):
            kit.box((0.11, 0.11, 1.03), (tx, ty, 0.515), table_wood, 0.035)

    dosa = things.Thing("dosa", face="relieved")
    dosa.handle.location = (-0.42, -0.72, 1.08)
    bite_end = [obj for obj in kit.family(dosa.handle) if obj.get("dosa_bite_end")]

    boy = people.Figure("teen_boy", {"skin": "brown", "colour": "red"})
    hands = boy.points("hold")
    rest_hand, rest_elbow = hands["hand-1"], hands["elbow-1"]
    boy.pose(hands, "excited")
    boy.handle.location = (1.12, -0.45, 0)

    crisp = clay((0.76, 0.39, 0.075), 0.78, 0.28, 7, second=(0.48, 0.16, 0.035))
    bite_start = (0.44, -0.82, 1.58)
    bite_target = (0.98, -1.02, 2.16)
    piece = ball(0.14, bite_start, crisp, (1.35, 0.68, 0.48), detail=28)
    piece_base_scale = tuple(piece.scale)
    camera = kit.camera((0.18, -8.3, 2.65), (0.20, -0.40, 1.58), lens=54)

    crumb_material = clay((0.34, 0.095, 0.018), 0.92, 0.12, 5)
    crumbs = [
        ball(0.038, (0.46, -0.88, 1.60), crumb_material, detail=12),
        ball(0.028, (0.52, -0.84, 1.52), crumb_material, detail=12),
        ball(0.024, (0.42, -0.92, 1.48), crumb_material, detail=12),
    ]
    for crumb in crumbs:
        crumb.hide_render = True
    crumb_origins = [tuple(crumb.location) for crumb in crumbs]

    def move(t):
        approach = kit.ease(t, 0.03, 0.14)
        piece.location = tuple(a + (b - a) * approach for a, b in zip(bite_start, bite_target))
        piece.rotation_euler.y = 0.35 * math.sin(t * math.pi * 2)

        hand_mix = kit.ease(t, 0.02, 0.14)
        target_hand = (
            (piece.location.x - boy.handle.location.x) - 0.06,
            (piece.location.y - boy.handle.location.y) - 0.02,
            piece.location.z - 0.06,
        )
        hands["hand-1"] = tuple(a + (b - a) * hand_mix for a, b in zip(rest_hand, target_hand))
        # Bend the left elbow cleanly outward so the forearm arcs naturally instead of rising straight up.
        target_elbow = (-0.64, -0.42, 1.58)
        hands["elbow-1"] = tuple(a + (b - a) * hand_mix for a, b in zip(rest_elbow, target_elbow))

        bite = kit.ease(t, 0.14, 0.21)
        piece.scale = tuple(max(0.0005, value * (1 - bite)) for value in piece_base_scale)
        kit.show(bite_end, t < 0.20)  # expose the open end of the dosa at the exact bite
        for n, (crumb, origin) in enumerate(zip(crumbs, crumb_origins)):
            fall = kit.ease(t, 0.19 + n * 0.025, 0.42)
            crumb.hide_render = t < 0.19 or t > 0.46
            crumb.location = (origin[0] + (n - 1) * 0.10 * fall,
                              origin[1] - 0.08 * fall,
                              origin[2] - 0.30 * fall)
            crumb.rotation_euler = (fall * 0.8, fall * (n - 1) * 0.6, fall * 1.1)

        face = "excited" if t < 0.18 else ("laughing" if t > 0.32 else "happy")
        mouth = "open" if 0.11 <= t <= 0.25 else "shut"
        boy.pose(hands, face, look=(-0.25, 0.10), mouth=mouth)
        dosa.face.set("relieved" if t > 0.18 else "worried")
        camera.location.x = 0.18 + 0.08 * math.sin(t * math.pi)

    return move
