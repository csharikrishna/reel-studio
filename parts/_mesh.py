"""Reusable loader for external CC0 / generated 3D meshes (.glb, .gltf, .obj, .fbx) inside Reel Studio parts.

Prefixed with '_' so studio/parts.py ignores it during part discovery.
Place downloaded assets under assets/3d/<folder>/ and call load_asset(...) from any parts/<name>.py file."""
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

from blender.kit import clay

ASSETS_3D = Path(__file__).resolve().parent.parent / "assets" / "3d"


def load_asset(rel_path, height=1.0, turn_z=0.0, tint=None, clay_look=False, rough=0.65, bump=0.06, keep=None, drop=None):
    """Import a .glb/.gltf/.obj/.fbx file, normalize it (bottom at z=0, centered at x=y=0, scaled to `height`).

    `keep`: optional iterable of name substrings to keep (e.g. `("vintage_suitcase_01",)`).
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
    else:
        raise ValueError(f"Unsupported 3D file format: {suffix} (use .glb, .gltf, .obj, or .fbx)")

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
    fix = Matrix.Scale(scale, 4) @ Matrix.Translation((-cx, -cy, -min_z))
    for m in meshes:
        m.matrix_world = fix @ m.matrix_world

    # Optional clay stylization / tint override
    if clay_look and tint is not None:
        mat = clay(tint, rough=rough, bump=bump, scale=14)
        for m in meshes:
            m.data.materials.clear()
            m.data.materials.append(mat)
    elif clay_look:
        for m in meshes:
            for mat in m.data.materials:
                if mat and mat.use_nodes:
                    bsdf = mat.node_tree.nodes.get("Principled BSDF")
                    if bsdf:
                        bsdf.inputs["Roughness"].default_value = max(bsdf.inputs["Roughness"].default_value, rough)
                        bsdf.inputs["Metallic"].default_value = min(bsdf.inputs["Metallic"].default_value, 0.35)

    # Keep all imported objects linked into the active scene collection
    for m in meshes:
        if m.name not in bpy.context.scene.collection.objects:
            bpy.context.scene.collection.objects.link(m)
        for poly in m.data.polygons:
            poly.use_smooth = True

    bpy.context.view_layer.update()
    return meshes
