"""Downloaded and generated 3D models (.glb, .gltf, .obj, .fbx, .usd, .usda, .usdc) as objects of the studio.

They lie in assets/3d/<folder>/. `load_asset` brings one onto the stage at the right size, `find_face` looks for a
place on it where eyes and a mouth would fit."""
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from . import kit
from .kit import clay

ASSETS_3D = Path(__file__).resolve().parents[2] / "assets" / "3d"
MOST_FACES, LARGEST_PICTURE = 150_000, 1024   # so that a graphics card with 4 GB can hold a full scene


def _clear_glass():
    """Thin window glass. Downloaded lamps often bring glass that is almost black here and hides the flame."""
    glass = bpy.data.materials.new("clear glass")
    glass.use_nodes = True
    nodes, links = glass.node_tree.nodes, glass.node_tree.links
    nodes.clear()
    out, mix = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeMixShader")
    through, shine = nodes.new("ShaderNodeBsdfTransparent"), nodes.new("ShaderNodeBsdfGlossy")
    through.inputs["Color"].default_value = (0.93, 0.95, 0.94, 1)
    shine.inputs["Roughness"].default_value = 0.06
    mix.inputs[0].default_value = 0.10
    links.new(through.outputs[0], mix.inputs[1])
    links.new(shine.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs[0])
    return glass


def _nothing():
    """Invisible, for the painted flame of a downloaded lamp: the studio lights its own."""
    empty = bpy.data.materials.new("nothing")
    empty.use_nodes = True
    nodes = empty.node_tree.nodes
    nodes.clear()
    empty.node_tree.links.new(nodes.new("ShaderNodeBsdfTransparent").outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs[0])
    return empty


def _lighter(meshes):
    """Fewer faces and smaller pictures for very detailed models. In a short video nobody sees the difference."""
    total = sum(len(m.data.polygons) for m in meshes)
    if total > MOST_FACES:
        for m in meshes:
            fewer = m.modifiers.new("fewer", "DECIMATE")
            fewer.ratio = MOST_FACES / total
    for picture in bpy.data.images:
        wide, tall = picture.size
        if max(wide, tall) > LARGEST_PICTURE:
            k = LARGEST_PICTURE / max(wide, tall)
            picture.scale(max(int(wide * k), 1), max(int(tall * k), 1))


def load_asset(rel_path, height=1.0, turn_z=0.0, tint=None, clay_look=False, rough=0.68, bump=0.10, keep=None, drop=None, widest=None):
    """Import a .glb/.gltf/.obj/.fbx/.usd/.usda/.usdc file, normalize it (bottom at z=0, centered at x=y=0, scaled to `height`).

    `clay_look=True` applies a soft matte clay finish (clamps roughness/metallic and adds subtle procedural bump)
    so external assets blend cohesively with Reel Studio's handmade clay figures.
    Materials with "glass" in their name become clear glass, those with "flame" invisible.
    `widest`: the model gets smaller than `height` when it would be wider or deeper than this.
    `keep`: optional iterable of name substrings to keep (e.g. `("vintage_suitcase_02",)`).
    `drop`: optional iterable of name substrings to remove (e.g. `("chain",)`).
    Returns the list of imported mesh objects. Removes any stray lights/cameras carried by the asset."""
    path = Path(rel_path)
    if not path.is_absolute():
        path = ASSETS_3D / path
    if not path.is_file():
        raise FileNotFoundError(f"3D asset not found: {path}")

    before = set(bpy.data.objects)
    suffix = path.suffix.lower()
    if suffix in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif suffix == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    elif suffix == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif suffix in (".usd", ".usda", ".usdc"):
        bpy.ops.wm.usd_import(filepath=str(path))
    else:
        raise ValueError(f"Unsupported 3D file format: {suffix} (use .glb, .gltf, .obj, .fbx, .usd, .usda, or .usdc)")

    added = [o for o in bpy.data.objects if o not in before]
    # Drop stray cameras/lights bundled inside third-party files
    for obj in list(added):
        if obj.type in ("CAMERA", "LIGHT"):
            bpy.data.objects.remove(obj, do_unlink=True)
            added.remove(obj)

    meshes = [o for o in added if o.type == "MESH"]
    empties = [o for o in added if o.type != "MESH"]
    if keep or drop:
        kept = []
        for m in meshes:
            nm = m.name.lower()
            ok = (not keep or any(k.lower() in nm for k in keep)) and (not drop or not any(d.lower() in nm for d in drop))
            if ok:
                kept.append(m)
            else:
                bpy.data.objects.remove(m, do_unlink=True)
        meshes = kept
    if not meshes:
        raise RuntimeError(f"No mesh geometry found in {path}")

    # Bake parent/transform hierarchy into each mesh's world transform, then drop empty helpers
    bpy.context.view_layer.update()
    world_mats = {m: m.matrix_world.copy() for m in meshes}
    for m in meshes:
        m.parent = None
        m.matrix_world = world_mats[m]
    for obj in empties:
        try:
            bpy.data.objects.remove(obj, do_unlink=True)
        except ReferenceError:
            pass

    # Rotate around Z so the front faces -y
    if turn_z:
        rot = Matrix.Rotation(turn_z, 4, "Z")
        for m in meshes:
            m.matrix_world = rot @ m.matrix_world
    bpy.context.view_layer.update()

    # Measure combined world bounding box
    pts = [m.matrix_world @ Vector(corner) for m in meshes for corner in m.bound_box]
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    min_z = min(zs)
    cur_h = max(zs) - min_z
    if cur_h <= 1e-6:
        raise RuntimeError(f"Imported mesh has zero height: {path}")

    cx = (min(xs) + max(xs)) * 0.5
    cy = (min(ys) + max(ys)) * 0.5
    scale = height / cur_h
    if widest:
        scale = min(scale, widest / max(max(xs) - min(xs), max(ys) - min(ys), 1e-6))
    fix = Matrix.Scale(scale, 4) @ Matrix.Translation((-cx, -cy, -min_z))
    for m in meshes:
        m.matrix_world = fix @ m.matrix_world

    glass = nothing = None
    for m in meshes:
        for slot in m.material_slots:
            name = slot.material.name.lower() if slot.material else ""
            if "glass" in name:
                slot.material = glass = glass or _clear_glass()
            elif "flame" in name:
                slot.material = nothing = nothing or _nothing()

    # Optional clay stylization / tint override
    if clay_look and tint is not None:
        mat = clay(tint, rough=rough, bump=bump, scale=14)
        for m in meshes:
            m.data.materials.clear()
            m.data.materials.append(mat)
    elif clay_look:
        for m in meshes:
            if not m.data.materials:
                m.data.materials.append(clay((0.72, 0.68, 0.62), rough=rough, bump=bump, scale=14))
                continue
            for mat in m.data.materials:
                if mat and mat.use_nodes:
                    nodes, links = mat.node_tree.nodes, mat.node_tree.links
                    bsdf = nodes.get("Principled BSDF")
                    if bsdf:
                        bsdf.inputs["Roughness"].default_value = max(bsdf.inputs["Roughness"].default_value, rough)
                        bsdf.inputs["Metallic"].default_value = min(bsdf.inputs["Metallic"].default_value, 0.15)
                        if bump and not bsdf.inputs["Normal"].is_linked:
                            tc = nodes.new("ShaderNodeTexCoord")
                            noise = nodes.new("ShaderNodeTexNoise")
                            noise.inputs["Scale"].default_value = 18
                            noise.inputs["Detail"].default_value = 5
                            bd = nodes.new("ShaderNodeBump")
                            bd.inputs["Strength"].default_value = bump
                            bd.inputs["Distance"].default_value = 0.015
                            links.new(tc.outputs["Object"], noise.inputs["Vector"])
                            links.new(noise.outputs["Fac"], bd.inputs["Height"])
                            links.new(bd.outputs["Normal"], bsdf.inputs["Normal"])

    _lighter(meshes)

    # Keep all imported objects linked into the active scene collection
    for m in meshes:
        if m.name not in bpy.context.scene.collection.objects:
            bpy.context.scene.collection.objects.link(m)
        for poly in m.data.polygons:
            poly.use_smooth = True

    bpy.context.view_layer.update()
    return meshes


# ------------------------------------------------------------ faces on anything

class Surface:
    """What a thing looks like from the front: how far out it is at any place."""

    def __init__(self, meshes):
        bpy.context.view_layer.update()
        shapes = bpy.context.evaluated_depsgraph_get()
        self.trees = []
        for m in meshes:
            if m.type != "MESH" or m.hide_render:
                continue
            real = m.evaluated_get(shapes)
            mesh = real.to_mesh()
            self.trees.append(BVHTree.FromPolygons([real.matrix_world @ v.co for v in mesh.vertices], [p.vertices[:] for p in mesh.polygons]))
            real.to_mesh_clear()

    def at(self, x, z):
        """y of the front at this place, or None where there is nothing."""
        hits = [tree.ray_cast(Vector((x, -50, z)), Vector((0, 1, 0)))[0] for tree in self.trees]
        found = [h.y for h in hits if h is not None]
        return min(found) if found else None


SPOTS = [(-0.215, 0), (0.215, 0), (0, -0.262), (-0.13, -0.262), (0.13, -0.262), (-0.32, -0.17), (0.32, -0.17), (-0.22, 0.20), (0.22, 0.20), (0, 0), (-0.31, 0.02), (0.31, 0.02)]


def find_face(meshes, height, wide):
    """Where a face fits best: {"at", "out", "size"}, or None. It wants a large, even place in the upper part of the front."""
    front, best, sizes = Surface(meshes), None, []
    for f in (1.25, 1.1, 0.95, 0.8, 0.68, 0.56, 0.46, 0.38, 0.32):
        size = wide * f
        if not 0.16 <= size or 0.48 * size > height * 0.62:
            continue
        size = round(min(size, max(1.1, 0.42 * height)), 4)
        if size not in sizes:
            sizes.append(size)
    for k in range(5, 20):
        z = height * k / 20
        for size in sizes:
            depths = [front.at(x * size, z + h * size) for x, h in SPOTS]
            if None in depths or max(depths) - min(depths) > 0.34 * size:
                continue
            near = [(front.at((x + dx) * size, z + (h + dz) * size), d) for (x, h), d in zip(SPOTS[:5], depths) for dx, dz in ((0.055, 0), (-0.055, 0), (0, 0.055), (0, -0.055))]
            if any(y is None or abs(y - d) > 0.13 * size for y, d in near):  # an edge runs through an eye or the mouth
                continue
            even = 1 - (max(depths) - min(depths)) / (0.34 * size)
            score = size * (0.55 + 0.9 * z / height) * (0.5 + 0.5 * even)
            if best is None or score > best[0]:
                best = (score, {"at": round(z, 3), "out": round(-min(depths[:3]), 3), "size": round(size, 3)})
    return best[1] if best else None


def measure(file, height, widest):
    """Size, detail and the best place for a face of a model, for the import."""
    kit.fresh()
    meshes = load_asset(file, height=height, widest=widest)
    corners = [m.matrix_world @ Vector(c) for m in meshes for c in m.bound_box]
    size = [max(c[k] for c in corners) - min(c[k] for c in corners) for k in range(3)]
    return {"size": [round(v, 3) for v in size], "faces": sum(len(m.data.polygons) for m in meshes), "face": find_face(meshes, size[2], size[0])}
