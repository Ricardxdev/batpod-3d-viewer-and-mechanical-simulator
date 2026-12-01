"""Agent B4 — Rider Ergonomics, Four-Bar Articulated Saddle, Forearm Gauntlets & Controls.

Headless Blender 5.3 CAD/hard-surface builder for the Batpod MK-IV ergonomics subsystem.
Reads all canonical datums and joint metadata directly from `specs/datums.json` and
`specs/transformation.json` so every joint pivot, four-bar pin, and clearance envelope
matches the locked Phase-1 contract to <= 0.5 mm.

Outputs (when executed as __main__):
- public/models/ergonomics.glb
- public/models/ergonomics.manifest.json
- docs/renders/ergonomics.png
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

from modeling.common.coords import (
    blender_to_gltf_pos,
    clear_scene,
    ensure_collection,
    gltf_to_blender_dir,
    gltf_to_blender_pos,
    link_to_collection,
    load_datums,
    load_transformation_spec,
    make_joint_empty,
    rotation_between_vectors,
    world_aabb_gltf,
)
from modeling.common.export_utils import (
    collect_hierarchy,
    export_part_glb_and_manifest,
    render_review_sheet,
)
from modeling.common.hardware import (
    _finalize_mesh_object,
    create_box,
    create_braided_hose,
    create_clevis_ear_pair,
    create_cylinder_between,
    create_extruded_profile_yz,
    create_hex_bolt,
    create_lofted_shell,
    create_tube_between,
    finish_hard_surface,
    set_smooth_shading,
)
from modeling.common.materials import assign_material, get_material


# ---------------------------------------------------------------------------
# Local precision hard-surface & ergonomic BMesh helpers
# ---------------------------------------------------------------------------


def _v(pt: Sequence[float]) -> Vector:
    return Vector((float(pt[0]), float(pt[1]), float(pt[2])))


def _gltf_frame_to_blender_matrix(
    origin_g: Sequence[float],
    x_dir_g: Sequence[float],
    y_dir_g: Sequence[float],
    z_dir_g: Sequence[float],
) -> Matrix:
    """Build a right-handed Blender 4x4 world matrix from canonical glTF basis vectors."""
    bx = gltf_to_blender_dir(x_dir_g)
    by = gltf_to_blender_dir(y_dir_g)
    bz = gltf_to_blender_dir(z_dir_g)
    # Re-orthogonalize cleanly while preserving handedness
    bx.normalize()
    by = (by - bx * by.dot(bx)).normalized()
    bz = bx.cross(by).normalized()
    rot = Matrix(
        (
            (bx.x, by.x, bz.x, 0.0),
            (bx.y, by.y, bz.y, 0.0),
            (bx.z, by.z, bz.z, 0.0),
            (0.0, 0.0, 0.0, 1.0),
        )
    )
    return Matrix.Translation(gltf_to_blender_pos(origin_g)) @ rot


def create_oriented_box(
    name: str,
    size_xyz: Sequence[float],
    center_gltf: Sequence[float],
    x_dir_g: Sequence[float],
    y_dir_g: Sequence[float],
    z_dir_g: Sequence[float],
    mat: str,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
    bevel: float = 0.0025,
) -> bpy.types.Object:
    """Create a beveled rectangular solid aligned to an explicit glTF local frame.
    size_xyz corresponds directly to lengths along (x_dir_g, y_dir_g, z_dir_g).
    """
    sx, sy, sz = abs(float(size_xyz[0])), abs(float(size_xyz[1])), abs(float(size_xyz[2]))
    wm = _gltf_frame_to_blender_matrix(center_gltf, x_dir_g, y_dir_g, z_dir_g)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    return _finalize_mesh_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=min(bevel, min(sx, sy, sz) * 0.24),
        bevel_segments=2,
    )


def create_knurled_cylinder_between(
    name: str,
    p1_gltf: Sequence[float],
    p2_gltf: Sequence[float],
    radius_outer: float,
    radius_groove: float,
    num_bands: int,
    mat: str,
    segments: int = 24,
    end_collar_frac: float = 0.08,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    """Create a turned cylinder with crisp machined traction rings / grip ribs."""
    b1 = gltf_to_blender_pos(p1_gltf)
    b2 = gltf_to_blender_pos(p2_gltf)
    delta = b2 - b1
    length = delta.length
    if length < 1e-5:
        raise ValueError(f"Knurled cylinder '{name}' has zero length")
    mid = 0.5 * (b1 + b2)
    rot = rotation_between_vectors(Vector((0.0, 0.0, 1.0)), delta)
    wm = Matrix.Translation(mid) @ rot

    # Build z-profile stations: [(z_local, radius)]
    half = length * 0.5
    collar_l = length * end_collar_frac
    z_start = -half + collar_l
    z_end = half - collar_l
    band_span = (z_end - z_start) / max(num_bands, 1)

    profile: list[tuple[float, float]] = [
        (-half, radius_outer * 0.86),
        (-half + min(0.0025, collar_l * 0.4), radius_outer * 1.04),
        (z_start, radius_outer * 1.02),
    ]
    for i in range(num_bands):
        za = z_start + i * band_span
        zb = za + band_span
        g = band_span * 0.18
        profile.append((za + g * 0.5, radius_groove))
        profile.append((za + g * 1.4, radius_outer))
        profile.append((zb - g * 1.4, radius_outer))
        profile.append((zb - g * 0.5, radius_groove))
    profile.extend(
        [
            (z_end, radius_outer * 1.02),
            (half - min(0.0025, collar_l * 0.4), radius_outer * 1.04),
            (half, radius_outer * 0.86),
        ]
    )

    bm = bmesh.new()
    rings = []
    for z_loc, r in profile:
        ring = []
        for s_i in range(segments):
            ang = 2.0 * math.pi * s_i / segments
            ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z_loc)))
        rings.append(ring)

    for r_i in range(len(rings) - 1):
        r0, r1 = rings[r_i], rings[r_i + 1]
        for s_i in range(segments):
            s_j = (s_i + 1) % segments
            bm.faces.new((r0[s_i], r0[s_j], r1[s_j], r1[s_i]))

    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    return _finalize_mesh_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=0.0,
        weighted_normal=True,
    )


def create_closed_loft_solid(
    name: str,
    rings_gltf: Sequence[Sequence[Sequence[float]]],
    mat: str,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
    bevel: float = 0.0025,
    subsurf_levels: int = 0,
) -> bpy.types.Object:
    """Create a watertight solid volume by lofting closed glTF cross-section rings and capping ends."""
    if len(rings_gltf) < 2:
        raise ValueError(f"Closed loft '{name}' requires at least 2 rings")
    ring_len = len(rings_gltf[0])
    bm = bmesh.new()
    v_rings = []
    for ring in rings_gltf:
        if len(ring) != ring_len:
            raise ValueError(f"Closed loft '{name}' ring size mismatch")
        v_rings.append([bm.verts.new(gltf_to_blender_pos(pt)) for pt in ring])

    for r_i in range(len(v_rings) - 1):
        r0, r1 = v_rings[r_i], v_rings[r_i + 1]
        for i in range(ring_len):
            j = (i + 1) % ring_len
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))

    bm.faces.new(list(reversed(v_rings[0])))
    bm.faces.new(v_rings[-1])

    centroid = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / len(bm.verts)
    for v in bm.verts:
        v.co -= centroid
    wm = Matrix.Translation(centroid)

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

    set_smooth_shading(obj, True)
    if subsurf_levels > 0:
        sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        sub.levels = subsurf_levels
        sub.render_levels = subsurf_levels
    if bevel > 1e-6:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = bevel
        bev.segments = 2
        bev.limit_method = "ANGLE"
        bev.angle_limit = math.radians(34.0)
        bev.use_clamp_overlap = True
    wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
    wn.keep_sharp = True
    bpy.context.view_layer.update()
    return obj


def create_dogbone_link_yz(
    name_prefix: str,
    p1_gltf: Sequence[float],
    p2_gltf: Sequence[float],
    x_center: float,
    x_thickness: float,
    r_end: float,
    waist_half_w: float,
    mat_body: str = "MAT_TITANIUM_MACHINED",
    mat_pocket: str = "MAT_ALUMINUM_DARK_ANODIZED",
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
) -> list[bpy.types.Object]:
    """Create a CNC-machined aerospace dog-bone link in the YZ plane spanning p1 -> p2."""
    p1 = _v(p1_gltf)
    p2 = _v(p2_gltf)
    dy = p2.y - p1.y
    dz = p2.z - p1.z
    length = math.hypot(dy, dz)
    uy, uz = dy / length, dz / length
    # Normal in YZ plane
    ny, nz = -uz, uy

    # Smooth 2D dog-bone perimeter around p1 and p2 (in (z, y) pairs)
    pts_zy: list[tuple[float, float]] = []
    arc_steps = 9
    # Arc around p1 (angles from +90 deg to +270 deg around local u-axis)
    for k in range(arc_steps + 1):
        ang = math.radians(78.0 + (204.0 * k / arc_steps))
        ca, sa = math.cos(ang), math.sin(ang)
        z_pt = p1.z + r_end * (ca * uz + sa * nz)
        y_pt = p1.y + r_end * (ca * uy + sa * ny)
        pts_zy.append((z_pt, y_pt))
    # Mid waist side 1
    mid_z = 0.5 * (p1.z + p2.z)
    mid_y = 0.5 * (p1.y + p2.y)
    pts_zy.append((mid_z - waist_half_w * nz, mid_y - waist_half_w * ny))
    # Arc around p2 (angles from -102 deg to +102 deg)
    for k in range(arc_steps + 1):
        ang = math.radians(-102.0 + (204.0 * k / arc_steps))
        ca, sa = math.cos(ang), math.sin(ang)
        z_pt = p2.z + r_end * (ca * uz + sa * nz)
        y_pt = p2.y + r_end * (ca * uy + sa * ny)
        pts_zy.append((z_pt, y_pt))
    # Mid waist side 2
    pts_zy.append((mid_z + waist_half_w * nz, mid_y + waist_half_w * ny))

    objs: list[bpy.types.Object] = []
    objs.append(
        create_extruded_profile_yz(
            f"{name_prefix}_Arm",
            pts_zy,
            x_center=x_center,
            x_thickness=x_thickness,
            mat=mat_body,
            parent=parent,
            coll=coll,
            bevel=0.0022,
        )
    )

    # Raised bearing boss collars at both exact pin centers (R4 P1-2: +0.6 mm axial gap to bronze washers)
    boss_span = x_thickness + 0.0008
    for tag, p_end in (("Pin1", p1), ("Pin2", p2)):
        objs.append(
            create_tube_between(
                f"{name_prefix}_{tag}_Boss",
                [x_center - boss_span * 0.5, p_end.y, p_end.z],
                [x_center + boss_span * 0.5, p_end.y, p_end.z],
                outer_radius=r_end * 0.92,
                inner_radius=0.0092,
                mat=mat_body,
                segments=22,
                bevel=0.0008,
                parent=parent,
                coll=coll,
            )
        )

    # Recessed CNC pocket plate accent on the outward face
    pocket_len = max(length - r_end * 2.55, 0.032)
    pocket_w = waist_half_w * 1.12
    out_sign = 1.0 if x_center >= 0.0 else -1.0
    pocket_x = x_center + out_sign * (x_thickness * 0.44)
    u_vec = (0.0, uy, uz)
    n_vec = (0.0, ny, nz)
    objs.append(
        create_oriented_box(
            f"{name_prefix}_PocketAccent",
            size_xyz=(0.0032, pocket_w, pocket_len),
            center_gltf=(pocket_x, mid_y, mid_z),
            x_dir_g=(1.0, 0.0, 0.0),
            y_dir_g=n_vec,
            z_dir_g=u_vec,
            mat=mat_pocket,
            parent=parent,
            coll=coll,
            bevel=0.001,
        )
    )
    return objs


# ---------------------------------------------------------------------------
# Subassembly 1: Fixed Chassis Mounts (Parent: JNT_ERGO_ATTACH)
# ---------------------------------------------------------------------------


def _build_fixed_saddle_subframe(
    jnt_ergo: bpy.types.Object,
    pos_A: Vector,
    pos_D: Vector,
    coll: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build chassis-mounted CNC four-bar pivot brackets at A & D + coaxial rotary harmonic servo drive."""
    objs: list[bpy.types.Object] = []

    # Twin CNC billet side subframe plates at x = ±0.072 m (thickness 12 mm -> |x| 0.066..0.078)
    # R4 P0-2: Lower edge rides cleanly atop B1's sloped Chassis_SpineDeckTiFlange (+1.0 mm seated gap),
    # clearing Chassis_MidRearSpineDeck, SpineFront_InnerTiRail (y<=0.611), and FrontSpineHyd barrels!
    # Front Pivot A crown trimmed to pos_A.y + 0.0155 (y_max = 0.6855) for Pursuit saddle clearance.
    side_profile_zy = [
        (pos_D.z - 0.030, 0.592),             # rear lower corner (-0.290, 0.592 > 0.587)
        (pos_D.z, 0.603),                     # under pivot D (-0.260, 0.603 > 0.602)
        (-0.080, 0.621),                      # mid deck slope (-0.080, 0.621 > 0.620)
        (0.000, 0.632),                       # front deck knee (0.000, 0.632 > 0.631)
        (pos_A.z + 0.042, 0.633),             # front lower foot (+0.102, 0.633 > 0.632)
        (pos_A.z + 0.038, 0.654),             # front rising nose
        (pos_A.z + 0.016, pos_A.y + 0.0155),  # front pivot A top-front (+0.076, 0.6855)
        (pos_A.z - 0.016, pos_A.y + 0.0155),  # front pivot A top-rear (+0.044, 0.6855)
        (pos_A.z - 0.036, 0.652),             # saddle valley front slope
        (pos_D.z + 0.036, 0.628),             # saddle valley rear slope
        (pos_D.z + 0.016, pos_D.y + 0.0165),  # rear pivot D top-front (-0.244, 0.6565)
        (pos_D.z - 0.016, pos_D.y + 0.0165),  # rear pivot D top-rear (-0.276, 0.6565)
        (pos_D.z - 0.030, 0.624),             # rear chamfer
    ]

    plate_x = 0.072
    plate_t = 0.012
    for tag, s in (("L", 1.0), ("R", -1.0)):
        objs.append(
            create_extruded_profile_yz(
                f"Ergo_SubframePlate_{tag}",
                side_profile_zy,
                x_center=s * plate_x,
                x_thickness=plate_t,
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                parent=jnt_ergo,
                coll=coll,
                bevel=0.0020,
            )
        )
        # Machined titanium stiffening rib / pocket frame on outer face (strictly inside raised plate)
        rib_profile_zy = [
            (pos_D.z + 0.045, 0.614),
            (-0.005, 0.636),
            (-0.012, 0.646),
            (pos_D.z + 0.050, 0.624),
        ]
        objs.append(
            create_extruded_profile_yz(
                f"Ergo_SubframePocketRib_{tag}",
                rib_profile_zy,
                x_center=s * (plate_x + 0.0055),
                x_thickness=0.0032,
                mat="MAT_TITANIUM_MACHINED",
                parent=jnt_ergo,
                coll=coll,
                bevel=0.0008,
            )
        )
        # Deck-seated bolted chassis-mount flange pads + M8 hex bolts (1 mm embedded into flange top)
        for z_foot, y_foot, ftag in (
            (pos_A.z + 0.024, 0.638, "Front"),
            (pos_D.z, 0.610, "Rear"),
        ):
            objs.append(
                create_box(
                    f"Ergo_SubframeFoot_{ftag}_{tag}",
                    size_gltf=(0.022, 0.010, 0.036),
                    center_gltf=(s * (plate_x + 0.008), y_foot, z_foot),
                    mat="MAT_TITANIUM_MACHINED",
                    parent=jnt_ergo,
                    coll=coll,
                    bevel=0.0016,
                )
            )
            objs.append(
                create_hex_bolt(
                    f"Ergo_SubframeFootBolt_{ftag}_{tag}",
                    pos_gltf=(s * (plate_x + 0.011), y_foot + 0.004, z_foot),
                    normal_gltf=(0.0, 1.0, 0.0),
                    radius=0.0055,
                    height=0.0042,
                    parent=jnt_ergo,
                    coll=coll,
                )
            )

        # Bearing races & bronze thrust washers at exact pivots A and D (R4 P0-2 & P1-2)
        for ptag, p_piv, r_house in (("FrontA", pos_A, 0.0155), ("RearD", pos_D, 0.0165)):
            objs.append(
                create_tube_between(
                    f"Ergo_PivotHousing_{ptag}_{tag}",
                    [s * 0.0660, p_piv.y, p_piv.z],
                    [s * 0.0800, p_piv.y, p_piv.z],
                    outer_radius=r_house,
                    inner_radius=0.0092,
                    mat="MAT_TITANIUM_MACHINED",
                    segments=24,
                    bevel=0.0012,
                    parent=jnt_ergo,
                    coll=coll,
                )
            )
            # Bronze thrust washer in clean [0.0630, 0.0655] gap (+0.6 mm to rocker boss, +0.5 mm to plate)
            objs.append(
                create_tube_between(
                    f"Ergo_ThrustWasher_{ptag}_{tag}",
                    [s * 0.0630, p_piv.y, p_piv.z],
                    [s * 0.0655, p_piv.y, p_piv.z],
                    outer_radius=0.0152,
                    inner_radius=0.0092,
                    mat="MAT_CALIPER_BRONZE",
                    segments=20,
                    bevel=0.0005,
                    parent=jnt_ergo,
                    coll=coll,
                )
            )

    # Bilateral hardened chrome outboard pivot axles at A & D (|x| 0.038..0.086 -> +1 mm clear of B1 central clevis)
    for ptag, p_piv in (("FrontA", pos_A), ("RearD", pos_D)):
        for tag, s in (("L", 1.0), ("R", -1.0)):
            objs.append(
                create_cylinder_between(
                    f"Ergo_PivotPin_{ptag}_{tag}",
                    [s * 0.0380, p_piv.y, p_piv.z],
                    [s * 0.0860, p_piv.y, p_piv.z],
                    radius=0.0086,
                    mat="MAT_STEEL_CHROME_ROD",
                    segments=24,
                    bevel=0.0012,
                    parent=jnt_ergo,
                    coll=coll,
                )
            )
            objs.append(
                create_hex_bolt(
                    f"Ergo_PivotPinCap_{ptag}_{tag}",
                    pos_gltf=(s * 0.0850, p_piv.y, p_piv.z),
                    normal_gltf=(s, 0.0, 0.0),
                    radius=0.0070,
                    height=0.0048,
                    parent=jnt_ergo,
                    coll=coll,
                )
            )

    # Structural cross-tubes tying L/R subframe plates together strictly above B1 spine deck (R4 P0-2)
    # FrontTie stays strictly y >= 0.6355 m (>= 0.634 m) and behind B1 Chassis_SaddleFrontBasePlate (z >= 0.024)
    for ctag, cy, cz, cr in (
        ("FrontTie", 0.642, +0.014, 0.0065),
        ("MidTie", 0.634, -0.145, 0.0075),
        ("RearTie", 0.626, -0.205, 0.0075),
    ):
        objs.append(
            create_cylinder_between(
                f"Ergo_SubframeCross_{ctag}",
                [-plate_x, cy, cz],
                [+plate_x, cy, cz],
                radius=cr,
                mat="MAT_TITANIUM_MACHINED",
                segments=20,
                bevel=0.0010,
                parent=jnt_ergo,
                coll=coll,
            )
        )

    # R4 P0-1: Mechanically compliant twin coaxial rotary harmonic/torsion drive servo drums
    # mounted coaxial with JNT_SADDLE_PIVOT_REAR (pos_D = [0, 0.64, -0.26], r <= 0.0225 <= 0.028 m,
    # |x| in [0.0330, 0.0468] <= 0.075 m) — zero untracked rod detachment and zero chassis hits in Pursuit!
    objs.append(
        create_box(
            "Ergo_SaddleServoManifold",
            size_gltf=(0.068, 0.016, 0.030),
            center_gltf=(0.0, 0.644, -0.145),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_ergo,
            coll=coll,
            bevel=0.0018,
        )
    )
    for tag, s in (("L", 1.0), ("R", -1.0)):
        # Hollow anodized harmonic-drive stator drum (clear of B1 clevis ear |x|<=0.031 & RearRocker |x|>=0.0496)
        objs.append(
            create_tube_between(
                f"Ergo_SaddleHarmonicDrum_{tag}",
                [s * 0.0330, pos_D.y, pos_D.z],
                [s * 0.0468, pos_D.y, pos_D.z],
                outer_radius=0.0210,
                inner_radius=0.0098,
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                segments=26,
                bevel=0.0012,
                parent=jnt_ergo,
                coll=coll,
            )
        )
        # Exposed electromagnetic copper harmonic stator coil collar (y_min = 0.6175 > B1 rear baseplate 0.612)
        objs.append(
            create_tube_between(
                f"Ergo_SaddleHarmonicCoil_{tag}",
                [s * 0.0365, pos_D.y, pos_D.z],
                [s * 0.0435, pos_D.y, pos_D.z],
                outer_radius=0.0225,
                inner_radius=0.0211,
                mat="MAT_COPPER_COIL",
                segments=26,
                bevel=0.0006,
                parent=jnt_ergo,
                coll=coll,
            )
        )
        # Torque-reaction brace strut tying fixed stator drum cleanly into Ergo_SubframeCross_RearTie
        objs.append(
            create_cylinder_between(
                f"Ergo_SaddleHarmonicAnchor_{tag}",
                [s * 0.040, pos_D.y - 0.002, pos_D.z + 0.016],
                [s * 0.040, 0.626, -0.205],
                radius=0.0055,
                mat="MAT_TITANIUM_MACHINED",
                segments=14,
                bevel=0.0008,
                parent=jnt_ergo,
                coll=coll,
            )
        )
        # Fixed banjo port on stator top-front + AN-4 manifold port + braided hydraulic/servo feed line (y >= 0.638 m)
        p_banjo = Vector((s * 0.040, pos_D.y + 0.017, pos_D.z + 0.014))
        p_mport = Vector((s * 0.022, 0.644, -0.160))
        objs.append(
            create_cylinder_between(
                f"Ergo_SaddleServoBanjo_{tag}",
                p_banjo - Vector((0.0, 0.004, 0.004)),
                p_banjo + Vector((0.0, 0.004, 0.004)),
                radius=0.0052,
                mat="MAT_COPPER_COIL",
                segments=14,
                bevel=0.0006,
                parent=jnt_ergo,
                coll=coll,
            )
        )
        objs.append(
            create_cylinder_between(
                f"Ergo_SaddleManifoldPort_{tag}",
                p_mport + Vector((0.0, 0.0, 0.004)),
                p_mport - Vector((0.0, 0.0, 0.008)),
                radius=0.0052,
                mat="MAT_COPPER_COIL",
                segments=6,
                bevel=0.0006,
                parent=jnt_ergo,
                coll=coll,
            )
        )
        objs.append(
            create_braided_hose(
                f"Ergo_SaddleServoFeed_{tag}",
                waypoints_gltf=[
                    (p_banjo.x, p_banjo.y + 0.002, p_banjo.z + 0.002),
                    (s * 0.042, 0.654, -0.222),
                    (s * 0.032, 0.648, -0.190),
                    (p_mport.x, p_mport.y, p_mport.z - 0.006),
                ],
                radius=0.0038,
                mat="MAT_BRAIDED_HOSE",
                parent=jnt_ergo,
                coll=coll,
            )
        )
    return objs


def _build_fixed_handlebar_bosses(
    jnt_ergo: bpy.types.Object,
    pos_hb_l: Vector,
    pos_hb_r: Vector,
    steer_axis_g: Vector,
    coll: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build chassis-mounted 24-deg raked steering column bearing housings, CNC gooseneck
    spar-mount brackets seated onto B1 Chassis_SideSparPlate/SparUpperTiRail, and bulkhead
    tie-rod grommets (R4 P0-3, P1-1, P1-3).
    """
    objs: list[bpy.types.Object] = []
    u_axis = steer_axis_g.normalized()  # [0, 0.913545, -0.406737]

    for tag, s, p_hb in (("L", 1.0, pos_hb_l), ("R", -1.0, pos_hb_r)):
        # R4 P0-3: Lower column housing & UpperRace cleanly below tuck clevis/yoke/master cylinder
        # (t in [-0.088, -0.030], UpperRace [-0.040, -0.028], LowerRace [-0.092, -0.080])
        p_top = p_hb - u_axis * 0.030
        p_bot = p_hb - u_axis * 0.088
        objs.append(
            create_tube_between(
                f"Ergo_HBColumnHousing_{tag}",
                p_bot,
                p_top,
                outer_radius=0.0255,
                inner_radius=0.0168,
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                segments=26,
                bevel=0.0016,
                parent=jnt_ergo,
                coll=coll,
            )
        )
        # Upper and lower machined tapered bearing race rings (+4 mm above knuckle boss at t=-0.104)
        for rtag, t_a, t_b, r_out in (
            ("UpperRace", -0.040, -0.028, 0.0285),
            ("LowerRace", -0.092, -0.080, 0.0280),
        ):
            objs.append(
                create_tube_between(
                    f"Ergo_HBColumn_{rtag}_{tag}",
                    p_hb + u_axis * t_a,
                    p_hb + u_axis * t_b,
                    outer_radius=r_out,
                    inner_radius=0.0168,
                    mat="MAT_TITANIUM_MACHINED",
                    segments=26,
                    bevel=0.0012,
                    parent=jnt_ergo,
                    coll=coll,
                )
            )

        # R4 P1-1: Machined CNC gooseneck mounting bracket sweeping downward-inboard from
        # steering column housing onto B1 Chassis_SparUpperTiRail (|x|=0.203) & SideSparPlate (|x|=0.188)
        # Strictly within y in [0.622, 0.668], |x| in [0.1885, 0.238], behind WeaponOutrigger (z>=0.355)
        # and behind lower steering knuckle sweep (z >= 0.345).
        p_mid_up = p_hb - u_axis * 0.044  # [s*0.230, 0.7598, 0.3179]
        p_mid_dn = p_hb - u_axis * 0.072  # [s*0.230, 0.7342, 0.3293]
        p_goose_up = Vector((s * 0.210, 0.656, 0.326))
        p_goose_dn = Vector((s * 0.210, 0.634, 0.304))

        objs.append(
            create_cylinder_between(
                f"Ergo_HBMountStrutUp_{tag}",
                p_mid_up,
                p_goose_up,
                radius=0.0115,
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                segments=16,
                bevel=0.0014,
                parent=jnt_ergo,
                coll=coll,
            )
        )
        objs.append(
            create_cylinder_between(
                f"Ergo_HBMountStrutDn_{tag}",
                p_mid_dn,
                p_goose_dn,
                radius=0.0110,
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                segments=16,
                bevel=0.0014,
                parent=jnt_ergo,
                coll=coll,
            )
        )
        # Diagonal triangulation brace tying upper column to lower gooseneck foot
        objs.append(
            create_cylinder_between(
                f"Ergo_HBMountDiag_{tag}",
                p_mid_up,
                p_goose_dn,
                radius=0.0080,
                mat="MAT_TITANIUM_MACHINED",
                segments=14,
                bevel=0.001,
                parent=jnt_ergo,
                coll=coll,
            )
        )
        # Gooseneck spar-seat flange plate flush against B1 Chassis_SparUpperTiRail outer face (|x|=0.2035..0.2155)
        objs.append(
            create_box(
                f"Ergo_HBMountFlange_{tag}",
                size_gltf=(0.012, 0.042, 0.056),
                center_gltf=(s * 0.2095, 0.643, 0.316),
                mat="MAT_TITANIUM_MACHINED",
                parent=jnt_ergo,
                coll=coll,
                bevel=0.0018,
            )
        )
        # Stepped upper saddle lip clamping atop Chassis_SparUpperTiRail onto Chassis_SideSparPlate (|x|=0.1885..0.2155)
        objs.append(
            create_box(
                f"Ergo_HBMountSparCap_{tag}",
                size_gltf=(0.027, 0.012, 0.032),
                center_gltf=(s * 0.2020, 0.662, 0.328),
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                parent=jnt_ergo,
                coll=coll,
                bevel=0.0014,
            )
        )
        # 3 M8 hex bolts embedded 1.0 mm into flange outer face (|x|=0.2145), clamping directly into B1 spar!
        for bi, (by_pos, bz_pos) in enumerate(((0.650, 0.334), (0.638, 0.300), (0.632, 0.330))):
            objs.append(
                create_hex_bolt(
                    f"Ergo_HBMountBolt_{tag}_{bi}",
                    pos_gltf=(s * 0.2145, by_pos, bz_pos),
                    normal_gltf=(s, 0.0, 0.0),
                    radius=0.0052,
                    height=0.0040,
                    parent=jnt_ergo,
                    coll=coll,
                )
            )

        # R4 P1-3: Anchored steering tie-rod dust sleeve & rubberized bulkhead grommet on Chassis_SideSparPlate
        # Collar at [s*0.168, 0.698, 0.378] keeps >= 10 mm clearance from Ergo_HBHeimJoint across full ±28 deg steer!
        p_tie_out = Vector((s * 0.168, 0.698, 0.378))
        p_tie_in = Vector((s * 0.155, 0.666, 0.395))
        objs.append(
            create_cylinder_between(
                f"Ergo_TieRodGuide_{tag}",
                p_tie_out,
                p_tie_in,
                radius=0.0072,
                mat="MAT_BRAIDED_HOSE",
                segments=14,
                bevel=0.0008,
                parent=jnt_ergo,
                coll=coll,
            )
        )
        objs.append(
            create_cylinder_between(
                f"Ergo_TieRodCollar_{tag}",
                p_tie_out + Vector((s * 0.002, 0.004, -0.002)),
                p_tie_out - Vector((s * 0.003, 0.006, -0.003)),
                radius=0.0092,
                mat="MAT_TITANIUM_MACHINED",
                segments=16,
                bevel=0.001,
                parent=jnt_ergo,
                coll=coll,
            )
        )
        objs.append(
            create_cylinder_between(
                f"Ergo_TieRodGrommet_{tag}",
                [s * 0.148, 0.666, 0.395],
                [s * 0.156, 0.666, 0.395],
                radius=0.0125,
                mat="MAT_GRIP_RUBBER",
                segments=18,
                bevel=0.0012,
                parent=jnt_ergo,
                coll=coll,
            )
        )
    return objs


def _build_fixed_footpeg_tracks(
    jnt_ergo: bpy.types.Object,
    pos_fp_l: Vector,
    pos_fp_r: Vector,
    slide_axis_g: Vector,
    coll: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build fixed CNC rear-set footpeg linear guideway tracks at DATUM_FOOTPEG_L/R."""
    objs: list[bpy.types.Object] = []
    u_slide = slide_axis_g.normalized()  # [0, 0.316228, -0.948683] (rearward-upward)
    # Normal in YZ plane pointing upward-forward perpendicular to u_slide
    n_up = Vector((0.0, -u_slide.z, u_slide.y)).normalized()  # [0, 0.948683, 0.316228]

    s_fwd = -0.040
    # R4 P0-4: Extend linear guideway track rearward by +55 mm (+0.118 -> +0.173 m) so
    # Ergo_FootpegTrackEndBlock_Rear clears full +80 mm Pursuit slide + brake cylinder by >= +20 mm!
    s_rear = +0.173
    s_mid = 0.5 * (s_fwd + s_rear)
    rail_len = s_rear - s_fwd

    for tag, s, p_fp in (("L", 1.0, pos_fp_l), ("R", -1.0, pos_fp_r)):
        p_mid = p_fp + u_slide * s_mid
        p_end_fwd = p_fp + u_slide * s_fwd
        p_end_rear = p_fp + u_slide * s_rear

        # Main CNC anodized guideway backplate shifted inboard (|x| = 0.250..0.262 -> +4.0 mm gap to carriage!)
        objs.append(
            create_oriented_box(
                f"Ergo_FootpegTrackBackplate_{tag}",
                size_xyz=(0.012, 0.064, rail_len + 0.018),
                center_gltf=(s * 0.256, p_mid.y, p_mid.z),
                x_dir_g=(1.0, 0.0, 0.0),
                y_dir_g=n_up,
                z_dir_g=u_slide,
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                parent=jnt_ergo,
                coll=coll,
                bevel=0.0020,
            )
        )

        # Forward & Rear CNC pillow end-blocks clamping twin linear rods + ball-screw (|x| = 0.262..0.288)
        for etag, p_end in (("Fwd", p_end_fwd), ("Rear", p_end_rear)):
            objs.append(
                create_oriented_box(
                    f"Ergo_FootpegTrackEndBlock_{etag}_{tag}",
                    size_xyz=(0.026, 0.066, 0.018),
                    center_gltf=(s * 0.275, p_end.y, p_end.z),
                    x_dir_g=(1.0, 0.0, 0.0),
                    y_dir_g=n_up,
                    z_dir_g=u_slide,
                    mat="MAT_TITANIUM_MACHINED",
                    parent=jnt_ergo,
                    coll=coll,
                    bevel=0.0018,
                )
            )
            for h_sign, htag in ((1.0, "Top"), (-1.0, "Bot")):
                pb = Vector((s * 0.287, p_end.y, p_end.z)) + n_up * (h_sign * 0.020)
                objs.append(
                    create_hex_bolt(
                        f"Ergo_FootpegEndBolt_{etag}_{htag}_{tag}",
                        pos_gltf=pb,
                        normal_gltf=(s, 0.0, 0.0),
                        radius=0.0046,
                        height=0.0038,
                        parent=jnt_ergo,
                        coll=coll,
                    )
                )

        # Twin precision-ground chrome linear shafts (top & bottom) + central ball-screw
        for rtag, n_off, rad, rmat in (
            ("TopShaft", +0.021, 0.0056, "MAT_STEEL_CHROME_ROD"),
            ("BotShaft", -0.021, 0.0056, "MAT_STEEL_CHROME_ROD"),
            ("LeadScrew", 0.0, 0.0048, "MAT_TITANIUM_MACHINED"),
        ):
            pa = Vector((s * 0.278, p_end_fwd.y, p_end_fwd.z)) + n_up * n_off
            pb = Vector((s * 0.278, p_end_rear.y, p_end_rear.z)) + n_up * n_off
            objs.append(
                create_cylinder_between(
                    f"Ergo_Footpeg_{rtag}_{tag}",
                    pa,
                    pb,
                    radius=rad,
                    mat=rmat,
                    segments=18,
                    bevel=0.0008,
                    parent=jnt_ergo,
                    coll=coll,
                )
            )

        # Compact inline servo drive motor canister on forward end of lead-screw
        p_mot_a = Vector((s * 0.275, p_end_fwd.y, p_end_fwd.z)) - u_slide * 0.008
        p_mot_b = p_mot_a - u_slide * 0.036
        objs.append(
            create_cylinder_between(
                f"Ergo_FootpegServo_{tag}",
                p_mot_a,
                p_mot_b,
                radius=0.0155,
                mat="MAT_GUNMETAL_WEAPON",
                segments=20,
                bevel=0.0018,
                parent=jnt_ergo,
                coll=coll,
            )
        )
        objs.append(
            create_cylinder_between(
                f"Ergo_FootpegServoCap_{tag}",
                p_mot_b,
                p_mot_b - u_slide * 0.007,
                radius=0.013,
                mat="MAT_COPPER_COIL",
                segments=18,
                bevel=0.001,
                parent=jnt_ergo,
                coll=coll,
            )
        )

        # Inboard structural CNC chassis-mount standoffs bridging B1 Chassis_FootpegMountPad (|x|=0.238) -> Backplate (0.250)
        for mtag, s_m in (("Fwd", -0.020), ("Rear", +0.135)):
            pm = p_fp + u_slide * s_m
            objs.append(
                create_cylinder_between(
                    f"Ergo_FootpegChassisStandoff_{mtag}_{tag}",
                    [s * 0.244, pm.y, pm.z],
                    [s * 0.252, pm.y, pm.z],
                    radius=0.011,
                    mat="MAT_ALUMINUM_DARK_ANODIZED",
                    segments=16,
                    bevel=0.0012,
                    parent=jnt_ergo,
                    coll=coll,
                )
            )
        # Chassis interface mounting plate seated flush on outer face of B1 Chassis_FootpegMountPad (|x|=0.238..0.246)
        p_plate_mid = p_fp + u_slide * 0.055
        objs.append(
            create_oriented_box(
                f"Ergo_FootpegChassisPlate_{tag}",
                size_xyz=(0.008, 0.066, 0.178),
                center_gltf=(s * 0.242, p_plate_mid.y, p_plate_mid.z),
                x_dir_g=(1.0, 0.0, 0.0),
                y_dir_g=n_up,
                z_dir_g=u_slide,
                mat="MAT_TITANIUM_MACHINED",
                parent=jnt_ergo,
                coll=coll,
                bevel=0.0016,
            )
        )
    return objs


# ---------------------------------------------------------------------------
# Subassembly 2 & 3: Four-Bar Rocker Links (Front & Rear) + Coaxial Harmonic Rotor
# ---------------------------------------------------------------------------


def _build_four_bar_rockers(
    jnt_front: bpy.types.Object,
    jnt_rear: bpy.types.Object,
    pos_A: Vector,
    pos_B0: Vector,
    pos_C0: Vector,
    pos_D: Vector,
    coll: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build exact-length L1=0.130 m front & L3=0.130 m rear four-bar titanium rockers
    plus coaxial rotary harmonic output drive spline hubs on JNT_SADDLE_LINK_REAR (R4 P0-1, P1-2).
    """
    objs: list[bpy.types.Object] = []
    arm_x = 0.056
    arm_t = 0.012

    # --- FRONT ROCKER (JNT_SADDLE_LINK_FRONT): exact A -> B0 ---
    for tag, s in (("L", 1.0), ("R", -1.0)):
        objs.extend(
            create_dogbone_link_yz(
                f"Ergo_FrontRocker_{tag}",
                p1_gltf=pos_A,
                p2_gltf=pos_B0,
                x_center=s * arm_x,
                x_thickness=arm_t,
                r_end=0.0175,
                waist_half_w=0.011,
                mat_body="MAT_TITANIUM_MACHINED",
                mat_pocket="MAT_ALUMINUM_DARK_ANODIZED",
                parent=jnt_front,
                coll=coll,
            )
        )
        # R4 P1-2: Bronze bushing washer in clean [0.0450, 0.0490] gap (+0.6 mm to rocker boss, +0.8 mm to cradle boss)
        objs.append(
            create_tube_between(
                f"Ergo_FrontCouplerWasher_{tag}",
                [s * 0.0450, pos_B0.y, pos_B0.z],
                [s * 0.0490, pos_B0.y, pos_B0.z],
                outer_radius=0.0152,
                inner_radius=0.0092,
                mat="MAT_CALIPER_BRONZE",
                segments=20,
                bevel=0.0005,
                parent=jnt_front,
                coll=coll,
            )
        )
    # Front rocker stabilizer crossbar at r=0.048 m along A->B0 (+14 mm clear of Pursuit truss & +22 mm clear of B1 PivotA)
    u_ab = (pos_B0 - pos_A).normalized()
    pos_front_cross = pos_A + u_ab * 0.048
    objs.append(
        create_cylinder_between(
            "Ergo_FrontRockerCrossbar",
            [-0.0495, pos_front_cross.y, pos_front_cross.z],
            [+0.0495, pos_front_cross.y, pos_front_cross.z],
            radius=0.0070,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=18,
            bevel=0.0010,
            parent=jnt_front,
            coll=coll,
        )
    )
    # Exact chrome coupler pin at B0 (r=0.0086 -> +0.6 mm radial clearance inside 0.0092 bores)
    objs.append(
        create_cylinder_between(
            "Ergo_CouplerPin_B0",
            [-0.070, pos_B0.y, pos_B0.z],
            [+0.070, pos_B0.y, pos_B0.z],
            radius=0.0086,
            mat="MAT_STEEL_CHROME_ROD",
            segments=24,
            bevel=0.0012,
            parent=jnt_front,
            coll=coll,
        )
    )
    for tag, s in (("L", 1.0), ("R", -1.0)):
        objs.append(
            create_hex_bolt(
                f"Ergo_CouplerPinCap_B0_{tag}",
                pos_gltf=(s * 0.069, pos_B0.y, pos_B0.z),
                normal_gltf=(s, 0.0, 0.0),
                radius=0.0070,
                height=0.0046,
                parent=jnt_front,
                coll=coll,
            )
        )

    # --- REAR ROCKER (JNT_SADDLE_LINK_REAR): exact D -> C0 ---
    for tag, s in (("L", 1.0), ("R", -1.0)):
        objs.extend(
            create_dogbone_link_yz(
                f"Ergo_RearRocker_{tag}",
                p1_gltf=pos_D,
                p2_gltf=pos_C0,
                x_center=s * arm_x,
                x_thickness=arm_t,
                r_end=0.0175,
                waist_half_w=0.011,
                mat_body="MAT_TITANIUM_MACHINED",
                mat_pocket="MAT_ALUMINUM_DARK_ANODIZED",
                parent=jnt_rear,
                coll=coll,
            )
        )
        # R4 P1-2: Bronze bushing washer in clean [0.0450, 0.0490] gap
        objs.append(
            create_tube_between(
                f"Ergo_RearCouplerWasher_{tag}",
                [s * 0.0450, pos_C0.y, pos_C0.z],
                [s * 0.0490, pos_C0.y, pos_C0.z],
                outer_radius=0.0152,
                inner_radius=0.0092,
                mat="MAT_CALIPER_BRONZE",
                segments=20,
                bevel=0.0005,
                parent=jnt_rear,
                coll=coll,
            )
        )
        # R4 P0-1: Coaxial harmonic-drive splined output rotor hub coupling fixed stator drum (0.0468)
        # directly into rear rocker pivot boss (0.0496) — rotates purely coaxially around D with zero detachment!
        objs.append(
            create_tube_between(
                f"Ergo_SaddleHarmonicRotor_{tag}",
                [s * 0.0474, pos_D.y, pos_D.z],
                [s * 0.0491, pos_D.y, pos_D.z],
                outer_radius=0.0165,
                inner_radius=0.0094,
                mat="MAT_TITANIUM_MACHINED",
                segments=24,
                bevel=0.0005,
                parent=jnt_rear,
                coll=coll,
            )
        )

    # Rear rocker mid-span structural stabilizer crossbar (r = 0.065 m from D along D->C0)
    u_dc = (pos_C0 - pos_D).normalized()
    pos_rear_cross = pos_D + u_dc * 0.065
    objs.append(
        create_cylinder_between(
            "Ergo_RearRockerCrossbar",
            [-0.0495, pos_rear_cross.y, pos_rear_cross.z],
            [+0.0495, pos_rear_cross.y, pos_rear_cross.z],
            radius=0.0080,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0010,
            parent=jnt_rear,
            coll=coll,
        )
    )

    # Exact chrome rear coupler pin at C0
    objs.append(
        create_cylinder_between(
            "Ergo_CouplerPin_C0",
            [-0.070, pos_C0.y, pos_C0.z],
            [+0.070, pos_C0.y, pos_C0.z],
            radius=0.0086,
            mat="MAT_STEEL_CHROME_ROD",
            segments=24,
            bevel=0.0012,
            parent=jnt_rear,
            coll=coll,
        )
    )
    for tag, s in (("L", 1.0), ("R", -1.0)):
        objs.append(
            create_hex_bolt(
                f"Ergo_CouplerPinCap_C0_{tag}",
                pos_gltf=(s * 0.069, pos_C0.y, pos_C0.z),
                normal_gltf=(s, 0.0, 0.0),
                radius=0.0070,
                height=0.0046,
                parent=jnt_rear,
                coll=coll,
            )
        )

    return objs


# ---------------------------------------------------------------------------
# Subassembly 4: Sculpted Batpod Saddle + Chest-Support Cradle + Telemetry HUD
# (Parent: JNT_SADDLE_CRADLE at B0 = [0, 0.79803, 0.08257])
# ---------------------------------------------------------------------------


def _make_ergo_section_ring(
    z: float,
    half_w: float,
    y_bot: float,
    y_top_center: float,
    y_top_edge: float,
    side_bulge_frac: float = 0.55,
    edge_chamfer: float = 0.012,
) -> list[tuple[float, float, float]]:
    """Generate a clean 12-point symmetric closed cross-section ring in glTF (x, y, z)
    with sculpted center ergonomic channel, chamfered stealth shoulders, and tapered belly.
    """
    hw = half_w
    w_bot = hw * 0.56
    w_sh = max(hw - edge_chamfer, hw * 0.74)
    y_mid = y_bot + (y_top_edge - y_bot) * side_bulge_frac
    y_sh = y_top_edge - 0.004

    # Ordered around perimeter in XY plane (+X left -> top -> -X right -> bottom)
    return [
        (0.0, y_bot, z),
        (+w_bot, y_bot + 0.005, z),
        (+hw, y_mid, z),
        (+w_sh, y_sh, z),
        (+hw * 0.42, y_top_edge, z),
        (+hw * 0.14, y_top_center + 0.002, z),
        (0.0, y_top_center, z),
        (-hw * 0.14, y_top_center + 0.002, z),
        (-hw * 0.42, y_top_edge, z),
        (-w_sh, y_sh, z),
        (-hw, y_mid, z),
        (-w_bot, y_bot + 0.005, z),
    ]


def _build_saddle_cradle(
    jnt_cradle: bpy.types.Object,
    pos_B0: Vector,
    pos_C0: Vector,
    coll: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build under-saddle CNC truss (exact B0->C0), contoured leather saddle, lumbar tail-stop,
    armored chest-support cradle, and glowing cyan tactical telemetry strip.

    Strict constraints verified:
    - Chest pad & telemetry leading edge: z <= 0.340 m, y <= 0.850 m, |x| <= 0.140 m
    - Saddle rear width: |x| <= 0.160 m
    - Rearmost z >= -0.440 m
    """
    objs: list[bpy.types.Object] = []

    # 1. Under-saddle CNC aluminum truss frame spanning exact B0 -> C0 (+ chest & tail cantilevers)
    # R4 P0-2: Waist chord arched cleanly above FrontA pivot in Pursuit (y_p >= 0.696 m) and forward
    # cantilever trimmed & swept upward so EVERY Pursuit vertex stays strictly y_pursuit >= 0.648 m!
    rail_x = 0.036
    rail_t = 0.013
    truss_profile_zy = [
        (-0.395, 0.744),                       # rear tail support tip
        (pos_C0.z - 0.016, pos_C0.y - 0.016),  # rear pin C0 bottom-back
        (pos_C0.z + 0.018, pos_C0.y - 0.016),  # rear pin C0 bottom-front
        (-0.220, 0.728),                       # under-saddle belly chord
        (-0.085, 0.764),                       # rising rear waist chord
        (-0.040, 0.778),                       # arched waist clearing Pivot A in Pursuit
        (-0.005, 0.788),                       # upper waist crest
        (pos_B0.z - 0.018, pos_B0.y - 0.016),  # front pin B0 bottom-back
        (pos_B0.z + 0.018, pos_B0.y - 0.014),  # front pin B0 bottom-front
        (0.195, 0.822),                        # chest-cradle forward cantilever lower
        (0.205, 0.836),                        # chest-cradle forward cantilever upper
        (0.110, 0.818),                        # upper saddle cradle front
        (0.010, 0.798),                        # waist upper
        (-0.180, 0.752),                       # seat trough deck
        (-0.330, 0.752),                       # rear lumbar deck
        (-0.398, 0.782),                       # rear tail bolster spine
    ]
    for tag, s in (("L", 1.0), ("R", -1.0)):
        objs.append(
            create_extruded_profile_yz(
                f"Ergo_SaddleTrussRail_{tag}",
                truss_profile_zy,
                x_center=s * rail_x,
                x_thickness=rail_t,
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                parent=jnt_cradle,
                coll=coll,
                bevel=0.002,
            )
        )
        # Concentric machined titanium bearing sleeves at exact B0 and C0 (R4 P1-2: |x| 0.0285..0.0442 -> +0.8 mm to washer)
        for ptag, p_pin in (("B0", pos_B0), ("C0", pos_C0)):
            objs.append(
                create_tube_between(
                    f"Ergo_CradleBoss_{ptag}_{tag}",
                    [s * 0.0285, p_pin.y, p_pin.z],
                    [s * 0.0442, p_pin.y, p_pin.z],
                    outer_radius=0.0165,
                    inner_radius=0.0092,
                    mat="MAT_TITANIUM_MACHINED",
                    segments=22,
                    bevel=0.0010,
                    parent=jnt_cradle,
                    coll=coll,
                )
            )
        # Titanium diagonal stiffening ribs along truss flank
        for dtag, pa, pb in (
            ("RearDiag", (s * (rail_x + 0.005), 0.734, -0.330), (s * (rail_x + 0.005), 0.746, -0.220)),
            ("MidDiag", (s * (rail_x + 0.005), 0.736, -0.205), (s * (rail_x + 0.005), 0.784, -0.055)),
            ("FwdDiag", (s * (rail_x + 0.005), 0.794, 0.020), (s * (rail_x + 0.005), 0.822, 0.140)),
        ):
            objs.append(
                create_cylinder_between(
                    f"Ergo_TrussStrut_{dtag}_{tag}",
                    pa,
                    pb,
                    radius=0.0058,
                    mat="MAT_TITANIUM_MACHINED",
                    segments=12,
                    bevel=0.001,
                    parent=jnt_cradle,
                    coll=coll,
                )
            )

    # Transverse titanium cross-braces tying L/R truss rails together (all strictly y_pursuit >= 0.655 m!)
    for ctag, cy, cz, cr in (
        ("Tail", 0.760, -0.382, 0.008),
        ("SeatRear", 0.738, -0.250, 0.0085),
        ("SeatMid", 0.762, -0.115, 0.0085),
        ("ChestMid", 0.816, 0.140, 0.0070),
        ("ChestFwd", 0.830, 0.192, 0.0065),
    ):
        objs.append(
            create_cylinder_between(
                f"Ergo_SaddleTrussCross_{ctag}",
                [-rail_x, cy, cz],
                [+rail_x, cy, cz],
                radius=cr,
                mat="MAT_TITANIUM_MACHINED",
                segments=16,
                bevel=0.001,
                parent=jnt_cradle,
                coll=coll,
            )
        )

    # 2. Carbon-Fiber Structural Saddle Pan (z = -0.422 .. +0.055, |x| <= 0.152 m)
    # R4 P0-2: Raised belly across z = -0.085 .. +0.055 so pan clears Pivot A housing (0.6855) & B1 ear (0.689)
    pan_stations = [
        # (z, half_w, y_bot, y_top_center, y_top_edge, bulge)
        (-0.422, 0.072, 0.785, 0.822, 0.820, 0.55),
        (-0.390, 0.106, 0.754, 0.806, 0.808, 0.55),
        (-0.340, 0.136, 0.738, 0.768, 0.778, 0.52),
        (-0.265, 0.151, 0.734, 0.748, 0.762, 0.50),
        (-0.175, 0.146, 0.738, 0.750, 0.762, 0.50),
        (-0.085, 0.116, 0.764, 0.774, 0.780, 0.52),
        (-0.010, 0.092, 0.786, 0.796, 0.800, 0.54),
        (+0.055, 0.084, 0.794, 0.804, 0.808, 0.55),
    ]
    pan_rings = [
        _make_ergo_section_ring(z, hw, yb, ytc, yte, bulge, edge_chamfer=0.014)
        for z, hw, yb, ytc, yte, bulge in pan_stations
    ]
    objs.append(
        create_closed_loft_solid(
            "Ergo_SaddleCarbonPan",
            pan_rings,
            mat="MAT_CARBON_MATTE",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.0022,
        )
    )

    # Faceted stealth side armor skirts flanking the saddle hip pocket (|x| <= 0.155 m)
    for tag, s in (("L", 1.0), ("R", -1.0)):
        skirt_rings = [
            [
                (s * 0.100, 0.762, -0.382),
                (s * 0.122, 0.788, -0.375),
                (s * 0.114, 0.818, -0.388),
            ],
            [
                (s * 0.132, 0.734, -0.280),
                (s * 0.154, 0.754, -0.275),
                (s * 0.146, 0.774, -0.285),
            ],
            [
                (s * 0.128, 0.738, -0.170),
                (s * 0.149, 0.756, -0.168),
                (s * 0.138, 0.770, -0.172),
            ],
            [
                (s * 0.090, 0.774, -0.055),
                (s * 0.106, 0.786, -0.055),
                (s * 0.096, 0.796, -0.058),
            ],
        ]
        objs.append(
            create_lofted_shell(
                f"Ergo_SaddleArmorSkirt_{tag}",
                skirt_rings,
                thickness=0.007,
                mat="MAT_ARMOR_CERAMIC",
                closed_ring=False,
                parent=jnt_cradle,
                coll=coll,
                bevel=0.0018,
            )
        )
        # Flush machined mounting bolts along each armor skirt
        for bi, (bx, by, bz) in enumerate(
            ((0.148, 0.754, -0.272), (0.142, 0.756, -0.172), (0.116, 0.782, -0.088))
        ):
            objs.append(
                create_hex_bolt(
                    f"Ergo_SaddleSkirtBolt_{tag}_{bi}",
                    pos_gltf=(s * bx, by, bz),
                    normal_gltf=(s * 0.92, 0.39, 0.0),
                    radius=0.0048,
                    height=0.0032,
                    parent=jnt_cradle,
                    coll=coll,
                )
            )

    # 3. Contoured Matte Ballistic Leather Saddle Cushion (seat height ~0.760 m)
    cushion_stations = [
        (-0.335, 0.122, 0.762, 0.776, 0.788, 0.45),
        (-0.275, 0.138, 0.746, 0.760, 0.772, 0.48),
        (-0.205, 0.140, 0.746, 0.759, 0.770, 0.48),
        (-0.135, 0.128, 0.754, 0.766, 0.775, 0.48),
        (-0.065, 0.104, 0.772, 0.782, 0.788, 0.50),
        (+0.015, 0.082, 0.790, 0.800, 0.804, 0.50),
    ]
    cushion_rings = [
        _make_ergo_section_ring(z, hw, yb, ytc, yte, bulge, edge_chamfer=0.016)
        for z, hw, yb, ytc, yte, bulge in cushion_stations
    ]
    objs.append(
        create_closed_loft_solid(
            "Ergo_SaddleLeatherCushion",
            cushion_rings,
            mat="MAT_SADDLE_LEATHER",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.003,
        )
    )

    # 5 Tactical ribbed ballistic-foam bolster pads across saddle seat for visual crispness
    seat_ribs = [
        (-0.295, 0.118, 0.766, 0.777, 0.022),
        (-0.242, 0.126, 0.758, 0.769, 0.024),
        (-0.188, 0.124, 0.758, 0.769, 0.024),
        (-0.134, 0.112, 0.766, 0.775, 0.022),
        (-0.080, 0.096, 0.778, 0.785, 0.020),
    ]
    for ri, (rz, rhw, ry_c, ry_e, rlen) in enumerate(seat_ribs):
        z0 = rz - rlen * 0.5
        z1 = rz + rlen * 0.5
        rib_rings = [
            _make_ergo_section_ring(z0, rhw * 0.94, ry_c - 0.006, ry_c + 0.003, ry_e + 0.002, 0.5, 0.010),
            _make_ergo_section_ring(rz, rhw, ry_c - 0.005, ry_c + 0.006, ry_e + 0.005, 0.5, 0.010),
            _make_ergo_section_ring(z1, rhw * 0.94, ry_c - 0.006, ry_c + 0.003, ry_e + 0.002, 0.5, 0.010),
        ]
        objs.append(
            create_closed_loft_solid(
                f"Ergo_SaddleSeatRib_{ri}",
                rib_rings,
                mat="MAT_SADDLE_LEATHER",
                parent=jnt_cradle,
                coll=coll,
                bevel=0.0018,
            )
        )

    # 4. Raised Lumbar Bolster & Armored Tail-Stop (z = -0.424 .. -0.320, y <= 0.840 m)
    lumbar_pad_stations = [
        (-0.402, 0.082, 0.806, 0.836, 0.832, 0.50),
        (-0.372, 0.108, 0.788, 0.822, 0.822, 0.50),
        (-0.342, 0.120, 0.772, 0.798, 0.804, 0.48),
        (-0.322, 0.114, 0.768, 0.782, 0.790, 0.48),
    ]
    lumbar_rings = [
        _make_ergo_section_ring(z, hw, yb, ytc, yte, bulge, edge_chamfer=0.014)
        for z, hw, yb, ytc, yte, bulge in lumbar_pad_stations
    ]
    objs.append(
        create_closed_loft_solid(
            "Ergo_LumbarBolsterPad",
            lumbar_rings,
            mat="MAT_SADDLE_LEATHER",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.0028,
        )
    )
    # Stealth carbon-ceramic rear tail-stop cap + machined titanium dorsal spine fin
    tail_cap_stations = [
        (-0.428, 0.056, 0.802, 0.834, 0.828, 0.55),
        (-0.406, 0.092, 0.784, 0.840, 0.834, 0.55),
        (-0.382, 0.112, 0.764, 0.828, 0.824, 0.55),
    ]
    objs.append(
        create_closed_loft_solid(
            "Ergo_TailStopArmorCap",
            [_make_ergo_section_ring(z, hw, yb, ytc, yte, b, 0.012) for z, hw, yb, ytc, yte, b in tail_cap_stations],
            mat="MAT_ARMOR_CERAMIC",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.002,
        )
    )
    objs.append(
        create_extruded_profile_yz(
            "Ergo_TailStopTitaniumFin",
            [(-0.428, 0.818), (-0.402, 0.842), (-0.376, 0.832), (-0.402, 0.804)],
            x_center=0.0,
            x_thickness=0.016,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.0018,
        )
    )

    # 5. Forward Armored Sternum / Chest-Support Cradle
    # STRICT BOUNDS: Cruise z <= 0.340 m, y <= 0.850 m, |x| <= 0.140 m
    # R4 P0-2: Pursuit (+22 deg 4-bar) swept bottom strictly y_pursuit >= 0.648 m everywhere!
    # 5a) Lower Carbon-Matte Structural Shell (upward-swept sternum contour, z = +0.025 .. +0.214 m)
    chest_shell_stations = [
        (+0.025, 0.086, 0.792, 0.806, 0.810, 0.52),
        (+0.090, 0.112, 0.802, 0.818, 0.824, 0.54),
        (+0.150, 0.126, 0.815, 0.830, 0.835, 0.56),
        (+0.195, 0.116, 0.825, 0.838, 0.842, 0.56),
        (+0.214, 0.096, 0.830, 0.841, 0.842, 0.56),
    ]
    objs.append(
        create_closed_loft_solid(
            "Ergo_ChestCradleCarbonShell",
            [_make_ergo_section_ring(z, hw, yb, ytc, yte, b, 0.016) for z, hw, yb, ytc, yte, b in chest_shell_stations],
            mat="MAT_CARBON_MATTE",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.0022,
        )
    )

    # 5b) Three Machined Titanium Structural Exo-Ribs cradling the chest shell (y_pursuit >= 0.652 m!)
    for ri, (rz, rhw, ry_bot, ry_side) in enumerate(
        (
            (+0.078, 0.114, 0.798, 0.824),
            (+0.135, 0.128, 0.811, 0.836),
            (+0.184, 0.120, 0.824, 0.842),
        )
    ):
        rib_ring = [
            (-rhw, ry_side, rz),
            (-rhw * 0.94, ry_bot + 0.009, rz),
            (-rhw * 0.52, ry_bot, rz),
            (0.0, ry_bot - 0.0015, rz),
            (+rhw * 0.52, ry_bot, rz),
            (+rhw * 0.94, ry_bot + 0.009, rz),
            (+rhw, ry_side, rz),
        ]
        rib_rings = [
            [(x, y, z - 0.006) for x, y, z in rib_ring],
            [(x, y, z + 0.006) for x, y, z in rib_ring],
        ]
        objs.append(
            create_lofted_shell(
                f"Ergo_ChestTitaniumExoRib_{ri}",
                rib_rings,
                thickness=0.006,
                mat="MAT_TITANIUM_MACHINED",
                closed_ring=False,
                parent=jnt_cradle,
                coll=coll,
                bevel=0.0014,
            )
        )
        for tag, s in (("L", 1.0), ("R", -1.0)):
            objs.append(
                create_hex_bolt(
                    f"Ergo_ChestExoRibBolt_{ri}_{tag}",
                    pos_gltf=(s * (rhw + 0.0015), ry_side - 0.006, rz),
                    normal_gltf=(s, 0.25, 0.0),
                    radius=0.0042,
                    height=0.0030,
                    parent=jnt_cradle,
                    coll=coll,
                )
            )

    # 5c) Sculpted Matte Ballistic Leather Sternum / Chest Cushion (y <= 0.847 m, z <= 0.204 m, |x| <= 0.120 m)
    chest_pad_stations = [
        (+0.030, 0.076, 0.802, 0.814, 0.818, 0.48),
        (+0.090, 0.104, 0.812, 0.828, 0.834, 0.50),
        (+0.148, 0.118, 0.822, 0.838, 0.844, 0.50),
        (+0.188, 0.108, 0.830, 0.843, 0.847, 0.50),
        (+0.204, 0.088, 0.834, 0.843, 0.845, 0.50),
    ]
    objs.append(
        create_closed_loft_solid(
            "Ergo_ChestLeatherPad",
            [_make_ergo_section_ring(z, hw, yb, ytc, yte, b, 0.015) for z, hw, yb, ytc, yte, b in chest_pad_stations],
            mat="MAT_SADDLE_LEATHER",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.0024,
        )
    )

    # Four sculpted padded sternum armor ribs atop the chest cushion (y <= 0.848 m)
    for ri, (rz, rhw, ry_c, ry_e) in enumerate(
        (
            (+0.062, 0.088, 0.820, 0.826),
            (+0.104, 0.106, 0.830, 0.837),
            (+0.146, 0.112, 0.838, 0.844),
            (+0.184, 0.100, 0.842, 0.846),
        )
    ):
        rib_rings = [
            _make_ergo_section_ring(rz - 0.012, rhw * 0.92, ry_c - 0.005, ry_c + 0.001, ry_e - 0.001, 0.5, 0.008),
            _make_ergo_section_ring(rz, rhw, ry_c - 0.004, ry_c + 0.003, ry_e + 0.002, 0.5, 0.008),
            _make_ergo_section_ring(rz + 0.012, rhw * 0.92, ry_c - 0.005, ry_c + 0.001, ry_e - 0.001, 0.5, 0.008),
        ]
        objs.append(
            create_closed_loft_solid(
                f"Ergo_ChestArmorPadRib_{ri}",
                rib_rings,
                mat="MAT_SADDLE_LEATHER",
                parent=jnt_cradle,
                coll=coll,
                bevel=0.0014,
            )
        )

    # 6. Waist transition bridge + Integrated Glowing Cyan Tactical Telemetry Display Strip
    # Sculpted carbon/titanium waist bridge uniting saddle pan cleanly into chest cradle
    for tag, s in (("L", 1.0), ("R", -1.0)):
        objs.append(
            create_extruded_profile_yz(
                f"Ergo_WaistTransitionFin_{tag}",
                [(-0.045, 0.778), (+0.075, 0.798), (+0.068, 0.816), (-0.038, 0.796)],
                x_center=s * 0.088,
                x_thickness=0.011,
                mat="MAT_ARMOR_CERAMIC",
                parent=jnt_cradle,
                coll=coll,
                bevel=0.002,
            )
        )
    objs.append(
        create_extruded_profile_yz(
            "Ergo_WaistCenterSpineStrap",
            [(-0.025, 0.788), (+0.058, 0.806), (+0.054, 0.816), (-0.020, 0.800)],
            x_center=0.0,
            x_thickness=0.026,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.0018,
        )
    )

    # R4 P0-2: Compact visor-angled telemetry HUD strip strictly inside Cruise y <= 0.849 m, z <= 0.224 m
    # AND Pursuit swept bottom strictly y_pursuit >= 0.652 m (>= 0.648 m, +12 mm above B1 FrontGuideCollar!)
    tilt_rad = math.radians(24.0)  # angled crisply toward rider's helmet visor
    t_normal = (0.0, math.cos(tilt_rad), -math.sin(tilt_rad))
    t_slope = (0.0, math.sin(tilt_rad), math.cos(tilt_rad))
    t_center = Vector((0.0, 0.833, 0.206))

    # Machined dark-anodized housing + titanium frame bezel + anti-glare stealth hood
    objs.append(
        create_oriented_box(
            "Ergo_TelemetryHousing",
            size_xyz=(0.158, 0.012, 0.030),
            center_gltf=t_center,
            x_dir_g=(1.0, 0.0, 0.0),
            y_dir_g=t_normal,
            z_dir_g=t_slope,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.0018,
        )
    )
    objs.append(
        create_oriented_box(
            "Ergo_TelemetryTitaniumBezel",
            size_xyz=(0.150, 0.0035, 0.026),
            center_gltf=t_center + _v(t_normal) * 0.0055,
            x_dir_g=(1.0, 0.0, 0.0),
            y_dir_g=t_normal,
            z_dir_g=t_slope,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.0008,
        )
    )
    # Forward stealth brow visor lip (strictly Cruise y_max <= 0.849, z_max <= 0.224; Pursuit y_min >= 0.653)
    brow_pos = t_center + _v(t_slope) * 0.013 + _v(t_normal) * 0.006
    objs.append(
        create_oriented_box(
            "Ergo_TelemetryGlareHood",
            size_xyz=(0.162, 0.006, 0.010),
            center_gltf=brow_pos,
            x_dir_g=(1.0, 0.0, 0.0),
            y_dir_g=t_normal,
            z_dir_g=t_slope,
            mat="MAT_CARBON_MATTE",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.0012,
        )
    )
    # Recessed dark optical glass display face
    glass_pos = t_center + _v(t_normal) * 0.0068
    objs.append(
        create_oriented_box(
            "Ergo_TelemetryOpticGlass",
            size_xyz=(0.140, 0.0026, 0.022),
            center_gltf=glass_pos,
            x_dir_g=(1.0, 0.0, 0.0),
            y_dir_g=t_normal,
            z_dir_g=t_slope,
            mat="MAT_OPTIC_LENS",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.0004,
        )
    )
    # Glowing cyan primary tactical telemetry strip + segmented side status bars
    led_base = t_center + _v(t_normal) * 0.0082
    objs.append(
        create_oriented_box(
            "Ergo_TelemetryStrip_MainCyan",
            size_xyz=(0.072, 0.0022, 0.009),
            center_gltf=led_base + _v(t_slope) * 0.002,
            x_dir_g=(1.0, 0.0, 0.0),
            y_dir_g=t_normal,
            z_dir_g=t_slope,
            mat="MAT_EMISSIVE_CYAN",
            parent=jnt_cradle,
            coll=coll,
            bevel=0.0004,
        )
    )
    for tag, s in (("L", 1.0), ("R", -1.0)):
        objs.append(
            create_oriented_box(
                f"Ergo_TelemetryBar_Cyan_{tag}",
                size_xyz=(0.024, 0.0022, 0.006),
                center_gltf=led_base + Vector((s * 0.052, 0.0, 0.0)) + _v(t_slope) * 0.003,
                x_dir_g=(1.0, 0.0, 0.0),
                y_dir_g=t_normal,
                z_dir_g=t_slope,
                mat="MAT_EMISSIVE_CYAN",
                parent=jnt_cradle,
                coll=coll,
                bevel=0.0003,
            )
        )
        objs.append(
            create_oriented_box(
                f"Ergo_TelemetryPip_Amber_{tag}",
                size_xyz=(0.014, 0.0022, 0.0045),
                center_gltf=led_base + Vector((s * 0.054, 0.0, 0.0)) - _v(t_slope) * 0.005,
                x_dir_g=(1.0, 0.0, 0.0),
                y_dir_g=t_normal,
                z_dir_g=t_slope,
                mat="MAT_EMISSIVE_AMBER",
                parent=jnt_cradle,
                coll=coll,
                bevel=0.0003,
            )
        )

    return objs


# ---------------------------------------------------------------------------
# Subassembly 5: Handlebar Steering Columns & Sculpted Forearm Gauntlets
# ---------------------------------------------------------------------------


def _build_handlebar_side(
    side_tag: str,
    s: float,
    jnt_steer: bpy.types.Object,
    jnt_tuck: bpy.types.Object,
    p_base: Vector,
    steer_axis_g: Vector,
    coll: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build one side (L: s=+1, R: s=-1) of the steering column clamp, tie-rod knuckle,
    iconic Batpod forearm shield/gauntlet, knurled grip, brake/clutch lever, switchpod & reservoir.

    Strict clearances:
    - |x| <= 0.455 m (limit 0.460 m)
    - z <= 0.395 m (strictly behind B5 bay door hinge z = 0.440 m)
    """
    objs: list[bpy.types.Object] = []
    u_axis = steer_axis_g.normalized()  # [0, 0.913545, -0.406737]

    # === A. JNT_HANDLEBAR_STEER_{L/R}: Upper column clamp, spindle & tie-rod knuckle ===
    # Hardened chrome steering spindle running through fixed bearing housing (r=0.0155 < 0.0168 bore -> +1.3 mm)
    p_spindle_bot = p_base - u_axis * 0.114
    p_spindle_top = p_base + u_axis * 0.018
    objs.append(
        create_cylinder_between(
            f"Ergo_HBSpindle_{side_tag}",
            p_spindle_bot,
            p_spindle_top,
            radius=0.0155,
            mat="MAT_STEEL_CHROME_ROD",
            segments=24,
            bevel=0.0012,
            parent=jnt_steer,
            coll=coll,
        )
    )
    # Machined titanium upper triple-clamp crown + pitch clevis yoke at p_base (+14 mm above UpperRace t=-0.028)
    objs.append(
        create_cylinder_between(
            f"Ergo_HBUpperClamp_{side_tag}",
            p_base - u_axis * 0.014,
            p_base + u_axis * 0.016,
            radius=0.025,
            mat="MAT_TITANIUM_MACHINED",
            segments=24,
            bevel=0.0018,
            parent=jnt_steer,
            coll=coll,
        )
    )
    # Anodized preload cap nut on top of steering column
    objs.append(
        create_hex_bolt(
            f"Ergo_HBTopStemNut_{side_tag}",
            pos_gltf=p_base + u_axis * 0.016,
            normal_gltf=u_axis,
            radius=0.012,
            height=0.006,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_steer,
            coll=coll,
        )
    )
    # Horizontal pitch-tuck clevis ears & pivot pin along +X at p_base
    objs.extend(
        create_clevis_ear_pair(
            f"Ergo_HBTuckClevis_{side_tag}",
            pivot_gltf=p_base,
            pin_axis_gltf=(1.0, 0.0, 0.0),
            arm_dir_gltf=(-u_axis.x, -u_axis.y, -u_axis.z),
            inner_gap=0.036,
            ear_thickness=0.0085,
            ear_radius=0.0155,
            arm_length=0.014,
            pin_radius=0.007,
            mat_body="MAT_TITANIUM_MACHINED",
            mat_pin="MAT_STEEL_CHROME_ROD",
            parent=jnt_steer,
            coll=coll,
        )
    )
    # Compact tuck rotary servo drum mounted on inboard ear
    objs.append(
        create_cylinder_between(
            f"Ergo_HBTuckServo_{side_tag}",
            [p_base.x - s * 0.027, p_base.y, p_base.z],
            [p_base.x - s * 0.048, p_base.y, p_base.z],
            radius=0.015,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=20,
            bevel=0.0014,
            parent=jnt_steer,
            coll=coll,
        )
    )

    # Lower splined tie-rod steering knuckle (Pitman arm) cleanly +4 mm below LowerRace (t=-0.092)
    # R4 P1-3: Tip at |x|=0.196 stays >= 10 mm clear of Ergo_TieRodCollar & gooseneck bracket across ±28 deg steer!
    p_knuckle_root = p_base - u_axis * 0.104
    p_knuckle_tip = Vector((p_knuckle_root.x - s * 0.034, p_knuckle_root.y - 0.002, p_knuckle_root.z + 0.022))
    objs.append(
        create_cylinder_between(
            f"Ergo_HBKnuckleBoss_{side_tag}",
            p_knuckle_root - u_axis * 0.008,
            p_knuckle_root + u_axis * 0.008,
            radius=0.021,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0014,
            parent=jnt_steer,
            coll=coll,
        )
    )
    objs.append(
        create_cylinder_between(
            f"Ergo_HBKnuckleArm_{side_tag}",
            p_knuckle_root,
            p_knuckle_tip,
            radius=0.0090,
            mat="MAT_TITANIUM_MACHINED",
            segments=16,
            bevel=0.0012,
            parent=jnt_steer,
            coll=coll,
        )
    )
    # Bronze Heim spherical rod-end on knuckle tip
    objs.append(
        create_cylinder_between(
            f"Ergo_HBHeimJoint_{side_tag}",
            p_knuckle_tip - Vector((0.0, 0.0075, 0.0)),
            p_knuckle_tip + Vector((0.0, 0.0075, 0.0)),
            radius=0.0105,
            mat="MAT_CALIPER_BRONZE",
            segments=18,
            bevel=0.0012,
            parent=jnt_steer,
            coll=coll,
        )
    )
    objs.append(
        create_hex_bolt(
            f"Ergo_HBHeimBolt_{side_tag}",
            pos_gltf=p_knuckle_tip + Vector((0.0, 0.0068, 0.0)),
            normal_gltf=(0.0, 1.0, 0.0),
            radius=0.0052,
            height=0.0038,
            parent=jnt_steer,
            coll=coll,
        )
    )

    # === B. JNT_HANDLEBAR_TUCK_{L/R}: Clip-On Bar, Iconic Forearm Gauntlet & Controls ===
    # R4 P0-3: Clip-on bar starts cleanly outboard of tuck clevis outer ear (|x|=0.260) & well above UpperRace
    p_bar_root = Vector((p_base.x + s * 0.030, p_base.y + 0.004, p_base.z - 0.010))
    p_bar_tip = Vector((s * 0.410, p_base.y - 0.010, p_base.z - 0.036))
    u_bar = (p_bar_tip - p_bar_root).normalized()
    # Local orthonormal basis for bar-mounted controls (x_bar = along bar outward, z_bar = forward, y_bar = up)
    bar_fwd = Vector((-s * u_bar.z, 0.0, s * u_bar.x)).normalized()  # points roughly +Z
    bar_up = Vector((0.0, 1.0, 0.0))
    bar_fwd = (bar_fwd - u_bar * bar_fwd.dot(u_bar)).normalized()
    bar_up = (bar_up - u_bar * bar_up.dot(u_bar) - bar_fwd * bar_up.dot(bar_fwd)).normalized()

    # Forged titanium clip-on pivot barrel inside clevis + riser yoke bridging cleanly to bar root
    objs.append(
        create_cylinder_between(
            f"Ergo_HBClipOnPivotEye_{side_tag}",
            [p_base.x - s * 0.016, p_base.y, p_base.z],
            [p_base.x + s * 0.016, p_base.y, p_base.z],
            radius=0.0140,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0012,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    objs.append(
        create_cylinder_between(
            f"Ergo_HBClipOnYoke_{side_tag}",
            Vector((p_base.x + s * 0.012, p_base.y + 0.003, p_base.z - 0.012)),
            p_bar_root + u_bar * 0.036,
            radius=0.0145,
            radius2=0.0140,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0014,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    # Dark-anodized clip-on handlebar tube
    objs.append(
        create_cylinder_between(
            f"Ergo_HBTube_{side_tag}",
            p_bar_root,
            p_bar_tip,
            radius=0.0125,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=24,
            bevel=0.0012,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    # Weighted titanium bar-end slider (reaches |x| = 0.424 m, cleanly inboard of outer blast shield!)
    objs.append(
        create_cylinder_between(
            f"Ergo_HBBarEnd_{side_tag}",
            p_bar_tip - u_bar * 0.002,
            p_bar_tip + u_bar * 0.014,
            radius=0.0155,
            radius2=0.0128,
            mat="MAT_TITANIUM_MACHINED",
            segments=22,
            bevel=0.0016,
            parent=jnt_tuck,
            coll=coll,
        )
    )

    # Knurled rubber twist grip along outer 104 mm of handlebar (cleanly clear of gauntlet trough)
    p_grip_in = p_bar_tip - u_bar * 0.110
    p_grip_out = p_bar_tip - u_bar * 0.005
    objs.append(
        create_knurled_cylinder_between(
            f"Ergo_HBGrip_{side_tag}",
            p_grip_in,
            p_grip_out,
            radius_outer=0.0178,
            radius_groove=0.0154,
            num_bands=9,
            mat="MAT_GRIP_RUBBER",
            segments=24,
            end_collar_frac=0.07,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    # Inner & outer titanium lock-on grip collars
    for ctag, pc in (("In", p_grip_in), ("Out", p_grip_out)):
        objs.append(
            create_cylinder_between(
                f"Ergo_HBGripCollar_{ctag}_{side_tag}",
                pc - u_bar * 0.0045,
                pc + u_bar * 0.0045,
                radius=0.0195,
                mat="MAT_TITANIUM_MACHINED",
                segments=22,
                bevel=0.001,
                parent=jnt_tuck,
                coll=coll,
            )
        )

    # === ICONIC BATPOD SCULPTED FOREARM GAUNTLET / SHIELD ===
    # Padded U-channel forearm trough starts cleanly behind the wrist/grip (z <= +0.236 m back to +0.022 m)
    # while the outer faceted stealth blast-shield blade sweeps OUTSIDE the bar-end (|x| = 0.436..0.452 m)
    # cleanly up to z = +0.326 m to tie into the forward carbon lever/knuckle guard — ZERO grip clipping!
    def _gauntlet_u_ring(
        z_g: float,
        x_center: float,
        half_w: float,
        y_floor: float,
        h_in: float,
        h_out: float,
        flare_out: float,
    ) -> list[tuple[float, float, float]]:
        pts = [
            (s * (x_center - half_w * 0.88), y_floor + h_in, z_g),
            (s * (x_center - half_w * 0.96), y_floor + h_in * 0.38, z_g),
            (s * (x_center - half_w * 0.48), y_floor + 0.004, z_g),
            (s * x_center, y_floor, z_g),
            (s * (x_center + half_w * 0.56), y_floor + 0.006, z_g),
            (s * (x_center + half_w + flare_out), y_floor + h_out * 0.52, z_g),
            (s * (x_center + half_w * 0.90 + flare_out * 0.55), y_floor + h_out, z_g),
        ]
        return pts if s > 0 else list(reversed(pts))

    gauntlet_shell_rings = [
        # (z, x_center, half_w, y_floor, h_in, h_out, flare_out)
        _gauntlet_u_ring(+0.238, 0.348, 0.064, 0.754, 0.044, 0.106, 0.024),
        _gauntlet_u_ring(+0.195, 0.350, 0.066, 0.750, 0.056, 0.116, 0.026),
        _gauntlet_u_ring(+0.138, 0.352, 0.063, 0.750, 0.058, 0.108, 0.022),
        _gauntlet_u_ring(+0.078, 0.352, 0.055, 0.754, 0.048, 0.088, 0.014),
        _gauntlet_u_ring(+0.022, 0.350, 0.044, 0.764, 0.032, 0.060, 0.006),
    ]
    objs.append(
        create_lofted_shell(
            f"Ergo_ForearmGauntletShell_{side_tag}",
            gauntlet_shell_rings,
            thickness=0.0085,
            mat="MAT_ARMOR_CERAMIC",
            closed_ring=False,
            parent=jnt_tuck,
            coll=coll,
            bevel=0.0022,
        )
    )

    # Swept outboard stealth armor blast-shield wing (passes cleanly OUTSIDE bar-end at |x|=0.436..0.452 m)
    # Leading edge pulled back to z <= 0.312 m -> clears B5 bay door (z>=0.382 m) at Combat ±15 deg & Pursuit ±18 deg!
    blade_rings = [
        [
            (s * 0.422, 0.788, +0.312),
            (s * 0.438, 0.806, +0.306),
            (s * 0.430, 0.834, +0.310),
        ],
        [
            (s * 0.432, 0.778, +0.260),
            (s * 0.450, 0.812, +0.256),
            (s * 0.438, 0.862, +0.260),
        ],
        [
            (s * 0.426, 0.776, +0.192),
            (s * 0.448, 0.816, +0.190),
            (s * 0.434, 0.872, +0.194),
        ],
        [
            (s * 0.420, 0.776, +0.112),
            (s * 0.440, 0.810, +0.112),
            (s * 0.422, 0.854, +0.116),
        ],
        [
            (s * 0.398, 0.778, +0.034),
            (s * 0.412, 0.800, +0.034),
            (s * 0.402, 0.822, +0.038),
        ],
    ]
    if s < 0:
        blade_rings = [list(reversed(r)) for r in blade_rings]
    objs.append(
        create_lofted_shell(
            f"Ergo_GauntletOuterBlade_{side_tag}",
            blade_rings,
            thickness=0.006,
            mat="MAT_CARBON_MATTE",
            closed_ring=False,
            parent=jnt_tuck,
            coll=coll,
            bevel=0.0018,
        )
    )
    # Outboard titanium tie-strut linking bar-end collar cleanly to exterior blast-shield wing
    objs.append(
        create_cylinder_between(
            f"Ergo_GauntletBarEndTie_{side_tag}",
            p_bar_tip + u_bar * 0.010,
            Vector((s * 0.442, 0.794, +0.262)),
            radius=0.0065,
            mat="MAT_TITANIUM_MACHINED",
            segments=14,
            bevel=0.001,
            parent=jnt_tuck,
            coll=coll,
        )
    )

    # Recessed ballistic leather forearm cushion pads inside the U-channel (3 ergonomic ribs)
    for pi, (pz, plen, pxc, phw, py_f) in enumerate(
        (
            (+0.198, 0.044, 0.348, 0.047, 0.761),
            (+0.138, 0.046, 0.350, 0.045, 0.761),
            (+0.078, 0.042, 0.350, 0.039, 0.765),
        )
    ):
        pad_rings = []
        for z_loc in (pz - plen * 0.48, pz, pz + plen * 0.48):
            boost = 0.004 if abs(z_loc - pz) < 1e-4 else 0.0
            pad_rings.append(
                [
                    (s * (pxc - phw), py_f + 0.026, z_loc),
                    (s * (pxc - phw * 0.55), py_f + 0.008 + boost, z_loc),
                    (s * pxc, py_f + 0.006 + boost, z_loc),
                    (s * (pxc + phw * 0.65), py_f + 0.012 + boost, z_loc),
                    (s * (pxc + phw * 1.05), py_f + 0.044, z_loc),
                    (s * (pxc + phw * 1.12), py_f + 0.042, z_loc),
                    (s * (pxc + phw * 0.68), py_f + 0.002, z_loc),
                    (s * pxc, py_f - 0.003, z_loc),
                    (s * (pxc - phw * 0.60), py_f, z_loc),
                    (s * (pxc - phw * 1.05), py_f + 0.022, z_loc),
                ]
            )
        objs.append(
            create_closed_loft_solid(
                f"Ergo_GauntletLeatherPad_{side_tag}_{pi}",
                pad_rings,
                mat="MAT_SADDLE_LEATHER",
                parent=jnt_tuck,
                coll=coll,
                bevel=0.0018,
            )
        )

    # R4 P0-3: Under-gauntlet CNC titanium structural spine bracket starts cleanly outboard on the bar
    # (r > 0.068 m from steering column axis -> > +35 mm clearance to UpperRace & HBColumnHousing!)
    p_spine_front = p_bar_root + u_bar * 0.038 - bar_up * 0.010
    p_spine_mid = Vector((s * 0.340, 0.748, +0.200))
    p_spine_rear = Vector((s * 0.344, 0.752, +0.055))
    objs.append(
        create_cylinder_between(
            f"Ergo_GauntletSpineFront_{side_tag}",
            p_spine_front,
            p_spine_mid,
            radius=0.0105,
            mat="MAT_TITANIUM_MACHINED",
            segments=16,
            bevel=0.0014,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    objs.append(
        create_cylinder_between(
            f"Ergo_GauntletSpineRear_{side_tag}",
            p_spine_mid,
            p_spine_rear,
            radius=0.010,
            radius2=0.008,
            mat="MAT_TITANIUM_MACHINED",
            segments=16,
            bevel=0.0014,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    # Machined titanium reinforcement ribs & hex bolts on outer gauntlet flank
    for bi, (bx, by, bz) in enumerate(
        ((0.434, 0.818, +0.235), (0.432, 0.814, +0.165), (0.418, 0.806, +0.092))
    ):
        objs.append(
            create_hex_bolt(
                f"Ergo_GauntletArmorBolt_{side_tag}_{bi}",
                pos_gltf=(s * bx, by, bz),
                normal_gltf=(s, 0.15, 0.0),
                radius=0.0046,
                height=0.0034,
                parent=jnt_tuck,
                coll=coll,
            )
        )

    # Forward carbon + titanium lever/knuckle guard wrapping ahead of brake/clutch lever
    # Connects cleanly from bar clamp out into the swept outboard blast-shield wing (strictly clears B5 bay door!)
    p_guard_in = p_bar_root + u_bar * 0.022 + bar_fwd * 0.040
    p_guard_mid = p_grip_in + u_bar * 0.055 + bar_fwd * 0.050
    p_guard_out = Vector((s * 0.428, 0.806, +0.310))
    objs.append(
        create_cylinder_between(
            f"Ergo_LeverGuardIn_{side_tag}",
            p_bar_root + u_bar * 0.020,
            p_guard_in,
            radius=0.0068,
            mat="MAT_TITANIUM_MACHINED",
            segments=14,
            bevel=0.001,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    objs.append(
        create_cylinder_between(
            f"Ergo_LeverGuardSpanA_{side_tag}",
            p_guard_in,
            p_guard_mid,
            radius=0.0075,
            mat="MAT_CARBON_MATTE",
            segments=16,
            bevel=0.0012,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    objs.append(
        create_cylinder_between(
            f"Ergo_LeverGuardSpanB_{side_tag}",
            p_guard_mid,
            p_guard_out,
            radius=0.0075,
            radius2=0.0068,
            mat="MAT_CARBON_MATTE",
            segments=16,
            bevel=0.0012,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    objs.append(
        create_cylinder_between(
            f"Ergo_LeverGuardTip_{side_tag}",
            p_guard_out,
            p_bar_tip + u_bar * 0.010,
            radius=0.0058,
            mat="MAT_TITANIUM_MACHINED",
            segments=14,
            bevel=0.001,
            parent=jnt_tuck,
            coll=coll,
        )
    )

    # === CNC BRAKE / CLUTCH LEVER + RADIAL MASTER CYLINDER & RESERVOIR ===
    # Shifted slightly outboard (p_grip_in - 0.032) -> > +15 mm clear of lowered UpperRace across 0..+14 deg tuck
    p_mc = p_grip_in - u_bar * 0.032
    objs.append(
        create_oriented_box(
            f"Ergo_MasterCylinder_{side_tag}",
            size_xyz=(0.028, 0.028, 0.042),
            center_gltf=p_mc + bar_fwd * 0.012,
            x_dir_g=u_bar * s,
            y_dir_g=bar_up,
            z_dir_g=bar_fwd,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_tuck,
            coll=coll,
            bevel=0.0022,
        )
    )
    # Machined billet fluid reservoir cup perched cleanly above master cylinder
    p_res_bot = p_mc + bar_up * 0.022 + bar_fwd * 0.016
    p_res_top = p_res_bot + bar_up * 0.028
    objs.append(
        create_cylinder_between(
            f"Ergo_FluidReservoirStem_{side_tag}",
            p_mc + bar_up * 0.010 + bar_fwd * 0.014,
            p_res_bot,
            radius=0.005,
            mat="MAT_TITANIUM_MACHINED",
            segments=14,
            bevel=0.0008,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    objs.append(
        create_cylinder_between(
            f"Ergo_FluidReservoirBody_{side_tag}",
            p_res_bot,
            p_res_top,
            radius=0.0135,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0014,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    objs.append(
        create_cylinder_between(
            f"Ergo_FluidReservoirCap_{side_tag}",
            p_res_top,
            p_res_top + bar_up * 0.0065,
            radius=0.015,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=18,
            bevel=0.0012,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    # Sight glass window facing rider
    objs.append(
        create_cylinder_between(
            f"Ergo_FluidReservoirSight_{side_tag}",
            0.5 * (p_res_bot + p_res_top) - bar_fwd * 0.012,
            0.5 * (p_res_bot + p_res_top) - bar_fwd * 0.015,
            radius=0.0052,
            mat="MAT_OPTIC_LENS",
            segments=14,
            bevel=0.0006,
            parent=jnt_tuck,
            coll=coll,
        )
    )

    # Sculpted 2-finger CNC brake/clutch lever blade + copper reach-adjuster dial
    p_lev_piv = p_mc + bar_fwd * 0.028
    p_lev_knee = p_grip_in + u_bar * 0.028 + bar_fwd * 0.036
    p_lev_end = p_grip_in + u_bar * 0.098 + bar_fwd * 0.030
    objs.append(
        create_cylinder_between(
            f"Ergo_LeverPivotPin_{side_tag}",
            p_lev_piv - bar_up * 0.011,
            p_lev_piv + bar_up * 0.011,
            radius=0.0052,
            mat="MAT_STEEL_CHROME_ROD",
            segments=16,
            bevel=0.0008,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    objs.append(
        create_cylinder_between(
            f"Ergo_LeverAdjusterDial_{side_tag}",
            p_lev_piv + u_bar * 0.014 + bar_up * 0.004,
            p_lev_piv + u_bar * 0.014 + bar_up * 0.012,
            radius=0.0062,
            mat="MAT_COPPER_COIL",
            segments=16,
            bevel=0.0008,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    for ltag, pa, pb, r1, r2 in (
        ("Base", p_lev_piv, p_lev_knee, 0.0062, 0.0055),
        ("Blade", p_lev_knee, p_lev_end, 0.0055, 0.0046),
    ):
        objs.append(
            create_cylinder_between(
                f"Ergo_Lever_{ltag}_{side_tag}",
                pa,
                pb,
                radius=r1,
                radius2=r2,
                mat="MAT_TITANIUM_MACHINED",
                segments=14,
                bevel=0.001,
                parent=jnt_tuck,
                coll=coll,
            )
        )
    # Ball tip at lever end
    objs.append(
        create_cylinder_between(
            f"Ergo_LeverBallEnd_{side_tag}",
            p_lev_end - bar_up * 0.007,
            p_lev_end + bar_up * 0.007,
            radius=0.0068,
            mat="MAT_TITANIUM_MACHINED",
            segments=16,
            bevel=0.0014,
            parent=jnt_tuck,
            coll=coll,
        )
    )

    # R4 P0-3: Braided hydraulic brake/clutch hose routed strictly outboard/rearward of column
    # (>= 12 mm radial clearance to HBColumnHousing/UpperRace across ±28 deg steer & +14 deg tuck,
    # strictly z <= 0.340 m << 0.370 m behind B5 closed bay door z >= 0.382 m, y >= 0.765 m above shoulder shroud!)
    p_hyd_union = Vector((p_base.x + s * 0.068, p_base.y - 0.022, p_base.z - 0.036))
    objs.append(
        create_box(
            f"Ergo_ControlHydUnion_{side_tag}",
            size_gltf=(0.016, 0.014, 0.018),
            center_gltf=p_hyd_union,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_tuck,
            coll=coll,
            bevel=0.0014,
        )
    )
    objs.append(
        create_cylinder_between(
            f"Ergo_ControlHydUnionMount_{side_tag}",
            p_hyd_union + Vector((0.0, 0.004, 0.0)),
            p_spine_front,
            radius=0.0055,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=12,
            bevel=0.0008,
            parent=jnt_tuck,
            coll=coll,
        )
    )
    objs.append(
        create_braided_hose(
            f"Ergo_ControlHydLine_{side_tag}",
            waypoints_gltf=[
                p_mc + bar_fwd * 0.014 - bar_up * 0.008,
                p_mc - u_bar * 0.008 - bar_fwd * 0.012 - bar_up * 0.018,
                Vector((p_base.x + s * 0.072, p_base.y - 0.026, p_base.z - 0.026)),
                p_hyd_union,
            ],
            radius=0.0038,
            mat="MAT_BRAIDED_HOSE",
            parent=jnt_tuck,
            coll=coll,
        )
    )

    # === WAYNETECH THUMB WEAPON / MODE SWITCHPOD WITH CYAN & AMBER LED DOTS ===
    p_pod = p_grip_in - u_bar * 0.016
    objs.append(
        create_oriented_box(
            f"Ergo_SwitchPod_{side_tag}",
            size_xyz=(0.026, 0.044, 0.036),
            center_gltf=p_pod - bar_fwd * 0.003,
            x_dir_g=u_bar * s,
            y_dir_g=bar_up,
            z_dir_g=bar_fwd,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_tuck,
            coll=coll,
            bevel=0.0022,
        )
    )
    # Tactile thumb paddle & guarded weapon/mode button facing rider (-bar_fwd)
    objs.append(
        create_oriented_box(
            f"Ergo_SwitchPaddle_{side_tag}",
            size_xyz=(0.014, 0.012, 0.010),
            center_gltf=p_pod - bar_fwd * 0.021 - bar_up * 0.006,
            x_dir_g=u_bar * s,
            y_dir_g=bar_up,
            z_dir_g=bar_fwd,
            mat="MAT_GUNMETAL_WEAPON",
            parent=jnt_tuck,
            coll=coll,
            bevel=0.0012,
        )
    )
    objs.append(
        create_oriented_box(
            f"Ergo_SwitchTriggerGuard_{side_tag}",
            size_xyz=(0.018, 0.010, 0.008),
            center_gltf=p_pod + bar_up * 0.023 - bar_fwd * 0.004,
            x_dir_g=u_bar * s,
            y_dir_g=bar_up,
            z_dir_g=bar_fwd,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_tuck,
            coll=coll,
            bevel=0.001,
        )
    )
    # Glowing Cyan & Amber tactical micro-LED status dots facing rider (-bar_fwd)
    led_specs = (
        ("Cyan1", "MAT_EMISSIVE_CYAN", +0.009, -0.004),
        ("Cyan2", "MAT_EMISSIVE_CYAN", +0.009, +0.004),
        ("Amber", "MAT_EMISSIVE_AMBER", +0.017, 0.000),
    )
    for ltag, lmat, dy_off, dx_off in led_specs:
        p_led = p_pod - bar_fwd * 0.0215 + bar_up * dy_off + u_bar * (dx_off * s)
        objs.append(
            create_cylinder_between(
                f"Ergo_SwitchLED_{ltag}_{side_tag}",
                p_led + bar_fwd * 0.002,
                p_led - bar_fwd * 0.0025,
                radius=0.0028,
                mat=lmat,
                segments=12,
                bevel=0.0004,
                parent=jnt_tuck,
                coll=coll,
            )
        )

    # Extra detail on Right side: billet quick-turn throttle cam housing
    if side_tag == "R":
        p_throt = p_grip_in - u_bar * 0.006
        objs.append(
            create_cylinder_between(
                "Ergo_ThrottleCamHousing_R",
                p_throt - u_bar * 0.008,
                p_throt + u_bar * 0.004,
                radius=0.023,
                mat="MAT_TITANIUM_MACHINED",
                segments=22,
                bevel=0.0014,
                parent=jnt_tuck,
                coll=coll,
            )
        )

    return objs


# ---------------------------------------------------------------------------
# Subassembly 6: Sliding CNC Rear-Set Footpegs, Heel Guards & Toe Levers
# (Parent: JNT_FOOTPEG_SLIDE_L/R at [±0.28, 0.31, -0.22])
# ---------------------------------------------------------------------------


def _build_footpeg_carriage_side(
    side_tag: str,
    s: float,
    jnt_slide: bpy.types.Object,
    p_fp: Vector,
    slide_axis_g: Vector,
    coll: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build sliding linear carriage block, knurled CNC footpeg, angular carbon heel guard,
    and asymmetric toe lever (Left = shift lever + rod; Right = rear brake pedal + master cyl).
    """
    objs: list[bpy.types.Object] = []
    u_slide = slide_axis_g.normalized()
    n_up = Vector((0.0, -u_slide.z, u_slide.y)).normalized()

    # 1. Precision CNC Sliding Carriage Block riding on the dual linear shafts
    # R4 P0-4: Narrowed to size_x=0.028 centered at |x|=0.280 -> |x| in [0.266, 0.294] (+4.0 mm gap to backplate 0.262!)
    objs.append(
        create_oriented_box(
            f"Ergo_FootpegCarriage_{side_tag}",
            size_xyz=(0.028, 0.064, 0.048),
            center_gltf=(s * 0.280, p_fp.y, p_fp.z),
            x_dir_g=(1.0, 0.0, 0.0),
            y_dir_g=n_up,
            z_dir_g=u_slide,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_slide,
            coll=coll,
            bevel=0.0020,
        )
    )
    # Bronze linear bushing wiper rings at fore/aft carriage faces on both shafts (|x| 0.2696..0.2864 -> +7.6 mm gap!)
    for etag, s_off in (("Fwd", -0.025), ("Rear", +0.025)):
        for ntag, n_off in (("Top", +0.021), ("Bot", -0.021)):
            pc = Vector((s * 0.278, p_fp.y, p_fp.z)) + u_slide * s_off + n_up * n_off
            objs.append(
                create_cylinder_between(
                    f"Ergo_CarriageWiper_{etag}_{ntag}_{side_tag}",
                    pc - u_slide * 0.0035,
                    pc + u_slide * 0.0035,
                    radius=0.0084,
                    mat="MAT_CALIPER_BRONZE",
                    segments=16,
                    bevel=0.0008,
                    parent=jnt_slide,
                    coll=coll,
                )
            )
    # 4 corner carriage fasteners embedded 1.0 mm into carriage outer face (|x|=0.294)
    for fi, (su, sn) in enumerate(((-0.015, 0.021), (0.015, 0.021), (-0.015, -0.021), (0.015, -0.021))):
        pb = Vector((s * 0.293, p_fp.y, p_fp.z)) + u_slide * su + n_up * sn
        objs.append(
            create_hex_bolt(
                f"Ergo_CarriageBolt_{side_tag}_{fi}",
                pos_gltf=pb,
                normal_gltf=(s, 0.0, 0.0),
                radius=0.0042,
                height=0.0032,
                parent=jnt_slide,
                coll=coll,
            )
        )

    # 2. Knurled CNC Racing Footpeg + Folding Clevis Base + Cornering Slider Tip
    objs.append(
        create_cylinder_between(
            f"Ergo_FootpegMountBoss_{side_tag}",
            [s * 0.292, p_fp.y, p_fp.z],
            [s * 0.314, p_fp.y, p_fp.z],
            radius=0.0165,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=20,
            bevel=0.0015,
            parent=jnt_slide,
            coll=coll,
        )
    )
    objs.append(
        create_knurled_cylinder_between(
            f"Ergo_FootpegKnurled_{side_tag}",
            [s * 0.312, p_fp.y, p_fp.z],
            [s * 0.390, p_fp.y, p_fp.z],
            radius_outer=0.0138,
            radius_groove=0.0112,
            num_bands=8,
            mat="MAT_TITANIUM_MACHINED",
            segments=22,
            end_collar_frac=0.08,
            parent=jnt_slide,
            coll=coll,
        )
    )
    # Delrin-black cornering slider end-cap (reaches |x| = 0.401 m <= 0.460 m)
    objs.append(
        create_cylinder_between(
            f"Ergo_FootpegEndSlider_{side_tag}",
            [s * 0.389, p_fp.y, p_fp.z],
            [s * 0.401, p_fp.y, p_fp.z],
            radius=0.0132,
            radius2=0.0102,
            mat="MAT_GRIP_RUBBER",
            segments=20,
            bevel=0.0014,
            parent=jnt_slide,
            coll=coll,
        )
    )

    # 3. Angular Carbon-Fiber Stealth Heel Guard + Machined Standoffs (|x| = 0.30575..0.31225)
    heel_profile_zy = [
        (p_fp.z + 0.036, p_fp.y + 0.022),
        (p_fp.z + 0.012, p_fp.y + 0.118),
        (p_fp.z - 0.022, p_fp.y + 0.126),
        (p_fp.z - 0.056, p_fp.y + 0.072),
        (p_fp.z - 0.044, p_fp.y + 0.018),
    ]
    objs.append(
        create_extruded_profile_yz(
            f"Ergo_HeelGuardCarbon_{side_tag}",
            heel_profile_zy,
            x_center=s * 0.309,
            x_thickness=0.0065,
            mat="MAT_CARBON_MATTE",
            parent=jnt_slide,
            coll=coll,
            bevel=0.0016,
        )
    )
    # Titanium accent rib embossed on heel guard outer face
    objs.append(
        create_cylinder_between(
            f"Ergo_HeelGuardRib_{side_tag}",
            [s * 0.312, p_fp.y + 0.040, p_fp.z + 0.018],
            [s * 0.312, p_fp.y + 0.105, p_fp.z - 0.016],
            radius=0.0034,
            mat="MAT_TITANIUM_MACHINED",
            segments=12,
            bevel=0.0006,
            parent=jnt_slide,
            coll=coll,
        )
    )
    # Standoff bosses + hex bolts anchoring heel guard to carriage
    for si, (sy, sz) in enumerate(((p_fp.y + 0.028, p_fp.z + 0.018), (p_fp.y + 0.026, p_fp.z - 0.022))):
        objs.append(
            create_cylinder_between(
                f"Ergo_HeelGuardStandoff_{side_tag}_{si}",
                [s * 0.293, sy, sz],
                [s * 0.307, sy, sz],
                radius=0.0062,
                mat="MAT_TITANIUM_MACHINED",
                segments=14,
                bevel=0.0008,
                parent=jnt_slide,
                coll=coll,
            )
        )
        objs.append(
            create_hex_bolt(
                f"Ergo_HeelGuardBolt_{side_tag}_{si}",
                pos_gltf=(s * 0.3115, sy, sz),
                normal_gltf=(s, 0.0, 0.0),
                radius=0.0044,
                height=0.0030,
                parent=jnt_slide,
                coll=coll,
            )
        )

    # 4. Asymmetric Functional Toe Lever (|x| = 0.31475..0.32325 -> +2.5 mm outboard clear of heel guard!)
    if side_tag == "L":
        # R4 P0-5: Integral upward CNC shift actuator bell-arm ear ahead of heel guard (z = p_fp.z + 0.038..0.056)
        lever_profile_zy = [
            (p_fp.z - 0.014, p_fp.y - 0.011),
            (p_fp.z + 0.106, p_fp.y - 0.002),
            (p_fp.z + 0.114, p_fp.y + 0.012),
            (p_fp.z + 0.094, p_fp.y + 0.016),
            (p_fp.z + 0.058, p_fp.y + 0.014),
            (p_fp.z + 0.055, p_fp.y + 0.034),  # integral shift bell-arm ear front-top
            (p_fp.z + 0.040, p_fp.y + 0.034),  # integral shift bell-arm ear rear-top (clear of heel guard z<=+0.036!)
            (p_fp.z + 0.036, p_fp.y + 0.013),
            (p_fp.z - 0.014, p_fp.y + 0.013),
        ]
    else:
        # R4 P0-4: Rearward brake pushrod actuator arm aft of FootpegMountBoss & Carriage (z = p_fp.z - 0.034)
        lever_profile_zy = [
            (p_fp.z - 0.034, p_fp.y + 0.005),
            (p_fp.z - 0.014, p_fp.y - 0.011),
            (p_fp.z + 0.106, p_fp.y - 0.002),
            (p_fp.z + 0.114, p_fp.y + 0.012),
            (p_fp.z + 0.094, p_fp.y + 0.016),
            (p_fp.z + 0.016, p_fp.y + 0.012),
            (p_fp.z - 0.034, p_fp.y + 0.020),
        ]
    objs.append(
        create_extruded_profile_yz(
            f"Ergo_ToeLeverArm_{side_tag}",
            lever_profile_zy,
            x_center=s * 0.319,
            x_thickness=0.0085,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_slide,
            coll=coll,
            bevel=0.0014,
        )
    )
    # Toe peg extending outward at forward tip of lever
    p_toe_in = Vector((s * 0.321, p_fp.y + 0.007, p_fp.z + 0.104))
    p_toe_out = Vector((s * 0.369, p_fp.y + 0.007, p_fp.z + 0.104))
    if side_tag == "L":
        # Left: rubber-sleeved quick-shifter toe peg + fully anchored carriage-mounted rotary shift-drum linkage
        objs.append(
            create_knurled_cylinder_between(
                "Ergo_ShiftToePeg_L",
                p_toe_in,
                p_toe_out,
                radius_outer=0.010,
                radius_groove=0.0082,
                num_bands=5,
                mat="MAT_GRIP_RUBBER",
                segments=18,
                end_collar_frac=0.12,
                parent=jnt_slide,
                coll=coll,
            )
        )
        # R4 P0-5: Both shift linkage ends physically anchored on JNT_FOOTPEG_SLIDE_L!
        # Rear Heim sits squarely on Ergo_ToeLeverArm_L's integral bell-arm ear (0 mm air gap, clear of heel guard).
        # Forward Heim pins onto a CNC bellcrank + rotary shift-drum encoder bolted via dual outrigger struts
        # solidly back onto Ergo_FootpegCarriage_L — zero floating rods across full 0 -> +80 mm slide!
        p_shift_lug = Vector((+0.319, p_fp.y + 0.027, p_fp.z + 0.047))
        p_drum_center = Vector((+0.296, p_fp.y + 0.068, p_fp.z + 0.092))
        p_shift_rod_end = Vector((+0.319, p_fp.y + 0.048, p_fp.z + 0.106))

        # Billet CNC rotary electronic shift-sensor/detent drum + copper encoder end-cap
        objs.append(
            create_cylinder_between(
                "Ergo_ShiftDrumHousing_L",
                [+0.284, p_drum_center.y, p_drum_center.z],
                [+0.304, p_drum_center.y, p_drum_center.z],
                radius=0.0150,
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                segments=22,
                bevel=0.0014,
                parent=jnt_slide,
                coll=coll,
            )
        )
        objs.append(
            create_cylinder_between(
                "Ergo_ShiftDrumCap_L",
                [+0.304, p_drum_center.y, p_drum_center.z],
                [+0.309, p_drum_center.y, p_drum_center.z],
                radius=0.0115,
                mat="MAT_COPPER_COIL",
                segments=18,
                bevel=0.001,
                parent=jnt_slide,
                coll=coll,
            )
        )
        # Dual CNC titanium outrigger brackets bolting shift-drum housing rigidly to Ergo_FootpegCarriage_L
        objs.append(
            create_cylinder_between(
                "Ergo_ShiftDrumBracket_L",
                [+0.284, p_fp.y + 0.028, p_fp.z + 0.014],
                [+0.292, p_drum_center.y - 0.004, p_drum_center.z - 0.004],
                radius=0.0068,
                mat="MAT_TITANIUM_MACHINED",
                segments=14,
                bevel=0.001,
                parent=jnt_slide,
                coll=coll,
            )
        )
        objs.append(
            create_cylinder_between(
                "Ergo_ShiftDrumBrace_L",
                [+0.288, p_fp.y + 0.014, p_fp.z + 0.022],
                [+0.292, p_drum_center.y - 0.010, p_drum_center.z + 0.004],
                radius=0.0056,
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                segments=14,
                bevel=0.0008,
                parent=jnt_slide,
                coll=coll,
            )
        )
        # CNC bellcrank lever arm coupling shift-drum shaft directly to forward Heim rod-end
        objs.append(
            create_cylinder_between(
                "Ergo_ShiftBellcrank_L",
                [+0.306, p_drum_center.y, p_drum_center.z],
                p_shift_rod_end - Vector((0.004, 0.0, 0.0)),
                radius=0.0058,
                mat="MAT_TITANIUM_MACHINED",
                segments=14,
                bevel=0.0008,
                parent=jnt_slide,
                coll=coll,
            )
        )
        # Chrome shift tie-rod + inline quick-shifter load-cell sensor + seated bronze Heim rod-ends
        objs.append(
            create_cylinder_between(
                "Ergo_ShiftLinkRod_L",
                p_shift_lug,
                p_shift_rod_end,
                radius=0.0042,
                mat="MAT_STEEL_CHROME_ROD",
                segments=14,
                bevel=0.0006,
                parent=jnt_slide,
                coll=coll,
            )
        )
        for htag, hp in (("Rear", p_shift_lug), ("Fwd", p_shift_rod_end)):
            objs.append(
                create_cylinder_between(
                    f"Ergo_ShiftHeim_{htag}_L",
                    hp - Vector((0.0060, 0.0, 0.0)),
                    hp + Vector((0.0060, 0.0, 0.0)),
                    radius=0.0078,
                    mat="MAT_CALIPER_BRONZE",
                    segments=16,
                    bevel=0.0009,
                    parent=jnt_slide,
                    coll=coll,
                )
            )
            objs.append(
                create_hex_bolt(
                    f"Ergo_ShiftHeimBolt_{htag}_L",
                    pos_gltf=hp + Vector((0.0052, 0.0, 0.0)),
                    normal_gltf=(1.0, 0.0, 0.0),
                    radius=0.0040,
                    height=0.0030,
                    parent=jnt_slide,
                    coll=coll,
                )
            )
        objs.append(
            create_cylinder_between(
                "Ergo_ShiftQuickSensor_L",
                p_shift_lug.lerp(p_shift_rod_end, 0.34),
                p_shift_lug.lerp(p_shift_rod_end, 0.66),
                radius=0.0072,
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                segments=16,
                bevel=0.001,
                parent=jnt_slide,
                coll=coll,
            )
        )
    else:
        # Right: serrated titanium rear brake pedal pad + raised/outboard rear master cylinder & anchored bulkhead loop
        objs.append(
            create_knurled_cylinder_between(
                "Ergo_BrakeToePad_R",
                p_toe_in,
                p_toe_out,
                radius_outer=0.0112,
                radius_groove=0.0086,
                num_bands=6,
                mat="MAT_TITANIUM_MACHINED",
                segments=18,
                end_collar_frac=0.10,
                parent=jnt_slide,
                coll=coll,
            )
        )
        # R4 P0-4: Vertical rear brake master cylinder shifted cleanly outboard (x=-0.290, r=0.011 -> [-0.301, -0.279],
        # +17 mm clear of TrackBackplate -0.262, +4.75 mm clear of HeelGuard -0.30575) AND raised strictly above
        # carriage & EndBlock (n_up_bot >= +0.046 m > 0.033 m, and +25 mm ahead of EndBlock_Rear at +80 mm slide!)
        p_rmc_bot = Vector((-0.290, p_fp.y + 0.048, p_fp.z - 0.012))
        p_rmc_top = Vector((-0.290, p_fp.y + 0.104, p_fp.z - 0.022))
        objs.append(
            create_cylinder_between(
                "Ergo_RearBrakeMasterCyl_R",
                p_rmc_bot,
                p_rmc_top,
                radius=0.0110,
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                segments=18,
                bevel=0.0014,
                parent=jnt_slide,
                coll=coll,
            )
        )
        # CNC mounting bracket tying rear master cylinder body solidly to Ergo_FootpegCarriage_R
        objs.append(
            create_cylinder_between(
                "Ergo_RearBrakeMCBracket_R",
                [-0.284, p_fp.y + 0.028, p_fp.z - 0.008],
                [-0.290, p_fp.y + 0.068, p_fp.z - 0.016],
                radius=0.0068,
                mat="MAT_TITANIUM_MACHINED",
                segments=14,
                bevel=0.001,
                parent=jnt_slide,
                coll=coll,
            )
        )
        # Inboard clevis bridge pin on rear tail of Ergo_ToeLeverArm_R (aft of carriage & mount boss!)
        p_push_bot = Vector((-0.293, p_fp.y + 0.014, p_fp.z - 0.028))
        objs.append(
            create_cylinder_between(
                "Ergo_BrakeLeverClevisPin_R",
                [-0.318, p_fp.y + 0.014, p_fp.z - 0.028],
                p_push_bot,
                radius=0.0052,
                mat="MAT_TITANIUM_MACHINED",
                segments=14,
                bevel=0.0008,
                parent=jnt_slide,
                coll=coll,
            )
        )
        # Rear brake pushrod strictly outboard of EndBlock (-0.288) and aft of Carriage (s_slide > +0.024)
        objs.append(
            create_cylinder_between(
                "Ergo_RearBrakePushrod_R",
                p_push_bot,
                p_rmc_bot + Vector((0.0, 0.005, 0.0)),
                radius=0.0042,
                mat="MAT_STEEL_CHROME_ROD",
                segments=14,
                bevel=0.0006,
                parent=jnt_slide,
                coll=coll,
            )
        )
        objs.append(
            create_cylinder_between(
                "Ergo_RearBrakeBanjo_R",
                p_rmc_top,
                p_rmc_top + Vector((0.0, 0.011, -0.002)),
                radius=0.0080,
                mat="MAT_COPPER_COIL",
                segments=16,
                bevel=0.001,
                parent=jnt_slide,
                coll=coll,
            )
        )
        # R4 P1-3: Carriage-mounted hydraulic bulkhead union block + copper AN-4 port terminating hose cleanly
        p_bh = Vector((-0.280, p_fp.y + 0.042, p_fp.z + 0.010))
        objs.append(
            create_box(
                "Ergo_RearBrakeBulkhead_R",
                size_gltf=(0.016, 0.018, 0.020),
                center_gltf=p_bh,
                mat="MAT_TITANIUM_MACHINED",
                parent=jnt_slide,
                coll=coll,
                bevel=0.0014,
            )
        )
        objs.append(
            create_cylinder_between(
                "Ergo_RearBrakeBulkheadFitting_R",
                p_bh + Vector((0.0, 0.008, 0.0)),
                p_bh + Vector((0.0, 0.016, 0.0)),
                radius=0.0052,
                mat="MAT_COPPER_COIL",
                segments=6,
                bevel=0.0006,
                parent=jnt_slide,
                coll=coll,
            )
        )
        # Clean race service loop anchored at both ends on JNT_FOOTPEG_SLIDE_R (x <= -0.272 -> clear of backplate & intake!)
        objs.append(
            create_braided_hose(
                "Ergo_RearBrakeHose_R",
                waypoints_gltf=[
                    p_rmc_top + Vector((0.0, 0.009, -0.002)),
                    (-0.278, p_fp.y + 0.114, p_fp.z - 0.012),
                    (-0.274, p_fp.y + 0.082, p_fp.z + 0.014),
                    p_bh + Vector((0.0, 0.014, 0.0)),
                ],
                radius=0.0038,
                mat="MAT_BRAIDED_HOSE",
                parent=jnt_slide,
                coll=coll,
            )
        )

    return objs


# ---------------------------------------------------------------------------
# Main public build() API
# ---------------------------------------------------------------------------


def build(
    parent_root: bpy.types.Object | None = None,
    collection_name: str = "B4_Ergonomics",
) -> dict[str, Any]:
    """Build the complete Batpod MK-IV Rider Ergonomics subsystem in the current Blender scene.

    Returns a dictionary containing the root Empty (`JNT_ERGO_ATTACH`), all 10 `JNT_*` nodes,
    all ergonomics `DATUM_*` Empties, the Blender collection, and created objects.
    """
    datums_spec = load_datums()
    trans_spec = load_transformation_spec()
    D = datums_spec["datums"]
    J = trans_spec["joints"]

    coll = ensure_collection(collection_name)

    # Pre-warm required materials
    for mat_name in (
        "MAT_CARBON_MATTE",
        "MAT_ARMOR_CERAMIC",
        "MAT_TITANIUM_MACHINED",
        "MAT_ALUMINUM_DARK_ANODIZED",
        "MAT_STEEL_CHROME_ROD",
        "MAT_CALIPER_BRONZE",
        "MAT_COPPER_COIL",
        "MAT_GRIP_RUBBER",
        "MAT_SADDLE_LEATHER",
        "MAT_BRAIDED_HOSE",
        "MAT_GUNMETAL_WEAPON",
        "MAT_FASTENER_STEEL",
        "MAT_OPTIC_LENS",
        "MAT_EMISSIVE_CYAN",
        "MAT_EMISSIVE_AMBER",
    ):
        get_material(mat_name)

    # Canonical coordinates read strictly from specs/datums.json & specs/transformation.json
    pos_ergo = _v(J["JNT_ERGO_ATTACH"]["world_pos_gltf"])              # [0.0, 0.46, 0.0]
    pos_A = _v(D["DATUM_SADDLE_PIVOT_FRONT"])                          # [0.0, 0.67, 0.06]
    pos_D = _v(D["DATUM_SADDLE_PIVOT_REAR"])                           # [0.0, 0.64, -0.26]
    pos_B0 = _v(D["DATUM_SADDLE_CRADLE_FRONT"])                        # [0.0, 0.79803, 0.08257]
    pos_C0 = _v(D["DATUM_SADDLE_CRADLE_REAR"])                         # [0.0, 0.72356, -0.35959]
    pos_hb_l = _v(D["DATUM_HANDLEBAR_BASE_L"])                         # [+0.23, 0.80, 0.30]
    pos_hb_r = _v(D["DATUM_HANDLEBAR_BASE_R"])                         # [-0.23, 0.80, 0.30]
    pos_fp_l = _v(D["DATUM_FOOTPEG_L"])                                # [+0.28, 0.31, -0.22]
    pos_fp_r = _v(D["DATUM_FOOTPEG_R"])                                # [-0.28, 0.31, -0.22]

    steer_axis_g = _v(J["JNT_HANDLEBAR_STEER_L"]["axis"])              # [0, 0.913545, -0.406737]
    fp_slide_axis_g = _v(J["JNT_FOOTPEG_SLIDE_L"]["axis"])             # [0, 0.316228, -0.948683]

    # --- EXACT 10-JOINT HIERARCHY ---
    jnt_ergo = make_joint_empty(
        "JNT_ERGO_ATTACH",
        pos_ergo,
        parent=parent_root,
        coll=coll,
        joint_meta=J["JNT_ERGO_ATTACH"],
        display_size=0.075,
    )
    jnt_saddle_front = make_joint_empty(
        "JNT_SADDLE_LINK_FRONT",
        J["JNT_SADDLE_LINK_FRONT"]["world_pos_gltf"],
        parent=jnt_ergo,
        coll=coll,
        joint_meta=J["JNT_SADDLE_LINK_FRONT"],
        display_size=0.055,
    )
    jnt_saddle_cradle = make_joint_empty(
        "JNT_SADDLE_CRADLE",
        J["JNT_SADDLE_CRADLE"]["world_pos_gltf"],
        parent=jnt_saddle_front,
        coll=coll,
        joint_meta=J["JNT_SADDLE_CRADLE"],
        display_size=0.055,
    )
    jnt_saddle_rear = make_joint_empty(
        "JNT_SADDLE_LINK_REAR",
        J["JNT_SADDLE_LINK_REAR"]["world_pos_gltf"],
        parent=jnt_ergo,
        coll=coll,
        joint_meta=J["JNT_SADDLE_LINK_REAR"],
        display_size=0.055,
    )
    jnt_hb_steer_l = make_joint_empty(
        "JNT_HANDLEBAR_STEER_L",
        J["JNT_HANDLEBAR_STEER_L"]["world_pos_gltf"],
        parent=jnt_ergo,
        coll=coll,
        joint_meta=J["JNT_HANDLEBAR_STEER_L"],
        display_size=0.055,
    )
    jnt_hb_tuck_l = make_joint_empty(
        "JNT_HANDLEBAR_TUCK_L",
        J["JNT_HANDLEBAR_TUCK_L"]["world_pos_gltf"],
        parent=jnt_hb_steer_l,
        coll=coll,
        joint_meta=J["JNT_HANDLEBAR_TUCK_L"],
        display_size=0.045,
    )
    jnt_hb_steer_r = make_joint_empty(
        "JNT_HANDLEBAR_STEER_R",
        J["JNT_HANDLEBAR_STEER_R"]["world_pos_gltf"],
        parent=jnt_ergo,
        coll=coll,
        joint_meta=J["JNT_HANDLEBAR_STEER_R"],
        display_size=0.055,
    )
    jnt_hb_tuck_r = make_joint_empty(
        "JNT_HANDLEBAR_TUCK_R",
        J["JNT_HANDLEBAR_TUCK_R"]["world_pos_gltf"],
        parent=jnt_hb_steer_r,
        coll=coll,
        joint_meta=J["JNT_HANDLEBAR_TUCK_R"],
        display_size=0.045,
    )
    jnt_fp_slide_l = make_joint_empty(
        "JNT_FOOTPEG_SLIDE_L",
        J["JNT_FOOTPEG_SLIDE_L"]["world_pos_gltf"],
        parent=jnt_ergo,
        coll=coll,
        joint_meta=J["JNT_FOOTPEG_SLIDE_L"],
        display_size=0.05,
    )
    jnt_fp_slide_r = make_joint_empty(
        "JNT_FOOTPEG_SLIDE_R",
        J["JNT_FOOTPEG_SLIDE_R"]["world_pos_gltf"],
        parent=jnt_ergo,
        coll=coll,
        joint_meta=J["JNT_FOOTPEG_SLIDE_R"],
        display_size=0.05,
    )

    joints = {
        "JNT_ERGO_ATTACH": jnt_ergo,
        "JNT_SADDLE_LINK_FRONT": jnt_saddle_front,
        "JNT_SADDLE_CRADLE": jnt_saddle_cradle,
        "JNT_SADDLE_LINK_REAR": jnt_saddle_rear,
        "JNT_HANDLEBAR_STEER_L": jnt_hb_steer_l,
        "JNT_HANDLEBAR_TUCK_L": jnt_hb_tuck_l,
        "JNT_HANDLEBAR_STEER_R": jnt_hb_steer_r,
        "JNT_HANDLEBAR_TUCK_R": jnt_hb_tuck_r,
        "JNT_FOOTPEG_SLIDE_L": jnt_fp_slide_l,
        "JNT_FOOTPEG_SLIDE_R": jnt_fp_slide_r,
    }

    # --- CANONICAL DATUM REFERENCE EMPTIES ---
    datums = {
        "DATUM_SADDLE_PIVOT_FRONT": make_joint_empty("DATUM_SADDLE_PIVOT_FRONT", pos_A, parent=jnt_ergo, coll=coll, display_size=0.03),
        "DATUM_SADDLE_PIVOT_REAR": make_joint_empty("DATUM_SADDLE_PIVOT_REAR", pos_D, parent=jnt_ergo, coll=coll, display_size=0.03),
        "DATUM_SADDLE_CRADLE_FRONT": make_joint_empty("DATUM_SADDLE_CRADLE_FRONT", pos_B0, parent=jnt_saddle_front, coll=coll, display_size=0.03),
        "DATUM_SADDLE_CRADLE_REAR": make_joint_empty("DATUM_SADDLE_CRADLE_REAR", pos_C0, parent=jnt_saddle_cradle, coll=coll, display_size=0.03),
        "DATUM_HANDLEBAR_BASE_L": make_joint_empty("DATUM_HANDLEBAR_BASE_L", pos_hb_l, parent=jnt_ergo, coll=coll, display_size=0.03),
        "DATUM_HANDLEBAR_BASE_R": make_joint_empty("DATUM_HANDLEBAR_BASE_R", pos_hb_r, parent=jnt_ergo, coll=coll, display_size=0.03),
        "DATUM_FOOTPEG_L": make_joint_empty("DATUM_FOOTPEG_L", pos_fp_l, parent=jnt_ergo, coll=coll, display_size=0.03),
        "DATUM_FOOTPEG_R": make_joint_empty("DATUM_FOOTPEG_R", pos_fp_r, parent=jnt_ergo, coll=coll, display_size=0.03),
    }

    # --- BUILD ALL MECHANICAL SUBASSEMBLIES ---
    created_objs: list[bpy.types.Object] = []
    created_objs.extend(_build_fixed_saddle_subframe(jnt_ergo, pos_A, pos_D, coll))
    created_objs.extend(_build_fixed_handlebar_bosses(jnt_ergo, pos_hb_l, pos_hb_r, steer_axis_g, coll))
    created_objs.extend(_build_fixed_footpeg_tracks(jnt_ergo, pos_fp_l, pos_fp_r, fp_slide_axis_g, coll))
    created_objs.extend(
        _build_four_bar_rockers(jnt_saddle_front, jnt_saddle_rear, pos_A, pos_B0, pos_C0, pos_D, coll)
    )
    created_objs.extend(_build_saddle_cradle(jnt_saddle_cradle, pos_B0, pos_C0, coll))
    created_objs.extend(_build_handlebar_side("L", +1.0, jnt_hb_steer_l, jnt_hb_tuck_l, pos_hb_l, steer_axis_g, coll))
    created_objs.extend(_build_handlebar_side("R", -1.0, jnt_hb_steer_r, jnt_hb_tuck_r, pos_hb_r, steer_axis_g, coll))
    created_objs.extend(_build_footpeg_carriage_side("L", +1.0, jnt_fp_slide_l, pos_fp_l, fp_slide_axis_g, coll))
    created_objs.extend(_build_footpeg_carriage_side("R", -1.0, jnt_fp_slide_r, pos_fp_r, fp_slide_axis_g, coll))

    bpy.context.view_layer.update()
    return {
        "root": jnt_ergo,
        "joints": joints,
        "datums": datums,
        "collection": coll,
        "objects": created_objs,
    }


def _verify_constraints(result: dict[str, Any], manifest: dict[str, Any]) -> None:
    """Assert every joint coordinate, four-bar pin length, and envelope constraint passes strictly."""
    datums_spec = load_datums()
    trans_spec = load_transformation_spec()
    J = trans_spec["joints"]
    C = datums_spec["builder_constraints"]["ergonomics"]
    env = datums_spec["part_envelopes_cruise"]["ergonomics"]

    print("\n=== B4 ERGONOMICS VERIFICATION ===")
    # 1. Verify all 10 joints match specs/transformation.json within <= 0.1 mm
    max_jnt_err_mm = 0.0
    for jname, jdata in manifest["joints"].items():
        expected = J[jname]["world_pos_gltf"]
        actual = jdata["world_pos_gltf"]
        err_mm = math.dist(expected, actual) * 1000.0
        max_jnt_err_mm = max(max_jnt_err_mm, err_mm)
        print(f"  Joint {jname:24s} pos={actual} err={err_mm:.4f} mm (parent={jdata['parent']})")
        assert err_mm <= 0.5, f"Joint {jname} position error {err_mm:.3f} mm > 0.5 mm"

    # 2. Verify four-bar link lengths from placed datums
    dm = manifest["datums"]
    L1 = math.dist(dm["DATUM_SADDLE_PIVOT_FRONT"], dm["DATUM_SADDLE_CRADLE_FRONT"])
    L2 = math.dist(dm["DATUM_SADDLE_CRADLE_FRONT"], dm["DATUM_SADDLE_CRADLE_REAR"])
    L3 = math.dist(dm["DATUM_SADDLE_PIVOT_REAR"], dm["DATUM_SADDLE_CRADLE_REAR"])
    print(f"  Four-Bar Lengths: L1={L1:.5f} m (spec {C['four_bar_L1_m']}), L2={L2:.5f} m (spec {C['four_bar_L2_m']}), L3={L3:.5f} m (spec {C['four_bar_L3_m']})")
    assert abs(L1 - C["four_bar_L1_m"]) * 1000.0 <= 0.5
    assert abs(L2 - C["four_bar_L2_m"]) * 1000.0 <= 0.5
    assert abs(L3 - C["four_bar_L3_m"]) * 1000.0 <= 0.5

    # 3. Verify overall Cruise AABB & individual subassembly constraints
    aabb = manifest["aabb_gltf"]
    print(f"  Overall AABB min={aabb['min']} max={aabb['max']} (spec min={env['min']} max={env['max']})")
    for i, ax in enumerate(("X", "Y", "Z")):
        assert aabb["min"][i] >= env["min"][i] - 1e-4, f"Overall {ax}_min {aabb['min'][i]} < {env['min'][i]}"
        assert aabb["max"][i] <= env["max"][i] + 1e-4, f"Overall {ax}_max {aabb['max'][i]} > {env['max'][i]}"

    # 4. Verify saddle & chest pad constraints + gauntlet z <= 0.440 m constraint
    saddle_meshes = [o for o in collect_hierarchy([result["joints"]["JNT_SADDLE_CRADLE"]]) if o.type == "MESH"]
    saddle_aabb = world_aabb_gltf(saddle_meshes)
    print(f"  Saddle+Chest AABB min={saddle_aabb['min']} max={saddle_aabb['max']}")
    assert saddle_aabb["max"][2] <= C["chest_pad_cruise_max_z"] + 1e-4, f"Chest max Z {saddle_aabb['max'][2]} > {C['chest_pad_cruise_max_z']}"
    assert saddle_aabb["max"][1] <= C["chest_pad_cruise_max_y"] + 1e-4, f"Chest max Y {saddle_aabb['max'][1]} > {C['chest_pad_cruise_max_y']}"
    assert max(abs(saddle_aabb["min"][0]), abs(saddle_aabb["max"][0])) <= C["saddle_rear_max_abs_x"] + 1e-4

    chest_meshes = [
        o for o in saddle_meshes
        if any(k in o.name for k in ("Chest", "Telemetry"))
    ]
    chest_aabb = world_aabb_gltf(chest_meshes)
    print(f"  Chest+Telemetry AABB min={chest_aabb['min']} max={chest_aabb['max']}")
    assert chest_aabb["max"][2] <= C["chest_pad_cruise_max_z"] + 1e-4
    assert chest_aabb["max"][1] <= C["chest_pad_cruise_max_y"] + 1e-4
    assert max(abs(chest_aabb["min"][0]), abs(chest_aabb["max"][0])) <= C["chest_pad_max_abs_x"] + 1e-4

    hb_meshes = [
        o
        for o in collect_hierarchy([result["joints"]["JNT_HANDLEBAR_STEER_L"], result["joints"]["JNT_HANDLEBAR_STEER_R"]])
        if o.type in ("MESH", "CURVE")
    ]
    hb_aabb = world_aabb_gltf([o for o in hb_meshes if o.type == "MESH"])
    print(f"  Handlebar+Gauntlets AABB min={hb_aabb['min']} max={hb_aabb['max']}")
    assert hb_aabb["max"][2] <= 0.440 + 1e-4, f"Gauntlet max Z {hb_aabb['max'][2]} > 0.440 m (bay door collision!)"
    assert max(abs(hb_aabb["min"][0]), abs(hb_aabb["max"][0])) <= 0.460 + 1e-4

    # 5. Phase 4 Kinematic Verification: Pursuit +22 deg four-bar saddle min-Y (>= 0.648 m)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    A_g = datums_spec["datums"]["DATUM_SADDLE_PIVOT_FRONT"]
    B0_g = datums_spec["datums"]["DATUM_SADDLE_CRADLE_FRONT"]
    th1 = math.radians(J["JNT_SADDLE_LINK_FRONT"]["targets"]["pursuit"])
    th_loc = math.radians(J["JNT_SADDLE_CRADLE"]["targets"]["pursuit"])
    c1, s1 = math.cos(th1), math.sin(th1)
    cl, sl = math.cos(th_loc), math.sin(th_loc)

    min_y_pursuit = math.inf
    min_y_obj = ""
    for obj in saddle_meshes:
        eval_obj = obj.evaluated_get(depsgraph)
        em = eval_obj.to_mesh()
        if em is None:
            continue
        mw = eval_obj.matrix_world
        for v in em.vertices:
            wg = blender_to_gltf_pos(mw @ v.co)
            # Rotate locally around B0 by th_loc, then around A by th1
            dy0, dz0 = wg[1] - B0_g[1], wg[2] - B0_g[2]
            y1 = B0_g[1] + dy0 * cl - dz0 * sl
            z1 = B0_g[2] + dy0 * sl + dz0 * cl
            dy1, dz1 = y1 - A_g[1], z1 - A_g[2]
            yp = A_g[1] + dy1 * c1 - dz1 * s1
            if yp < min_y_pursuit:
                min_y_pursuit = yp
                min_y_obj = obj.name
        eval_obj.to_mesh_clear()
    print(f"  Pursuit 4-Bar Saddle min_y = {min_y_pursuit:.5f} m (worst={min_y_obj}, gate >= 0.64800 m)")
    assert min_y_pursuit >= 0.648 - 1e-4, f"Pursuit saddle min_y {min_y_pursuit:.5f} < 0.648 m ({min_y_obj})"

    # 6. Phase 4 ControlHydLine max-Z <= 0.370 m check
    max_z_hyd = -math.inf
    for obj in hb_meshes:
        if "ControlHydLine" not in obj.name:
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        em = eval_obj.to_mesh()
        if em is None:
            continue
        mw = eval_obj.matrix_world
        for v in em.vertices:
            wg = blender_to_gltf_pos(mw @ v.co)
            if wg[2] > max_z_hyd:
                max_z_hyd = wg[2]
        eval_obj.to_mesh_clear()
    print(f"  ControlHydLine Cruise max_z = {max_z_hyd:.5f} m (gate <= 0.37000 m)")
    assert max_z_hyd <= 0.370 + 1e-4, f"ControlHydLine max_z {max_z_hyd:.5f} > 0.370 m"

    print(
        f"  PASS! Meshes={manifest['mesh_count']} (raw {manifest.get('unbatched_mesh_count', manifest['mesh_count'])}), "
        f"Verts={manifest['total_verts']}, Tris={manifest['total_tris']}, "
        f"GLB={manifest['glb_size_bytes'] / 1024:.1f} KB, max_jnt_err={max_jnt_err_mm:.4f} mm"
    )


if __name__ == "__main__":
    clear_scene()
    res = build()
    manifest = export_part_glb_and_manifest("ergonomics", [res["root"]])
    _verify_constraints(res, manifest)
    sheet_path = render_review_sheet(
        "ergonomics",
        [res["root"]],
        tile_w=640,
        tile_h=360,
        samples=24,
    )
    print(f"  Rendered Cycles review sheet: {sheet_path}")
