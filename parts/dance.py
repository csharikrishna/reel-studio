"""A dance step: one arm up, one on the hip, one knee lifted.

Learn here: `legs` is optional. It says where knee and foot of a side are. Combine this pose with the movement
"groove" from parts/groove.py."""
KIND = "pose"
ABOUT = "a dance step, one arm up, one knee lifted"
BASE = "stand"


def hands(side, top, head, hip):
    if side > 0:
        return 0.72, -0.30, top + 0.70, 0.9
    return -0.44, -0.16, hip + 0.18, 1.5


def legs(side, hip):
    """(knee), (foot)"""
    if side > 0:
        return (0.42, -0.30, hip * 0.72), (0.34, -0.22, 0.38)
    return (-0.20, -0.02, hip * 0.52), (-0.22, -0.06, 0.11)
