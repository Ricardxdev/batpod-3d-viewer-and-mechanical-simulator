"""Agent B1 — Batpod MK-IV Main Chassis, Telescoping Spine & Subframe Builder (Blender 5.3).

Generates:
  - public/models/chassis.glb
  - public/models/chassis.manifest.json
  - docs/renders/chassis.png

All coordinates are loaded from specs/datums.json & specs/transformation.json and converted via
modeling.common.coords (canonical glTF: Y-up, +Z forward, +X rider-left).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

from modeling.common.coords import (
    blender_to_gltf_pos,
    clear_scene,
    ensure_collection,
    gltf_to_blender_pos,
    link_to_collection,
    load_datums,
    load_transformation_spec,
    make_joint_empty,
    rotation_between_vectors,
)
from modeling.common.export_utils import (
    collect_hierarchy,
    export_part_glb_and_manifest,
    render_review_sheet,
)
from modeling.common.hardware import (
    create_box,
    create_braided_hose,
    create_clevis_ear_pair,
    create_cylinder_between,
    create_extruded_profile_xz,
    create_extruded_profile_yz,
    create_hex_bolt,
    create_hydraulic_actuator_static,
    create_tube_between,
    finish_hard_surface,
)
from modeling.common.materials import assign_material, get_all_materials


def _signed_area_2d(pts: Sequence[tuple[float, float]]) -> float:
    n = len(pts)
    return 0.5 * sum(
        pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1]
        for i in range(n)
    )


def _offset_poly_2d(
    pts_ccw: Sequence[tuple[float, float]],
    dist: float,
) -> list[tuple[float, float]]:
    """Offset a CCW 2D polygon inward by positive `dist` (outward by negative `dist`)."""
    n = len(pts_ccw)
    out: list[tuple[float, float]] = []
    for i in range(n):
        p_prev = Vector(pts_ccw[(i - 1) % n])
        p_curr = Vector(pts_ccw[i])
        p_next = Vector(pts_ccw[(i + 1) % n])
        e1 = (p_curr - p_prev).normalized()
        e2 = (p_next - p_curr).normalized()
        n1 = Vector((-e1.y, e1.x))
        n2 = Vector((-e2.y, e2.x))
        bis = n1 + n2
        bis = n1 if bis.length < 1e-6 else bis.normalized()
        denom = max(bis.dot(n1), 0.35)
        p_off = p_curr + bis * (dist / denom)
        out.append((float(p_off.x), float(p_off.y)))
    return out


def _create_chamfered_perforated_plate_yz(
    name: str,
    outer_zy: Sequence[tuple[float, float]],
    holes_zy: Sequence[Sequence[tuple[float, float]]],
    x_center: float,
    x_thickness: float,
    mat: str,
    parent: bpy.types.Object | None,
    coll: bpy.types.Collection,
    bevel: float = 0.0024,
) -> bpy.types.Object:
    """Build a watertight, zero-sliver extruded YZ plate with CNC lightening pockets and
    explicit 3-segment circular chamfered rims around BOTH the outer contour and every pocket.
    Guarantees 0 degenerate triangles and mirror-flat carbon side faces with zero shading streaks.
    """
    outer = list(outer_zy) if _signed_area_2d(outer_zy) > 0.0 else list(reversed(outer_zy))
    holes = [
        list(h) if _signed_area_2d(h) > 0.0 else list(reversed(h))
        for h in holes_zy
    ]

    half_x = x_thickness * 0.5
    b = min(bevel, half_x * 0.35)
    # 3-segment circular chamfer arc (0, 30, 60, 90 deg -> <=30 deg step across every edge)
    s30 = b * (1.0 - math.cos(math.radians(30.0)))  # 0.134 * b
    c30 = b * (1.0 - math.sin(math.radians(30.0)))  # 0.500 * b
    prof = [
        (-half_x, b),
        (-half_x + s30, c30),
        (-half_x + c30, s30),
        (-half_x + b, 0.0),
        (half_x - b, 0.0),
        (half_x - c30, s30),
        (half_x - s30, c30),
        (half_x, b),
    ]

    bm = bmesh.new()

    def _build_loop_wall(
        poly_ccw: Sequence[tuple[float, float]],
        is_hole: bool,
    ) -> tuple[list[bmesh.types.BMVert], list[bmesh.types.BMVert], list[tuple[float, float]]]:
        sign = -1.0 if is_hole else 1.0
        rings: list[list[bmesh.types.BMVert]] = []
        for dx, d_in in prof:
            p2d = _offset_poly_2d(poly_ccw, sign * d_in) if abs(d_in) > 1e-9 else list(poly_ccw)
            rings.append([bm.verts.new((x_center + dx, -z_g, y_g)) for (z_g, y_g) in p2d])
        n = len(poly_ccw)
        mid_wall_idx = 3
        for r_i in range(len(rings) - 1):
            r0 = rings[r_i]
            r1 = rings[r_i + 1]
            for i in range(n):
                j = (i + 1) % n
                verts_q = (r0[j], r0[i], r1[i], r1[j]) if is_hole else (r0[i], r0[j], r1[j], r1[i])
                f = bm.faces.new(verts_q)
                f.smooth = (r_i != mid_wall_idx)
        return rings[0], rings[-1], _offset_poly_2d(poly_ccw, sign * b)

    out_neg, out_pos, out_2d = _build_loop_wall(outer, is_hole=False)
    hole_negs: list[list[bmesh.types.BMVert]] = []
    hole_poss: list[list[bmesh.types.BMVert]] = []
    holes_2d: list[list[tuple[float, float]]] = []
    for h in holes:
        hn, hp, h2 = _build_loop_wall(h, is_hole=True)
        hole_negs.append(hn)
        hole_poss.append(hp)
        holes_2d.append(h2)

    # Tessellate planar front & back faces (outer CCW, holes CW)
    loops_2d = [[Vector((p[0], p[1])) for p in out_2d]]
    verts_neg_flat = list(out_neg)
    verts_pos_flat = list(out_pos)
    for hn, hp, h2 in zip(hole_negs, hole_poss, holes_2d):
        loops_2d.append([Vector((p[0], p[1])) for p in reversed(h2)])
        verts_neg_flat.extend(reversed(hn))
        verts_pos_flat.extend(reversed(hp))

    for i0, i1, i2 in tessellate_polygon(loops_2d):
        f_neg = bm.faces.new((verts_neg_flat[i0], verts_neg_flat[i2], verts_neg_flat[i1]))
        f_neg.smooth = False
        f_pos = bm.faces.new((verts_pos_flat[i0], verts_pos_flat[i1], verts_pos_flat[i2]))
        f_pos.smooth = False

    centroid = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / len(bm.verts)
    for v in bm.verts:
        v.co -= centroid
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Mark crisp mechanical edges (> 26 deg dihedral, e.g. polygon corners & flat-face seams)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(26.0):
            e.smooth = False

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, coll)
    assign_material(obj, mat)
    wm = Matrix.Translation(centroid)
    if parent is not None:
        bpy.context.view_layer.update()
        obj.parent = parent
        obj.matrix_basis = parent.matrix_world.inverted() @ wm
    else:
        obj.matrix_world = wm

    wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
    wn.mode = "FACE_AREA"
    wn.weight = 100
    wn.keep_sharp = True
    bpy.context.view_layer.update()
    return obj


def _create_swept_arch_beam(
    name: str,
    stations_gltf: Sequence[Sequence[float]],
    width_inplane: float,
    thickness_z: float,
    mat: str,
    parent: bpy.types.Object | None,
    coll: bpy.types.Collection,
    bevel: float = 0.002,
) -> bpy.types.Object:
    """Create a smooth multi-station bent/curved rectangular structural portal arch beam
    swept through 3D glTF centerline stations with mitered non-pinching cross-sections.
    """
    pts_b = [gltf_to_blender_pos(p) for p in stations_gltf]
    n_st = len(pts_b)
    if n_st < 2:
        raise ValueError(f"Swept arch '{name}' requires at least 2 stations")

    hw_n = width_inplane * 0.5
    hw_z = thickness_z * 0.5
    z_ref = Vector((0.0, -1.0, 0.0))  # glTF +Z in Blender coords

    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []
    for i, pt in enumerate(pts_b):
        if i == 0:
            tang = (pts_b[1] - pts_b[0]).normalized()
            miter_scale = 1.0
        elif i == n_st - 1:
            tang = (pts_b[-1] - pts_b[-2]).normalized()
            miter_scale = 1.0
        else:
            t_in = (pts_b[i] - pts_b[i - 1]).normalized()
            t_out = (pts_b[i + 1] - pts_b[i]).normalized()
            tang = (t_in + t_out)
            tang = t_in if tang.length < 1e-6 else tang.normalized()
            miter_scale = 1.0 / max(t_in.dot(tang), 0.72)

        # u_z stays closely aligned to glTF +Z (orthogonalized to tangent)
        u_z = z_ref - tang * z_ref.dot(tang)
        if u_z.length < 1e-6:
            u_z = Vector((1.0, 0.0, 0.0))
        else:
            u_z.normalize()
        u_n = u_z.cross(tang).normalized()

        rn = hw_n * miter_scale
        rz = hw_z
        ring = [
            bm.verts.new(pt - u_n * rn - u_z * rz),
            bm.verts.new(pt + u_n * rn - u_z * rz),
            bm.verts.new(pt + u_n * rn + u_z * rz),
            bm.verts.new(pt - u_n * rn + u_z * rz),
        ]
        rings.append(ring)

    for s_i in range(n_st - 1):
        r0 = rings[s_i]
        r1 = rings[s_i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    centroid = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / len(bm.verts)
    for v in bm.verts:
        v.co -= centroid
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, coll)
    assign_material(obj, mat)
    wm = Matrix.Translation(centroid)
    if parent is not None:
        bpy.context.view_layer.update()
        obj.parent = parent
        obj.matrix_basis = parent.matrix_world.inverted() @ wm
    else:
        obj.matrix_world = wm

    finish_hard_surface(
        obj,
        bevel_width=min(bevel, min(width_inplane, thickness_z) * 0.22),
        bevel_segments=2,
        angle_limit_deg=30.0,
    )
    bpy.context.view_layer.update()
    return obj


def _create_chamfered_beam_z(
    name: str,
    x_center: float,
    y_center: float,
    z_min: float,
    z_max: float,
    width_x: float,
    height_y: float,
    chamfer: float,
    mat: str,
    parent: bpy.types.Object | None,
    coll: bpy.types.Collection,
    bevel: float = 0.002,
) -> bpy.types.Object:
    """Build an octagonal chamfered structural box-beam running along canonical +Z."""
    hw = width_x * 0.5
    hh = height_y * 0.5
    c = min(chamfer, hw * 0.45, hh * 0.45)

    # 8-vertex cross-section in (x_gltf, y_gltf)
    ring_xy = [
        (x_center - hw + c, y_center - hh),
        (x_center + hw - c, y_center - hh),
        (x_center + hw, y_center - hh + c),
        (x_center + hw, y_center + hh - c),
        (x_center + hw - c, y_center + hh),
        (x_center - hw + c, y_center + hh),
        (x_center - hw, y_center + hh - c),
        (x_center - hw, y_center - hh + c),
    ]

    bm = bmesh.new()
    v_back = [bm.verts.new((x, -z_min, y)) for (x, y) in ring_xy]
    v_front = [bm.verts.new((x, -z_max, y)) for (x, y) in ring_xy]

    n = len(ring_xy)
    bm.faces.new(list(reversed(v_back)))
    bm.faces.new(v_front)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_back[i], v_back[j], v_front[j], v_front[i]))

    centroid = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / len(bm.verts)
    for v in bm.verts:
        v.co -= centroid
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, coll)
    assign_material(obj, mat)
    wm = Matrix.Translation(centroid)
    if parent is not None:
        bpy.context.view_layer.update()
        obj.parent = parent
        obj.matrix_basis = parent.matrix_world.inverted() @ wm
    else:
        obj.matrix_world = wm

    finish_hard_surface(obj, bevel_width=bevel, bevel_segments=2, angle_limit_deg=30.0)
    bpy.context.view_layer.update()
    return obj


def _create_strake_prism(
    name: str,
    p1_gltf: Sequence[float],
    p2_gltf: Sequence[float],
    width_x: float,
    thickness_n: float,
    mat: str,
    parent: bpy.types.Object | None,
    coll: bpy.types.Collection,
    bevel: float = 0.002,
) -> bpy.types.Object:
    """Create a rectangular structural strut spanning glTF p1 -> p2 with width along X
    and thickness perpendicular to the span in the YZ/transverse plane.
    """
    b1 = gltf_to_blender_pos(p1_gltf)
    b2 = gltf_to_blender_pos(p2_gltf)
    delta = b2 - b1
    length = delta.length
    if length < 1e-6:
        raise ValueError(f"Strut '{name}' has zero length")

    mid = 0.5 * (b1 + b2)
    z_axis = delta.normalized()
    # Choose local X close to world X unless parallel
    ref_x = Vector((1.0, 0.0, 0.0))
    if abs(z_axis.dot(ref_x)) > 0.95:
        ref_x = Vector((0.0, 1.0, 0.0))
    y_axis = z_axis.cross(ref_x).normalized()
    x_axis = y_axis.cross(z_axis).normalized()

    rot = Matrix(
        (
            (x_axis.x, y_axis.x, z_axis.x, 0.0),
            (x_axis.y, y_axis.y, z_axis.y, 0.0),
            (x_axis.z, y_axis.z, z_axis.z, 0.0),
            (0.0, 0.0, 0.0, 1.0),
        )
    )
    wm = Matrix.Translation(mid) @ rot

    bm = bmesh.new()
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Diagonal((width_x, thickness_n, length, 1.0)),
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, coll)
    assign_material(obj, mat)
    if parent is not None:
        bpy.context.view_layer.update()
        obj.parent = parent
        obj.matrix_basis = parent.matrix_world.inverted() @ wm
    else:
        obj.matrix_world = wm

    finish_hard_surface(
        obj,
        bevel_width=min(bevel, min(width_x, thickness_n) * 0.22),
        bevel_segments=2,
    )
    bpy.context.view_layer.update()
    return obj


def _build_joint_and_datum_hierarchy(
    datums: dict[str, list[float]],
    joints_spec: dict[str, Any],
    coll: bpy.types.Collection,
) -> dict[str, bpy.types.Object]:
    """Create the exact JNT_* and reference DATUM_* hierarchy."""
    jnt_root = make_joint_empty(
        "JNT_CHASSIS_ROOT",
        joints_spec["JNT_CHASSIS_ROOT"]["world_pos_gltf"],
        parent=None,
        coll=coll,
        joint_meta=joints_spec["JNT_CHASSIS_ROOT"],
        display_size=0.09,
    )
    jnt_front = make_joint_empty(
        "JNT_SPINE_FRONT_EXTEND",
        datums["DATUM_SPINE_FRONT_RAIL_BASE"],
        parent=jnt_root,
        coll=coll,
        joint_meta=joints_spec["JNT_SPINE_FRONT_EXTEND"],
        display_size=0.075,
    )
    jnt_rear = make_joint_empty(
        "JNT_SPINE_REAR_EXTEND",
        datums["DATUM_SPINE_REAR_RAIL_BASE"],
        parent=jnt_root,
        coll=coll,
        joint_meta=joints_spec["JNT_SPINE_REAR_EXTEND"],
        display_size=0.075,
    )

    # Reference DATUM_* empties parented to their exact structural carrier
    root_datums = [
        "DATUM_CHASSIS_CORE_CENTER",
        "DATUM_POWERTRAIN_MOUNT",
        "DATUM_SADDLE_PIVOT_FRONT",
        "DATUM_SADDLE_PIVOT_REAR",
        "DATUM_WEAPON_BAY_MOUNT_L",
        "DATUM_WEAPON_BAY_MOUNT_R",
        "DATUM_FOOTPEG_L",
        "DATUM_FOOTPEG_R",
        "DATUM_SPINE_FRONT_HYD_BASE_L",
        "DATUM_SPINE_FRONT_HYD_BASE_R",
        "DATUM_SPINE_REAR_HYD_BASE",
    ]
    for dname in root_datums:
        make_joint_empty(dname, datums[dname], parent=jnt_root, coll=coll, display_size=0.032)

    front_datums = [
        "DATUM_SPINE_FRONT_RAIL_BASE",
        "DATUM_STEERING_HEAD_TOP",
        "DATUM_STEERING_HEAD_BOT",
        "DATUM_SPINE_FRONT_HYD_ROD_L",
        "DATUM_SPINE_FRONT_HYD_ROD_R",
    ]
    for dname in front_datums:
        make_joint_empty(dname, datums[dname], parent=jnt_front, coll=coll, display_size=0.032)

    rear_datums = [
        "DATUM_SPINE_REAR_RAIL_BASE",
        "DATUM_REAR_SWINGARM_PIVOT_L",
        "DATUM_REAR_SWINGARM_PIVOT_R",
        "DATUM_REAR_SHOCK_UPPER",
        "DATUM_SPINE_REAR_HYD_ROD",
    ]
    for dname in rear_datums:
        make_joint_empty(dname, datums[dname], parent=jnt_rear, coll=coll, display_size=0.032)

    return {
        "root": jnt_root,
        "front": jnt_front,
        "rear": jnt_rear,
    }


def _build_side_spar_trusses(
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
) -> None:
    """Build sculpted twin CNC carbon-titanium side-spar truss plates with boolean
    weight-reduction lightening pockets, recessed reinforcement ribs, cyan telemetry bars,
    and perimeter M8 hex bolts.
    """
    # Aggressive stealth side-spar profile strictly obeying:
    #   - belly y >= 0.194 m (>= 0.190 spec)
    #   - lower prow below y=0.48 stays z <= 0.535 m (<= 0.560 spec)
    #   - fixed front bulkhead z <= 0.545 m (<= 0.620 spec)
    #   - rear guideway exit at z = -0.375 m (clears rear swingarm clevis at z = -0.44)
    spar_profile_zy = [
        (-0.330, 0.198),
        (0.415, 0.198),
        (0.505, 0.315),
        (0.535, 0.465),
        (0.535, 0.615),
        (0.495, 0.695),
        (0.365, 0.680),
        (0.285, 0.642),
        (0.060, 0.635),
        (-0.220, 0.618),
        (-0.368, 0.565),
        (-0.375, 0.425),
        (-0.325, 0.325),
        (-0.415, 0.242),
    ]

    # 4 CNC angular lightening pockets per side spar (keep robust >=22 mm truss chords)
    pockets_zy = [
        # 1. Forward battery / reactor inspection truss window (reveals fins & copper busbars)
        [
            (0.145, 0.258),
            (0.390, 0.258),
            (0.445, 0.340),
            (0.425, 0.438),
            (0.165, 0.438),
        ],
        # 2. Upper-forward hydraulic actuator bay slot (reveals front hyd barrel & copper gland)
        [
            (0.095, 0.518),
            (0.325, 0.518),
            (0.335, 0.592),
            (0.115, 0.596),
        ],
        # 3. Mid-chassis powertrain bay triangular truss window
        [
            (-0.145, 0.268),
            (0.075, 0.268),
            (0.065, 0.445),
            (-0.115, 0.435),
        ],
        # 4. Aft-upper rear telescoping rail inspection window (above footpeg bracket, reveals inner Ti rail!)
        [
            (-0.330, 0.445),
            (-0.192, 0.445),
            (-0.192, 0.556),
            (-0.330, 0.516),
        ],
    ]

    for tag, sign in (("L", 1.0), ("R", -1.0)):
        x_mid = sign * 0.172  # spans |x| = 0.156 .. 0.188
        # Direct zero-sliver chamfered perforated plate (R1 P1-4: 0 degenerate tris, crisp bevel rims)
        _create_chamfered_perforated_plate_yz(
            f"Chassis_SideSparPlate_{tag}",
            outer_zy=spar_profile_zy,
            holes_zy=pockets_zy,
            x_center=x_mid,
            x_thickness=0.032,
            mat="MAT_CARBON_MATTE",
            parent=parent,
            coll=coll,
            bevel=0.0024,
        )

        # Sculpted machined titanium outer stiffening rails along upper & lower spar chords
        upper_rail_zy = [
            (-0.355, 0.556),
            (-0.215, 0.606),
            (0.060, 0.622),
            (0.285, 0.628),
            (0.365, 0.666),
            (0.488, 0.680),
            (0.482, 0.654),
            (0.358, 0.640),
            (0.280, 0.606),
            (0.060, 0.600),
            (-0.215, 0.582),
            (-0.355, 0.532),
        ]
        create_extruded_profile_yz(
            f"Chassis_SparUpperTiRail_{tag}",
            upper_rail_zy,
            x_center=sign * 0.195,
            x_thickness=0.016,
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0022,
        )

        lower_rail_zy = [
            (-0.335, 0.204),
            (0.410, 0.204),
            (0.488, 0.308),
            (0.466, 0.320),
            (0.398, 0.232),
            (-0.320, 0.232),
        ]
        create_extruded_profile_yz(
            f"Chassis_SparLowerTiRail_{tag}",
            lower_rail_zy,
            x_center=sign * 0.194,
            x_thickness=0.014,
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.002,
        )

        # Diagonal billet titanium truss ribs separating the CNC pockets
        diag_ribs = [
            ((sign * 0.194, 0.235, 0.115), (sign * 0.194, 0.495, 0.105)),
            ((sign * 0.194, 0.455, 0.105), (sign * 0.194, 0.605, 0.055)),
            ((sign * 0.194, 0.235, -0.165), (sign * 0.194, 0.580, -0.155)),
            ((sign * 0.194, 0.320, 0.465), (sign * 0.194, 0.650, 0.455)),
        ]
        for r_i, (p1, p2) in enumerate(diag_ribs):
            _create_strake_prism(
                f"Chassis_SparRib_{tag}_{r_i}",
                p1,
                p2,
                width_x=0.014,
                thickness_n=0.024,
                mat="MAT_TITANIUM_MACHINED",
                parent=parent,
                coll=coll,
                bevel=0.002,
            )

        # Recessed dark anodized diagnostic bezel + glowing cyan WayneTech status strip
        create_box(
            f"Chassis_DiagBezel_{tag}",
            size_gltf=(0.008, 0.016, 0.210),
            center_gltf=(sign * 0.203, 0.614, 0.145),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=parent,
            coll=coll,
            bevel=0.0014,
        )
        create_box(
            f"Chassis_DiagStripCyan_{tag}",
            size_gltf=(0.004, 0.005, 0.186),
            center_gltf=(sign * 0.206, 0.614, 0.145),
            mat="MAT_EMISSIVE_CYAN",
            parent=parent,
            coll=coll,
            bevel=0.0005,
        )

        # Perimeter M8 hex bolts along upper/lower titanium rails and vertical pillars
        bolt_coords_zy = [
            (0.465, 0.665),
            (0.360, 0.652),
            (0.245, 0.616),
            (0.110, 0.612),
            (-0.040, 0.606),
            (-0.195, 0.595),
            (-0.335, 0.548),
            (0.385, 0.218),
            (0.250, 0.218),
            (0.110, 0.218),
            (-0.040, 0.218),
            (-0.180, 0.218),
            (-0.310, 0.218),
            (0.460, 0.480),
            (0.110, 0.365),
            (-0.160, 0.390),
        ]
        for b_i, (bz, by) in enumerate(bolt_coords_zy):
            # R1 P0-1: Upper Ti rail outer face is |x|=0.203 (seat 0.202);
            # lower Ti rail & diagonal ribs outer face is |x|=0.201 (seat 0.200 -> 1.0 mm embed).
            x_seat = 0.202 if b_i < 7 else 0.200
            create_hex_bolt(
                f"Chassis_SparBolt_{tag}_{b_i:02d}",
                pos_gltf=(sign * x_seat, by, bz),
                normal_gltf=(sign, 0.0, 0.0),
                radius=0.0068,
                height=0.0052,
                mat="MAT_FASTENER_STEEL",
                parent=parent,
                coll=coll,
            )


def _build_central_spine_and_guideways(
    datums: dict[str, list[float]],
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
) -> None:
    """Build the central monocoque upper spine box-beam with precision machined front and
    rear telescoping guideway housings, front/rear bolted wiper collars, saddle pivot
    clevises, and hydraulic base trunnion bulkheads.
    """
    # --- 1. FRONT TELESCOPING OUTER SPINE BOX-BEAM (z = 0.000 .. +0.360, centered y = 0.560) ---
    # Houses the 340 mm nested front inner titanium rail (width 0.096 m x height 0.102 m, y_max=0.611).
    # Top chord stays strictly y ∈ [0.617, 0.630] -> >= 6 mm gap above rail AND max Pursuit saddle room!
    create_box(
        "Chassis_SpineFrontTopChord",
        size_gltf=(0.132, 0.013, 0.368),
        center_gltf=(0.0, 0.6235, 0.180),
        mat="MAT_CARBON_MATTE",
        parent=parent,
        coll=coll,
        bevel=0.0024,
    )
    create_box(
        "Chassis_SpineFrontBotChord",
        size_gltf=(0.132, 0.020, 0.368),
        center_gltf=(0.0, 0.494, 0.180),
        mat="MAT_CARBON_MATTE",
        parent=parent,
        coll=coll,
        bevel=0.003,
    )

    # Machined titanium left & right linear-bearing guide walls (clear of front hyd cylinders at x=±0.085!)
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        create_box(
            f"Chassis_SpineFrontGuideWall_{tag}",
            size_gltf=(0.013, 0.114, 0.362),
            center_gltf=(sign * 0.0565, 0.560, 0.180),
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0018,
        )
        # External CNC stiffening ribs along the outer spine wall
        for rib_i, rz in enumerate((0.065, 0.145, 0.225, 0.305)):
            create_box(
                f"Chassis_SpineFrontWallRib_{tag}_{rib_i}",
                size_gltf=(0.006, 0.128, 0.016),
                center_gltf=(sign * 0.063, 0.560, rz),
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                parent=parent,
                coll=coll,
                bevel=0.0012,
            )

    # Heavy bolted Front Guideway Wiper / Locking Collar at DATUM_SPINE_FRONT_RAIL_BASE (z = 0.36)
    # 4-piece machined frame encircling the inner rail bore cleanly
    collar_z = datums["DATUM_SPINE_FRONT_RAIL_BASE"][2]  # 0.36
    collar_y = datums["DATUM_SPINE_FRONT_RAIL_BASE"][1]  # 0.56
    create_box(
        "Chassis_FrontGuideCollar_Top",
        size_gltf=(0.148, 0.024, 0.036),
        center_gltf=(0.0, collar_y + 0.068, collar_z - 0.004),
        mat="MAT_TITANIUM_MACHINED",
        parent=parent,
        coll=coll,
        bevel=0.0022,
    )
    create_box(
        "Chassis_FrontGuideCollar_Bot",
        size_gltf=(0.148, 0.022, 0.036),
        center_gltf=(0.0, collar_y - 0.066, collar_z - 0.004),
        mat="MAT_TITANIUM_MACHINED",
        parent=parent,
        coll=coll,
        bevel=0.0022,
    )
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        create_box(
            f"Chassis_FrontGuideCollar_Side_{tag}",
            size_gltf=(0.018, 0.118, 0.036),
            center_gltf=(sign * 0.059, collar_y, collar_z - 0.004),
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.002,
        )
        # Forward bulkhead bridges tying front collar solidly into the left & right side spars
        create_box(
            f"Chassis_FrontBulkheadBridge_{tag}",
            size_gltf=(0.095, 0.030, 0.044),
            center_gltf=(sign * 0.115, 0.630, 0.355),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=parent,
            coll=coll,
            bevel=0.0022,
        )
        create_box(
            f"Chassis_FrontLowerBulkheadBridge_{tag}",
            size_gltf=(0.095, 0.026, 0.044),
            center_gltf=(sign * 0.115, 0.492, 0.355),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=parent,
            coll=coll,
            bevel=0.0022,
        )
        # Front collar perimeter bolts (R1 P1-1: embedded 1.0 mm into front face collar_z+0.014)
        for by_off in (-0.064, 0.066):
            create_hex_bolt(
                f"Chassis_FrontCollarBolt_{tag}_{by_off:+.2f}",
                pos_gltf=(sign * 0.058, collar_y + by_off, collar_z + 0.013),
                normal_gltf=(0.0, 0.0, 1.0),
                radius=0.0055,
                height=0.0045,
                mat="MAT_FASTENER_STEEL",
                parent=parent,
                coll=coll,
            )

    # Subtle cyan telemetry lock bar atop front collar
    create_box(
        "Chassis_FrontCollarLockLED",
        size_gltf=(0.066, 0.004, 0.008),
        center_gltf=(0.0, collar_y + 0.081, collar_z - 0.004),
        mat="MAT_EMISSIVE_CYAN",
        parent=parent,
        coll=coll,
        bevel=0.0004,
    )

    # --- 2. CENTRAL SPINE DECK & REAR ARCH BRIDGE (z = -0.345 .. +0.080) ---
    # R1 P0-2: Underside strictly y >= 0.617 m for z >= 0.000 (>= 6 mm clear of SpineFront_InnerTiRail
    # y_max = 0.611 m across all extensions) and top deck flush <= 0.630 m for B4 Pursuit saddle!
    deck_profile_zy = [
        (-0.345, 0.562),
        (-0.260, 0.600),
        (-0.080, 0.618),
        (0.000, 0.629),
        (0.080, 0.630),
        (0.080, 0.618),
        (0.000, 0.617),
        (-0.080, 0.592),
        (-0.260, 0.574),
        (-0.345, 0.538),
    ]
    create_extruded_profile_yz(
        "Chassis_MidRearSpineDeck",
        deck_profile_zy,
        x_center=0.0,
        x_thickness=0.175,
        mat="MAT_CARBON_MATTE",
        parent=parent,
        coll=coll,
        bevel=0.0024,
    )

    # Lateral upper bridge gussets tying central deck cleanly into Left & Right side spars
    spine_flange_zy = [
        (-0.335, 0.566),
        (-0.260, 0.602),
        (-0.080, 0.620),
        (0.000, 0.631),
        (0.080, 0.632),
        (0.350, 0.632),
        (0.350, 0.621),
        (0.080, 0.621),
        (0.000, 0.620),
        (-0.080, 0.609),
        (-0.260, 0.591),
        (-0.335, 0.555),
    ]
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        # Machined titanium upper spine flange rail hugging the exact sloped spine crown
        create_extruded_profile_yz(
            f"Chassis_SpineDeckTiFlange_{tag}",
            spine_flange_zy,
            x_center=sign * 0.068,
            x_thickness=0.016,
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0016,
        )
        for gz, gy in ((0.02, 0.612), (-0.14, 0.598), (-0.29, 0.575)):
            create_box(
                f"Chassis_UpperCrossRib_{tag}_{gz:+.2f}",
                size_gltf=(0.080, 0.026, 0.036),
                center_gltf=(sign * 0.122, gy, gz),
                mat="MAT_TITANIUM_MACHINED",
                parent=parent,
                coll=coll,
                bevel=0.002,
            )

    # --- 3. BOLTED SADDLE PIVOT CLEVIS MOUNTS (exact datums!) ---
    p_sad_f = datums["DATUM_SADDLE_PIVOT_FRONT"]  # [0.0, 0.67, 0.06]
    create_box(
        "Chassis_SaddleFrontBasePlate",
        size_gltf=(0.096, 0.018, 0.072),
        center_gltf=(p_sad_f[0], p_sad_f[1] - 0.034, p_sad_f[2]),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=parent,
        coll=coll,
        bevel=0.002,
    )
    create_clevis_ear_pair(
        "Chassis_SaddlePivotFront",
        pivot_gltf=p_sad_f,
        pin_axis_gltf=(1.0, 0.0, 0.0),
        arm_dir_gltf=(0.0, -1.0, 0.0),
        inner_gap=0.036,
        ear_thickness=0.013,
        ear_radius=0.019,
        arm_length=0.028,
        pin_radius=0.0085,
        mat_body="MAT_TITANIUM_MACHINED",
        mat_pin="MAT_STEEL_CHROME_ROD",
        parent=parent,
        coll=coll,
    )
    for sx in (-0.038, 0.038):
        for sz in (-0.024, 0.024):
            create_hex_bolt(
                f"Chassis_SaddleFrontBolt_{sx:+.2f}_{sz:+.2f}",
                pos_gltf=(p_sad_f[0] + sx, p_sad_f[1] - 0.026, p_sad_f[2] + sz),
                normal_gltf=(0.0, 1.0, 0.0),
                radius=0.0048,
                height=0.004,
                mat="MAT_FASTENER_STEEL",
                parent=parent,
                coll=coll,
            )

    p_sad_r = datums["DATUM_SADDLE_PIVOT_REAR"]  # [0.0, 0.64, -0.26]
    create_box(
        "Chassis_SaddleRearBasePlate",
        size_gltf=(0.096, 0.016, 0.072),
        center_gltf=(p_sad_r[0], p_sad_r[1] - 0.036, p_sad_r[2]),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=parent,
        coll=coll,
        bevel=0.002,
    )
    create_clevis_ear_pair(
        "Chassis_SaddlePivotRear",
        pivot_gltf=p_sad_r,
        pin_axis_gltf=(1.0, 0.0, 0.0),
        arm_dir_gltf=(0.0, -1.0, 0.0),
        inner_gap=0.036,
        ear_thickness=0.013,
        ear_radius=0.019,
        arm_length=0.032,
        pin_radius=0.0085,
        mat_body="MAT_TITANIUM_MACHINED",
        mat_pin="MAT_STEEL_CHROME_ROD",
        parent=parent,
        coll=coll,
    )
    for sx in (-0.038, 0.038):
        for sz in (-0.024, 0.024):
            create_hex_bolt(
                f"Chassis_SaddleRearBolt_{sx:+.2f}_{sz:+.2f}",
                pos_gltf=(p_sad_r[0] + sx, p_sad_r[1] - 0.029, p_sad_r[2] + sz),
                normal_gltf=(0.0, 1.0, 0.0),
                radius=0.0048,
                height=0.004,
                mat="MAT_FASTENER_STEEL",
                parent=parent,
                coll=coll,
            )

    # --- 4. CENTRAL HYDRAULIC BASE TRUNNION BULKHEADS ---
    # Front bulkhead tying both front hyd bases [±0.085, 0.56, 0.02] & rear hyd base [0.0, 0.52, -0.06]
    create_box(
        "Chassis_CentralHydBulkhead",
        size_gltf=(0.308, 0.096, 0.036),
        center_gltf=(0.0, 0.556, -0.006),
        mat="MAT_TITANIUM_MACHINED",
        parent=parent,
        coll=coll,
        bevel=0.0028,
    )

    for tag, dkey in (("L", "DATUM_SPINE_FRONT_HYD_BASE_L"), ("R", "DATUM_SPINE_FRONT_HYD_BASE_R")):
        p_fb = datums[dkey]
        create_clevis_ear_pair(
            f"Chassis_FrontHydBaseClevis_{tag}",
            pivot_gltf=p_fb,
            pin_axis_gltf=(1.0, 0.0, 0.0),
            arm_dir_gltf=(0.0, 0.0, -1.0),
            inner_gap=0.032,
            ear_thickness=0.009,
            ear_radius=0.017,
            arm_length=0.026,
            pin_radius=0.007,
            mat_body="MAT_TITANIUM_MACHINED",
            mat_pin="MAT_STEEL_CHROME_ROD",
            parent=parent,
            coll=coll,
        )
        # Mid-barrel CNC saddle clamp ring supporting front hydraulic barrel
        create_tube_between(
            f"Chassis_FrontHydMidClamp_{tag}",
            (p_fb[0], p_fb[1], 0.205),
            (p_fb[0], p_fb[1], 0.228),
            outer_radius=0.0225,
            inner_radius=0.0172,
            mat="MAT_TITANIUM_MACHINED",
            segments=24,
            bevel=0.0012,
            parent=parent,
            coll=coll,
        )
        sign = 1.0 if tag == "L" else -1.0
        create_box(
            f"Chassis_FrontHydMidClampWeb_{tag}",
            size_gltf=(0.056, 0.020, 0.022),
            center_gltf=(sign * 0.130, p_fb[1], 0.2165),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=parent,
            coll=coll,
            bevel=0.0015,
        )

    # Rear hydraulic base clevis at DATUM_SPINE_REAR_HYD_BASE [0.0, 0.52, -0.06]
    p_rb = datums["DATUM_SPINE_REAR_HYD_BASE"]
    create_clevis_ear_pair(
        "Chassis_RearHydBaseClevis",
        pivot_gltf=p_rb,
        pin_axis_gltf=(1.0, 0.0, 0.0),
        arm_dir_gltf=(0.0, 0.25, 0.968),
        inner_gap=0.038,
        ear_thickness=0.011,
        ear_radius=0.021,
        arm_length=0.045,
        pin_radius=0.0085,
        mat_body="MAT_TITANIUM_MACHINED",
        mat_pin="MAT_STEEL_CHROME_ROD",
        parent=parent,
        coll=coll,
    )

    # --- 5. TWIN REAR TELESCOPING GUIDEWAY CHANNELS (z = -0.06 .. -0.365, x = ±0.125, y = 0.476) ---
    # Houses the 300 mm nested twin rear titanium rails while leaving the center clear for powertrain/thruster!
    rear_z_exit = datums["DATUM_SPINE_REAR_RAIL_BASE"][2]  # -0.36
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        # Top & bottom machined titanium linear-bearing channels integrated on inner spar wall
        create_box(
            f"Chassis_RearGuideTop_{tag}",
            size_gltf=(0.048, 0.016, 0.310),
            center_gltf=(sign * 0.130, 0.522, -0.210),
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0018,
        )
        create_box(
            f"Chassis_RearGuideBot_{tag}",
            size_gltf=(0.048, 0.016, 0.310),
            center_gltf=(sign * 0.130, 0.430, -0.210),
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0018,
        )
        create_box(
            f"Chassis_RearGuideInnerWall_{tag}",
            size_gltf=(0.012, 0.092, 0.310),
            center_gltf=(sign * 0.100, 0.476, -0.210),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=parent,
            coll=coll,
            bevel=0.0015,
        )
        # Bolted rear guideway exit wiper collar shifted forward to z = -0.352 (R1 P0-3 & P1-1)
        rear_collar_z = rear_z_exit + 0.008  # -0.352 -> rear face z = -0.366
        create_box(
            f"Chassis_RearGuideCollarTop_{tag}",
            size_gltf=(0.056, 0.020, 0.028),
            center_gltf=(sign * 0.128, 0.524, rear_collar_z),
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0018,
        )
        create_box(
            f"Chassis_RearGuideCollarBot_{tag}",
            size_gltf=(0.056, 0.020, 0.028),
            center_gltf=(sign * 0.128, 0.428, rear_collar_z),
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0018,
        )
        for by_c in (0.524, 0.428):
            create_hex_bolt(
                f"Chassis_RearCollarBolt_{tag}_{by_c:.3f}",
                pos_gltf=(sign * 0.128, by_c, rear_collar_z - 0.013),
                normal_gltf=(0.0, 0.0, -1.0),
                radius=0.0048,
                height=0.004,
                mat="MAT_FASTENER_STEEL",
                parent=parent,
                coll=coll,
            )


def _build_belly_skid_and_battery_core(
    datums: dict[str, list[float]],
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
) -> None:
    """Build the armored belly skid-plate (y >= 0.192 m), longitudinal cooling strakes,
    forward solid-state battery/reactor cell modules with copper busbars & CNC heat-sink fins,
    and open rear powertrain bay cradle with billet motor isolator mounts.
    """
    # --- 1. ARMORED BELLY SKID-PLATE (bottom strictly y = 0.192 >= 0.190 m) ---
    # Main flat belly keel + upward-swept front prow (clearing z<=0.56 below y=0.48) + flush rear diffuser tail
    skid_profile_zy = [
        (-0.462, 0.266),
        (-0.365, 0.192),
        (0.405, 0.192),
        (0.515, 0.320),
        (0.495, 0.336),
        (0.395, 0.218),
        (-0.355, 0.218),
        (-0.448, 0.282),
    ]
    create_extruded_profile_yz(
        "Chassis_BellySkidPlate",
        skid_profile_zy,
        x_center=0.0,
        x_thickness=0.324,
        mat="MAT_ARMOR_CERAMIC",
        parent=parent,
        coll=coll,
        bevel=0.003,
    )

    # Rear diffuser side-cheek gusset plates tying rear spar lower tail solidly to diffuser ramp
    rear_cheek_zy = [
        (-0.462, 0.266),
        (-0.355, 0.200),
        (-0.320, 0.220),
        (-0.335, 0.312),
        (-0.415, 0.282),
    ]
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        create_extruded_profile_yz(
            f"Chassis_RearDiffuserCheek_{tag}",
            rear_cheek_zy,
            x_center=sign * 0.160,
            x_thickness=0.018,
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0018,
        )

    # Faceted Stealth V-Prow Front Nose-Keel Armor (narrowed in X + angled deflector louvers for ±28 deg steer)
    # Built as a sculpted tapered V-plow cross-section extruded vertically over y = 0.295 .. 0.466
    prow_plan_xz = [
        (-0.118, 0.452),
        (-0.088, 0.515),
        (0.0, 0.538),
        (0.088, 0.515),
        (0.118, 0.452),
        (0.084, 0.442),
        (0.0, 0.486),
        (-0.084, 0.442),
    ]
    create_extruded_profile_xz(
        "Chassis_FrontKeelStealthProw",
        prow_plan_xz,
        y_center=0.388,
        y_thickness=0.148,
        mat="MAT_ARMOR_CERAMIC",
        parent=parent,
        coll=coll,
        bevel=0.0028,
    )
    # Central machined titanium keel splitter spine + 4 angled cooling intake louver slats across the prow
    create_box(
        "Chassis_FrontProwTiRidge",
        size_gltf=(0.018, 0.162, 0.022),
        center_gltf=(0.0, 0.388, 0.532),
        mat="MAT_TITANIUM_MACHINED",
        parent=parent,
        coll=coll,
        bevel=0.002,
    )
    for l_i, ly in enumerate((0.335, 0.368, 0.401, 0.434)):
        for tag, sign in (("L", 1.0), ("R", -1.0)):
            _create_strake_prism(
                f"Chassis_FrontProwLouver_{tag}_{l_i}",
                (sign * 0.014, ly, 0.534),
                (sign * 0.094, ly - 0.006, 0.506),
                width_x=0.014,
                thickness_n=0.009,
                mat="MAT_TITANIUM_MACHINED",
                parent=parent,
                coll=coll,
                bevel=0.001,
            )
    # Subtle titanium skid bash-bar framing the front lower ramp edge
    for s_i, sx in enumerate((-0.072, 0.0, 0.072)):
        _create_strake_prism(
            f"Chassis_FrontRampSkidRib_{s_i}",
            (sx, 0.197, 0.402),
            (sx, 0.312, 0.512),
            width_x=0.016,
            thickness_n=0.012,
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0016,
        )

    # 5 Longitudinal machined titanium cooling / skid rub-strakes along belly bottom (y = 0.192..0.204)
    for s_i, sx in enumerate((-0.118, -0.059, 0.0, 0.059, 0.118)):
        create_box(
            f"Chassis_BellySkidStrake_{s_i}",
            size_gltf=(0.015, 0.012, 0.735),
            center_gltf=(sx, 0.198, 0.018),
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0018,
        )

    # Rear underbody diffuser cooling vanes (z = -0.36 .. -0.46)
    for v_i, vx in enumerate((-0.095, -0.032, 0.032, 0.095)):
        _create_strake_prism(
            f"Chassis_RearDiffuserVane_{v_i}",
            (vx, 0.202, -0.362),
            (vx, 0.270, -0.460),
            width_x=0.010,
            thickness_n=0.018,
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0014,
        )

    # 4 Transverse structural titanium floor cross-members tying Left & Right side spars
    # R1 P1-3: LowerCrossMember_2 dropped flush into belly skid floor (y=0.198..0.214 < B3 stator/sump 0.216)
    # and LowerCrossMember_3 shifted aft of sump (-0.345) so rear powertrain bay sits unobstructed!
    for c_i, (cz, cy, ch, cw) in enumerate(
        (
            (0.410, 0.240, 0.028, 0.034),
            (0.085, 0.236, 0.028, 0.032),
            (-0.140, 0.206, 0.016, 0.034),
            (-0.345, 0.224, 0.022, 0.028),
        )
    ):
        create_box(
            f"Chassis_LowerCrossMember_{c_i}",
            size_gltf=(0.312, ch, cw),
            center_gltf=(0.0, cy, cz),
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0020,
        )

    # --- 2. SOLID-STATE BATTERY / WAYNETECH REACTOR CELL MODULES (z = +0.10 .. +0.39) ---
    # Four modular stacked titanium/dark-anodized cell packs visible through forward spar truss windows!
    cell_z_centers = (0.135, 0.210, 0.285, 0.360)
    for idx, cz in enumerate(cell_z_centers):
        # Main cell cassette block
        create_box(
            f"Chassis_BatteryCellModule_{idx}",
            size_gltf=(0.248, 0.195, 0.064),
            center_gltf=(0.0, 0.340, cz),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=parent,
            coll=coll,
            bevel=0.003,
        )
        # Machined titanium retention strap band around each module
        create_box(
            f"Chassis_BatteryCellBand_{idx}",
            size_gltf=(0.258, 0.022, 0.070),
            center_gltf=(0.0, 0.340, cz),
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0018,
        )
        # Copper positive/negative terminal risers on top of each cell pack
        for tag, sign in (("L", 1.0), ("R", -1.0)):
            create_box(
                f"Chassis_CellTerminal_{idx}_{tag}",
                size_gltf=(0.024, 0.024, 0.022),
                center_gltf=(sign * 0.105, 0.444, cz),
                mat="MAT_COPPER_COIL",
                parent=parent,
                coll=coll,
                bevel=0.0018,
            )
            create_hex_bolt(
                f"Chassis_CellTermBolt_{idx}_{tag}",
                pos_gltf=(sign * 0.105, 0.455, cz),
                normal_gltf=(0.0, 1.0, 0.0),
                radius=0.0045,
                height=0.0038,
                mat="MAT_FASTENER_STEEL",
                parent=parent,
                coll=coll,
            )

    # Heavy High-Current Solid Copper Busbars linking all 4 reactor modules (MAT_COPPER_COIL!)
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        create_box(
            f"Chassis_CopperBusbarUpper_{tag}",
            size_gltf=(0.016, 0.014, 0.285),
            center_gltf=(sign * 0.105, 0.450, 0.245),
            mat="MAT_COPPER_COIL",
            parent=parent,
            coll=coll,
            bevel=0.0016,
        )
        create_box(
            f"Chassis_CopperBusbarSide_{tag}",
            size_gltf=(0.010, 0.026, 0.265),
            center_gltf=(sign * 0.132, 0.415, 0.245),
            mat="MAT_COPPER_COIL",
            parent=parent,
            coll=coll,
            bevel=0.0014,
        )

    # Machined Heat-Sink Fin Arrays flanking BOTH sides of the battery core (visible through CNC spar cutouts!)
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        # Backing thermal spreader plate
        create_box(
            f"Chassis_HeatSinkBase_{tag}",
            size_gltf=(0.009, 0.148, 0.275),
            center_gltf=(sign * 0.129, 0.335, 0.248),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=parent,
            coll=coll,
            bevel=0.0012,
        )
        # 12 crisp horizontal/vertical machined aluminum/titanium cooling fins per side
        for fin_i in range(12):
            fz = 0.125 + fin_i * 0.0225
            create_box(
                f"Chassis_HeatSinkFin_{tag}_{fin_i:02d}",
                size_gltf=(0.018, 0.132, 0.0055),
                center_gltf=(sign * 0.142, 0.335, fz),
                mat="MAT_TITANIUM_MACHINED",
                parent=parent,
                coll=coll,
                bevel=0.0008,
            )

    # High-Voltage Power Distribution Unit (PDU) box behind battery stack with cyan charge status LEDs
    create_box(
        "Chassis_ReactorPDU",
        size_gltf=(0.180, 0.042, 0.072),
        center_gltf=(0.0, 0.456, 0.115),
        mat="MAT_CARBON_MATTE",
        parent=parent,
        coll=coll,
        bevel=0.0024,
    )
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        create_box(
            f"Chassis_PDUStatusStrip_{tag}",
            size_gltf=(0.005, 0.010, 0.048),
            center_gltf=(sign * 0.091, 0.456, 0.115),
            mat="MAT_EMISSIVE_CYAN",
            parent=parent,
            coll=coll,
            bevel=0.0005,
        )

    # --- 3. OPEN POWERTRAIN BAY CRADLE & MOTOR ISOLATOR MOUNTS (around DATUM_POWERTRAIN_MOUNT) ---
    # R1 P1-3: Keep full interior bay unobstructed for B3 stator/sump/inverter (rails & mounts outboard |x| >= 0.145 m)
    p_pt = datums["DATUM_POWERTRAIN_MOUNT"]  # [0.0, 0.38, -0.14]
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        # Bilateral CNC titanium motor-mount console tucked against inner side-spar wall (|x| = 0.146..0.164)
        create_box(
            f"Chassis_MotorMountConsole_{tag}",
            size_gltf=(0.018, 0.056, 0.074),
            center_gltf=(sign * 0.155, p_pt[1], p_pt[2]),
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0020,
        )
        # Compact elastomer vibration isolator bushing + steel through-boss aligned on DATUM_POWERTRAIN_MOUNT axis
        create_cylinder_between(
            f"Chassis_MotorIsolatorOuter_{tag}",
            (sign * 0.142, p_pt[1], p_pt[2]),
            (sign * 0.156, p_pt[1], p_pt[2]),
            radius=0.020,
            mat="MAT_GRIP_RUBBER",
            segments=20,
            bevel=0.0012,
            parent=parent,
            coll=coll,
        )
        create_cylinder_between(
            f"Chassis_MotorIsolatorBolt_{tag}",
            (sign * 0.138, p_pt[1], p_pt[2]),
            (sign * 0.166, p_pt[1], p_pt[2]),
            radius=0.009,
            mat="MAT_STEEL_CHROME_ROD",
            segments=18,
            bevel=0.0012,
            parent=parent,
            coll=coll,
        )
        # Lower powertrain bay structural skid rails widened outboard against inner spar wall (|x| = 0.147..0.163)
        create_box(
            f"Chassis_PowertrainCradleRail_{tag}",
            size_gltf=(0.016, 0.020, 0.410),
            center_gltf=(sign * 0.155, 0.228, -0.130),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=parent,
            coll=coll,
            bevel=0.002,
        )


def _build_outriggers_and_hydraulic_plumbing(
    datums: dict[str, list[float]],
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
) -> None:
    """Build lateral weapon-bay outrigger mounting plates, heavy footpeg hanger bosses,
    central hydraulic distribution manifold, and braided hydraulic/HV conduit routing.
    All MESH geometry stays strictly within |x| <= 0.238 m (<= 0.240 m chassis envelope).
    """
    # --- 1. LATERAL WEAPON-BAY OUTRIGGER MOUNTING PLATES (aligned with DATUM_WEAPON_BAY_MOUNT_L/R) ---
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        p_wb = datums[f"DATUM_WEAPON_BAY_MOUNT_{tag}"]  # [±0.28, 0.68, 0.46]
        wy, wz = p_wb[1], p_wb[2]

        # Cantilevered titanium triangular outrigger bracket from side spar (|x|=0.184 -> 0.222)
        outrigger_zy = [
            (wz - 0.105, wy - 0.055),
            (wz + 0.065, wy - 0.055),
            (wz + 0.065, wy + 0.036),
            (wz - 0.055, wy + 0.044),
            (wz - 0.105, wy + 0.018),
        ]
        create_extruded_profile_yz(
            f"Chassis_WeaponOutriggerArm_{tag}",
            outrigger_zy,
            x_center=sign * 0.205,
            x_thickness=0.038,
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0022,
        )

        # Precision outer rail-interface mounting plate (outer face at |x| = 0.236 m <= 0.240 m!)
        create_box(
            f"Chassis_WeaponMountPlate_{tag}",
            size_gltf=(0.014, 0.088, 0.146),
            center_gltf=(sign * 0.229, wy, wz - 0.005),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=parent,
            coll=coll,
            bevel=0.002,
        )
        # Central CNC locating boss & recoil shear keyway facing DATUM_WEAPON_BAY_MOUNT
        create_cylinder_between(
            f"Chassis_WeaponRecoilBoss_{tag}",
            (sign * 0.224, wy, wz),
            (sign * 0.238, wy, wz),
            radius=0.018,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0012,
            parent=parent,
            coll=coll,
        )
        create_box(
            f"Chassis_WeaponDovetailRail_{tag}",
            size_gltf=(0.006, 0.016, 0.118),
            center_gltf=(sign * 0.235, wy + 0.028, wz - 0.005),
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.001,
        )
        # 4 M8 weapon-bay anchor bolts
        for by_o in (-0.028, 0.028):
            for bz_o in (-0.052, 0.046):
                create_hex_bolt(
                    f"Chassis_WeaponMountBolt_{tag}_{by_o:+.2f}_{bz_o:+.2f}",
                    pos_gltf=(sign * 0.234, wy + by_o, wz + bz_o),
                    normal_gltf=(sign, 0.0, 0.0),
                    radius=0.0052,
                    height=0.004,
                    mat="MAT_FASTENER_STEEL",
                    parent=parent,
                    coll=coll,
                )

    # --- 2. HEAVY FOOTPEG HANGER BOSSES (aligned with DATUM_FOOTPEG_L/R [±0.28, 0.31, -0.22]) ---
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        p_fp = datums[f"DATUM_FOOTPEG_{tag}"]  # [±0.28, 0.31, -0.22]
        fy, fz = p_fp[1], p_fp[2]

        # Forged titanium hanger gusset bracket (steps from side spar |x|=0.184 to |x|=0.224)
        fp_zy = [
            (fz - 0.075, fy - 0.042),
            (fz + 0.068, fy - 0.048),
            (fz + 0.068, fy + 0.032),
            (fz - 0.038, fy + 0.056),
            (fz - 0.075, fy + 0.024),
        ]
        create_extruded_profile_yz(
            f"Chassis_FootpegHangerBracket_{tag}",
            fp_zy,
            x_center=sign * 0.205,
            x_thickness=0.038,
            mat="MAT_TITANIUM_MACHINED",
            parent=parent,
            coll=coll,
            bevel=0.0022,
        )
        # Outer machined linear-rail interface pad (outer face at |x| = 0.237 m <= 0.240 m)
        create_box(
            f"Chassis_FootpegMountPad_{tag}",
            size_gltf=(0.012, 0.072, 0.118),
            center_gltf=(sign * 0.230, fy, fz),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=parent,
            coll=coll,
            bevel=0.0018,
        )
        # Coaxial footpeg anchor spigot boss facing DATUM_FOOTPEG
        create_cylinder_between(
            f"Chassis_FootpegAnchorBoss_{tag}",
            (sign * 0.224, fy, fz),
            (sign * 0.238, fy, fz),
            radius=0.017,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0014,
            parent=parent,
            coll=coll,
        )
        for by_o in (-0.022, 0.022):
            for bz_o in (-0.042, 0.042):
                create_hex_bolt(
                    f"Chassis_FootpegBolt_{tag}_{by_o:+.2f}_{bz_o:+.2f}",
                    pos_gltf=(sign * 0.234, fy + by_o, fz + bz_o),
                    normal_gltf=(sign, 0.0, 0.0),
                    radius=0.0052,
                    height=0.004,
                    mat="MAT_FASTENER_STEEL",
                    parent=parent,
                    coll=coll,
                )

    # --- 3. HYDRAULIC VALVE MANIFOLD BLOCK & BRAIDED HYDRAULIC LINES ---
    # Compact billet 6-port hydraulic actuator valve block under central spine bulkhead
    create_box(
        "Chassis_HydraulicManifoldBlock",
        size_gltf=(0.118, 0.038, 0.052),
        center_gltf=(0.0, 0.476, 0.005),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=parent,
        coll=coll,
        bevel=0.0022,
    )
    # Copper/bronze AN-6 pressure regulator hex fittings on valve block
    for f_i, fx in enumerate((-0.042, -0.014, 0.014, 0.042)):
        create_cylinder_between(
            f"Chassis_ManifoldFitting_{f_i}",
            (fx, 0.476, 0.031),
            (fx, 0.476, 0.044),
            radius=0.0065,
            mat="MAT_COPPER_COIL",
            segments=6,
            bevel=0.0008,
            parent=parent,
            coll=coll,
        )

    # Braided steel hydraulic lines feeding front & rear telescoping cylinders (L/R)
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        # Supply line -> base port of front barrel + external AN-6 hex port fitting
        create_braided_hose(
            f"Chassis_HydHose_FrontSupply_{tag}",
            waypoints_gltf=[
                (sign * 0.042, 0.476, 0.038),
                (sign * 0.085, 0.495, 0.042),
                (sign * 0.104, 0.525, 0.050),
                (sign * 0.098, 0.546, 0.058),
            ],
            radius=0.0048,
            mat="MAT_BRAIDED_HOSE",
            parent=parent,
            coll=coll,
        )
        create_cylinder_between(
            f"Chassis_FrontBarrelSupplyFitting_{tag}",
            (sign * 0.094, 0.550, 0.058),
            (sign * 0.102, 0.542, 0.058),
            radius=0.0068,
            mat="MAT_COPPER_COIL",
            segments=6,
            bevel=0.0008,
            parent=parent,
            coll=coll,
        )

        # Return line -> external AN-6 barrel fitting at (±0.103, 0.558, 0.268) (R1 P0-4: zero rod clip!)
        create_braided_hose(
            f"Chassis_HydHose_FrontReturn_{tag}",
            waypoints_gltf=[
                (sign * 0.016, 0.476, 0.038),
                (sign * 0.072, 0.486, 0.085),
                (sign * 0.108, 0.512, 0.160),
                (sign * 0.108, 0.542, 0.235),
                (sign * 0.103, 0.558, 0.268),
            ],
            radius=0.0048,
            mat="MAT_BRAIDED_HOSE",
            parent=parent,
            coll=coll,
        )
        # External barrel AN-6 hex fitting bridging fixed barrel OD (r=16.5mm) to hose end (r_min=13.15mm > rod 9.5mm)
        create_cylinder_between(
            f"Chassis_FrontBarrelReturnFitting_{tag}",
            (sign * 0.098, 0.558, 0.268),
            (sign * 0.108, 0.558, 0.268),
            radius=0.0068,
            mat="MAT_COPPER_COIL",
            segments=6,
            bevel=0.0008,
            parent=parent,
            coll=coll,
        )

        # Rear hydraulic supply/return lines -> external AN-6 hex fittings on rear barrel OD (R1 P1-1)
        create_cylinder_between(
            f"Chassis_RearManifoldFitting_{tag}",
            (sign * 0.038, 0.476, -0.019),
            (sign * 0.038, 0.476, -0.030),
            radius=0.0065,
            mat="MAT_COPPER_COIL",
            segments=6,
            bevel=0.0008,
            parent=parent,
            coll=coll,
        )
        create_braided_hose(
            f"Chassis_HydHose_Rear_{tag}",
            waypoints_gltf=[
                (sign * 0.038, 0.476, -0.025),
                (sign * 0.056, 0.494, -0.085),
                (sign * 0.048, 0.518, -0.175),
                (sign * 0.019, 0.524, -0.238),
            ],
            radius=0.0048,
            mat="MAT_BRAIDED_HOSE",
            parent=parent,
            coll=coll,
        )
        # External rear barrel AN-6 hex fitting (r_in=14.56mm > rod 10.8mm, embedded cleanly into 18.5mm barrel OD)
        create_cylinder_between(
            f"Chassis_RearBarrelFitting_{tag}",
            (sign * 0.014, 0.524, -0.238),
            (sign * 0.024, 0.524, -0.238),
            radius=0.0068,
            mat="MAT_COPPER_COIL",
            segments=6,
            bevel=0.0008,
            parent=parent,
            coll=coll,
        )

        # Heavy insulated HV braided power cables routed outboard along inner side-spar wall (R1 P1-3: |x|_in >= 0.145 m)
        create_braided_hose(
            f"Chassis_HVPowerCable_{tag}",
            waypoints_gltf=[
                (sign * 0.092, 0.452, 0.112),
                (sign * 0.150, 0.450, 0.088),
                (sign * 0.152, 0.448, 0.015),
                (sign * 0.152, 0.432, -0.085),
                (sign * 0.152, 0.398, -0.132),
            ],
            radius=0.0062,
            mat="MAT_BRAIDED_HOSE",
            parent=parent,
            coll=coll,
        )


def _build_telescoping_hydraulics(
    datums: dict[str, list[float]],
    jnt_root: bpy.types.Object,
    jnt_front: bpy.types.Object,
    jnt_rear: bpy.types.Object,
    coll: bpy.types.Collection,
) -> None:
    """Build dual front telescoping hydraulics and central rear telescoping hydraulic actuator.
    Barrels parent cleanly to JNT_CHASSIS_ROOT; chrome rods parent to JNT_SPINE_FRONT/REAR_EXTEND.
    barrel_ratio=0.62 guarantees >=29 mm rod overlap inside gland seal even at full extension!
    """
    # Dual front telescoping hydraulics
    for tag in ("L", "R"):
        p_base = datums[f"DATUM_SPINE_FRONT_HYD_BASE_{tag}"]  # [±0.085, 0.56, 0.02]
        p_rod = datums[f"DATUM_SPINE_FRONT_HYD_ROD_{tag}"]    # [±0.085, 0.56, 0.44]
        create_hydraulic_actuator_static(
            name_prefix=f"Chassis_FrontSpineHyd_{tag}",
            p_base_gltf=p_base,
            p_rod_gltf=p_rod,
            barrel_radius=0.0165,
            rod_radius=0.0095,
            barrel_ratio=0.62,
            mat_barrel="MAT_ALUMINUM_DARK_ANODIZED",
            mat_rod="MAT_STEEL_CHROME_ROD",
            mat_collar="MAT_COPPER_COIL",
            parent_barrel=jnt_root,
            parent_rod=jnt_front,
            coll=coll,
        )

    # Central rear telescoping hydraulic
    create_hydraulic_actuator_static(
        name_prefix="Chassis_RearSpineHyd",
        p_base_gltf=datums["DATUM_SPINE_REAR_HYD_BASE"],  # [0.0, 0.52, -0.06]
        p_rod_gltf=datums["DATUM_SPINE_REAR_HYD_ROD"],    # [0.0, 0.52, -0.39]
        barrel_radius=0.0185,
        rod_radius=0.0108,
        barrel_ratio=0.62,
        mat_barrel="MAT_ALUMINUM_DARK_ANODIZED",
        mat_rod="MAT_STEEL_CHROME_ROD",
        mat_collar="MAT_COPPER_COIL",
        parent_barrel=jnt_root,
        parent_rod=jnt_rear,
        coll=coll,
    )


def _build_front_telescoping_spine(
    datums: dict[str, list[float]],
    jnt_front: bpy.types.Object,
    coll: bpy.types.Collection,
) -> None:
    """Build the forward telescoping titanium inner spine carriage (parented to JNT_SPINE_FRONT_EXTEND).
    - Nested length: 340 mm (z = 0.020 .. 0.360) -> 200 mm rigid overlap at +0.14 m Pursuit extension.
    - R1 P1-2: Recessed carbon wear inlays at |x| = 0.0455..0.0485 (1.5 mm gap inside 0.0500 guide wall).
    - R8 B1<->B2 Boundary Lock: Clean bolted titanium front docking flange terminating strictly at
      z <= 0.460 m (all steering-head tube/collars/gussets ahead of z = 0.460 m are owned by B2).
    """
    p_base = datums["DATUM_SPINE_FRONT_RAIL_BASE"]  # [0.0, 0.56, 0.36]
    cy = p_base[1]

    # 1. Nested precision chamfered titanium inner spine box-rail (z = 0.020 .. 0.450; 340 mm nested!)
    _create_chamfered_beam_z(
        "SpineFront_InnerTiRail",
        x_center=0.0,
        y_center=cy,
        z_min=0.020,
        z_max=0.450,
        width_x=0.096,
        height_y=0.102,
        chamfer=0.014,
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_front,
        coll=coll,
        bevel=0.002,
    )

    # Recessed carbon-fiber weight-reduction inlay plates (R1 P1-2: |x|_max = 0.0485 -> 1.5 mm clearance!)
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        create_box(
            f"SpineFront_RailCarbonInlay_{tag}",
            size_gltf=(0.0030, 0.056, 0.365),
            center_gltf=(sign * 0.0470, cy, 0.225),
            mat="MAT_CARBON_MATTE",
            parent=jnt_front,
            coll=coll,
            bevel=0.0006,
        )
    # Transverse precision detent locking slots along top face (visible as rail extends!)
    for idx, dz in enumerate((0.235, 0.270, 0.305, 0.340, 0.375)):
        create_box(
            f"SpineFront_LockDetentBand_{idx}",
            size_gltf=(0.062, 0.006, 0.014),
            center_gltf=(0.0, cy + 0.051, dz),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_front,
            coll=coll,
            bevel=0.001,
        )

    # 2. Front Locking Sleeve Collar (z = 0.400 .. 0.444) & Bolted Titanium Front Docking Flange (z <= 0.460 m)
    create_box(
        "SpineFront_LockSleeveYoke",
        size_gltf=(0.114, 0.082, 0.034),
        center_gltf=(0.0, cy, 0.419),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_front,
        coll=coll,
        bevel=0.0024,
    )
    create_box(
        "SpineFront_LockSleeveCapTop",
        size_gltf=(0.118, 0.016, 0.044),
        center_gltf=(0.0, cy + 0.054, 0.422),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_front,
        coll=coll,
        bevel=0.002,
    )
    create_box(
        "SpineFront_LockSleeveCapBot",
        size_gltf=(0.118, 0.016, 0.044),
        center_gltf=(0.0, cy - 0.054, 0.422),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_front,
        coll=coll,
        bevel=0.002,
    )

    # Clean bolted titanium front docking flange mating flush to B2's steering-head flange at z = 0.460 m
    create_box(
        "SpineFront_FrontDockFlange",
        size_gltf=(0.128, 0.148, 0.018),
        center_gltf=(0.0, 0.584, 0.451),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_front,
        coll=coll,
        bevel=0.0024,
    )
    # Upper triangular gusset bracing the top of the docking flange back onto the spine sleeve
    dock_rib_zy = [
        (0.402, 0.610),
        (0.444, 0.656),
        (0.458, 0.656),
        (0.458, 0.610),
    ]
    create_extruded_profile_yz(
        "SpineFront_FrontDockRibUpper",
        dock_rib_zy,
        x_center=0.0,
        x_thickness=0.088,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_front,
        coll=coll,
        bevel=0.002,
    )
    # Open-backed lateral hydraulic thrust cross-wings + upper/lower yoke tie-brackets (recessed behind z = 0.460!)
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        create_box(
            f"SpineFront_HydCrossBar_{tag}",
            size_gltf=(0.050, 0.054, 0.006),
            center_gltf=(sign * 0.086, cy, 0.456),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_front,
            coll=coll,
            bevel=0.0014,
        )
        for y_tag, y_off in (("Upper", 0.022), ("Lower", -0.022)):
            create_box(
                f"SpineFront_HydYokeTie{y_tag}_{tag}",
                size_gltf=(0.050, 0.014, 0.025),
                center_gltf=(sign * 0.086, cy + y_off, 0.4455),
                mat="MAT_TITANIUM_MACHINED",
                parent=jnt_front,
                coll=coll,
                bevel=0.0018,
            )
    # 6 Rearward-facing M8 docking flange bolts (embedded 1.0 mm into flange rear face z = 0.442)
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        for b_i, by in enumerate((0.520, 0.560, 0.640)):
            create_hex_bolt(
                f"SpineFront_FrontDockBolt_{tag}_{b_i}",
                pos_gltf=(sign * 0.055, by, 0.443),
                normal_gltf=(0.0, 0.0, -1.0),
                radius=0.0048,
                height=0.0042,
                mat="MAT_FASTENER_STEEL",
                parent=jnt_front,
                coll=coll,
            )

    # Bilateral forward hydraulic rod clevises at exact DATUM_SPINE_FRONT_HYD_ROD_L/R (z_max = 0.457 <= 0.460)
    for tag in ("L", "R"):
        p_rod = datums[f"DATUM_SPINE_FRONT_HYD_ROD_{tag}"]  # [±0.085, 0.56, 0.44]
        create_clevis_ear_pair(
            f"SpineFront_HydRodClevis_{tag}",
            pivot_gltf=p_rod,
            pin_axis_gltf=(1.0, 0.0, 0.0),
            arm_dir_gltf=(0.0, 0.0, 1.0),
            inner_gap=0.033,
            ear_thickness=0.008,
            ear_radius=0.017,
            arm_length=0.017,
            pin_radius=0.0072,
            mat_body="MAT_TITANIUM_MACHINED",
            mat_pin="MAT_STEEL_CHROME_ROD",
            parent=jnt_front,
            coll=coll,
        )


def _build_rear_telescoping_spine(
    datums: dict[str, list[float]],
    jnt_rear: bpy.types.Object,
    coll: bpy.types.Collection,
) -> None:
    """Build the rearward telescoping titanium twin-rail subframe (parented to JNT_SPINE_REAR_EXTEND).
    - Nested length: 300 mm (z = -0.060 .. -0.360) -> 200 mm rigid overlap at -0.10 m max extension.
    - Bilateral CNC rear swingarm pivot clevises at exact DATUM_REAR_SWINGARM_PIVOT_L/R [±0.17, 0.44, -0.44].
    - Arched portal bridge clearing the central thruster duct (R=0.085 m at y=0.52) up to the
      upper rear shock clevis tower at exact DATUM_REAR_SHOCK_UPPER [0.0, 0.68, -0.38].
    - Rear hydraulic thrust yoke coupling DATUM_SPINE_REAR_HYD_ROD [0.0, 0.52, -0.39] to the twin rails.
    """
    p_sw_l = datums["DATUM_REAR_SWINGARM_PIVOT_L"]  # [0.17, 0.44, -0.44]
    p_shk = datums["DATUM_REAR_SHOCK_UPPER"]        # [0.0, 0.68, -0.38]
    p_hyd = datums["DATUM_SPINE_REAR_HYD_ROD"]      # [0.0, 0.52, -0.39]

    # 1. Twin nested titanium rear rails (x = ±0.128, y = 0.476, z = -0.060 .. -0.452; 300 mm nested!)
    for tag, sign in (("L", 1.0), ("R", -1.0)):
        _create_chamfered_beam_z(
            f"SpineRear_InnerTiRail_{tag}",
            x_center=sign * 0.128,
            y_center=0.476,
            z_min=-0.452,
            z_max=-0.060,
            width_x=0.036,
            height_y=0.068,
            chamfer=0.008,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_rear,
            coll=coll,
            bevel=0.0018,
        )
        # Locking detent notches along the top face of each rear rail
        for d_i, dz in enumerate((-0.265, -0.300, -0.335, -0.370)):
            create_box(
                f"SpineRear_DetentSlot_{tag}_{d_i}",
                size_gltf=(0.022, 0.005, 0.012),
                center_gltf=(sign * 0.128, 0.511, dz),
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                parent=jnt_rear,
                coll=coll,
                bevel=0.0008,
            )

        # 2. Rear Swingarm Pivot Forged Flare & Double-Ear Clevis at DATUM_REAR_SWINGARM_PIVOT_L/R
        p_sw = datums[f"DATUM_REAR_SWINGARM_PIVOT_{tag}"]  # [±0.17, 0.44, -0.44]
        _create_strake_prism(
            f"SpineRear_SwingarmFlare_{tag}",
            (sign * 0.128, 0.470, -0.395),
            (sign * 0.168, p_sw[1] + 0.005, p_sw[2] + 0.008),
            width_x=0.044,
            thickness_n=0.056,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_rear,
            coll=coll,
            bevel=0.0024,
        )
        create_clevis_ear_pair(
            f"SpineRear_SwingarmClevis_{tag}",
            pivot_gltf=p_sw,
            pin_axis_gltf=(1.0, 0.0, 0.0),
            arm_dir_gltf=(-sign * 0.35, 0.35, 0.87),
            inner_gap=0.034,
            ear_thickness=0.015,
            ear_radius=0.030,
            arm_length=0.048,
            pin_radius=0.0125,
            mat_body="MAT_TITANIUM_MACHINED",
            mat_pin="MAT_STEEL_CHROME_ROD",
            parent=jnt_rear,
            coll=coll,
        )
        # Outer swingarm pivot pinch bolt (R1 P2-4: seated 1.0 mm into PivotPin end face |x|=0.208)
        create_hex_bolt(
            f"SpineRear_PivotCapBolt_{tag}",
            pos_gltf=(sign * 0.207, p_sw[1], p_sw[2]),
            normal_gltf=(sign, 0.0, 0.0),
            radius=0.0085,
            height=0.0055,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_rear,
            coll=coll,
        )

        # 3. True Curved/Bent High-Arch CNC Portal Legs clearing thruster centerline (0, 0.52) by r >= 120 mm!
        # R1 P0-3 & P0-5: Start aft at z = -0.408 (thickness_z = 0.028 -> front face <= -0.394, +25 mm clear of
        # rear guide collar bolts at dz = 0.00) and sweep wide outboard knee clearing R = 91 mm turbine shroud by >= 29 mm!
        _create_swept_arch_beam(
            f"SpineRear_ShockArchLegMain_{tag}",
            stations_gltf=[
                (sign * 0.132, 0.495, -0.408),
                (sign * 0.136, 0.578, -0.404),
                (sign * 0.106, 0.634, -0.396),
                (sign * 0.052, 0.647, p_shk[2] - 0.006),
            ],
            width_inplane=0.022,
            thickness_z=0.028,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_rear,
            coll=coll,
            bevel=0.0020,
        )
        # Rear carbon tension high-arch portal strut from swingarm boss up to shock tower crown (r >= 127 mm!)
        _create_swept_arch_beam(
            f"SpineRear_ShockArchStrutRear_{tag}",
            stations_gltf=[
                (sign * 0.156, 0.456, p_sw_l[2]),
                (sign * 0.148, 0.566, -0.434),
                (sign * 0.112, 0.632, -0.418),
                (sign * 0.048, 0.647, p_shk[2] - 0.022),
            ],
            width_inplane=0.018,
            thickness_z=0.022,
            mat="MAT_CARBON_MATTE",
            parent=jnt_rear,
            coll=coll,
            bevel=0.0016,
        )

        # 4. Rear Hydraulic Thrust Yoke tie-arms (R1 P0-5: strictly z >= -0.393 at Cruise -> z >= -0.493 at -0.10 m!)
        _create_strake_prism(
            f"SpineRear_HydThrustArm_{tag}",
            (sign * 0.022, p_hyd[1], -0.378),
            (sign * 0.126, 0.484, -0.384),
            width_x=0.016,
            thickness_n=0.014,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_rear,
            coll=coll,
            bevel=0.0016,
        )

    # Central Shock Tower Crown Bridge (y = 0.634 .. 0.660 -> r >= 114 mm above thruster CL y = 0.52!)
    create_box(
        "SpineRear_ShockTowerCrown",
        size_gltf=(0.128, 0.026, 0.064),
        center_gltf=(0.0, 0.647, p_shk[2] - 0.006),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_rear,
        coll=coll,
        bevel=0.0022,
    )
    # Upper Rear Shock Double-Ear Clevis at exact DATUM_REAR_SHOCK_UPPER [0.0, 0.68, -0.38]
    create_clevis_ear_pair(
        "SpineRear_ShockUpperClevis",
        pivot_gltf=p_shk,
        pin_axis_gltf=(1.0, 0.0, 0.0),
        arm_dir_gltf=(0.0, -1.0, 0.0),
        inner_gap=0.034,
        ear_thickness=0.014,
        ear_radius=0.024,
        arm_length=0.034,
        pin_radius=0.010,
        mat_body="MAT_TITANIUM_MACHINED",
        mat_pin="MAT_STEEL_CHROME_ROD",
        parent=jnt_rear,
        coll=coll,
    )
    # R1 P1-1: Embedded 1.0 mm into crown top face y = 0.660
    for sx in (-0.044, 0.044):
        create_hex_bolt(
            f"SpineRear_ShockCrownBolt_{sx:+.2f}",
            pos_gltf=(sx, 0.659, p_shk[2] - 0.006),
            normal_gltf=(0.0, 1.0, 0.0),
            radius=0.0052,
            height=0.0042,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_rear,
            coll=coll,
        )

    # Rear Hydraulic Rod Clevis at exact DATUM_SPINE_REAR_HYD_ROD [0.0, 0.52, -0.39]
    # R1 P0-5: Flipped forward arm_dir=(0, 0, +1) onto the rail yoke -> zero rearward web protrusion into turbine plenum!
    create_clevis_ear_pair(
        "SpineRear_HydRodClevis",
        pivot_gltf=p_hyd,
        pin_axis_gltf=(1.0, 0.0, 0.0),
        arm_dir_gltf=(0.0, 0.0, 1.0),
        inner_gap=0.036,
        ear_thickness=0.008,
        ear_radius=0.015,
        arm_length=0.024,
        pin_radius=0.008,
        mat_body="MAT_TITANIUM_MACHINED",
        mat_pin="MAT_STEEL_CHROME_ROD",
        parent=jnt_rear,
        coll=coll,
    )


def verify_chassis_geometry(
    root: bpy.types.Object,
    manifest: dict[str, Any],
    datums_spec: dict[str, Any],
    trans_spec: dict[str, Any],
) -> None:
    """Strict self-verification of joint/datum precision (<= 1 mm) and envelope clearances."""
    datums = datums_spec["datums"]
    joints_spec = trans_spec["joints"]
    env = datums_spec["part_envelopes_cruise"]["chassis"]
    bc = datums_spec["builder_constraints"]["chassis"]

    # 1. Verify exact joint coordinates
    for jname, jdata in manifest["joints"].items():
        expected = joints_spec[jname]["world_pos_gltf"]
        actual = jdata["world_pos_gltf"]
        err_mm = math.dist(expected, actual) * 1000.0
        if err_mm > 0.5:
            raise AssertionError(
                f"Joint {jname} position mismatch: actual={actual} expected={expected} err={err_mm:.3f}mm"
            )

    # 2. Verify exact datum coordinates
    for dname, actual in manifest["datums"].items():
        expected = datums[dname]
        err_mm = math.dist(expected, actual) * 1000.0
        if err_mm > 0.5:
            raise AssertionError(
                f"Datum {dname} position mismatch: actual={actual} expected={expected} err={err_mm:.3f}mm"
            )

    # 3. Verify evaluated vertex-level bounds, topology health & Phase 4 clearance contracts
    depsgraph = bpy.context.evaluated_depsgraph_get()
    all_objs = collect_hierarchy([root])
    min_g = [math.inf, math.inf, math.inf]
    max_g = [-math.inf, -math.inf, -math.inf]
    max_z_below_y048 = -math.inf
    spine_front_max_z = -math.inf
    shock_arch_min_r = math.inf
    hyd_thrust_min_z = math.inf
    mid_deck_min_y_zpos = math.inf
    mid_deck_max_y = -math.inf
    tiny_tri_count = 0

    for obj in all_objs:
        if obj.type not in ("MESH", "CURVE"):
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        eval_mesh = eval_obj.to_mesh()
        if eval_mesh is None:
            continue
        mw = eval_obj.matrix_world
        eval_mesh.calc_loop_triangles()
        for tri in eval_mesh.loop_triangles:
            v0, v1, v2 = (eval_mesh.vertices[vi].co for vi in tri.vertices)
            if 0.5 * (v1 - v0).cross(v2 - v0).length < 1e-8:
                tiny_tri_count += 1
        for v in eval_mesh.vertices:
            wg = blender_to_gltf_pos(mw @ v.co)
            for i in range(3):
                if wg[i] < min_g[i]:
                    min_g[i] = wg[i]
                if wg[i] > max_g[i]:
                    max_g[i] = wg[i]
            if wg[1] < 0.480 and wg[2] > max_z_below_y048:
                max_z_below_y048 = wg[2]
            if obj.parent is not None and obj.parent.name == "JNT_SPINE_FRONT_EXTEND":
                if wg[2] > spine_front_max_z:
                    spine_front_max_z = wg[2]
            if obj.name.startswith("SpineRear_ShockArch"):
                r_th = math.hypot(wg[0], wg[1] - 0.52)
                if r_th < shock_arch_min_r:
                    shock_arch_min_r = r_th
            if obj.name.startswith("SpineRear_HydThrustArm"):
                if wg[2] < hyd_thrust_min_z:
                    hyd_thrust_min_z = wg[2]
            if obj.name == "Chassis_MidRearSpineDeck":
                if wg[1] > mid_deck_max_y:
                    mid_deck_max_y = wg[1]
                if wg[2] >= -1e-4 and wg[1] < mid_deck_min_y_zpos:
                    mid_deck_min_y_zpos = wg[1]
        eval_obj.to_mesh_clear()

    print(
        f"[B1 VERIFY] Evaluated glTF AABB: min={[round(v, 4) for v in min_g]} "
        f"max={[round(v, 4) for v in max_g]} | max_z(y<0.48)={max_z_below_y048:.4f}"
    )
    print(
        f"[B1 VERIFY] Phase4 Gates: tiny_tris={tiny_tri_count} | spine_front_max_z={spine_front_max_z:.4f} "
        f"| shock_arch_min_r={shock_arch_min_r*1000:.1f}mm | hyd_thrust_z_at_-0.10={(hyd_thrust_min_z-0.10):.4f} "
        f"| mid_deck(z>=0)_y=[{mid_deck_min_y_zpos:.4f}, {mid_deck_max_y:.4f}]"
    )

    eps = 0.0005
    assert tiny_tri_count == 0, f"Degenerate tiny triangles detected: {tiny_tri_count}"
    assert min_g[0] >= env["min"][0] - eps, f"min_x {min_g[0]:.4f} < {env['min'][0]}"
    assert max_g[0] <= env["max"][0] + eps, f"max_x {max_g[0]:.4f} > {env['max'][0]}"
    assert min_g[1] >= bc["belly_min_y"] - eps, f"min_y {min_g[1]:.4f} < {bc['belly_min_y']}"
    assert max_g[1] <= env["max"][1] + eps, f"max_y {max_g[1]:.4f} > {env['max'][1]}"
    assert min_g[2] >= bc["bulkhead_rear_min_z"] - eps, (
        f"min_z {min_g[2]:.4f} < {bc['bulkhead_rear_min_z']}"
    )
    assert max_g[2] <= bc["bulkhead_front_max_z"] + eps, (
        f"max_z {max_g[2]:.4f} > {bc['bulkhead_front_max_z']}"
    )
    assert max_z_below_y048 <= bc["lower_keel_max_z_below_y048"] + eps, (
        f"Lower keel z={max_z_below_y048:.4f} > {bc['lower_keel_max_z_below_y048']}"
    )
    assert spine_front_max_z <= 0.460 + eps, f"SpineFront protrudes past z=0.460: {spine_front_max_z:.4f}"
    assert shock_arch_min_r >= 0.112 - eps, f"ShockArch r_min={shock_arch_min_r*1000:.1f}mm < 112mm"
    assert (hyd_thrust_min_z - 0.10) >= -0.494 - eps, (
        f"HydThrustArm at -0.10m reaches {(hyd_thrust_min_z - 0.10):.4f} < -0.494"
    )
    assert mid_deck_min_y_zpos >= 0.617 - eps, f"MidRearSpineDeck underside y={mid_deck_min_y_zpos:.4f} < 0.617"
    assert mid_deck_max_y <= 0.630 + eps, f"MidRearSpineDeck top y={mid_deck_max_y:.4f} > 0.630"
    print(
        f"[B1 VERIFY] PASS — {manifest['mesh_count']} batched meshes ({manifest.get('unbatched_mesh_count', '?')} raw), "
        f"{manifest['total_tris']} tris, {len(manifest['joints'])} joints, "
        f"{len(manifest['datums'])} datums verified <= 0.5 mm!"
    )


def build() -> bpy.types.Object:
    """Build the complete Batpod MK-IV Main Chassis, Telescoping Spine & Subframe hierarchy.
    Returns the root Empty object `JNT_CHASSIS_ROOT`.
    """
    datums_spec = load_datums()
    trans_spec = load_transformation_spec()
    datums = datums_spec["datums"]
    joints_spec = trans_spec["joints"]

    get_all_materials()
    coll = ensure_collection("B1_Chassis")

    jnts = _build_joint_and_datum_hierarchy(datums, joints_spec, coll)
    jnt_root = jnts["root"]
    jnt_front = jnts["front"]
    jnt_rear = jnts["rear"]

    _build_side_spar_trusses(jnt_root, coll)
    _build_central_spine_and_guideways(datums, jnt_root, coll)
    _build_belly_skid_and_battery_core(datums, jnt_root, coll)
    _build_outriggers_and_hydraulic_plumbing(datums, jnt_root, coll)
    _build_telescoping_hydraulics(datums, jnt_root, jnt_front, jnt_rear, coll)
    _build_front_telescoping_spine(datums, jnt_front, coll)
    _build_rear_telescoping_spine(datums, jnt_rear, coll)

    bpy.context.view_layer.update()
    return jnt_root


if __name__ == "__main__":
    clear_scene()
    root_obj = build()
    manifest = export_part_glb_and_manifest("chassis", [root_obj])
    verify_chassis_geometry(root_obj, manifest, load_datums(), load_transformation_spec())
    render_path = render_review_sheet("chassis", [root_obj], tile_w=640, tile_h=360, samples=24)
    print(f"[B1] Exported public/models/chassis.glb ({manifest['glb_size_bytes']} bytes)")
    print(f"[B1] Rendered review sheet: {render_path}")
