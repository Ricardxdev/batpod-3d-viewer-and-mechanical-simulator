"""Agent B5 — Armored Stealth Cowling, Active Aero & Tactical Lighting Builder (Blender 5.3 bpy).

Phase 4 Remediated Edition — resolves all R5 P0-1..P0-7, P1-1..P1-3, P2-1..P2-2 & R8 integration
requirements:
- Single structurally unified fixed exoskeleton anchored flush onto B1 chassis spars, titanium
  ribs, and weapon outriggers (zero floating hinges, canopy islands, tail islands, brackets, bolts,
  or intake beacons).
- >= 1.5 mm axial & radial running clearances on all 5 moving hinge families with hollow concentric
  bearing eyes (create_tube_between), perpendicular clevis webs, and zero duplicate shafts or
  orphaned aero actuator horns.
- Trimmed gullwing weapon-bay doors (z >= 0.382 m, FrontCap z <= 0.653 m, open bottom lip
  |x| >= 0.328 m, widened cavity |x| >= 0.348 m) + fixed rear bay cheek panel (z = 0.236..0.376 m)
  & upper bulkhead arch clearing B4 handlebars (+15 deg Combat steer), B6 guideways & shifted
  Phase 4 cannons, and B2 swan-neck swingarms.
- High-bridge predator-eye stealth nose cowl (y_pursuit >= 0.830 m across z in [0.53, 0.74] at
  +14 deg Pursuit tuck, clearing B2 steering head/damper/clamps AND Cruise +-28 deg full-bump
  front shocks) with fully exposed dual LED projector headlamps, glowing angel-eye halos, coated
  sapphire convex lenses, and brow DRL slashes.
- Fixed side shrouds, intakes, bridges, and skirts shifted cleanly outboard of B1 chassis
  (|x| >= 0.241 m on main body; tapered above B1 top spar beside aero flap; ChinProw z >= 0.545 m)
  and clear of B4 handlebar columns & B6 ammo boxes.
- Widened twin-fin tail crest slot (|x| >= 0.082 m) & lowered crossbridge/taillight
  (y = 0.630..0.644 m) clearing B3 rear monoshock/reservoir and +24 deg rear thruster petals.
- Zero degenerate triangles in create_faceted_prism / lofted armor meshes.

Outputs (via export_utils.py automatic (parent x material) rigid mesh batching):
- public/models/armor_aero.glb
- public/models/armor_aero.manifest.json
- docs/renders/armor_aero.png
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
    create_box,
    create_clevis_ear_pair,
    create_cylinder_between,
    create_extruded_profile_yz,
    create_hex_bolt,
    create_tube_between,
    finish_hard_surface,
)
from modeling.common.materials import assign_material

PART_ID = "armor_aero"


# ---------------------------------------------------------------------------
# Precision Hard-Surface BMesh & Exact Surface Interpolation Helpers
# ---------------------------------------------------------------------------


def _attach_and_finish(
    name: str,
    bm: bmesh.types.BMesh,
    mat: str,
    parent: bpy.types.Object | None,
    coll: bpy.types.Collection | None,
    bevel: float = 0.0022,
    bevel_segments: int = 2,
    angle_limit_deg: float = 28.0,
) -> bpy.types.Object:
    """Finalize a BMesh defined in world Blender coords, recentered at its centroid,
    dissolving degenerate edges and clamping bevel width to prevent zero-area slivers.
    """
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=list(bm.edges))
    centroid = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / max(len(bm.verts), 1)
    for v in bm.verts:
        v.co -= centroid
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    min_edge = min((e.calc_length() for e in bm.edges), default=1.0)
    safe_bevel = min(bevel, min_edge * 0.20) if bevel > 1e-6 else 0.0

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
        bevel_width=safe_bevel,
        bevel_segments=bevel_segments,
        angle_limit_deg=angle_limit_deg,
        weighted_normal=True,
    )
    bpy.context.view_layer.update()
    return obj


def create_solid_loft(
    name: str,
    rings_gltf: Sequence[Sequence[Sequence[float]]],
    mat: str,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
    cap_start: bool = True,
    cap_end: bool = True,
    bevel: float = 0.0022,
    bevel_segments: int = 2,
    angle_limit_deg: float = 28.0,
) -> bpy.types.Object:
    """Create a watertight manifold faceted armor solid from closed glTF cross-section rings.
    Guarantees exact inner/outer clearance coordinates with crisp beveled stealth edges.
    """
    if len(rings_gltf) < 2:
        raise ValueError(f"Solid loft '{name}' needs >= 2 rings")
    n = len(rings_gltf[0])
    bm = bmesh.new()
    v_rings = []
    for ring in rings_gltf:
        if len(ring) != n:
            raise ValueError(f"Solid loft '{name}' ring vertex count mismatch")
        v_rings.append([bm.verts.new(gltf_to_blender_pos(pt)) for pt in ring])

    for r_i in range(len(v_rings) - 1):
        r0 = v_rings[r_i]
        r1 = v_rings[r_i + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))

    if cap_start:
        bm.faces.new(list(reversed(v_rings[0])))
    if cap_end:
        bm.faces.new(v_rings[-1])

    return _attach_and_finish(
        name=name,
        bm=bm,
        mat=mat,
        parent=parent,
        coll=coll,
        bevel=bevel,
        bevel_segments=bevel_segments,
        angle_limit_deg=angle_limit_deg,
    )


def create_faceted_prism(
    name: str,
    p1_gltf: Sequence[float],
    p2_gltf: Sequence[float],
    width: float,
    height: float,
    up_hint_gltf: Sequence[float],
    mat: str,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
    bevel: float = 0.0018,
    chamfer_ratio: float = 0.24,
) -> bpy.types.Object:
    """Create an octagonal-chamfered CNC link bar / strut spanning p1 -> p2 in glTF space.
    Uses angle_limit_deg = 52 deg so 45-deg longitudinal octagonal chamfers are never
    double-beveled into zero-area degenerate triangles (R5 P1-2).
    """
    p1 = Vector((float(p1_gltf[0]), float(p1_gltf[1]), float(p1_gltf[2])))
    p2 = Vector((float(p2_gltf[0]), float(p2_gltf[1]), float(p2_gltf[2])))
    axis = p2 - p1
    if axis.length < 1e-6:
        raise ValueError(f"Prism '{name}' zero length")
    u = axis.normalized()
    up = Vector((float(up_hint_gltf[0]), float(up_hint_gltf[1]), float(up_hint_gltf[2]))).normalized()
    if abs(u.dot(up)) > 0.96:
        up = Vector((1.0, 0.0, 0.0)) if abs(u.x) < 0.8 else Vector((0.0, 1.0, 0.0))
    side = up.cross(u).normalized()
    true_up = u.cross(side).normalized()

    hw = width * 0.5
    hh = height * 0.5
    cw = hw * chamfer_ratio
    ch = hh * chamfer_ratio

    profile_2d = [
        (hw - cw, hh),
        (hw, hh - ch),
        (hw, -hh + ch),
        (hw - cw, -hh),
        (-hw + cw, -hh),
        (-hw, -hh + ch),
        (-hw, hh - ch),
        (-hw + cw, hh),
    ]
    rings = []
    for end_pt in (p1, p2):
        ring = [end_pt + side * sx + true_up * sy for (sx, sy) in profile_2d]
        rings.append([[v.x, v.y, v.z] for v in ring])

    min_edge = min(
        axis.length,
        2.0 * (hw - cw),
        2.0 * (hh - ch),
        math.hypot(cw, ch),
    )
    safe_bevel = min(bevel, min_edge * 0.20, min(width, height) * 0.12)

    return create_solid_loft(
        name=name,
        rings_gltf=rings,
        mat=mat,
        parent=parent,
        coll=coll,
        cap_start=True,
        cap_end=True,
        bevel=safe_bevel,
        bevel_segments=1,
        angle_limit_deg=52.0,
    )


def create_recessed_light_strip(
    name: str,
    p1_gltf: Sequence[float],
    p2_gltf: Sequence[float],
    width: float,
    depth: float,
    normal_gltf: Sequence[float],
    mat_emissive: str,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
    mat_bezel: str = "MAT_ALUMINUM_DARK_ANODIZED",
) -> list[bpy.types.Object]:
    """Build a crisp recessed LED telemetry/marker bar seated inside a machined bezel."""
    p1 = Vector((float(p1_gltf[0]), float(p1_gltf[1]), float(p1_gltf[2])))
    p2 = Vector((float(p2_gltf[0]), float(p2_gltf[1]), float(p2_gltf[2])))
    nrm = Vector((float(normal_gltf[0]), float(normal_gltf[1]), float(normal_gltf[2]))).normalized()
    tangent = (p2 - p1).normalized()
    bezel_p1 = p1 - tangent * 0.004 - nrm * (depth * 0.35)
    bezel_p2 = p2 + tangent * 0.004 - nrm * (depth * 0.35)

    bezel = create_faceted_prism(
        f"{name}_Bezel",
        bezel_p1,
        bezel_p2,
        width=width + 0.005,
        height=depth + 0.003,
        up_hint_gltf=nrm,
        mat=mat_bezel,
        parent=parent,
        coll=coll,
        bevel=0.0007,
        chamfer_ratio=0.24,
    )
    lens = create_faceted_prism(
        f"{name}_Emitter",
        p1 + nrm * (depth * 0.25),
        p2 + nrm * (depth * 0.25),
        width=width,
        height=depth * 0.72,
        up_hint_gltf=nrm,
        mat=mat_emissive,
        parent=parent,
        coll=coll,
        bevel=0.0004,
        chamfer_ratio=0.24,
    )
    return [bezel, lens]


def create_convex_lens(
    name: str,
    center_gltf: Sequence[float],
    axis_gltf: Sequence[float],
    radius: float,
    bulge: float,
    mat: str,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
    segments: int = 24,
) -> bpy.types.Object:
    """Create a sleek coated convex sapphire projector lens facing along axis_gltf."""
    b_pos = gltf_to_blender_pos(center_gltf)
    b_dir = Vector(
        (float(axis_gltf[0]), -float(axis_gltf[2]), float(axis_gltf[1]))
    ).normalized()
    rot = rotation_between_vectors(Vector((0.0, 0.0, 1.0)), b_dir)
    wm = Matrix.Translation(b_pos) @ rot

    bm = bmesh.new()
    rings_r = [radius, radius * 0.82, radius * 0.56, radius * 0.28]
    rings_z = [0.0, bulge * 0.45, bulge * 0.78, bulge * 0.95]

    back_ring = [
        bm.verts.new(
            (
                radius * math.cos(2.0 * math.pi * i / segments),
                radius * math.sin(2.0 * math.pi * i / segments),
                -0.0025,
            )
        )
        for i in range(segments)
    ]
    v_rings = [back_ring]
    for rr, zz in zip(rings_r, rings_z):
        v_rings.append(
            [
                bm.verts.new(
                    (
                        rr * math.cos(2.0 * math.pi * i / segments),
                        rr * math.sin(2.0 * math.pi * i / segments),
                        zz,
                    )
                )
                for i in range(segments)
            ]
        )
    apex = bm.verts.new((0.0, 0.0, bulge))

    bm.faces.new(list(reversed(back_ring)))
    for r_i in range(len(v_rings) - 1):
        r0, r1 = v_rings[r_i], v_rings[r_i + 1]
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    top_r = v_rings[-1]
    for i in range(segments):
        j = (i + 1) % segments
        bm.faces.new((top_r[i], top_r[j], apex))

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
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
    finish_hard_surface(obj, bevel_width=0.0, weighted_normal=True)
    bpy.context.view_layer.update()
    return obj


def _mirror_ring_x(ring: Sequence[Sequence[float]], side: float) -> list[list[float]]:
    """Mirror a closed cross-section ring cleanly across X=0 when side < 0."""
    if side >= 0.0:
        return [[float(p[0]), float(p[1]), float(p[2])] for p in ring]
    return [[-float(p[0]), float(p[1]), float(p[2])] for p in reversed(ring)]


def _interp_z_station_face(
    stations: Sequence[tuple[float, Sequence[tuple[float, float]]]],
    z_query: float,
    idx_a: int,
    idx_b: int,
    frac: float = 0.5,
    side: float = 1.0,
    embed: float = 0.0012,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Compute the exact embedded seating point and unit outward normal on a lofted Z-station
    face between vertex idx_a and idx_b at z_query so bolts and light bezels have 0.00 mm gap.
    """
    s0, s1 = stations[0], stations[-1]
    for i in range(len(stations) - 1):
        za, zb = stations[i][0], stations[i + 1][0]
        if (za <= z_query <= zb) or (zb <= z_query <= za):
            s0, s1 = stations[i], stations[i + 1]
            break
    dz_seg = s1[0] - s0[0]
    tz = (z_query - s0[0]) / dz_seg if abs(dz_seg) > 1e-9 else 0.0
    tz = max(0.0, min(1.0, tz))

    ax0, ay0 = s0[1][idx_a]
    bx0, by0 = s0[1][idx_b]
    ax1, ay1 = s1[1][idx_a]
    bx1, by1 = s1[1][idx_b]

    ax = ax0 + tz * (ax1 - ax0)
    ay = ay0 + tz * (ay1 - ay0)
    bx = bx0 + tz * (bx1 - bx0)
    by = by0 + tz * (by1 - by0)

    px = ax + frac * (bx - ax)
    py = ay + frac * (by - ay)

    # Compute exact 3D quad face normal via cross product of edge tangent (a->b) and loft tangent (+Z)
    ex, ey = bx - ax, by - ay
    p_s0_x = ax0 + frac * (bx0 - ax0)
    p_s0_y = ay0 + frac * (by0 - ay0)
    p_s1_x = ax1 + frac * (bx1 - ax1)
    p_s1_y = ay1 + frac * (by1 - ay1)
    lx, ly, lz = p_s1_x - p_s0_x, p_s1_y - p_s0_y, dz_seg

    # Outward normal for clockwise outer ring in +X/+Y plane looking along +Z
    nx = ey * lz
    ny = -ex * lz
    nz = ex * ly - ey * lx
    n_len = math.sqrt(nx * nx + ny * ny + nz * nz)
    if n_len < 1e-9:
        nx, ny, nz = 1.0, 0.0, 0.0
    else:
        nx, ny, nz = nx / n_len, ny / n_len, nz / n_len
    # Ensure normal points outward (+X or +Y relative to ring centroid)
    cx = sum(pt[0] for pt in s0[1]) / len(s0[1])
    cy = sum(pt[1] for pt in s0[1]) / len(s0[1])
    if (px - cx) * nx + (py - cy) * ny < 0.0:
        nx, ny, nz = -nx, -ny, -nz

    sx_n = side * nx
    pos = (side * px - sx_n * embed, py - ny * embed, z_query - nz * embed)
    return pos, (sx_n, ny, nz)


def _interp_x_station_face(
    stations_x: Sequence[tuple[float, Sequence[tuple[float, float]]]],
    x_query: float,
    idx_a: int,
    idx_b: int,
    frac: float = 0.5,
    side: float = 1.0,
    embed: float = 0.0012,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Exact embedded seating point and unit outward normal on an X-lofted wing/foil face."""
    s0, s1 = stations_x[0], stations_x[-1]
    for i in range(len(stations_x) - 1):
        xa, xb = stations_x[i][0], stations_x[i + 1][0]
        if (xa <= x_query <= xb) or (xb <= x_query <= xa):
            s0, s1 = stations_x[i], stations_x[i + 1]
            break
    dx_seg = s1[0] - s0[0]
    tx = (x_query - s0[0]) / dx_seg if abs(dx_seg) > 1e-9 else 0.0
    tx = max(0.0, min(1.0, tx))

    az0, ay0 = s0[1][idx_a]
    bz0, by0 = s0[1][idx_b]
    az1, ay1 = s1[1][idx_a]
    bz1, by1 = s1[1][idx_b]

    az = az0 + tx * (az1 - az0)
    ay = ay0 + tx * (ay1 - ay0)
    bz = bz0 + tx * (bz1 - bz0)
    by = by0 + tx * (by1 - by0)

    pz = az + frac * (bz - az)
    py = ay + frac * (by - ay)

    ez, ey = bz - az, by - ay
    p_s0_z = az0 + frac * (bz0 - az0)
    p_s0_y = ay0 + frac * (by0 - ay0)
    p_s1_z = az1 + frac * (bz1 - az1)
    p_s1_y = ay1 + frac * (by1 - ay1)
    lx, ly, lz = dx_seg, p_s1_y - p_s0_y, p_s1_z - p_s0_z

    # Cross of (0, ey, ez) and (lx, ly, lz)
    nx = ey * lz - ez * ly
    ny = ez * lx
    nz = -ey * lx
    n_len = math.sqrt(nx * nx + ny * ny + nz * nz)
    if n_len < 1e-9:
        nx, ny, nz = 0.0, 1.0, 0.0
    else:
        nx, ny, nz = nx / n_len, ny / n_len, nz / n_len
    if ny < 0.0:
        nx, ny, nz = -nx, -ny, -nz

    sx_n = side * nx
    pos = (side * x_query - sx_n * embed, py - ny * embed, pz - nz * embed)
    return pos, (sx_n, ny, nz)


# ---------------------------------------------------------------------------
# Subsystem 1: Fixed Stealth Body Panels, Radiator Intakes, Skirts, Tail & Hinges
# ---------------------------------------------------------------------------


def _build_fixed_body_armor(
    jnt_root: bpy.types.Object,
    datums: dict[str, list[float]],
    coll: bpy.types.Collection,
) -> None:
    """Build single-island fixed stealth armor anchored flush onto B1 chassis + all fixed CNC hinges."""

    for tag, s in (("L", 1.0), ("R", -1.0)):
        # -------------------------------------------------------------------
        # 1A. Forward Shoulder Shroud & Sub-Cowl (strictly |x| >= 0.241 m, z <= 0.234 m!)
        # Clears B1 chassis (|x| <= 0.240), B6 AmmoBox (z >= 0.244), B4 HBColumn (z >= 0.278)!
        # -------------------------------------------------------------------
        fwd_stations = [
            (
                0.024,
                [
                    (0.242, 0.726),
                    (0.272, 0.712),
                    (0.290, 0.664),
                    (0.284, 0.602),
                    (0.264, 0.576),
                    (0.242, 0.580),
                ],
            ),
            (
                0.130,
                [
                    (0.242, 0.732),
                    (0.276, 0.718),
                    (0.292, 0.668),
                    (0.286, 0.604),
                    (0.266, 0.578),
                    (0.242, 0.582),
                ],
            ),
            (
                0.234,
                [
                    (0.242, 0.730),
                    (0.272, 0.716),
                    (0.288, 0.668),
                    (0.282, 0.606),
                    (0.264, 0.582),
                    (0.242, 0.586),
                ],
            ),
        ]
        create_solid_loft(
            f"Armor_ShoulderShroud_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in fwd_stations],
            mat="MAT_ARMOR_CERAMIC",
            parent=jnt_root,
            coll=coll,
            bevel=0.0022,
        )

        # Carbon inner sub-cowl stiffening rail strictly |x| >= 0.241 m
        sub_stations = [
            (
                0.026,
                [
                    (0.241, 0.718),
                    (0.262, 0.706),
                    (0.264, 0.578),
                    (0.241, 0.568),
                ],
            ),
            (
                0.232,
                [
                    (0.241, 0.724),
                    (0.260, 0.712),
                    (0.262, 0.582),
                    (0.241, 0.572),
                ],
            ),
        ]
        create_solid_loft(
            f"Armor_ShoulderSubCowl_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in sub_stations],
            mat="MAT_CARBON_MATTE",
            parent=jnt_root,
            coll=coll,
            bevel=0.0016,
        )

        # Slim recessed CNC titanium standoffs bolting ShoulderSubCowl flush (0.3 mm) onto B1 spar
        # Avoids B1 Chassis_DiagBezel (z in [0.040, 0.250], y in [0.606, 0.622]) and all SparBolts!
        create_faceted_prism(
            f"Bracket_ShoulderMount_{tag}_0",
            (s * 0.2033, 0.610, 0.025),
            (s * 0.252, 0.610, 0.025),
            width=0.016,
            height=0.014,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_root,
            coll=coll,
            bevel=0.0012,
        )
        create_faceted_prism(
            f"Bracket_ShoulderMount_{tag}_1",
            (s * 0.1883, 0.631, 0.180),
            (s * 0.252, 0.631, 0.180),
            width=0.016,
            height=0.010,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_root,
            coll=coll,
            bevel=0.0010,
        )

        # Recessed carbon structural seam web connecting ShoulderShroud <-> FlankShroud cleanly
        # behind the visible 6.0 mm exterior panel seam (z in [0.018, 0.024])
        create_box(
            f"Armor_ShroudSeamWeb_{tag}",
            size_gltf=(0.016, 0.110, 0.022),
            center_gltf=(s * 0.250, 0.650, 0.021),
            mat="MAT_CARBON_MATTE",
            parent=jnt_root,
            coll=coll,
            bevel=0.0014,
        )

        # -------------------------------------------------------------------
        # 1A-2. Mid-Rear Flank Shroud (z in [-0.335, +0.018], crisp 6 mm exterior seam!)
        # Ahead of aero flap (z >= -0.130): strictly |x| >= 0.242 m (outboard of B1).
        # Beside/behind aero flap (z <= -0.180): tapers cleanly inboard ABOVE B1's sloping top spar
        # (y_min >= 0.616..0.624 >> B1 spar top 0.565..0.608) to mount HingeFixed_AeroServo
        # while leaving |x| >= 0.244 open for AeroFlap_Wing across -12..+42 deg!
        # -------------------------------------------------------------------
        rear_flank_stations = [
            (
                -0.335,
                [
                    (0.172, 0.706),
                    (0.194, 0.696),
                    (0.208, 0.662),
                    (0.200, 0.630),
                    (0.182, 0.624),
                    (0.172, 0.636),
                ],
            ),
            (
                -0.180,
                [
                    (0.205, 0.712),
                    (0.218, 0.702),
                    (0.226, 0.662),
                    (0.224, 0.624),
                    (0.212, 0.616),
                    (0.205, 0.624),
                ],
            ),
            (
                -0.125,
                [
                    (0.242, 0.718),
                    (0.264, 0.706),
                    (0.278, 0.658),
                    (0.272, 0.598),
                    (0.256, 0.576),
                    (0.242, 0.580),
                ],
            ),
            (
                0.018,
                [
                    (0.242, 0.724),
                    (0.272, 0.710),
                    (0.288, 0.662),
                    (0.282, 0.600),
                    (0.262, 0.576),
                    (0.242, 0.580),
                ],
            ),
        ]
        create_solid_loft(
            f"Armor_FlankShroud_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in rear_flank_stations],
            mat="MAT_ARMOR_CERAMIC",
            parent=jnt_root,
            coll=coll,
            bevel=0.0022,
        )

        # CNC titanium flank mount brackets seated 0.3 mm flush onto B1 SparUpperTiRail
        create_faceted_prism(
            f"Bracket_FlankMount_{tag}_0",
            (s * 0.2033, 0.602, -0.100),
            (s * 0.252, 0.602, -0.100),
            width=0.016,
            height=0.014,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_root,
            coll=coll,
            bevel=0.0012,
        )
        create_box(
            f"Bracket_FlankMount_{tag}_1",
            size_gltf=(0.014, 0.038, 0.018),
            center_gltf=(s * 0.195, 0.613, -0.250),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_root,
            coll=coll,
            bevel=0.0012,
        )

        # Exact surface-seated hex bolts pinning shrouds (0.00 mm air gap, 1.2 mm flush embed!)
        for bi, (st_list, zq, ia, ib, fr) in enumerate(
            [
                (fwd_stations, 0.060, 1, 2, 0.35),
                (fwd_stations, 0.195, 1, 2, 0.35),
                (rear_flank_stations, -0.025, 1, 2, 0.38),
                (rear_flank_stations, -0.105, 1, 2, 0.40),
                (rear_flank_stations, -0.275, 1, 2, 0.45),
            ]
        ):
            b_pos, b_nrm = _interp_z_station_face(st_list, zq, ia, ib, fr, side=s, embed=0.0012)
            create_hex_bolt(
                f"Bolt_Shroud_{tag}_{bi}",
                b_pos,
                normal_gltf=b_nrm,
                radius=0.0052,
                height=0.0044,
                mat="MAT_FASTENER_STEEL",
                parent=jnt_root,
                coll=coll,
            )

        # Recessed cyan telemetry accent strip seated flush onto ShoulderShroud upper bevel
        sp1, sn1 = _interp_z_station_face(fwd_stations, 0.055, 1, 2, 0.28, side=s, embed=0.0008)
        sp2, _ = _interp_z_station_face(fwd_stations, 0.215, 1, 2, 0.28, side=s, embed=0.0008)
        create_recessed_light_strip(
            f"Light_DiagStrip_Shoulder_{tag}",
            sp1,
            sp2,
            width=0.0055,
            depth=0.0040,
            normal_gltf=sn1,
            mat_emissive="MAT_EMISSIVE_CYAN",
            parent=jnt_root,
            coll=coll,
        )

        # -------------------------------------------------------------------
        # 1A-3. Fixed Rear Weapon-Bay Flank Cover (z in [0.236, 0.376 m], |x| in [0.338, 0.364 m])
        # Covers stationary rear ammo-box/guideway flank strictly outboard of B6 AmmoBox (0.329) &
        # Guideway (0.317), below B4 grips (y >= 0.767), with crisp 6 mm seam behind trimmed
        # hinged BayDoor (z >= 0.382 m)! (R5 P0-4)
        # -------------------------------------------------------------------
        fixed_cheek_stations = [
            (
                0.236,
                [
                    (0.338, 0.734),
                    (0.354, 0.720),
                    (0.360, 0.668),
                    (0.354, 0.614),
                    (0.338, 0.594),
                    (0.346, 0.668),
                ],
            ),
            (
                0.308,
                [
                    (0.338, 0.738),
                    (0.358, 0.722),
                    (0.364, 0.668),
                    (0.356, 0.612),
                    (0.338, 0.592),
                    (0.348, 0.668),
                ],
            ),
            (
                0.376,
                [
                    (0.338, 0.742),
                    (0.358, 0.722),
                    (0.364, 0.668),
                    (0.356, 0.612),
                    (0.338, 0.592),
                    (0.348, 0.668),
                ],
            ),
        ]
        create_solid_loft(
            f"Armor_FixedBayRearCheek_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in fixed_cheek_stations],
            mat="MAT_ARMOR_CERAMIC",
            parent=jnt_root,
            coll=coll,
            bevel=0.0020,
        )

        # Lower root shelf under FixedBayRearCheek (y in [0.554, 0.596], strictly BELOW B6
        # Guideway_BaseBed y_min = 0.602 m!), tying solidly into Armor_RadIntakeCowl & ShoulderShroud!
        cheek_root_stations = [
            (
                0.228,
                [
                    (0.258, 0.594),
                    (0.348, 0.596),
                    (0.346, 0.580),
                    (0.268, 0.556),
                    (0.256, 0.562),
                ],
            ),
            (
                0.338,
                [
                    (0.256, 0.586),
                    (0.348, 0.594),
                    (0.346, 0.578),
                    (0.266, 0.548),
                    (0.254, 0.554),
                ],
            ),
        ]
        create_solid_loft(
            f"Armor_FixedBayCheekRoot_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in cheek_root_stations],
            mat="MAT_CARBON_MATTE",
            parent=jnt_root,
            coll=coll,
            bevel=0.0016,
        )

        # Machined titanium rear weapon-bay bulkhead arch (z in [0.371, 0.377], y in [0.739, 0.747])
        # Unites Armor_DorsalCoaming <-> Armor_FixedBayRearCheek across ABOVE B6 Breech_RailLug
        # (y <= 0.735), FORWARD of B4 HBColumn (z <= 0.368), BELOW B4 grips (y >= 0.767), and
        # BEHIND hinged BayDoor (z >= 0.382) — creating ONE 100% unified B5 exoskeleton!
        create_faceted_prism(
            f"Armor_BayRearArch_{tag}",
            (s * 0.172, 0.743, 0.374),
            (s * 0.348, 0.741, 0.374),
            width=0.006,
            height=0.008,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_root,
            coll=coll,
            bevel=0.0007,
        )

        # -------------------------------------------------------------------
        # 1B. Sleek Swept Dorsal Canopy Spine Rails flanking Grapple Hatch
        # - Rear aerodynamic chamfer taper across z = 0.348 -> 0.368 (clears B4 HBMountStrutDn
        #   z_max = 0.3452 by +2.8 mm! Narrow upper hinge-tab reaches z=0.340 strictly y>=0.806!)
        # - Outer edge trimmed inboard to |x| <= 0.183 m (clearing BayDoor_HingeBoss & arms, P0-3!)
        # - Forward shock-clearance section (z = 0.445..0.514) stays high & narrow (|x| <= 0.132,
        #   y >= 0.808) clearing B2 Front_Shock_L ReservoirCan at Cruise +-28 deg full bump!
        # -------------------------------------------------------------------
        coaming_main_stations = [
            (
                0.348,
                [
                    (0.090, 0.822),
                    (0.118, 0.816),
                    (0.176, 0.746),
                    (0.182, 0.732),
                    (0.168, 0.728),
                    (0.114, 0.798),
                    (0.090, 0.808),
                ],
            ),
            (
                0.368,
                [
                    (0.090, 0.836),
                    (0.130, 0.824),
                    (0.182, 0.750),
                    (0.183, 0.730),
                    (0.168, 0.728),
                    (0.124, 0.796),
                    (0.090, 0.812),
                ],
            ),
            (
                0.444,
                [
                    (0.090, 0.838),
                    (0.132, 0.824),
                    (0.182, 0.750),
                    (0.183, 0.730),
                    (0.168, 0.728),
                    (0.124, 0.796),
                    (0.090, 0.814),
                ],
            ),
        ]
        create_solid_loft(
            f"Armor_DorsalCoaming_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in coaming_main_stations],
            mat="MAT_CARBON_MATTE",
            parent=jnt_root,
            coll=coll,
            bevel=0.0018,
        )
        # Upper narrow rear tab (|x| in [0.090, 0.114], y in [0.808, 0.822], z in [0.340, 0.354])
        # uniting Armor_GrappleHingeBulkhead cleanly into Armor_DorsalCoaming (+65 mm above B4 strut!)
        create_box(
            f"Armor_DorsalRearTab_{tag}",
            size_gltf=(0.024, 0.014, 0.014),
            center_gltf=(s * 0.102, 0.815, 0.347),
            mat="MAT_CARBON_MATTE",
            parent=jnt_root,
            coll=coll,
            bevel=0.0014,
        )

        # Forward upper dorsal coaming brow rail (z in [0.440, 0.514], |x| in [0.090, 0.132],
        # y in [0.808, 0.838]) — solidly unites DorsalCoaming into Armor_CowlHingeCrossbar while
        # clearing B2 Front_Shock_L ReservoirCan (y <= 0.796, |x| >= 0.143) at Cruise +28 deg bump!
        coaming_fwd_stations = [
            (
                0.440,
                [
                    (0.090, 0.838),
                    (0.132, 0.824),
                    (0.130, 0.808),
                    (0.090, 0.814),
                ],
            ),
            (
                0.514,
                [
                    (0.090, 0.834),
                    (0.124, 0.824),
                    (0.122, 0.810),
                    (0.090, 0.816),
                ],
            ),
        ]
        create_solid_loft(
            f"Armor_DorsalCoamingFwd_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in coaming_fwd_stations],
            mat="MAT_CARBON_MATTE",
            parent=jnt_root,
            coll=coll,
            bevel=0.0016,
        )

        # Machined titanium bay-hinge spine rail (|x| in [0.173, 0.187] -> +2.0 mm clear of moving
        # BayDoor_HingeBoss |x|_min = 0.189!) + pedestal seated 0.3 mm flush onto B1 WeaponOutriggerArm!
        create_box(
            f"Armor_BayHingeRail_{tag}",
            size_gltf=(0.014, 0.017, 0.114),
            center_gltf=(s * 0.180, 0.733, 0.434),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_root,
            coll=coll,
            bevel=0.0014,
        )
        create_box(
            f"Stanchion_BayHingePedestal_{tag}",
            size_gltf=(0.026, 0.014, 0.036),
            center_gltf=(s * 0.199, 0.7315, 0.440),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_root,
            coll=coll,
            bevel=0.0014,
        )

        # Thin cyan telemetry edge strip seated flush on DorsalCoaming beside grapple bay
        dp1, dn1 = _interp_z_station_face(coaming_main_stations, 0.372, 0, 1, 0.48, side=s, embed=0.0008)
        dp2, _ = _interp_z_station_face(coaming_fwd_stations, 0.495, 0, 1, 0.48, side=s, embed=0.0008)
        create_recessed_light_strip(
            f"Light_DiagStrip_Dorsal_{tag}",
            dp1,
            dp2,
            width=0.0045,
            depth=0.0032,
            normal_gltf=dn1,
            mat_emissive="MAT_EMISSIVE_CYAN",
            parent=jnt_root,
            coll=coll,
        )

        # -------------------------------------------------------------------
        # 1C. Fixed Side Radiator Ram-Air Intake Cowl & Exhaust Duct Frame
        # Strictly |x| >= 0.241 m (outboard of B1) and z >= 0.095 m (+15 mm clear ahead of
        # JNT_RADIATOR_LOUVER at z = 0.080 m -> ZERO louver-vs-intake clipping across 0..35 deg!)
        # -------------------------------------------------------------------
        scoop_stations = [
            (
                0.095,
                [
                    (0.242, 0.562),
                    (0.296, 0.558),
                    (0.312, 0.520),
                    (0.312, 0.400),
                    (0.296, 0.362),
                    (0.242, 0.358),
                    (0.244, 0.378),
                    (0.284, 0.382),
                    (0.294, 0.412),
                    (0.294, 0.508),
                    (0.284, 0.540),
                    (0.244, 0.544),
                ],
            ),
            (
                0.220,
                [
                    (0.242, 0.558),
                    (0.300, 0.548),
                    (0.316, 0.508),
                    (0.316, 0.410),
                    (0.298, 0.372),
                    (0.242, 0.366),
                    (0.244, 0.386),
                    (0.286, 0.392),
                    (0.296, 0.422),
                    (0.296, 0.498),
                    (0.286, 0.530),
                    (0.244, 0.538),
                ],
            ),
            (
                0.342,
                [
                    (0.242, 0.548),
                    (0.290, 0.536),
                    (0.308, 0.496),
                    (0.308, 0.422),
                    (0.288, 0.386),
                    (0.242, 0.378),
                    (0.244, 0.396),
                    (0.278, 0.402),
                    (0.290, 0.432),
                    (0.290, 0.488),
                    (0.278, 0.518),
                    (0.244, 0.528),
                ],
            ),
        ]
        create_solid_loft(
            f"Armor_RadIntakeCowl_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in scoop_stations],
            mat="MAT_ARMOR_CERAMIC",
            parent=jnt_root,
            coll=coll,
            bevel=0.0020,
        )

        # Interlocking Exoskeleton Structural Fairing Bridges closing the 22.4 mm visual gap (P1-1)
        # between Shoulder/FlankShroud -> RadIntakeCowl/Duct -> LowerSkirt (strictly |x| >= 0.242 m!)
        upper_bridge_stations = [
            (
                -0.090,
                [
                    (0.242, 0.586),
                    (0.268, 0.582),
                    (0.274, 0.552),
                    (0.242, 0.550),
                ],
            ),
            (
                0.095,
                [
                    (0.242, 0.588),
                    (0.274, 0.584),
                    (0.280, 0.550),
                    (0.242, 0.548),
                ],
            ),
            (
                0.232,
                [
                    (0.242, 0.590),
                    (0.272, 0.586),
                    (0.278, 0.544),
                    (0.242, 0.542),
                ],
            ),
        ]
        create_solid_loft(
            f"Armor_IntakeUpperBridge_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in upper_bridge_stations],
            mat="MAT_CARBON_MATTE",
            parent=jnt_root,
            coll=coll,
            bevel=0.0016,
        )

        lower_bridge_stations = [
            (
                -0.090,
                [
                    (0.242, 0.370),
                    (0.274, 0.366),
                    (0.270, 0.342),
                    (0.242, 0.344),
                ],
            ),
            (
                0.100,
                [
                    (0.242, 0.372),
                    (0.278, 0.368),
                    (0.274, 0.344),
                    (0.242, 0.346),
                ],
            ),
            (
                0.340,
                [
                    (0.242, 0.386),
                    (0.276, 0.382),
                    (0.272, 0.354),
                    (0.242, 0.356),
                ],
            ),
        ]
        create_solid_loft(
            f"Armor_IntakeLowerBridge_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in lower_bridge_stations],
            mat="MAT_CARBON_MATTE",
            parent=jnt_root,
            coll=coll,
            bevel=0.0016,
        )

        # Diagonal CNC structural titanium fairing strut tying forward intake mouth down to skirt prow
        create_faceted_prism(
            f"Armor_FrontSkirtStrut_{tag}",
            (s * 0.258, 0.398, 0.330),
            (s * 0.254, 0.360, 0.456),
            width=0.020,
            height=0.016,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_root,
            coll=coll,
            bevel=0.0012,
        )

        # 3 horizontal machined titanium intake splitter vanes inside the ram-air mouth
        for vi, vy in enumerate((0.422, 0.460, 0.498)):
            create_faceted_prism(
                f"Armor_RadIntakeVane_{tag}_{vi}",
                (s * 0.244, vy, 0.334),
                (s * 0.294, vy, 0.320),
                width=0.018,
                height=0.0045,
                up_hint_gltf=(0.0, 1.0, 0.0),
                mat="MAT_TITANIUM_MACHINED",
                parent=jnt_root,
                coll=coll,
                bevel=0.0006,
            )

        # Recessed Radiator Core Housing & Heat-Exchanger Fins behind active louver shutter
        # Strictly |x| >= 0.241 m, TopRail y in [0.548, 0.564] & BotRail y in [0.356, 0.372]
        # uniting Armor_RadIntakeCowl (z = 0.095) <-> HingeFixed_RadLouver (z = 0.080) <-> RearLip!
        create_box(
            f"Armor_RadDuctBacking_{tag}",
            size_gltf=(0.018, 0.198, 0.194),
            center_gltf=(s * 0.250, 0.460, 0.006),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_root,
            coll=coll,
            bevel=0.0018,
        )
        create_box(
            f"Armor_RadDuctTopRail_{tag}",
            size_gltf=(0.056, 0.016, 0.194),
            center_gltf=(s * 0.270, 0.556, 0.006),
            mat="MAT_CARBON_MATTE",
            parent=jnt_root,
            coll=coll,
            bevel=0.0016,
        )
        create_box(
            f"Armor_RadDuctBotRail_{tag}",
            size_gltf=(0.056, 0.016, 0.194),
            center_gltf=(s * 0.270, 0.364, 0.006),
            mat="MAT_CARBON_MATTE",
            parent=jnt_root,
            coll=coll,
            bevel=0.0016,
        )
        create_box(
            f"Armor_RadDuctRearLip_{tag}",
            size_gltf=(0.052, 0.208, 0.024),
            center_gltf=(s * 0.268, 0.460, -0.080),
            mat="MAT_ARMOR_CERAMIC",
            parent=jnt_root,
            coll=coll,
            bevel=0.0018,
        )
        for fi in range(7):
            fy = 0.388 + fi * 0.024
            create_box(
                f"Armor_RadCoreFin_{tag}_{fi}",
                size_gltf=(0.018, 0.004, 0.132),
                center_gltf=(s * 0.264, fy, 0.006),
                mat="MAT_TITANIUM_MACHINED",
                parent=jnt_root,
                coll=coll,
                bevel=0.0005,
            )

        # Amber clearance beacon embedded 1.0 mm flush on exact outer cheek of Armor_RadIntakeCowl!
        ib1, ibn = _interp_z_station_face(scoop_stations, 0.250, 1, 2, 0.72, side=s, embed=0.0010)
        ib2, _ = _interp_z_station_face(scoop_stations, 0.315, 1, 2, 0.72, side=s, embed=0.0010)
        create_recessed_light_strip(
            f"Light_Beacon_Intake_{tag}",
            ib1,
            ib2,
            width=0.007,
            depth=0.0045,
            normal_gltf=ibn,
            mat_emissive="MAT_EMISSIVE_AMBER",
            parent=jnt_root,
            coll=coll,
        )

        # -------------------------------------------------------------------
        # 1D. Lower Ballistic Side Skirts
        # - Rear start trimmed to z = -0.120 m (+9.6 mm ahead of B4 Ergo_FootpegServoCap -0.1296 m
        #   and +32 mm ahead of B1 FootpegHangerBracket -0.152 m!)
        # - Main shell strictly |x| >= 0.242 m across z in [-0.120, 0.475] (outboard of B1!)
        # - Forward nose sweeps cleanly ahead of B1 SideSparPlate (z_max = 0.535, |x| <= 0.188)
        #   to z = 0.538 (|x| in [0.200, 0.224]) uniting solidly into Armor_ChinProw (z >= 0.545)!
        # -------------------------------------------------------------------
        skirt_stations = [
            (
                -0.120,
                [
                    (0.242, 0.362),
                    (0.268, 0.352),
                    (0.278, 0.298),
                    (0.262, 0.248),
                    (0.242, 0.248),
                ],
            ),
            (
                0.080,
                [
                    (0.242, 0.366),
                    (0.274, 0.352),
                    (0.284, 0.296),
                    (0.266, 0.246),
                    (0.242, 0.246),
                ],
            ),
            (
                0.355,
                [
                    (0.242, 0.380),
                    (0.274, 0.364),
                    (0.282, 0.302),
                    (0.264, 0.248),
                    (0.242, 0.248),
                ],
            ),
            (
                0.475,
                [
                    (0.242, 0.376),
                    (0.260, 0.364),
                    (0.266, 0.312),
                    (0.252, 0.254),
                    (0.242, 0.254),
                ],
            ),
            (
                0.538,
                [
                    (0.200, 0.350),
                    (0.220, 0.342),
                    (0.224, 0.304),
                    (0.214, 0.258),
                    (0.200, 0.258),
                ],
            ),
        ]
        create_solid_loft(
            f"Armor_LowerSkirt_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in skirt_stations],
            mat="MAT_ARMOR_CERAMIC",
            parent=jnt_root,
            coll=coll,
            bevel=0.0020,
        )

        # Lower carbon aero ground-effect strake along skirt bottom (y >= 0.246, z >= -0.118)
        create_faceted_prism(
            f"Armor_SkirtSplitter_{tag}",
            (s * 0.262, 0.252, -0.118),
            (s * 0.268, 0.252, 0.355),
            width=0.024,
            height=0.011,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_CARBON_MATTE",
            parent=jnt_root,
            coll=coll,
            bevel=0.0010,
        )

        # Amber skirt marker beacon seated 1.0 mm flush onto skirt front cheek
        sb1, sbn = _interp_z_station_face(skirt_stations, 0.385, 1, 2, 0.65, side=s, embed=0.0010)
        sb2, _ = _interp_z_station_face(skirt_stations, 0.455, 1, 2, 0.65, side=s, embed=0.0010)
        create_recessed_light_strip(
            f"Light_Beacon_Skirt_{tag}",
            sb1,
            sb2,
            width=0.0065,
            depth=0.004,
            normal_gltf=sbn,
            mat_emissive="MAT_EMISSIVE_AMBER",
            parent=jnt_root,
            coll=coll,
        )

        # 3 CNC skirt mount standoffs seated 0.3 mm flush onto SOLID B1 chassis structure
        # (avoiding all CNC lightening pockets & SparBolts) and embedded 10-14 mm into LowerSkirt!
        # - si=0: z=-0.060, y=0.254 -> solid SideSparPlate lower chord (|x|=0.188)
        # - si=1: z=+0.110, y=0.300 -> solid SparRib_0 (|x|=0.201)
        # - si=2: z=+0.460, y=0.340 -> solid SparRib_3 (|x|=0.201)
        skirt_mounts = [
            (-0.060, 0.254, 0.1883, 0.258, 0.012),
            (0.110, 0.300, 0.2013, 0.258, 0.014),
            (0.460, 0.340, 0.2013, 0.254, 0.014),
        ]
        for si, (sz, sy, x_in, x_out, bh) in enumerate(skirt_mounts):
            create_faceted_prism(
                f"Bracket_SkirtMount_{tag}_{si}",
                (s * x_in, sy, sz),
                (s * x_out, sy, sz),
                width=0.018,
                height=bh,
                up_hint_gltf=(0.0, 1.0, 0.0),
                mat="MAT_ALUMINUM_DARK_ANODIZED",
                parent=jnt_root,
                coll=coll,
                bevel=0.0012,
            )
            # Outer skirt hex bolt seated 1.2 mm flush on exact skirt outer face at sz!
            sk_pos, sk_nrm = _interp_z_station_face(skirt_stations, sz, 1, 2, 0.72, side=s, embed=0.0012)
            create_hex_bolt(
                f"Bolt_Skirt_{tag}_{si}",
                sk_pos,
                normal_gltf=sk_nrm,
                radius=0.0052,
                height=0.0044,
                mat="MAT_FASTENER_STEEL",
                parent=jnt_root,
                coll=coll,
            )

    # -------------------------------------------------------------------
    # 1E. Sharp Stealth Arrowhead V-Chin Prow wrapping keel front
    # Inner face strictly z >= 0.545 m (+2.0 mm ahead of B1 FrontProwTiRidge z=0.543 m,
    # +3.6 mm ahead of FrontProwLouver z=0.5414 m, +7.0 mm ahead of FrontKeelStealthProw z=0.538 m!)
    # Outer face strictly z <= 0.558 m (<= 0.560 m spec), y >= 0.246 m (>= 0.240 m spec)!
    # Outer wings (|x| = 0.214) overlap solidly into Armor_LowerSkirt_L/R (z = 0.538)!
    # -------------------------------------------------------------------
    chin_stations_x = [
        (
            -0.214,
            [
                (0.548, 0.342),
                (0.552, 0.304),
                (0.546, 0.258),
                (0.536, 0.264),
                (0.540, 0.304),
                (0.536, 0.338),
            ],
        ),
        (
            -0.115,
            [
                (0.553, 0.338),
                (0.557, 0.294),
                (0.552, 0.250),
                (0.545, 0.254),
                (0.546, 0.294),
                (0.545, 0.334),
            ],
        ),
        (
            0.0,
            [
                (0.555, 0.334),
                (0.558, 0.288),
                (0.553, 0.246),
                (0.545, 0.252),
                (0.546, 0.288),
                (0.545, 0.330),
            ],
        ),
        (
            0.115,
            [
                (0.553, 0.338),
                (0.557, 0.294),
                (0.552, 0.250),
                (0.545, 0.254),
                (0.546, 0.294),
                (0.545, 0.334),
            ],
        ),
        (
            0.214,
            [
                (0.548, 0.342),
                (0.552, 0.304),
                (0.546, 0.258),
                (0.536, 0.264),
                (0.540, 0.304),
                (0.536, 0.338),
            ],
        ),
    ]
    create_solid_loft(
        "Armor_ChinProw",
        [[(x, y, z) for (z, y) in pts] for (x, pts) in chin_stations_x],
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_root,
        coll=coll,
        bevel=0.0016,
    )
    # Brushed titanium central bash/skid plate rib on front chin apex (z in [0.546, 0.558])
    create_extruded_profile_yz(
        "Armor_ChinSkidPlate",
        points_zy=[
            (0.555, 0.330),
            (0.558, 0.288),
            (0.553, 0.246),
            (0.546, 0.252),
            (0.548, 0.288),
            (0.546, 0.326),
        ],
        x_center=0.0,
        x_thickness=0.088,
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_root,
        coll=coll,
        bevel=0.0012,
    )

    # -------------------------------------------------------------------
    # 1F. Sculpted Twin-Fin Tail-Fairing Spine Crest & Recessed Crimson Blade Taillight
    # - Inner slot widened strictly to |x| >= 0.082 m (+30.5 mm clear of Phase 4 tucked
    #   B3 RSHK_NitrogenReservoir x_max = 0.0515 m AND +7 mm clear of old 0.075 m!) (R5 P0-7)
    # - Crossbridge & center taillight lowered to y in [0.630, 0.644 m] at z = -0.556..-0.566:
    #   +14 mm clear BELOW B3 monoshock (y >= 0.658), +10.5 mm clear ABOVE THR_ActuatorRod_0
    #   (y <= 0.6195), and +14 mm FORWARD of THR_Petal_0 hinge (z = -0.580)!
    # - Anchored solidly into BOTH Armor_FlankShroud AND B1 Chassis_SideSparPlate (R5 P0-2)!
    # -------------------------------------------------------------------
    for tag, s in (("L", 1.0), ("R", -1.0)):
        tail_fin_stations = [
            (
                -0.315,
                [
                    (0.140, 0.702),
                    (0.184, 0.692),
                    (0.194, 0.652),
                    (0.178, 0.630),
                    (0.136, 0.636),
                    (0.128, 0.674),
                ],
            ),
            (
                -0.425,
                [
                    (0.088, 0.728),
                    (0.144, 0.718),
                    (0.160, 0.674),
                    (0.144, 0.640),
                    (0.088, 0.638),
                    (0.082, 0.688),
                ],
            ),
            (
                -0.515,
                [
                    (0.086, 0.734),
                    (0.140, 0.724),
                    (0.156, 0.680),
                    (0.138, 0.636),
                    (0.084, 0.632),
                    (0.082, 0.690),
                ],
            ),
            (
                -0.570,
                [
                    (0.088, 0.718),
                    (0.136, 0.708),
                    (0.150, 0.676),
                    (0.134, 0.636),
                    (0.086, 0.630),
                    (0.082, 0.682),
                ],
            ),
        ]
        create_solid_loft(
            f"Armor_TailCrestFin_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in tail_fin_stations],
            mat="MAT_ARMOR_CERAMIC",
            parent=jnt_root,
            coll=coll,
            bevel=0.0020,
        )
        create_faceted_prism(
            f"Armor_TailCrestRidge_{tag}",
            (s * 0.106, 0.728, -0.430),
            (s * 0.104, 0.722, -0.562),
            width=0.022,
            height=0.011,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_CARBON_MATTE",
            parent=jnt_root,
            coll=coll,
            bevel=0.0010,
        )
        # Diagonal titanium mount tying TailCrestFin solidly into FlankShroud (0.00 mm gap!)
        create_faceted_prism(
            f"Bracket_TailMount_{tag}",
            (s * 0.140, 0.656, -0.370),
            (s * 0.188, 0.650, -0.315),
            width=0.024,
            height=0.024,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_root,
            coll=coll,
            bevel=0.0012,
        )
        # Vertical B1 chassis mounting foot descending cleanly from Bracket_TailMount onto
        # B1 Chassis_SideSparPlate top edge (y = 0.5806 m at z = -0.325 -> 0.4 mm flush!)
        create_box(
            f"Bracket_TailFoot_{tag}",
            size_gltf=(0.020, 0.068, 0.022),
            center_gltf=(s * 0.172, 0.615, -0.325),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_root,
            coll=coll,
            bevel=0.0014,
        )

    # Low-profile titanium tail crossbar linking L/R fins at y in [0.630, 0.644 m], z in [-0.566, -0.546 m]
    # Strictly clears B3 rear monoshock (y >= 0.658) AND B3 thruster actuator/petals!
    create_faceted_prism(
        "Armor_TailCrossBridge",
        (-0.108, 0.637, -0.556),
        (0.108, 0.637, -0.556),
        width=0.020,
        height=0.014,
        up_hint_gltf=(0.0, 1.0, 0.0),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_root,
        coll=coll,
        bevel=0.0012,
    )

    # Recessed Crimson Blade Taillight (Bat-chevron at z = -0.566, center y in [0.632, 0.644 m])
    create_recessed_light_strip(
        "Light_Taillight_Center",
        (-0.084, 0.638, -0.564),
        (0.084, 0.638, -0.564),
        width=0.0075,
        depth=0.0045,
        normal_gltf=(0.0, 0.05, -0.999),
        mat_emissive="MAT_EMISSIVE_TAIL",
        parent=jnt_root,
        coll=coll,
        mat_bezel="MAT_TITANIUM_MACHINED",
    )
    for tag, s in (("L", 1.0), ("R", -1.0)):
        create_recessed_light_strip(
            f"Light_Taillight_Wing_{tag}",
            (s * 0.086, 0.642, -0.566),
            (s * 0.144, 0.692, -0.566),
            width=0.010,
            depth=0.005,
            normal_gltf=(s * 0.12, 0.12, -0.985),
            mat_emissive="MAT_EMISSIVE_TAIL",
            parent=jnt_root,
            coll=coll,
            mat_bezel="MAT_TITANIUM_MACHINED",
        )
        create_faceted_prism(
            f"Light_Taillight_Lens_{tag}",
            (s * 0.088, 0.644, -0.570),
            (s * 0.142, 0.693, -0.570),
            width=0.012,
            height=0.0028,
            up_hint_gltf=(0.0, 0.12, -0.993),
            mat="MAT_OPTIC_LENS",
            parent=jnt_root,
            coll=coll,
            bevel=0.0004,
        )

    # -------------------------------------------------------------------
    # 1G. Fixed Machined CNC Hinge Knuckles at EVERY Moving Panel Pivot!
    # All clevis arm_dir_gltf strictly perpendicular to pin_axis_gltf (zero crossing of inner_gap!)
    # and all anchored solidly into structural bridges/rails (R5 P0-2 & P0-3).
    # -------------------------------------------------------------------

    # 1G-1. Nose Cowl Hinge Crossbar & Clevises (JNT_COWL_NOSE at [0, 0.820, 0.520])
    # Crossbar at y in [0.821, 0.831], z in [0.500, 0.511]:
    # - Unites DorsalCoamingFwd_L <-> HingeFixed_CowlNose_L/R <-> DorsalCoamingFwd_R (0 mm gap!)
    # - Clears B2 Phase 4 SteeringDamper_ClampCollar (y_max = 0.8185 m) by +2.5 mm!
    # - Clears JNT_GRAPPLE_HATCH (z_max = 0.498) by +2.0 mm & GrapplePod by +42 mm!
    nose_h = datums["DATUM_COWL_NOSE_HINGE"]
    create_faceted_prism(
        "Armor_CowlHingeCrossbar",
        (-0.104, 0.826, 0.5055),
        (0.104, 0.826, 0.5055),
        width=0.011,
        height=0.010,
        up_hint_gltf=(0.0, 1.0, 0.0),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_root,
        coll=coll,
        bevel=0.0010,
    )
    for tag, s in (("L", 1.0), ("R", -1.0)):
        # Placed at |x| = 0.084 m, ear_radius = 0.0070 -> y_min = 0.8130 m (clear above EndPost!)
        # arm_dir perpendicular to (1,0,0) pointing cleanly back into Armor_CowlHingeCrossbar!
        create_clevis_ear_pair(
            f"HingeFixed_CowlNose_{tag}",
            pivot_gltf=(s * 0.084, nose_h[1], nose_h[2]),
            pin_axis_gltf=(1.0, 0.0, 0.0),
            arm_dir_gltf=(0.0, 0.34, -0.94),
            inner_gap=0.015,
            ear_thickness=0.0045,
            ear_radius=0.0070,
            arm_length=0.018,
            pin_radius=0.0034,
            mat_body="MAT_TITANIUM_MACHINED",
            mat_pin="MAT_STEEL_CHROME_ROD",
            parent=jnt_root,
            coll=coll,
        )

    # 1G-2. Grapple Hatch Bulkhead & Clevises (JNT_GRAPPLE_HATCH at [0, 0.830, 0.340])
    # Bulkhead top y = 0.820 m (+2.5 mm below moving Hatch_Grapple_HingeEye y_min = 0.8225 m!)
    gh_h = datums["DATUM_GRAPPLE_HATCH_HINGE"]
    create_box(
        "Armor_GrappleHingeBulkhead",
        size_gltf=(0.192, 0.012, 0.016),
        center_gltf=(0.0, gh_h[1] - 0.016, gh_h[2] + 0.009),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_root,
        coll=coll,
        bevel=0.0014,
    )
    for tag, s in (("L", 1.0), ("R", -1.0)):
        create_clevis_ear_pair(
            f"HingeFixed_GrappleHatch_{tag}",
            pivot_gltf=(s * 0.058, gh_h[1], gh_h[2]),
            pin_axis_gltf=(1.0, 0.0, 0.0),
            arm_dir_gltf=(0.0, -0.88, 0.47),
            inner_gap=0.016,
            ear_thickness=0.005,
            ear_radius=0.0082,
            arm_length=0.018,
            pin_radius=0.0036,
            mat_body="MAT_TITANIUM_MACHINED",
            mat_pin="MAT_STEEL_CHROME_ROD",
            parent=jnt_root,
            coll=coll,
        )

    # 1G-3. Gullwing Bay-Door Servo Drums & Twin Clevises (JNT_BAY_DOOR_L/R at [+-0.20, 0.74, 0.44])
    # Hinges moved inside trimmed door span (z >= 0.382): dz = -0.038 (z=0.402) & +0.038 (z=0.478)
    # Servo drum strictly between clevises: z in [0.422, 0.458] (+5 mm axial gap to both clevises!)
    for tag, d_key, s in (
        ("L", "DATUM_BAY_DOOR_HINGE_L", 1.0),
        ("R", "DATUM_BAY_DOOR_HINGE_R", -1.0),
    ):
        bh = datums[d_key]
        create_cylinder_between(
            f"HingeFixed_BayServoDrum_{tag}",
            (bh[0], bh[1], bh[2] - 0.018),
            (bh[0], bh[1], bh[2] + 0.018),
            radius=0.0135,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=24,
            bevel=0.0014,
            parent=jnt_root,
            coll=coll,
        )
        for end_tag, dz in (("Front", 0.015), ("Rear", -0.015)):
            create_cylinder_between(
                f"HingeFixed_BayServoCollar_{tag}_{end_tag}",
                (bh[0], bh[1], bh[2] + dz - 0.003),
                (bh[0], bh[1], bh[2] + dz + 0.003),
                radius=0.0150,
                mat="MAT_TITANIUM_MACHINED",
                segments=20,
                bevel=0.0008,
                parent=jnt_root,
                coll=coll,
            )
        for pos_tag, dz in (("Front", 0.038), ("Rear", -0.038)):
            create_clevis_ear_pair(
                f"HingeFixed_BayDoor_{tag}_{pos_tag}",
                pivot_gltf=(bh[0], bh[1], bh[2] + dz),
                pin_axis_gltf=(0.0, 0.0, 1.0),
                arm_dir_gltf=(-s * 0.94, -0.34, 0.0),
                inner_gap=0.018,
                ear_thickness=0.006,
                ear_radius=0.0125,
                arm_length=0.022,
                pin_radius=0.0048,
                mat_body="MAT_TITANIUM_MACHINED",
                mat_pin="MAT_STEEL_CHROME_ROD",
                parent=jnt_root,
                coll=coll,
            )

    # 1G-4. Active Aero Flap Rotary Servos & Clevises (JNT_AERO_FLAP_L/R at [+-0.24, 0.66, -0.18])
    # Servo trimmed cleanly to |x| = 0.225 (1 mm clear of inner clevis ear [0.226, 0.232]!)
    # Perpendicular arm_dir = (0, -0.35, 0.94) rooted into titanium mount pad on Armor_FlankShroud!
    for tag, d_key, s in (
        ("L", "DATUM_AERO_FLAP_HINGE_L", 1.0),
        ("R", "DATUM_AERO_FLAP_HINGE_R", -1.0),
    ):
        ah = datums[d_key]
        create_cylinder_between(
            f"HingeFixed_AeroServo_{tag}",
            (s * 0.206, ah[1], ah[2]),
            (s * 0.225, ah[1], ah[2]),
            radius=0.0150,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=22,
            bevel=0.0014,
            parent=jnt_root,
            coll=coll,
        )
        create_cylinder_between(
            f"HingeFixed_AeroServoCoupler_{tag}",
            (s * 0.222, ah[1], ah[2]),
            (s * 0.226, ah[1], ah[2]),
            radius=0.0105,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0008,
            parent=jnt_root,
            coll=coll,
        )
        create_box(
            f"HingeFixed_AeroMountPad_{tag}",
            size_gltf=(0.044, 0.022, 0.024),
            center_gltf=(s * 0.236, ah[1] - 0.012, ah[2] + 0.036),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_root,
            coll=coll,
            bevel=0.0016,
        )
        create_clevis_ear_pair(
            f"HingeFixed_AeroFlap_{tag}",
            pivot_gltf=(ah[0], ah[1], ah[2]),
            pin_axis_gltf=(1.0, 0.0, 0.0),
            arm_dir_gltf=(0.0, -0.35, 0.94),
            inner_gap=0.016,
            ear_thickness=0.006,
            ear_radius=0.0120,
            arm_length=0.036,
            pin_radius=0.0046,
            mat_body="MAT_TITANIUM_MACHINED",
            mat_pin="MAT_STEEL_CHROME_ROD",
            parent=jnt_root,
            coll=coll,
        )

    # 1G-5. Radiator Louver Fixed Bearing Tubes (JNT_RADIATOR_LOUVER_L/R at [+-0.29, 0.46, 0.08])
    # Top tube y in [0.548, 0.564], Bot tube y in [0.356, 0.372] (inner_radius = 0.0054 > shaft 0.0046!)
    # Solidly anchored into Armor_RadDuctTopRail / BotRail!
    for tag, s in (("L", 1.0), ("R", -1.0)):
        for v_tag, vy in (("Top", 0.556), ("Bot", 0.364)):
            create_tube_between(
                f"HingeFixed_RadLouver_{tag}_{v_tag}",
                (s * 0.290, vy - 0.008, 0.080),
                (s * 0.290, vy + 0.008, 0.080),
                outer_radius=0.0105,
                inner_radius=0.0054,
                mat="MAT_TITANIUM_MACHINED",
                segments=20,
                bevel=0.0010,
                parent=jnt_root,
                coll=coll,
            )


# ---------------------------------------------------------------------------
# Subsystem 2: High-Bridge Predator-Eye Stealth Nose Cowl & Dual LED Headlamps
# ---------------------------------------------------------------------------


def _build_nose_cowl(
    jnt_cowl: bpy.types.Object,
    hinge_pos: Sequence[float],
    coll: bpy.types.Collection,
) -> None:
    """Build aggressive high-bridge Bat-beak stealth nose cowl with OPEN exposed dual LED
    projector headlamps.
    - Every belly vertex stays y_pursuit >= 0.830 m at Pursuit +14 deg downward tuck (clearing
      B2 SteeringDamper ClampCollar y_max = 0.8185 m, UpperClamp, SteeringHead, AND B1 spine!).
    - Clears B2 Front_Shock_L/R ReservoirFin & HelicalCoil even at Cruise +-28 deg full bump!
    - Strictly |x| <= 0.098 m (<= 0.088 m ahead of z=0.68), z_max = 0.736 <= 0.740,
      y_max = 0.930 <= 0.940.
    """
    # Upper arched Bat-brow armor canopy sitting CLEANLY ABOVE the dual projector lenses
    brow_stations = [
        (
            0.526,
            [
                (0.0, 0.878),
                (0.056, 0.872),
                (0.094, 0.858),
                (0.098, 0.844),
                (0.086, 0.842),
                (0.050, 0.858),
                (0.0, 0.864),
                (-0.050, 0.858),
                (-0.086, 0.842),
                (-0.098, 0.844),
                (-0.094, 0.858),
                (-0.056, 0.872),
            ],
        ),
        (
            0.610,
            [
                (0.0, 0.922),
                (0.054, 0.916),
                (0.092, 0.902),
                (0.096, 0.888),
                (0.084, 0.888),
                (0.048, 0.904),
                (0.0, 0.910),
                (-0.048, 0.904),
                (-0.084, 0.888),
                (-0.096, 0.888),
                (-0.092, 0.902),
                (-0.054, 0.916),
            ],
        ),
        (
            0.692,
            [
                (0.0, 0.928),
                (0.046, 0.922),
                (0.084, 0.912),
                (0.088, 0.904),
                (0.076, 0.904),
                (0.042, 0.912),
                (0.0, 0.918),
                (-0.042, 0.912),
                (-0.076, 0.904),
                (-0.088, 0.904),
                (-0.084, 0.912),
                (-0.046, 0.922),
            ],
        ),
        # Pointed central Bat-beak brow overhang leaving twin predator headlamp bays wide open!
        (
            0.736,
            [
                (0.0, 0.914),
                (0.018, 0.911),
                (0.022, 0.904),
                (0.016, 0.898),
                (0.010, 0.900),
                (0.005, 0.902),
                (0.0, 0.903),
                (-0.005, 0.902),
                (-0.010, 0.900),
                (-0.016, 0.898),
                (-0.022, 0.904),
                (-0.018, 0.911),
            ],
        ),
    ]
    create_solid_loft(
        "Cowl_Nose_UpperBrow",
        [[(x, y, z) for (x, y) in pts] for (z, pts) in brow_stations],
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_cowl,
        coll=coll,
        bevel=0.0018,
    )

    # Central Bat-beak nasal divider blade separating the two predator headlamps (y >= 0.880!)
    create_extruded_profile_yz(
        "Cowl_Nose_CenterBeakBlade",
        points_zy=[
            (0.530, 0.874),
            (0.610, 0.924),
            (0.696, 0.926),
            (0.736, 0.908),
            (0.732, 0.886),
            (0.654, 0.878),
            (0.635, 0.906),
            (0.530, 0.862),
        ],
        x_center=0.0,
        x_thickness=0.016,
        mat="MAT_CARBON_MATTE",
        parent=jnt_cowl,
        coll=coll,
        bevel=0.0016,
    )

    # Raised optical bulkhead & electronics cradle cleanly above B2 damper & shock sweep
    lower_tray_stations = [
        (
            0.534,
            [
                (0.0, 0.866),
                (0.086, 0.858),
                (0.090, 0.844),
                (0.052, 0.840),
                (-0.052, 0.840),
                (-0.090, 0.844),
                (-0.086, 0.858),
            ],
        ),
        (
            0.595,
            [
                (0.0, 0.904),
                (0.084, 0.894),
                (0.088, 0.868),
                (0.050, 0.862),
                (-0.050, 0.862),
                (-0.088, 0.868),
                (-0.084, 0.894),
            ],
        ),
        (
            0.654,
            [
                (0.0, 0.912),
                (0.080, 0.904),
                (0.084, 0.880),
                (0.048, 0.878),
                (-0.048, 0.878),
                (-0.084, 0.880),
                (-0.080, 0.904),
            ],
        ),
    ]
    create_solid_loft(
        "Cowl_Nose_OpticsBulkhead",
        [[(x, y, z) for (x, y) in pts] for (z, pts) in lower_tray_stations],
        mat="MAT_CARBON_MATTE",
        parent=jnt_cowl,
        coll=coll,
        bevel=0.0018,
    )

    # Forward projector chin lip directly under the exposed lenses (y_cruise in [0.878, 0.888])
    chin_lip_stations = [
        (
            0.652,
            [
                (0.0, 0.885),
                (0.080, 0.886),
                (0.084, 0.880),
                (0.048, 0.878),
                (-0.048, 0.878),
                (-0.084, 0.880),
                (-0.080, 0.886),
            ],
        ),
        (
            0.706,
            [
                (0.0, 0.888),
                (0.064, 0.888),
                (0.068, 0.882),
                (0.036, 0.880),
                (-0.036, 0.880),
                (-0.068, 0.882),
                (-0.064, 0.888),
            ],
        ),
    ]
    create_solid_loft(
        "Cowl_Nose_LowerChinLip",
        [[(x, y, z) for (x, y) in pts] for (z, pts) in chin_lip_stations],
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_cowl,
        coll=coll,
        bevel=0.0014,
    )

    # Twin EXPOSED recessed predator-eye LED projector headlamps + sculpted outer cheek wings (L/R)
    for tag, s in (("L", 1.0), ("R", -1.0)):
        cheek_stations = [
            (
                0.534,
                [
                    (0.084, 0.862),
                    (0.098, 0.856),
                    (0.094, 0.842),
                    (0.082, 0.842),
                ],
            ),
            (
                0.610,
                [
                    (0.082, 0.904),
                    (0.096, 0.896),
                    (0.092, 0.870),
                    (0.080, 0.868),
                ],
            ),
            (
                0.696,
                [
                    (0.072, 0.914),
                    (0.086, 0.906),
                    (0.082, 0.882),
                    (0.070, 0.882),
                ],
            ),
        ]
        create_solid_loft(
            f"Cowl_Nose_SideCheek_{tag}",
            [_mirror_ring_x([(x, y, z) for (x, y) in pts], s) for (z, pts) in cheek_stations],
            mat="MAT_ARMOR_CERAMIC",
            parent=jnt_cowl,
            coll=coll,
            bevel=0.0016,
        )

        # Dual predator LED projector pod centered cleanly at y = 0.896 m (100% UNOBSTRUCTED!)
        px = s * 0.043
        py = 0.896
        pz_back = 0.652
        pz_front = 0.704

        create_tube_between(
            f"Light_HeadlampBezel_{tag}",
            (px, py + 0.001, pz_back),
            (px, py - 0.001, pz_front),
            outer_radius=0.0165,
            inner_radius=0.0130,
            mat="MAT_TITANIUM_MACHINED",
            segments=28,
            bevel=0.0010,
            parent=jnt_cowl,
            coll=coll,
        )
        create_tube_between(
            f"Light_HeadlampHalo_{tag}",
            (px, py - 0.0008, pz_front - 0.005),
            (px, py - 0.0012, pz_front - 0.0005),
            outer_radius=0.0129,
            inner_radius=0.0102,
            mat="MAT_EMISSIVE_HEADLIGHT",
            segments=28,
            bevel=0.0005,
            parent=jnt_cowl,
            coll=coll,
        )
        create_cylinder_between(
            f"Light_HeadlampCore_{tag}",
            (px, py + 0.0005, pz_back + 0.008),
            (px, py - 0.0005, pz_front - 0.009),
            radius=0.0098,
            mat="MAT_EMISSIVE_HEADLIGHT",
            segments=24,
            bevel=0.0006,
            parent=jnt_cowl,
            coll=coll,
        )
        create_convex_lens(
            f"Light_HeadlampLens_{tag}",
            center_gltf=(px, py - 0.0010, pz_front - 0.006),
            axis_gltf=(s * 0.04, -0.04, 0.998),
            radius=0.0104,
            bulge=0.0060,
            mat="MAT_OPTIC_LENS",
            parent=jnt_cowl,
            coll=coll,
            segments=24,
        )
        # Aggressive angled white-cyan LED DRL brow slash directly under upper hood lip!
        create_recessed_light_strip(
            f"Light_HeadlampDRL_{tag}",
            (s * 0.016, 0.916, 0.714),
            (s * 0.078, 0.914, 0.684),
            width=0.0048,
            depth=0.0036,
            normal_gltf=(s * 0.22, -0.06, 0.973),
            mat_emissive="MAT_EMISSIVE_HEADLIGHT",
            parent=jnt_cowl,
            coll=coll,
        )

        # Hollow concentric CNC titanium nose hinge eye & rising arm at |x| = 0.084 m
        # 11.0 mm wide inside 15.0 mm fixed clevis gap -> 2.0 mm axial clearance BOTH sides!
        # inner_radius = 0.0040 > fixed pin 0.0034 (+0.6 mm radial bearing clearance, ZERO overlap!)
        hx_n = s * 0.084
        create_tube_between(
            f"Cowl_Nose_HingeBoss_{tag}",
            (hx_n - 0.0055, hinge_pos[1], hinge_pos[2]),
            (hx_n + 0.0055, hinge_pos[1], hinge_pos[2]),
            outer_radius=0.0070,
            inner_radius=0.0040,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0008,
            parent=jnt_cowl,
            coll=coll,
        )
        # Rising arm starts cleanly outside the boss OD (z = 0.526) up into SideCheek / Bulkhead!
        create_faceted_prism(
            f"Cowl_Nose_HingeArm_{tag}",
            (hx_n, hinge_pos[1] + 0.003, hinge_pos[2] + 0.006),
            (hx_n, 0.858, 0.562),
            width=0.0095,
            height=0.010,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_cowl,
            coll=coll,
            bevel=0.0009,
        )
        # Exact surface-seated hex bolt on upper brow cheek (1.2 mm flush embed!)
        nb_pos, nb_nrm = _interp_z_station_face(brow_stations, 0.570, 1, 2, 0.50, side=s, embed=0.0012)
        create_hex_bolt(
            f"Bolt_NoseCowl_{tag}",
            nb_pos,
            normal_gltf=nb_nrm,
            radius=0.0044,
            height=0.0034,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_cowl,
            coll=coll,
        )


# ---------------------------------------------------------------------------
# Subsystem 3: Dorsal Grapple Armor Hatch (JNT_GRAPPLE_HATCH at [0, 0.83, 0.34])
# ---------------------------------------------------------------------------


def _build_grapple_hatch(
    jnt_hatch: bpy.types.Object,
    hinge_pos: Sequence[float],
    coll: bpy.types.Collection,
) -> None:
    """Build flush faceted stealth dorsal hatch covering z in [0.346, 0.498], |x| <= 0.084,
    underside strictly y >= 0.832 m, with twin non-colliding hollow concentric CNC hinge eyes.
    """
    hatch_stations = [
        (
            0.346,
            [
                (0.0, 0.850),
                (0.052, 0.846),
                (0.083, 0.838),
                (0.083, 0.832),
                (-0.083, 0.832),
                (-0.083, 0.838),
                (-0.052, 0.846),
            ],
        ),
        (
            0.422,
            [
                (0.0, 0.856),
                (0.054, 0.851),
                (0.084, 0.841),
                (0.084, 0.833),
                (-0.084, 0.833),
                (-0.084, 0.841),
                (-0.054, 0.851),
            ],
        ),
        (
            0.498,
            [
                (0.0, 0.852),
                (0.050, 0.848),
                (0.082, 0.839),
                (0.082, 0.832),
                (-0.082, 0.832),
                (-0.082, 0.839),
                (-0.050, 0.848),
            ],
        ),
    ]
    create_solid_loft(
        "Hatch_Grapple_Shell",
        [[(x, y, z) for (x, y) in pts] for (z, pts) in hatch_stations],
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_hatch,
        coll=coll,
        bevel=0.0018,
    )

    create_box(
        "Hatch_Grapple_InnerStiffener",
        size_gltf=(0.142, 0.005, 0.128),
        center_gltf=(0.0, 0.8345, 0.422),
        mat="MAT_CARBON_MATTE",
        parent=jnt_hatch,
        coll=coll,
        bevel=0.0008,
    )
    create_recessed_light_strip(
        "Hatch_Grapple_StatusLED",
        (0.0, 0.854, 0.376),
        (0.0, 0.854, 0.468),
        width=0.005,
        depth=0.0025,
        normal_gltf=(0.0, 1.0, 0.0),
        mat_emissive="MAT_EMISSIVE_CYAN",
        parent=jnt_hatch,
        coll=coll,
    )

    for tag, s in (("L", 1.0), ("R", -1.0)):
        hx = s * 0.058
        # Hollow concentric bearing eye: 11.0 mm wide inside 16.0 mm fixed clevis gap
        # -> 2.5 mm axial clearance on BOTH sides & +0.6 mm radial pin clearance (R5 P0-3)!
        create_tube_between(
            f"Hatch_Grapple_HingeEye_{tag}",
            (hx - 0.0055, hinge_pos[1], hinge_pos[2]),
            (hx + 0.0055, hinge_pos[1], hinge_pos[2]),
            outer_radius=0.0075,
            inner_radius=0.0042,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0008,
            parent=jnt_hatch,
            coll=coll,
        )
        # Arm starts cleanly outside eye OD (z = 0.3465) and sweeps into Hatch_Grapple_Shell
        create_faceted_prism(
            f"Hatch_Grapple_HingeArm_{tag}",
            (hx, hinge_pos[1] + 0.004, hinge_pos[2] + 0.0065),
            (hx, 0.838, 0.386),
            width=0.0095,
            height=0.0075,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_hatch,
            coll=coll,
            bevel=0.0008,
        )
        hb_pos, hb_nrm = _interp_z_station_face(hatch_stations, 0.365, 1, 2, 0.25, side=s, embed=0.0012)
        create_hex_bolt(
            f"Bolt_GrappleHatch_{tag}",
            hb_pos,
            normal_gltf=hb_nrm,
            radius=0.0042,
            height=0.0032,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_hatch,
            coll=coll,
        )


# ---------------------------------------------------------------------------
# Subsystem 4 & 5: Sculpted Trimmed Gullwing Weapon-Bay Doors (JNT_BAY_DOOR_L/R)
# ---------------------------------------------------------------------------


def _build_weapon_bay_door(
    jnt_door: bpy.types.Object,
    hinge_pos: Sequence[float],
    side: float,
    coll: bpy.types.Collection,
) -> None:
    """Build sculpted angular ballistic gullwing weapon-bay door:
    - Rear edge strictly z >= 0.382 m (+8.3 mm clear of B4 handlebars/lever guards at Combat
      +-15 deg steer, across 0 deg -> 61.2 deg -> 72 deg -> 75 deg!) (R5 P0-4).
    - Bottom lip strictly |x| >= 0.328 m (+11 mm outboard of B6 Guideway_BaseBed/Pillow/Bolts!).
    - Inner cavity wall |x| >= 0.348 m, roof y >= 0.742 m (accommodates B6 Phase 4 cannon CL
      shifted up to |x| = 0.305 m / max |x| = 0.335 m with >= 13 mm clearance!).
    - Sleek F-22 swept forward top-inboard chevron (|x| = 0.252 -> 0.308 across z = 0.555..0.646)
      and FrontCap z in [0.646, 0.653 m] (<= 0.654 m) lifting open front corner to y_rot >= 0.844 m,
      clearing B2 Front_Swingarm_SwanNeckSpar & TitaniumRib at Combat +15 deg steer by +28 mm!
    - Twin non-colliding hollow concentric hinges at z = 0.402 & z = 0.478 with outboard truss
      gussets (|x| >= 0.222 m) clearing fixed BayServoCollar (|x| <= 0.215 m) by +7 mm!
    """
    tag = "L" if side > 0.0 else "R"

    door_stations = [
        # Trimmed rear edge z = 0.382 m (+8.3 mm clear of B4 handlebars at +-15 deg steer!)
        (
            0.382,
            [
                (0.252, 0.752),
                (0.336, 0.747),
                (0.362, 0.710),
                (0.369, 0.668),
                (0.360, 0.620),
                (0.354, 0.598),
                (0.346, 0.598),
                # Open bottom inner cavity (strictly |x| >= 0.346 low, >= 0.348 side, y >= 0.742 roof!)
                (0.346, 0.610),
                (0.348, 0.632),
                (0.348, 0.704),
                (0.332, 0.742),
                (0.252, 0.742),
            ],
        ),
        # Mid-front muscular stealth chine peak z = 0.485 m
        (
            0.485,
            [
                (0.252, 0.753),
                (0.340, 0.747),
                (0.366, 0.708),
                (0.370, 0.666),
                (0.360, 0.618),
                (0.354, 0.598),
                (0.346, 0.598),
                (0.346, 0.610),
                (0.350, 0.632),
                (0.350, 0.704),
                (0.334, 0.742),
                (0.252, 0.742),
            ],
        ),
        # Start of F-22 swept top-inboard chevron taper z = 0.555 m
        (
            0.555,
            [
                (0.252, 0.752),
                (0.338, 0.746),
                (0.364, 0.706),
                (0.368, 0.666),
                (0.358, 0.618),
                (0.354, 0.598),
                (0.346, 0.598),
                (0.346, 0.610),
                (0.350, 0.632),
                (0.350, 0.702),
                (0.334, 0.742),
                (0.252, 0.742),
            ],
        ),
        # Front bezel junction z = 0.646 m (top-inboard swept to |x| = 0.308 -> y_rot >= 0.844 m @ 72 deg!)
        (
            0.646,
            [
                (0.324, 0.749),
                (0.338, 0.743),
                (0.360, 0.700),
                (0.364, 0.662),
                (0.354, 0.618),
                (0.352, 0.600),
                (0.346, 0.600),
                (0.346, 0.610),
                (0.348, 0.634),
                (0.348, 0.698),
                (0.334, 0.742),
                (0.324, 0.742),
            ],
        ),
    ]
    create_solid_loft(
        f"BayDoor_OuterShell_{tag}",
        [_mirror_ring_x([(x, y, z) for (x, y) in pts], side) for (z, pts) in door_stations],
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_door,
        coll=coll,
        bevel=0.0020,
    )

    # Shark-nose stealth armored front muzzle shutter cap: strictly z in [0.646, 0.653 m] (<= 0.654 m!)
    front_cap_stations = [
        (
            0.646,
            [
                (0.324, 0.749),
                (0.338, 0.743),
                (0.360, 0.700),
                (0.364, 0.662),
                (0.354, 0.618),
                (0.352, 0.600),
                (0.346, 0.600),
                (0.346, 0.680),
            ],
        ),
        (
            0.653,
            [
                (0.326, 0.743),
                (0.334, 0.737),
                (0.352, 0.698),
                (0.356, 0.662),
                (0.348, 0.622),
                (0.348, 0.606),
                (0.346, 0.606),
                (0.346, 0.680),
            ],
        ),
    ]
    create_solid_loft(
        f"BayDoor_FrontCap_{tag}",
        [_mirror_ring_x([(x, y, z) for (x, y) in pts], side) for (z, pts) in front_cap_stations],
        mat="MAT_CARBON_MATTE",
        parent=jnt_door,
        coll=coll,
        bevel=0.0014,
    )

    # Sculpted angular carbon flank armor plate strictly z in [0.396, 0.620], |x| <= 0.373 (<= 0.375 spec!)
    applique_stations = [
        (
            0.396,
            [
                (0.362, 0.696),
                (0.372, 0.668),
                (0.362, 0.634),
                (0.354, 0.640),
                (0.360, 0.668),
                (0.356, 0.690),
            ],
        ),
        (
            0.505,
            [
                (0.366, 0.698),
                (0.373, 0.666),
                (0.364, 0.632),
                (0.356, 0.638),
                (0.362, 0.666),
                (0.358, 0.692),
            ],
        ),
        (
            0.620,
            [
                (0.358, 0.692),
                (0.366, 0.664),
                (0.356, 0.636),
                (0.350, 0.642),
                (0.356, 0.664),
                (0.352, 0.688),
            ],
        ),
    ]
    create_solid_loft(
        f"BayDoor_FlankApplique_{tag}",
        [_mirror_ring_x([(x, y, z) for (x, y) in pts], side) for (z, pts) in applique_stations],
        mat="MAT_CARBON_MATTE",
        parent=jnt_door,
        coll=coll,
        bevel=0.0014,
    )

    # Front muzzle shutter titanium reinforcement bar seated flush onto FrontCap (z <= 0.6535)
    create_faceted_prism(
        f"BayDoor_FrontLockBar_{tag}",
        (side * 0.334, 0.622, 0.651),
        (side * 0.334, 0.718, 0.651),
        width=0.011,
        height=0.0045,
        up_hint_gltf=(0.0, 0.0, 1.0),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_door,
        coll=coll,
        bevel=0.0007,
    )

    # 2 Internal CNC stiffening ribs inside trimmed cavity (z = 0.440 & 0.565, strictly |x| >= 0.349!)
    for ri, rz in enumerate((0.440, 0.565)):
        create_faceted_prism(
            f"BayDoor_InnerRoofRib_{tag}_{ri}",
            (side * 0.262, 0.745, rz),
            (side * 0.338, 0.743, rz),
            width=0.010,
            height=0.0055,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_door,
            coll=coll,
            bevel=0.0007,
        )
        create_faceted_prism(
            f"BayDoor_InnerSideRib_{tag}_{ri}",
            (side * 0.353, 0.702, rz),
            (side * 0.353, 0.634, rz),
            width=0.010,
            height=0.0055,
            up_hint_gltf=(side, 0.0, 0.0),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_door,
            coll=coll,
            bevel=0.0007,
        )

    # Recessed cyan telemetry groove along upper bevel + amber front cheek beacon (exact surface seat!)
    bd1, bdn = _interp_z_station_face(door_stations, 0.405, 1, 2, 0.55, side=side, embed=0.0008)
    bd2, _ = _interp_z_station_face(door_stations, 0.595, 1, 2, 0.55, side=side, embed=0.0008)
    create_recessed_light_strip(
        f"BayDoor_DiagStrip_{tag}",
        bd1,
        bd2,
        width=0.0052,
        depth=0.0032,
        normal_gltf=bdn,
        mat_emissive="MAT_EMISSIVE_CYAN",
        parent=jnt_door,
        coll=coll,
    )
    bb1, bbn = _interp_z_station_face(door_stations, 0.580, 3, 4, 0.80, side=side, embed=0.0008)
    bb2, _ = _interp_z_station_face(door_stations, 0.632, 3, 4, 0.80, side=side, embed=0.0008)
    create_recessed_light_strip(
        f"BayDoor_Beacon_{tag}",
        bb1,
        bb2,
        width=0.0062,
        depth=0.0032,
        normal_gltf=bbn,
        mat_emissive="MAT_EMISSIVE_AMBER",
        parent=jnt_door,
        coll=coll,
    )

    # Exact surface-seated hex bolts on BayDoor top & front shutter
    for bi, (zq, ia, ib, fr) in enumerate(
        [
            (0.415, 0, 1, 0.32),
            (0.515, 0, 1, 0.32),
        ]
    ):
        b_pos, b_nrm = _interp_z_station_face(door_stations, zq, ia, ib, fr, side=side, embed=0.0012)
        create_hex_bolt(
            f"Bolt_BayDoor_{tag}_{bi}",
            b_pos,
            normal_gltf=b_nrm,
            radius=0.0044,
            height=0.0034,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_door,
            coll=coll,
        )
    for bi, (bx, by) in enumerate([(0.334, 0.722), (0.338, 0.620)]):
        create_hex_bolt(
            f"Bolt_BayDoor_{tag}_{bi + 2}",
            (side * bx, by, 0.6500),
            normal_gltf=(0.0, 0.0, 1.0),
            radius=0.0042,
            height=0.0032,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_door,
            coll=coll,
        )

    # TWO Visible CNC Dual-Link Gooseneck Hinge Arms at z = 0.402 & z = 0.478 (R5 P0-3 & P0-4):
    # - Hollow concentric HingeBoss (14.0 mm wide inside 18.0 mm fixed clevis -> 2.0 mm axial gap,
    #   inner_radius 0.0055 > fixed pin 0.0048 -> +0.7 mm radial bearing clearance!)
    # - Secondary truss link strictly outboard of |x| >= 0.222 m (+7 mm clear of BayServoCollar 0.215!)
    # - Zero duplicate HingeShaft!
    hx, hy, hz = hinge_pos[0], hinge_pos[1], hinge_pos[2]
    for arm_tag, dz in (("Front", 0.038), ("Rear", -0.038)):
        az = hz + dz
        create_tube_between(
            f"BayDoor_HingeBoss_{tag}_{arm_tag}",
            (hx, hy, az - 0.0070),
            (hx, hy, az + 0.0070),
            outer_radius=0.0110,
            inner_radius=0.0055,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0009,
            parent=jnt_door,
            coll=coll,
        )
        # Main arm starts cleanly outside boss OD at |x| = 0.210 -> into door roof at |x| = 0.278
        create_faceted_prism(
            f"BayDoor_HingeArmMain_{tag}_{arm_tag}",
            (hx + side * 0.010, hy, az),
            (side * 0.278, 0.747, az),
            width=0.012,
            height=0.010,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_door,
            coll=coll,
            bevel=0.0010,
        )
        # Triangulated outboard gusset strut strictly |x| >= 0.224 m (+9 mm clear of ServoCollar!)
        sec_z = az - math.copysign(0.018, dz)
        create_faceted_prism(
            f"BayDoor_HingeArmLink_{tag}_{arm_tag}",
            (side * 0.224, 0.743, az),
            (side * 0.268, 0.747, sec_z),
            width=0.0085,
            height=0.0075,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            parent=jnt_door,
            coll=coll,
            bevel=0.0008,
        )

    create_faceted_prism(
        f"BayDoor_HingeBridgeBar_{tag}",
        (side * 0.264, 0.747, hz - 0.044),
        (side * 0.264, 0.747, hz + 0.044),
        width=0.013,
        height=0.0085,
        up_hint_gltf=(0.0, 1.0, 0.0),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_door,
        coll=coll,
        bevel=0.0009,
    )


# ---------------------------------------------------------------------------
# Subsystem 6 & 7: Left & Right Active Aero Flaps / Air-Brakes (JNT_AERO_FLAP_L/R)
# ---------------------------------------------------------------------------


def _build_aero_flap(
    jnt_flap: bpy.types.Object,
    hinge_pos: Sequence[float],
    side: float,
    coll: bpy.types.Collection,
) -> None:
    """Build sculpted carbon-ceramic active rear aero winglet / air-brake flap
    spanning |x| in [0.244, 0.366], z in [-0.456, -0.196] (recessed behind fixed clevis ear
    z_min = -0.192 m!), driven directly via coaxial rotary servo + hollow concentric hinge boss
    (zero duplicate HingePin, zero orphaned ActuatorHorn/ClevisPin: R5 P0-3 & P1-3!).
    """
    tag = "L" if side > 0.0 else "R"
    hx, hy, hz = hinge_pos[0], hinge_pos[1], hinge_pos[2]

    foil_stations_x = [
        (
            0.246,
            [
                (-0.198, 0.665),
                (-0.242, 0.674),
                (-0.344, 0.671),
                (-0.456, 0.660),
                (-0.456, 0.654),
                (-0.344, 0.656),
                (-0.242, 0.655),
                (-0.198, 0.656),
            ],
        ),
        (
            0.298,
            [
                (-0.214, 0.668),
                (-0.262, 0.677),
                (-0.358, 0.674),
                (-0.448, 0.664),
                (-0.448, 0.658),
                (-0.358, 0.660),
                (-0.262, 0.660),
                (-0.214, 0.659),
            ],
        ),
        (
            0.348,
            [
                (-0.250, 0.673),
                (-0.294, 0.680),
                (-0.372, 0.678),
                (-0.436, 0.669),
                (-0.436, 0.664),
                (-0.372, 0.667),
                (-0.294, 0.666),
                (-0.250, 0.665),
            ],
        ),
        (
            0.366,
            [
                (-0.274, 0.678),
                (-0.312, 0.684),
                (-0.376, 0.682),
                (-0.424, 0.674),
                (-0.424, 0.670),
                (-0.376, 0.673),
                (-0.312, 0.672),
                (-0.274, 0.672),
            ],
        ),
    ]
    create_solid_loft(
        f"AeroFlap_Wing_{tag}",
        [_mirror_ring_x([(x, y, z) for (z, y) in pts], side) for (x, pts) in foil_stations_x],
        mat="MAT_CARBON_MATTE",
        parent=jnt_flap,
        coll=coll,
        bevel=0.0015,
    )

    cap_stations_x = [
        (
            0.254,
            [
                (-0.204, 0.672),
                (-0.248, 0.680),
                (-0.328, 0.678),
                (-0.328, 0.671),
                (-0.248, 0.673),
                (-0.204, 0.666),
            ],
        ),
        (
            0.342,
            [
                (-0.252, 0.678),
                (-0.296, 0.685),
                (-0.356, 0.683),
                (-0.356, 0.677),
                (-0.296, 0.679),
                (-0.252, 0.673),
            ],
        ),
    ]
    create_solid_loft(
        f"AeroFlap_ArmorCap_{tag}",
        [_mirror_ring_x([(x, y, z) for (z, y) in pts], side) for (x, pts) in cap_stations_x],
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_flap,
        coll=coll,
        bevel=0.0014,
    )

    create_extruded_profile_yz(
        f"AeroFlap_WingletTip_{tag}",
        points_zy=[
            (-0.272, 0.672),
            (-0.330, 0.706),
            (-0.422, 0.702),
            (-0.428, 0.670),
            (-0.340, 0.666),
        ],
        x_center=side * 0.367,
        x_thickness=0.007,
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_flap,
        coll=coll,
        bevel=0.0011,
    )

    create_recessed_light_strip(
        f"AeroFlap_BrakeLED_{tag}",
        (side * 0.258, 0.659, -0.453),
        (side * 0.358, 0.672, -0.429),
        width=0.0062,
        depth=0.0038,
        normal_gltf=(0.0, 0.28, -0.96),
        mat_emissive="MAT_EMISSIVE_AMBER",
        parent=jnt_flap,
        coll=coll,
    )

    # Hollow concentric CNC hinge boss strictly inside fixed clevis gap |x| in [0.232, 0.248]:
    # Spans |x| in [0.2338, 0.2462] (1.8 mm axial clearance to BOTH fixed ears!),
    # inner_radius = 0.0052 > fixed PivotPin 0.0046 (+0.6 mm radial bearing clearance!)
    create_tube_between(
        f"AeroFlap_HingeBoss_{tag}",
        (hx - side * 0.0062, hy, hz),
        (hx + side * 0.0062, hy, hz),
        outer_radius=0.0110,
        inner_radius=0.0052,
        mat="MAT_TITANIUM_MACHINED",
        segments=20,
        bevel=0.0009,
        parent=jnt_flap,
        coll=coll,
    )
    # Slim CNC titanium yoke arm spanning strictly within |x| in [0.2345, 0.2455] out past EarBoss
    # OD (r > 0.012 m) then sweeping cleanly into AeroFlap_Wing root!
    create_faceted_prism(
        f"AeroFlap_HingeYoke_{tag}",
        (hx, hy, hz - 0.010),
        (side * 0.256, hy + 0.001, hz - 0.036),
        width=0.010,
        height=0.011,
        up_hint_gltf=(0.0, 1.0, 0.0),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_flap,
        coll=coll,
        bevel=0.0009,
    )

    # Exact surface-seated fasteners on ArmorCap (1.2 mm flush embed!)
    for bi, (xq, fr) in enumerate([(0.278, 0.45), (0.320, 0.50)]):
        af_pos, af_nrm = _interp_x_station_face(cap_stations_x, xq, 1, 2, fr, side=side, embed=0.0012)
        create_hex_bolt(
            f"Bolt_AeroFlap_{tag}_{bi}",
            af_pos,
            normal_gltf=af_nrm,
            radius=0.0040,
            height=0.0030,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_flap,
            coll=coll,
        )


# ---------------------------------------------------------------------------
# Subsystem 8 & 9: Left & Right 4-Vane Linked Side Radiator Louvers
# ---------------------------------------------------------------------------


def _build_radiator_louver_bank(
    jnt_louver: bpy.types.Object,
    hinge_pos: Sequence[float],
    side: float,
    coll: bpy.types.Collection,
) -> None:
    """Build 4-vane linked armored side radiator shutter assembly rotating 0-35 deg
    around vertical Y-axis at [+-0.29, 0.46, 0.08] (trailing edge swings outward +-X).
    All moving louver frame/ears stay strictly inside y in [0.375, 0.545 m] (+3.0 mm axial gap
    to fixed bearing tubes [0.356, 0.372] / [0.548, 0.564] & duct rails!) and z_max <= 0.089 m
    (+6.0..15.0 mm clear behind Armor_RadIntakeCowl z >= 0.095 m across 0..35 deg!) (R5 P0-3).
    """
    tag = "L" if side > 0.0 else "R"
    hx, hy, hz = hinge_pos[0], hinge_pos[1], hinge_pos[2]

    # Hardened chrome pivot shaft running concentrically inside fixed bearing tubes (r=0.0046 < r_in=0.0054)
    create_cylinder_between(
        f"RadLouver_HingeShaft_{tag}",
        (hx, hy - 0.106, hz),
        (hx, hy + 0.106, hz),
        radius=0.0046,
        mat="MAT_STEEL_CHROME_ROD",
        segments=20,
        bevel=0.0007,
        parent=jnt_louver,
        coll=coll,
    )
    # Leading spine strictly y in [0.384, 0.536], z_max <= 0.080 (+15 mm clear of intake cowl!)
    create_faceted_prism(
        f"RadLouver_LeadingSpine_{tag}",
        (hx + side * 0.004, hy - 0.076, hz - 0.006),
        (hx + side * 0.004, hy + 0.076, hz - 0.006),
        width=0.012,
        height=0.014,
        up_hint_gltf=(side, 0.0, 0.0),
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_louver,
        coll=coll,
        bevel=0.0012,
    )
    # Moving hinge ears strictly y in [0.534, 0.545] and [0.375, 0.386] (+3.0 mm clear of fixed tubes!)
    for v_tag, vy in (("Top", hy + 0.0795), ("Bot", hy - 0.0795)):
        create_cylinder_between(
            f"RadLouver_HingeEar_{tag}_{v_tag}",
            (hx, vy - 0.0055, hz),
            (hx, vy + 0.0055, hz),
            radius=0.0088,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0009,
            parent=jnt_louver,
            coll=coll,
        )

    # Top/Bot frame rails strictly y in [0.535, 0.545] and [0.375, 0.385] (+3.0 mm clear of duct rails!)
    for v_tag, vy in (("Top", hy + 0.080), ("Bot", hy - 0.080)):
        create_faceted_prism(
            f"RadLouver_FrameRail_{tag}_{v_tag}",
            (hx + side * 0.004, vy, hz - 0.006),
            (hx + side * 0.002, vy, hz - 0.136),
            width=0.012,
            height=0.010,
            up_hint_gltf=(0.0, 1.0, 0.0),
            mat="MAT_ARMOR_CERAMIC",
            parent=jnt_louver,
            coll=coll,
            bevel=0.0010,
        )

    create_faceted_prism(
        f"RadLouver_TrailingLip_{tag}",
        (hx + side * 0.002, hy - 0.084, hz - 0.136),
        (hx + side * 0.002, hy + 0.084, hz - 0.136),
        width=0.011,
        height=0.012,
        up_hint_gltf=(side, 0.0, 0.0),
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_louver,
        coll=coll,
        bevel=0.0010,
    )

    vane_ys = (hy - 0.056, hy - 0.019, hy + 0.019, hy + 0.056)
    for vi, vy in enumerate(vane_ys):
        vane_stations = [
            (
                hz - 0.012,
                [
                    (hx - side * 0.005, vy + 0.013),
                    (hx + side * 0.010, vy + 0.010),
                    (hx + side * 0.012, vy - 0.011),
                    (hx - side * 0.003, vy - 0.014),
                ],
            ),
            (
                hz - 0.074,
                [
                    (hx - side * 0.003, vy + 0.015),
                    (hx + side * 0.014, vy + 0.011),
                    (hx + side * 0.015, vy - 0.010),
                    (hx - side * 0.001, vy - 0.013),
                ],
            ),
            (
                hz - 0.130,
                [
                    (hx - side * 0.007, vy + 0.012),
                    (hx + side * 0.008, vy + 0.009),
                    (hx + side * 0.009, vy - 0.011),
                    (hx - side * 0.006, vy - 0.013),
                ],
            ),
        ]
        rings_vane = []
        for vz, pts in vane_stations:
            ring_3d = [[float(px), float(py), float(vz)] for (px, py) in pts]
            if side < 0.0:
                ring_3d = list(reversed(ring_3d))
            rings_vane.append(ring_3d)
        create_solid_loft(
            f"RadLouver_Vane_{tag}_{vi}",
            rings_vane,
            mat="MAT_CARBON_MATTE",
            parent=jnt_louver,
            coll=coll,
            bevel=0.0011,
        )
        create_cylinder_between(
            f"RadLouver_VanePin_{tag}_{vi}",
            (hx - side * 0.012, vy, hz - 0.118),
            (hx + side * 0.006, vy, hz - 0.118),
            radius=0.0030,
            mat="MAT_FASTENER_STEEL",
            segments=12,
            bevel=0.0005,
            parent=jnt_louver,
            coll=coll,
        )

    create_faceted_prism(
        f"RadLouver_SyncBar_{tag}",
        (hx - side * 0.010, hy - 0.068, hz - 0.118),
        (hx - side * 0.010, hy + 0.068, hz - 0.118),
        width=0.0065,
        height=0.0085,
        up_hint_gltf=(side, 0.0, 0.0),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_louver,
        coll=coll,
        bevel=0.0007,
    )
    create_recessed_light_strip(
        f"RadLouver_ThermalLED_{tag}",
        (hx + side * 0.0105, hy - 0.048, hz - 0.006),
        (hx + side * 0.0105, hy + 0.048, hz - 0.006),
        width=0.0038,
        depth=0.0024,
        normal_gltf=(side, 0.0, 0.0),
        mat_emissive="MAT_EMISSIVE_CYAN",
        parent=jnt_louver,
        coll=coll,
    )


# ---------------------------------------------------------------------------
# Automated Geometric Compliance & Clearance Self-Audit (Expanded R5 P2-1)
# ---------------------------------------------------------------------------


def _audit_geometry(root: bpy.types.Object) -> None:
    """Verify every critical datum, envelope, mode-transformed clearance, and mesh quality gate."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    all_objs = collect_hierarchy([root])

    def _verts_by_parent(parent_name: str) -> list[tuple[str, float, float, float]]:
        pts: list[tuple[str, float, float, float]] = []
        for obj in all_objs:
            if obj.type != "MESH" or (obj.parent and obj.parent.name != parent_name):
                continue
            eval_obj = obj.evaluated_get(depsgraph)
            mesh = eval_obj.to_mesh()
            if mesh is None:
                continue
            mw = eval_obj.matrix_world
            for v in mesh.vertices:
                g = blender_to_gltf_pos(mw @ v.co)
                pts.append((obj.name, g[0], g[1], g[2]))
            eval_obj.to_mesh_clear()
        return pts

    # 0. Zero degenerate triangles across ALL evaluated B5 meshes (R5 P1-2)
    degen_tris = 0
    for obj in all_objs:
        if obj.type != "MESH":
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        if mesh is None:
            continue
        mesh.calc_loop_triangles()
        verts = mesh.vertices
        for tri in mesh.loop_triangles:
            v0, v1, v2 = verts[tri.vertices[0]].co, verts[tri.vertices[1]].co, verts[tri.vertices[2]].co
            if (v1 - v0).cross(v2 - v0).length * 0.5 < 1e-10:
                degen_tris += 1
        eval_obj.to_mesh_clear()
    assert degen_tris == 0, f"Found {degen_tris} degenerate zero-area triangles in B5!"

    # 1. Nose cowl: |x| <= 0.120 ahead of z=0.68, z <= 0.740, y <= 0.940, AND Pursuit +14 deg >= 0.812!
    nose_pts = _verts_by_parent("JNT_COWL_NOSE")
    nose_max_z = max(p[3] for p in nose_pts)
    nose_max_y = max(p[2] for p in nose_pts)
    nose_max_x_fwd = max((abs(p[1]) for p in nose_pts if p[3] > 0.68), default=0.0)
    assert nose_max_z <= 0.7401, f"Nose cowl z={nose_max_z:.4f} > 0.740"
    assert nose_max_y <= 0.9401, f"Nose cowl y={nose_max_y:.4f} > 0.940"
    assert nose_max_x_fwd <= 0.1201, f"Nose cowl |x|={nose_max_x_fwd:.4f} > 0.120 ahead of z=0.68"

    # Pursuit +14 deg downward pitch around [0, 0.82, 0.52]
    rad14 = math.radians(14.0)
    c14, s14 = math.cos(rad14), math.sin(rad14)
    nose_pursuit_belly = [
        0.82 + (py - 0.82) * c14 - (pz - 0.52) * s14
        for (nm, px, py, pz) in nose_pts
        if ("HingeBoss" not in nm and "HingeArm" not in nm) and (0.50 <= pz <= 0.74)
    ]
    nose_pursuit_min_y = min(nose_pursuit_belly)
    assert (
        nose_pursuit_min_y >= 0.820
    ), f"Nose cowl Pursuit +14 deg belly y={nose_pursuit_min_y:.4f} < 0.820 (must clear B2 damper 0.8185!)"

    # 2. Grapple hatch: y >= 0.830 (shell), |x| <= 0.085, z <= 0.502
    hatch_pts = _verts_by_parent("JNT_GRAPPLE_HATCH")
    hatch_max_x = max(abs(p[1]) for p in hatch_pts)
    hatch_shell_min_y = min(p[2] for p in hatch_pts if p[3] >= 0.346 and "Hinge" not in p[0])
    assert hatch_max_x <= 0.0855, f"Grapple hatch |x|={hatch_max_x:.4f} > 0.085"
    assert hatch_shell_min_y >= 0.830, f"Grapple hatch inner y={hatch_shell_min_y:.4f} < 0.830"

    # 3. Weapon-bay door L: trimmed z >= 0.382 (B4 handlebars!), FrontCap z <= 0.654,
    #    bottom lip |x| >= 0.322 (B6 guideway!), clears stowed & deployed cannon + B2 SwanNeckSpar!
    door_pts = _verts_by_parent("JNT_BAY_DOOR_L")
    door_shell_min_z = min(p[3] for p in door_pts if "Hinge" not in p[0])
    door_max_z = max(p[3] for p in door_pts)
    door_low_min_x = min(p[1] for p in door_pts if p[2] < 0.735 and "Hinge" not in p[0])
    assert door_shell_min_z >= 0.3815, f"BayDoor rear edge z={door_shell_min_z:.4f} < 0.382 (hits B4 HB!)"
    assert door_max_z <= 0.6545, f"BayDoor front edge z={door_max_z:.4f} > 0.654"
    assert door_low_min_x >= 0.322, f"BayDoor lower wall |x|={door_low_min_x:.4f} < 0.322 (hits B6 rail!)"

    stowed_penetrations = [
        p
        for p in door_pts
        if ("Hinge" not in p[0])
        and (0.231 < p[1] < 0.344)
        and (0.602 < p[2] < 0.740)
        and (0.240 < p[3] < 0.645)
    ]
    assert (
        len(stowed_penetrations) == 0
    ), f"Bay door L encroaches stowed cannon/guideway buffer: {len(stowed_penetrations)} verts"

    hx, hy = 0.20, 0.74
    for deg in (61.2, 72.0):
        rad = math.radians(deg)
        c, sn = math.cos(rad), math.sin(rad)
        hits = 0
        for nm, px, py, pz in door_pts:
            if pz < 0.38:
                continue
            rx = hx + (px - hx) * c - (py - hy) * sn
            ry = hy + (px - hx) * sn + (py - hy) * c
            if (0.235 < rx < 0.340) and (0.615 < ry < 0.735):
                hits += 1
        assert hits == 0, f"Bay door L hits deployed cannon corridor at {deg} deg ({hits} verts)"

    # 4. Fixed armor checks (lower prow z <= 0.560, y >= 0.240, TailCrest |x| >= 0.082, CrossBridge y in [0.629, 0.646])
    fixed_pts = _verts_by_parent("JNT_ARMOR_ATTACH")
    low_max_z = max((p[3] for p in fixed_pts if p[2] < 0.48), default=0.0)
    min_y_all = min(p[2] for p in fixed_pts)
    tail_fin_min_x = min(abs(p[1]) for p in fixed_pts if "Armor_TailCrestFin" in p[0])
    bridge_ys = [p[2] for p in fixed_pts if p[0] in ("Armor_TailCrossBridge", "Light_Taillight_Center_Bezel")]
    assert low_max_z <= 0.5601, f"Lower armor z={low_max_z:.4f} > 0.560 below y=0.48"
    assert min_y_all >= 0.240, f"Lower armor y={min_y_all:.4f} < 0.240"
    assert tail_fin_min_x >= 0.0815, f"TailCrestFin inner |x|={tail_fin_min_x:.4f} < 0.082 (hits B3 reservoir!)"
    assert min(bridge_ys) >= 0.628 and max(bridge_ys) <= 0.646, (
        f"TailCrossBridge y=[{min(bridge_ys):.4f}, {max(bridge_ys):.4f}] outside [0.628, 0.646]"
    )

    print(
        f"[B5 AUDIT PASS] degen_tris={degen_tris}, nose_max_z={nose_max_z:.4f}m, "
        f"nose_pursuit_min_y={nose_pursuit_min_y:.4f}m, bay_z=[{door_shell_min_z:.4f},{door_max_z:.4f}]m, "
        f"bay_low_x={door_low_min_x:.4f}m, tail_slot_x={tail_fin_min_x:.4f}m, "
        f"bridge_y=[{min(bridge_ys):.4f},{max(bridge_ys):.4f}]m, low_max_z={low_max_z:.4f}m, min_y={min_y_all:.4f}m"
    )


# ---------------------------------------------------------------------------
# Public Entrypoint: build() & Standalone Export + Review Sheet
# ---------------------------------------------------------------------------


def build(clear: bool = False) -> bpy.types.Object:
    """Build the complete B5 Armored Stealth Cowling, Active Aero & Lighting assembly.
    Returns the root Empty `JNT_ARMOR_ATTACH`.
    """
    if clear:
        clear_scene()

    datums_doc = load_datums()
    trans_doc = load_transformation_spec()
    datums: dict[str, list[float]] = datums_doc["datums"]
    joints_spec: dict[str, dict] = trans_doc["joints"]

    coll = ensure_collection("B5_ArmorAero")

    def spawn_joint(name: str, parent: bpy.types.Object | None) -> bpy.types.Object:
        spec = joints_spec[name]
        return make_joint_empty(
            name=name,
            gltf_pos=spec["world_pos_gltf"],
            parent=parent,
            coll=coll,
            joint_meta=spec,
            display_size=0.055,
        )

    jnt_root = spawn_joint("JNT_ARMOR_ATTACH", parent=None)
    jnt_cowl_nose = spawn_joint("JNT_COWL_NOSE", parent=jnt_root)
    jnt_grapple_hatch = spawn_joint("JNT_GRAPPLE_HATCH", parent=jnt_root)
    jnt_bay_door_l = spawn_joint("JNT_BAY_DOOR_L", parent=jnt_root)
    jnt_bay_door_r = spawn_joint("JNT_BAY_DOOR_R", parent=jnt_root)
    jnt_aero_flap_l = spawn_joint("JNT_AERO_FLAP_L", parent=jnt_root)
    jnt_aero_flap_r = spawn_joint("JNT_AERO_FLAP_R", parent=jnt_root)
    jnt_louver_l = spawn_joint("JNT_RADIATOR_LOUVER_L", parent=jnt_root)
    jnt_louver_r = spawn_joint("JNT_RADIATOR_LOUVER_R", parent=jnt_root)

    for d_name in (
        "DATUM_COWL_NOSE_HINGE",
        "DATUM_GRAPPLE_HATCH_HINGE",
        "DATUM_BAY_DOOR_HINGE_L",
        "DATUM_BAY_DOOR_HINGE_R",
        "DATUM_AERO_FLAP_HINGE_L",
        "DATUM_AERO_FLAP_HINGE_R",
    ):
        make_joint_empty(
            name=d_name,
            gltf_pos=datums[d_name],
            parent=jnt_root,
            coll=coll,
            display_size=0.035,
        )

    _build_fixed_body_armor(jnt_root, datums, coll)
    _build_nose_cowl(jnt_cowl_nose, joints_spec["JNT_COWL_NOSE"]["world_pos_gltf"], coll)
    _build_grapple_hatch(
        jnt_grapple_hatch, joints_spec["JNT_GRAPPLE_HATCH"]["world_pos_gltf"], coll
    )
    _build_weapon_bay_door(
        jnt_bay_door_l, joints_spec["JNT_BAY_DOOR_L"]["world_pos_gltf"], side=1.0, coll=coll
    )
    _build_weapon_bay_door(
        jnt_bay_door_r, joints_spec["JNT_BAY_DOOR_R"]["world_pos_gltf"], side=-1.0, coll=coll
    )
    _build_aero_flap(
        jnt_aero_flap_l, joints_spec["JNT_AERO_FLAP_L"]["world_pos_gltf"], side=1.0, coll=coll
    )
    _build_aero_flap(
        jnt_aero_flap_r, joints_spec["JNT_AERO_FLAP_R"]["world_pos_gltf"], side=-1.0, coll=coll
    )
    _build_radiator_louver_bank(
        jnt_louver_l, joints_spec["JNT_RADIATOR_LOUVER_L"]["world_pos_gltf"], side=1.0, coll=coll
    )
    _build_radiator_louver_bank(
        jnt_louver_r, joints_spec["JNT_RADIATOR_LOUVER_R"]["world_pos_gltf"], side=-1.0, coll=coll
    )

    bpy.context.view_layer.update()
    return jnt_root


def main() -> None:
    root = build(clear=True)
    _audit_geometry(root)
    manifest = export_part_glb_and_manifest(PART_ID, [root])
    render_path = render_review_sheet(
        PART_ID,
        [root],
        tile_w=640,
        tile_h=360,
        samples=24,
    )
    print(
        f"[B5] Exported {manifest['glb_file']} ({manifest['glb_size_bytes']} bytes, "
        f"{manifest['mesh_count']} batched meshes / {manifest['unbatched_mesh_count']} raw, "
        f"{manifest['total_tris']} tris)"
    )
    print(f"[B5] AABB glTF: min={manifest['aabb_gltf']['min']} max={manifest['aabb_gltf']['max']}")
    print(f"[B5] Joints ({len(manifest['joints'])}): {sorted(manifest['joints'].keys())}")
    print(f"[B5] Review sheet rendered to: {render_path}")


if __name__ == "__main__":
    main()
