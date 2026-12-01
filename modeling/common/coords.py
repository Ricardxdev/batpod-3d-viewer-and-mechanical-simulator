"""Canonical coordinate conversion between glTF/Three.js (Y-up, +Z forward, +X left)
and Blender (Z-up, -Y forward, +X left) matching export_scene.gltf(export_yup=True).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Iterable, Sequence

import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parents[2]
SPECS_DIR = REPO_ROOT / "specs"
MODELS_OUT_DIR = REPO_ROOT / "public" / "models"
RENDERS_OUT_DIR = REPO_ROOT / "docs" / "renders"


def gltf_to_blender_pos(pos: Sequence[float]) -> Vector:
    """Convert canonical glTF (x, y, z) meters -> Blender (x, -z, y) meters."""
    return Vector((float(pos[0]), -float(pos[2]), float(pos[1])))


def blender_to_gltf_pos(pos: Sequence[float]) -> list[float]:
    """Convert Blender (x, y, z) meters -> canonical glTF (x, z, -y) meters."""
    return [float(pos[0]), float(pos[2]), -float(pos[1])]


def gltf_to_blender_dir(vec: Sequence[float]) -> Vector:
    """Convert a unit direction/axis vector from glTF space to Blender space."""
    v = gltf_to_blender_pos(vec)
    if v.length > 1e-9:
        v.normalize()
    return v


def gltf_to_blender_size(size: Sequence[float]) -> Vector:
    """Convert positive box dimensions (sx, sy_up, sz_fwd) -> Blender (sx, sz, sy)."""
    return Vector((abs(float(size[0])), abs(float(size[2])), abs(float(size[1]))))


def clear_scene() -> None:
    """Reset the Blender scene completely cleanly."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def ensure_collection(name: str) -> bpy.types.Collection:
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(coll)
    return coll


def link_to_collection(obj: bpy.types.Object, coll: bpy.types.Collection | None = None) -> None:
    target = coll if coll is not None else bpy.context.scene.collection
    if obj.name not in target.objects:
        target.objects.link(obj)
    for c in list(obj.users_collection):
        if c != target:
            c.objects.unlink(obj)


def set_world_location_gltf(obj: bpy.types.Object, gltf_pos: Sequence[float]) -> None:
    """Place an object at exact world-space canonical glTF coordinates, respecting any parent."""
    bpy.context.view_layer.update()
    target_b = gltf_to_blender_pos(gltf_pos)
    if obj.parent is not None:
        inv_parent = obj.parent.matrix_world.inverted()
        obj.location = inv_parent @ target_b
    else:
        obj.location = target_b
    bpy.context.view_layer.update()


def make_joint_empty(
    name: str,
    gltf_pos: Sequence[float],
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
    joint_meta: dict[str, Any] | None = None,
    display_size: float = 0.06,
) -> bpy.types.Object:
    """Create a named Empty pivot aligned to canonical glTF coordinates.
    Metadata stored as custom properties is exported into glTF `extras` -> Three.js `userData`.
    """
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.empty_display_size = display_size
    link_to_collection(empty, coll)
    if parent is not None:
        empty.parent = parent
    set_world_location_gltf(empty, gltf_pos)
    if joint_meta:
        for k, v in joint_meta.items():
            if isinstance(v, (list, tuple, dict)):
                empty[k] = json.dumps(v)
            else:
                empty[k] = v
    return empty


def load_json_spec(filename: str) -> dict[str, Any]:
    path = SPECS_DIR / filename
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_datums() -> dict[str, Any]:
    return load_json_spec("datums.json")


def load_transformation_spec() -> dict[str, Any]:
    return load_json_spec("transformation.json")


def world_aabb_gltf(objects: Iterable[bpy.types.Object]) -> dict[str, list[float]]:
    """Compute tight world-space bounding box in canonical glTF coordinates."""
    bpy.context.view_layer.update()
    min_g = [math.inf, math.inf, math.inf]
    max_g = [-math.inf, -math.inf, -math.inf]
    found = False
    for obj in objects:
        if obj.type != "MESH" or obj.data is None or len(obj.data.vertices) == 0:
            continue
        found = True
        mw = obj.matrix_world
        for corner in obj.bound_box:
            wb = mw @ Vector(corner)
            wg = blender_to_gltf_pos(wb)
            for i in range(3):
                if wg[i] < min_g[i]:
                    min_g[i] = wg[i]
                if wg[i] > max_g[i]:
                    max_g[i] = wg[i]
    if not found:
        return {
            "min": [0.0, 0.0, 0.0],
            "max": [0.0, 0.0, 0.0],
            "size": [0.0, 0.0, 0.0],
            "center": [0.0, 0.0, 0.0],
        }
    return {
        "min": [round(v, 5) for v in min_g],
        "max": [round(v, 5) for v in max_g],
        "size": [round(max_g[i] - min_g[i], 5) for i in range(3)],
        "center": [round(0.5 * (min_g[i] + max_g[i]), 5) for i in range(3)],
    }


def rotation_between_vectors(v_from: Vector, v_to: Vector) -> Matrix:
    """Return 4x4 rotation matrix rotating unit vector v_from onto v_to."""
    a = v_from.normalized()
    b = v_to.normalized()
    quat = a.rotation_difference(b)
    return quat.to_matrix().to_4x4()


def euler_from_gltf_deg(rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> Euler:
    """Convert small Euler rotations specified in glTF (X, Y, Z) degrees to Blender space."""
    return Euler((math.radians(rx), math.radians(-rz), math.radians(ry)), "XYZ")
