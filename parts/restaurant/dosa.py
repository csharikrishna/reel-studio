"""A golden, crisp masala dosa on a plate with chutneys and an expressive face."""
import math

from blender.kit import ball, clay, ring, rod, tube, turned

KIND = "thing"
ABOUT = "a golden crisp masala dosa with toasted spots, chutneys and a friendly expressive face"
HEIGHT = 1.0
FACE = {"at": 0.60, "out": 0.44, "size": 0.98, "fit": True}
ALIVE = True
HAND = 0.55
PLAY_SIZE = 1.1


def build(colour, on):
    crisp = clay((0.76, 0.39, 0.075), 0.78, 0.28, 7, second=(0.48, 0.16, 0.035))
    toasted = clay((0.34, 0.095, 0.018), 0.92, 0.12, 5)
    golden = clay((0.86, 0.57, 0.19), 0.86, 0.08, 12)
    steel = clay((0.55, 0.56, 0.58), 0.25, 0.04, metal=1)

    # A broad steel serving plate with a rolled, crisp dosa resting on it.
    turned([(0, 0), (1.05, 0), (1.16, 0.10), (1.10, 0.10), (1.0, 0.05), (0, 0.05)], steel, squash=0.62)
    rod(0.44, 1.62, (0, 0, 0.50), crisp, (0, math.pi / 2, 0))
    for s in (-1, 1):
        rim = ring(0.40, 0.05, (s * 0.82, 0, 0.50), crisp, (0, math.pi / 2, 0))
        cap = ball(0.33, (s * 0.80, 0, 0.50), golden, (0.35, 1, 1), detail=28)
        if s == 1:
            # The right end is a separate, removable cap for the final bite shot.
            rim["dosa_bite_end"] = True
            cap["dosa_bite_end"] = True

    # Irregular toasted freckles make the surface read as a cooked dosa, not a smooth bread roll.
    freckles = (
        # Keep toasted spots near the ends, clear of the centre face and its expression patches.
        (-0.77, -0.18, 0.38, 0.050), (-0.70, -0.22, 0.74, 0.055),
        (0.70, -0.22, 0.38, 0.047), (0.77, -0.16, 0.72, 0.052),
    )
    for x, y, z, radius in freckles:
        ball(radius, (x, y, z), toasted, (1.25, 0.28, 0.72), detail=16)

    # A slightly uneven crisp rim catches the warm restaurant light.
    tube([(-0.80, 0.10, 0.93), (-0.42, 0.045, 0.98), (0, 0.02, 0.95), (0.44, 0.05, 0.99), (0.80, 0.10, 0.93)],
         0.045, crisp, [0.6, 0.9, 1.0, 0.9, 0.6])

    # Two small chutney portions remain part of the recognisable serving.
    for x, c in ((-0.62, (0.72, 0.70, 0.62)), (0.62, (0.55, 0.12, 0.03))):
        turned([(0, 0), (0.15, 0), (0.19, 0.13), (0, 0.13)], clay(c, 0.5, 0.3, 20), (x, -0.52, 0.06), sides=36)
