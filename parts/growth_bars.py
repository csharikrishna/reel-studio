"""Four clay bars grow, an arrow climbs over them.

Learn here: the easiest film. Build everything at its full size once, then scale and move it in `move`. Scaling
works from the zero point of a thing, so each bar hangs in a `group` that stands on the ground."""
from blender import kit
from blender.kit import ball, box, turned, tube
from blender.things import paint

KIND = "film"
ABOUT = "four bars grow and an arrow climbs: growth, results, comparison"
SECONDS = 3
PLACE, TIME, LIGHT = "plain", "day", "natural"
HEIGHTS = (0.8, 1.35, 2.1, 3.1)


def build(text, colour, frames):
    bars = []
    for n, high in enumerate(HEIGHTS):
        x = -1.5 + n
        bars.append(kit.group(lambda high=high, n=n: box((0.72, 0.72, high), (0, 0, high / 2), paint(colour if n == 3 else "", "red" if n == 3 else "sky", 0.5, 0.12), 0.07), (x, 0, 0)))
    points = [(-1.7, -0.6, 1.25), (-0.5, -0.6, 1.85), (0.5, -0.6, 2.6), (1.55, -0.6, 3.75)]
    dots = [ball(0.10, p, paint("yellow", "yellow")) for p in points[:3]]
    line = tube(points, 0.055, paint("yellow", "yellow"))
    tip = turned([(0.24, 0), (0.12, 0.22), (0, 0.42)], paint("yellow", "yellow"), points[-1], sides=32)
    tip.rotation_euler = (0, 0.74, 0)
    line.data.bevel_factor_mapping_end = "SPLINE"
    kit.camera((0, -13.2, 3.1), (0, 0, 2.05))

    def move(t):
        for n, bar in enumerate(bars):
            bar.scale.z = max(kit.pop(t, 0.12 * n, 0.12 * n + 0.34), 0.02)
        k = kit.ease(t, 0.50, 0.88)
        line.data.bevel_factor_end = max(k, 0.001)                   # draws the line from its start to its end
        for n, dot in enumerate(dots):
            dot.scale = (0.10 * max(kit.pop(t, 0.48 + 0.12 * n, 0.62 + 0.12 * n), 0.001),) * 3
        tip.scale = (max(kit.pop(t, 0.84, 1.0), 0.001),) * 3
    return move
