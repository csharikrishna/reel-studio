"""One hand on the forehead: how could I be so stupid.

Learn here: a pose is where the two hands are. `side` is 1 for the right of the picture and -1 for the left. The
elbow follows by itself; the fourth number says how far it points outwards."""
KIND = "pose"
ABOUT = "one hand on the forehead, the other hangs down"
BASE = "stand"


def hands(side, top, head, hip):
    if side > 0:
        return 0.16, -0.68, head + 0.02, 1.0     # over one eye; the other one stays visible
    return -0.50, -0.12, top - 0.86, 1.0
