"""Cross-assembly validation, vertex-accurate ground contact check, 4-mode Cycles renders,
and WayneTech UI studio mode thumbnails.
Run via: blender --background --python modeling/validate_assembly.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import bpy
from mathutils import Quaternion, Vector

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from modeling.common.coords import (
    MODELS_OUT_DIR,
    RENDERS_OUT_DIR,
    blender_to_gltf_pos,
    clear_scene,
    gltf_to_blender_dir,
    load_datums,
    load_transformation_spec,
    world_aabb_gltf,
)
from modeling.common.export_utils import render_mode_thumbnail, render_review_sheet

THUMBS_OUT_DIR = REPO_ROOT / "public" / "thumbs"

PART_FILES = [
    "chassis",
    "front_assembly",
    "rear_powertrain",
    "ergonomics",
    "armor_aero",
    "weapons",
]


def import_all_parts() -> dict[str, list[bpy.types.Object]]:
    clear_scene()
    imported: dict[str, list[bpy.types.Object]] = {}
    for pid in PART_FILES:
        glb = MODELS_OUT_DIR / f"{pid}.glb"
        if not glb.exists():
            raise FileNotFoundError(f"Missing exported model: {glb}")
        before = set(bpy.data.objects.keys())
        bpy.ops.import_scene.gltf(filepath=str(glb))
        after = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in before]
        imported[pid] = after
    bpy.context.view_layer.update()
    return imported


def find_joint_map() -> dict[str, bpy.types.Object]:
    joints: dict[str, bpy.types.Object] = {}
    for obj in bpy.data.objects:
        base = obj.name.split(".")[0]
        if obj.name.startswith("JNT_"):
            joints[obj.name] = obj
        elif base.startswith("JNT_") and base not in joints:
            joints[base] = obj
    return joints


def exact_vertex_min_y_gltf(objects: list[bpy.types.Object]) -> float:
    """Compute true evaluated world-space vertex minimum Y in canonical glTF meters
    (unaffected by tilted local bounding-box corners on rotated circular tires).
    """
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    min_y = math.inf
    for obj in objects:
        if obj.type != "MESH" or obj.data is None:
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        if mesh is None:
            continue
        mw = obj.matrix_world
        # In Blender Z-up -> glTF Y-up, world_gltf.y == world_blender.z
        r20, r21, r22, r23 = mw[2][0], mw[2][1], mw[2][2], mw[2][3]
        for v in mesh.vertices:
            co = v.co
            z_b = r20 * co.x + r21 * co.y + r22 * co.z + r23
            if z_b < min_y:
                min_y = z_b
        eval_obj.to_mesh_clear()
    return round(min_y, 5) if math.isfinite(min_y) else 0.0


def validate_joints(spec: dict[str, Any], jmap: dict[str, bpy.types.Object]) -> dict[str, Any]:
    missing: list[str] = []
    pos_errors: list[dict[str, Any]] = []
    max_err_mm = 0.0

    for jname, jdef in spec["joints"].items():
        obj = jmap.get(jname)
        if obj is None:
            missing.append(jname)
            continue
        actual_g = blender_to_gltf_pos(obj.matrix_world.translation)
        expected_g = jdef["world_pos_gltf"]
        err_m = math.sqrt(sum((actual_g[i] - expected_g[i]) ** 2 for i in range(3)))
        err_mm = err_m * 1000.0
        if err_mm > max_err_mm:
            max_err_mm = err_mm
        if err_mm > 1.0:
            pos_errors.append(
                {
                    "joint": jname,
                    "part": jdef["part"],
                    "expected_gltf": expected_g,
                    "actual_gltf": [round(v, 5) for v in actual_g],
                    "error_mm": round(err_mm, 3),
                }
            )

    return {
        "total_expected": len(spec["joints"]),
        "found": len(spec["joints"]) - len(missing),
        "missing": missing,
        "max_position_error_mm": round(max_err_mm, 3),
        "tolerance_mm": 1.0,
        "position_violations": pos_errors,
        "pass": len(missing) == 0 and len(pos_errors) == 0,
    }


def apply_cross_part_parenting(jmap: dict[str, bpy.types.Object]) -> None:
    bpy.context.view_layer.update()
    links = [
        ("JNT_FRONT_SPINE_ATTACH", "JNT_SPINE_FRONT_EXTEND"),
        ("JNT_REAR_SPINE_ATTACH", "JNT_SPINE_REAR_EXTEND"),
        ("JNT_POWERTRAIN_ATTACH", "JNT_CHASSIS_ROOT"),
        ("JNT_ERGO_ATTACH", "JNT_CHASSIS_ROOT"),
        ("JNT_ARMOR_ATTACH", "JNT_CHASSIS_ROOT"),
        ("JNT_WEAPONS_ATTACH", "JNT_CHASSIS_ROOT"),
    ]
    for child_name, parent_name in links:
        ch = jmap.get(child_name)
        pa = jmap.get(parent_name)
        if ch is not None and pa is not None:
            wm = ch.matrix_world.copy()
            ch.parent = pa
            ch.matrix_parent_inverse = pa.matrix_world.inverted()
            ch.matrix_world = wm
    bpy.context.view_layer.update()


def cache_rest_transforms(jmap: dict[str, bpy.types.Object]) -> dict[str, tuple[Vector, Quaternion]]:
    rest: dict[str, tuple[Vector, Quaternion]] = {}
    for name, obj in jmap.items():
        obj.rotation_mode = "QUATERNION"
        rest[name] = (obj.location.copy(), obj.rotation_quaternion.copy())
    return rest


def pose_mode(
    mode_id: str,
    spec: dict[str, Any],
    jmap: dict[str, bpy.types.Object],
    rest: dict[str, tuple[Vector, Quaternion]],
) -> None:
    for name, (loc, quat) in rest.items():
        obj = jmap[name]
        obj.location = loc.copy()
        obj.rotation_quaternion = quat.copy()
    bpy.context.view_layer.update()

    # Apply joints in topological order (parents before children) so axis_local uses rest parent frame
    ordered = list(spec["joints"].items())
    for jname, jdef in ordered:
        obj = jmap.get(jname)
        if obj is None:
            continue
        val = float(jdef["targets"].get(mode_id, 0.0))
        if abs(val) < 1e-7:
            continue
        jtype = jdef["type"]
        axis_b = gltf_to_blender_dir(jdef["axis"])
        if obj.parent is not None:
            p_rot = obj.parent.matrix_world.to_3x3().normalized()
            axis_local = (p_rot.inverted() @ axis_b).normalized()
        else:
            axis_local = axis_b

        loc0, quat0 = rest[jname]
        if jtype == "prismatic":
            obj.location = loc0 + axis_local * val
        elif jtype in ("revolute", "continuous_revolute"):
            q_delta = Quaternion(axis_local, math.radians(val))
            obj.rotation_quaternion = q_delta @ quat0
        bpy.context.view_layer.update()


def main() -> None:
    datums = load_datums()
    spec = load_transformation_spec()
    imported = import_all_parts()
    jmap = find_joint_map()

    joint_report = validate_joints(spec, jmap)

    front_min_y = exact_vertex_min_y_gltf(imported["front_assembly"])
    rear_min_y = exact_vertex_min_y_gltf(imported["rear_powertrain"])
    chassis_min_y = exact_vertex_min_y_gltf(imported["chassis"])

    ground_report = {
        "front_tire_min_y_m": front_min_y,
        "rear_tire_min_y_m": rear_min_y,
        "chassis_belly_min_y_m": chassis_min_y,
        "front_contact_pass": abs(front_min_y) <= 0.002,
        "rear_contact_pass": abs(rear_min_y) <= 0.002,
        "belly_clearance_pass": chassis_min_y >= 0.188,
    }

    apply_cross_part_parenting(jmap)
    rest = cache_rest_transforms(jmap)
    all_roots = [o for o in bpy.data.objects if o.parent is None]

    mode_reports: dict[str, Any] = {}
    all_modes_grounded = True
    for mode_id in ("cruise", "pursuit", "combat", "crab_strafe"):
        pose_mode(mode_id, spec, jmap, rest)
        full_aabb = world_aabb_gltf(bpy.data.objects)
        f_y = exact_vertex_min_y_gltf(imported["front_assembly"])
        r_y = exact_vertex_min_y_gltf(imported["rear_powertrain"])
        grounded = abs(f_y) <= 0.0025 and abs(r_y) <= 0.0025
        if not grounded:
            all_modes_grounded = False
        render_path = render_review_sheet(
            f"full_assembly_{mode_id}",
            all_roots,
            out_dir=RENDERS_OUT_DIR,
            tile_w=640,
            tile_h=360,
            samples=28,
        )
        thumb_path = render_mode_thumbnail(
            mode_id,
            all_roots,
            out_dir=THUMBS_OUT_DIR,
            width=384,
            height=192,
            samples=20,
        )
        mode_reports[mode_id] = {
            "full_aabb_gltf": full_aabb,
            "front_min_y_m": f_y,
            "rear_min_y_m": r_y,
            "grounded_pass": grounded,
            "render_sheet": str(render_path.relative_to(REPO_ROOT)),
            "thumbnail": str(thumb_path.relative_to(REPO_ROOT)),
        }
        print(
            f"[MODE {mode_id.upper()}] size={full_aabb['size']} "
            f"front_y={f_y:.5f} rear_y={r_y:.5f} grounded={grounded} -> {render_path.name}, {thumb_path.name}",
            flush=True,
        )

    part_stats = {}
    total_tris = 0
    total_batched_meshes = 0
    for pid in PART_FILES:
        mpath = MODELS_OUT_DIR / f"{pid}.manifest.json"
        if mpath.exists():
            m = json.loads(mpath.read_text(encoding="utf-8"))
            part_stats[pid] = {
                "tris": m.get("total_tris", 0),
                "meshes": m.get("mesh_count", 0),
                "unbatched_meshes": m.get("unbatched_mesh_count", m.get("mesh_count", 0)),
                "glb_kb": round(m.get("glb_size_bytes", 0) / 1024.0, 1),
                "joints": len(m.get("joints", {})),
            }
            total_tris += m.get("total_tris", 0)
            total_batched_meshes += m.get("mesh_count", 0)

    report = {
        "schema_version": datums.get("schema_version", "1.1.0"),
        "total_vehicle_tris": total_tris,
        "total_batched_meshes": total_batched_meshes,
        "parts": part_stats,
        "joint_validation": joint_report,
        "ground_contact": ground_report,
        "all_modes_grounded": all_modes_grounded,
        "modes": mode_reports,
        "overall_pass": (
            joint_report["pass"]
            and ground_report["front_contact_pass"]
            and ground_report["rear_contact_pass"]
            and ground_report["belly_clearance_pass"]
            and all_modes_grounded
        ),
    }

    out_path = MODELS_OUT_DIR / "assembly_validation.json"
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"\n[ASSEMBLY VALIDATION] overall_pass={report['overall_pass']} "
        f"total_tris={total_tris} batched_meshes={total_batched_meshes} saved={out_path}"
    )
    if not joint_report["pass"]:
        print("  MISSING JOINTS:", joint_report["missing"])
        print("  POS VIOLATIONS:", joint_report["position_violations"])


if __name__ == "__main__":
    main()
