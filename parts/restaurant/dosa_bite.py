"""A boy finally takes a bite: a crisp piece travels from the plate to his mouth."""
import math

from blender import kit, people, things
from blender.kit import ball, clay

KIND = "film"
ABOUT = "a boy finally eats a piece of dosa while the dosa character reacts with relief"
SECONDS = 3.6
PLACE, TIME, LIGHT = "restaurant", "day", "natural"
LOOK_AT = (0.10, -0.55, 1.60)
POSTER = 0.92


def build(text, colour, frames):
    dosa = things.Thing("dosa", face="relieved")
    dosa.handle.location = (-0.35, -0.72, 1.08)

    boy = people.Figure("teen_boy", {"skin": "brown", "colour": "red"})
    boy.handle.location = (0.80, -0.02, 0)
    hands = boy.points("hold")
    hands["hand1"] = (0.42, -0.72, 1.95)
    hands["elbow1"] = (0.43, -0.42, 1.62)
    rest_hand = hands["hand1"]
    rest_elbow = hands["elbow1"]

    piece = ball(0.14, (0.38, -0.77, 1.84), clay((0.74, 0.34, 0.075), 0.72, 0.18, 9, second=(0.45, 0.16, 0.035)), (1.35, 0.68, 0.48), detail=28)
    camera = kit.camera((0.0, -7.8, 2.7), (0.12, -0.40, 1.50), lens=62)
    bite_start = (0.38, -0.77, 1.84)
    bite_end = (0.80, -0.82, 2.10)

    def move(t):
        approach = kit.ease(t, 0.24, 0.72)
        piece.location = tuple(a + (b - a) * approach for a, b in zip(bite_start, bite_end))
        piece.rotation_euler.y = 0.35 * math.sin(t * math.pi * 2)
        hand_mix = kit.ease(t, 0.12, 0.72)
        hands["hand1"] = (
            rest_hand[0] + ((piece.location.x - boy.handle.location.x) - rest_hand[0]) * hand_mix,
            rest_hand[1] + ((piece.location.y - boy.handle.location.y - 0.10) - rest_hand[1]) * hand_mix,
            rest_hand[2] + ((piece.location.z - 0.06) - rest_hand[2]) * hand_mix,
        )
        target_elbow = (hands["hand1"][0] * 0.55, -0.38, 1.62)
        hands["elbow1"] = tuple(a + (b - a) * hand_mix for a, b in zip(rest_elbow, target_elbow))
        vanish = kit.ease(t, 0.72, 0.83)
        piece.scale = (1.35 * (1 - vanish) + 0.001, 0.68 * (1 - vanish) + 0.001, 0.48 * (1 - vanish) + 0.001)
        face = "excited" if t < 0.72 else ("laughing" if t > 0.88 else "happy")
        mouth = "open" if 0.66 <= t <= 0.84 else "shut"
        boy.pose(hands, face, look=(-0.25, 0.10), mouth=mouth)
        dosa.face.set("relieved" if t > 0.70 else "worried")
        camera.location.x = 0.12 * math.sin(t * math.pi)

    return move
