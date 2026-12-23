"""Swinging from side to side, for dancing and showing off.

Learn here: a movement is only data. Each step is added to the pose: "head" is (nod, turn, tilt) in radians, "up"
lifts the whole figure, "hand" moves the right hand by (x, y, z), "hands" moves both. ORDER says how the steps are
played: cycle, swing (one, back, two, back), slow, speech, quick, shiver, hop or search."""
KIND = "move"
ABOUT = "swings from side to side, dancing"
STEPS = [{"head": (0.04, 0.0, 0.16), "up": 0.06, "hand": (0.10, 0.0, 0.04)}, {"head": (0.04, 0.0, -0.14), "up": 0.06, "hand": (-0.12, 0.0, 0.05)}]
ORDER = "swing"
