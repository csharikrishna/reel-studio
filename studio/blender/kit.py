"""Simple tools for building clay-like things in Blender: materials, round shapes, tubes, boxes, lights.

This file and its neighbours run inside Blender's own Python, never in the studio's."""
import math
import random
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

_made = {}


def fresh():
    """An empty scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _made.clear()
    world = bpy.data.worlds.new("world")
    bpy.context.scene.world = world
    world.use_nodes = True
    return bpy.context.scene


def world(colour, strength):
    back = bpy.context.scene.world.node_tree.nodes["Background"]
    back.inputs[0].default_value = (*colour, 1)
    back.inputs[1].default_value = strength


def clay(colour, rough=0.6, bump=0.12, scale=14, soft=0.0, metal=0.0, second=None, stretch=(1, 1, 1), clear=0.0, detail=5):
    """A matt, slightly uneven surface. `soft` lets light into it (skin, wax), `second` mixes in another colour (wood)."""
    key = ("clay", tuple(colour), rough, bump, scale, soft, metal, second, stretch, clear)
    if key in _made:
        return _made[key]
    material = bpy.data.materials.new("clay")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*colour, 1)
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    if soft:
        shader.inputs["Subsurface Weight"].default_value = soft
        shader.inputs["Subsurface Radius"].default_value = (0.3, 0.12, 0.05)
        shader.inputs["Subsurface Scale"].default_value = 0.25
    if clear:
        shader.inputs["Transmission Weight"].default_value = clear
        shader.inputs["IOR"].default_value = 1.45
    if bump or second:
        where, size, noise = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeMapping"), nodes.new("ShaderNodeTexNoise")
        size.inputs["Scale"].default_value = stretch
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = detail
        links.new(where.outputs["Object"], size.inputs["Vector"])
        links.new(size.outputs[0], noise.inputs["Vector"])
        if bump:
            dents = nodes.new("ShaderNodeBump")
            dents.inputs["Strength"].default_value = bump
            dents.inputs["Distance"].default_value = 0.02
            links.new(noise.outputs[0], dents.inputs["Height"])
            links.new(dents.outputs[0], shader.inputs["Normal"])
        if second:
            ramp = nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.68
            ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*colour, 1), (*second, 1)
            links.new(noise.outputs[0], ramp.inputs[0])
            links.new(ramp.outputs[0], shader.inputs["Base Color"])
    _made[key] = material
    return material


def glow(colour, strength):
    key = ("glow", tuple(colour), strength)
    if key not in _made:
        material = bpy.data.materials.new("glow")
        material.use_nodes = True
        shader = material.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = (*[min(c, 1) for c in colour], 1)
        shader.inputs["Emission Color"].default_value = (*colour, 1)
        shader.inputs["Emission Strength"].default_value = strength
        _made[key] = material
    return _made[key]


def ink():
    return clay((0.008, 0.006, 0.006), 0.08, 0)


def wood(tone=1.0):
    return clay((0.10 * tone, 0.045 * tone, 0.020 * tone), 0.45, 0.22, 3.0, second=(0.24 * tone, 0.115 * tone, 0.050 * tone), stretch=(1, 9, 1), detail=9)


def _set_input(shader, name, value):
    if name in shader.inputs:
        shader.inputs[name].default_value = value


def ceramic(colour, rough=0.18, bump=0.04, scale=18, coat=0.45):
    """Glazed clay/ceramic surface with gentle clearcoat sheen."""
    key = ("ceramic", tuple(colour), rough, bump, scale, coat)
    if key in _made:
        return _made[key]
    material = clay(colour, rough, bump, scale)
    shader = material.node_tree.nodes["Principled BSDF"]
    _set_input(shader, "Coat Weight", coat)
    _set_input(shader, "Coat Roughness", 0.08)
    _made[key] = material
    return material


def glass(colour=(0.95, 0.97, 0.97), rough=0.03, ior=1.45, clear=0.9):
    """Clear or tinted glass without expensive caustics."""
    key = ("glass", tuple(colour), rough, ior, clear)
    if key in _made:
        return _made[key]
    material = clay(colour, rough, 0.0, clear=clear)
    shader = material.node_tree.nodes["Principled BSDF"]
    _set_input(shader, "IOR", ior)
    _made[key] = material
    return material


def metal(colour=(0.55, 0.56, 0.58), rough=0.26, bump=0.06, brushed=False):
    """Metallic surface with optional subtle brushed grain."""
    stretch = (1, 12, 1) if brushed else (1, 1, 1)
    return clay(colour, rough, bump, 24 if brushed else 12, metal=1.0, stretch=stretch)


def cloth(colour, rough=0.92, bump=0.24, scale=34, sheen=0.45):
    """Soft woven fabric surface with subtle grazing sheen."""
    key = ("cloth", tuple(colour), rough, bump, scale, sheen)
    if key in _made:
        return _made[key]
    material = clay(colour, rough, bump, scale)
    shader = material.node_tree.nodes["Principled BSDF"]
    _set_input(shader, "Sheen Weight", sheen)
    _set_input(shader, "Sheen Roughness", 0.65)
    _made[key] = material
    return material


def stone(colour=(0.45, 0.43, 0.40), rough=0.82, bump=0.30, scale=9, second=None):
    """Matte mineral/stone/terracotta surface with natural variation."""
    return clay(colour, rough, bump, scale, second=second, detail=7)


def skin(colour, rough=0.52, bump=0.04, soft=0.38):
    """Warm clay skin with gentle subsurface scattering."""
    return clay(colour, rough, bump, 18, soft=soft)


def ground(handle, z=0.0):
    """Shift `handle` vertically so the lowest world-space point of its geometry rests at `z`."""
    bpy.context.view_layer.update()
    shapes = bpy.context.evaluated_depsgraph_get()
    low = None
    for part in family(handle):
        if part.type in ("MESH", "CURVE") and not part.hide_render:
            pts = corners(part, shapes)
            if pts:
                part_low = min(c.z for c in pts)
                low = part_low if low is None else min(low, part_low)
    if low is not None:
        handle.location.z += z - low
    return handle


def metadata(handle, anchors=None):
    """Compute reusable asset bounds metadata (dimensions, origin, ground_z, anchors) for a handle."""
    bpy.context.view_layer.update()
    shapes = bpy.context.evaluated_depsgraph_get()
    pts = []
    for part in family(handle):
        if part.type in ("MESH", "CURVE") and not part.hide_render:
            pts += corners(part, shapes)
    if pts:
        xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
        dims = (round(max(xs) - min(xs), 4), round(max(ys) - min(ys), 4), round(max(zs) - min(zs), 4))
        ground_z = round(min(zs), 4)
    else:
        dims, ground_z = (0.0, 0.0, 0.0), 0.0
    loc = handle.matrix_world.translation
    info = {"dimensions": dims, "origin": (round(loc.x, 4), round(loc.y, 4), round(loc.z, 4)), "ground_z": ground_z, "anchors": dict(anchors or {})}
    return info


def _link(thing):
    bpy.context.scene.collection.objects.link(thing)
    return thing


def ball(radius, at, material, size=(1, 1, 1), turn=(0, 0, 0), detail=40):
    key = ("ball", detail)
    if key not in _made:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=detail, ring_count=detail // 2 + 4)
        first = bpy.context.object
        for face in first.data.polygons:
            face.use_smooth = True
        _made[key] = first.data.copy()
        bpy.data.objects.remove(first)
    mesh = _made[key].copy()
    mesh.materials.append(material)
    thing = _link(bpy.data.objects.new("ball", mesh))
    thing.location, thing.rotation_euler, thing.scale = at, turn, [radius * s for s in size]
    return thing


def smooth(points, steps=8):
    """A soft curve through (radius, height) points."""
    out, around = [], [points[0], *points, points[-1]]
    for i in range(1, len(around) - 2):
        a, b, c, d = around[i - 1:i + 3]
        for t in (k / steps for k in range(steps)):
            out.append(tuple(0.5 * (2 * b[n] + (c[n] - a[n]) * t + (2 * a[n] - 5 * b[n] + 4 * c[n] - d[n]) * t * t + (3 * b[n] - a[n] - 3 * c[n] + d[n]) * t ** 3) for n in (0, 1)))
    return [(max(r, 0), z) for r, z in [*out, points[-1]]]


def turned(profile, material, at=(0, 0, 0), sides=72, squash=1.0, steps=8, thick=0.0):
    """A shape as from a potter's wheel. `profile` is (radius, height) from bottom to top."""
    line = smooth(profile, steps) if steps else profile
    points, faces, count = [], [], len(line)
    for i in range(sides):
        a = 2 * math.pi * i / sides
        points += [(r * math.cos(a), r * math.sin(a) * squash, z) for r, z in line]
    for i in range(sides):
        for j in range(count - 1):
            p, q = i * count + j, (i + 1) % sides * count + j
            faces.append((p, q, q + 1, p + 1))
    mesh = bpy.data.meshes.new("turned")
    mesh.from_pydata(points, [], faces)
    for face in mesh.polygons:
        face.use_smooth = True
    mesh.materials.append(material)
    thing = _link(bpy.data.objects.new("turned", mesh))
    thing.location = at
    if thick:
        shell = thing.modifiers.new("shell", "SOLIDIFY")
        shell.thickness, shell.offset = thick, -1
    return thing


def tube(points, radius, material, widths=None):
    """A soft rope through points. `bend` moves it later."""
    curve = bpy.data.curves.new("tube", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution, curve.use_fill_caps, curve.resolution_u = "3D", radius, 5, True, 10
    line = curve.splines.new("BEZIER")
    line.bezier_points.add(len(points) - 1)
    curve.materials.append(material)
    thing = _link(bpy.data.objects.new("tube", curve))
    bend(thing, points, widths)
    return thing


def bend(thing, points, widths=None):
    for n, (knot, point) in enumerate(zip(thing.data.splines[0].bezier_points, points)):
        knot.co = point
        knot.handle_left_type = knot.handle_right_type = "AUTO"
        if widths:
            knot.radius = widths[n]


def box(size, at, material, round_=0.04, turn=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at, rotation=turn)
    thing = bpy.context.object
    thing.data.transform(Matrix.Diagonal((*size, 1)))
    if round_:
        edge = thing.modifiers.new("edge", "BEVEL")
        edge.width, edge.segments = min(round_, min(size) * 0.48), 4
        for face in thing.data.polygons:
            face.use_smooth = True
    thing.data.materials.append(material)
    return thing


def sheet(width, height, at, material, turn=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=at, rotation=turn)
    thing = bpy.context.object
    thing.scale = (width, height, 1)
    thing.data.materials.append(material)
    return thing


def rod(radius, length, at, material, turn=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=length, location=at, rotation=turn, vertices=48)
    thing = bpy.context.object
    edge = thing.modifiers.new("edge", "BEVEL")
    edge.width, edge.segments, edge.limit_method = min(radius, length) * 0.18, 3, "ANGLE"
    for face in thing.data.polygons:
        face.use_smooth = True
    thing.data.materials.append(material)
    return thing


def ring(radius, width, at, material, turn=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=width, location=at, rotation=turn, major_segments=56, minor_segments=16)
    thing = bpy.context.object
    for face in thing.data.polygons:
        face.use_smooth = True
    thing.data.materials.append(material)
    return thing


def group(build, at=(0, 0, 0), turn=(0, 0, 0), size=1.0, name="group"):
    """Everything `build` makes, held together by one handle."""
    before = set(bpy.data.objects)
    build()
    return gather(set(bpy.data.objects) - before, at, turn, size, name)


def gather(things, at=(0, 0, 0), turn=(0, 0, 0), size=1.0, name="group"):
    handle = _link(bpy.data.objects.new(name, None))
    for thing in things:
        if thing is not None and thing.parent is None and thing is not handle:
            thing.parent = handle
    handle.location, handle.rotation_euler, handle.scale = at, turn, (size,) * 3
    return handle


def family(handle):
    """The handle and everything under it."""
    out = [handle]
    for child in handle.children:
        out += family(child)
    return out


def corners(thing, shapes):
    """The points that limit a thing in the world. Blender's own box around a tube is far too large, so a tube is measured."""
    real = thing.evaluated_get(shapes)
    if thing.type == "MESH":
        return [real.matrix_world @ Vector(c) for c in real.bound_box]
    mesh = real.to_mesh()
    spots = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", spots)
    real.to_mesh_clear()
    if not len(spots):
        return []
    spots = spots.reshape(-1, 3)
    low, high = spots.min(axis=0), spots.max(axis=0)
    return [real.matrix_world @ Vector((x, y, z)) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]


def show(things, visible):
    for thing in things:
        thing.hide_render = not visible


def _aim(thing, at, to):
    thing.location = at
    thing.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    return thing


def soft_light(at, to, size, power, colour=(1, 1, 1)):
    lamp = bpy.data.lights.new("soft", "AREA")
    lamp.size, lamp.energy, lamp.color = size, power, colour
    return _aim(_link(bpy.data.objects.new("soft", lamp)), at, to)


def spot_light(at, to, power, colour=(1, 1, 1), angle=40):
    lamp = bpy.data.lights.new("spot", "SPOT")
    lamp.energy, lamp.color, lamp.spot_size, lamp.spot_blend, lamp.shadow_soft_size = power, colour, math.radians(angle), 0.7, 0.15
    return _aim(_link(bpy.data.objects.new("spot", lamp)), at, to)


def point_light(at, power, colour=(1, 1, 1), size=0.08):
    lamp = bpy.data.lights.new("point", "POINT")
    lamp.energy, lamp.color, lamp.shadow_soft_size = power, colour, size
    thing = _link(bpy.data.objects.new("point", lamp))
    thing.location = at
    return thing


def flame(at, size=1.0, power=17.0):
    """A burning flame with its light. Returns the handle; the studio makes it dance afterwards."""
    material = _made.get("flame")
    if material is None:
        material = bpy.data.materials.new("flame")
        material.use_nodes = True
        nodes, links = material.node_tree.nodes, material.node_tree.links
        nodes.clear()
        out, where, split = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeSeparateXYZ")
        links.new(where.outputs["Generated"], split.inputs[0])
        colour, force = nodes.new("ShaderNodeValToRGB"), nodes.new("ShaderNodeValToRGB")
        for ramp, stops in ((colour, ((0, (0.05, 0.16, 1)), (0.10, (0.25, 0.18, 0.35)), (0.24, (1, 0.42, 0.10)), (0.5, (1, 0.62, 0.24)), (0.8, (1, 0.42, 0.10)), (1, (1, 0.20, 0.02)))),
                            (force, ((0, (0.1,) * 3), (0.16, (0.1,) * 3), (0.32, (0.75,) * 3), (0.55, (1,) * 3), (0.82, (0.7,) * 3), (1, (0.25,) * 3)))):
            marks = ramp.color_ramp.elements
            marks[0].position, marks[0].color, marks[1].position, marks[1].color = 0, (*stops[0][1], 1), 1, (*stops[-1][1], 1)
            for place, tone in stops[1:-1]:
                marks.new(place).color = (*tone, 1)
        light, multiply, clear, mix, edge, fall = (nodes.new(n) for n in ("ShaderNodeEmission", "ShaderNodeMath", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader", "ShaderNodeLayerWeight", "ShaderNodeMath"))
        multiply.operation, multiply.inputs[1].default_value = "MULTIPLY", 17
        edge.inputs[0].default_value = 0.35
        fall.operation, fall.inputs[1].default_value, fall.inputs[2].default_value = "MULTIPLY_ADD", -0.85, 1.0
        links.new(split.outputs[2], colour.inputs[0])
        links.new(split.outputs[2], force.inputs[0])
        links.new(colour.outputs[0], light.inputs[0])
        links.new(force.outputs[0], multiply.inputs[0])
        links.new(multiply.outputs[0], light.inputs[1])
        links.new(edge.outputs["Facing"], fall.inputs[0])
        links.new(fall.outputs[0], mix.inputs[0])
        links.new(clear.outputs[0], mix.inputs[1])
        links.new(light.outputs[0], mix.inputs[2])
        links.new(mix.outputs[0], out.inputs[0])
        _made["flame"] = material
    body = turned([(0, 0), (0.028, 0.03), (0.044, 0.085), (0.041, 0.15), (0.024, 0.235), (0.009, 0.31), (0, 0.36)], material, sides=40)
    body.visible_shadow = False
    body["flame"] = 1
    light = point_light((0, -0.03, 0.20), power, (1, 0.55, 0.22), 0.05)
    return gather([body, light], at, size=size, name="flame")


def seed(value):
    random.seed(value)


# ------------------------------------------------------------ for films

def camera(at, to, lens=62.0, blur=0.0):
    """Place the camera, or move it when it is called again. `blur` is how soft everything before and behind `to` gets, 0 to 1."""
    scene = bpy.context.scene
    eye = scene.camera
    if eye is None:
        glass = bpy.data.cameras.new("camera")
        glass.sensor_fit, glass.sensor_height, glass.sensor_width, glass.clip_end = "VERTICAL", 36.0, 36.0, 300
        eye = scene.camera = _link(bpy.data.objects.new("camera", glass))
    _aim(eye, at, to)
    eye.data.lens = lens
    eye.data.dof.use_dof = blur > 0
    if blur:
        away = (Vector(to) - Vector(at)).length
        eye.data.dof.focus_distance, eye.data.dof.aperture_fstop = away, 2.6 * max(away / 5, 0.35) / blur
    return eye


def words(text, at, size, material, deep=0.16, turn=(math.pi / 2, 0, 0), width=0.0):
    """Thick clay letters that stand upright, centred on `at`. English letters, digits and signs such as ₹ only.
    `width` makes a long text small enough to fit."""
    curve = bpy.data.curves.new("words", "FONT")
    curve.body, curve.size, curve.align_x, curve.align_y = text, size, "CENTER", "CENTER"
    curve.extrude, curve.bevel_depth, curve.bevel_resolution = size * deep / 2, size * 0.022, 3
    file = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "AnekLatin-Clay.ttf"  # the same letters with their overlapping shapes joined, or they would have holes
    if file.is_file():
        curve.font = bpy.data.fonts.load(str(file), check_existing=True)
    curve.materials.append(material)
    thing = _link(bpy.data.objects.new("words", curve))
    thing.location, thing.rotation_euler = at, turn
    if width:
        bpy.context.view_layer.update()
        thing.scale = (min(1.0, width / max(thing.dimensions.x, 0.01)),) * 3
    return thing


def key(thing, what, frame, value=None):
    """Remember a value for a picture number: key(ball, "location", 1, (0, 0, 3)). Blender fills in between."""
    if value is not None:
        setattr(thing, what, value)
    thing.keyframe_insert(what, frame=frame)


def physics(falling, standing=(), bounce=0.35, weight=0.3, shape="CONVEX_HULL"):
    """Real physics: `falling` things drop, roll and pile up on the `standing` ones. Put them in the air first."""
    scene = bpy.context.scene
    if scene.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
        scene.rigidbody_world.collection = bpy.data.collections.new("physics")
        scene.rigidbody_world.substeps_per_frame, scene.rigidbody_world.solver_iterations = 30, 20
        scene.rigidbody_world.point_cache.frame_end = max(scene.frame_end, 2)
    held = scene.rigidbody_world.collection.objects
    for things, kind in ((falling, "ACTIVE"), (standing, "PASSIVE")):
        for thing in things:
            held.link(thing)
            body = thing.rigid_body
            body.type, body.mass, body.restitution, body.friction = kind, weight, bounce, 0.7
            body.collision_shape = "MESH" if kind == "PASSIVE" else shape
            body.use_margin, body.collision_margin = True, 0.004


def ease(t, start=0.0, end=1.0):
    """0 before `start`, 1 after `end`, softly in between."""
    t = min(max((t - start) / max(end - start, 1e-6), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def pop(t, start=0.0, end=1.0):
    """Like `ease`, but it shoots a little over its goal and settles: good for things that appear."""
    t = min(max((t - start) / max(end - start, 1e-6), 0.0), 1.0)
    return 0.0 if t <= 0 else 1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2
