"""Agent B6 — Batpod MK-IV Tactical Weapons Subsystem Builder (Headless Blender 5.3 bpy).

Phase 4 Remediated Mechanical Assembly:
1. Twin 40mm Recoiling Autocannons (Left & Right symmetric kinematic chains):
   - Fixed linear ball-screw guideway housings (y_min = 0.612 m >= B5 closed bay lip),
     low-profile under-rail front pillow blocks (y_max = 0.6305 m) with bronze wear pads,
     visible ACME threaded chrome lead screws (to z = 0.630 m), twin hardened linear
     guide shafts (to z = 0.628 m), and heavy stepped CNC titanium inboard L-brackets
     bolting flush onto B1 Chassis_WeaponMountPlate_L/R at |x| = 0.235..0.236 m (0 mm gap).
   - Linear carriage blocks with dual guide bushings, bronze ball-nuts (z_stowed in
     [0.350, 0.396 m] -> z_deployed in [0.570, 0.616 m], 100% riding on rails and +10 mm
     clear behind Guideway_FrontPillow at +0.22 m!), cantilevered CNC titanium slide beams
     clearing the front pillow block vertically, carriage-mounted compact 40mm linked
     ammunition cassettes (moving WITH the cannon for uninterrupted feed!), and yaw
     slew-bearing bases (`JNT_CANNON_RAIL_L/R`).
   - Deep-throat U-shaped azimuth gimbal yokes with stepped machined carrier plates
     offsetting the barrel/breech centerline outboard by +0.025 m (|x_barrel| = 0.305 m)
     while keeping every canonical JNT_* pivot at exact 0.000 mm datum accuracy, plus
     coaxial split stub pitch trunnion pins clearing the 40mm barrel (`JNT_CANNON_YAW_L/R`).
   - Armored 40mm breech receivers (bottom wall >= 6.0 mm below barrel OD, >= +8.4 mm
     clearance across +-12 deg pitch x -6/+15 deg yaw), slim stealth top hoods, linked
     ammo feed chutes, dual flanking hydro-pneumatic recoil buffer cylinders clearing
     hood & cooling jacket, low-profile recuperator tube, true BMesh hydraulic line, and
     zero-sliver manifold perforated barrel cooling jackets (`JNT_CANNON_PITCH_L/R`).
   - Reciprocating fluted heavy 40mm ordnance barrels (staying enclosed inside breech at
     -0.055 m recoil), chrome recoil piston rods, barrel recoil yoke rings (+5.0 mm clear
     ahead of cooling jacket at -0.055 m recoil), and compact dual-chamber multi-port
     tactical muzzle brakes terminating at z_stowed = 0.606 m (z_deployed = 0.826 m),
     clearing BOTH B5 closed bay doors AND B2 front tire/swingarm at Combat +-15 deg steer
     (`JNT_CANNON_RECOIL_L/R`).
2. Central Micro-Grapple Launcher & LiDAR Targeting Optics Pod:
   - Fixed recessed telescoping-lift base well with twin outboard machined titanium
     support stanchions descending cleanly to y = 0.642 m seating solidly onto B1
     Chassis_FrontBulkheadBridge_L/R (y_max = 0.645 m, 0 mm gap), deepened central motor
     sump (clear above B1 SpineFront across 0..+0.14 m), raised hollow bronze ACME drive
     nut (y in [0.742, 0.784 m]), and honed titanium outer guide sleeves with bronze wiper
     collars (y in [0.750, 0.784 m]).
   - Elevating pod with 145 mm central ACME chrome lead screw (42 mm full nut engagement
     at +0.085 m elevation!) and dual telescoping chrome guide posts (34 mm collar / 45 mm
     sleeve engagement at +0.085 m elevation!), coiled high-tensile copper cable winch drum,
     twin gas-charge canisters, and recessed titanium micro-grapple launcher with twin
     swept barbed prongs shifted cleanly inside z in [0.350, 0.4515 m] (>= +13.5 mm behind
     B2 Front_Steer_UpperClampCenter, y_stowed <= 0.821 m below B5 grapple hatch)
     (`JNT_GRAPPLE_ELEVATE`).
   - Unfolding left/right stealth armored optical cheek shrouds with beveled/trimmed lower
     heels clearing GrapplePod_SideBracket by +5.8 mm across 0..+48 deg (`JNT_OPTICS_SHROUD_L/R`).
   - Rotating sapphire-lensed LiDAR & dual thermal/rangefinder targeting turret head with
     cyan target-lock ring & amber laser designator ring (`JNT_OPTICS_TURRET_YAW`).

Outputs:
- public/models/weapons.glb
- public/models/weapons.manifest.json
- docs/renders/weapons.png
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, Sequence

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from modeling.common.coords import (  # noqa: E402
    blender_to_gltf_pos,
    clear_scene,
    ensure_collection,
    gltf_to_blender_pos,
    load_datums,
    load_transformation_spec,
    make_joint_empty,
    world_aabb_gltf,
)
from modeling.common.export_utils import (  # noqa: E402
    collect_hierarchy,
    export_part_glb_and_manifest,
    render_review_sheet,
)
from modeling.common.hardware import (  # noqa: E402
    _finalize_mesh_object,
    create_box,
    create_cylinder_between,
    create_extruded_profile_xz,
    create_extruded_profile_yz,
    create_hex_bolt,
    create_tube_between,
)


# ---------------------------------------------------------------------------
# Bespoke BMesh High-Detail Mechanical Generators (all accept canonical glTF)
# ---------------------------------------------------------------------------


def _build_lathe_along_axis(
    name: str,
    p_start_gltf: Sequence[float],
    p_end_gltf: Sequence[float],
    profile_tr: Sequence[tuple[float, float]],
    segments: int,
    mat: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
    bevel: float = 0.0006,
    cap_ends: bool = True,
) -> bpy.types.Object:
    """Create a manifold lathe solid spanning p_start -> p_end in glTF space.
    profile_tr is a sequence of (t_fraction_0_to_1, radius_m) points.
    """
    b1 = gltf_to_blender_pos(p_start_gltf)
    b2 = gltf_to_blender_pos(p_end_gltf)
    delta = b2 - b1
    length = delta.length
    if length < 1e-6:
        raise ValueError(f"Lathe '{name}' has zero length")
    u = delta.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(u.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    t1 = u.cross(ref).normalized()
    t2 = u.cross(t1).normalized()

    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []
    for frac, rad in profile_tr:
        center = b1 + u * (frac * length)
        ring = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            pt = center + (t1 * math.cos(ang) + t2 * math.sin(ang)) * rad
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    for r_i in range(len(rings) - 1):
        r0 = rings[r_i]
        r1 = rings[r_i + 1]
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))

    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    centroid = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / len(bm.verts)
    for v in bm.verts:
        v.co -= centroid
    wm = Matrix.Translation(centroid)

    return _finalize_mesh_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=bevel,
        bevel_segments=1,
    )


def _create_acme_lead_screw(
    name: str,
    p_start_gltf: Sequence[float],
    p_end_gltf: Sequence[float],
    r_minor: float,
    r_major: float,
    num_threads: int,
    mat: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
    t_thread_start: float = 0.06,
    t_thread_end: float = 0.94,
    segments: int = 16,
) -> bpy.types.Object:
    """Create a precision ACME-profile ribbed lead screw with smooth bearing journals."""
    profile: list[tuple[float, float]] = [
        (0.0, r_minor * 0.92),
        (t_thread_start * 0.85, r_minor * 0.92),
        (t_thread_start, r_minor),
    ]
    span = t_thread_end - t_thread_start
    pitch = span / max(num_threads, 1)
    for i in range(num_threads):
        t0 = t_thread_start + i * pitch
        profile.append((t0 + pitch * 0.14, r_minor))
        profile.append((t0 + pitch * 0.30, r_major))
        profile.append((t0 + pitch * 0.62, r_major))
        profile.append((t0 + pitch * 0.78, r_minor))
    profile.append((t_thread_end, r_minor))
    profile.append((t_thread_end + (1.0 - t_thread_end) * 0.15, r_minor * 0.92))
    profile.append((1.0, r_minor * 0.92))

    return _build_lathe_along_axis(
        name,
        p_start_gltf,
        p_end_gltf,
        profile,
        segments=segments,
        mat=mat,
        parent=parent,
        coll=coll,
        bevel=0.0,
        cap_ends=True,
    )


def _create_swept_hose_mesh(
    name: str,
    waypoints_gltf: Sequence[Sequence[float]],
    radius: float,
    mat: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
    subdiv_per_seg: int = 4,
    ring_segments: int = 12,
) -> bpy.types.Object:
    """Create a manifold BMesh swept tubular hose (true MESH, never CURVE -> exact AABB)."""
    ctrl = [gltf_to_blender_pos(pt) for pt in waypoints_gltf]
    if len(ctrl) < 2:
        raise ValueError(f"Swept hose '{name}' requires at least 2 waypoints")

    # Catmull-Rom smooth polyline sampling
    pts: list[Vector] = []
    n_c = len(ctrl)
    for i in range(n_c - 1):
        p0 = ctrl[max(0, i - 1)]
        p1 = ctrl[i]
        p2 = ctrl[i + 1]
        p3 = ctrl[min(n_c - 1, i + 2)]
        steps = 1 if n_c == 2 else subdiv_per_seg
        for s in range(steps):
            t = s / steps
            t2 = t * t
            t3 = t2 * t
            pt = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            pts.append(pt)
    pts.append(ctrl[-1])

    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []
    prev_t: Vector | None = None
    prev_n: Vector | None = None

    for i, pt in enumerate(pts):
        if i == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[i + 1] - pts[i - 1]).normalized()

        if prev_t is None or prev_n is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            norm = tang.cross(ref).normalized()
        else:
            # Parallel transport to prevent twist pinching
            rot_q = prev_t.rotation_difference(tang)
            norm = (rot_q @ prev_n).normalized()
            norm = (norm - tang * norm.dot(tang)).normalized()
        binorm = tang.cross(norm).normalized()
        prev_t, prev_n = tang, norm

        ring = []
        for k in range(ring_segments):
            ang = 2.0 * math.pi * k / ring_segments
            offset = (norm * math.cos(ang) + binorm * math.sin(ang)) * radius
            ring.append(bm.verts.new(pt + offset))
        rings.append(ring)

    for r_i in range(len(rings) - 1):
        r0 = rings[r_i]
        r1 = rings[r_i + 1]
        for k in range(ring_segments):
            kn = (k + 1) % ring_segments
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))

    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    centroid = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / len(bm.verts)
    for v in bm.verts:
        v.co -= centroid
    return _finalize_mesh_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=Matrix.Translation(centroid),
        bevel=0.0,
        weighted_normal=False,
    )


def _create_slotted_cooling_jacket(
    name: str,
    x_center: float,
    y_center: float,
    z_start: float,
    z_end: float,
    r_inner: float,
    r_outer: float,
    mat: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
) -> bpy.types.Object:
    """Create a 100% manifold perforated cylindrical barrel cooling shroud with two
    staggered rows of 8 machined ventilation through-slots and wide collar transition
    steps (>= 1.5 mm) paired with clean 0.25 mm bevel (R6 P2-1: zero micro-slivers).
    """
    n_ang = 32  # 8 slots * 4 angular cells per repeat (2 open, 2 rib)
    total_len = z_end - z_start
    # Wide axial ring spacing (>= 1.5 mm per transition step -> zero bevel-clamped slivers!)
    z_bands = [
        (z_start, r_outer + 0.0010),
        (z_start + total_len * 0.14, r_outer + 0.0010),
        (z_start + total_len * 0.19, r_outer),
        (z_start + total_len * 0.43, r_outer),
        (z_start + total_len * 0.48, r_outer + 0.0008),
        (z_start + total_len * 0.56, r_outer + 0.0008),
        (z_start + total_len * 0.61, r_outer),
        (z_start + total_len * 0.85, r_outer),
        (z_start + total_len * 0.90, r_outer + 0.0008),
        (z_end, r_outer + 0.0006),
    ]
    # Band 2 -> Row 1 of slots; Band 6 -> Row 2 of slots (staggered by 22.5 deg)
    n_bands = len(z_bands) - 1

    def is_solid(band_idx: int, ang_idx: int) -> bool:
        if band_idx == 2:
            return (ang_idx % 4) >= 2
        if band_idx == 6:
            return ((ang_idx + 2) % 4) >= 2
        return True

    bm = bmesh.new()
    v_out: list[list[bmesh.types.BMVert]] = []
    v_in: list[list[bmesh.types.BMVert]] = []
    for zg, ro in z_bands:
        row_o = []
        row_i = []
        for a in range(n_ang):
            ang = 2.0 * math.pi * a / n_ang
            ca, sa = math.cos(ang), math.sin(ang)
            xo = x_center + ro * ca
            yo = y_center + ro * sa
            xi = x_center + r_inner * ca
            yi = y_center + r_inner * sa
            row_o.append(bm.verts.new(gltf_to_blender_pos((xo, yo, zg))))
            row_i.append(bm.verts.new(gltf_to_blender_pos((xi, yi, zg))))
        v_out.append(row_o)
        v_in.append(row_i)

    for b in range(n_bands):
        for a in range(n_ang):
            if not is_solid(b, a):
                continue
            an = (a + 1) % n_ang
            bm.faces.new((v_out[b][a], v_out[b][an], v_out[b + 1][an], v_out[b + 1][a]))
            bm.faces.new((v_in[b][an], v_in[b][a], v_in[b + 1][a], v_in[b + 1][an]))

            if b == 0 or not is_solid(b - 1, a):
                bm.faces.new((v_out[b][an], v_out[b][a], v_in[b][a], v_in[b][an]))
            if b == n_bands - 1 or not is_solid(b + 1, a):
                bm.faces.new((v_out[b + 1][a], v_out[b + 1][an], v_in[b + 1][an], v_in[b + 1][a]))
            a_prev = (a - 1) % n_ang
            if not is_solid(b, a_prev):
                bm.faces.new((v_out[b][a], v_out[b + 1][a], v_in[b + 1][a], v_in[b][a]))
            if not is_solid(b, an):
                bm.faces.new((v_out[b + 1][an], v_out[b][an], v_in[b][an], v_in[b + 1][an]))

    unused = [v for v in bm.verts if len(v.link_faces) == 0]
    if unused:
        bmesh.ops.delete(bm, geom=unused, context="VERTS")

    centroid = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / len(bm.verts)
    for v in bm.verts:
        v.co -= centroid
    wm = Matrix.Translation(centroid)

    return _finalize_mesh_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=0.00025,
        bevel_segments=1,
    )


def _create_fluted_ordnance_barrel(
    name: str,
    x_center: float,
    y_center: float,
    z_rear: float,
    z_flute_start: float,
    z_flute_end: float,
    z_front: float,
    r_outer: float,
    r_inner: float,
    mat: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
) -> bpy.types.Object:
    """Create a thick-walled hollow 40mm barrel with 8 longitudinal cooling flutes
    sculpted cleanly along the forward exposed recoil section.
    """
    n_ang = 32  # 8 flutes * 4 points per flute
    z_stations = [
        (z_rear, 0.0),
        (z_flute_start - 0.003, 0.0),
        (z_flute_start, 1.0),
        (z_flute_end, 1.0),
        (z_flute_end + 0.003, 0.0),
        (z_front, 0.0),
    ]
    flute_depth = 0.0014

    bm = bmesh.new()
    v_out: list[list[bmesh.types.BMVert]] = []
    v_in: list[list[bmesh.types.BMVert]] = []
    for zg, f_weight in z_stations:
        row_o = []
        row_i = []
        for a in range(n_ang):
            ang = 2.0 * math.pi * a / n_ang
            ca, sa = math.cos(ang), math.sin(ang)
            mod = a % 4
            dip = flute_depth * f_weight if mod in (1, 2) else 0.0
            ro = r_outer - dip
            row_o.append(
                bm.verts.new(gltf_to_blender_pos((x_center + ro * ca, y_center + ro * sa, zg)))
            )
            row_i.append(
                bm.verts.new(
                    gltf_to_blender_pos((x_center + r_inner * ca, y_center + r_inner * sa, zg))
                )
            )
        v_out.append(row_o)
        v_in.append(row_i)

    n_st = len(z_stations)
    for s_i in range(n_st - 1):
        for a in range(n_ang):
            an = (a + 1) % n_ang
            bm.faces.new((v_out[s_i][a], v_out[s_i][an], v_out[s_i + 1][an], v_out[s_i + 1][a]))
            bm.faces.new((v_in[s_i][an], v_in[s_i][a], v_in[s_i + 1][a], v_in[s_i + 1][an]))

    for a in range(n_ang):
        an = (a + 1) % n_ang
        bm.faces.new((v_out[0][an], v_out[0][a], v_in[0][a], v_in[0][an]))
        bm.faces.new((v_out[-1][a], v_out[-1][an], v_in[-1][an], v_in[-1][a]))

    centroid = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / len(bm.verts)
    for v in bm.verts:
        v.co -= centroid
    wm = Matrix.Translation(centroid)

    return _finalize_mesh_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=0.0004,
        bevel_segments=1,
    )


def _create_ported_muzzle_brake(
    name_prefix: str,
    x_center: float,
    y_center: float,
    z_start: float,
    z_end: float,
    r_bore: float,
    half_w: float,
    half_h: float,
    mat_body: str,
    mat_collar: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Create a heavy octagonal dual-chamber side-ported 40mm tactical muzzle brake
    terminating strictly at z_end (= 0.606 m stowed -> 0.826 m deployed).
    """
    objs: list[bpy.types.Object] = []
    # Rear lock-nut collar (5.5 mm)
    z_col_end = z_start + 0.0055
    objs.append(
        create_tube_between(
            f"{name_prefix}_LockCollar",
            (x_center, y_center, z_start),
            (x_center, y_center, z_col_end),
            outer_radius=half_w * 0.95,
            inner_radius=r_bore,
            mat=mat_collar,
            segments=8,
            bevel=0.0007,
            parent=parent,
            coll=coll,
        )
    )

    # 3 heavy octagonal baffle plates framing 2 wide 6.0 mm blast-deflection ports
    z_b0 = (z_col_end, z_col_end + 0.0050)
    z_b1 = (z_col_end + 0.0110, z_col_end + 0.0155)
    z_b2 = (z_end - 0.0050, z_end)

    def make_oct_baffle(tag: str, za: float, zb: float, scale_xy: float = 1.0) -> bpy.types.Object:
        bm = bmesh.new()
        hw = half_w * scale_xy
        hh = half_h * scale_xy
        cham = 0.34
        oct_pts = [
            (hw, hh * (1.0 - cham)),
            (hw * (1.0 - cham), hh),
            (0.0, hh),
            (-hw * (1.0 - cham), hh),
            (-hw, hh * (1.0 - cham)),
            (-hw, 0.0),
            (-hw, -hh * (1.0 - cham)),
            (-hw * (1.0 - cham), -hh),
            (0.0, -hh),
            (hw * (1.0 - cham), -hh),
            (hw, -hh * (1.0 - cham)),
            (hw, 0.0),
        ]
        m = len(oct_pts)
        o_a, o_b, i_a, i_b = [], [], [], []
        for ox, oy in oct_pts:
            ang = math.atan2(oy, ox)
            ix, iy = r_bore * math.cos(ang), r_bore * math.sin(ang)
            o_a.append(bm.verts.new(gltf_to_blender_pos((x_center + ox, y_center + oy, za))))
            o_b.append(bm.verts.new(gltf_to_blender_pos((x_center + ox, y_center + oy, zb))))
            i_a.append(bm.verts.new(gltf_to_blender_pos((x_center + ix, y_center + iy, za))))
            i_b.append(bm.verts.new(gltf_to_blender_pos((x_center + ix, y_center + iy, zb))))

        for idx in range(m):
            nxt = (idx + 1) % m
            bm.faces.new((o_a[idx], o_a[nxt], o_b[nxt], o_b[idx]))
            bm.faces.new((i_b[idx], i_b[nxt], i_a[nxt], i_a[idx]))
            bm.faces.new((o_a[nxt], o_a[idx], i_a[idx], i_a[nxt]))
            bm.faces.new((o_b[idx], o_b[nxt], i_b[nxt], i_b[idx]))

        centroid = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / len(bm.verts)
        for v in bm.verts:
            v.co -= centroid
        return _finalize_mesh_object(
            f"{name_prefix}_{tag}",
            bm,
            mat_body,
            parent,
            coll,
            world_matrix_blender=Matrix.Translation(centroid),
            bevel=0.0006,
            bevel_segments=1,
        )

    objs.append(make_oct_baffle("BaffleRear", z_b0[0], z_b0[1], 1.0))
    objs.append(make_oct_baffle("BaffleMid", z_b1[0], z_b1[1], 1.0))
    objs.append(make_oct_baffle("BaffleCrown", z_b2[0], z_b2[1], 0.96))

    # Top & bottom bridge straps uniting all 3 baffles while leaving wide lateral ports open
    z_mid = 0.5 * (z_b0[0] + z_b2[1])
    bridge_len = z_b2[1] - z_b0[0] - 0.0008
    for tag, y_off in (("TopBridge", half_h - 0.0034), ("BotBridge", -(half_h - 0.0034))):
        objs.append(
            create_box(
                f"{name_prefix}_{tag}",
                size_gltf=(half_w * 1.16, 0.0058, bridge_len),
                center_gltf=(x_center, y_center + y_off, z_mid),
                mat=mat_body,
                parent=parent,
                coll=coll,
                bevel=0.0006,
            )
        )

    # Diagonal corner blast-deflector vanes inside both chambers
    for p_idx, (za, zb) in enumerate(((z_b0[1], z_b1[0]), (z_b1[1], z_b2[0]))):
        for side_tag, sx in (("P", 1.0), ("N", -1.0)):
            objs.append(
                create_cylinder_between(
                    f"{name_prefix}_PortStrut_{p_idx}_{side_tag}",
                    (x_center + sx * (half_w * 0.72), y_center + half_h * 0.72, za - 0.0008),
                    (x_center + sx * (half_w * 0.72), y_center + half_h * 0.72, zb + 0.0008),
                    radius=0.0021,
                    mat=mat_collar,
                    segments=8,
                    bevel=0.0003,
                    parent=parent,
                    coll=coll,
                )
            )
            objs.append(
                create_cylinder_between(
                    f"{name_prefix}_PortStrutBot_{p_idx}_{side_tag}",
                    (x_center + sx * (half_w * 0.72), y_center - half_h * 0.72, za - 0.0008),
                    (x_center + sx * (half_w * 0.72), y_center - half_h * 0.72, zb + 0.0008),
                    radius=0.0021,
                    mat=mat_collar,
                    segments=8,
                    bevel=0.0003,
                    parent=parent,
                    coll=coll,
                )
            )

    # Dark inner bore liner recessed slightly behind the front crown
    objs.append(
        create_tube_between(
            f"{name_prefix}_BoreLiner",
            (x_center, y_center, z_start + 0.0015),
            (x_center, y_center, z_end - 0.0008),
            outer_radius=r_bore + 0.0010,
            inner_radius=r_bore - 0.0005,
            mat="MAT_ARMOR_CERAMIC",
            segments=20,
            bevel=0.0003,
            parent=parent,
            coll=coll,
        )
    )
    return objs


def _create_coiled_winch_drum(
    name_prefix: str,
    center_gltf: Sequence[float],
    half_width_x: float,
    r_cable_core: float,
    r_flange: float,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build a horizontally wound micro-grapple cable winch drum (X-axis) with
    14 copper/bronze coiled cable grooves and machined titanium end flanges.
    """
    cx, cy, cz = center_gltf
    objs: list[bpy.types.Object] = []

    n_wraps = 14
    profile: list[tuple[float, float]] = [(0.0, r_cable_core * 0.92)]
    for i in range(n_wraps):
        t0 = i / n_wraps
        t1 = (i + 1) / n_wraps
        tm = 0.5 * (t0 + t1)
        profile.append((t0 + 0.08 / n_wraps, r_cable_core * 0.93))
        profile.append((tm, r_cable_core + 0.0010))
        profile.append((t1 - 0.08 / n_wraps, r_cable_core * 0.93))
    profile.append((1.0, r_cable_core * 0.92))

    objs.append(
        _build_lathe_along_axis(
            f"{name_prefix}_CableCoils",
            (cx - half_width_x + 0.0035, cy, cz),
            (cx + half_width_x - 0.0035, cy, cz),
            profile,
            segments=24,
            mat="MAT_COPPER_COIL",
            parent=parent,
            coll=coll,
            bevel=0.0,
            cap_ends=True,
        )
    )

    for tag, sx in (("L", 1.0), ("R", -1.0)):
        x_in = cx + sx * (half_width_x - 0.0038)
        x_out = cx + sx * half_width_x
        objs.append(
            create_cylinder_between(
                f"{name_prefix}_Flange_{tag}",
                (x_in, cy, cz),
                (x_out, cy, cz),
                radius=r_flange,
                mat="MAT_TITANIUM_MACHINED",
                segments=24,
                bevel=0.0007,
                parent=parent,
                coll=coll,
            )
        )
    objs.append(
        create_cylinder_between(
            f"{name_prefix}_Axle",
            (cx - half_width_x - 0.004, cy, cz),
            (cx + half_width_x + 0.004, cy, cz),
            radius=0.0040,
            mat="MAT_STEEL_CHROME_ROD",
            segments=16,
            bevel=0.0004,
            parent=parent,
            coll=coll,
        )
    )
    # Compact electric winch servo motor tucked neatly on -X flank (strictly inside |x|<=0.037)
    objs.append(
        create_cylinder_between(
            f"{name_prefix}_WinchMotor",
            (cx - half_width_x - 0.009, cy, cz),
            (cx - half_width_x - 0.0005, cy, cz),
            radius=0.0085,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=18,
            bevel=0.0007,
            parent=parent,
            coll=coll,
        )
    )
    return objs


# ---------------------------------------------------------------------------
# Twin 40mm Autocannon Builder (Exact Mirror Across X = 0)
# ---------------------------------------------------------------------------


def _build_autocannon_side(
    side: str,
    sign: float,
    mount_pos: Sequence[float],
    jnt_weapons_attach: bpy.types.Object,
    joints_spec: dict[str, Any],
    coll: bpy.types.Collection,
) -> dict[str, bpy.types.Object]:
    """Build one complete 40mm autocannon kinematic chain (L: sign=+1, R: sign=-1).

    Canonical Joint Pivots (0.000 mm accuracy):
      JNT_CANNON_RAIL / YAW / PITCH at [±0.28, 0.68, 0.46]; JNT_CANNON_RECOIL at [±0.28, 0.68, 0.54].
    Barrel/Breech Centerline:
      x_barrel = ±0.305 m (+25 mm outboard via stepped gimbal carrier plate -> clears B2 tire &
      swan-neck swingarm at Combat ±15 deg steer!), y_barrel = 0.689 m (6.0 mm breech floor wall).
    Strict Stowed Envelope Guarantee:
      Mount flange: |x| in [0.235, 0.244] (bolted flush onto B1 Chassis_WeaponMountPlate |x|=0.236).
      All bay/moving hardware: |x| in [0.252, 0.335], y in [0.612, 0.735], z in [0.340, 0.638],
      stowed muzzle tip z = 0.606 m (<= 0.618 m; deployed z = 0.826 m <= 0.838 m).
    """
    x0 = float(mount_pos[0])  # ±0.280
    y0 = float(mount_pos[1])  # 0.680
    z0 = float(mount_pos[2])  # 0.460

    def sx(offset_outward: float) -> float:
        """Convert outward-positive local offset around rail datum x0 into world glTF X."""
        return x0 + sign * offset_outward

    # Outboard barrel & breech centerline (+25 mm from rail datum -> |x_barrel| = 0.305 m!)
    xb = sx(0.025)
    yb = 0.689

    def bx(offset_outward: float) -> float:
        """Convert outward-positive local offset around barrel CL xb into world glTF X."""
        return xb + sign * offset_outward

    def jmeta(jname: str) -> dict[str, Any]:
        js = joints_spec[jname]
        return {
            "part": js["part"],
            "type": js["type"],
            "axis": js["axis"],
            "min": js["min"],
            "max": js["max"],
            "units": js["units"],
            "targets": js["targets"],
        }

    # --- Create exact canonical kinematic joint hierarchy (0.000 mm datum accuracy) ---
    rail_name = f"JNT_CANNON_RAIL_{side}"
    yaw_name = f"JNT_CANNON_YAW_{side}"
    pitch_name = f"JNT_CANNON_PITCH_{side}"
    recoil_name = f"JNT_CANNON_RECOIL_{side}"

    jnt_rail = make_joint_empty(
        rail_name,
        joints_spec[rail_name]["world_pos_gltf"],
        parent=jnt_weapons_attach,
        coll=coll,
        joint_meta=jmeta(rail_name),
        display_size=0.045,
    )
    jnt_yaw = make_joint_empty(
        yaw_name,
        joints_spec[yaw_name]["world_pos_gltf"],
        parent=jnt_rail,
        coll=coll,
        joint_meta=jmeta(yaw_name),
        display_size=0.040,
    )
    jnt_pitch = make_joint_empty(
        pitch_name,
        joints_spec[pitch_name]["world_pos_gltf"],
        parent=jnt_yaw,
        coll=coll,
        joint_meta=jmeta(pitch_name),
        display_size=0.036,
    )
    jnt_recoil = make_joint_empty(
        recoil_name,
        joints_spec[recoil_name]["world_pos_gltf"],
        parent=jnt_pitch,
        coll=coll,
        joint_meta=jmeta(recoil_name),
        display_size=0.032,
    )

    # =========================================================================
    # 1. FIXED LINEAR GUIDEWAY HOUSING & B1 CHASSIS ANCHOR (JNT_WEAPONS_ATTACH)
    #    - Base bed y_min = 0.612 m (+4 mm clear above B5 closed bay door lip!)
    #    - z in [0.340, 0.638 m]: +6 mm clear ahead of B5 Armor_ShoulderShroud,
    #      +63 mm below B4 Ergo_HBColumn_LowerRace, +16 mm behind B5 FrontCap!
    #    - Low-profile FrontPillow y_max = 0.6305 m -> strictly below moving
    #      Carriage_SlideBeam (y_min = 0.6338 m) across the full 0 -> +0.22 m stroke!
    # =========================================================================
    z_rail_rear = 0.340
    z_rail_front = 0.638
    z_rail_mid = 0.5 * (z_rail_rear + z_rail_front)
    rail_len = z_rail_front - z_rail_rear  # 0.298 m

    y_screw = 0.6235
    y_shaft = 0.6245
    shaft_dx = 0.0175

    # Lower U-channel linear guideway base bed (y in [0.6120, 0.6155], |x| in [0.253, 0.307])
    create_box(
        f"Guideway_BaseBed_{side}",
        size_gltf=(0.054, 0.0035, rail_len),
        center_gltf=(x0, 0.61375, z_rail_mid),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_weapons_attach,
        coll=coll,
        bevel=0.0007,
    )
    # Low-profile side stiffening sills (y in [0.612, 0.621], |x_off| in [0.0255, 0.0295])
    # Clear of moving Carriage_BushingBlock (|x_off| <= 0.024) by +1.5 mm laterally!
    for wall_tag, x_off in (("In", -0.0275), ("Out", 0.0275)):
        create_box(
            f"Guideway_Wall_{wall_tag}_{side}",
            size_gltf=(0.0040, 0.0090, rail_len - 0.004),
            center_gltf=(sx(x_off), 0.6165, z_rail_mid),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_weapons_attach,
            coll=coll,
            bevel=0.0007,
        )
    # External CNC stiffener gusset ribs along outboard guideway rail (|x|_max = 0.313 << 0.322)
    for r_i, rz in enumerate((0.368, 0.418, 0.468, 0.518, 0.568, 0.608)):
        create_box(
            f"Guideway_Rib_{r_i}_{side}",
            size_gltf=(0.0045, 0.010, 0.0075),
            center_gltf=(sx(0.0308), 0.617, rz),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_weapons_attach,
            coll=coll,
            bevel=0.0006,
        )
        create_hex_bolt(
            f"Guideway_RibBolt_{r_i}_{side}",
            pos_gltf=(sx(0.0326), 0.617, rz),
            normal_gltf=(sign, 0.0, 0.0),
            radius=0.0020,
            height=0.0014,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_weapons_attach,
            coll=coll,
        )

    # --- R6 P0-1: SOLID CHASSIS-ANCHORING L-BRACKET BOLTING FLUSH ONTO B1 (0 mm GAP!) ---
    # B1 Chassis_WeaponMountPlate_L/R outer face is at |x| = 0.236 m, y in [0.636, 0.724], z in [0.382, 0.528].
    # Vertical chassis-mating flange: |x| in [0.235, 0.244] (1.0 mm solid seat into B1 plate!),
    # y in [0.614, 0.700] (covers 0.655..0.695 & mates recoil boss at y=0.680, z=0.460), z in [0.384, 0.526].
    create_box(
        f"Guideway_MountFlange_{side}",
        size_gltf=(0.0090, 0.086, 0.142),
        center_gltf=(sx(-0.0405), 0.657, 0.455),  # |x| in [0.235, 0.244]
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_weapons_attach,
        coll=coll,
        bevel=0.0014,
    )
    # Lower horizontal outrigger bridge shelf tying vertical mount flange into Guideway_BaseBed
    # (|x| in [0.236, 0.256], y in [0.612, 0.620], strictly below moving carriage y_min = 0.620!)
    create_box(
        f"Guideway_MountShelf_{side}",
        size_gltf=(0.022, 0.0075, 0.142),
        center_gltf=(sx(-0.0335), 0.61575, 0.455),  # |x| in [0.2355, 0.2575]
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_weapons_attach,
        coll=coll,
        bevel=0.0010,
    )
    # Twin CNC triangular stiffening gussets bracing flange-to-shelf corner (clear of moving carriage!)
    for gtag, gz in (("Rear", 0.394), ("Front", 0.516)):
        create_box(
            f"Guideway_MountGusset_{gtag}_{side}",
            size_gltf=(0.011, 0.014, 0.012),
            center_gltf=(sx(-0.0315), 0.622, gz),  # |x| in [0.243, 0.254], clears carriage (|x|>=0.256)
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_weapons_attach,
            coll=coll,
            bevel=0.0010,
        )
    # Recoil shear-key mating ring engaging B1 Chassis_WeaponRecoilBoss (y=0.680, z=0.460)
    create_tube_between(
        f"Guideway_RecoilBossSocket_{side}",
        (sx(-0.045), y0, z0),
        (sx(-0.034), y0, z0),
        outer_radius=0.0205,
        inner_radius=0.0165,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=20,
        bevel=0.0008,
        parent=jnt_weapons_attach,
        coll=coll,
    )
    # 4 M8 hex bolts on outboard face of MountFlange aligned with B1 Chassis_WeaponMountBolt pattern
    for by_b in (0.652, 0.692):
        for bz_b in (0.408, 0.506):
            create_hex_bolt(
                f"Guideway_MountBolt_{int(by_b*1000)}_{int(bz_b*1000)}_{side}",
                pos_gltf=(sx(-0.0360), by_b, bz_b),
                normal_gltf=(sign, 0.0, 0.0),
                radius=0.0042,
                height=0.0024,
                mat="MAT_FASTENER_STEEL",
                parent=jnt_weapons_attach,
                coll=coll,
            )

    # Rear thrust-bearing & lead-screw drive motor housing (z in [0.340, 0.349], y in [0.612, 0.631])
    create_box(
        f"Guideway_RearPillow_{side}",
        size_gltf=(0.056, 0.0190, 0.009),
        center_gltf=(x0, 0.6215, 0.3445),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_weapons_attach,
        coll=coll,
        bevel=0.0010,
    )
    # R6 P0-3: Low-profile under-rail front bearing end cap (z in [0.626, 0.638], y in [0.6120, 0.6305])
    # Strictly BELOW moving Carriage_SlideBeam (y_min = 0.6338 m) across the entire 0 -> +0.22 m stroke!
    create_box(
        f"Guideway_FrontPillow_{side}",
        size_gltf=(0.056, 0.0185, 0.012),
        center_gltf=(x0, 0.62125, 0.632),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_weapons_attach,
        coll=coll,
        bevel=0.0010,
    )
    # Fixed bronze upper slide-support wear pad atop FrontPillow (y in [0.6305, 0.6328], +1.0 mm clear under SlideBeam!)
    create_box(
        f"Guideway_FrontWearPad_{side}",
        size_gltf=(0.044, 0.0023, 0.010),
        center_gltf=(x0, 0.63165, 0.632),
        mat="MAT_CALIPER_BRONZE",
        parent=jnt_weapons_attach,
        coll=coll,
        bevel=0.0004,
    )
    # Compact rubber end-stop bumpers on rear face of FrontPillow (z in [0.622, 0.626], +6.0 mm clear at +0.22 m!)
    for tag, x_off in (("In", -0.011), ("Out", 0.011)):
        create_cylinder_between(
            f"Guideway_Bumper_{tag}_{side}",
            (sx(x_off), 0.623, 0.622),
            (sx(x_off), 0.623, 0.626),
            radius=0.0032,
            mat="MAT_GRIP_RUBBER",
            segments=12,
            bevel=0.0004,
            parent=jnt_weapons_attach,
            coll=coll,
        )
    # Flush side-mounted pillow block retaining bolts (NO top bolts obstructing SlideBeam!)
    for ptag, pz in (("Rear", 0.3445), ("Front", 0.632)):
        create_hex_bolt(
            f"Guideway_{ptag}Bolt_Out_{side}",
            pos_gltf=(sx(0.0280), 0.6215, pz),
            normal_gltf=(sign, 0.0, 0.0),
            radius=0.0030,
            height=0.0018,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_weapons_attach,
            coll=coll,
        )

    # Visible ACME Threaded Chrome Lead Screw extending cleanly to z = 0.630 m (z in [0.342, 0.630])
    _create_acme_lead_screw(
        f"Guideway_LeadScrew_{side}",
        p_start_gltf=(x0, y_screw, 0.342),
        p_end_gltf=(x0, y_screw, 0.630),
        r_minor=0.0038,
        r_major=0.0050,
        num_threads=42,
        mat="MAT_STEEL_CHROME_ROD",
        parent=jnt_weapons_attach,
        coll=coll,
        t_thread_start=0.04,
        t_thread_end=0.96,
        segments=16,
    )

    # Twin hardened linear cylindrical guide shafts extending cleanly to z = 0.628 m (z in [0.344, 0.628])
    for gtag, x_off in (("In", -shaft_dx), ("Out", shaft_dx)):
        create_cylinder_between(
            f"Guideway_LinearShaft_{gtag}_{side}",
            (sx(x_off), y_shaft, 0.344),
            (sx(x_off), y_shaft, 0.628),
            radius=0.0034,
            mat="MAT_ROTOR_STEEL",
            segments=16,
            bevel=0.0003,
            parent=jnt_weapons_attach,
            coll=coll,
        )

    # =========================================================================
    # 2. LINEAR CARRIAGE, SLIDE BEAM & CARRIAGE-MOUNTED AMMO CASSETTE (JNT_CANNON_RAIL)
    #    - Bushings/ball-nuts span z_stowed in [0.351, 0.396 m] -> z_deployed in [0.571, 0.616 m]:
    #      100% riding ON lead screw (to 0.630) & shafts (to 0.628) AND +10.0 mm behind FrontPillow (0.626)!
    #    - Compact 40mm linked AmmoBox rides ON JNT_CANNON_RAIL (R6 P1-2: zero 218 mm severed chute!)
    #      at |x| in [0.277, 0.333] (+18 mm outboard of B4 handlebar column), z in [0.346, 0.375]
    #      (+12 mm ahead of B5 shoulder shroud, +8.6 mm clear of yawing/pitching breech!).
    # =========================================================================
    create_box(
        f"Carriage_BushingBlock_{side}",
        size_gltf=(0.048, 0.0138, 0.042),
        center_gltf=(x0, 0.6270, 0.3735),  # z in [0.3525, 0.3945] -> deployed [0.5725, 0.6145]
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_rail,
        coll=coll,
        bevel=0.0012,
    )
    # Bronze flanged ball-nut collars wrapping chrome lead screw (z_stowed in [0.351, 0.396] -> [0.571, 0.616])
    for ntag, nz in (("Rear", 0.354), ("Front", 0.393)):
        create_cylinder_between(
            f"Carriage_BallNut_{ntag}_{side}",
            (x0, y_screw, nz - 0.0030),
            (x0, y_screw, nz + 0.0030),
            radius=0.0074,
            mat="MAT_COPPER_COIL",
            segments=20,
            bevel=0.0006,
            parent=jnt_rail,
            coll=coll,
        )
    # Dual linear bearing bushing sleeves riding cleanly on twin guide shafts (z_stowed [0.351, 0.396])
    for gtag, x_off in (("In", -shaft_dx), ("Out", shaft_dx)):
        create_cylinder_between(
            f"Carriage_GuideSleeve_{gtag}_{side}",
            (sx(x_off), y_shaft, 0.351),
            (sx(x_off), y_shaft, 0.396),
            radius=0.0056,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=16,
            bevel=0.0006,
            parent=jnt_rail,
            coll=coll,
        )
    # Rigid cantilevered CNC titanium slide rail beam (y in [0.6338, 0.6400], z in [0.348, 0.476])
    # Sweeps cleanly +3.3 mm ABOVE Guideway_FrontPillow (y_max=0.6305) & +1.0 mm over bronze wear pad!
    create_box(
        f"Carriage_SlideBeam_{side}",
        size_gltf=(0.048, 0.0062, 0.128),
        center_gltf=(x0, 0.6369, 0.412),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_rail,
        coll=coll,
        bevel=0.0010,
    )
    # Outboard wing flange on rear of Carriage_SlideBeam supporting the carriage-mounted AmmoBox
    create_box(
        f"Carriage_AmmoTray_{side}",
        size_gltf=(0.056, 0.0055, 0.032),
        center_gltf=(xb, 0.6410, 0.3605),  # |x| in [0.277, 0.333], z in [0.3445, 0.3765]
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_rail,
        coll=coll,
        bevel=0.0009,
    )
    # Yaw slew-bearing base pedestal centered strictly at (x0, 0.641, z0)
    create_cylinder_between(
        f"Carriage_YawBearingBase_{side}",
        (x0, 0.6385, z0),
        (x0, 0.6422, z0),
        radius=0.0220,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=28,
        bevel=0.0008,
        parent=jnt_rail,
        coll=coll,
    )
    create_cylinder_between(
        f"Carriage_YawRaceRing_{side}",
        (x0, 0.6418, z0),
        (x0, 0.6435, z0),
        radius=0.0195,
        mat="MAT_ROTOR_STEEL",
        segments=28,
        bevel=0.0005,
        parent=jnt_rail,
        coll=coll,
    )
    for i in range(6):
        ang = 2.0 * math.pi * i / 6.0
        create_hex_bolt(
            f"Carriage_BearingBolt_{i}_{side}",
            pos_gltf=(sx(0.0185 * math.cos(ang)), 0.6422, z0 + 0.0185 * math.sin(ang)),
            normal_gltf=(0.0, 1.0, 0.0),
            radius=0.0020,
            height=0.0012,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_rail,
            coll=coll,
        )

    # --- R6 P1-2: CARRIAGE-MOUNTED 40mm AMMUNITION CASSETTE & LINKED FEED BELT (JNT_CANNON_RAIL) ---
    # Moves WITH the cannon across 0 -> +0.22 m! Stowed z in [0.346, 0.375], |x| in [0.277, 0.333],
    # y in [0.644, 0.702]: +18 mm outboard of B4 HB column, +12 mm ahead of B5 shoulder shroud,
    # +8.6 mm clear behind yawing/pitching breech!
    ammo_lower_zy = [
        (0.346, 0.650),
        (0.352, 0.644),
        (0.371, 0.644),
        (0.375, 0.650),
        (0.375, 0.688),
        (0.346, 0.688),
    ]
    create_extruded_profile_yz(
        f"AmmoBox_LowerCase_{side}",
        ammo_lower_zy,
        x_center=xb,
        x_thickness=0.056,  # |x| in [0.277, 0.333]
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_rail,
        coll=coll,
        bevel=0.0016,
    )
    ammo_upper_zy = [
        (0.348, 0.686),
        (0.373, 0.686),
        (0.369, 0.702),
        (0.352, 0.702),
    ]
    create_extruded_profile_yz(
        f"AmmoBox_StealthCrown_{side}",
        ammo_upper_zy,
        x_center=xb,
        x_thickness=0.046,
        mat="MAT_CARBON_MATTE",
        parent=jnt_rail,
        coll=coll,
        bevel=0.0014,
    )
    # Side stiffening ribs & quick-release top latch
    for r_i, ry in enumerate((0.656, 0.668, 0.680)):
        create_box(
            f"AmmoBox_SideRib_{r_i}_{side}",
            size_gltf=(0.0025, 0.0038, 0.022),
            center_gltf=(bx(0.0285), ry, 0.3605),  # |x|_max = 0.3347 <= 0.335
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_rail,
            coll=coll,
            bevel=0.0005,
        )
    create_box(
        f"AmmoBox_TopLatch_{side}",
        size_gltf=(0.028, 0.0038, 0.015),
        center_gltf=(xb, 0.7032, 0.3605),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_rail,
        coll=coll,
        bevel=0.0007,
    )
    create_box(
        f"AmmoBox_StatusLED_{side}",
        size_gltf=(0.0020, 0.0032, 0.016),
        center_gltf=(bx(0.0235), 0.695, 0.3605),
        mat="MAT_EMISSIVE_AMBER",
        parent=jnt_rail,
        coll=coll,
        bevel=0.0003,
    )
    # Articulated feed throat exit & 2 visible linked 40mm brass shells exiting AmmoBox toward breech
    create_box(
        f"AmmoChute_BaseThroat_{side}",
        size_gltf=(0.012, 0.020, 0.011),
        center_gltf=(bx(0.0225), 0.686, 0.3805),  # z in [0.375, 0.386], +3.6 mm clear of yawing recoil cyl
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_rail,
        coll=coll,
        bevel=0.0008,
    )
    for c_i, cz in enumerate((0.378, 0.385)):
        create_cylinder_between(
            f"AmmoShell_Casing_{c_i}_{side}",
            (bx(0.015), 0.686, cz),
            (bx(0.0285), 0.686, cz),
            radius=0.0038,
            mat="MAT_COPPER_COIL",
            segments=14,
            bevel=0.0005,
            parent=jnt_rail,
            coll=coll,
        )
        create_cylinder_between(
            f"AmmoShell_Link_{c_i}_{side}",
            (bx(0.022), 0.686, cz - 0.0018),
            (bx(0.022), 0.686, cz + 0.0018),
            radius=0.0046,
            mat="MAT_GUNMETAL_WEAPON",
            segments=12,
            bevel=0.0004,
            parent=jnt_rail,
            coll=coll,
        )

    # =========================================================================
    # 3. DEEP-THROAT STEPPED U-SHAPED AZIMUTH GIMBAL YOKE (JNT_CANNON_YAW_L/R)
    #    - Slim yaw turntable + stepped carrier crossbar (y in [0.6425, 0.6480 m],
    #      32 mm throat below pitch axis y0=0.680 m -> >= +8.7 mm clearance across +-12 deg!)
    #    - Offsets yoke arms symmetrically around outboard barrel CL xb = ±0.305 m!
    #    - Split coaxial stub trunnion pins stop 1 mm outside barrel OD (R6 P0-4!).
    # =========================================================================
    create_cylinder_between(
        f"Gimbal_YawTurntable_{side}",
        (x0, 0.6425, z0),
        (x0, 0.6470, z0),
        radius=0.0205,
        mat="MAT_TITANIUM_MACHINED",
        segments=28,
        bevel=0.0008,
        parent=jnt_yaw,
        coll=coll,
    )
    # Stepped machined carrier plate bridging YawTurntable (x0=±0.280) outboard to U-yoke (xb=±0.305)
    create_box(
        f"Gimbal_YokeCrossbar_{side}",
        size_gltf=(0.072, 0.0055, 0.022),
        center_gltf=(sx(0.017), 0.64525, z0),  # |x| in [0.261, 0.333], y in [0.6425, 0.6480]
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_yaw,
        coll=coll,
        bevel=0.0009,
    )
    # Deep-throat vertical U-yoke arms centered around xb = ±0.305 m (rising from y=0.646 to y=0.692)
    yoke_arm_zy = [
        (z0 - 0.010, 0.646),
        (z0 + 0.010, 0.646),
        (z0 + 0.009, 0.686),
        (z0 + 0.005, 0.692),
        (z0 - 0.005, 0.692),
        (z0 - 0.009, 0.686),
    ]
    for atag, dx_arm in (("In", -0.0255), ("Out", 0.0255)):
        # Inner walls at xb ± 0.02275 -> 45.5 mm clear gap for 41.0 mm breech receiver (+2.25 mm/side!)
        # Outer wall of outboard arm = 0.305 + 0.02825 = 0.33325 <= 0.335 m!
        create_extruded_profile_yz(
            f"Gimbal_YokeArm_{atag}_{side}",
            yoke_arm_zy,
            x_center=bx(dx_arm),
            x_thickness=0.0055,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_yaw,
            coll=coll,
            bevel=0.0009,
        )
        # Circular pitch trunnion bearing boss coaxial with JNT_CANNON_PITCH (clears breech by +2.0 mm!)
        boss_in = dx_arm - 0.0030 if atag == "Out" else dx_arm + 0.0030
        boss_out = dx_arm + 0.0035 if atag == "Out" else dx_arm - 0.0035
        create_cylinder_between(
            f"Gimbal_TrunnionBoss_{atag}_{side}",
            (bx(boss_in), y0, z0),
            (bx(boss_out), y0, z0),
            radius=0.0100,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=20,
            bevel=0.0008,
            parent=jnt_yaw,
            coll=coll,
        )
        # Split coaxial hardened chrome stub trunnion pin (R6 P0-4: stops at xb±0.0200, outside barrel OD 0.0185!)
        pin_in = 0.0198 if atag == "Out" else -0.0198
        pin_out = 0.0294 if atag == "Out" else -0.0294
        create_cylinder_between(
            f"Gimbal_PitchPin_{atag}_{side}",
            (bx(pin_in), y0, z0),
            (bx(pin_out), y0, z0),
            radius=0.0044,
            mat="MAT_STEEL_CHROME_ROD",
            segments=18,
            bevel=0.0006,
            parent=jnt_yaw,
            coll=coll,
        )
        # Low-profile trunnion cap fastener
        out_dir = sign if atag == "Out" else -sign
        for btag, dz_b in (("F", 0.0062), ("R", -0.0062)):
            create_hex_bolt(
                f"Gimbal_TrunnionBolt_{atag}_{btag}_{side}",
                pos_gltf=(bx(boss_out), y0, z0 + dz_b),
                normal_gltf=(out_dir, 0.0, 0.0),
                radius=0.0018,
                height=0.0009,
                mat="MAT_FASTENER_STEEL",
                parent=jnt_yaw,
                coll=coll,
            )
    # Low-profile compact elevation/yaw drive servo drum tucked cleanly below y <= 0.6475 (+8.7 mm pitch clear!)
    create_cylinder_between(
        f"Gimbal_YawDriveDrum_{side}",
        (x0, 0.6410, z0 - 0.028),
        (x0, 0.6475, z0 - 0.028),
        radius=0.0085,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=16,
        bevel=0.0007,
        parent=jnt_yaw,
        coll=coll,
    )

    # =========================================================================
    # 4. ARMORED 40mm BREECH, RECOIL BUFFERS & COOLING JACKET (JNT_CANNON_PITCH)
    #    - Barrel CL at (xb=±0.305, yb=0.689), OD bottom = 0.6705 m -> Breech bottom
    #      y = 0.6645 m gives exact 6.0 mm bottom wall AND +8.7..+12.4 mm gimbal clearance!
    #    - Narrowed stealth Breech_ArmorHood (x_thickness = 0.025 m) gives +5.7 mm gap to
    #      flanking Recoil_ChromeRod and +2.3..+3.1 mm gap to RecoilCyl_Barrel/Gland!
    #    - Cooling jacket ends at z = 0.506 m -> +5.0 mm clearance at -0.055 m recoil!
    # =========================================================================
    breech_zy = [
        (0.400, 0.6660),
        (0.410, 0.6645),
        (0.474, 0.6645),
        (0.474, 0.7050),
        (0.404, 0.7050),
        (0.400, 0.6990),
    ]
    create_extruded_profile_yz(
        f"Breech_ReceiverCore_{side}",
        breech_zy,
        x_center=xb,
        x_thickness=0.041,  # |dx| <= 0.0205 -> +2.25 mm clear inside yoke arms!
        mat="MAT_GUNMETAL_WEAPON",
        parent=jnt_pitch,
        coll=coll,
        bevel=0.0015,
    )

    # Slim faceted stealth upper receiver hood (|dx| <= 0.0125 -> clears RecoilCyl_Gland by +2.3 mm!)
    hood_zy = [
        (0.404, 0.704),
        (0.474, 0.704),
        (0.478, 0.715),
        (0.464, 0.728),
        (0.412, 0.728),
        (0.404, 0.716),
    ]
    create_extruded_profile_yz(
        f"Breech_ArmorHood_{side}",
        hood_zy,
        x_center=xb,
        x_thickness=0.025,
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_pitch,
        coll=coll,
        bevel=0.0015,
    )

    # Top tactical Picatinny rail & charging lugs (peaks cleanly at y = 0.733 <= 0.735)
    create_box(
        f"Breech_TopRail_{side}",
        size_gltf=(0.018, 0.0040, 0.054),
        center_gltf=(xb, 0.7300, 0.438),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_pitch,
        coll=coll,
        bevel=0.0006,
    )
    for t_i in range(4):
        tz = 0.417 + t_i * 0.014
        create_box(
            f"Breech_RailLug_{t_i}_{side}",
            size_gltf=(0.020, 0.0020, 0.006),
            center_gltf=(xb, 0.7322, tz),
            mat="MAT_GUNMETAL_WEAPON",
            parent=jnt_pitch,
            coll=coll,
            bevel=0.0003,
        )

    # Rear breech buffer end-cap & cyan weapon-armed indicator LED pip (z in [0.397, 0.402])
    create_box(
        f"Breech_RearCap_{side}",
        size_gltf=(0.036, 0.036, 0.0055),
        center_gltf=(xb, 0.686, 0.3995),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_pitch,
        coll=coll,
        bevel=0.0010,
    )
    create_box(
        f"Breech_ArmedLED_{side}",
        size_gltf=(0.014, 0.0034, 0.0025),
        center_gltf=(xb, 0.717, 0.4025),
        mat="MAT_EMISSIVE_CYAN",
        parent=jnt_pitch,
        coll=coll,
        bevel=0.0003,
    )

    # Inboard spent-casing ejection port deflector (strictly behind Gimbal_YokeArm_In & below RecoilCyl!)
    create_box(
        f"Breech_EjectDeflector_{side}",
        size_gltf=(0.0055, 0.015, 0.026),
        center_gltf=(bx(-0.0225), 0.686, 0.425),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_pitch,
        coll=coll,
        bevel=0.0008,
    )
    # Recessed hood cheek hex bolts (strictly above RecoilCyl axis, clear of gland!)
    for b_i, bz in enumerate((0.416, 0.454)):
        for dtag, dx_s, n_dir in (("Out", 0.0125, sign), ("In", -0.0125, -sign)):
            create_hex_bolt(
                f"Breech_SideBolt_{dtag}_{b_i}_{side}",
                pos_gltf=(bx(dx_s), 0.722, bz),
                normal_gltf=(n_dir, 0.0, 0.0),
                radius=0.0020,
                height=0.0012,
                mat="MAT_FASTENER_STEEL",
                parent=jnt_pitch,
                coll=coll,
            )

    # Outboard Linked Ammunition Feed Chute Hood receiving linked shells directly from carriage AmmoBox!
    create_box(
        f"Breech_FeedChuteHood_{side}",
        size_gltf=(0.010, 0.022, 0.030),
        center_gltf=(bx(0.0240), 0.686, 0.425),  # |x| in [0.324, 0.334], z in [0.410, 0.440]
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_pitch,
        coll=coll,
        bevel=0.0010,
    )
    for c_i, cz in enumerate((0.416, 0.426, 0.435)):
        create_cylinder_between(
            f"Breech_FeedShell_{c_i}_{side}",
            (bx(0.017), 0.686, cz),
            (bx(0.0290), 0.686, cz),
            radius=0.0038,
            mat="MAT_COPPER_COIL",
            segments=14,
            bevel=0.0005,
            parent=jnt_pitch,
            coll=coll,
        )
        create_cylinder_between(
            f"Breech_FeedLink_{c_i}_{side}",
            (bx(0.024), 0.686, cz - 0.0018),
            (bx(0.024), 0.686, cz + 0.0018),
            radius=0.0046,
            mat="MAT_GUNMETAL_WEAPON",
            segments=12,
            bevel=0.0004,
            parent=jnt_pitch,
            coll=coll,
        )

    # Dual Flanking Hydro-Pneumatic Recoil Buffer Cylinders (attached to JNT_CANNON_PITCH)
    # Positioned symmetrically at bx(±0.0220), y = 0.715 m:
    # - Radial clearance to CoolingJacket FrontRing: +5.8 mm (chrome rod) / +2.4 mm (copper gland)
    # - Lateral clearance to slim Breech_ArmorHood: +5.7 mm (chrome rod) / +2.3 mm (copper gland)
    # - Max outboard |x| = 0.305 + 0.022 + 0.0072 = 0.3342 <= 0.335 m!
    recoil_cyl_y = 0.715
    recoil_cyl_dx = 0.0220
    for rtag, dx in (("In", -recoil_cyl_dx), ("Out", recoil_cyl_dx)):
        rx = bx(dx)
        create_cylinder_between(
            f"RecoilCyl_Barrel_{rtag}_{side}",
            (rx, recoil_cyl_y, 0.408),
            (rx, recoil_cyl_y, 0.502),
            radius=0.0064,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=20,
            bevel=0.0006,
            parent=jnt_pitch,
            coll=coll,
        )
        create_cylinder_between(
            f"RecoilCyl_Gland_{rtag}_{side}",
            (rx, recoil_cyl_y, 0.496),
            (rx, recoil_cyl_y, 0.505),
            radius=0.0072,
            mat="MAT_COPPER_COIL",
            segments=20,
            bevel=0.0006,
            parent=jnt_pitch,
            coll=coll,
        )
        create_cylinder_between(
            f"RecoilCyl_RearCap_{rtag}_{side}",
            (rx, recoil_cyl_y, 0.403),
            (rx, recoil_cyl_y, 0.410),
            radius=0.0072,
            mat="MAT_TITANIUM_MACHINED",
            segments=16,
            bevel=0.0006,
            parent=jnt_pitch,
            coll=coll,
        )
        # Dedicated structural clamp bridging cylinder barrel cleanly into upper receiver hood
        create_box(
            f"RecoilCyl_MountLug_{rtag}_{side}",
            size_gltf=(0.010, 0.009, 0.012),
            center_gltf=(bx(dx * 0.68), 0.712, 0.466),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_pitch,
            coll=coll,
            bevel=0.0007,
        )

    # Low-profile Gas-Return / Recuperator Guide Tube tucked tightly under cooling jacket (z in [0.474, 0.504])
    create_cylinder_between(
        f"Breech_LowerRecuperator_{side}",
        (xb, 0.6645, 0.474),
        (xb, 0.6645, 0.504),
        radius=0.0040,
        mat="MAT_TITANIUM_MACHINED",
        segments=16,
        bevel=0.0005,
        parent=jnt_pitch,
        coll=coll,
    )
    create_box(
        f"Breech_LowerClamp_{side}",
        size_gltf=(0.015, 0.008, 0.008),
        center_gltf=(xb, 0.6665, 0.500),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_pitch,
        coll=coll,
        bevel=0.0006,
    )

    # R6 P0-5 & P2-2: True BMesh braided hydraulic trigger/recoil pressure line routed cleanly
    # ABOVE & BEHIND Gimbal_YokeArm_In (z in [0.406, 0.442], y in [0.703, 0.715]) -> zero yoke clash!
    _create_swept_hose_mesh(
        f"Breech_HydLine_{side}",
        waypoints_gltf=[
            (bx(-0.0155), 0.704, 0.442),
            (bx(-0.0165), 0.706, 0.428),
            (bx(-0.0195), 0.710, 0.414),
            (bx(-0.0220), 0.715, 0.405),
        ],
        radius=0.0022,
        mat="MAT_BRAIDED_HOSE",
        parent=jnt_pitch,
        coll=coll,
    )

    # Perforated Barrel Cooling Jacket (true manifold slotted BMesh shroud, z in [0.475, 0.506])
    # Starts +5 mm ahead of Gimbal_YokeArm (z_max=0.470) and ends +5 mm behind recoiled YokeRing (0.511)!
    _create_slotted_cooling_jacket(
        f"Barrel_CoolingJacket_{side}",
        x_center=xb,
        y_center=yb,
        z_start=0.475,
        z_end=0.5055,
        r_inner=0.0202,
        r_outer=0.0235,
        mat="MAT_GUNMETAL_WEAPON",
        parent=jnt_pitch,
        coll=coll,
    )
    create_tube_between(
        f"Barrel_JacketFrontRing_{side}",
        (xb, yb, 0.5015),
        (xb, yb, 0.5060),
        outer_radius=0.0245,
        inner_radius=0.0202,
        mat="MAT_TITANIUM_MACHINED",
        segments=28,
        bevel=0.0005,
        parent=jnt_pitch,
        coll=coll,
    )

    # =========================================================================
    # 5. RECIPROCATING 40mm BARREL, RECOIL RODS & MUZZLE BRAKE (JNT_CANNON_RECOIL)
    #    - Barrel z_rear = 0.460 -> at -0.055 m recoil: z_rear = 0.405 m (+5 mm inside breech!)
    #    - Recoil yoke ring z in [0.566, 0.574] -> at -0.055 m recoil: [0.511, 0.519] (+5 mm clear!)
    #    - Muzzle brake ends at z_stowed = 0.606 m (<= 0.618 m; z_deployed = 0.826 m <= 0.838 m!)
    # =========================================================================
    _create_fluted_ordnance_barrel(
        f"Cannon_Barrel40mm_{side}",
        x_center=xb,
        y_center=yb,
        z_rear=0.460,
        z_flute_start=0.509,
        z_flute_end=0.562,
        z_front=0.576,
        r_outer=0.0185,
        r_inner=0.0148,
        mat="MAT_GUNMETAL_WEAPON",
        parent=jnt_recoil,
        coll=coll,
    )

    # Recoil yoke clamp collar on reciprocating barrel (z in [0.566, 0.574])
    create_tube_between(
        f"Recoil_BarrelYokeRing_{side}",
        (xb, yb, 0.566),
        (xb, yb, 0.574),
        outer_radius=0.0215,
        inner_radius=0.0184,
        mat="MAT_TITANIUM_MACHINED",
        segments=24,
        bevel=0.0006,
        parent=jnt_recoil,
        coll=coll,
    )
    # Reciprocating chrome recoil piston rods (z in [0.472, 0.571] -> at -0.055 m: [0.417, 0.516],
    # staying +9 mm ahead of RearCap inside fixed buffer barrel AND +5.8 mm radially clear of jacket!)
    for rtag, dx in (("In", -recoil_cyl_dx), ("Out", recoil_cyl_dx)):
        rx = bx(dx)
        create_cylinder_between(
            f"Recoil_ChromeRod_{rtag}_{side}",
            (rx, recoil_cyl_y, 0.472),
            (rx, recoil_cyl_y, 0.571),
            radius=0.0038,
            mat="MAT_STEEL_CHROME_ROD",
            segments=16,
            bevel=0.0004,
            parent=jnt_recoil,
            coll=coll,
        )
        create_cylinder_between(
            f"Recoil_YokeStrut_{rtag}_{side}",
            (bx(dx * 0.52), yb + 0.013, 0.570),
            (rx, recoil_cyl_y, 0.570),
            radius=0.0044,
            mat="MAT_TITANIUM_MACHINED",
            segments=14,
            bevel=0.0005,
            parent=jnt_recoil,
            coll=coll,
        )
        create_hex_bolt(
            f"Recoil_RodNut_{rtag}_{side}",
            pos_gltf=(rx, recoil_cyl_y, 0.571),
            normal_gltf=(0.0, 0.0, 1.0),
            radius=0.0044,
            height=0.0026,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_recoil,
            coll=coll,
        )

    # Dual-Chamber Multi-Port Tactical 40mm Muzzle Brake (strictly z in [0.574, 0.606]!)
    _create_ported_muzzle_brake(
        f"Cannon_MuzzleBrake_{side}",
        x_center=xb,
        y_center=yb,
        z_start=0.574,
        z_end=0.606,
        r_bore=0.0150,
        half_w=0.0215,
        half_h=0.0215,
        mat_body="MAT_GUNMETAL_WEAPON",
        mat_collar="MAT_TITANIUM_MACHINED",
        parent=jnt_recoil,
        coll=coll,
    )

    return {
        rail_name: jnt_rail,
        yaw_name: jnt_yaw,
        pitch_name: jnt_pitch,
        recoil_name: jnt_recoil,
    }


# ---------------------------------------------------------------------------
# Central Micro-Grapple Launcher & LiDAR Targeting Optics Pod Builder
# ---------------------------------------------------------------------------


def _build_grapple_and_optics_pod(
    jnt_weapons_attach: bpy.types.Object,
    joints_spec: dict[str, Any],
    coll: bpy.types.Collection,
) -> dict[str, bpy.types.Object]:
    """Build central micro-grapple launcher, coiled winch, 3-column telescoping lift well,
    unfolding optical shrouds, and rotating sapphire-lensed LiDAR turret.

    Phase 4 Guarantees:
    - Fixed GrappleWell side support stanchions descend to y = 0.642 m seating solidly into
      B1 Chassis_FrontBulkheadBridge_L/R (y_max = 0.645 m, 0 mm gap!) while clearing
      B1 FrontCollarLockLED and moving SpineFront across 0..+0.14 m.
    - 145 mm ACME lift screw retains 42.0 mm (>= 35 mm) engagement in raised BronzeNut at +0.085 m;
      twin chrome guide posts retain 34.0 mm (>= 25 mm) in UpperCollar & 45.0 mm in outer sleeves!
    - All moving pod geometry under JNT_GRAPPLE_ELEVATE stays strictly inside:
      |x| <= 0.065 m, y_stowed <= 0.822 m, z in [0.348, 0.452 m] (>= +13.5 mm behind B2
      Front_Steer_UpperClampCenter!).
    - Optics_ArmorShroud_L/R lower heel beveled/trimmed to y >= 0.7905 -> +5.8 mm clear of
      GrapplePod_SideBracket across 0..+48 deg unfold!
    """

    def jmeta(jname: str) -> dict[str, Any]:
        js = joints_spec[jname]
        return {
            "part": js["part"],
            "type": js["type"],
            "axis": js["axis"],
            "min": js["min"],
            "max": js["max"],
            "units": js["units"],
            "targets": js["targets"],
        }

    jnt_elev = make_joint_empty(
        "JNT_GRAPPLE_ELEVATE",
        joints_spec["JNT_GRAPPLE_ELEVATE"]["world_pos_gltf"],
        parent=jnt_weapons_attach,
        coll=coll,
        joint_meta=jmeta("JNT_GRAPPLE_ELEVATE"),
        display_size=0.042,
    )
    jnt_shroud_l = make_joint_empty(
        "JNT_OPTICS_SHROUD_L",
        joints_spec["JNT_OPTICS_SHROUD_L"]["world_pos_gltf"],
        parent=jnt_elev,
        coll=coll,
        joint_meta=jmeta("JNT_OPTICS_SHROUD_L"),
        display_size=0.032,
    )
    jnt_shroud_r = make_joint_empty(
        "JNT_OPTICS_SHROUD_R",
        joints_spec["JNT_OPTICS_SHROUD_R"]["world_pos_gltf"],
        parent=jnt_elev,
        coll=coll,
        joint_meta=jmeta("JNT_OPTICS_SHROUD_R"),
        display_size=0.032,
    )
    jnt_turret = make_joint_empty(
        "JNT_OPTICS_TURRET_YAW",
        joints_spec["JNT_OPTICS_TURRET_YAW"]["world_pos_gltf"],
        parent=jnt_elev,
        coll=coll,
        joint_meta=jmeta("JNT_OPTICS_TURRET_YAW"),
        display_size=0.035,
    )

    _, _, gz = [float(v) for v in joints_spec["JNT_GRAPPLE_ELEVATE"]["world_pos_gltf"]]
    # Canonical: gx = 0.0, gy = 0.79, gz = 0.42

    # =========================================================================
    # 1. FIXED CENTRAL 3-COLUMN TELESCOPING LIFT BASE WELL (JNT_WEAPONS_ATTACH)
    # =========================================================================
    well_y_bot = 0.666  # +8 mm above B1 SpineFront_FrontDockFlange (y_max = 0.658)
    well_y_top = 0.784
    well_h = well_y_top - well_y_bot
    well_y_mid = 0.5 * (well_y_bot + well_y_top)
    well_z_rear = 0.350
    well_z_front = 0.448  # +12.5 mm behind B2 Front_SpineAttach_BoltFlange (z_min = 0.4605)
    well_z_mid = 0.5 * (well_z_rear + well_z_front)
    well_len = well_z_front - well_z_rear  # 0.098 m
    z_col = 0.389  # Transverse lift-column plane (strictly above B1 SpineFront_InnerTiRail y<=0.614!)
    gp_x = 0.039   # Twin chrome guide column X offset (clears SideBracket & DeckBridge cleanly!)

    # Stepped well floor: rear shelf (z in [0.350, 0.375]) + forward shelf (z in [0.401, 0.448]) at y=0.666..0.674,
    # plus deepened central drive sump (z in [0.375, 0.401], y=0.640..0.648 -> +26 mm clear above B1 SpineFront!)
    create_box(
        "GrappleWell_FloorRear",
        size_gltf=(0.114, 0.008, 0.025),
        center_gltf=(0.0, well_y_bot + 0.004, 0.3625),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_weapons_attach,
        coll=coll,
        bevel=0.0012,
    )
    create_box(
        "GrappleWell_FloorFwd",
        size_gltf=(0.114, 0.008, 0.047),
        center_gltf=(0.0, well_y_bot + 0.004, 0.4245),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_weapons_attach,
        coll=coll,
        bevel=0.0012,
    )
    create_box(
        "GrappleWell_SumpFloor",
        size_gltf=(0.114, 0.008, 0.028),
        center_gltf=(0.0, 0.644, z_col),  # y in [0.640, 0.648], z in [0.375, 0.403]
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_weapons_attach,
        coll=coll,
        bevel=0.0012,
    )
    for btag, bz in (("Rear", 0.3755), ("Front", 0.4025)):
        create_box(
            f"GrappleWell_SumpBulkhead_{btag}",
            size_gltf=(0.114, 0.030, 0.005),
            center_gltf=(0.0, 0.657, bz),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_weapons_attach,
            coll=coll,
            bevel=0.0008,
        )

    # --- R6 P0-1: SOLID OUTBOARD SUPPORT STANCHIONS SEATING ONTO B1 Chassis_FrontBulkheadBridge ---
    # B1 Chassis_FrontBulkheadBridge_L/R occupies |x| in [0.0675, 0.1625], y in [0.615, 0.645], z in [0.333, 0.377].
    # Twin machined titanium legs step outboard from GrappleWell side rails at z in [0.352, 0.374]
    # and bolt cleanly down to y = 0.642 m (3.0 mm solid seat into B1 bridge -> 0 mm floating gap!).
    for stag, sx in (("L", 1.0), ("R", -1.0)):
        # Upper lateral tie shoulder from GrappleWell wall (|x|=0.056) out to stanchion leg (|x|=0.086)
        create_box(
            f"GrappleWell_SupportArm_{stag}",
            size_gltf=(0.032, 0.012, 0.022),
            center_gltf=(sx * 0.070, 0.672, 0.363),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_weapons_attach,
            coll=coll,
            bevel=0.0012,
        )
        # Vertical stanchion leg descending cleanly to y = 0.642 m (|x| in [0.072, 0.086])
        create_box(
            f"GrappleWell_SupportLeg_{stag}",
            size_gltf=(0.014, 0.034, 0.022),
            center_gltf=(sx * 0.079, 0.659, 0.363),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_weapons_attach,
            coll=coll,
            bevel=0.0012,
        )
        # Heavy bolted mounting foot pad seated at y in [0.642, 0.650 m] onto B1 FrontBulkheadBridge (y_max=0.645)!
        create_box(
            f"GrappleWell_SupportFoot_{stag}",
            size_gltf=(0.024, 0.008, 0.024),
            center_gltf=(sx * 0.080, 0.646, 0.363),  # |x| in [0.068, 0.092], y_min = 0.642 m!
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_weapons_attach,
            coll=coll,
            bevel=0.0010,
        )
        for fb_i, fz in enumerate((0.357, 0.369)):
            create_hex_bolt(
                f"GrappleWell_FootBolt_{stag}_{fb_i}",
                pos_gltf=(sx * 0.088, 0.650, fz),
                normal_gltf=(0.0, 1.0, 0.0),
                radius=0.0026,
                height=0.0018,
                mat="MAT_FASTENER_STEEL",
                parent=jnt_weapons_attach,
                coll=coll,
            )

    # 4 corner CNC structural vertical columns + upper & lower side frame rails (|x| in [0.055, 0.062])
    # Strictly outside moving SideBracket (|x| <= 0.0535 -> +1.5 mm lateral running clearance!)
    for stag, sx in (("L", 1.0), ("R", -1.0)):
        for ctag, cz in (("Rear", well_z_rear + 0.006), ("Front", well_z_front - 0.006)):
            create_box(
                f"GrappleWell_CornerCol_{stag}_{ctag}",
                size_gltf=(0.007, well_h, 0.011),
                center_gltf=(sx * 0.0585, well_y_mid, cz),
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                parent=jnt_weapons_attach,
                coll=coll,
                bevel=0.0010,
            )
        create_box(
            f"GrappleWell_RimFlange_{stag}",
            size_gltf=(0.007, 0.0065, well_len + 0.002),
            center_gltf=(sx * 0.0585, well_y_top - 0.001, well_z_mid),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_weapons_attach,
            coll=coll,
            bevel=0.0009,
        )
        create_box(
            f"GrappleWell_LowerSill_{stag}",
            size_gltf=(0.006, 0.010, well_len - 0.012),
            center_gltf=(sx * 0.0585, well_y_bot + 0.013, well_z_mid),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_weapons_attach,
            coll=coll,
            bevel=0.0008,
        )
        create_cylinder_between(
            f"GrappleWell_SideTruss_{stag}",
            (sx * 0.0585, well_y_bot + 0.012, well_z_rear + 0.010),
            (sx * 0.0585, well_y_top - 0.006, well_z_front - 0.010),
            radius=0.0028,
            mat="MAT_TITANIUM_MACHINED",
            segments=10,
            bevel=0.0004,
            parent=jnt_weapons_attach,
            coll=coll,
        )
        for b_i, bz in enumerate((0.362, 0.399, 0.436)):
            create_hex_bolt(
                f"GrappleWell_RimBolt_{stag}_{b_i}",
                pos_gltf=(sx * 0.0585, well_y_top + 0.0022, bz),
                normal_gltf=(0.0, 1.0, 0.0),
                radius=0.0022,
                height=0.0014,
                mat="MAT_FASTENER_STEEL",
                parent=jnt_weapons_attach,
                coll=coll,
            )
    # Recessed lower front/rear crossbars + deck-stop rest rails (y in [0.742, 0.749] -> +4 mm below ElevatorDeck!)
    for btag, bz in (("Rear", well_z_rear + 0.0055), ("Front", well_z_front - 0.0055)):
        create_box(
            f"GrappleWell_StopCrossbar_{btag}",
            size_gltf=(0.110, 0.007, 0.009),
            center_gltf=(0.0, 0.7455, bz),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_weapons_attach,
            coll=coll,
            bevel=0.0008,
        )
        create_box(
            f"GrappleWell_BotCrossbar_{btag}",
            size_gltf=(0.110, 0.012, 0.009),
            center_gltf=(0.0, well_y_bot + 0.013, bz),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_weapons_attach,
            coll=coll,
            bevel=0.0009,
        )

    # --- R6 P0-2: FULL-HEIGHT CENTRAL ACME DRIVE HOUSING, RAISED BRONZE NUT & TELESCOPING GUIDE TUBES ---
    # Fixed hollow central ACME drive tower (y in [0.644, 0.744], inner bore clears ACME screw r_major=0.0058)
    create_tube_between(
        "GrappleWell_MotorBase",
        (0.0, 0.644, z_col),
        (0.0, 0.744, z_col),
        outer_radius=0.0112,
        inner_radius=0.0064,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=22,
        bevel=0.0008,
        parent=jnt_weapons_attach,
        coll=coll,
    )
    # Raised hollow flanged bronze ACME drive nut (y in [0.742, 0.784 m] = 42.0 mm height!)
    # At +0.085 m full elevation, GrappleLift_AcmeScrew (y_min=0.731) fills 100% of BronzeNut (42 mm >= 35 mm!)
    create_tube_between(
        "GrappleWell_BronzeNut",
        (0.0, 0.742, z_col),
        (0.0, 0.784, z_col),
        outer_radius=0.0096,
        inner_radius=0.0060,
        mat="MAT_COPPER_COIL",
        segments=20,
        bevel=0.0006,
        parent=jnt_weapons_attach,
        coll=coll,
    )
    # Transverse titanium structural bridge tying MotorBase & twin GuideTubes solidly into the well walls!
    create_box(
        "GrappleWell_ColumnTieBridge",
        size_gltf=(0.112, 0.010, 0.014),
        center_gltf=(0.0, 0.736, z_col),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_weapons_attach,
        coll=coll,
        bevel=0.0008,
    )
    # Dual precision honed-titanium fixed outer guide cylinders + raised bronze wiper collars
    # (y in [0.646, 0.784 m], UpperCollar y in [0.750, 0.784 m] -> 34 mm collar / 45 mm tube overlap at +0.085 m!)
    for stag, sx in (("L", 1.0), ("R", -1.0)):
        create_tube_between(
            f"GrappleWell_GuideTube_{stag}",
            (sx * gp_x, 0.646, z_col),
            (sx * gp_x, 0.784, z_col),
            outer_radius=0.0068,
            inner_radius=0.0050,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0005,
            parent=jnt_weapons_attach,
            coll=coll,
        )
        create_tube_between(
            f"GrappleWell_UpperCollar_{stag}",
            (sx * gp_x, 0.750, z_col),
            (sx * gp_x, 0.784, z_col),
            outer_radius=0.0076,
            inner_radius=0.0050,
            mat="MAT_COPPER_COIL",
            segments=18,
            bevel=0.0005,
            parent=jnt_weapons_attach,
            coll=coll,
        )

    # =========================================================================
    # 2. ELEVATING TELESCOPING POD, MICRO-GRAPPLE & WINCH (JNT_GRAPPLE_ELEVATE)
    #    Strict Stowed Z Bounds: z in [0.350, 0.4515 m] (>= +13.5 mm clear of B2 UpperClamp!)
    # =========================================================================
    # Dual hardened chrome telescoping guide posts (y_stowed in [0.654, 0.788 m], len = 134 mm!)
    # At +0.085 m full lift -> y in [0.739, 0.873 m]: 34 mm full UpperCollar + 45 mm GuideTube overlap!
    for stag, sx in (("L", 1.0), ("R", -1.0)):
        create_cylinder_between(
            f"GrappleLift_GuidePost_{stag}",
            (sx * gp_x, 0.654, z_col),
            (sx * gp_x, 0.788, z_col),
            radius=0.0046,
            mat="MAT_STEEL_CHROME_ROD",
            segments=16,
            bevel=0.0004,
            parent=jnt_elev,
            coll=coll,
        )
        # Upper machined mounting boss seating guide post top into UpperDeckBridge
        create_cylinder_between(
            f"GrappleLift_PostCap_{stag}",
            (sx * gp_x, 0.785, z_col),
            (sx * gp_x, 0.790, z_col),
            radius=0.0065,
            mat="MAT_TITANIUM_MACHINED",
            segments=14,
            bevel=0.0004,
            parent=jnt_elev,
            coll=coll,
        )

    # Central vertical ACME chrome lift screw (len = 0.145 m, y_stowed in [0.646, 0.791 m]!)
    # At +0.085 m full lift -> y in [0.731, 0.876 m]: 42.0 mm (100%!) engagement inside BronzeNut!
    _create_acme_lead_screw(
        "GrappleLift_AcmeScrew",
        p_start_gltf=(0.0, 0.646, z_col),
        p_end_gltf=(0.0, 0.791, z_col),
        r_minor=0.0044,
        r_major=0.0056,
        num_threads=32,
        mat="MAT_STEEL_CHROME_ROD",
        parent=jnt_elev,
        coll=coll,
        t_thread_start=0.04,
        t_thread_end=0.95,
        segments=14,
    )

    # Split CNC Elevator Deck Chassis Tray (y in [0.753, 0.761], z in [0.350, 0.446])
    # Cleanly frames the 3 fixed lift columns at z_col=0.389 with zero stowed overlap!
    create_box(
        "GrapplePod_ElevatorDeck_Rear",
        size_gltf=(0.096, 0.008, 0.026),
        center_gltf=(0.0, 0.757, 0.363),  # z in [0.350, 0.376]
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_elev,
        coll=coll,
        bevel=0.0010,
    )
    deck_fwd_xz = [
        (-0.048, 0.402),
        (0.048, 0.402),
        (0.048, 0.434),
        (0.032, 0.446),
        (-0.032, 0.446),
        (-0.048, 0.434),
    ]
    create_extruded_profile_xz(
        "GrapplePod_ElevatorDeck_Fwd",
        deck_fwd_xz,
        y_center=0.757,
        y_thickness=0.008,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_elev,
        coll=coll,
        bevel=0.0010,
    )
    # Twin longitudinal inner deck bridges spanning z in [0.374, 0.404] cleanly BETWEEN BronzeNut & GuideTubes
    for stag, sx in (("L", 1.0), ("R", -1.0)):
        create_box(
            f"GrapplePod_DeckBridge_{stag}",
            size_gltf=(0.016, 0.008, 0.030),
            center_gltf=(sx * 0.021, 0.757, z_col),  # |x| in [0.013, 0.029]
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_elev,
            coll=coll,
            bevel=0.0008,
        )

    # R6 P1-1: Side guard brackets trimmed to y in [0.758, 0.784] (|x| in [0.0485, 0.0535], z in [0.356, 0.444])
    # Leaves +5.8 mm clearance for unfolding Optics_ArmorShroud_L/R across 0..+48 deg!
    for stag, sx in (("L", 1.0), ("R", -1.0)):
        create_box(
            f"GrapplePod_SideBracket_{stag}",
            size_gltf=(0.0050, 0.026, 0.088),
            center_gltf=(sx * 0.0510, 0.771, 0.400),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_elev,
            coll=coll,
            bevel=0.0008,
        )
        # Dedicated front & rear hinge clevis ears rising to shroud pivot at z = 0.386 / 0.446
        for etag, ez in (("Rear", 0.388), ("Front", 0.444)):
            create_box(
                f"GrapplePod_HingeEar_{etag}_{stag}",
                size_gltf=(0.0055, 0.012, 0.0055),
                center_gltf=(sx * 0.0530, 0.787, ez),
                mat="MAT_TITANIUM_MACHINED",
                parent=jnt_elev,
                coll=coll,
                bevel=0.0006,
            )
        # Coaxial shroud hinge chrome pin right on JNT_OPTICS_SHROUD_L/R (x=±0.055, y=0.790)
        create_cylinder_between(
            f"GrapplePod_ShroudHingePin_{stag}",
            (sx * 0.055, 0.790, 0.386),
            (sx * 0.055, 0.790, 0.446),
            radius=0.0026,
            mat="MAT_STEEL_CHROME_ROD",
            segments=12,
            bevel=0.0003,
            parent=jnt_elev,
            coll=coll,
        )

    # Recessed Titanium Micro-Grapple Launcher Barrel (R6 P0-6: shifted rearward to z in [0.402, 0.443]!)
    create_tube_between(
        "Grapple_LauncherTube",
        (0.0, 0.773, 0.402),
        (0.0, 0.773, 0.443),
        outer_radius=0.0110,
        inner_radius=0.0076,
        mat="MAT_TITANIUM_MACHINED",
        segments=24,
        bevel=0.0006,
        parent=jnt_elev,
        coll=coll,
    )
    create_tube_between(
        "Grapple_MuzzleCollar",
        (0.0, 0.773, 0.435),
        (0.0, 0.773, 0.444),
        outer_radius=0.0124,
        inner_radius=0.0076,
        mat="MAT_GUNMETAL_WEAPON",
        segments=20,
        bevel=0.0006,
        parent=jnt_elev,
        coll=coll,
    )

    # Twin-Prong Titanium Micro-Grapple Hook Head seated at launcher muzzle (strictly z <= 0.4515 <= 0.452 m!)
    create_cylinder_between(
        "Grapple_DartShaft",
        (0.0, 0.773, 0.410),
        (0.0, 0.773, 0.445),
        radius=0.0040,
        mat="MAT_STEEL_CHROME_ROD",
        segments=14,
        bevel=0.0004,
        parent=jnt_elev,
        coll=coll,
    )
    create_cylinder_between(
        "Grapple_DartTip",
        (0.0, 0.773, 0.444),
        (0.0, 0.773, 0.4515),
        radius=0.0042,
        radius2=0.0008,
        mat="MAT_TITANIUM_MACHINED",
        segments=8,
        bevel=0.0002,
        parent=jnt_elev,
        coll=coll,
    )
    for stag, sx in (("L", 1.0), ("R", -1.0)):
        prong_xz = [
            (sx * 0.003, 0.4455),
            (sx * 0.0075, 0.4505),
            (sx * 0.022, 0.440),
            (sx * 0.0245, 0.432),
            (sx * 0.017, 0.436),
            (sx * 0.0055, 0.441),
        ]
        create_extruded_profile_xz(
            f"Grapple_HookProng_{stag}",
            prong_xz,
            y_center=0.773,
            y_thickness=0.0050,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_elev,
            coll=coll,
            bevel=0.0007,
        )

    # Dual flanking pneumatic CO2/N2 launch canisters beside grapple barrel (strictly z <= 0.448!)
    for stag, sx in (("L", 1.0), ("R", -1.0)):
        create_cylinder_between(
            f"Grapple_GasCanister_{stag}",
            (sx * 0.024, 0.773, 0.404),
            (sx * 0.024, 0.773, 0.442),
            radius=0.0064,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=18,
            bevel=0.0007,
            parent=jnt_elev,
            coll=coll,
        )
        create_cylinder_between(
            f"Grapple_GasValve_{stag}",
            (sx * 0.024, 0.773, 0.440),
            (sx * 0.024, 0.773, 0.448),
            radius=0.0046,
            mat="MAT_COPPER_COIL",
            segments=14,
            bevel=0.0005,
            parent=jnt_elev,
            coll=coll,
        )

    # Rear Coiled High-Tensile Cable Winch Drum (z = 0.364, r_flange = 0.0120 -> z in [0.352, 0.376]!)
    _create_coiled_winch_drum(
        "Grapple_Winch",
        center_gltf=(0.0, 0.773, 0.364),
        half_width_x=0.028,
        r_cable_core=0.0095,
        r_flange=0.0120,
        parent=jnt_elev,
        coll=coll,
    )
    # High-tensile cable lead routing cleanly past central nut column into grapple breech
    _create_swept_hose_mesh(
        "Grapple_CableLead",
        waypoints_gltf=[
            (0.0, 0.782, 0.368),
            (0.012, 0.780, 0.382),
            (0.012, 0.778, 0.396),
            (0.0, 0.774, 0.404),
        ],
        radius=0.0016,
        mat="MAT_BRAIDED_HOSE",
        parent=jnt_elev,
        coll=coll,
        subdiv_per_seg=3,
        ring_segments=8,
    )

    # Upper Bridge & Optics Turret Pedestal Bearing Collar (y in [0.786, 0.794], +2.0 mm above fixed BronzeNut!)
    create_box(
        "GrapplePod_UpperDeckBridge",
        size_gltf=(0.096, 0.0055, 0.084),
        center_gltf=(0.0, 0.78875, 0.402),  # z in [0.360, 0.444]
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_elev,
        coll=coll,
        bevel=0.0009,
    )
    create_cylinder_between(
        "Optics_PedestalCollar",
        (0.0, 0.7905, gz),
        (0.0, 0.7950, gz),
        radius=0.0245,
        mat="MAT_TITANIUM_MACHINED",
        segments=28,
        bevel=0.0007,
        parent=jnt_elev,
        coll=coll,
    )

    # =========================================================================
    # 3. UNFOLDING ARMORED OPTICAL SHROUD CHEEKS (JNT_OPTICS_SHROUD_L/R)
    #    - R6 P1-1: Lower heel trimmed cleanly above y >= 0.7905 & |x| >= 0.0550
    #      so unfolding +45/+48 deg clears GrapplePod_SideBracket by +5.8 mm!
    #    - Strictly z in [0.366, 0.450] (<= 0.452 m), y <= 0.821 m (<= 0.822 m)!
    # =========================================================================
    for stag, sx, jnt_shroud in (("L", 1.0, jnt_shroud_l), ("R", -1.0, jnt_shroud_r)):
        bm = bmesh.new()
        z_a, z_b = 0.366, 0.450
        if sx > 0:
            sec_xy = [
                (0.0550, 0.7905),
                (0.0600, 0.7905),
                (0.0630, 0.8000),
                (0.0600, 0.8160),
                (0.0470, 0.8210),
                (0.0420, 0.8180),
                (0.0535, 0.8110),
                (0.0555, 0.7970),
            ]
        else:
            sec_xy = [
                (-0.0600, 0.7905),
                (-0.0550, 0.7905),
                (-0.0555, 0.7970),
                (-0.0535, 0.8110),
                (-0.0420, 0.8180),
                (-0.0470, 0.8210),
                (-0.0600, 0.8160),
                (-0.0630, 0.8000),
            ]
        v_rear = [
            bm.verts.new(
                gltf_to_blender_pos(
                    (
                        px * (0.96 if py > 0.805 else 1.0),
                        py - (0.004 if py > 0.808 else 0.0),
                        z_a,
                    )
                )
            )
            for px, py in sec_xy
        ]
        v_mid = [
            bm.verts.new(gltf_to_blender_pos((px, py, 0.412)))
            for px, py in sec_xy
        ]
        v_front = [
            bm.verts.new(
                gltf_to_blender_pos(
                    (
                        px * (0.94 if py > 0.800 else 0.99),
                        py - (0.006 if py > 0.808 else 0.0),
                        z_b,
                    )
                )
            )
            for px, py in sec_xy
        ]
        m = len(sec_xy)
        bm.faces.new(list(reversed(v_rear)))
        bm.faces.new(v_front)
        for i in range(m):
            j = (i + 1) % m
            bm.faces.new((v_rear[i], v_rear[j], v_mid[j], v_mid[i]))
            bm.faces.new((v_mid[i], v_mid[j], v_front[j], v_front[i]))

        centroid = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / len(bm.verts)
        for v in bm.verts:
            v.co -= centroid
        _finalize_mesh_object(
            f"Optics_ArmorShroud_{stag}",
            bm,
            "MAT_ARMOR_CERAMIC",
            jnt_shroud,
            coll,
            world_matrix_blender=Matrix.Translation(centroid),
            bevel=0.0012,
            bevel_segments=2,
        )
        # Machined titanium hinge knuckles seated cleanly BETWEEN the rear/front clevis ears
        for ktag, kz in (("Rear", 0.398), ("Front", 0.434)):
            create_tube_between(
                f"Optics_ShroudKnuckle_{ktag}_{stag}",
                (sx * 0.055, 0.790, kz - 0.005),
                (sx * 0.055, 0.790, kz + 0.005),
                outer_radius=0.0045,
                inner_radius=0.0028,
                mat="MAT_TITANIUM_MACHINED",
                segments=14,
                bevel=0.0004,
                parent=jnt_shroud,
                coll=coll,
            )

    # =========================================================================
    # 4. ROTATING SAPPHIRE-LENSED LiDAR & THERMAL TURRET (JNT_OPTICS_TURRET_YAW)
    #    Pivot at [0.0, 0.815, 0.42]; turret strictly y <= 0.821 m, z <= 0.4505 m!
    # =========================================================================
    create_cylinder_between(
        "OpticsTurret_BaseRing",
        (0.0, 0.7945, gz),
        (0.0, 0.7980, gz),
        radius=0.023,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=24,
        bevel=0.0006,
        parent=jnt_turret,
        coll=coll,
    )
    turret_plan_xz = [
        (-0.025, 0.388),
        (0.025, 0.388),
        (0.034, 0.406),
        (0.034, 0.434),
        (0.023, 0.445),
        (-0.023, 0.445),
        (-0.034, 0.434),
        (-0.034, 0.406),
    ]
    create_extruded_profile_xz(
        "OpticsTurret_Body",
        turret_plan_xz,
        y_center=0.8075,
        y_thickness=0.021,
        mat="MAT_CARBON_MATTE",
        parent=jnt_turret,
        coll=coll,
        bevel=0.0016,
    )
    brow_xz = [
        (-0.019, 0.394),
        (0.019, 0.394),
        (0.027, 0.410),
        (0.027, 0.432),
        (0.018, 0.442),
        (-0.018, 0.442),
        (-0.027, 0.432),
        (-0.027, 0.410),
    ]
    create_extruded_profile_xz(
        "OpticsTurret_TopBrow",
        brow_xz,
        y_center=0.8195,
        y_thickness=0.0030,
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_turret,
        coll=coll,
        bevel=0.0007,
    )

    lens_y = 0.8075
    create_tube_between(
        "OpticsTurret_MainBezel",
        (0.0, lens_y, 0.440),
        (0.0, lens_y, 0.4500),
        outer_radius=0.0104,
        inner_radius=0.0082,
        mat="MAT_TITANIUM_MACHINED",
        segments=24,
        bevel=0.0005,
        parent=jnt_turret,
        coll=coll,
    )
    create_cylinder_between(
        "OpticsTurret_SapphireLens",
        (0.0, lens_y, 0.442),
        (0.0, lens_y, 0.4492),
        radius=0.0081,
        mat="MAT_OPTIC_LENS",
        segments=24,
        bevel=0.0009,
        parent=jnt_turret,
        coll=coll,
    )
    create_tube_between(
        "OpticsTurret_CyanLockRing",
        (0.0, lens_y, 0.4484),
        (0.0, lens_y, 0.4505),
        outer_radius=0.0096,
        inner_radius=0.0085,
        mat="MAT_EMISSIVE_CYAN",
        segments=28,
        bevel=0.0002,
        parent=jnt_turret,
        coll=coll,
    )

    for stag, sx, accent_mat in (
        ("Thermal_L", 0.0195, "MAT_EMISSIVE_CYAN"),
        ("Laser_R", -0.0195, "MAT_EMISSIVE_AMBER"),
    ):
        create_tube_between(
            f"OpticsTurret_SubBezel_{stag}",
            (sx, lens_y, 0.438),
            (sx, lens_y, 0.4475),
            outer_radius=0.0060,
            inner_radius=0.0044,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0004,
            parent=jnt_turret,
            coll=coll,
        )
        create_cylinder_between(
            f"OpticsTurret_SubLens_{stag}",
            (sx, lens_y, 0.440),
            (sx, lens_y, 0.4468),
            radius=0.0043,
            mat="MAT_OPTIC_LENS",
            segments=18,
            bevel=0.0005,
            parent=jnt_turret,
            coll=coll,
        )
        create_tube_between(
            f"OpticsTurret_SubRing_{stag}",
            (sx, lens_y, 0.4460),
            (sx, lens_y, 0.4478),
            outer_radius=0.0053,
            inner_radius=0.0045,
            mat=accent_mat,
            segments=18,
            bevel=0.0002,
            parent=jnt_turret,
            coll=coll,
        )

    for f_i in range(5):
        fx = -0.016 + f_i * 0.008
        create_box(
            f"OpticsTurret_HeatFin_{f_i}",
            size_gltf=(0.0024, 0.014, 0.0055),
            center_gltf=(fx, 0.8075, 0.386),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_turret,
            coll=coll,
            bevel=0.0004,
        )

    return {
        "JNT_GRAPPLE_ELEVATE": jnt_elev,
        "JNT_OPTICS_SHROUD_L": jnt_shroud_l,
        "JNT_OPTICS_SHROUD_R": jnt_shroud_r,
        "JNT_OPTICS_TURRET_YAW": jnt_turret,
    }


# ---------------------------------------------------------------------------
# Internal & Public Subsystem Build Entrypoints (R6 P0-8 Compliant!)
# ---------------------------------------------------------------------------


def _build_internal(clear: bool = True) -> dict[str, Any]:
    """Build the full Batpod MK-IV Tactical Weapons & Micro-Grapple/LiDAR Pod hierarchy."""
    if clear:
        clear_scene()

    datums_spec = load_datums()
    trans_spec = load_transformation_spec()
    joints_spec = trans_spec["joints"]
    datums_map = datums_spec["datums"]

    coll = ensure_collection("B6_Weapons")

    root_js = joints_spec["JNT_WEAPONS_ATTACH"]
    jnt_weapons_attach = make_joint_empty(
        "JNT_WEAPONS_ATTACH",
        root_js["world_pos_gltf"],
        parent=None,
        coll=coll,
        joint_meta={
            "part": root_js["part"],
            "type": root_js["type"],
            "axis": root_js["axis"],
            "min": root_js["min"],
            "max": root_js["max"],
            "units": root_js["units"],
            "targets": root_js["targets"],
        },
        display_size=0.06,
    )

    datum_objs: dict[str, bpy.types.Object] = {}
    for dname in ("DATUM_WEAPON_BAY_MOUNT_L", "DATUM_WEAPON_BAY_MOUNT_R", "DATUM_GRAPPLE_MOUNT"):
        datum_objs[dname] = make_joint_empty(
            dname,
            datums_map[dname],
            parent=jnt_weapons_attach,
            coll=coll,
            display_size=0.025,
        )

    joints: dict[str, bpy.types.Object] = {"JNT_WEAPONS_ATTACH": jnt_weapons_attach}

    joints.update(
        _build_autocannon_side(
            side="L",
            sign=1.0,
            mount_pos=datums_map["DATUM_WEAPON_BAY_MOUNT_L"],
            jnt_weapons_attach=jnt_weapons_attach,
            joints_spec=joints_spec,
            coll=coll,
        )
    )
    joints.update(
        _build_autocannon_side(
            side="R",
            sign=-1.0,
            mount_pos=datums_map["DATUM_WEAPON_BAY_MOUNT_R"],
            jnt_weapons_attach=jnt_weapons_attach,
            joints_spec=joints_spec,
            coll=coll,
        )
    )
    joints.update(
        _build_grapple_and_optics_pod(
            jnt_weapons_attach=jnt_weapons_attach,
            joints_spec=joints_spec,
            coll=coll,
        )
    )

    bpy.context.view_layer.update()
    return {
        "root": jnt_weapons_attach,
        "joints": joints,
        "datums": datum_objs,
        "collection": coll,
    }


def build(clear: bool = True) -> list[bpy.types.Object]:
    """Build & verify the weapons subsystem; returns `[JNT_WEAPONS_ATTACH]` for build_all.py."""
    res = _build_internal(clear=clear)
    verify_weapons_assembly(res)
    return [res["root"]]


# ---------------------------------------------------------------------------
# Strict Geometric, Kinematic & Anchoring Self-Verification
# ---------------------------------------------------------------------------


def verify_weapons_assembly(result: dict[str, Any]) -> None:
    """Verify all 13 joint coordinates (<= 0.1 mm), B1 anchoring, rail/lift engagement,
    stowed bay envelopes, grapple pod clearance, and zero CURVE objects.
    """
    datums_spec = load_datums()
    trans_spec = load_transformation_spec()
    joints_spec = trans_spec["joints"]
    datums_map = datums_spec["datums"]

    root = result["root"]
    joints = result["joints"]
    datums = result["datums"]
    bpy.context.view_layer.update()

    # 1. Verify every weapons joint coordinate & parent
    expected_jnts = [k for k, v in joints_spec.items() if v["part"] == "weapons"]
    missing = set(expected_jnts) - set(joints.keys())
    if missing:
        raise AssertionError(f"Missing required weapons joints: {sorted(missing)}")

    max_pos_err_mm = 0.0
    for jname in expected_jnts:
        obj = joints[jname]
        exp_pos = joints_spec[jname]["world_pos_gltf"]
        act_pos = blender_to_gltf_pos(obj.matrix_world.translation)
        err_mm = math.dist(exp_pos, act_pos) * 1000.0
        max_pos_err_mm = max(max_pos_err_mm, err_mm)
        if err_mm > 0.1:
            raise AssertionError(
                f"Joint {jname} position error {err_mm:.3f} mm > 0.1 mm "
                f"(expected {exp_pos}, got {act_pos})"
            )
        exp_parent = joints_spec[jname]["parent"]
        if jname != "JNT_WEAPONS_ATTACH":
            act_parent = obj.parent.name if obj.parent else None
            if act_parent != exp_parent:
                raise AssertionError(
                    f"Joint {jname} parent mismatch: expected {exp_parent}, got {act_parent}"
                )

    for dname, dobj in datums.items():
        exp_d = datums_map[dname]
        act_d = blender_to_gltf_pos(dobj.matrix_world.translation)
        err_mm = math.dist(exp_d, act_d) * 1000.0
        if err_mm > 0.1:
            raise AssertionError(f"Datum {dname} error {err_mm:.3f} mm > 0.1 mm")

    all_objs = collect_hierarchy([root])
    curve_objs = [o.name for o in all_objs if o.type == "CURVE"]
    if curve_objs:
        raise AssertionError(f"CURVE objects must be true BMesh MESHes (R6 P2-2): {curve_objs}")

    # 2. Verify stowed Left & Right cannon bay envelopes (allowing B1 mount flanges to |x|>=0.234)
    left_bay_objs = [
        o for o in all_objs if o.type == "MESH" and world_aabb_gltf([o])["center"][0] > 0.10
    ]
    right_bay_objs = [
        o for o in all_objs if o.type == "MESH" and world_aabb_gltf([o])["center"][0] < -0.10
    ]
    aabb_l = world_aabb_gltf(left_bay_objs)
    aabb_r = world_aabb_gltf(right_bay_objs)

    for tag, bb, x_lo, x_hi in (
        ("Left cannon bay", aabb_l, 0.234, 0.335),
        ("Right cannon bay", aabb_r, -0.335, -0.234),
    ):
        if not (x_lo - 1e-4 <= bb["min"][0] and bb["max"][0] <= x_hi + 1e-4):
            raise AssertionError(f"{tag} X out of [{x_lo}, {x_hi}]: {bb}")
        if not (0.611 - 1e-4 <= bb["min"][1] and bb["max"][1] <= 0.735 + 1e-4):
            raise AssertionError(f"{tag} Y out of [0.611, 0.735]: {bb}")
        if not (0.338 - 1e-4 <= bb["min"][2] and bb["max"][2] <= 0.640 + 1e-4):
            raise AssertionError(f"{tag} Z out of [0.338, 0.640]: {bb}")

    # 3. Verify stowed muzzle tip z <= 0.618 m (deployed <= 0.838 m)
    recoil_l = collect_hierarchy([joints["JNT_CANNON_RECOIL_L"]])
    aabb_recoil_l = world_aabb_gltf(recoil_l)
    if aabb_recoil_l["max"][2] > 0.618 + 1e-4:
        raise AssertionError(
            f"Stowed muzzle Z {aabb_recoil_l['max'][2]:.4f} > 0.618 m limit!"
        )

    # 4. Verify rail carriage bushing/ball-nut clearance behind FrontPillow at +0.22 m
    by_name = {o.name: o for o in all_objs}
    fp_bb = world_aabb_gltf([by_name["Guideway_FrontPillow_L"]])
    car_bb = world_aabb_gltf(
        [
            by_name["Carriage_BushingBlock_L"],
            by_name["Carriage_GuideSleeve_In_L"],
            by_name["Carriage_BallNut_Front_L"],
        ]
    )
    rail_front_gap = fp_bb["min"][2] - (car_bb["max"][2] + 0.22)
    if rail_front_gap < 0.0095:
        raise AssertionError(
            f"Rail carriage clearance before FrontPillow at +0.22 m is {rail_front_gap*1000:.2f} mm < 10 mm!"
        )

    # 5. Verify B1 physical anchoring (flange |x| <= 0.236, grapple foot y <= 0.644)
    flange_bb = world_aabb_gltf([by_name["Guideway_MountFlange_L"]])
    if flange_bb["min"][0] > 0.236 + 1e-4:
        raise AssertionError(f"Guideway_MountFlange_L fails to seat onto B1 |x|=0.236: {flange_bb}")
    foot_bb = world_aabb_gltf([by_name["GrappleWell_SupportFoot_L"]])
    if foot_bb["min"][1] > 0.644 + 1e-4:
        raise AssertionError(f"GrappleWell_SupportFoot_L fails to seat onto B1 y=0.645: {foot_bb}")

    # 6. Verify grapple lift engagement at +0.085 m
    acme_bb = world_aabb_gltf([by_name["GrappleLift_AcmeScrew"]])
    nut_bb = world_aabb_gltf([by_name["GrappleWell_BronzeNut"]])
    acme_engage = min(acme_bb["max"][1] + 0.085, nut_bb["max"][1]) - max(
        acme_bb["min"][1] + 0.085, nut_bb["min"][1]
    )
    if acme_engage < 0.035 - 1e-4:
        raise AssertionError(f"ACME screw engagement at +0.085 m is {acme_engage*1000:.1f} mm < 35 mm!")

    gp_bb = world_aabb_gltf([by_name["GrappleLift_GuidePost_L"]])
    uc_bb = world_aabb_gltf([by_name["GrappleWell_UpperCollar_L"]])
    gp_engage = min(gp_bb["max"][1] + 0.085, uc_bb["max"][1]) - max(
        gp_bb["min"][1] + 0.085, uc_bb["min"][1]
    )
    if gp_engage < 0.025 - 1e-4:
        raise AssertionError(f"GuidePost engagement at +0.085 m is {gp_engage*1000:.1f} mm < 25 mm!")

    # 7. Verify stowed Grapple / LiDAR moving pod bounds (clears B2 UpperClamp z_min=0.465!)
    grapple_moving = collect_hierarchy([joints["JNT_GRAPPLE_ELEVATE"]])
    aabb_g = world_aabb_gltf(grapple_moving)
    if max(abs(aabb_g["min"][0]), abs(aabb_g["max"][0])) > 0.065 + 1e-4:
        raise AssertionError(f"Grapple pod |x| > 0.065 m: {aabb_g}")
    if aabb_g["max"][1] > 0.822 + 1e-4:
        raise AssertionError(f"Grapple pod y_max > 0.822 m: {aabb_g}")
    if aabb_g["min"][2] < 0.348 - 1e-4 or aabb_g["max"][2] > 0.452 + 1e-4:
        raise AssertionError(f"Grapple pod Z out of [0.348, 0.452]: {aabb_g}")

    # 8. Verify overall cruise envelope
    env = datums_spec["part_envelopes_cruise"]["weapons"]
    aabb_all = world_aabb_gltf(all_objs)
    for i, ax in enumerate(("X", "Y", "Z")):
        if aabb_all["min"][i] < env["min"][i] - 1e-4 or aabb_all["max"][i] > env["max"][i] + 1e-4:
            raise AssertionError(
                f"Overall weapons {ax} outside part_envelopes_cruise {env}: {aabb_all}"
            )

    print("[B6 VERIFY] PASS!")
    print(f"  Joints verified: {len(expected_jnts)} (max pos error: {max_pos_err_mm:.4f} mm)")
    print(f"  Left cannon stowed AABB:   min={aabb_l['min']}  max={aabb_l['max']}")
    print(f"  Right cannon stowed AABB:  min={aabb_r['min']}  max={aabb_r['max']}")
    print(f"  Stowed muzzle Z:           {aabb_recoil_l['max'][2]:.4f} m (deployed: {aabb_recoil_l['max'][2]+0.22:.4f} m)")
    print(f"  Rail front stop clearance: +{rail_front_gap*1000:.1f} mm @ +0.22 m")
    print(f"  ACME / GuidePost engage:   {acme_engage*1000:.1f} mm / {gp_engage*1000:.1f} mm @ +0.085 m")
    print(f"  Grapple moving pod AABB:   min={aabb_g['min']}  max={aabb_g['max']}")
    print(f"  Overall weapons AABB:      min={aabb_all['min']}  max={aabb_all['max']}")


def build_and_export() -> dict[str, Any]:
    """Build, verify, batch-export weapons.glb + weapons.manifest.json, and render review sheet."""
    res = _build_internal(clear=True)
    verify_weapons_assembly(res)

    manifest = export_part_glb_and_manifest("weapons", [res["root"]])
    print(
        f"[B6 EXPORT] public/models/{manifest['glb_file']} "
        f"({manifest['glb_size_bytes'] / 1024.0:.1f} KB, "
        f"{manifest['mesh_count']} batched meshes / {manifest.get('unbatched_mesh_count', '?')} raw, "
        f"{manifest['total_tris']} tris)"
    )

    render_path = render_review_sheet(
        "weapons",
        [res["root"]],
        tile_w=640,
        tile_h=360,
        samples=24,
    )
    print(f"[B6 RENDER] {render_path}")
    return manifest


def main() -> dict[str, Any]:
    return build_and_export()


if __name__ == "__main__":
    main()
