"""Agent B3 — Rear Swingarm, Hybrid Electric-Turbine Powertrain, Variable Thruster
& Rear Oversized 0.78m x 0.42m Wheel Builder (Headless Blender 5.3 bpy — Phase 4 Remediated).

Exports TWO independent root branches into `public/models/rear_powertrain.glb`:
  Branch A (Fixed on chassis core):
    JNT_POWERTRAIN_ATTACH -> JNT_THRUSTER_ROOT -> JNT_THRUSTER_PETAL_0..5
  Branch B (Telescopes with JNT_SPINE_REAR_EXTEND):
    JNT_REAR_SPINE_ATTACH
      ├── JNT_REAR_SHOCK_UPPER
      └── JNT_REAR_SWINGARM
            ├── JNT_REAR_SHOCK_LOWER
            └── JNT_REAR_PORTAL
                  ├── JNT_REAR_HUB_LOCK
                  └── JNT_REAR_HUB_PIVOT
                        └── JNT_REAR_WHEEL_SPIN
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Sequence

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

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
    boolean_cut,
    create_box,
    create_clevis_ear_pair,
    create_cylinder_between,
    create_extruded_profile_xz,
    create_extruded_profile_yz,
    create_hex_bolt,
    create_lofted_shell,
    create_tube_between,
    finish_hard_surface,
    set_smooth_shading,
)
from modeling.common.materials import assign_material, get_all_materials


# ---------------------------------------------------------------------------
# Bespoke BMesh High-Detail Mechanical Generators
# ---------------------------------------------------------------------------

def _finalize_custom_bmesh(
    name: str,
    bm: bmesh.types.BMesh,
    mat: str,
    parent: bpy.types.Object | None,
    coll: bpy.types.Collection,
    origin_gltf: Sequence[float] | None = None,
    bevel: float = 0.0,
    bevel_segments: int = 2,
    angle_limit_deg: float = 34.0,
    weighted_normal: bool = True,
    smooth: bool = True,
) -> bpy.types.Object:
    """Create a mesh object from a world-space Blender BMesh, anchored cleanly at origin_gltf."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if origin_gltf is not None:
        origin_b = gltf_to_blender_pos(origin_gltf)
    else:
        origin_b = (
            sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / max(len(bm.verts), 1)
        )
    for v in bm.verts:
        v.co -= origin_b

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, coll)
    assign_material(obj, mat)

    wm = Matrix.Translation(origin_b)
    if parent is not None:
        bpy.context.view_layer.update()
        obj.parent = parent
        obj.matrix_basis = parent.matrix_world.inverted() @ wm
    else:
        obj.matrix_world = wm

    if bevel > 1e-6 or weighted_normal:
        finish_hard_surface(
            obj,
            bevel_width=bevel,
            bevel_segments=bevel_segments,
            angle_limit_deg=angle_limit_deg,
            weighted_normal=weighted_normal,
        )
        if not smooth:
            set_smooth_shading(obj, False)
    else:
        set_smooth_shading(obj, smooth)

    bpy.context.view_layer.update()
    return obj


def _cut_cnc_pockets_clean(
    target: bpy.types.Object,
    cutters: Sequence[bpy.types.Object],
    bevel_width: float = 0.0028,
    bevel_segments: int = 2,
) -> None:
    """Apply boolean pocket/bore cutouts BEFORE Bevel/WeightedNormal so zero modifier-order
    warnings occur and recessed CNC rims receive crisp specular chamfers.
    """
    for mod in list(target.modifiers):
        target.modifiers.remove(mod)
    for cutter in cutters:
        boolean_cut(target, cutter, operation="DIFFERENCE")
    finish_hard_surface(
        target,
        bevel_width=bevel_width,
        bevel_segments=bevel_segments,
        weighted_normal=True,
    )


def _create_cylinder_cutter_x(
    name: str,
    x_center: float,
    x_depth: float,
    y_gltf: float,
    z_gltf: float,
    radius: float,
    coll: bpy.types.Collection,
    segments: int = 24,
) -> bpy.types.Object:
    """Temporary cylinder oriented along glTF +X for boolean CNC circular lightening bores."""
    bm = bmesh.new()
    rot_x = Matrix.Rotation(math.pi * 0.5, 4, "Y")
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=x_depth,
        matrix=rot_x,
    )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, coll)
    obj.location = gltf_to_blender_pos((x_center, y_gltf, z_gltf))
    bpy.context.view_layer.update()
    return obj


def _create_cylinder_cutter_y(
    name: str,
    x_gltf: float,
    y_center: float,
    y_depth: float,
    z_gltf: float,
    radius: float,
    coll: bpy.types.Collection,
    segments: int = 24,
) -> bpy.types.Object:
    """Temporary vertical cylinder oriented along glTF +Y (Blender +Z) for detent through-bores."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=y_depth,
    )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, coll)
    obj.location = gltf_to_blender_pos((x_gltf, y_center, z_gltf))
    bpy.context.view_layer.update()
    return obj


def _create_batched_hex_bolts(
    name: str,
    bolt_specs: Sequence[tuple[Sequence[float], Sequence[float]]],
    radius: float,
    height: float,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
    origin_gltf: Sequence[float] | None = None,
    mat: str = "MAT_FASTENER_STEEL",
) -> bpy.types.Object:
    """Batch a group of hex fasteners into a single low-draw-call BMesh under parent."""
    bm = bmesh.new()
    for pos_g, norm_g in bolt_specs:
        b_pos = gltf_to_blender_pos(pos_g)
        b_dir = gltf_to_blender_pos(norm_g)
        if b_dir.length > 1e-9:
            b_dir.normalize()
        rot = rotation_between_vectors(Vector((0.0, 0.0, 1.0)), b_dir)
        wm = Matrix.Translation(b_pos + b_dir * (height * 0.5)) @ rot
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=6,
            radius1=radius,
            radius2=radius * 0.94,
            depth=height,
            matrix=wm,
        )
    return _finalize_custom_bmesh(
        name,
        bm,
        mat,
        parent,
        coll,
        origin_gltf=origin_gltf,
        bevel=radius * 0.14,
        bevel_segments=1,
    )


def create_revolved_x_mesh(
    name: str,
    center_gltf: Sequence[float],
    profile_xr: Sequence[tuple[float, float]],
    mat: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
    segments: int = 64,
    closed_profile: bool = True,
    bevel: float = 0.0,
    weighted_normal: bool = True,
) -> bpy.types.Object:
    """Revolve a closed 2D (local_x, radius) cross-section around the +X wheel axle centered at center_gltf."""
    bm = bmesh.new()
    center_b = gltf_to_blender_pos(center_gltf)
    n_prof = len(profile_xr)
    rings: list[list[bmesh.types.BMVert]] = []

    for s in range(segments):
        theta = -0.5 * math.pi + 2.0 * math.pi * s / segments
        ct = math.cos(theta)
        st = math.sin(theta)
        ring = []
        for lx, rad in profile_xr:
            ring.append(
                bm.verts.new(
                    (
                        center_b.x + float(lx),
                        center_b.y - float(rad) * ct,
                        center_b.z + float(rad) * st,
                    )
                )
            )
        rings.append(ring)

    edge_count = n_prof if closed_profile else n_prof - 1
    for s in range(segments):
        s_next = (s + 1) % segments
        r0 = rings[s]
        r1 = rings[s_next]
        for i in range(edge_count):
            j = (i + 1) % n_prof
            bm.faces.new((r0[i], r1[i], r1[j], r0[j]))

    return _finalize_custom_bmesh(
        name,
        bm,
        mat,
        parent,
        coll,
        origin_gltf=center_gltf,
        bevel=bevel,
        bevel_segments=1,
        weighted_normal=weighted_normal,
    )


def create_helical_coil_spring(
    name: str,
    p1_gltf: Sequence[float],
    p2_gltf: Sequence[float],
    coil_radius: float,
    wire_radius: float,
    turns: float,
    mat: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
    steps_per_turn: int = 20,
    wire_segs: int = 10,
) -> bpy.types.Object:
    """Build a true 3D swept helical coil-over suspension spring with squared end turns."""
    b1 = gltf_to_blender_pos(p1_gltf)
    b2 = gltf_to_blender_pos(p2_gltf)
    delta = b2 - b1
    length = delta.length
    w = delta.normalized()
    ref = Vector((1.0, 0.0, 0.0)) if abs(w.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    u = w.cross(ref).normalized()
    v = w.cross(u).normalized()

    total_steps = int(round(turns * steps_per_turn))
    centers: list[Vector] = []
    for i in range(total_steps + 1):
        t = i / total_steps
        ang = 2.0 * math.pi * turns * t
        if t < 0.06:
            z_s = length * (0.015 * (t / 0.06))
        elif t > 0.94:
            z_s = length * (0.985 + 0.015 * ((t - 0.94) / 0.06))
        else:
            u_mid = (t - 0.06) / 0.88
            z_s = length * (0.015 + 0.970 * u_mid)
        pt = b1 + w * z_s + coil_radius * (math.cos(ang) * u + math.sin(ang) * v)
        centers.append(pt)

    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []
    for i, c in enumerate(centers):
        if i == 0:
            tang = (centers[1] - centers[0]).normalized()
        elif i == len(centers) - 1:
            tang = (centers[-1] - centers[-2]).normalized()
        else:
            tang = (centers[i + 1] - centers[i - 1]).normalized()
        rad = (c - (b1 + w * ((c - b1).dot(w)))).normalized()
        binorm = tang.cross(rad).normalized()
        rad_ortho = binorm.cross(tang).normalized()
        ring = []
        for j in range(wire_segs):
            phi = 2.0 * math.pi * j / wire_segs
            p = c + wire_radius * (math.cos(phi) * rad_ortho + math.sin(phi) * binorm)
            ring.append(bm.verts.new(p))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0 = rings[i]
        r1 = rings[i + 1]
        for j in range(wire_segs):
            jn = (j + 1) % wire_segs
            bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    mid_gltf = [0.5 * (p1_gltf[k] + p2_gltf[k]) for k in range(3)]
    return _finalize_custom_bmesh(
        name, bm, mat, parent, coll, origin_gltf=mid_gltf, bevel=0.0, weighted_normal=True
    )


def create_curved_pipe_mesh(
    name: str,
    waypoints_gltf: Sequence[Sequence[float]],
    radii: Sequence[float] | float,
    mat: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
    radial_segs: int = 16,
    subdiv_per_seg: int = 5,
) -> bpy.types.Object:
    """Create a smooth metallic exhaust header, busbar, or hydraulic hose mesh along Catmull-Rom
    waypoints. Produces a real MESH object (never a CURVE) with exact manifest world AABB.
    """
    pts = [gltf_to_blender_pos(p) for p in waypoints_gltf]
    n = len(pts)
    if isinstance(radii, (int, float)):
        r_list = [float(radii)] * n
    else:
        r_list = [float(r) for r in radii]

    sampled_pts: list[Vector] = []
    sampled_r: list[float] = []
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        r1 = r_list[i]
        r2 = r_list[i + 1]
        steps = subdiv_per_seg if i < n - 2 else subdiv_per_seg + 1
        for s in range(steps):
            t = s / subdiv_per_seg
            t2 = t * t
            t3 = t2 * t
            pt = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            sampled_pts.append(pt)
            sampled_r.append(r1 + (r2 - r1) * t)

    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []
    prev_n = Vector((0.0, 0.0, 1.0))
    for i, c in enumerate(sampled_pts):
        if i == 0:
            tang = (sampled_pts[1] - sampled_pts[0]).normalized()
        elif i == len(sampled_pts) - 1:
            tang = (sampled_pts[-1] - sampled_pts[-2]).normalized()
        else:
            tang = (sampled_pts[i + 1] - sampled_pts[i - 1]).normalized()
        if abs(tang.dot(prev_n)) > 0.92:
            prev_n = Vector((1.0, 0.0, 0.0)) if abs(tang.x) < 0.8 else Vector((0.0, 1.0, 0.0))
        binorm = tang.cross(prev_n).normalized()
        norm = binorm.cross(tang).normalized()
        prev_n = norm
        rad = sampled_r[i]
        ring = []
        for j in range(radial_segs):
            ang = 2.0 * math.pi * j / radial_segs
            ring.append(bm.verts.new(c + rad * (math.cos(ang) * norm + math.sin(ang) * binorm)))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0 = rings[i]
        r1 = rings[i + 1]
        for j in range(radial_segs):
            jn = (j + 1) % radial_segs
            bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    return _finalize_custom_bmesh(
        name, bm, mat, parent, coll, origin_gltf=None, bevel=0.0, weighted_normal=True
    )


def create_batpod_rear_tire(
    name: str,
    axle_gltf: Sequence[float],
    tire_radius: float,
    tire_width: float,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build the massive 0.78m x 0.42m Batpod stealth tactical rear tire matched 1:1 with
    B2's front tire DNA: continuous rounded-square stealth carcass (crown r=0.3848 m) +
    32 low-profile (~4.8 mm relief) curved directional V-chevron tread blocks & armored
    sidewall ribs hitting EXACT R_outer = 0.39000 m -> y_min = 0.0000 m!
    """
    objs: list[bpy.types.Object] = []
    axle_b = gltf_to_blender_pos(axle_gltf)

    # 1. Sleek continuous Batpod tire carcass matching B2 front tire proportions
    #    Crown at r = 0.3848 m -> ~5.2 mm sleek stealth chevron relief (zero tractor-cleat look!)
    half_prof_pos = [
        (0.188, 0.252),   # inner bead seat inside rim flange
        (0.196, 0.264),   # rim bead lip transition
        (0.204, 0.292),   # lower sidewall bulge
        (0.2065, 0.326),  # mid sidewall (ribs bring outer extent to exact 0.210 m!)
        (0.202, 0.356),   # rounded tactical shoulder
        (0.190, 0.3735),  # shoulder crown transition
        (0.165, 0.3812),  # outer tread belt
        (0.110, 0.3836),  # mid tread belt
        (0.045, 0.3846),  # inner tread belt
        (0.006, 0.3848),  # central drainage channel floor
        (0.003, 0.3872),  # subtle raised center stability spine rib
        (0.000, 0.3876),  # center spine apex
    ]
    tire_prof = (
        list(reversed([(-x, r) for x, r in half_prof_pos if x > 1e-6]))
        + half_prof_pos
        + [(0.186, 0.250), (-0.186, 0.250)]
    )
    objs.append(
        create_revolved_x_mesh(
            f"{name}_Carcass",
            center_gltf=axle_gltf,
            profile_xr=tire_prof,
            mat="MAT_TIRE_RUBBER",
            parent=parent,
            coll=coll,
            segments=64,
            bevel=0.0,
            weighted_normal=True,
        )
    )

    # 2. 32 wide, low-profile curved directional Batpod stealth chevron blocks + sidewall ribs
    R_OUTER = float(tire_radius)  # exact 0.39000 m
    R_BASE = 0.3805               # embeds ~4.3 mm cleanly into carcass
    N_LUGS = 32
    dtheta = 2.0 * math.pi / N_LUGS

    bm = bmesh.new()

    def _add_curved_block(
        x_in: float,
        x_out: float,
        th0: float,
        th1: float,
        r_base_in: float,
        r_base_out: float,
        r_top_in: float,
        r_top_out: float,
        skew_rad: float,
        taper_x: float = 0.0035,
        taper_th: float = 0.0075,
    ) -> None:
        arc_steps = 2
        bot_in: list[bmesh.types.BMVert] = []
        bot_out: list[bmesh.types.BMVert] = []
        top_in: list[bmesh.types.BMVert] = []
        top_out: list[bmesh.types.BMVert] = []

        sgn = 1.0 if x_out >= x_in else -1.0
        for s in range(arc_steps + 1):
            f = s / arc_steps
            t_b = th0 + (th1 - th0) * f
            t_t = (th0 + taper_th) + ((th1 - taper_th) - (th0 + taper_th)) * f

            ti_b = t_b
            to_b = t_b + skew_rad
            ti_t = t_t
            to_t = t_t + skew_rad

            xi_t = x_in + sgn * taper_x
            xo_t = x_out - sgn * taper_x

            bot_in.append(
                bm.verts.new(
                    (axle_b.x + x_in, axle_b.y - r_base_in * math.cos(ti_b), axle_b.z + r_base_in * math.sin(ti_b))
                )
            )
            bot_out.append(
                bm.verts.new(
                    (axle_b.x + x_out, axle_b.y - r_base_out * math.cos(to_b), axle_b.z + r_base_out * math.sin(to_b))
                )
            )
            top_in.append(
                bm.verts.new(
                    (axle_b.x + xi_t, axle_b.y - r_top_in * math.cos(ti_t), axle_b.z + r_top_in * math.sin(ti_t))
                )
            )
            top_out.append(
                bm.verts.new(
                    (axle_b.x + xo_t, axle_b.y - r_top_out * math.cos(to_t), axle_b.z + r_top_out * math.sin(to_t))
                )
            )

        for s in range(arc_steps):
            bm.faces.new((top_in[s], top_out[s], top_out[s + 1], top_in[s + 1]))
            bm.faces.new((bot_in[s + 1], bot_out[s + 1], bot_out[s], bot_in[s]))
            bm.faces.new((bot_in[s], top_in[s], top_in[s + 1], bot_in[s + 1]))
            bm.faces.new((bot_out[s + 1], top_out[s + 1], top_out[s], bot_out[s]))

        bm.faces.new((bot_in[0], bot_out[0], top_out[0], top_in[0]))
        bm.faces.new((bot_out[-1], bot_in[-1], top_in[-1], top_out[-1]))

    for k in range(N_LUGS):
        # k = 0 centers right on theta = -pi/2 -> exact y_min = 0.00000 m ground contact!
        th_c = -0.5 * math.pi + k * dtheta
        half_ang = dtheta * 0.405  # wide stealth slick chevron blocks with crisp narrow grooves

        for sx in (1.0, -1.0):
            phase = 0.0 if sx > 0 else dtheta * 0.22
            tc = th_c + phase

            # Primary central directional chevron bar (exact R_OUTER = 0.39000 m at inner crown)
            _add_curved_block(
                x_in=sx * 0.0055,
                x_out=sx * 0.135,
                th0=tc - half_ang,
                th1=tc + half_ang,
                r_base_in=R_BASE,
                r_base_out=R_BASE - 0.0020,
                r_top_in=R_OUTER,
                r_top_out=R_OUTER - 0.0022,
                skew_rad=0.145,
                taper_x=0.0032,
                taper_th=0.0075,
            )

            # Stepped outboard shoulder block
            _add_curved_block(
                x_in=sx * 0.143,
                x_out=sx * 0.195,
                th0=tc + 0.105 - half_ang * 0.86,
                th1=tc + 0.105 + half_ang * 0.86,
                r_base_in=R_BASE - 0.0035,
                r_base_out=0.362,
                r_top_in=R_OUTER - 0.0046,
                r_top_out=0.3755,
                skew_rad=0.055,
                taper_x=0.0035,
                taper_th=0.0075,
            )

    # 32 sleek armored sidewall traction ribs per side (strictly |x| <= 0.2098 <= 0.2100 m!)
    for k in range(N_LUGS):
        ang = -0.5 * math.pi + k * dtheta
        ca, sa = math.cos(ang), math.sin(ang)
        rot_x = Matrix.Rotation(ang, 4, "X")
        for sx in (1.0, -1.0):
            r_rib = 0.324
            rib_m = (
                Matrix.Translation((axle_b.x + sx * 0.2065, axle_b.y - r_rib * ca, axle_b.z + r_rib * sa))
                @ rot_x
                @ Matrix.Diagonal((0.0065, 0.056, 0.015, 1.0))
            )
            bmesh.ops.create_cube(bm, size=1.0, matrix=rib_m)

    objs.append(
        _finalize_custom_bmesh(
            name,
            bm,
            "MAT_TIRE_RUBBER",
            parent,
            coll,
            origin_gltf=axle_gltf,
            bevel=0.0010,
            bevel_segments=1,
            angle_limit_deg=42.0,
            weighted_normal=True,
            smooth=True,
        )
    )
    return objs


def create_drilled_wave_rotor(
    name: str,
    axle_gltf: Sequence[float],
    x_plane: float,
    r_inner: float,
    r_outer: float,
    thickness: float,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build a ventilated wave-profile stainless steel brake rotor strictly coplanar with x_plane
    (|x| = 0.209 m, thickness = 0.006 m -> |x| in [0.206, 0.212]), with recessed inboard billet
    carrier hat and 12 bronze floating bobbins kept strictly <= r=0.1737 m (zero caliper clash!).
    """
    objs: list[bpy.types.Object] = []
    axle_b = gltf_to_blender_pos(axle_gltf)
    half_t = thickness * 0.5
    s_side = 1.0 if x_plane > 0 else -1.0

    # 1. Vented stainless friction ring (r = 0.170..0.221 m, subtle ±1.8 mm wave -> r_max = 0.2228 m)
    n_seg = 72
    rad_rings = [r_inner, r_inner + 0.013, r_outer - 0.013, r_outer]
    bm = bmesh.new()

    front_grid: list[list[bmesh.types.BMVert]] = []
    back_grid: list[list[bmesh.types.BMVert]] = []
    for ri, r_base in enumerate(rad_rings):
        f_row: list[bmesh.types.BMVert] = []
        b_row: list[bmesh.types.BMVert] = []
        for si in range(n_seg):
            th = 2.0 * math.pi * si / n_seg
            r_mod = r_base
            if ri == len(rad_rings) - 1:
                r_mod += 0.0018 * math.sin(12.0 * th)
            th_twist = th + (0.045 * ri if ri in (1, 2) else 0.0)
            y_b = axle_b.y + r_mod * math.cos(th_twist)
            z_b = axle_b.z + r_mod * math.sin(th_twist)
            f_row.append(bm.verts.new((x_plane + half_t, y_b, z_b)))
            b_row.append(bm.verts.new((x_plane - half_t, y_b, z_b)))
        front_grid.append(f_row)
        back_grid.append(b_row)

    def _is_slot(ri: int, si: int) -> bool:
        return ri == 1 and (si % 4 == 1)

    for ri in range(len(rad_rings) - 1):
        for si in range(n_seg):
            sn = (si + 1) % n_seg
            if _is_slot(ri, si):
                bm.faces.new((front_grid[ri][si], front_grid[ri][sn], back_grid[ri][sn], back_grid[ri][si]))
                bm.faces.new((front_grid[ri + 1][sn], front_grid[ri + 1][si], back_grid[ri + 1][si], back_grid[ri + 1][sn]))
                bm.faces.new((front_grid[ri][si], back_grid[ri][si], back_grid[ri + 1][si], front_grid[ri + 1][si]))
                bm.faces.new((front_grid[ri + 1][sn], back_grid[ri + 1][sn], back_grid[ri][sn], front_grid[ri][sn]))
            else:
                bm.faces.new((front_grid[ri][si], front_grid[ri][sn], front_grid[ri + 1][sn], front_grid[ri + 1][si]))
                bm.faces.new((back_grid[ri][sn], back_grid[ri][si], back_grid[ri + 1][si], back_grid[ri + 1][sn]))

    for si in range(n_seg):
        sn = (si + 1) % n_seg
        bm.faces.new((front_grid[-1][si], front_grid[-1][sn], back_grid[-1][sn], back_grid[-1][si]))
        bm.faces.new((back_grid[0][si], back_grid[0][sn], front_grid[0][sn], front_grid[0][si]))

    objs.append(
        _finalize_custom_bmesh(
            f"{name}_Disc",
            bm,
            "MAT_ROTOR_STEEL",
            parent,
            coll,
            origin_gltf=[x_plane, axle_gltf[1], axle_gltf[2]],
            bevel=0.0005,
            bevel_segments=1,
            weighted_normal=True,
        )
    )

    # 2. Recessed anodized billet carrier spider sloping cleanly INBOARD to rim-drive rotor ring
    #    Strictly stays r <= 0.173 m everywhere outboard of |x| = 0.190 m -> >= +6 mm clear of caliper!
    bm_bob = bmesh.new()
    bm_car = bmesh.new()
    n_bob = 12
    r_bob_ring = r_inner - 0.0015  # 0.1685 m -> bobbin OD = 0.1685 + 0.0052 = 0.1737 m!
    x_hub = x_plane - s_side * 0.053  # 0.156 m -> anchors cleanly onto RWH_RimDriveRotorRing (|x|=0.154)!
    for k in range(n_bob):
        th = 2.0 * math.pi * k / n_bob
        cy = axle_b.y + r_bob_ring * math.cos(th)
        cz = axle_b.z + r_bob_ring * math.sin(th)
        mat_b = Matrix.Translation((x_plane - s_side * 0.0005, cy, cz)) @ Matrix.Rotation(math.pi * 0.5, 4, "Y")
        bmesh.ops.create_cone(
            bm_bob,
            cap_ends=True,
            cap_tris=False,
            segments=12,
            radius1=0.0052,
            radius2=0.0052,
            depth=thickness + 0.0025,
            matrix=mat_b,
        )
        # Stepped inboard spider arm (stays r <= 0.169 m along |x| > 0.185 m, anchors cleanly at r=0.175 m on rotor drum)
        p_out = Vector((x_plane - s_side * 0.003, axle_b.y + 0.166 * math.cos(th), axle_b.z + 0.166 * math.sin(th)))
        p_mid = Vector((x_plane - s_side * 0.024, axle_b.y + 0.166 * math.cos(th + 0.08), axle_b.z + 0.166 * math.sin(th + 0.08)))
        p_in = Vector((x_hub, axle_b.y + 0.174 * math.cos(th + 0.16), axle_b.z + 0.174 * math.sin(th + 0.16)))
        for pa, pb in ((p_out, p_mid), (p_mid, p_in)):
            d = pb - pa
            mid = 0.5 * (pa + pb)
            rot = rotation_between_vectors(Vector((0.0, 0.0, 1.0)), d)
            bmesh.ops.create_cube(
                bm_car,
                size=1.0,
                matrix=Matrix.Translation(mid) @ rot @ Matrix.Diagonal((0.0055, 0.011, d.length, 1.0)),
            )

    objs.append(
        _finalize_custom_bmesh(
            f"{name}_FloatingBobbins",
            bm_bob,
            "MAT_CALIPER_BRONZE",
            parent,
            coll,
            origin_gltf=[x_plane, axle_gltf[1], axle_gltf[2]],
            bevel=0.0006,
            bevel_segments=1,
        )
    )
    objs.append(
        _finalize_custom_bmesh(
            f"{name}_CarrierSpider",
            bm_car,
            "MAT_ALUMINUM_DARK_ANODIZED",
            parent,
            coll,
            origin_gltf=[x_plane, axle_gltf[1], axle_gltf[2]],
            bevel=0.0009,
            bevel_segments=1,
        )
    )
    return objs


def create_radial_brake_caliper(
    name: str,
    axle_gltf: Sequence[float],
    x_rotor: float,
    angle_deg: float,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
) -> tuple[list[bpy.types.Object], Vector]:
    """Build a sculpted curved-arc monoblock 6-piston bronze radial brake caliper strictly coplanar
    with rotor x = ±0.209 m (|x| in [0.196, 0.230 m], bridge r in [0.2248, 0.2330 m], inner jaw
    r >= 0.1795 m) + sleek CNC triangulated tubular caliper stanchion truss matching B2!
    Returns (objects, exact_banjo_center_gltf) so brake hoses anchor with 0.00 mm gap.
    """
    objs: list[bpy.types.Object] = []
    s_side = 1.0 if x_rotor > 0 else -1.0
    ay, az = float(axle_gltf[1]), float(axle_gltf[2])

    ang_c = math.radians(angle_deg)
    ang_span = math.radians(36.0)  # covers 14..50 deg along front-upper rotor arc
    a0 = ang_c - 0.5 * ang_span
    a1 = ang_c + 0.5 * ang_span

    # Radial bounds:
    #   Rotor disc:       r in [0.170, 0.2228], |x| in [0.2060, 0.2120]
    #   Spider/bobbins:   r <= 0.1737
    #   Wheel rim barrel: r in [0.236, 0.255],  |x| <= 0.1930
    #   U-yoke leg inner: |x| = 0.2340
    r_pad_in = 0.1795     # +5.8 mm clear above bobbins/spider (0.1737)!
    r_jaw_out = 0.2265
    r_bridge_in = 0.2248  # +2.0 mm clear above wave rotor max OD (0.2228)!
    r_bridge_out = 0.2330 # +3.0 mm clear below rim barrel ID (0.2360)!

    # Lateral X bounds (strictly inside |x| in [0.1960, 0.2295]):
    #   Inner jaw: |x| in [0.1960, 0.2040] (+3.0 mm clear of rim 0.193, +2.0 mm clear of rotor 0.206)
    #   Outer jaw: |x| in [0.2140, 0.2295] (+2.0 mm clear of rotor 0.212, +4.5 mm clear of leg 0.234)
    #   Bridge:    |x| in [0.1960, 0.2295]
    x_in_c = s_side * 0.2000
    x_in_w = 0.0080
    x_out_c = s_side * 0.22175
    x_out_w = 0.0155
    x_bridge_c = s_side * 0.21275
    x_bridge_w = 0.0335

    def _arc_poly_zy(r0: float, r1: float, t0: float, t1: float, steps: int = 8) -> list[tuple[float, float]]:
        pts: list[tuple[float, float]] = []
        for i in range(steps + 1):
            a = t0 + (t1 - t0) * i / steps
            pts.append((az + r1 * math.cos(a), ay + r1 * math.sin(a)))
        for i in range(steps, -1, -1):
            a = t0 + (t1 - t0) * i / steps
            pts.append((az + r0 * math.cos(a), ay + r0 * math.sin(a)))
        return pts

    objs.append(
        create_extruded_profile_yz(
            f"{name}_InnerJaw",
            _arc_poly_zy(r_pad_in, r_jaw_out, a0, a1),
            x_center=x_in_c,
            x_thickness=x_in_w,
            mat="MAT_CALIPER_BRONZE",
            parent=parent,
            coll=coll,
            bevel=0.0016,
        )
    )
    objs.append(
        create_extruded_profile_yz(
            f"{name}_OuterJaw",
            _arc_poly_zy(r_pad_in, r_jaw_out, a0, a1),
            x_center=x_out_c,
            x_thickness=x_out_w,
            mat="MAT_CALIPER_BRONZE",
            parent=parent,
            coll=coll,
            bevel=0.0018,
        )
    )
    objs.append(
        create_extruded_profile_yz(
            f"{name}_BridgeArch",
            _arc_poly_zy(r_bridge_in, r_bridge_out, a0 + 0.03, a1 - 0.03),
            x_center=x_bridge_c,
            x_thickness=x_bridge_w,
            mat="MAT_CALIPER_BRONZE",
            parent=parent,
            coll=coll,
            bevel=0.0015,
        )
    )

    # Sintered ceramic brake pads inside slot (1.0 mm clear of rotor faces!)
    pad_poly = _arc_poly_zy(r_pad_in + 0.0025, 0.2195, a0 + 0.05, a1 - 0.05, steps=6)
    objs.append(
        create_extruded_profile_yz(
            f"{name}_PadIn",
            pad_poly,
            x_center=s_side * 0.2041,
            x_thickness=0.0018,
            mat="MAT_ARMOR_CERAMIC",
            parent=parent,
            coll=coll,
            bevel=0.0004,
        )
    )
    objs.append(
        create_extruded_profile_yz(
            f"{name}_PadOut",
            pad_poly,
            x_center=s_side * 0.2139,
            x_thickness=0.0018,
            mat="MAT_ARMOR_CERAMIC",
            parent=parent,
            coll=coll,
            bevel=0.0004,
        )
    )

    # 3 visible machined titanium piston bore caps on outer jaw (= 6-piston opposed caliper!)
    r_piston = 0.2025
    for pi, p_off in enumerate((-0.20, 0.0, 0.20)):
        pa = ang_c + p_off
        py = ay + r_piston * math.sin(pa)
        pz = az + r_piston * math.cos(pa)
        objs.append(
            create_cylinder_between(
                f"{name}_PistonCap_{pi}",
                (s_side * 0.2275, py, pz),
                (s_side * 0.2312, py, pz),
                radius=0.0115 if pi == 1 else 0.0102,
                mat="MAT_TITANIUM_MACHINED",
                segments=16,
                bevel=0.0010,
                parent=parent,
                coll=coll,
            )
        )

    # Twin radial mount bosses + hex bolts bridging caliper outer bridge -> CNC triangulated truss
    ba_lo = a0 + 0.07
    ba_hi = a1 - 0.07
    r_mnt = 0.2285
    p_boss_lo = Vector((s_side * 0.256, ay + r_mnt * math.sin(ba_lo), az + r_mnt * math.cos(ba_lo)))
    p_boss_hi = Vector((s_side * 0.256, ay + r_mnt * math.sin(ba_hi), az + r_mnt * math.cos(ba_hi)))

    for tag, p_boss in (("Bot", p_boss_lo), ("Top", p_boss_hi)):
        objs.append(
            create_cylinder_between(
                f"{name}_RadialMountBoss_{tag}",
                (s_side * 0.223, p_boss.y, p_boss.z),
                (s_side * 0.258, p_boss.y, p_boss.z),
                radius=0.0105,
                mat="MAT_TITANIUM_MACHINED",
                segments=16,
                bevel=0.0012,
                parent=parent,
                coll=coll,
            )
        )
        objs.append(
            create_hex_bolt(
                f"{name}_MountBolt_{tag}",
                (s_side * 0.258, p_boss.y, p_boss.z),
                normal_gltf=(s_side, 0.0, 0.0),
                radius=0.0060,
                height=0.0048,
                parent=parent,
                coll=coll,
            )
        )

    # Sleek CNC Triangulated Tubular Caliper Stanchion Truss (matching B2's front truss!)
    # Strictly at |x| = 0.254..0.256 m (well outboard of spinning tire 0.210 m and rotor 0.212 m!)
    objs.append(
        create_cylinder_between(
            f"{name}_TrussStrutUpper",
            (s_side * 0.254, 0.618, az + 0.056),
            p_boss_hi,
            radius=0.0112,
            radius2=0.0098,
            mat="MAT_TITANIUM_MACHINED",
            segments=16,
            bevel=0.0012,
            parent=parent,
            coll=coll,
        )
    )
    objs.append(
        create_cylinder_between(
            f"{name}_TrussStrutLower",
            (s_side * 0.254, 0.376, az + 0.058),
            p_boss_lo,
            radius=0.0118,
            radius2=0.0098,
            mat="MAT_TITANIUM_MACHINED",
            segments=16,
            bevel=0.0012,
            parent=parent,
            coll=coll,
        )
    )
    objs.append(
        create_cylinder_between(
            f"{name}_TrussDiagonalTie",
            (s_side * 0.255, 0.495, az + 0.054),
            p_boss_lo,
            radius=0.0086,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=14,
            bevel=0.0010,
            parent=parent,
            coll=coll,
        )
    )
    objs.append(
        create_cylinder_between(
            f"{name}_TrussBridgeLink",
            p_boss_lo,
            p_boss_hi,
            radius=0.0080,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=14,
            bevel=0.0010,
            parent=parent,
            coll=coll,
        )
    )

    # Hydraulic banjo fitting on upper caliper arch (exact center returned for 0 mm hose union!)
    ba_banjo = a1 - 0.04
    r_banjo = 0.2305
    p_banjo = Vector((s_side * 0.228, ay + r_banjo * math.sin(ba_banjo), az + r_banjo * math.cos(ba_banjo)))
    objs.append(
        create_cylinder_between(
            f"{name}_BanjoFitting",
            (s_side * 0.219, p_banjo.y, p_banjo.z),
            (s_side * 0.236, p_banjo.y, p_banjo.z),
            radius=0.0068,
            mat="MAT_FASTENER_STEEL",
            segments=14,
            bevel=0.0009,
            parent=parent,
            coll=coll,
        )
    )
    return objs, p_banjo


def create_thruster_petal_mesh(
    name: str,
    pivot_gltf: Sequence[float],
    axis_gltf: Sequence[float],
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build one tapered overlapping fighter-jet variable thruster nozzle petal.
    Hinged at exact specs/transformation.json z = -0.580 m (z_l = 0.000) and extending
    REARWARD along -Z to closed exit tip z = -0.640 m (z_l = -0.060 m).
    Rotating +24 deg in Pursuit around axis_gltf flares all 6 trailing tips RADIALLY OUTWARD
    (+24.4 mm) cleanly with >= 2 mm clearance to THR_InnerExhaustLiner & THR_IrisActuatorRing!
    """
    p0 = Vector((float(pivot_gltf[0]), float(pivot_gltf[1]), float(pivot_gltf[2])))
    u_t = Vector((float(axis_gltf[0]), float(axis_gltf[1]), float(axis_gltf[2]))).normalized()
    u_z = Vector((0.0, 0.0, 1.0))
    u_r = u_z.cross(u_t).normalized()  # exact radially outward direction

    def _to_b(t_l: float, r_l: float, z_l: float) -> Vector:
        return gltf_to_blender_pos(p0 + u_t * t_l + u_r * r_l + u_z * z_l)

    # 1. Outer stealth-faceted ceramic/titanium nozzle feather extending REARWARD (z_l: -0.0115 -> -0.060)
    #    Central knuckle bridges z_l = 0.000 -> -0.013 inside |t| <= 0.011 so static clevis ears
    #    at |t| in [0.0125, 0.0175] have >= 2 mm clearance across the full 0..+26 deg sweep!
    stations = [
        # (z_l, half_w_outer, half_w_inner, r_outer_edge, r_outer_crown, r_inner)
        (-0.0115, 0.0325, 0.0290, +0.0035, +0.0062, -0.0030),
        (-0.0260, 0.0315, 0.0280, -0.0002, +0.0028, -0.0068),
        (-0.0440, 0.0292, 0.0260, -0.0046, -0.0016, -0.0112),
        (-0.0600, 0.0260, 0.0235, -0.0085, -0.0056, -0.0135),
    ]

    bm_out = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []
    for z_l, hwo, hwi, r_oe, r_oc, r_in in stations:
        pts = [
            _to_b(-hwo, r_oe, z_l),
            _to_b(-hwo * 0.42, r_oc, z_l),
            _to_b(+hwo * 0.42, r_oc, z_l),
            _to_b(+hwo, r_oe, z_l),
            _to_b(+hwi, r_in, z_l),
            _to_b(-hwi, r_in, z_l),
        ]
        rings.append([bm_out.verts.new(p) for p in pts])

    for i in range(len(rings) - 1):
        a = rings[i]
        b = rings[i + 1]
        for j in range(6):
            jn = (j + 1) % 6
            bm_out.faces.new((a[j], a[jn], b[jn], b[j]))
    bm_out.faces.new(list(reversed(rings[0])))
    bm_out.faces.new(rings[-1])

    outer_obj = _finalize_custom_bmesh(
        f"{name}_Feather",
        bm_out,
        "MAT_ARMOR_CERAMIC",
        parent,
        coll,
        origin_gltf=pivot_gltf,
        bevel=0.0010,
        bevel_segments=1,
    )

    # 1b. Heat-blued inconel inner thermal liner plate nested inside the ceramic feather
    #     Minimum radius at z_l = -0.059 is R = 0.085 - 0.0152 = 0.0698 m (+9.8 mm clear of 0.060 m liner!)
    bm_in = bmesh.new()
    in_st = [
        (-0.0125, 0.0275, -0.0030, -0.0052),
        (-0.0360, 0.0255, -0.0085, -0.0108),
        (-0.0590, 0.0220, -0.0132, -0.0152),
    ]
    in_rings = []
    for z_l, hw, r_t, r_b in in_st:
        in_rings.append(
            [
                bm_in.verts.new(_to_b(-hw, r_t, z_l)),
                bm_in.verts.new(_to_b(+hw, r_t, z_l)),
                bm_in.verts.new(_to_b(+hw * 0.92, r_b, z_l)),
                bm_in.verts.new(_to_b(-hw * 0.92, r_b, z_l)),
            ]
        )
    for i in range(len(in_rings) - 1):
        a = in_rings[i]
        b = in_rings[i + 1]
        for j in range(4):
            jn = (j + 1) % 4
            bm_in.faces.new((a[j], a[jn], b[jn], b[j]))
    bm_in.faces.new(list(reversed(in_rings[0])))
    bm_in.faces.new(in_rings[-1])
    liner_obj = _finalize_custom_bmesh(
        f"{name}_HeatLiner",
        bm_in,
        "MAT_EXHAUST_TITANIUM_HEAT",
        parent,
        coll,
        origin_gltf=pivot_gltf,
        bevel=0.0005,
        bevel_segments=1,
    )

    # 2. Machined titanium central hinge knuckle + exterior actuator spine rib
    #    Knuckle spans |t| <= 0.0108 (1.7 mm clear of static clevis ears at |t| >= 0.0125!)
    bm_rib = bmesh.new()
    rib_st = [
        (-0.0020, 0.0098, -0.0042, +0.0052),
        (-0.0125, 0.0082, -0.0025, +0.0092),
        (-0.0340, 0.0056, -0.0010, +0.0058),
        (-0.0565, 0.0042, -0.0062, -0.0012),
    ]
    rib_rings = []
    for z_l, hw, r_b, r_t in rib_st:
        rib_rings.append(
            [
                bm_rib.verts.new(_to_b(-hw, r_b, z_l)),
                bm_rib.verts.new(_to_b(-hw * 0.72, r_t, z_l)),
                bm_rib.verts.new(_to_b(+hw * 0.72, r_t, z_l)),
                bm_rib.verts.new(_to_b(+hw, r_b, z_l)),
            ]
        )
    for i in range(len(rib_rings) - 1):
        a = rib_rings[i]
        b = rib_rings[i + 1]
        for j in range(4):
            jn = (j + 1) % 4
            bm_rib.faces.new((a[j], a[jn], b[jn], b[j]))
    bm_rib.faces.new(list(reversed(rib_rings[0])))
    bm_rib.faces.new(rib_rings[-1])

    rib_obj = _finalize_custom_bmesh(
        f"{name}_SpineRib",
        bm_rib,
        "MAT_TITANIUM_MACHINED",
        parent,
        coll,
        origin_gltf=pivot_gltf,
        bevel=0.0007,
        bevel_segments=1,
    )

    # 3. Coaxial hinge barrel pin seated at exact pivot z_l = 0.000 (z = -0.580 m)
    #    Radius = 0.0030 m -> rotates cleanly inside static clevis bore r_in = 0.0036 m!
    pin_obj = create_cylinder_between(
        f"{name}_HingePin",
        p0 - u_t * 0.0185,
        p0 + u_t * 0.0185,
        radius=0.0030,
        mat="MAT_STEEL_CHROME_ROD",
        segments=12,
        bevel=0.0004,
        parent=parent,
        coll=coll,
    )
    return [outer_obj, liner_obj, rib_obj, pin_obj]


# ---------------------------------------------------------------------------
# Subsystem Builders
# ---------------------------------------------------------------------------

def build_powertrain_and_thruster(
    joints_spec: dict,
    coll: bpy.types.Collection,
) -> bpy.types.Object:
    """Branch A: Fixed Hybrid Axial-Flux Electric + Micro-Turbine Powertrain & Variable Thruster."""
    pt_spec = joints_spec["JNT_POWERTRAIN_ATTACH"]
    jnt_pt = make_joint_empty(
        "JNT_POWERTRAIN_ATTACH",
        pt_spec["world_pos_gltf"],
        parent=None,
        coll=coll,
        joint_meta=pt_spec,
        display_size=0.07,
    )

    # -----------------------------------------------------------------------
    # A1. Hybrid Axial-Flux Electric Motor Core (z in [-0.34, +0.06], y in [0.22, 0.44])
    # -----------------------------------------------------------------------
    motor_y = 0.340
    motor_z = -0.145
    motor_r = 0.110

    create_cylinder_between(
        "PT_AxialFlux_StatorCore",
        [-0.125, motor_y, motor_z],
        [0.125, motor_y, motor_z],
        radius=motor_r,
        mat="MAT_TITANIUM_MACHINED",
        segments=36,
        bevel=0.003,
        parent=jnt_pt,
        coll=coll,
    )

    # 11 CNC circumferential radial cooling fins around the stator drum
    bm_fins = bmesh.new()
    stator_b = gltf_to_blender_pos([0.0, motor_y, motor_z])
    n_fseg = 36
    for idx in range(11):
        x_fin = -0.105 + idx * 0.021
        r_out = motor_r + 0.012
        r_in = motor_r - 0.002
        ob, ot, ib, it = [], [], [], []
        for s_i in range(n_fseg):
            ang = 2.0 * math.pi * s_i / n_fseg
            ca, sa = math.cos(ang), math.sin(ang)
            ob.append(bm_fins.verts.new((x_fin - 0.0035, stator_b.y + r_out * ca, stator_b.z + r_out * sa)))
            ot.append(bm_fins.verts.new((x_fin + 0.0035, stator_b.y + r_out * ca, stator_b.z + r_out * sa)))
            ib.append(bm_fins.verts.new((x_fin - 0.0035, stator_b.y + r_in * ca, stator_b.z + r_in * sa)))
            it.append(bm_fins.verts.new((x_fin + 0.0035, stator_b.y + r_in * ca, stator_b.z + r_in * sa)))
        for s_i in range(n_fseg):
            s_n = (s_i + 1) % n_fseg
            bm_fins.faces.new((ob[s_i], ob[s_n], ot[s_n], ot[s_i]))
            bm_fins.faces.new((it[s_i], it[s_n], ib[s_n], ib[s_i]))
            bm_fins.faces.new((ot[s_i], ot[s_n], it[s_n], it[s_i]))
            bm_fins.faces.new((ib[s_i], ib[s_n], ob[s_n], ob[s_i]))
    _finalize_custom_bmesh(
        "PT_StatorCoolingFins",
        bm_fins,
        "MAT_ALUMINUM_DARK_ANODIZED",
        jnt_pt,
        coll,
        origin_gltf=[0.0, motor_y, motor_z],
        bevel=0.0008,
        bevel_segments=1,
    )

    # Visible Copper Axial-Flux Stator Winding Rings & 12 Electromagnetic Pole Coils on both sides
    for tag, s in (("L", 1.0), ("R", -1.0)):
        create_tube_between(
            f"PT_CopperWindingRing_{tag}",
            [s * 0.122, motor_y, motor_z],
            [s * 0.146, motor_y, motor_z],
            outer_radius=0.096,
            inner_radius=0.068,
            mat="MAT_COPPER_COIL",
            segments=32,
            bevel=0.0018,
            parent=jnt_pt,
            coll=coll,
        )
        bm_poles = bmesh.new()
        for k in range(12):
            ang = 2.0 * math.pi * k / 12.0
            py = motor_y + 0.082 * math.sin(ang)
            pz = motor_z + 0.082 * math.cos(ang)
            pb = gltf_to_blender_pos([s * 0.138, py, pz])
            rot = Matrix.Rotation(math.pi * 0.5, 4, "Y")
            bmesh.ops.create_cone(
                bm_poles,
                cap_ends=True,
                cap_tris=False,
                segments=10,
                radius1=0.014,
                radius2=0.012,
                depth=0.024,
                matrix=Matrix.Translation(pb) @ rot,
            )
        _finalize_custom_bmesh(
            f"PT_CopperStatorPoles_{tag}",
            bm_poles,
            "MAT_COPPER_COIL",
            jnt_pt,
            coll,
            origin_gltf=[s * 0.138, motor_y, motor_z],
            bevel=0.001,
            bevel_segments=1,
        )
        create_tube_between(
            f"PT_StatorEndBell_{tag}",
            [s * 0.124, motor_y, motor_z],
            [s * 0.156, motor_y, motor_z],
            outer_radius=0.112,
            inner_radius=0.094,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=32,
            bevel=0.002,
            parent=jnt_pt,
            coll=coll,
        )
        create_cylinder_between(
            f"PT_RotorBearingCap_{tag}",
            [s * 0.124, motor_y, motor_z],
            [s * 0.162, motor_y, motor_z],
            radius=0.048,
            mat="MAT_TITANIUM_MACHINED",
            segments=24,
            bevel=0.0025,
            parent=jnt_pt,
            coll=coll,
        )
        for sp in range(4):
            a_sp = math.radians(45.0 + sp * 90.0)
            p_in = [s * 0.153, motor_y + 0.044 * math.sin(a_sp), motor_z + 0.044 * math.cos(a_sp)]
            p_out = [s * 0.153, motor_y + 0.104 * math.sin(a_sp), motor_z + 0.104 * math.cos(a_sp)]
            create_cylinder_between(
                f"PT_EndBellGuardStrut_{tag}_{sp}",
                p_in,
                p_out,
                radius=0.0075,
                mat="MAT_TITANIUM_MACHINED",
                segments=10,
                bevel=0.001,
                parent=jnt_pt,
                coll=coll,
            )
        _create_batched_hex_bolts(
            f"PT_EndBellBolts_{tag}",
            [
                (
                    [
                        s * 0.156,
                        motor_y + 0.103 * math.sin(2.0 * math.pi * b_idx / 8.0),
                        motor_z + 0.103 * math.cos(2.0 * math.pi * b_idx / 8.0),
                    ],
                    (s, 0.0, 0.0),
                )
                for b_idx in range(8)
            ],
            radius=0.0055,
            height=0.0045,
            parent=jnt_pt,
            coll=coll,
            origin_gltf=[s * 0.156, motor_y, motor_z],
        )

    # -----------------------------------------------------------------------
    # A2. Sculpted CNC SiC High-Voltage Inverter Module & Ribbed Tapered Sump (P1-3)
    # -----------------------------------------------------------------------
    # Faceted stealth octagonal/chamfered CNC inverter chassis (no boxy bricks!)
    # Bottom sits at y = 0.270 m (cleanly above B1 Chassis_PowertrainCradleRail y_max = 0.266 m!)
    inv_profile_zy = [
        (-0.056, 0.272),
        (+0.032, 0.272),
        (+0.058, 0.296),
        (+0.058, 0.392),
        (+0.034, 0.418),
        (-0.038, 0.418),
        (-0.058, 0.398),
        (-0.058, 0.292),
    ]
    create_extruded_profile_yz(
        "PT_SiC_InverterBlock",
        inv_profile_zy,
        x_center=0.0,
        x_thickness=0.224,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_pt,
        coll=coll,
        bevel=0.004,
    )
    # Chamfered bolted CNC machined titanium top access plate + 6 stainless M6 perimeter bolts
    create_extruded_profile_xz(
        "PT_InverterTopPlate",
        [
            (-0.096, -0.032),
            (-0.082, +0.032),
            (+0.082, +0.032),
            (+0.096, -0.032),
        ],
        y_center=0.422,
        y_thickness=0.010,
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_pt,
        coll=coll,
        bevel=0.0018,
    )
    _create_batched_hex_bolts(
        "PT_InverterTopBolts",
        [
            ([bx, 0.427, bz], (0.0, 1.0, 0.0))
            for bx in (-0.072, 0.0, 0.072)
            for bz in (-0.022, +0.020)
        ],
        radius=0.0048,
        height=0.0038,
        parent=jnt_pt,
        coll=coll,
        origin_gltf=[0.0, 0.427, 0.0],
    )
    # Vertical front heat-sink radiator fins + lateral side cooling fins (batched into 1 crisp mesh)
    bm_inv_fins = bmesh.new()
    for fi in range(9):
        xf = -0.084 + fi * 0.021
        fb = gltf_to_blender_pos([xf, 0.344, 0.060])
        bmesh.ops.create_cube(
            bm_inv_fins,
            size=1.0,
            matrix=Matrix.Translation(fb) @ Matrix.Diagonal((0.0055, 0.012, 0.096, 1.0)),
        )
    for fi in range(6):
        yf = 0.295 + fi * 0.017
        for s_f in (-1.0, 1.0):
            fb = gltf_to_blender_pos([s_f * 0.115, yf, -0.005])
            bmesh.ops.create_cube(
                bm_inv_fins,
                size=1.0,
                matrix=Matrix.Translation(fb) @ Matrix.Diagonal((0.012, 0.082, 0.005, 1.0)),
            )
    _finalize_custom_bmesh(
        "PT_InverterCoolingFins",
        bm_inv_fins,
        "MAT_TITANIUM_MACHINED",
        jnt_pt,
        coll,
        origin_gltf=[0.0, 0.345, 0.015],
        bevel=0.0009,
        bevel_segments=1,
    )

    # High-voltage copper phase busbars (real MESH!) + hex bulkhead gland collars
    for tag, s in (("L", 1.0), ("R", -1.0)):
        create_cylinder_between(
            f"PT_HV_BulkheadCollar_{tag}",
            [s * 0.108, 0.382, 0.020],
            [s * 0.128, 0.382, 0.020],
            radius=0.0155,
            mat="MAT_CALIPER_BRONZE",
            segments=6,
            bevel=0.0014,
            parent=jnt_pt,
            coll=coll,
        )
        create_curved_pipe_mesh(
            f"PT_HV_PhaseBus_{tag}",
            [
                [s * 0.124, 0.382, 0.020],
                [s * 0.162, 0.382, -0.022],
                [s * 0.164, 0.354, -0.095],
                [s * 0.142, 0.344, -0.142],
            ],
            radii=0.0082,
            mat="MAT_COPPER_COIL",
            parent=jnt_pt,
            coll=coll,
            radial_segs=14,
        )
        create_box(
            f"PT_InverterStatusLED_{tag}",
            size_gltf=[0.005, 0.007, 0.056],
            center_gltf=[s * 0.115, 0.402, -0.002],
            mat="MAT_EMISSIVE_CYAN",
            parent=jnt_pt,
            coll=coll,
            bevel=0.0007,
        )

    # Sculpted chamfered lower coolant sump (|x| <= 0.093 m -> nests cleanly inside B1's
    # Chassis_PowertrainCradleRail spacing |x| = 0.096..0.120 m, y >= 0.220 m > 0.190 m belly!)
    sump_profile_zy = [
        (-0.305, 0.238),
        (-0.275, 0.222),
        (+0.018, 0.222),
        (+0.044, 0.240),
        (+0.044, 0.272),
        (-0.305, 0.272),
    ]
    create_extruded_profile_yz(
        "PT_LowerCoolantSump",
        sump_profile_zy,
        x_center=0.0,
        x_thickness=0.184,  # |x| <= 0.092 m (+4 mm clear of B1 cradle rail 0.096 m!)
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_pt,
        coll=coll,
        bevel=0.0035,
    )
    # 10 transverse machined titanium heat-exchanger cooling fins on lower sump pan
    bm_sump_fins = bmesh.new()
    for sfi in range(10):
        zf = -0.268 + sfi * 0.031
        fb = gltf_to_blender_pos([0.0, 0.242, zf])
        bmesh.ops.create_cube(
            bm_sump_fins,
            size=1.0,
            matrix=Matrix.Translation(fb) @ Matrix.Diagonal((0.188, 0.006, 0.038, 1.0)),
        )
    _finalize_custom_bmesh(
        "PT_SumpCoolingFins",
        bm_sump_fins,
        "MAT_TITANIUM_MACHINED",
        jnt_pt,
        coll,
        origin_gltf=[0.0, 0.242, -0.130],
        bevel=0.0009,
        bevel_segments=1,
    )
    # Bolted bronze oil/coolant drain plug on front sump bevel
    create_cylinder_between(
        "PT_SumpDrainPlug",
        [0.0, 0.234, 0.035],
        [0.0, 0.226, 0.048],
        radius=0.010,
        mat="MAT_CALIPER_BRONZE",
        segments=6,
        bevel=0.001,
        parent=jnt_pt,
        coll=coll,
    )

    # Structural chassis mounting cheek flanges above cradle rails (y >= 0.270 m)
    for tag, s in (("L", 1.0), ("R", -1.0)):
        create_extruded_profile_yz(
            f"PT_ChassisMountFlange_{tag}",
            [
                (0.036, 0.272),
                (0.036, 0.410),
                (-0.042, 0.428),
                (-0.260, 0.428),
                (-0.295, 0.365),
                (-0.295, 0.272),
            ],
            x_center=s * 0.131,
            x_thickness=0.014,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_pt,
            coll=coll,
            bevel=0.002,
        )

    # -----------------------------------------------------------------------
    # A3. Dual Lateral Compressor Air-Intake Ducts (P0-5: shifted outboard |x| >= 0.148 m!)
    #     Completely clears B1 SpineRear_InnerTiRail (|x| <= 0.146 m) at all spine extensions!
    # -----------------------------------------------------------------------
    for tag, s in (("L", 1.0), ("R", -1.0)):
        scoop_rings = [
            # Forward angled ram-air mouth (z = +0.035, inner wall >= 0.152 m -> inner surface >= 0.149 m)
            [
                [s * 0.152, 0.452, 0.035],
                [s * 0.200, 0.462, 0.020],
                [s * 0.204, 0.522, 0.008],
                [s * 0.154, 0.532, 0.024],
            ],
            # Mid sculpted waist hugging upper stator shoulder (z = -0.115)
            [
                [s * 0.152, 0.440, -0.115],
                [s * 0.198, 0.448, -0.115],
                [s * 0.196, 0.514, -0.115],
                [s * 0.152, 0.520, -0.115],
            ],
            # Swept downward transition below spine rail tunnel (z = -0.225, y drops below 0.435 m!)
            [
                [s * 0.150, 0.362, -0.225],
                [s * 0.190, 0.368, -0.225],
                [s * 0.188, 0.428, -0.225],
                [s * 0.150, 0.432, -0.225],
            ],
            # Tightly collared flange meeting titanium compressor volute (z = -0.275, y <= 0.396 m!)
            [
                [s * 0.148, 0.332, -0.275],
                [s * 0.182, 0.336, -0.275],
                [s * 0.180, 0.388, -0.275],
                [s * 0.148, 0.392, -0.275],
            ],
        ]
        create_lofted_shell(
            f"PT_IntakeDuct_{tag}",
            scoop_rings,
            thickness=0.006,
            mat="MAT_CARBON_MATTE",
            closed_ring=True,
            cap_ends=False,
            parent=jnt_pt,
            coll=coll,
            bevel=0.0018,
        )
        create_box(
            f"PT_IntakeSplitterVane_{tag}",
            size_gltf=[0.044, 0.005, 0.068],
            center_gltf=[s * 0.176, 0.492, -0.005],
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_pt,
            coll=coll,
            bevel=0.0009,
        )
        # Machined titanium compressor volute bolted cleanly below spine rail (y_max = 0.386 m << 0.442 m!)
        create_cylinder_between(
            f"PT_CompressorVolute_{tag}",
            [s * 0.152, 0.354, -0.265],
            [s * 0.118, 0.332, -0.312],
            radius=0.032,
            radius2=0.025,
            mat="MAT_TITANIUM_MACHINED",
            segments=22,
            bevel=0.0018,
            parent=jnt_pt,
            coll=coll,
        )

        # P0-5: L-shaped structural titanium plenum support cradle routed strictly y <= 0.345 m
        # back to z = -0.548 m before rising vertically into the rear turbine plenum!
        create_cylinder_between(
            f"PT_TurbinePlenumSupportStrutLow_{tag}",
            [s * 0.084, 0.296, -0.295],
            [s * 0.078, 0.314, -0.560],
            radius=0.010,
            mat="MAT_TITANIUM_MACHINED",
            segments=12,
            bevel=0.0014,
            parent=jnt_pt,
            coll=coll,
        )
        create_cylinder_between(
            f"PT_TurbinePlenumSupportStrutVert_{tag}",
            [s * 0.078, 0.314, -0.560],
            [s * 0.062, 0.468, -0.562],
            radius=0.010,
            mat="MAT_TITANIUM_MACHINED",
            segments=12,
            bevel=0.0014,
            parent=jnt_pt,
            coll=coll,
        )

        # P0-5 + P2-2: Real-mesh braided fuel line routed strictly y <= 0.345 m back to z = -0.548 m
        # and tucked strictly |x| <= 0.102 m during vertical rise to clear B1 SpineRear_InnerTiRail!
        create_curved_pipe_mesh(
            f"PT_FuelLine_{tag}",
            [
                [s * 0.104, 0.282, -0.205],
                [s * 0.110, 0.304, -0.365],
                [s * 0.100, 0.314, -0.546],
                [s * 0.094, 0.326, -0.562],
                [s * 0.076, 0.460, -0.564],
            ],
            radii=0.0056,
            mat="MAT_BRAIDED_HOSE",
            parent=jnt_pt,
            coll=coll,
            radial_segs=12,
        )

    # -----------------------------------------------------------------------
    # A4. Heat-Blued Inconel Twin Exhaust Headers & Micro-Turbine Collector Plenum (P0-5)
    #     Routed strictly y in [0.292, 0.342] (<= 0.345 m AND above B1 belly diffuser 0.282 m!)
    #     all the way rearward to z = -0.545 m before curving up strictly in z in [-0.574, -0.541]
    #     (clearing Branch B ahead AND thruster petal hinge pins at z = -0.580 behind!)
    # -----------------------------------------------------------------------
    for tag, s in (("L", 1.0), ("R", -1.0)):
        create_curved_pipe_mesh(
            f"PT_InconelExhaustHeader_{tag}",
            [
                [s * 0.100, 0.316, -0.245],
                [s * 0.096, 0.314, -0.375],
                [s * 0.088, 0.316, -0.548],
                [s * 0.082, 0.330, -0.558],
                [s * 0.066, 0.420, -0.559],
                [s * 0.044, 0.505, -0.558],
            ],
            radii=[0.023, 0.022, 0.019, 0.0165, 0.0165, 0.0165],
            mat="MAT_EXHAUST_TITANIUM_HEAT",
            parent=jnt_pt,
            coll=coll,
            radial_segs=18,
        )
        create_tube_between(
            f"PT_HeaderFlange_{tag}",
            [s * 0.100, 0.318, -0.240],
            [s * 0.100, 0.316, -0.262],
            outer_radius=0.031,
            inner_radius=0.022,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0014,
            parent=jnt_pt,
            coll=coll,
        )

    # Shortened micro-turbine plenum core (front nose cap strictly z <= -0.525 m -> +31 mm clear of B1!)
    create_cylinder_between(
        "PT_MicroTurbine_PlenumCore",
        [0.0, 0.520, -0.533],
        [0.0, 0.520, -0.574],
        radius=0.080,
        radius2=0.085,
        mat="MAT_EXHAUST_TITANIUM_HEAT",
        segments=32,
        bevel=0.002,
        parent=jnt_pt,
        coll=coll,
    )
    create_tube_between(
        "PT_TurbineArmorShroud",
        [0.0, 0.520, -0.535],
        [0.0, 0.520, -0.570],
        outer_radius=0.090,
        inner_radius=0.081,
        mat="MAT_ARMOR_CERAMIC",
        segments=12,
        bevel=0.0018,
        parent=jnt_pt,
        coll=coll,
    )
    # Forward turbine nose cap strictly terminating at z = -0.525 m!
    create_cylinder_between(
        "PT_TurbinePlenumEndCap",
        [0.0, 0.520, -0.525],
        [0.0, 0.520, -0.535],
        radius=0.062,
        radius2=0.080,
        mat="MAT_TITANIUM_MACHINED",
        segments=24,
        bevel=0.0018,
        parent=jnt_pt,
        coll=coll,
    )

    # -----------------------------------------------------------------------
    # A5. Variable-Aperture Rear Micro-Turbine Thruster (P0-1 & P2-3 Remediated!)
    #     JNT_THRUSTER_PETAL_0..5 locked at exact specs/transformation.json z = -0.580 m!
    # -----------------------------------------------------------------------
    thr_spec = joints_spec["JNT_THRUSTER_ROOT"]
    jnt_thr = make_joint_empty(
        "JNT_THRUSTER_ROOT",
        thr_spec["world_pos_gltf"],
        parent=jnt_pt,
        coll=coll,
        joint_meta=thr_spec,
        display_size=0.055,
    )

    # Circular actuator iris sync ring shifted cleanly FORWARD of petal hinges (z in [-0.574, -0.554])
    create_tube_between(
        "THR_IrisActuatorRing",
        [0.0, 0.520, -0.554],
        [0.0, 0.520, -0.574],
        outer_radius=0.095,
        inner_radius=0.075,
        mat="MAT_TITANIUM_MACHINED",
        segments=36,
        bevel=0.0016,
        parent=jnt_thr,
        coll=coll,
    )
    # Inner heat-blued jet throat liner sleeve (r_out = 0.060 m -> +9.8 mm clear of closed petal inner liner!)
    create_tube_between(
        "THR_InnerExhaustLiner",
        [0.0, 0.520, -0.562],
        [0.0, 0.520, -0.616],
        outer_radius=0.060,
        inner_radius=0.053,
        mat="MAT_EXHAUST_TITANIUM_HEAT",
        segments=32,
        bevel=0.0010,
        parent=jnt_thr,
        coll=coll,
    )
    create_cylinder_between(
        "THR_DiffuserBulletCone",
        [0.0, 0.520, -0.562],
        [0.0, 0.520, -0.614],
        radius=0.034,
        radius2=0.007,
        mat="MAT_EXHAUST_TITANIUM_HEAT",
        segments=24,
        bevel=0.001,
        parent=jnt_thr,
        coll=coll,
    )
    create_tube_between(
        "THR_AfterburnerEmissiveRing",
        [0.0, 0.520, -0.568],
        [0.0, 0.520, -0.582],
        outer_radius=0.051,
        inner_radius=0.036,
        mat="MAT_EMISSIVE_AMBER",
        segments=28,
        bevel=0.0005,
        parent=jnt_thr,
        coll=coll,
    )
    for vi in range(8):
        ang = 2.0 * math.pi * vi / 8.0
        p1 = [0.028 * math.cos(ang), 0.520 + 0.028 * math.sin(ang), -0.586]
        p2 = [0.054 * math.cos(ang), 0.520 + 0.054 * math.sin(ang), -0.586]
        create_cylinder_between(
            f"THR_StatorGuideVane_{vi}",
            p1,
            p2,
            radius=0.0030,
            mat="MAT_TITANIUM_MACHINED",
            segments=8,
            bevel=0.0004,
            parent=jnt_thr,
            coll=coll,
        )

    # 6 articulated petals hinged at z = -0.580 m + non-colliding hollow clevis brackets & iris actuators
    for k in range(6):
        p_spec = joints_spec[f"JNT_THRUSTER_PETAL_{k}"]
        p_pos = p_spec["world_pos_gltf"]
        p_axis = p_spec["axis"]

        jnt_petal = make_joint_empty(
            f"JNT_THRUSTER_PETAL_{k}",
            p_pos,
            parent=jnt_thr,
            coll=coll,
            joint_meta=p_spec,
            display_size=0.03,
        )
        create_thruster_petal_mesh(
            f"THR_Petal_{k}",
            pivot_gltf=p_pos,
            axis_gltf=p_axis,
            parent=jnt_petal,
            coll=coll,
        )

        u_t = Vector(p_axis).normalized()
        u_z = Vector((0.0, 0.0, 1.0))
        u_r = u_z.cross(u_t).normalized()
        p_vec = Vector(p_pos)

        # Twin hollow clevis ears coaxial with petal hinge pin at |t| in [0.0125, 0.0175]
        # (inner bore r=0.0036 > pin r=0.0030; outer r=0.0056 clears wide feather across 0..26 deg!)
        for side_tag, s_t in (("A", -0.0150), ("B", +0.0150)):
            ear_c = p_vec + u_t * s_t
            create_tube_between(
                f"THR_HingeClevisEye_{k}_{side_tag}",
                ear_c - u_t * 0.0024,
                ear_c + u_t * 0.0024,
                outer_radius=0.0056,
                inner_radius=0.0036,
                mat="MAT_TITANIUM_MACHINED",
                segments=14,
                bevel=0.0005,
                parent=jnt_thr,
                coll=coll,
            )
            # Support arm anchoring clevis eye solidly forward into THR_IrisActuatorRing (z = -0.562..-0.574)
            create_cylinder_between(
                f"THR_HingeBracket_{k}_{side_tag}",
                ear_c + u_z * 0.018,
                ear_c + u_z * 0.005,
                radius=0.0028,
                mat="MAT_TITANIUM_MACHINED",
                segments=10,
                bevel=0.0004,
                parent=jnt_thr,
                coll=coll,
            )

        # P2-3: Servo iris actuator cylinder seated cleanly on outer iris ring (z in [-0.573, -0.546],
        # zero interference with moving petal spine rib across 0..26 deg!)
        create_cylinder_between(
            f"THR_ActuatorRod_{k}",
            p_vec + u_r * 0.0115 + u_z * 0.034,
            p_vec + u_r * 0.0115 + u_z * 0.007,
            radius=0.0030,
            mat="MAT_STEEL_CHROME_ROD",
            segments=10,
            bevel=0.0004,
            parent=jnt_thr,
            coll=coll,
        )

        # Recessed static inner inter-petal seal feather sitting strictly inside petal gap (r = 0.065 -> 0.059 m)
        psi_gap = math.radians(60.0 - k * 60.0)
        ug_r = Vector((math.cos(psi_gap), math.sin(psi_gap), 0.0))
        c_front = Vector((0.0, 0.520, -0.574)) + ug_r * 0.065
        c_rear = Vector((0.0, 0.520, -0.620)) + ug_r * 0.059
        create_cylinder_between(
            f"THR_InnerSealFeather_{k}",
            c_front,
            c_rear,
            radius=0.0052,
            radius2=0.0038,
            mat="MAT_GUNMETAL_WEAPON",
            segments=8,
            bevel=0.0006,
            parent=jnt_thr,
            coll=coll,
        )

    return jnt_pt


def build_rear_suspension_and_wheel(
    datums: dict,
    joints_spec: dict,
    coll: bpy.types.Collection,
) -> bpy.types.Object:
    """Branch B: Telescoping Rear Interface, Cantilevered Monoshock, High-Arch Swan-Neck Swingarm,
    Overhead 90-Deg Hub-Pivot Portal & Massive 0.78m x 0.42m Batpod Rear Wheel.
    """
    baseline = datums["baseline_dimensions"]
    d_pts = datums["datums"]
    tire_r = float(baseline["tire_radius"])   # 0.390 m
    tire_w = float(baseline["tire_width"])    # 0.420 m

    piv_l = d_pts["DATUM_REAR_SWINGARM_PIVOT_L"]
    piv_r = d_pts["DATUM_REAR_SWINGARM_PIVOT_R"]
    shk_up = d_pts["DATUM_REAR_SHOCK_UPPER"]
    shk_lo = d_pts["DATUM_REAR_SHOCK_LOWER"]
    portal_pos = d_pts["DATUM_REAR_PORTAL_TRUNNION"]
    axle_pos = d_pts["DATUM_REAR_AXLE"]

    # -----------------------------------------------------------------------
    # B1. JNT_REAR_SPINE_ATTACH — Slim Non-Duplicating B1↔B3 Interface Hardware (P0-5 & R8 Lock!)
    #     B1 owns SpineRear_InnerTiRail, SpineRear_SwingarmClevis, and SpineRear_ShockTower.
    #     B3 keeps ONLY:
    #       1. Slim docking interface flange strictly aft of B1's guide collar (z in [-0.402, -0.382],
    #          y in [0.396, 0.422]) -> clears B1 rails (y>=0.442), B1 collar (z>=-0.374), AND Branch A
    #          exhaust/plenum even at -0.10 m Crab-Strafe!
    #       2. Coaxial swingarm pivot inner bearing eyes nested cleanly inside B1's clevis ear gap
    #          (|x| in [0.1535, 0.1865]) linked by low under-ear tie straps (y in [0.396, 0.408]).
    #       3. Coaxial upper monoshock thrust bearing bushings nested cleanly inside B1's upper shock
    #          clevis ear gap (x in [-0.0168, +0.0168]).
    # -----------------------------------------------------------------------
    rsa_spec = joints_spec["JNT_REAR_SPINE_ATTACH"]
    jnt_rsa = make_joint_empty(
        "JNT_REAR_SPINE_ATTACH",
        rsa_spec["world_pos_gltf"],
        parent=None,
        coll=coll,
        joint_meta=rsa_spec,
        display_size=0.07,
    )

    # Slim titanium transverse docking interface flange beneath B1 rear rails
    create_box(
        "RSUB_DockInterfaceFlange",
        size_gltf=[0.280, 0.024, 0.018],
        center_gltf=[0.0, 0.408, -0.392],
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_rsa,
        coll=coll,
        bevel=0.0025,
    )
    for tag, s, piv in (("L", 1.0, piv_l), ("R", -1.0, piv_r)):
        create_box(
            f"RSUB_RailLockLED_{tag}",
            size_gltf=[0.005, 0.006, 0.014],
            center_gltf=[s * 0.141, 0.408, -0.392],
            mat="MAT_EMISSIVE_CYAN",
            parent=jnt_rsa,
            coll=coll,
            bevel=0.0006,
        )
        # Low-profile interface tie strut clearing below B1 clevis ears (y <= 0.408 < 0.410)
        # and passing strictly inside B1 clevis ear gap |x| in [0.153, 0.187] up to swingarm pivot eye!
        create_cylinder_between(
            f"RSUB_DockTieHoriz_{tag}",
            [s * 0.135, 0.402, -0.392],
            [s * 0.170, 0.402, -0.440],
            radius=0.0062,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=12,
            bevel=0.0008,
            parent=jnt_rsa,
            coll=coll,
        )
        create_cylinder_between(
            f"RSUB_DockTieRiser_{tag}",
            [s * 0.170, 0.402, -0.440],
            [s * 0.170, 0.422, -0.440],
            radius=0.0062,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=12,
            bevel=0.0008,
            parent=jnt_rsa,
            coll=coll,
        )
        # Coaxial titanium swingarm pivot inner bearing sleeve & twin thrust seal rings
        # Bore r_in = 0.0130 > B1 pin r = 0.0125; width |x| in [0.1535, 0.1865] inside B1 gap [0.153, 0.187]!
        create_tube_between(
            f"RSUB_SwingarmPivotInnerEye_{tag}",
            [s * 0.1535, piv[1], piv[2]],
            [s * 0.1865, piv[1], piv[2]],
            outer_radius=0.0185,
            inner_radius=0.0130,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0008,
            parent=jnt_rsa,
            coll=coll,
        )
        for side_w, x0, x1 in (("In", 0.1535, 0.1555), ("Out", 0.1845, 0.1865)):
            create_tube_between(
                f"RSUB_SwingarmThrustRing_{tag}_{side_w}",
                [s * x0, piv[1], piv[2]],
                [s * x1, piv[1], piv[2]],
                outer_radius=0.0235,
                inner_radius=0.0130,
                mat="MAT_CALIPER_BRONZE",
                segments=20,
                bevel=0.0005,
                parent=jnt_rsa,
                coll=coll,
            )

    # Coaxial upper monoshock bearing inner sleeve & thrust washers nested inside B1 shock clevis gap [-0.017, +0.017]
    create_tube_between(
        "RSUB_ShockUpperInnerEye",
        [-0.0168, shk_up[1], shk_up[2]],
        [+0.0168, shk_up[1], shk_up[2]],
        outer_radius=0.0135,
        inner_radius=0.0102,  # clears B1 shock pin r = 0.0100 m!
        mat="MAT_TITANIUM_MACHINED",
        segments=20,
        bevel=0.0006,
        parent=jnt_rsa,
        coll=coll,
    )
    for tag, x0, x1 in (("L", 0.0156, 0.0168), ("R", -0.0168, -0.0156)):
        create_tube_between(
            f"RSUB_ShockUpperThrustWasher_{tag}",
            [x0, shk_up[1], shk_up[2]],
            [x1, shk_up[1], shk_up[2]],
            outer_radius=0.0175,
            inner_radius=0.0102,
            mat="MAT_CALIPER_BRONZE",
            segments=20,
            bevel=0.0004,
            parent=jnt_rsa,
            coll=coll,
        )

    # -----------------------------------------------------------------------
    # B2. JNT_REAR_SHOCK_UPPER — Cantilevered Monoshock Barrel, Bump Stop, Reservoir & Coil (P0-6!)
    # -----------------------------------------------------------------------
    rshu_spec = joints_spec["JNT_REAR_SHOCK_UPPER"]
    jnt_rshu = make_joint_empty(
        "JNT_REAR_SHOCK_UPPER",
        rshu_spec["world_pos_gltf"],
        parent=jnt_rsa,
        coll=coll,
        joint_meta=rshu_spec,
        display_size=0.045,
    )

    v_up = Vector(shk_up)
    v_lo = Vector(shk_lo)
    shk_vec = v_lo - v_up
    shk_u = shk_vec.normalized()

    # Upper spherical rod-end eye seated cleanly inside B1 shock clevis gap (x in [-0.0155, +0.0155])
    create_tube_between(
        "RSHK_UpperEye",
        v_up - Vector((0.0155, 0.0, 0.0)),
        v_up + Vector((0.0155, 0.0, 0.0)),
        outer_radius=0.0162,
        inner_radius=0.0128,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=20,
        bevel=0.0012,
        parent=jnt_rshu,
        coll=coll,
    )
    # Upper end-cap plug closing top of hollow damper barrel (s in [0.014, 0.026])
    create_cylinder_between(
        "RSHK_DamperTopCap",
        v_up + shk_u * 0.014,
        v_up + shk_u * 0.026,
        radius=0.0235,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=28,
        bevel=0.0015,
        parent=jnt_rshu,
        coll=coll,
    )
    # Hollow main hydraulic damper barrel (exact 0.185 m length: s in [0.016, 0.201];
    # inner bore r=0.0125 > chrome rod r=0.0105 -> ZERO rod-vs-barrel triangle intersection!)
    p_bar_start = v_up + shk_u * 0.016
    p_bar_end = v_up + shk_u * 0.201
    create_tube_between(
        "RSHK_DamperBarrel",
        p_bar_start,
        p_bar_end,
        outer_radius=0.0235,
        inner_radius=0.0125,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=28,
        bevel=0.0015,
        parent=jnt_rshu,
        coll=coll,
    )
    # Active hydraulic ride-height preload collar & lock ring
    create_tube_between(
        "RSHK_PreloadActuatorCollar",
        v_up + shk_u * 0.036,
        v_up + shk_u * 0.068,
        outer_radius=0.0360,
        inner_radius=0.0236,
        mat="MAT_CALIPER_BRONZE",
        segments=28,
        bevel=0.0018,
        parent=jnt_rshu,
        coll=coll,
    )
    create_tube_between(
        "RSHK_PreloadLockRing",
        v_up + shk_u * 0.026,
        v_up + shk_u * 0.035,
        outer_radius=0.0325,
        inner_radius=0.0236,
        mat="MAT_TITANIUM_MACHINED",
        segments=24,
        bevel=0.0012,
        parent=jnt_rshu,
        coll=coll,
    )
    # Hollow seal head gland collar at end of damper barrel (s in [0.193, 0.209], bore 0.0112 > rod 0.0105!)
    create_tube_between(
        "RSHK_SealGland",
        p_bar_end - shk_u * 0.008,
        p_bar_end + shk_u * 0.008,
        outer_radius=0.0255,
        inner_radius=0.0112,
        mat="MAT_COPPER_COIL",
        segments=24,
        bevel=0.0010,
        parent=jnt_rshu,
        coll=coll,
    )
    # P0-6: Progressive rubber bump-stop seated cleanly on UPPER gland face (s in [0.208, 0.230],
    # hollow coaxial r_in = 0.0112 > chrome rod 0.0105 -> ZERO collision in Cruise, Pursuit & Full Bump!)
    create_tube_between(
        "RSHK_BumpStopRubber",
        v_up + shk_u * 0.208,
        v_up + shk_u * 0.230,
        outer_radius=0.0172,
        inner_radius=0.0112,
        mat="MAT_GRIP_RUBBER",
        segments=18,
        bevel=0.0014,
        parent=jnt_rshu,
        coll=coll,
    )

    # P0-6: Piggyback nitrogen reservoir tucked neatly inboard & upward (x_off = +0.036, y_off = +0.044)
    # x_max = 0.0515 m -> clears B5 Armor_TailCrestFin_L AND clears coil spring by +4.1 mm!
    res_off = Vector((0.036, 0.044, 0.014))
    p_res1 = v_up + shk_u * 0.020 + res_off
    p_res2 = v_up + shk_u * 0.138 + res_off
    create_cylinder_between(
        "RSHK_PiggybackBridge",
        v_up + shk_u * 0.026,
        v_up + shk_u * 0.026 + res_off,
        radius=0.0115,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=14,
        bevel=0.0015,
        parent=jnt_rshu,
        coll=coll,
    )
    create_cylinder_between(
        "RSHK_NitrogenReservoir",
        p_res1,
        p_res2,
        radius=0.0155,
        mat="MAT_CALIPER_BRONZE",
        segments=24,
        bevel=0.0018,
        parent=jnt_rshu,
        coll=coll,
    )
    create_cylinder_between(
        "RSHK_ReservoirClickerCap",
        p_res2 - shk_u * 0.004,
        p_res2 + shk_u * 0.013,
        radius=0.013,
        radius2=0.0105,
        mat="MAT_TITANIUM_MACHINED",
        segments=18,
        bevel=0.0012,
        parent=jnt_rshu,
        coll=coll,
    )

    # P0-6: Real 3D Helical Coil Spring sized strictly s_end <= 0.265 (+ wire_r 0.0054 -> 0.2704 m
    # < 0.2746 m lower spring retainer face at Full Bump -110 mm -> ZERO collision across full travel!)
    create_helical_coil_spring(
        "RSHK_HelicalCoilSpring",
        p1_gltf=list(v_up + shk_u * 0.068),
        p2_gltf=list(v_up + shk_u * 0.265),
        coil_radius=0.0335,
        wire_radius=0.0054,
        turns=7.5,
        mat="MAT_COPPER_COIL",
        parent=jnt_rshu,
        coll=coll,
        steps_per_turn=20,
        wire_segs=10,
    )

    # -----------------------------------------------------------------------
    # B3. JNT_REAR_SWINGARM — High-Arch Swan-Neck Dual-Beam Rear Swingarm (P0-2 Hard y >= 0.836 m!)
    # -----------------------------------------------------------------------
    rsw_spec = joints_spec["JNT_REAR_SWINGARM"]
    jnt_rsw = make_joint_empty(
        "JNT_REAR_SWINGARM",
        rsw_spec["world_pos_gltf"],
        parent=jnt_rsa,
        coll=coll,
        joint_meta=rsw_spec,
        display_size=0.065,
    )

    for tag, s in (("L", 1.0), ("R", -1.0)):
        # Main sculpted YZ swan-neck side beam:
        #   - x_thickness = 0.032 m (|x| in [0.154, 0.186]) seats cleanly inside B1 clevis gap [0.153, 0.187]!
        #   - Over-tire knee & horizontal underside strictly y = 0.836 m >= 0.836 m!
        arm_profile_zy = [
            (-0.415, 0.422),   # pivot bottom-front
            (-0.468, 0.422),   # pivot bottom-rear
            (-0.688, 0.836),   # knee underside (HARD >= 0.836 m!)
            (-0.975, 0.836),   # horizontal over-tire underside (HARD >= 0.836 m!)
            (-0.975, 0.874),   # horizontal top edge
            (-0.662, 0.876),   # swan-neck dorsal crest
            (-0.455, 0.482),   # rising beam front spine
            (-0.415, 0.462),   # pivot top-front
        ]
        arm_obj = create_extruded_profile_yz(
            f"RSW_SwanNeckBeam_{tag}",
            arm_profile_zy,
            x_center=s * 0.170,
            x_thickness=0.032,
            mat="MAT_CARBON_MATTE",
            parent=jnt_rsw,
            coll=coll,
            bevel=0.003,
        )

        # Boolean-cut 2 recessed CNC truss lightening pockets BEFORE Bevel/WeightedNormal
        pocket_cutters = []
        for p_idx, (z_c, y_c, tilt_deg) in enumerate(((-0.535, 0.600, 60.0), (-0.618, 0.742, 60.0))):
            cutter = create_box(
                f"_CutPocket_{tag}_{p_idx}",
                size_gltf=[0.016, 0.024, 0.092],
                center_gltf=[s * 0.182, y_c, z_c],
                mat="MAT_CARBON_MATTE",
                parent=None,
                coll=coll,
                bevel=0.0,
            )
            cutter.rotation_euler = (math.radians(-tilt_deg), 0.0, 0.0)
            pocket_cutters.append(cutter)
        _cut_cnc_pockets_clean(arm_obj, pocket_cutters, bevel_width=0.0028, bevel_segments=2)

        # Recessed outer CNC titanium reinforcement plate strictly y in [0.843, 0.867]
        create_box(
            f"RSW_UpperReinforcePlate_{tag}",
            size_gltf=[0.008, 0.024, 0.255],
            center_gltf=[s * 0.189, 0.855, -0.822],
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_rsw,
            coll=coll,
            bevel=0.0016,
        )
        _create_batched_hex_bolts(
            f"RSW_PlateBolts_{tag}",
            [([s * 0.193, 0.855, b_z], (s, 0.0, 0.0)) for b_z in (-0.715, -0.785, -0.855, -0.925)],
            radius=0.0052,
            height=0.004,
            parent=jnt_rsw,
            coll=coll,
            origin_gltf=[s * 0.193, 0.855, -0.820],
        )

        # Hollow machined swingarm pivot bearing boss seated cleanly around RSUB_SwingarmPivotInnerEye
        # (|x| in [0.156, 0.184], bore r_in = 0.0188 > inner eye r_out = 0.0185!)
        create_tube_between(
            f"RSW_PivotBoss_{tag}",
            [s * 0.156, 0.440, -0.440],
            [s * 0.184, 0.440, -0.440],
            outer_radius=0.027,
            inner_radius=0.0188,
            mat="MAT_TITANIUM_MACHINED",
            segments=24,
            bevel=0.0016,
            parent=jnt_rsw,
            coll=coll,
        )

        # Swept aft portal convergence arms strictly y in [0.836, 0.872] (>= 0.836 m!)
        # Inner edge stays strictly outside slew bore (r >= 0.072 m > trunnion shaft r = 0.058 m!)
        create_extruded_profile_xz(
            f"RSW_PortalConvergenceArm_{tag}",
            [
                (s * 0.186, -0.935),
                (s * 0.152, -0.935),
                (s * 0.074, -1.068),
                (s * 0.098, -1.106),
                (s * 0.186, -0.978),
            ],
            y_center=0.854,
            y_thickness=0.036,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_rsw,
            coll=coll,
            bevel=0.0028,
        )

        # Real-mesh braided brake & power conduits routed strictly y >= 0.854 m behind z = -0.688!
        create_curved_pipe_mesh(
            f"RSW_SwingarmConduit_{tag}",
            [
                [s * 0.146, 0.475, -0.450],
                [s * 0.146, 0.675, -0.562],
                [s * 0.146, 0.854, -0.688],
                [s * 0.142, 0.858, -0.920],
                [s * 0.088, 0.858, -1.035],
            ],
            radii=0.0062,
            mat="MAT_BRAIDED_HOSE",
            parent=jnt_rsw,
            coll=coll,
            radial_segs=12,
        )

    # Cantilevered shock cross-brace strictly y in [0.836, 0.874]
    create_box(
        "RSW_ShockCrossBrace",
        size_gltf=[0.320, 0.038, 0.072],
        center_gltf=[0.0, 0.855, -0.720],
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_rsw,
        coll=coll,
        bevel=0.003,
    )
    # Secondary aft cross-bridge ahead of portal strictly y in [0.838, 0.870]
    create_box(
        "RSW_AftPortalCrossBridge",
        size_gltf=[0.304, 0.032, 0.048],
        center_gltf=[0.0, 0.854, -0.935],
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_rsw,
        coll=coll,
        bevel=0.0028,
    )
    # Lower shock double-ear clevis at exact DATUM_REAR_SHOCK_LOWER [0, 0.80, -0.72]
    # Arm rises cleanly up into RSW_ShockCrossBrace (y = 0.852)
    create_clevis_ear_pair(
        "RSW_ShockLowerClevis",
        pivot_gltf=shk_lo,
        pin_axis_gltf=[1.0, 0.0, 0.0],
        arm_dir_gltf=[0.0, 1.0, 0.0],
        inner_gap=0.036,
        ear_thickness=0.011,
        ear_radius=0.017,
        arm_length=0.052,
        pin_radius=0.0085,
        mat_body="MAT_TITANIUM_MACHINED",
        mat_pin="MAT_STEEL_CHROME_ROD",
        parent=jnt_rsw,
        coll=coll,
    )

    # -----------------------------------------------------------------------
    # B4. JNT_REAR_SHOCK_LOWER — Chrome Piston Rod & Lower Spring Retainer (P0-6!)
    # -----------------------------------------------------------------------
    rshl_spec = joints_spec["JNT_REAR_SHOCK_LOWER"]
    jnt_rshl = make_joint_empty(
        "JNT_REAR_SHOCK_LOWER",
        rshl_spec["world_pos_gltf"],
        parent=jnt_rsw,
        coll=coll,
        joint_meta=rshl_spec,
        display_size=0.04,
    )
    shk_u_rev = -shk_u
    create_cylinder_between(
        "RSHK_LowerEye",
        v_lo - Vector((0.016, 0.0, 0.0)),
        v_lo + Vector((0.016, 0.0, 0.0)),
        radius=0.0155,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=20,
        bevel=0.0018,
        parent=jnt_rshl,
        coll=coll,
    )
    # Hard-chromed piston shaft extending cleanly inside hollow barrel & bump stop
    create_cylinder_between(
        "RSHK_ChromePistonRod",
        v_lo + shk_u_rev * 0.014,
        v_lo + shk_u_rev * 0.258,
        radius=0.0105,
        mat="MAT_STEEL_CHROME_ROD",
        segments=20,
        bevel=0.0008,
        parent=jnt_rshl,
        coll=coll,
    )
    # P0-6: Lower spring retainer shifted to s_rev in [0.026, 0.044]
    # At Full Bump (L = 0.3186 m), top face sits at s = 0.2746 m > spring end 0.2704 m (+4.2 mm clear!)
    create_cylinder_between(
        "RSHK_LowerSpringRetainer",
        v_lo + shk_u_rev * 0.026,
        v_lo + shk_u_rev * 0.044,
        radius=0.024,
        radius2=0.0435,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=24,
        bevel=0.0015,
        parent=jnt_rshl,
        coll=coll,
    )
    # Telescopic outer spring guide cup (r_in = 0.0405 > spring OD 0.0389 -> +1.6 mm radial clearance!)
    # Visually cradles the lower coil seamlessly in Cruise/Pursuit while never colliding at Full Bump!
    create_tube_between(
        "RSHK_LowerSpringCup",
        v_lo + shk_u_rev * 0.038,
        v_lo + shk_u_rev * 0.098,
        outer_radius=0.0435,
        inner_radius=0.0405,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=28,
        bevel=0.0008,
        parent=jnt_rshl,
        coll=coll,
    )

    # -----------------------------------------------------------------------
    # B5. JNT_REAR_PORTAL — Overhead Slew Bearing & Harmonic Servo Drum (P0-2: y_min >= 0.836 m!)
    # -----------------------------------------------------------------------
    rp_spec = joints_spec["JNT_REAR_PORTAL"]
    jnt_rp = make_joint_empty(
        "JNT_REAR_PORTAL",
        rp_spec["world_pos_gltf"],
        parent=jnt_rsw,
        coll=coll,
        joint_meta=rp_spec,
        display_size=0.055,
    )
    px, py, pz = portal_pos  # [0.0, 0.835, -1.075]

    # Cross-roller slew bearing outer race housing STRICTLY y in [0.836, 0.870] (HARD >= 0.836 m!)
    # Inner bore r = 0.060 m -> +2.0 mm radial bearing clearance around RHP_TrunnionInnerHub (r = 0.058 m)!
    create_tube_between(
        "RPRT_SlewBearingHousing",
        [px, 0.836, pz],
        [px, 0.870, pz],
        outer_radius=0.098,
        inner_radius=0.060,
        mat="MAT_TITANIUM_MACHINED",
        segments=36,
        bevel=0.0018,
        parent=jnt_rp,
        coll=coll,
    )
    create_tube_between(
        "RPRT_TelemetryLockRing",
        [px, 0.858, pz],
        [px, 0.866, pz],
        outer_radius=0.100,
        inner_radius=0.096,
        mat="MAT_EMISSIVE_CYAN",
        segments=36,
        bevel=0.0005,
        parent=jnt_rp,
        coll=coll,
    )
    _create_batched_hex_bolts(
        "RPRT_SlewBolts",
        [
            (
                [
                    px + 0.084 * math.cos(2.0 * math.pi * bi / 12.0),
                    0.870,
                    pz + 0.084 * math.sin(2.0 * math.pi * bi / 12.0),
                ],
                (0.0, 1.0, 0.0),
            )
            for bi in range(12)
        ],
        radius=0.0050,
        height=0.0040,
        parent=jnt_rp,
        coll=coll,
        origin_gltf=[px, 0.870, pz],
    )
    # Harmonic-drive rotary servo drum & encoder cap (y_max = 0.897 m < 0.900 m envelope!)
    create_cylinder_between(
        "RPRT_HarmonicServoDrum",
        [px, 0.868, pz],
        [px, 0.889, pz],
        radius=0.068,
        radius2=0.064,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=32,
        bevel=0.0020,
        parent=jnt_rp,
        coll=coll,
    )
    create_cylinder_between(
        "RPRT_ServoEncoderCap",
        [px, 0.888, pz],
        [px, 0.897, pz],
        radius=0.048,
        radius2=0.042,
        mat="MAT_CARBON_MATTE",
        segments=24,
        bevel=0.0018,
        parent=jnt_rp,
        coll=coll,
    )
    # Solenoid lock-pin turret boss around JNT_REAR_HUB_LOCK [0.0, 0.855, -0.995] strictly y >= 0.836 m!
    # Outer radius 0.018 m at dz = +0.080 -> inner edge at r = 0.062 m > trunnion shaft r = 0.058 m (+4 mm clear!)
    lock_pos = joints_spec["JNT_REAR_HUB_LOCK"]["world_pos_gltf"]
    create_tube_between(
        "RPRT_LockSolenoidTurret",
        [lock_pos[0], 0.836, lock_pos[2]],
        [lock_pos[0], 0.872, lock_pos[2]],
        outer_radius=0.018,
        inner_radius=0.0125,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=20,
        bevel=0.0014,
        parent=jnt_rp,
        coll=coll,
    )

    # -----------------------------------------------------------------------
    # B6. JNT_REAR_HUB_LOCK — Retractable Hardened Titanium Shear Lock Pin
    #     Engaged (0.000 m): y in [0.818, 0.872] inside drilled Ø24.4 mm crown detent bore!
    #     Retracted (+0.018 m): y_min = 0.836 m (+2.0 mm clear above rotating U-yoke y_max = 0.834 m!)
    # -----------------------------------------------------------------------
    rhl_spec = joints_spec["JNT_REAR_HUB_LOCK"]
    jnt_rhl = make_joint_empty(
        "JNT_REAR_HUB_LOCK",
        rhl_spec["world_pos_gltf"],
        parent=jnt_rp,
        coll=coll,
        joint_meta=rhl_spec,
        display_size=0.03,
    )
    create_cylinder_between(
        "RHL_ShearLockPinShaft",
        [lock_pos[0], 0.818, lock_pos[2]],
        [lock_pos[0], 0.874, lock_pos[2]],
        radius=0.011,
        mat="MAT_STEEL_CHROME_ROD",
        segments=18,
        bevel=0.0012,
        parent=jnt_rhl,
        coll=coll,
    )
    create_cylinder_between(
        "RHL_LockPinCap",
        [lock_pos[0], 0.872, lock_pos[2]],
        [lock_pos[0], 0.884, lock_pos[2]],
        radius=0.0165,
        radius2=0.0145,
        mat="MAT_CALIPER_BRONZE",
        segments=18,
        bevel=0.0014,
        parent=jnt_rhl,
        coll=coll,
    )
    create_cylinder_between(
        "RHL_LockPinStatusDot",
        [lock_pos[0], 0.883, lock_pos[2]],
        [lock_pos[0], 0.887, lock_pos[2]],
        radius=0.007,
        mat="MAT_EMISSIVE_CYAN",
        segments=14,
        bevel=0.0004,
        parent=jnt_rhl,
        coll=coll,
    )

    # -----------------------------------------------------------------------
    # B7. JNT_REAR_HUB_PIVOT — 90° Vertical Trunnion, Inverted CNC U-Yoke Carrier (P0-2, P0-3, P0-4, P1-1, P1-2)
    #     HARD SEPARATION PLANE: all rotating crown/leg/detent meshes strictly y_max <= 0.834 m!
    # -----------------------------------------------------------------------
    rhp_spec = joints_spec["JNT_REAR_HUB_PIVOT"]
    jnt_rhp = make_joint_empty(
        "JNT_REAR_HUB_PIVOT",
        rhp_spec["world_pos_gltf"],
        parent=jnt_rp,
        coll=coll,
        joint_meta=rhp_spec,
        display_size=0.06,
    )

    # Central rotary slew shaft concentric inside RPRT_SlewBearingHousing bore (r=0.058 < bore 0.060,
    # stops at y = 0.866 < servo drum 0.868; radial clearance to lock turret 0.062 - 0.058 = +4.0 mm!)
    create_cylinder_between(
        "RHP_TrunnionInnerHub",
        [px, 0.806, pz],
        [px, 0.866, pz],
        radius=0.058,
        mat="MAT_TITANIUM_MACHINED",
        segments=32,
        bevel=0.0018,
        parent=jnt_rhp,
        coll=coll,
    )

    # P0-3: Exact detent receiver sockets at:
    #   - Detent0:    ( 0.000, +0.080) -> aligned at 0 deg
    #   - Detent90:   (-0.080,  0.000) -> rotates under +90 deg (+Y) directly to (0.000, +0.080)!
    #   - DetentNeg90:(+0.080,  0.000) -> rotates under -90 deg (+Y) directly to (0.000, +0.080)!
    detent_specs = (
        ("Detent0", 0.0, +0.080),
        ("Detent90", -0.080, 0.0),
        ("DetentNeg90", +0.080, 0.0),
    )
    for d_tag, dx_d, dz_d in detent_specs:
        create_tube_between(
            f"RHP_Lock{d_tag}Socket",
            [px + dx_d, 0.807, pz + dz_d],
            [px + dx_d, 0.833, pz + dz_d],  # strictly <= 0.834 m!
            outer_radius=0.0185,
            inner_radius=0.0122,  # Ø24.4 mm bore -> +1.2 mm radial clearance to Ø22 mm lock pin!
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0010,
            parent=jnt_rhp,
            coll=coll,
        )

    # Inverted CNC U-Yoke overhead crown arch strictly y in [0.806, 0.830]
    # with boolean-drilled Ø24.4 mm clearance bores at all 3 detent locations!
    crown_bridge = create_extruded_profile_xz(
        "RHP_UYokeCrownBridge",
        [
            (-0.270, pz + 0.042),
            (-0.180, pz + 0.056),
            (-0.036, pz + 0.082),
            (+0.036, pz + 0.082),
            (+0.180, pz + 0.056),
            (+0.270, pz + 0.042),
            (+0.270, pz - 0.042),
            (+0.180, pz - 0.056),
            (0.000, pz - 0.066),
            (-0.180, pz - 0.056),
            (-0.270, pz - 0.042),
        ],
        y_center=0.818,
        y_thickness=0.024,  # y in [0.806, 0.830]
        mat="MAT_CARBON_MATTE",
        parent=jnt_rhp,
        coll=coll,
        bevel=0.0028,
    )
    bridge_cutters = [
        _create_cylinder_cutter_y(
            f"_CutBridgeDetent_{d_tag}",
            x_gltf=px + dx_d,
            y_center=0.818,
            y_depth=0.044,
            z_gltf=pz + dz_d,
            radius=0.0122,
            coll=coll,
            segments=22,
        )
        for d_tag, dx_d, dz_d in detent_specs
    ]
    _cut_cnc_pockets_clean(crown_bridge, bridge_cutters, bevel_width=0.0022, bevel_segments=2)

    # Machined titanium reinforcement cap strap strictly y in [0.830, 0.834] (2 mm clear of 0.836 portal!)
    # Boolean-drilled at Detent90 & DetentNeg90 (and Detent0) so lock pin passes cleanly!
    crown_strap = create_box(
        "RHP_UYokeCrownStrap",
        size_gltf=[0.506, 0.004, 0.064],
        center_gltf=[0.0, 0.832, pz],  # y in [0.830, 0.834]
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_rhp,
        coll=coll,
        bevel=0.0009,
    )
    strap_cutters = [
        _create_cylinder_cutter_y(
            f"_CutStrapDetent_{d_tag}",
            x_gltf=px + dx_d,
            y_center=0.832,
            y_depth=0.020,
            z_gltf=pz + dz_d,
            radius=0.0122,
            coll=coll,
            segments=22,
        )
        for d_tag, dx_d, dz_d in detent_specs
    ]
    _cut_cnc_pockets_clean(crown_strap, strap_cutters, bevel_width=0.0008, bevel_segments=1)

    # Left & Right Inverted CNC U-Yoke Drop-Legs (matched to B2's sculptural DNA: 3 beveled circular
    # CNC lightening bores, rear ceramic armor cheek, bronze accent ring on hollow axle carrier boss!)
    # Inner face strictly |x| = 0.234 m (>= 0.234 m), top strictly y = 0.830 m (<= 0.834 m)!
    x_leg_center = 0.252
    x_leg_thick = 0.036   # |x| in [0.234, 0.270]
    x_rotor_plane = 0.209  # P0-4: rotor plane shifted cleanly outboard to ±0.209 m!

    for tag, s in (("L", 1.0), ("R", -1.0)):
        leg_profile_zy = [
            (pz + 0.048, 0.830),
            (pz + 0.056, 0.720),
            (pz + 0.056, 0.550),
            (pz + 0.072, 0.435),
            (pz + 0.066, 0.342),
            (pz - 0.066, 0.342),
            (pz - 0.072, 0.435),
            (pz - 0.054, 0.550),
            (pz - 0.056, 0.720),
            (pz - 0.046, 0.830),
        ]
        leg_obj = create_extruded_profile_yz(
            f"RHP_UYokeLeg_{tag}",
            leg_profile_zy,
            x_center=s * x_leg_center,
            x_thickness=x_leg_thick,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_rhp,
            coll=coll,
            bevel=0.0028,
        )
        # P1-2: Carve 3 beveled circular CNC lightening bores cleanly through drop-leg (matching B2!)
        leg_cutters = [
            _create_cylinder_cutter_x(
                f"_CutLegBore_{tag}_{pi}",
                x_center=s * x_leg_center,
                x_depth=0.055,
                y_gltf=py_c,
                z_gltf=pz + pz_off,
                radius=pr_c,
                coll=coll,
                segments=22,
            )
            for pi, (pz_off, py_c, pr_c) in enumerate(
                ((0.004, 0.735, 0.023), (0.008, 0.640, 0.022), (0.010, 0.545, 0.020))
            )
        ]
        _cut_cnc_pockets_clean(leg_obj, leg_cutters, bevel_width=0.0026, bevel_segments=2)

        # Sleek stealth ceramic rear cheek trim strip on trailing edge of drop-leg (leaves 3 bores exposed!)
        cheek_zy = [
            (pz - 0.054, 0.822),
            (pz - 0.058, 0.680),
            (pz - 0.062, 0.485),
            (pz - 0.020, 0.495),
            (pz - 0.018, 0.675),
            (pz - 0.020, 0.822),
        ]
        create_extruded_profile_yz(
            f"RHP_UYokeArmorCheek_{tag}",
            cheek_zy,
            x_center=s * 0.274,
            x_thickness=0.009,
            mat="MAT_ARMOR_CERAMIC",
            parent=jnt_rhp,
            coll=coll,
            bevel=0.002,
        )
        _create_batched_hex_bolts(
            f"RHP_CheekBolts_{tag}",
            [([s * 0.2785, by, pz - 0.038], (s, 0.0, 0.0)) for by in (0.790, 0.648, 0.515)],
            radius=0.0048,
            height=0.0038,
            parent=jnt_rhp,
            coll=coll,
            origin_gltf=[s * 0.2785, 0.65, pz - 0.038],
        )

        # Hollow axle carrier boss + signature bronze accent ring matching B2!
        create_tube_between(
            f"RHP_AxleCarrierBoss_{tag}",
            [s * 0.234, axle_pos[1], pz],
            [s * 0.282, axle_pos[1], pz],
            outer_radius=0.075,
            inner_radius=0.048,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=32,
            bevel=0.0022,
            parent=jnt_rhp,
            coll=coll,
        )
        create_tube_between(
            f"RHP_AxleCarrierAccentRing_{tag}",
            [s * 0.280, axle_pos[1], pz],
            [s * 0.287, axle_pos[1], pz],
            outer_radius=0.066,
            inner_radius=0.052,
            mat="MAT_CALIPER_BRONZE",
            segments=32,
            bevel=0.0010,
            parent=jnt_rhp,
            coll=coll,
        )
        create_tube_between(
            f"RHP_StationaryHubStub_{tag}",
            [s * 0.138, axle_pos[1], pz],
            [s * 0.236, axle_pos[1], pz],
            outer_radius=0.066,
            inner_radius=0.052,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=32,
            bevel=0.0018,
            parent=jnt_rhp,
            coll=coll,
        )
        _create_batched_hex_bolts(
            f"RHP_AxleBossBolts_{tag}",
            [
                (
                    [
                        s * 0.282,
                        axle_pos[1] + 0.067 * math.sin(2.0 * math.pi * bi / 6.0),
                        pz + 0.067 * math.cos(2.0 * math.pi * bi / 6.0),
                    ],
                    (s, 0.0, 0.0),
                )
                for bi in range(6)
            ],
            radius=0.0052,
            height=0.0042,
            parent=jnt_rhp,
            coll=coll,
            origin_gltf=[s * 0.282, axle_pos[1], pz],
        )

        # P0-4 & P1-2: Sculpted 6-piston monoblock bronze radial caliper + triangulated CNC truss
        _, p_banjo = create_radial_brake_caliper(
            f"RHP_BrakeCaliper_{tag}",
            axle_gltf=axle_pos,
            x_rotor=s * x_rotor_plane,
            angle_deg=32.0,
            parent=jnt_rhp,
            coll=coll,
        )

        # P1-1 & P2-2: Real-mesh braided brake hose anchored FLUSH into exact p_banjo (0.000 mm gap!)
        # Kept strictly y <= 0.822 m (below 0.835 portal) and |x| >= 0.228 m (clear of spinning tire/rotor)!
        create_curved_pipe_mesh(
            f"RHP_BrakeHose_{tag}",
            [
                [s * 0.228, 0.816, pz + 0.032],
                [s * 0.242, 0.720, pz + 0.056],
                [s * 0.242, 0.618, pz + 0.072],
                [s * 0.236, p_banjo.y + 0.035, p_banjo.z - 0.045],
                [p_banjo.x, p_banjo.y, p_banjo.z],
            ],
            radii=0.0052,
            mat="MAT_BRAIDED_HOSE",
            parent=jnt_rhp,
            coll=coll,
            radial_segs=12,
        )

        # High-current Rim-Drive Power Feed Busbar (real MESH, y <= 0.816 m!)
        create_curved_pipe_mesh(
            f"RHP_RimDrivePowerBusbar_{tag}",
            [
                [s * 0.228, 0.814, pz - 0.032],
                [s * 0.246, 0.720, pz - 0.058],
                [s * 0.246, 0.560, pz - 0.056],
                [s * 0.224, 0.435, pz - 0.062],
                [s * 0.175, 0.395, pz - 0.052],
            ],
            radii=0.0072,
            mat="MAT_COPPER_COIL",
            parent=jnt_rhp,
            coll=coll,
            radial_segs=12,
        )

    # Stationary Hollow-Core Rim-Drive Electromagnetic Stator Ring (on JNT_REAR_HUB_PIVOT!)
    create_tube_between(
        "RHP_RimDriveStatorCore",
        [-0.142, axle_pos[1], pz],
        [0.142, axle_pos[1], pz],
        outer_radius=0.140,
        inner_radius=0.114,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=36,
        bevel=0.002,
        parent=jnt_rhp,
        coll=coll,
    )
    for tag, s in (("L", 1.0), ("R", -1.0)):
        for wi in range(6):
            ang = 2.0 * math.pi * wi / 6.0
            p1 = [s * 0.132, axle_pos[1] + 0.062 * math.sin(ang), pz + 0.062 * math.cos(ang)]
            p2 = [s * 0.132, axle_pos[1] + 0.118 * math.sin(ang), pz + 0.118 * math.cos(ang)]
            create_cylinder_between(
                f"RHP_StatorTorqueWeb_{tag}_{wi}",
                p1,
                p2,
                radius=0.0085,
                mat="MAT_TITANIUM_MACHINED",
                segments=10,
                bevel=0.001,
                parent=jnt_rhp,
                coll=coll,
            )

    bm_stator_coils = bmesh.new()
    axle_b = gltf_to_blender_pos(axle_pos)
    for ci in range(18):
        ang = 2.0 * math.pi * ci / 18.0
        cy = axle_b.y + 0.148 * math.cos(ang)
        cz = axle_b.z + 0.148 * math.sin(ang)
        rot_x = Matrix.Rotation(ang, 4, "X")
        bmesh.ops.create_cube(
            bm_stator_coils,
            size=1.0,
            matrix=Matrix.Translation((0.0, cy, cz)) @ rot_x @ Matrix.Diagonal((0.256, 0.017, 0.032, 1.0)),
        )
    _finalize_custom_bmesh(
        "RHP_RimDriveCopperCoils",
        bm_stator_coils,
        "MAT_COPPER_COIL",
        jnt_rhp,
        coll,
        origin_gltf=axle_pos,
        bevel=0.0016,
        bevel_segments=1,
    )

    # -----------------------------------------------------------------------
    # B8. JNT_REAR_WHEEL_SPIN — Oversized 0.78m x 0.42m Sleek Batpod Tire, Rim & Twin Rotors
    # -----------------------------------------------------------------------
    rws_spec = joints_spec["JNT_REAR_WHEEL_SPIN"]
    jnt_rws = make_joint_empty(
        "JNT_REAR_WHEEL_SPIN",
        rws_spec["world_pos_gltf"],
        parent=jnt_rhp,
        coll=coll,
        joint_meta=rws_spec,
        display_size=0.06,
    )

    # 1. Exact R = 0.39000 m, W = 0.4200 m Batpod Stealth Tire matched to B2 (y_min = 0.0000 m!)
    create_batpod_rear_tire(
        "RWH_TacticalTire",
        axle_gltf=axle_pos,
        tire_radius=tire_r,
        tire_width=tire_w,
        parent=jnt_rws,
        coll=coll,
    )

    # 2. Hollow-Core Rim-Drive Outer Wheel Barrel (|x| <= 0.193 m -> +3 mm lateral clear of caliper 0.196 m!)
    create_tube_between(
        "RWH_WheelRimBarrel",
        [-0.193, axle_pos[1], pz],
        [0.193, axle_pos[1], pz],
        outer_radius=0.255,
        inner_radius=0.236,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=48,
        bevel=0.002,
        parent=jnt_rws,
        coll=coll,
    )
    # Bright machined titanium rim lip rings (r_inner = 0.244 m -> +11 mm radial clear of caliper bridge 0.233 m!)
    for tag, s in (("L", 1.0), ("R", -1.0)):
        create_tube_between(
            f"RWH_RimLipRing_{tag}",
            [s * 0.188, axle_pos[1], pz],
            [s * 0.200, axle_pos[1], pz],
            outer_radius=0.258,
            inner_radius=0.244,
            mat="MAT_TITANIUM_MACHINED",
            segments=48,
            bevel=0.0015,
            parent=jnt_rws,
            coll=coll,
        )

    # 3. Spinning Inner Magnetic Rotor Drum (r = 0.168..0.184 m, +10 mm radial air gap to copper stator!)
    create_tube_between(
        "RWH_RimDriveRotorRing",
        [-0.154, axle_pos[1], pz],
        [0.154, axle_pos[1], pz],
        outer_radius=0.184,
        inner_radius=0.168,
        mat="MAT_TITANIUM_MACHINED",
        segments=40,
        bevel=0.0018,
        parent=jnt_rws,
        coll=coll,
    )
    # 10 sculpted Y-split billet wheel spokes strictly inboard |x| <= 0.184 m (+12 mm clear of caliper!)
    bm_spokes = bmesh.new()
    for si in range(10):
        ang = 2.0 * math.pi * si / 10.0
        for s_side in (1.0, -1.0):
            for branch in (-0.09, +0.09):
                p_in = Vector((s_side * 0.152, axle_b.y + 0.176 * math.cos(ang), axle_b.z + 0.176 * math.sin(ang)))
                p_out = Vector(
                    (
                        s_side * 0.176,
                        axle_b.y + 0.242 * math.cos(ang + branch),
                        axle_b.z + 0.242 * math.sin(ang + branch),
                    )
                )
                d = p_out - p_in
                mid = 0.5 * (p_in + p_out)
                rot = rotation_between_vectors(Vector((0.0, 0.0, 1.0)), d)
                bmesh.ops.create_cube(
                    bm_spokes,
                    size=1.0,
                    matrix=Matrix.Translation(mid) @ rot @ Matrix.Diagonal((0.013, 0.018, d.length, 1.0)),
                )
    _finalize_custom_bmesh(
        "RWH_BilletYSpokes",
        bm_spokes,
        "MAT_ALUMINUM_DARK_ANODIZED",
        jnt_rws,
        coll,
        origin_gltf=axle_pos,
        bevel=0.0015,
        bevel_segments=1,
    )

    # 4. P0-4: Twin Drilled & Slotted Wave Stainless Brake Rotors strictly at |x| = 0.209 m (r = 0.170..0.221 m)
    for tag, s in (("L", 1.0), ("R", -1.0)):
        create_drilled_wave_rotor(
            f"RWH_BrakeRotor_{tag}",
            axle_gltf=axle_pos,
            x_plane=s * x_rotor_plane,
            r_inner=0.170,
            r_outer=0.221,
            thickness=0.006,
            parent=jnt_rws,
            coll=coll,
        )

    return jnt_rsa


# ---------------------------------------------------------------------------
# Comprehensive Phase 4 Kinematic & Clearance Self-Verification
# ---------------------------------------------------------------------------

def _eval_world_verts_gltf(obj: bpy.types.Object, depsgraph: bpy.types.Depsgraph) -> list[Vector]:
    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()
    if mesh is None:
        return []
    mw = eval_obj.matrix_world
    pts = [Vector(blender_to_gltf_pos(mw @ v.co)) for v in mesh.vertices]
    eval_obj.to_mesh_clear()
    return pts


def verify_rear_powertrain(
    roots: Sequence[bpy.types.Object],
    manifest: dict,
    datums: dict,
    tf_spec: dict,
) -> None:
    """Strictly verify all 16 joints, ground contact, and every P0/P1 mechanical clearance gate."""
    joints_spec = tf_spec["joints"]
    env = datums["part_envelopes_cruise"]["rear_powertrain"]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    all_objs = collect_hierarchy(roots)
    obj_by_name = {o.name: o for o in all_objs}

    # 1. All 16 JNT_* pivots <= 0.5 mm (including JNT_THRUSTER_PETAL_0..5 at z = -0.580!)
    expected_joints = [k for k, v in joints_spec.items() if v.get("part") == "rear_powertrain"]
    max_err_mm = 0.0
    for jname in expected_joints:
        if jname not in manifest["joints"]:
            raise RuntimeError(f"Missing required joint '{jname}' in manifest!")
        exp = joints_spec[jname]["world_pos_gltf"]
        got = manifest["joints"][jname]["world_pos_gltf"]
        err_mm = math.dist(exp, got) * 1000.0
        max_err_mm = max(max_err_mm, err_mm)
        if err_mm > 0.5:
            raise RuntimeError(f"Joint '{jname}' mismatch: expected {exp}, got {got} ({err_mm:.3f} mm)")

    # 2. Evaluated vertex bounds + ground contact + envelope check
    min_g = [math.inf, math.inf, math.inf]
    max_g = [-math.inf, -math.inf, -math.inf]
    for obj in all_objs:
        if obj.type != "MESH":
            continue
        for p in _eval_world_verts_gltf(obj, depsgraph):
            for i in range(3):
                if p[i] < min_g[i]:
                    min_g[i] = p[i]
                if p[i] > max_g[i]:
                    max_g[i] = p[i]

    assert abs(min_g[1]) <= 0.001, f"Ground contact error: y_min = {min_g[1]:.5f} m (must be 0.000 ± 0.001 m)"
    for i, ax in enumerate(("X", "Y", "Z")):
        assert min_g[i] >= env["min"][i] - 0.001, f"Envelope min {ax} violation: {min_g[i]:.4f} < {env['min'][i]}"
        assert max_g[i] <= env["max"][i] + 0.001, f"Envelope max {ax} violation: {max_g[i]:.4f} > {env['max'][i]}"

    # 3. P0-1 Thruster Petal Kinematics (flares OUTWARD at +24 deg, closed exit z >= -0.645, clears liner & ring)
    p0_verts = _eval_world_verts_gltf(obj_by_name["THR_Petal_0_Feather"], depsgraph)
    p0_min_z = min(v.z for v in p0_verts)
    p0_max_z = max(v.z for v in p0_verts)
    assert -0.645 <= p0_min_z <= -0.635, f"P0-1 closed thruster exit z={p0_min_z:.4f} out of [-0.645, -0.635]"
    assert p0_max_z <= -0.585, f"P0-1 petal front z={p0_max_z:.4f} too close to iris ring!"
    # Check +24 deg rotation around Petal 0 axis [+1, 0, 0] at pivot [0, 0.605, -0.580]
    piv0 = Vector(joints_spec["JNT_THRUSTER_PETAL_0"]["world_pos_gltf"])
    ang24 = math.radians(24.0)
    ca, sa = math.cos(ang24), math.sin(ang24)
    tip0 = min(p0_verts, key=lambda v: v.z)
    rel = tip0 - piv0
    # Right-handed rotation about +X in glTF: y' = y*cos - z*sin, z' = y*sin + z*cos
    y_rot = piv0.y + rel.y * ca - rel.z * sa
    assert y_rot > tip0.y + 0.020, f"P0-1 petal 0 failed to flare outward: y0={tip0.y:.4f} -> y24={y_rot:.4f}"

    # 4. P0-2 Hard y = 0.835 m separation plane (Fixed Portal/Swingarm >= 0.8358 vs Rotating U-Yoke <= 0.8342)
    for obj in all_objs:
        if obj.type != "MESH" or obj.parent is None:
            continue
        pname = obj.parent.name
        if pname in ("JNT_REAR_SWINGARM", "JNT_REAR_PORTAL"):
            verts = _eval_world_verts_gltf(obj, depsgraph)
            over_tire_y = [v.y for v in verts if v.z <= -0.76]
            if over_tire_y:
                assert min(over_tire_y) >= 0.8355, (
                    f"P0-2 fixed '{obj.name}' violates y >= 0.836 over tire: min_y={min(over_tire_y):.5f}"
                )
        elif pname == "JNT_REAR_HUB_PIVOT" and obj.name != "RHP_TrunnionInnerHub":
            verts = _eval_world_verts_gltf(obj, depsgraph)
            if verts:
                ymax = max(v.y for v in verts)
                assert ymax <= 0.8345, (
                    f"P0-2 rotating '{obj.name}' violates y <= 0.834: max_y={ymax:.5f}"
                )

    # 5. P0-3 Detent90 rotation alignment check
    d90_verts = _eval_world_verts_gltf(obj_by_name["RHP_LockDetent90Socket"], depsgraph)
    d90_cx = 0.5 * (min(v.x for v in d90_verts) + max(v.x for v in d90_verts))
    d90_cz = 0.5 * (min(v.z for v in d90_verts) + max(v.z for v in d90_verts))
    portal_c = joints_spec["JNT_REAR_PORTAL"]["world_pos_gltf"]
    lock_c = joints_spec["JNT_REAR_HUB_LOCK"]["world_pos_gltf"]
    dx_l, dz_l = d90_cx - portal_c[0], d90_cz - portal_c[2]
    # Rotate +90 deg around +Y: x' = dz, z' = -dx
    rot_x = portal_c[0] + dz_l
    rot_z = portal_c[2] - dx_l
    detent_err_mm = math.hypot(rot_x - lock_c[0], rot_z - lock_c[2]) * 1000.0
    assert detent_err_mm < 0.2, f"P0-3 Detent90 misalignment at +90 deg: {detent_err_mm:.3f} mm"

    # 6. P0-4 Caliper vs Wheel/Rotor/Rim clearance check
    for tag in ("L", "R"):
        inner_v = _eval_world_verts_gltf(obj_by_name[f"RHP_BrakeCaliper_{tag}_InnerJaw"], depsgraph)
        bridge_v = _eval_world_verts_gltf(obj_by_name[f"RHP_BrakeCaliper_{tag}_BridgeArch"], depsgraph)
        rotor_v = _eval_world_verts_gltf(obj_by_name[f"RWH_BrakeRotor_{tag}_Disc"], depsgraph)
        cal_min_x = min(abs(v.x) for v in inner_v)
        cal_max_x = max(abs(v.x) for v in bridge_v)
        rot_min_x = min(abs(v.x) for v in rotor_v)
        rot_max_x = max(abs(v.x) for v in rotor_v)
        assert cal_min_x >= 0.1955, f"P0-4 caliper inner jaw {cal_min_x:.4f} too close to rim barrel 0.193!"
        assert cal_max_x <= 0.2305, f"P0-4 caliper bridge {cal_max_x:.4f} > 0.230!"
        assert 0.2055 <= rot_min_x and rot_max_x <= 0.2125, f"P0-4 rotor X bounds [{rot_min_x:.4f}, {rot_max_x:.4f}]"

    # 7. P0-5 Branch A exhaust/plenum/intake clearances
    for name in ("PT_InconelExhaustHeader_L", "PT_TurbinePlenumSupportStrutLow_L", "PT_FuelLine_L"):
        verts = _eval_world_verts_gltf(obj_by_name[name], depsgraph)
        front_y = [v.y for v in verts if v.z >= -0.540]
        assert max(front_y) <= 0.346, f"P0-5 '{name}' exceeds y <= 0.345 ahead of z=-0.540: {max(front_y):.4f}"
    cap_v = _eval_world_verts_gltf(obj_by_name["PT_TurbinePlenumEndCap"], depsgraph)
    assert max(v.z for v in cap_v) <= -0.5245, f"P0-5 plenum front cone z={max(v.z for v in cap_v):.4f} > -0.525"
    duct_v = _eval_world_verts_gltf(obj_by_name["PT_IntakeDuct_L"], depsgraph)
    duct_hi_x = [abs(v.x) for v in duct_v if v.y >= 0.42]
    assert min(duct_hi_x) >= 0.145, f"P0-5 intake duct inner |x|={min(duct_hi_x):.4f} < 0.145!"

    # 8. P0-6 Monoshock full-bump & reservoir clearance check
    v_up = Vector(datums["datums"]["DATUM_REAR_SHOCK_UPPER"])
    v_lo = Vector(datums["datums"]["DATUM_REAR_SHOCK_LOWER"])
    shk_u = (v_lo - v_up).normalized()
    coil_v = _eval_world_verts_gltf(obj_by_name["RSHK_HelicalCoilSpring"], depsgraph)
    coil_s_max = max((v - v_up).dot(shk_u) for v in coil_v)
    assert coil_s_max <= 0.2725, f"P0-6 coil spring max s={coil_s_max:.4f} > 0.272 (full bump retainer at 0.2746)!"
    res_v = _eval_world_verts_gltf(obj_by_name["RSHK_NitrogenReservoir"], depsgraph)
    assert max(v.x for v in res_v) <= 0.055, f"P0-6 reservoir x_max={max(v.x for v in res_v):.4f} > 0.055!"

    # 9. P1-1 Brake hose anchored flush into caliper banjo fitting
    for tag in ("L", "R"):
        hose_v = _eval_world_verts_gltf(obj_by_name[f"RHP_BrakeHose_{tag}"], depsgraph)
        banjo_v = _eval_world_verts_gltf(obj_by_name[f"RHP_BrakeCaliper_{tag}_BanjoFitting"], depsgraph)
        bc = sum(banjo_v, Vector((0.0, 0.0, 0.0))) / len(banjo_v)
        min_d_mm = min((v - bc).length for v in hose_v) * 1000.0
        assert min_d_mm <= 6.5, f"P1-1 brake hose {tag} detached from banjo ({min_d_mm:.2f} mm)!"

    # 10. P2-2 Zero null AABBs in manifest
    null_aabbs = [m["name"] for m in manifest["meshes"] if m["aabb_gltf"] is None]
    assert not null_aabbs, f"P2-2 curves missing manifest AABB: {null_aabbs}"

    print(
        f"[B3 VERIFY] ALL P0/P1/P2 CHECKS PASSED!\n"
        f"  Joints       : {len(expected_joints)}/{len(expected_joints)} (max err {max_err_mm:.4f} mm)\n"
        f"  Ground       : y_min = {min_g[1]:+.5f} m (EXACT)\n"
        f"  AABB glTF    : min={[round(v, 4) for v in min_g]} max={[round(v, 4) for v in max_g]}\n"
        f"  Thruster P0  : closed z=[{p0_min_z:.4f}, {p0_max_z:.4f}], +24deg flare +{(y_rot - tip0.y)*1000:.1f} mm\n"
        f"  Detent90 err : {detent_err_mm:.4f} mm | Coil s_max: {coil_s_max:.4f} m | Res x_max: {max(v.x for v in res_v):.4f} m"
    )


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def build_rear_powertrain(render_sheet: bool = True) -> dict:
    clear_scene()
    get_all_materials()

    datums = load_datums()
    tf_spec = load_transformation_spec()
    joints_spec = tf_spec["joints"]

    coll = ensure_collection("B3_RearPowertrain")

    jnt_powertrain_attach = build_powertrain_and_thruster(joints_spec, coll)
    jnt_rear_spine_attach = build_rear_suspension_and_wheel(datums, joints_spec, coll)

    roots = [jnt_powertrain_attach, jnt_rear_spine_attach]
    manifest = export_part_glb_and_manifest("rear_powertrain", roots)

    print("\n=== B3 Rear Powertrain Build Summary ===")
    print(f"GLB size : {manifest['glb_size_bytes']:,} bytes")
    print(
        f"Objects  : {manifest['object_count']} | Batched Meshes: {manifest['mesh_count']} "
        f"(unbatched: {manifest['unbatched_mesh_count']})"
    )
    print(f"Geometry : {manifest['total_verts']:,} verts | {manifest['total_tris']:,} tris")
    print(f"AABB glTF: min={manifest['aabb_gltf']['min']} max={manifest['aabb_gltf']['max']}")

    verify_rear_powertrain(roots, manifest, datums, tf_spec)

    if render_sheet:
        sheet_path = render_review_sheet(
            "rear_powertrain",
            roots,
            tile_w=640,
            tile_h=360,
            samples=24,
        )
        print(f"Render   : {sheet_path}")

    return manifest


if __name__ == "__main__":
    build_rear_powertrain(render_sheet=True)
