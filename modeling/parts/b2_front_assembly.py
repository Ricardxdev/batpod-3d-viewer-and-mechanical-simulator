"""Agent B2 — Batpod MK-IV Front Assembly, Dual-Swingarm Portal Fork, Steering & Front Oversized Wheel.

Builds the complete mechanically compliant front subsystem in Headless Blender 5.3 (`bpy`)
from canonical specs (`specs/datums.json`, `specs/transformation.json`):
  - Fixed 24.000-deg steering head bearing housing + spine bolting collar (`JNT_FRONT_SPINE_ATTACH`)
  - CNC triple-clamp steering yoke, pivot clevises & transverse steering damper (`JNT_FRONT_STEER`)
  - Twin inclined coil-over hydraulic shocks with real helical springs & bronze reservoirs
    (`JNT_FRONT_SHOCK_UPPER_L/R` <-> `JNT_FRONT_SHOCK_LOWER_L/R`)
  - High-arch swan-neck dual-sided front swingarms clearing y >= 0.815 m ahead of z = 0.68 m
    (`JNT_FRONT_SWINGARM`)
  - Overhead cross-roller slew bearing, 16-fin harmonic-drive servo drum, emissive lock rings
    (`JNT_FRONT_PORTAL`) and electromagnetic titanium shear lock-pin (`JNT_FRONT_HUB_LOCK`)
  - Rotating +/-90-deg Crab-Strafe inverted CNC U-yoke wheel carrier, stationary rim-drive
    copper stator core, twin radial 6-piston bronze calipers & braided brake hoses
    (`JNT_FRONT_HUB_PIVOT`)
  - Oversized 0.78 m x 0.42 m directional-chevron Batpod tire (exact ground contact y = 0.000 m),
    hollow-core rim-drive ring (R_outer = 0.255 m, R_inner = 0.185 m), cross-roller hubless
    bearing races, and twin drilled/slotted stainless brake rotors coplanar at x = +/-0.220 m
    (`JNT_FRONT_WHEEL_SPIN`).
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
    create_tube_between,
    finish_hard_surface,
)
from modeling.common.materials import assign_material, get_all_materials


# ---------------------------------------------------------------------------
# Bespoke BMesh Mechanical CAD Helpers (glTF Y-up, +Z forward, +X left)
# ---------------------------------------------------------------------------


def _attach_bm_object(
    name: str,
    bm: bmesh.types.BMesh,
    mat: str,
    parent: bpy.types.Object | None,
    coll: bpy.types.Collection,
    world_matrix_blender: Matrix | None = None,
    bevel: float = 0.002,
    bevel_segments: int = 2,
    angle_limit_deg: float = 34.0,
    weighted_normal: bool = True,
) -> bpy.types.Object:
    """Finalize a BMesh into a Blender 5.3 hard-surface object parented cleanly to `parent`."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, coll)
    assign_material(obj, mat)

    wm = world_matrix_blender if world_matrix_blender is not None else Matrix.Identity(4)
    if parent is not None:
        bpy.context.view_layer.update()
        obj.parent = parent
        obj.matrix_basis = parent.matrix_world.inverted() @ wm
    else:
        obj.matrix_world = wm

    finish_hard_surface(
        obj,
        bevel_width=bevel,
        bevel_segments=bevel_segments,
        angle_limit_deg=angle_limit_deg,
        weighted_normal=weighted_normal,
    )
    bpy.context.view_layer.update()
    return obj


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
    bevel_segments: int = 2,
    weighted_normal: bool = True,
) -> bpy.types.Object:
    """Revolve a closed 2D (local_x, radius) cross-section around the +X wheel axle centered at center_gltf.
    In local space aligned to center_gltf (Blender coords):
      x = local_x
      y = -r * cos(theta)   (glTF +Z = r * cos(theta))
      z =  r * sin(theta)   (glTF +Y = r * sin(theta))
    """
    bm = bmesh.new()
    n_prof = len(profile_xr)
    rings: list[list[bmesh.types.BMVert]] = []

    for s in range(segments):
        # Start at -pi/2 so s=0 places a ring vertex at the exact bottom contact point (y = cy - R)
        theta = -0.5 * math.pi + 2.0 * math.pi * s / segments
        ct = math.cos(theta)
        st = math.sin(theta)
        ring = []
        for lx, rad in profile_xr:
            ring.append(bm.verts.new((float(lx), -float(rad) * ct, float(rad) * st)))
        rings.append(ring)

    edge_count = n_prof if closed_profile else n_prof - 1
    for s in range(segments):
        s_next = (s + 1) % segments
        r0 = rings[s]
        r1 = rings[s_next]
        for i in range(edge_count):
            j = (i + 1) % n_prof
            bm.faces.new((r0[i], r1[i], r1[j], r0[j]))

    wm = Matrix.Translation(gltf_to_blender_pos(center_gltf))
    return _attach_bm_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=bevel,
        bevel_segments=bevel_segments,
        weighted_normal=weighted_normal,
    )


def create_revolved_y_mesh(
    name: str,
    center_gltf: Sequence[float],
    profile_ry: Sequence[tuple[float, float]],
    mat: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
    segments: int = 48,
    closed_profile: bool = True,
    bevel: float = 0.0012,
) -> bpy.types.Object:
    """Revolve a 2D (radius, local_y_up) profile around vertical glTF +Y (Blender +Z) axis."""
    bm = bmesh.new()
    n_prof = len(profile_ry)
    rings: list[list[bmesh.types.BMVert]] = []

    for s in range(segments):
        ang = 2.0 * math.pi * s / segments
        ca, sa = math.cos(ang), math.sin(ang)
        ring = [bm.verts.new((float(r) * ca, float(r) * sa, float(ly))) for r, ly in profile_ry]
        rings.append(ring)

    edge_count = n_prof if closed_profile else n_prof - 1
    for s in range(segments):
        s_next = (s + 1) % segments
        r0 = rings[s]
        r1 = rings[s_next]
        for i in range(edge_count):
            j = (i + 1) % n_prof
            bm.faces.new((r0[i], r1[i], r1[j], r0[j]))

    wm = Matrix.Translation(gltf_to_blender_pos(center_gltf))
    return _attach_bm_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=bevel,
        bevel_segments=1,
    )


def create_helical_coil_spring(
    name: str,
    p_start_gltf: Sequence[float],
    p_end_gltf: Sequence[float],
    coil_radius: float,
    wire_radius: float,
    turns: float,
    mat: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
    steps_per_turn: int = 22,
    tube_sides: int = 10,
) -> bpy.types.Object:
    """Generate a real 3D helical coil spring mesh with flattened ground end coils between p_start -> p_end."""
    b0 = gltf_to_blender_pos(p_start_gltf)
    b1 = gltf_to_blender_pos(p_end_gltf)
    delta = b1 - b0
    length = delta.length
    rot = rotation_between_vectors(Vector((0.0, 0.0, 1.0)), delta)
    wm = Matrix.Translation(b0) @ rot

    total_steps = max(int(round(turns * steps_per_turn)), 36)
    pts: list[Vector] = []
    for i in range(total_steps + 1):
        u = i / total_steps
        # Smoothly flatten first & last 0.5 turns into dead ground end seats
        if u < 0.08:
            z_frac = 0.08 * (u / 0.08) ** 2 * 0.5
        elif u > 0.92:
            v = (1.0 - u) / 0.08
            z_frac = 1.0 - 0.08 * (v**2) * 0.5
        else:
            z_frac = 0.04 + (u - 0.08) * (0.92 / 0.84)
        ang = 2.0 * math.pi * turns * u
        pts.append(Vector((coil_radius * math.cos(ang), coil_radius * math.sin(ang), z_frac * length)))

    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []

    for i, pt in enumerate(pts):
        if i == 0:
            tangent = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            tangent = (pts[-1] - pts[-2]).normalized()
        else:
            tangent = (pts[i + 1] - pts[i - 1]).normalized()

        radial = Vector((pt.x, pt.y, 0.0))
        if radial.length < 1e-6:
            radial = Vector((1.0, 0.0, 0.0))
        else:
            radial.normalize()
        # Orthogonalize normal/binormal against tangent
        binorm = tangent.cross(radial).normalized()
        norm = binorm.cross(tangent).normalized()

        ring = []
        for k in range(tube_sides):
            phi = 2.0 * math.pi * k / tube_sides
            offset = (norm * math.cos(phi) + binorm * math.sin(phi)) * wire_radius
            ring.append(bm.verts.new(pt + offset))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0 = rings[i]
        r1 = rings[i + 1]
        for k in range(tube_sides):
            kn = (k + 1) % tube_sides
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))

    # Cap coil wire ends
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    return _attach_bm_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=0.0,
        weighted_normal=False,
    )


def create_oriented_box(
    name: str,
    size_local: Sequence[float],
    center_gltf: Sequence[float],
    x_dir_gltf: Sequence[float],
    y_dir_gltf: Sequence[float],
    z_dir_gltf: Sequence[float],
    mat: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
    bevel: float = 0.0025,
) -> bpy.types.Object:
    """Create a chamfered rectangular beam aligned to an arbitrary orthonormal frame in glTF space."""
    bx = gltf_to_blender_pos(x_dir_gltf).normalized()
    by = gltf_to_blender_pos(y_dir_gltf).normalized()
    bz = gltf_to_blender_pos(z_dir_gltf).normalized()
    # Ensure right-handed basis
    if bx.cross(by).dot(bz) < 0:
        bz = -bz
    rot_m = Matrix(
        (
            (bx.x, by.x, bz.x, 0.0),
            (bx.y, by.y, bz.y, 0.0),
            (bx.z, by.z, bz.z, 0.0),
            (0.0, 0.0, 0.0, 1.0),
        )
    )
    wm = Matrix.Translation(gltf_to_blender_pos(center_gltf)) @ rot_m

    bm = bmesh.new()
    sx, sy, sz = abs(float(size_local[0])), abs(float(size_local[1])), abs(float(size_local[2]))
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    return _attach_bm_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=min(bevel, min(sx, sy, sz) * 0.22),
    )


def create_oriented_extruded_plate(
    name: str,
    points_xz: Sequence[tuple[float, float]],
    thickness_y: float,
    center_gltf: Sequence[float],
    x_dir_gltf: Sequence[float],
    y_dir_gltf: Sequence[float],
    z_dir_gltf: Sequence[float],
    mat: str,
    parent: bpy.types.Object,
    coll: bpy.types.Collection,
    bevel: float = 0.0022,
    bevel_segments: int = 1,
) -> bpy.types.Object:
    """Extrude a 2D (local_x, local_z) profile by thickness_y along local_y in an arbitrary glTF frame."""
    bx = gltf_to_blender_pos(x_dir_gltf).normalized()
    by = gltf_to_blender_pos(y_dir_gltf).normalized()
    bz = gltf_to_blender_pos(z_dir_gltf).normalized()
    if bx.cross(by).dot(bz) < 0:
        bz = -bz
    rot_m = Matrix(
        (
            (bx.x, by.x, bz.x, 0.0),
            (bx.y, by.y, bz.y, 0.0),
            (bx.z, by.z, bz.z, 0.0),
            (0.0, 0.0, 0.0, 1.0),
        )
    )
    wm = Matrix.Translation(gltf_to_blender_pos(center_gltf)) @ rot_m

    bm = bmesh.new()
    half_y = abs(float(thickness_y)) * 0.5
    bot_v = [bm.verts.new((float(lx), -half_y, float(lz))) for lx, lz in points_xz]
    top_v = [bm.verts.new((float(lx), half_y, float(lz))) for lx, lz in points_xz]
    n = len(points_xz)
    bm.faces.new(list(reversed(bot_v)))
    bm.faces.new(top_v)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot_v[i], bot_v[j], top_v[j], top_v[i]))

    return _attach_bm_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=min(bevel, thickness_y * 0.22),
        bevel_segments=bevel_segments,
    )


def _cleanup_mesh_degenerate(obj: bpy.types.Object, dist: float = 2e-4) -> None:
    """Weld near-coincident verts and dissolve zero-length/degenerate edges after boolean ops."""
    if obj.type != "MESH" or obj.data is None:
        return
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.dissolve_degenerate(bm, dist=dist, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def _boolean_cut_clean(
    target: bpy.types.Object,
    cutter: bpy.types.Object,
    operation: str = "DIFFERENCE",
    cleanup: bool = True,
) -> None:
    """Apply a Boolean modifier at index 0 (before Bevel & WeightedNormal) so cutout edges
    receive crisp beveled shading and zero modifier-order warnings in Blender 5.3.
    """
    bpy.context.view_layer.update()
    mod = target.modifiers.new(name=f"Bool_{cutter.name}", type="BOOLEAN")
    mod.operation = operation
    mod.object = cutter
    mod.solver = "MANIFOLD" if hasattr(mod, "solver") else "EXACT"

    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
    try:
        bpy.ops.object.modifier_apply(modifier=mod.name)
    except RuntimeError:
        mod.solver = "FLOAT"
        bpy.ops.object.modifier_apply(modifier=mod.name)

    mesh_data = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    if mesh_data is not None and mesh_data.users == 0:
        bpy.data.meshes.remove(mesh_data)
    if cleanup:
        _cleanup_mesh_degenerate(target, dist=2e-4)
    bpy.context.view_layer.update()


def _create_cylinder_cutter_x(
    name: str,
    x_center: float,
    x_depth: float,
    y_gltf: float,
    z_gltf: float,
    radius: float,
    segments: int = 24,
) -> bpy.types.Object:
    """Temporary cylinder oriented along +X for boolean CNC pocket/bore cutouts."""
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
    bpy.context.scene.collection.objects.link(obj)
    obj.location = gltf_to_blender_pos((x_center, y_gltf, z_gltf))
    bpy.context.view_layer.update()
    return obj


# ---------------------------------------------------------------------------
# Sub-Assembly 1: Fixed Steering Head & Spine Mounting Flange
# ---------------------------------------------------------------------------


def build_steering_head_and_flange(
    jnt_spine_attach: bpy.types.Object,
    datums: dict[str, list[float]],
    coll: bpy.types.Collection,
) -> None:
    """Build exact 24.000-deg steering head tube (r <= 0.036 m) and bolted spine flange."""
    p_top = Vector(datums["DATUM_STEERING_HEAD_TOP"])  # [0, 0.76, 0.50]
    p_bot = Vector(datums["DATUM_STEERING_HEAD_BOT"])  # [0, 0.54, 0.59795]
    axis_up = (p_top - p_bot).normalized()  # exact 24.000 deg rake [0, 0.913545, -0.406737]

    # Main steering head bearing tube (outer r = 0.0315 m <= 0.036 m, inner bore 0.0215 m)
    create_tube_between(
        "Front_SteeringHead_Tube",
        p_bot + axis_up * 0.010,
        p_top - axis_up * 0.010,
        outer_radius=0.0315,
        inner_radius=0.0215,
        mat="MAT_TITANIUM_MACHINED",
        segments=32,
        bevel=0.0014,
        parent=jnt_spine_attach,
        coll=coll,
    )

    # Upper & lower machined tapered-roller bearing cups (r = 0.0352 m <= 0.036 m)
    for tag, p0, p1 in (
        ("Upper", p_top - axis_up * 0.024, p_top + axis_up * 0.004),
        ("Lower", p_bot - axis_up * 0.004, p_bot + axis_up * 0.024),
    ):
        create_tube_between(
            f"Front_SteeringHead_BearingCup_{tag}",
            p0,
            p1,
            outer_radius=0.0352,
            inner_radius=0.0215,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=32,
            bevel=0.0012,
            parent=jnt_spine_attach,
            coll=coll,
        )
        # Gold anodized bearing dust seal collar
        seal_p0 = p1 - axis_up * 0.005 if tag == "Upper" else p0
        seal_p1 = p1 + axis_up * 0.002 if tag == "Upper" else p0 + axis_up * 0.007
        create_tube_between(
            f"Front_SteeringHead_SealRing_{tag}",
            seal_p0,
            seal_p1,
            outer_radius=0.0356,
            inner_radius=0.025,
            mat="MAT_COPPER_COIL",
            segments=32,
            bevel=0.0008,
            parent=jnt_spine_attach,
            coll=coll,
        )

    # 3 machined structural reinforcing ribs around mid steering head tube
    for i, frac in enumerate((0.30, 0.50, 0.70)):
        c = p_bot.lerp(p_top, frac)
        create_tube_between(
            f"Front_SteeringHead_Rib_{i}",
            c - axis_up * 0.007,
            c + axis_up * 0.007,
            outer_radius=0.0345,
            inner_radius=0.030,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=32,
            bevel=0.001,
            parent=jnt_spine_attach,
            coll=coll,
        )

    # Spine bolting flange plate (R8 B1<->B2 locked seam: rear mating face at z = 0.4605 m >= 0.460 m,
    # mating flush against B1's trimmed front spine docking flange at z = 0.460 m with zero geometry behind!)
    create_box(
        "Front_SpineAttach_BoltFlange",
        size_gltf=(0.116, 0.148, 0.018),
        center_gltf=(0.0, 0.588, 0.4695),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_spine_attach,
        coll=coll,
        bevel=0.0022,
    )
    # Forward structural alignment boss backing the gusset web seam (z in [0.4785, 0.4855])
    create_box(
        "Front_SpineAttach_AlignmentKey",
        size_gltf=(0.072, 0.096, 0.007),
        center_gltf=(0.0, 0.588, 0.4820),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_spine_attach,
        coll=coll,
        bevel=0.0014,
    )
    # 6 flange through-bolts seated on the forward face of B2's flange (normal +Z, zero protrusion behind z=0.4605!)
    for sx in (-1.0, 1.0):
        for bi, by in enumerate((0.532, 0.588, 0.644)):
            create_hex_bolt(
                f"Front_SpineAttach_Bolt_{'L' if sx > 0 else 'R'}_{bi}",
                pos_gltf=(sx * 0.044, by, 0.4785),
                normal_gltf=(0.0, 0.0, 1.0),
                radius=0.0062,
                height=0.0046,
                parent=jnt_spine_attach,
                coll=coll,
            )

    # Twin gusseted CNC bulkhead side webs tying the spine flange cleanly into the head tube
    gusset_zy = [
        (0.465, 0.522),
        (0.572, 0.556),
        (0.526, 0.688),
        (0.494, 0.738),
        (0.465, 0.734),
        (0.465, 0.656),
    ]
    for side_tag, sx in (("L", 1.0), ("R", -1.0)):
        gusset = create_extruded_profile_yz(
            f"Front_SteeringHead_GussetWeb_{side_tag}",
            gusset_zy,
            x_center=sx * 0.032,
            x_thickness=0.013,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_spine_attach,
            coll=coll,
            bevel=0.0018,
        )
        # Lightening pocket cutout in each gusset web (applied cleanly before Bevel)
        cutter = _create_cylinder_cutter_x(
            f"_TmpGussetCut_{side_tag}",
            x_center=sx * 0.032,
            x_depth=0.030,
            y_gltf=0.620,
            z_gltf=0.510,
            radius=0.021,
            segments=20,
        )
        _boolean_cut_clean(gusset, cutter, operation="DIFFERENCE")

    # Central bottom structural spine bridge closing the steering head bulkhead underside (clears LowerClamp +-28 deg)
    create_box(
        "Front_SteeringHead_LowerBridge",
        size_gltf=(0.070, 0.022, 0.084),
        center_gltf=(0.0, 0.538, 0.514),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_spine_attach,
        coll=coll,
        bevel=0.0022,
    )
    # Upper spine gusset cross-bridge anchoring the fixed steering-damper mast cleanly between L/R gussets
    create_box(
        "Front_SteeringHead_UpperGussetBridge",
        size_gltf=(0.068, 0.018, 0.020),
        center_gltf=(0.0, 0.725, 0.471),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_spine_attach,
        coll=coll,
        bevel=0.0018,
    )

    # Fixed steering-damper reaction assembly (parented to JNT_FRONT_SPINE_ATTACH so body reacts against steer!)
    # FixedPost stays strictly z in [0.4608, 0.4660] (>= 0.460 envelope & >= 3.8 mm clear of UpperClamp +-28 deg!)
    p_uclamp_ref = p_top + axis_up * 0.0170
    d_y = p_uclamp_ref.y + 0.0310  # 0.8065 m (< 0.820 m nose cowl hinge, clear above TopStemNut!)
    d_z = p_uclamp_ref.z + 0.0200  # 0.5131 m
    create_box(
        "Front_SteeringDamper_FixedPost",
        size_gltf=(0.016, 0.088, 0.0052),
        center_gltf=(0.0, 0.768, 0.4634),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_spine_attach,
        coll=coll,
        bevel=0.0010,
    )
    # Cantilevered overhead mounting arm carrying ClampCollar + DamperBody cleanly over TopStemNut
    arm_z0 = 0.4610
    arm_z1 = d_z
    create_box(
        "Front_SteeringDamper_CantileverArm",
        size_gltf=(0.016, 0.010, arm_z1 - arm_z0),
        center_gltf=(0.0, d_y, 0.5 * (arm_z0 + arm_z1)),
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_spine_attach,
        coll=coll,
        bevel=0.0014,
    )
    create_cylinder_between(
        "Front_SteeringDamper_ClampCollar",
        (-0.011, d_y, d_z),
        (0.011, d_y, d_z),
        radius=0.0120,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=20,
        bevel=0.0012,
        parent=jnt_spine_attach,
        coll=coll,
    )
    create_cylinder_between(
        "Front_SteeringDamper_Body",
        (-0.038, d_y, d_z),
        (0.038, d_y, d_z),
        radius=0.0095,
        mat="MAT_CALIPER_BRONZE",
        segments=24,
        bevel=0.0014,
        parent=jnt_spine_attach,
        coll=coll,
    )


# ---------------------------------------------------------------------------
# Sub-Assembly 2: CNC Triple-Clamp Steering Yoke & Damper (`JNT_FRONT_STEER`)
# ---------------------------------------------------------------------------


def build_steering_yoke_and_damper(
    jnt_steer: bpy.types.Object,
    datums: dict[str, list[float]],
    coll: bpy.types.Collection,
) -> None:
    """Build raked upper/lower triple clamps, side stanchions, swingarm/shock clevises & damper rod."""
    p_top = Vector(datums["DATUM_STEERING_HEAD_TOP"])
    p_bot = Vector(datums["DATUM_STEERING_HEAD_BOT"])
    u_steer = (p_top - p_bot).normalized()  # [0, 0.913545, -0.406737]
    f_steer = Vector((0.0, 0.406737, 0.913545)).normalized()

    # Coaxial internal titanium steering stem shaft connecting upper & lower clamps
    create_cylinder_between(
        "Front_Steer_CenterStem",
        p_bot - u_steer * 0.031,
        p_top + u_steer * 0.030,
        radius=0.0180,
        mat="MAT_STEEL_CHROME_ROD",
        segments=24,
        bevel=0.0014,
        parent=jnt_steer,
        coll=coll,
    )
    # Top machined bronze/gold steering stem locknut (compact height clearing damper cantilever arm)
    create_cylinder_between(
        "Front_Steer_TopStemNut",
        p_top + u_steer * 0.025,
        p_top + u_steer * 0.034,
        radius=0.0185,
        mat="MAT_COPPER_COIL",
        segments=6,
        bevel=0.0012,
        parent=jnt_steer,
        coll=coll,
    )

    # Upper CNC triple-clamp plate: sculpted gull-wing with circular R=0.0215 center stem boss
    # and forward-swept stanchion wings -> +2.0 mm axial clearance above SealRing_Upper AND
    # >= 3.8 mm clearance ahead of FixedPost across full +-28 deg steer!
    p_uclamp = p_top + u_steer * 0.0170
    r_hub = 0.0215
    uclamp_profile_xz: list[tuple[float, float]] = [
        (-0.078, 0.036),
        (-0.042, 0.038),
        (0.000, 0.036),
        (0.042, 0.038),
        (0.078, 0.036),
        (0.078, -0.006),
        (0.042, -0.004),
        (r_hub, 0.000),
        (r_hub * math.cos(math.radians(30.0)), -r_hub * math.sin(math.radians(30.0))),
        (r_hub * math.cos(math.radians(60.0)), -r_hub * math.sin(math.radians(60.0))),
        (0.000, -r_hub),
        (-r_hub * math.cos(math.radians(60.0)), -r_hub * math.sin(math.radians(60.0))),
        (-r_hub * math.cos(math.radians(30.0)), -r_hub * math.sin(math.radians(30.0))),
        (-r_hub, 0.000),
        (-0.042, -0.004),
        (-0.078, -0.006),
    ]
    create_oriented_extruded_plate(
        "Front_Steer_UpperClampCenter",
        points_xz=uclamp_profile_xz,
        thickness_y=0.0180,
        center_gltf=p_uclamp,
        x_dir_gltf=(1.0, 0.0, 0.0),
        y_dir_gltf=u_steer,
        z_dir_gltf=f_steer,
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_steer,
        coll=coll,
        bevel=0.0020,
        bevel_segments=1,
    )

    # Lower CNC triple-clamp plate (offset -18.0 mm along u_steer -> +2.0 mm axial clearance below BearingCup/SealRing!)
    p_lclamp = p_bot - u_steer * 0.0180
    create_oriented_box(
        "Front_Steer_LowerClampCenter",
        size_local=(0.156, 0.024, 0.060),
        center_gltf=p_lclamp + f_steer * 0.004,
        x_dir_gltf=(1.0, 0.0, 0.0),
        y_dir_gltf=u_steer,
        z_dir_gltf=f_steer,
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_steer,
        coll=coll,
        bevel=0.0022,
    )

    # Twin machined billet yoke side legs + triangulated arms out to shock & swingarm pivots
    for side_tag, sx in (("L", 1.0), ("R", -1.0)):
        p_shock_up = Vector(datums[f"DATUM_FRONT_SHOCK_UPPER_{side_tag}"])  # [+-0.15, 0.74, 0.54]
        p_sw_piv = Vector(datums[f"DATUM_FRONT_SWINGARM_PIVOT_{side_tag}"])  # [+-0.16, 0.58, 0.62]

        # Raked inner stanchion leg clearing r=0.036 head tube cleanly (x = +-0.068)
        stanchion_top = p_uclamp + Vector((sx * 0.068, 0.0, 0.0)) + f_steer * 0.014
        stanchion_bot = p_lclamp + Vector((sx * 0.068, 0.0, 0.0)) + f_steer * 0.006
        create_cylinder_between(
            f"Front_Steer_YokeStanchion_{side_tag}",
            stanchion_bot,
            stanchion_top,
            radius=0.0175,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=20,
            bevel=0.0018,
            parent=jnt_steer,
            coll=coll,
        )

        # Upper wing arm from stanchion top to shock upper mount [+-0.15, 0.74, 0.54]
        create_cylinder_between(
            f"Front_Steer_ShockArmUpper_{side_tag}",
            stanchion_top - u_steer * 0.004,
            p_shock_up - Vector((sx * 0.014, 0.0, 0.010)),
            radius=0.0150,
            radius2=0.0140,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0015,
            parent=jnt_steer,
            coll=coll,
        )
        # Diagonal brace from stanchion mid to shock upper bracket (routed rearward clear of Shock TopCap!)
        stanchion_mid = stanchion_bot.lerp(stanchion_top, 0.48)
        create_cylinder_between(
            f"Front_Steer_ShockBrace_{side_tag}",
            stanchion_mid,
            p_shock_up - Vector((sx * 0.014, 0.016, 0.018)),
            radius=0.0110,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=16,
            bevel=0.0012,
            parent=jnt_steer,
            coll=coll,
        )

        # Lower swingarm-pivot billet cheek arm from lower stanchion out to [+-0.16, 0.58, 0.62]
        create_cylinder_between(
            f"Front_Steer_PivotArmLower_{side_tag}",
            stanchion_bot + u_steer * 0.012,
            p_sw_piv - Vector((sx * 0.016, 0.004, 0.014)),
            radius=0.0185,
            radius2=0.017,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0018,
            parent=jnt_steer,
            coll=coll,
        )
        # Vertical outer cheek strut routed cleanly rearward behind upper clevis (clears TopCap >= 8 mm across travel!)
        create_cylinder_between(
            f"Front_Steer_OuterCheekStrut_{side_tag}",
            p_sw_piv + Vector((0.0, 0.012, -0.022)),
            p_shock_up + Vector((0.0, -0.018, -0.022)),
            radius=0.0115,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=18,
            bevel=0.0014,
            parent=jnt_steer,
            coll=coll,
        )

        # Double-ear machined clevis at exact DATUM_FRONT_SWINGARM_PIVOT_L/R
        create_clevis_ear_pair(
            f"Front_SwingarmPivotClevis_{side_tag}",
            pivot_gltf=p_sw_piv,
            pin_axis_gltf=(1.0, 0.0, 0.0),
            arm_dir_gltf=(-sx * 0.45, 0.0, -0.89),
            inner_gap=0.044,
            ear_thickness=0.011,
            ear_radius=0.023,
            arm_length=0.030,
            pin_radius=0.0105,
            mat_body="MAT_TITANIUM_MACHINED",
            mat_pin="MAT_STEEL_CHROME_ROD",
            parent=jnt_steer,
            coll=coll,
        )
        # Machined titanium end-cap hex nut on outer side of swingarm pivot pin
        create_hex_bolt(
            f"Front_SwingarmPivotNut_{side_tag}",
            pos_gltf=(p_sw_piv.x + sx * 0.039, p_sw_piv.y, p_sw_piv.z),
            normal_gltf=(sx, 0.0, 0.0),
            radius=0.0125,
            height=0.008,
            mat="MAT_COPPER_COIL",
            parent=jnt_steer,
            coll=coll,
        )

        # Double-ear machined clevis at exact DATUM_FRONT_SHOCK_UPPER_L/R
        create_clevis_ear_pair(
            f"Front_ShockUpperClevis_{side_tag}",
            pivot_gltf=p_shock_up,
            pin_axis_gltf=(1.0, 0.0, 0.0),
            arm_dir_gltf=(-sx * 0.55, -0.55, -0.62),
            inner_gap=0.024,
            ear_thickness=0.008,
            ear_radius=0.0155,
            arm_length=0.022,
            pin_radius=0.0065,
            mat_body="MAT_TITANIUM_MACHINED",
            mat_pin="MAT_STEEL_CHROME_ROD",
            parent=jnt_steer,
            coll=coll,
        )

        # Handlebar splined tie-rod ball-stud lug (B4 interface) solidly gusseted into UpperClampCenter & Stanchion!
        lug_pos = p_uclamp + Vector((sx * 0.095, 0.0, 0.0)) + f_steer * 0.005
        create_oriented_box(
            f"Front_Steer_TieRodGusset_{side_tag}",
            size_local=(0.032, 0.016, 0.018),
            center_gltf=p_uclamp + Vector((sx * 0.081, 0.0, 0.0)) + f_steer * 0.005,
            x_dir_gltf=(1.0, 0.0, 0.0),
            y_dir_gltf=u_steer,
            z_dir_gltf=f_steer,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_steer,
            coll=coll,
            bevel=0.0018,
        )
        create_cylinder_between(
            f"Front_Steer_TieRodLug_{side_tag}",
            lug_pos - Vector((0.0, 0.014, 0.0)),
            lug_pos + Vector((0.0, 0.014, 0.0)),
            radius=0.009,
            mat="MAT_TITANIUM_MACHINED",
            segments=16,
            bevel=0.0012,
            parent=jnt_steer,
            coll=coll,
        )
        # Clamp pinch bolts seated cleanly on outer clamp flank ahead of tie-rod gusset
        for btag, f_off in (("R", 0.018), ("F", 0.030)):
            b_pos = p_uclamp + Vector((sx * 0.078, 0.0, 0.0)) + f_steer * f_off
            create_hex_bolt(
                f"Front_Steer_PinchBolt_{side_tag}_{btag}",
                pos_gltf=b_pos,
                normal_gltf=(sx, 0.0, 0.0),
                radius=0.0052,
                height=0.0042,
                parent=jnt_steer,
                coll=coll,
            )

    # Moving steering damper piston rod & twin clamp end-posts (parented to JNT_FRONT_STEER;
    # slides coaxially through the stationary ClampCollar + DamperBody on JNT_FRONT_SPINE_ATTACH!)
    d_y = p_uclamp.y + 0.0310
    d_z = p_uclamp.z + 0.0200
    create_cylinder_between(
        "Front_SteeringDamper_ChromeRod",
        (-0.075, d_y, d_z),
        (0.075, d_y, d_z),
        radius=0.0045,
        mat="MAT_STEEL_CHROME_ROD",
        segments=16,
        bevel=0.0008,
        parent=jnt_steer,
        coll=coll,
    )
    # Damper rod end mounting posts seated squarely onto UpperClampCenter (|x| = 0.070 <= 0.078!)
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        create_cylinder_between(
            f"Front_SteeringDamper_EndPost_{tag}",
            (sx * 0.070, d_y - 0.027, d_z),
            (sx * 0.070, d_y + 0.006, d_z),
            radius=0.0055,
            mat="MAT_TITANIUM_MACHINED",
            segments=14,
            bevel=0.001,
            parent=jnt_steer,
            coll=coll,
        )


# ---------------------------------------------------------------------------
# Sub-Assembly 3: Twin Coil-Over Hydraulic Shocks with Real Helical Coils
# ---------------------------------------------------------------------------


def build_front_coilover_shocks(
    jnt_upper_l: bpy.types.Object,
    jnt_upper_r: bpy.types.Object,
    jnt_lower_l: bpy.types.Object,
    jnt_lower_r: bpy.types.Object,
    datums: dict[str, list[float]],
    coll: bpy.types.Collection,
) -> None:
    """Build left & right coil-over dampers with real helical coils, preload collars & bronze reservoirs."""
    pairs = (
        ("L", jnt_upper_l, jnt_lower_l),
        ("R", jnt_upper_r, jnt_lower_r),
    )
    for side_tag, j_up, j_lo in pairs:
        p0 = Vector(datums[f"DATUM_FRONT_SHOCK_UPPER_{side_tag}"])  # [+-0.15, 0.74, 0.54]
        p1 = Vector(datums[f"DATUM_FRONT_SHOCK_LOWER_{side_tag}"])  # [+-0.15, 0.83, 0.82]
        delta = p1 - p0
        u = delta.normalized()
        # In-plane upward normal perpendicular to shock axis (stays at x = +-0.15 -> zero side clash!)
        n_up = Vector((0.0, u.z, -u.y)).normalized()
        if n_up.y < 0:
            n_up = -n_up

        # --- UPPER HALF (parented to JNT_FRONT_SHOCK_UPPER_L/R) ---
        # Upper machined eye ring + narrow clevis stem (fits strictly inside clevis inner_gap=0.024 m!)
        create_cylinder_between(
            f"Front_Shock_{side_tag}_UpperEye",
            p0 - Vector((0.011, 0.0, 0.0)),
            p0 + Vector((0.011, 0.0, 0.0)),
            radius=0.0130,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0012,
            parent=j_up,
            coll=coll,
        )
        create_cylinder_between(
            f"Front_Shock_{side_tag}_UpperEyeStem",
            p0,
            p0 + u * 0.020,
            radius=0.0098,
            mat="MAT_TITANIUM_MACHINED",
            segments=16,
            bevel=0.0010,
            parent=j_up,
            coll=coll,
        )
        # Main threaded damper barrel (exact 150 mm spec barrel length: s in [18.0, 168.0] mm!)
        create_cylinder_between(
            f"Front_Shock_{side_tag}_Barrel",
            p0 + u * 0.018,
            p0 + u * 0.168,
            radius=0.0156,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=26,
            bevel=0.0014,
            parent=j_up,
            coll=coll,
        )
        # Upper machined cap shoulder (s in [18.0, 33.0] mm -> clears UpperClevis ears r=15.5 mm by +2.5 mm!)
        create_cylinder_between(
            f"Front_Shock_{side_tag}_TopCap",
            p0 + u * 0.018,
            p0 + u * 0.033,
            radius=0.0185,
            mat="MAT_TITANIUM_MACHINED",
            segments=24,
            bevel=0.0014,
            parent=j_up,
            coll=coll,
        )
        # Dual castellated gold/bronze preload & lock collars
        create_cylinder_between(
            f"Front_Shock_{side_tag}_PreloadLockCollar",
            p0 + u * 0.034,
            p0 + u * 0.042,
            radius=0.0230,
            mat="MAT_COPPER_COIL",
            segments=24,
            bevel=0.0012,
            parent=j_up,
            coll=coll,
        )
        create_cylinder_between(
            f"Front_Shock_{side_tag}_PreloadSpringPerch",
            p0 + u * 0.043,
            p0 + u * 0.052,
            radius=0.0244,
            mat="MAT_CALIPER_BRONZE",
            segments=24,
            bevel=0.0014,
            parent=j_up,
            coll=coll,
        )
        # Gland seal collar at bottom of barrel (r=16.6 mm < coil ID 17.4 mm!)
        create_cylinder_between(
            f"Front_Shock_{side_tag}_GlandCollar",
            p0 + u * 0.160,
            p0 + u * 0.174,
            radius=0.0166,
            mat="MAT_COPPER_COIL",
            segments=24,
            bevel=0.0010,
            parent=j_up,
            coll=coll,
        )

        # Piggyback bronze nitrogen reservoir canister offset cleanly n_up * 0.0455 m
        # (>= +6.7 mm air gap above HelicalCoil OD=0.0246 & ReservoirFin r=0.0142, y_max ~ 0.831 << 0.900!)
        res_base = p0 + u * 0.018 + n_up * 0.0455
        res_tip = p0 + u * 0.112 + n_up * 0.0455
        create_cylinder_between(
            f"Front_Shock_{side_tag}_ReservoirCan",
            res_base,
            res_tip,
            radius=0.0125,
            mat="MAT_CALIPER_BRONZE",
            segments=24,
            bevel=0.0014,
            parent=j_up,
            coll=coll,
        )
        # Reservoir end caps & compression damping clicker dial
        create_cylinder_between(
            f"Front_Shock_{side_tag}_ReservoirCapRear",
            res_base - u * 0.007,
            res_base + u * 0.004,
            radius=0.0132,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=20,
            bevel=0.0012,
            parent=j_up,
            coll=coll,
        )
        create_cylinder_between(
            f"Front_Shock_{side_tag}_ReservoirClicker",
            res_tip,
            res_tip + u * 0.010,
            radius=0.0080,
            mat="MAT_COPPER_COIL",
            segments=12,
            bevel=0.001,
            parent=j_up,
            coll=coll,
        )
        # CNC reservoir bridge manifold connecting TopCap (s=23 mm) to piggyback canister
        create_cylinder_between(
            f"Front_Shock_{side_tag}_ReservoirManifold",
            p0 + u * 0.023,
            res_base + u * 0.005,
            radius=0.0085,
            mat="MAT_TITANIUM_MACHINED",
            segments=16,
            bevel=0.0010,
            parent=j_up,
            coll=coll,
        )
        # 3 cooling fins on reservoir (r=14.2 mm -> +6.7 mm clear of coil & +7.1 mm clear of preload perch!)
        for fi, ff in enumerate((0.30, 0.55, 0.80)):
            fc = res_base.lerp(res_tip, ff)
            create_cylinder_between(
                f"Front_Shock_{side_tag}_ReservoirFin_{fi}",
                fc - u * 0.0028,
                fc + u * 0.0028,
                radius=0.0142,
                mat="MAT_CALIPER_BRONZE",
                segments=22,
                bevel=0.0005,
                parent=j_up,
                coll=coll,
            )

        # Real 3D helical coil spring (coil_r=0.0210, wire_r=0.0036 -> ID=0.0174, OD=0.0246;
        # wire outer axial span [52.6, 194.6] mm -> clears LowerPerch at Full Bump [200.5 mm] by +5.9 mm!)
        create_helical_coil_spring(
            f"Front_Shock_{side_tag}_HelicalCoil",
            p_start_gltf=p0 + u * 0.0562,
            p_end_gltf=p0 + u * 0.1910,
            coil_radius=0.0210,
            wire_radius=0.0036,
            turns=7.5,
            mat="MAT_TITANIUM_MACHINED",
            parent=j_up,
            coll=coll,
            steps_per_turn=16,
            tube_sides=8,
        )

        # --- LOWER HALF (parented to JNT_FRONT_SHOCK_LOWER_L/R) ---
        # Mirror-chrome hardened damper rod: s_in = 92.0 mm at Cruise -> 103.8 mm at Full Rebound (64.2 mm in barrel!)
        # and 50.5 mm at Full Bump (+32.5 mm inside barrel rear 18 mm & +17.0 mm clear of ReservoirManifold!)
        create_cylinder_between(
            f"Front_Shock_{side_tag}_ChromeRod",
            p0 + u * 0.092,
            p1 - u * 0.014,
            radius=0.0075,
            mat="MAT_STEEL_CHROME_ROD",
            segments=20,
            bevel=0.0008,
            parent=j_lo,
            coll=coll,
        )
        # Elastomer progressive bump-stop rubber ring on rod (s=[218, 240] -> [176.5, 198.5] at Full Bump, +2.5 mm clear of Gland!)
        create_cylinder_between(
            f"Front_Shock_{side_tag}_BumpStop",
            p0 + u * 0.218,
            p0 + u * 0.240,
            radius=0.0120,
            radius2=0.0130,
            mat="MAT_GRIP_RUBBER",
            segments=18,
            bevel=0.0012,
            parent=j_lo,
            coll=coll,
        )
        # Telescoping outer armored spring-seat cup on j_lo (r_in=25.8 mm > coil OD 24.6 mm -> +1.2 mm radial gap;
        # seats visually over lower coil at Cruise and telescopes smoothly over coil across Pursuit & Full Bump!)
        create_tube_between(
            f"Front_Shock_{side_tag}_LowerSpringCup",
            p0 + u * 0.188,
            p0 + u * 0.243,
            outer_radius=0.0274,
            inner_radius=0.0258,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=28,
            bevel=0.0006,
            parent=j_lo,
            coll=coll,
        )
        # Lower spring retainer perch floor (s=[242, 253] -> [200.5, 211.5] at Full Bump, +5.9 mm clear of HelicalCoil!)
        create_cylinder_between(
            f"Front_Shock_{side_tag}_LowerPerch",
            p0 + u * 0.242,
            p0 + u * 0.253,
            radius=0.0274,
            radius2=0.0155,
            mat="MAT_COPPER_COIL",
            segments=24,
            bevel=0.0012,
            parent=j_lo,
            coll=coll,
        )
        # Lower clevis eye & narrow stem (r=11.0 mm < clevis half-gap 12.0 mm -> zero ear clip!)
        create_cylinder_between(
            f"Front_Shock_{side_tag}_LowerEyeStem",
            p1 - u * 0.042,
            p1 - u * 0.004,
            radius=0.0110,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0012,
            parent=j_lo,
            coll=coll,
        )
        create_cylinder_between(
            f"Front_Shock_{side_tag}_LowerEye",
            p1 - Vector((0.011, 0.0, 0.0)),
            p1 + Vector((0.011, 0.0, 0.0)),
            radius=0.0130,
            mat="MAT_TITANIUM_MACHINED",
            segments=20,
            bevel=0.0012,
            parent=j_lo,
            coll=coll,
        )


# ---------------------------------------------------------------------------
# Sub-Assembly 4: High-Arch Swan-Neck Dual-Sided Front Swingarms
# ---------------------------------------------------------------------------


def build_swan_neck_swingarms(
    jnt_swingarm: bpy.types.Object,
    datums: dict[str, list[float]],
    coll: bpy.types.Collection,
) -> None:
    """Build Batpod high-arch swan-neck dual-sided front swingarms clearing y >= 0.815 m ahead of z = 0.68 m."""
    p_portal = Vector(datums["DATUM_FRONT_PORTAL_TRUNNION"])  # [0, 0.835, 1.075]

    # Swan-neck side spar profile (z_fwd, y_up) placed at |x| = 0.202 (width 0.028 -> |x| in [0.188, 0.216])
    # Strictly clears shock coil/cup (|x| <= 0.1774), deployed cannons (|x| >= 0.241), AND y >= 0.818 ahead of z = 0.68!
    spar_profile_zy = [
        # Rear/outer rising edge from pivot up to knee and forward to portal arch
        (0.598, 0.562),
        (0.596, 0.602),
        (0.608, 0.685),
        (0.634, 0.775),
        (0.662, 0.836),
        (0.712, 0.872),
        (0.780, 0.876),
        (0.920, 0.875),
        (0.960, 0.873),
        # Front/bottom edge returning strictly above y >= 0.836 -> 0.818 at z = 0.682
        (0.960, 0.838),
        (0.780, 0.838),
        (0.718, 0.835),
        (0.680, 0.817),
        (0.664, 0.755),
        (0.650, 0.670),
        (0.644, 0.580),
        (0.628, 0.558),
    ]

    for side_tag, sx in (("L", 1.0), ("R", -1.0)):
        p_piv = Vector(datums[f"DATUM_FRONT_SWINGARM_PIVOT_{side_tag}"])  # [+-0.16, 0.58, 0.62]
        p_sh_lo = Vector(datums[f"DATUM_FRONT_SHOCK_LOWER_{side_tag}"])  # [+-0.15, 0.83, 0.82]

        # Machined swingarm pivot barrel fitting inside JNT_FRONT_STEER pivot clevis gap (0.044 m)
        create_cylinder_between(
            f"Front_Swingarm_PivotBarrel_{side_tag}",
            (p_piv.x - 0.021, p_piv.y, p_piv.z),
            (p_piv.x + 0.021, p_piv.y, p_piv.z),
            radius=0.0205,
            mat="MAT_TITANIUM_MACHINED",
            segments=24,
            bevel=0.0016,
            parent=jnt_swingarm,
            coll=coll,
        )
        # Outboard stepped shoulder boss bridging from pivot barrel (x=+-0.16) to swan-neck spar (x=+-0.202)
        create_cylinder_between(
            f"Front_Swingarm_PivotStepOut_{side_tag}",
            (sx * 0.172, p_piv.y, p_piv.z),
            (sx * 0.214, p_piv.y, p_piv.z),
            radius=0.0225,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=24,
            bevel=0.0018,
            parent=jnt_swingarm,
            coll=coll,
        )

        # Primary CNC high-arch swan-neck side beam
        spar = create_extruded_profile_yz(
            f"Front_Swingarm_SwanNeckSpar_{side_tag}",
            spar_profile_zy,
            x_center=sx * 0.202,
            x_thickness=0.028,
            mat="MAT_CARBON_MATTE",
            parent=jnt_swingarm,
            coll=coll,
            bevel=0.0028,
        )
        # Carve 3 machined CNC lightening pockets through the rising neck & overhead beam
        for pi, (pz, py, pr) in enumerate(
            (
                (0.629, 0.672, 0.012),
                (0.652, 0.768, 0.012),
                (0.785, 0.856, 0.011),
            )
        ):
            cutter = _create_cylinder_cutter_x(
                f"_TmpSparCut_{side_tag}_{pi}",
                x_center=sx * 0.202,
                x_depth=0.045,
                y_gltf=py,
                z_gltf=pz,
                radius=pr,
                segments=18,
            )
            _boolean_cut_clean(spar, cutter, operation="DIFFERENCE")

        # Outer machined titanium truss reinforcement rib along swan-neck knee
        rib_zy = [
            (0.665, 0.840),
            (0.716, 0.869),
            (0.945, 0.869),
            (0.945, 0.852),
            (0.722, 0.852),
            (0.676, 0.828),
        ]
        create_extruded_profile_yz(
            f"Front_Swingarm_TitaniumRib_{side_tag}",
            rib_zy,
            x_center=sx * 0.218,
            x_thickness=0.008,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_swingarm,
            coll=coll,
            bevel=0.0014,
        )
        # 5 stainless hex bolts fastening outer titanium truss plate
        for bi, (bz, by) in enumerate(
            (
                (0.680, 0.838),
                (0.730, 0.860),
                (0.805, 0.860),
                (0.875, 0.860),
                (0.935, 0.860),
            )
        ):
            create_hex_bolt(
                f"Front_Swingarm_RibBolt_{side_tag}_{bi}",
                pos_gltf=(sx * 0.222, by, bz),
                normal_gltf=(sx, 0.0, 0.0),
                radius=0.0052,
                height=0.004,
                parent=jnt_swingarm,
                coll=coll,
            )

        # Inboard forged bracket & double-ear clevis at exact DATUM_FRONT_SHOCK_LOWER_L/R ([+-0.15, 0.83, 0.82])
        create_cylinder_between(
            f"Front_Swingarm_ShockMountBridge_{side_tag}",
            (sx * 0.194, 0.852, 0.820),
            (sx * 0.150, 0.842, 0.820),
            radius=0.0155,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0015,
            parent=jnt_swingarm,
            coll=coll,
        )
        create_clevis_ear_pair(
            f"Front_ShockLowerClevis_{side_tag}",
            pivot_gltf=p_sh_lo,
            pin_axis_gltf=(1.0, 0.0, 0.0),
            arm_dir_gltf=(0.0, 0.92, 0.39),
            inner_gap=0.024,
            ear_thickness=0.008,
            ear_radius=0.0145,
            arm_length=0.024,
            pin_radius=0.0065,
            mat_body="MAT_TITANIUM_MACHINED",
            mat_pin="MAT_STEEL_CHROME_ROD",
            parent=jnt_swingarm,
            coll=coll,
        )

        # Machined lower brake-line anchor clamp + overhead portal hydraulic bulkhead union block
        # (anchors BOTH ends of Front_Swingarm_BrakeLine solidly into swingarm & portal arch -> zero floating tips!)
        create_box(
            f"Front_Swingarm_BrakeClampLower_{side_tag}",
            size_gltf=(0.016, 0.014, 0.016),
            center_gltf=(sx * 0.188, 0.594, 0.626),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_swingarm,
            coll=coll,
            bevel=0.0014,
        )
        create_box(
            f"Front_Swingarm_BrakeBulkhead_{side_tag}",
            size_gltf=(0.024, 0.022, 0.032),
            center_gltf=(sx * 0.112, 0.856, 1.006),
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_swingarm,
            coll=coll,
            bevel=0.0018,
        )
        create_hex_bolt(
            f"Front_Swingarm_BrakeBulkheadNut_{side_tag}",
            pos_gltf=(sx * 0.116, 0.856, 0.990),
            normal_gltf=(sx * 0.35, 0.0, -0.94),
            radius=0.0072,
            height=0.0065,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_swingarm,
            coll=coll,
        )
        # Overhead braided brake line routed cleanly along inner cheek of rising swan-neck spar
        # into the bolted portal bulkhead union (clears LowerSpringCup by >= 4.0 mm across all travel!)
        create_braided_hose(
            f"Front_Swingarm_BrakeLine_{side_tag}",
            waypoints_gltf=[
                (sx * 0.188, 0.594, 0.626),
                (sx * 0.186, 0.720, 0.648),
                (sx * 0.186, 0.832, 0.695),
                (sx * 0.186, 0.869, 0.822),
                (sx * 0.145, 0.858, 0.960),
                (sx * 0.112, 0.856, 1.006),
            ],
            radius=0.0046,
            mat="MAT_BRAIDED_HOSE",
            parent=jnt_swingarm,
            coll=coll,
        )

    # Overhead A-frame portal convergence bridge (XZ plan extrusion at y in [0.838, 0.873], strictly >= 0.835!)
    # Sweeps gracefully from twin side spars (x=+-0.216, z=0.89) into circular portal collar around [0, 0.835, 1.075]
    arch_xz = [
        (-0.216, 0.880),
        (-0.216, 0.955),
        (-0.118, 1.068),
        (-0.072, 1.158),
        (0.072, 1.158),
        (0.118, 1.068),
        (0.216, 0.955),
        (0.216, 0.880),
        (0.184, 0.880),
        (0.172, 0.935),
        (0.088, 1.015),
        (-0.088, 1.015),
        (-0.172, 0.935),
        (-0.184, 0.880),
    ]
    create_extruded_profile_xz(
        "Front_Swingarm_OverheadPortalArch",
        arch_xz,
        y_center=0.856,
        y_thickness=0.035,
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_swingarm,
        coll=coll,
        bevel=0.0028,
    )

    # Transverse CNC structural cross-beam bracing L/R spars behind portal arch (z=0.848, y in [0.842, 0.870])
    create_box(
        "Front_Swingarm_CrossBridge",
        size_gltf=(0.388, 0.028, 0.042),
        center_gltf=(0.0, 0.856, 0.852),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_swingarm,
        coll=coll,
        bevel=0.0025,
    )
    # Recessed carbon stealth top spine plate bridging cross-beam to portal ring
    create_box(
        "Front_Swingarm_TopBridgeDeck",
        size_gltf=(0.132, 0.012, 0.140),
        center_gltf=(0.0, 0.870, 0.935),
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_swingarm,
        coll=coll,
        bevel=0.002,
    )
    # 4 bolts securing top deck plate
    for sx in (-1.0, 1.0):
        for sz_i, bz in enumerate((0.880, 0.960)):
            create_hex_bolt(
                f"Front_Swingarm_DeckBolt_{'L' if sx > 0 else 'R'}_{sz_i}",
                pos_gltf=(sx * 0.052, 0.876, bz),
                normal_gltf=(0.0, 1.0, 0.0),
                radius=0.005,
                height=0.0038,
                parent=jnt_swingarm,
                coll=coll,
            )


# ---------------------------------------------------------------------------
# Sub-Assembly 5: Overhead Slew Bearing, Harmonic Servo Drum & Shear Lock Pin
# ---------------------------------------------------------------------------


def build_portal_slew_and_lock(
    jnt_portal: bpy.types.Object,
    jnt_hub_lock: bpy.types.Object,
    datums: dict[str, list[float]],
    coll: bpy.types.Collection,
) -> None:
    """Build cross-roller slew housing, 16-fin harmonic servo drum (r=0.068 m), telemetry rings & lock pin."""
    p_portal = Vector(datums["DATUM_FRONT_PORTAL_TRUNNION"])  # [0, 0.835, 1.075]
    p_lock = Vector((0.0, 0.855, 0.995))

    # Heavy machined cross-roller slew bearing outer housing (y in [0.835, 0.875], r = 0.096 m, zero sliver steps!)
    slew_prof = [
        (0.064, 0.000),
        (0.096, 0.000),
        (0.096, 0.032),
        (0.089, 0.040),
        (0.064, 0.040),
    ]
    create_revolved_y_mesh(
        "Front_Portal_SlewHousing",
        center_gltf=p_portal,
        profile_ry=slew_prof,
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_portal,
        coll=coll,
        segments=48,
        bevel=0.0010,
    )

    # 12 circumferential socket-head slew-ring mounting bolts around r = 0.082 m
    for i in range(12):
        ang = 2.0 * math.pi * i / 12.0
        bx = p_portal.x + 0.081 * math.cos(ang)
        bz = p_portal.z + 0.081 * math.sin(ang)
        create_hex_bolt(
            f"Front_Portal_SlewBolt_{i:02d}",
            pos_gltf=(bx, p_portal.y + 0.040, bz),
            normal_gltf=(0.0, 1.0, 0.0),
            radius=0.0048,
            height=0.0042,
            parent=jnt_portal,
            coll=coll,
        )

    # Harmonic-drive rotary servo drum (exact r = 0.068 m, y in [0.862, 0.895] < 0.900 envelope!)
    create_cylinder_between(
        "Front_Portal_HarmonicServoDrum",
        (p_portal.x, p_portal.y + 0.027, p_portal.z),
        (p_portal.x, p_portal.y + 0.058, p_portal.z),
        radius=0.068,
        radius2=0.064,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=40,
        bevel=0.0018,
        parent=jnt_portal,
        coll=coll,
    )
    # 16 radial heat-sink cooling fins around harmonic servo drum
    bm_fins = bmesh.new()
    for i in range(16):
        ang = 2.0 * math.pi * i / 16.0
        ca, sa = math.cos(ang), math.sin(ang)
        rot_z = Matrix.Rotation(ang, 4, "Z")
        fin_mat = (
            Matrix.Translation((0.0675 * ca, 0.0675 * sa, 0.046))
            @ rot_z
            @ Matrix.Diagonal((0.007, 0.004, 0.018, 1.0))
        )
        bmesh.ops.create_cube(bm_fins, size=1.0, matrix=fin_mat)
    _attach_bm_object(
        "Front_Portal_ServoCoolingFins",
        bm_fins,
        "MAT_TITANIUM_MACHINED",
        jnt_portal,
        coll,
        world_matrix_blender=Matrix.Translation(gltf_to_blender_pos(p_portal)),
        bevel=0.0006,
        bevel_segments=1,
    )

    # Top carbon armored servo cap + bronze encoder bezel (top at y = 0.898 m < 0.900 m!)
    create_cylinder_between(
        "Front_Portal_ServoCap",
        (p_portal.x, p_portal.y + 0.056, p_portal.z),
        (p_portal.x, p_portal.y + 0.062, p_portal.z),
        radius=0.056,
        radius2=0.048,
        mat="MAT_CARBON_MATTE",
        segments=36,
        bevel=0.0014,
        parent=jnt_portal,
        coll=coll,
    )
    create_cylinder_between(
        "Front_Portal_EncoderBoss",
        (p_portal.x, p_portal.y + 0.060, p_portal.z),
        (p_portal.x, p_portal.y + 0.064, p_portal.z),
        radius=0.026,
        mat="MAT_COPPER_COIL",
        segments=24,
        bevel=0.001,
        parent=jnt_portal,
        coll=coll,
    )

    # Emissive Cyan telemetry lock status ring clearly visible around slew/servo shoulder
    create_tube_between(
        "Front_Portal_TelemetryRing_Cyan",
        (p_portal.x, p_portal.y + 0.036, p_portal.z),
        (p_portal.x, p_portal.y + 0.042, p_portal.z),
        outer_radius=0.0735,
        inner_radius=0.066,
        mat="MAT_EMISSIVE_CYAN",
        segments=44,
        bevel=0.0005,
        parent=jnt_portal,
        coll=coll,
    )
    # Emissive Amber hub-unlock warning accent ring near servo cap
    create_tube_between(
        "Front_Portal_TelemetryRing_Amber",
        (p_portal.x, p_portal.y + 0.0545, p_portal.z),
        (p_portal.x, p_portal.y + 0.0585, p_portal.z),
        outer_radius=0.0675,
        inner_radius=0.0615,
        mat="MAT_EMISSIVE_AMBER",
        segments=44,
        bevel=0.0004,
        parent=jnt_portal,
        coll=coll,
    )

    # Fixed solenoid turret guide sleeve around JNT_FRONT_HUB_LOCK ([0, 0.855, 0.995])
    create_tube_between(
        "Front_Portal_LockPinGuide",
        (p_lock.x, p_portal.y + 0.002, p_lock.z),
        (p_lock.x, p_portal.y + 0.034, p_lock.z),
        outer_radius=0.0175,
        inner_radius=0.0105,
        mat="MAT_TITANIUM_MACHINED",
        segments=24,
        bevel=0.0012,
        parent=jnt_portal,
        coll=coll,
    )
    # Gusset fairing tying lock turret into slew housing
    create_box(
        "Front_Portal_LockTurretGusset",
        size_gltf=(0.044, 0.026, 0.042),
        center_gltf=(0.0, p_portal.y + 0.018, 1.012),
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_portal,
        coll=coll,
        bevel=0.002,
    )

    # --- MOVING ELECTROMAGNETIC SHEAR LOCK-PIN (parented to JNT_FRONT_HUB_LOCK) ---
    # Hardened chrome/titanium shear pin extending down into rotating yoke crown detent bore
    create_cylinder_between(
        "Front_HubLock_ShearPin",
        (p_lock.x, p_lock.y - 0.032, p_lock.z),  # y = 0.823 (engaged 12 mm into yoke crown!)
        (p_lock.x, p_lock.y + 0.020, p_lock.z),
        radius=0.0092,
        mat="MAT_STEEL_CHROME_ROD",
        segments=20,
        bevel=0.0012,
        parent=jnt_hub_lock,
        coll=coll,
    )
    # Solenoid copper coil housing & flanged pull-cap (top at y = 0.888 m < 0.900 m!)
    create_cylinder_between(
        "Front_HubLock_SolenoidCollar",
        (p_lock.x, p_lock.y + 0.014, p_lock.z),
        (p_lock.x, p_lock.y + 0.026, p_lock.z),
        radius=0.0145,
        mat="MAT_COPPER_COIL",
        segments=24,
        bevel=0.0012,
        parent=jnt_hub_lock,
        coll=coll,
    )
    create_cylinder_between(
        "Front_HubLock_SolenoidCap",
        (p_lock.x, p_lock.y + 0.024, p_lock.z),
        (p_lock.x, p_lock.y + 0.032, p_lock.z),
        radius=0.0165,
        radius2=0.0135,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        segments=24,
        bevel=0.0012,
        parent=jnt_hub_lock,
        coll=coll,
    )
    create_cylinder_between(
        "Front_HubLock_StatusLens",
        (p_lock.x, p_lock.y + 0.031, p_lock.z),
        (p_lock.x, p_lock.y + 0.0345, p_lock.z),
        radius=0.0085,
        mat="MAT_EMISSIVE_AMBER",
        segments=18,
        bevel=0.0005,
        parent=jnt_hub_lock,
        coll=coll,
    )


# ---------------------------------------------------------------------------
# Sub-Assembly 6: Rotating Inverted CNC U-Yoke Carrier, Stationary Rim-Drive
#                 Stator Core & Twin Radial 6-Piston Bronze Brake Calipers
# ---------------------------------------------------------------------------


def _build_radial_6piston_caliper(
    side_tag: str,
    sx: float,
    axle_gltf: Vector,
    rotor_x_abs: float,
    jnt_hub_pivot: bpy.types.Object,
    coll: bpy.types.Collection,
) -> None:
    """Build a sculpted radial 6-piston bronze monobloc brake caliper strictly coplanar with rotor at x = +-rotor_x_abs.
    Strictly clears spinning rim/spokes/bolts (|x| >= 0.206 m), floating bobbins (r_pad_in = 0.2165 m > 0.2143 m),
    rotor faces (+1.0 mm pads / +2.0 mm jaws), and rim OD (r_bridge_in = 0.2615 m > 0.260 m) across 360 deg!
    """
    # Caliper straddles the rear-upper quadrant of the rotor (centered around angle = 158 deg from +Z)
    ang_c = math.radians(158.0)
    ang_span = math.radians(38.0)  # covers 139..177 deg along rotor arc
    r_pad_in = 0.2165  # +2.0 mm radial clearance above floating bobbins (R_max = 0.2143 m) & carrier (0.209 m)!
    r_bridge_in = 0.2615  # +9.5 mm above rotor OD (0.252 m) & +1.5 mm above rim bead lip (0.260 m)!
    r_body_out = 0.275

    # Lateral jaw positions around rotor disc at rotor_x_abs = 0.220 (disc |x| in [0.2165, 0.2235]):
    # Inner jaw:  [0.2060, 0.2145] (+2.5 mm clear of BeadlockBolts 0.2035, +3.0 mm Spokes 0.2030, +2.0 mm Disc 0.2165!)
    # Outer jaw:  [0.2255, 0.2455] (+2.0 mm clear of Disc 0.2235!)
    # BridgeArch: [0.2060, 0.2455] (cleanly bridges InnerJaw <-> OuterJaw above R = 0.2615!)
    x_in_c = sx * (rotor_x_abs - 0.00975)  # 0.21025
    x_in_w = 0.0085  # [0.2060, 0.2145]
    x_out_c = sx * (rotor_x_abs + 0.0155)  # 0.2355
    x_out_w = 0.0200  # [0.2255, 0.2455]
    x_bridge_c = sx * (rotor_x_abs + 0.00575)  # 0.22575
    x_bridge_w = 0.0395  # [0.2060, 0.2455]

    def _arc_poly_zy(r0: float, r1: float, a0: float, a1: float, steps: int = 8) -> list[tuple[float, float]]:
        pts: list[tuple[float, float]] = []
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((axle_gltf.z + r1 * math.cos(a), axle_gltf.y + r1 * math.sin(a)))
        for i in range(steps, -1, -1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((axle_gltf.z + r0 * math.cos(a), axle_gltf.y + r0 * math.sin(a)))
        return pts

    a0 = ang_c - 0.5 * ang_span
    a1 = ang_c + 0.5 * ang_span

    # Inner & outer caliper body jaws (bronze monobloc casting)
    create_extruded_profile_yz(
        f"Front_Caliper_{side_tag}_InnerJaw",
        _arc_poly_zy(r_pad_in, r_body_out, a0, a1),
        x_center=x_in_c,
        x_thickness=x_in_w,
        mat="MAT_CALIPER_BRONZE",
        parent=jnt_hub_pivot,
        coll=coll,
        bevel=0.0018,
    )
    create_extruded_profile_yz(
        f"Front_Caliper_{side_tag}_OuterJaw",
        _arc_poly_zy(r_pad_in, r_body_out, a0, a1),
        x_center=x_out_c,
        x_thickness=x_out_w,
        mat="MAT_CALIPER_BRONZE",
        parent=jnt_hub_pivot,
        coll=coll,
        bevel=0.0022,
    )
    # Outer caliper bridge arch strictly outside rotor OD & rim lip (r in [0.2615, 0.277])
    create_extruded_profile_yz(
        f"Front_Caliper_{side_tag}_BridgeArch",
        _arc_poly_zy(r_bridge_in, r_body_out + 0.002, a0 + 0.04, a1 - 0.04),
        x_center=x_bridge_c,
        x_thickness=x_bridge_w,
        mat="MAT_CALIPER_BRONZE",
        parent=jnt_hub_pivot,
        coll=coll,
        bevel=0.0018,
    )

    # 3 visible machined titanium piston bore caps on outer jaw (= 6-piston opposed caliper!)
    r_piston = 0.236
    for pi, p_off in enumerate((-0.22, 0.0, 0.22)):
        pa = ang_c + p_off
        py = axle_gltf.y + r_piston * math.sin(pa)
        pz = axle_gltf.z + r_piston * math.cos(pa)
        create_cylinder_between(
            f"Front_Caliper_{side_tag}_PistonCap_{pi}",
            (sx * 0.243, py, pz),
            (sx * 0.2495, py, pz),
            radius=0.0130 if pi == 1 else 0.0115,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0012,
            parent=jnt_hub_pivot,
            coll=coll,
        )

    # Dark sintered ceramic brake pads inside caliper slot (r >= 0.2175 clears bobbins +3.0 mm;
    # |x| in [0.2133, 0.2155] & [0.2245, 0.2267] -> +1.0 mm running gap to rotor disc [0.2165, 0.2235]!)
    pad_poly = _arc_poly_zy(0.2175, 0.2495, a0 + 0.06, a1 - 0.06, steps=6)
    create_extruded_profile_yz(
        f"Front_Caliper_{side_tag}_PadIn",
        pad_poly,
        x_center=sx * (rotor_x_abs - 0.0056),  # 0.2144
        x_thickness=0.0022,
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_hub_pivot,
        coll=coll,
        bevel=0.0005,
    )
    create_extruded_profile_yz(
        f"Front_Caliper_{side_tag}_PadOut",
        pad_poly,
        x_center=sx * (rotor_x_abs + 0.0056),  # 0.2256
        x_thickness=0.0022,
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_hub_pivot,
        coll=coll,
        bevel=0.0005,
    )

    # Twin radial mounting bolts + stanchion lugs anchoring caliper solidly to the U-yoke drop-leg
    for bi, ba in enumerate((a0 + 0.08, a1 - 0.08)):
        py = axle_gltf.y + 0.266 * math.sin(ba)
        pz = axle_gltf.z + 0.266 * math.cos(ba)
        create_cylinder_between(
            f"Front_Caliper_{side_tag}_RadialMountBoss_{bi}",
            (sx * 0.238, py, pz),
            (sx * 0.256, py, pz),
            radius=0.0120,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0014,
            parent=jnt_hub_pivot,
            coll=coll,
        )
        create_hex_bolt(
            f"Front_Caliper_{side_tag}_RadialBolt_{bi}",
            pos_gltf=(sx * 0.256, py, pz),
            normal_gltf=(sx, 0.0, 0.0),
            radius=0.0068,
            height=0.0055,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_hub_pivot,
            coll=coll,
        )

    # Banjo hydraulic fitting & bleed screw on top-rear of caliper body
    banjo_a = a0 + 0.06
    banjo_y = axle_gltf.y + 0.276 * math.sin(banjo_a)
    banjo_z = axle_gltf.z + 0.276 * math.cos(banjo_a)
    create_cylinder_between(
        f"Front_Caliper_{side_tag}_BanjoFitting",
        (sx * 0.234, banjo_y, banjo_z),
        (sx * 0.250, banjo_y, banjo_z),
        radius=0.0072,
        mat="MAT_FASTENER_STEEL",
        segments=14,
        bevel=0.001,
        parent=jnt_hub_pivot,
        coll=coll,
    )


def build_inverted_u_yoke_and_stator(
    jnt_hub_pivot: bpy.types.Object,
    datums: dict[str, list[float]],
    coll: bpy.types.Collection,
) -> None:
    """Build the rotating inverted CNC U-yoke carrier, stationary hubless copper stator core & radial calipers."""
    p_portal = Vector(datums["DATUM_FRONT_PORTAL_TRUNNION"])  # [0, 0.835, 1.075]
    p_axle = Vector(datums["DATUM_FRONT_AXLE"])  # [0, 0.390, 1.075]

    # 1. Coaxial slew-bearing inner race & shear-pin detent flange (y in [0.809, 0.834], r = 0.096 m!)
    # Leaves 4.0 mm solid annular wall outside all four dia-24 mm (r=0.012 m) detent bores at r=0.080 m -> ZERO slivers!
    inner_race = create_cylinder_between(
        "Front_UYoke_SlewInnerRace",
        (p_portal.x, 0.809, p_portal.z),
        (p_portal.x, 0.834, p_portal.z),
        radius=0.096,
        radius2=0.096,
        mat="MAT_TITANIUM_MACHINED",
        segments=48,
        bevel=0.0,
        parent=jnt_hub_pivot,
        coll=coll,
    )
    # Boolean-drill all four dia-24 mm (r = 0.012 m) through-detent bores at (0, +-0.080) & (+-0.080, 0) BEFORE bevel!
    for dtag, dx, dz in (
        ("0deg", 0.0, -0.080),
        ("180deg", 0.0, 0.080),
        ("90degL", 0.080, 0.0),
        ("90degR", -0.080, 0.0),
    ):
        bm_d = bmesh.new()
        bmesh.ops.create_cone(bm_d, cap_ends=True, segments=24, radius1=0.0120, radius2=0.0120, depth=0.048)
        dm = bpy.data.meshes.new(f"_TmpDetentRace_{dtag}")
        bm_d.to_mesh(dm)
        bm_d.free()
        dc = bpy.data.objects.new(f"_TmpDetentRace_{dtag}", dm)
        bpy.context.scene.collection.objects.link(dc)
        dc.location = gltf_to_blender_pos((p_portal.x + dx, 0.8215, p_portal.z + dz))
        _boolean_cut_clean(inner_race, dc, operation="DIFFERENCE", cleanup=True)
    inner_race.modifiers.clear()
    _cleanup_mesh_degenerate(inner_race, dist=3e-4)
    finish_hard_surface(inner_race, bevel_width=0.0007, bevel_segments=1, angle_limit_deg=38.0, weighted_normal=True)

    # 2. Heavy sculpted transverse U-yoke crown bridge (y in [0.809, 0.831] -> +7.0 mm Crab-Strafe clearance under
    # SwanNeckSpar & +29 mm above tire; z in [p_portal.z-0.060, p_portal.z+0.062] clears (0, +-0.080) bores,
    # and matching dia-24 mm bores are boolean-drilled at (+-0.080, 0) so ShearPin engages cleanly at +-90 deg!)
    crown_xz = [
        (-0.262, p_portal.z - 0.048),
        (-0.262, p_portal.z + 0.052),
        (-0.185, p_portal.z + 0.062),
        (0.185, p_portal.z + 0.062),
        (0.262, p_portal.z + 0.052),
        (0.262, p_portal.z - 0.048),
        (0.165, p_portal.z - 0.060),
        (-0.165, p_portal.z - 0.060),
    ]
    crown_bridge = create_extruded_profile_xz(
        "Front_UYoke_CrownBridge",
        crown_xz,
        y_center=0.820,
        y_thickness=0.022,
        mat="MAT_TITANIUM_MACHINED",
        parent=jnt_hub_pivot,
        coll=coll,
        bevel=0.0,
    )
    for dtag, dx, dz in (("90degL", 0.080, 0.0), ("90degR", -0.080, 0.0)):
        bm_d = bmesh.new()
        bmesh.ops.create_cone(bm_d, cap_ends=True, segments=24, radius1=0.0120, radius2=0.0120, depth=0.048)
        dm = bpy.data.meshes.new(f"_TmpDetentCrown_{dtag}")
        bm_d.to_mesh(dm)
        bm_d.free()
        dc = bpy.data.objects.new(f"_TmpDetentCrown_{dtag}", dm)
        bpy.context.scene.collection.objects.link(dc)
        dc.location = gltf_to_blender_pos((p_portal.x + dx, 0.820, p_portal.z + dz))
        _boolean_cut_clean(crown_bridge, dc, operation="DIFFERENCE", cleanup=True)
    crown_bridge.modifiers.clear()
    _cleanup_mesh_degenerate(crown_bridge, dist=3e-4)
    finish_hard_surface(crown_bridge, bevel_width=0.0020, bevel_segments=1, angle_limit_deg=35.0, weighted_normal=True)

    # Stealth carbon leading-edge fender lip on front of U-yoke crown (y in [0.811, 0.821] < 0.823 lock pin & > 0.805!)
    fender_xz = [
        (-0.195, p_portal.z + 0.058),
        (-0.145, p_portal.z + 0.145),
        (0.145, p_portal.z + 0.145),
        (0.195, p_portal.z + 0.058),
    ]
    create_extruded_profile_xz(
        "Front_UYoke_CrownAeroLip",
        fender_xz,
        y_center=0.816,
        y_thickness=0.010,
        mat="MAT_ARMOR_CERAMIC",
        parent=jnt_hub_pivot,
        coll=coll,
        bevel=0.0018,
    )

    # 3. Twin heavy inverted CNC outboard drop-legs (inner face |x| >= 0.233 m > 0.230 m spec!)
    leg_zy = [
        (p_axle.z - 0.058, 0.826),
        (p_axle.z - 0.068, 0.715),
        (p_axle.z - 0.088, 0.575),
        (p_axle.z - 0.104, 0.455),
        (p_axle.z - 0.078, 0.340),
        (p_axle.z - 0.042, 0.318),
        (p_axle.z + 0.036, 0.318),
        (p_axle.z + 0.074, 0.358),
        (p_axle.z + 0.076, 0.430),
        (p_axle.z + 0.054, 0.565),
        (p_axle.z + 0.058, 0.720),
        (p_axle.z + 0.056, 0.826),
    ]

    # Exact caliper radial mount angles matching _build_radial_6piston_caliper (ang_c=158, span=38)
    cal_a_up = math.radians(158.0 - 19.0) + 0.08
    cal_a_lo = math.radians(158.0 + 19.0) - 0.08
    cal_banjo_a = math.radians(158.0 - 19.0) + 0.06

    for side_tag, sx in (("L", 1.0), ("R", -1.0)):
        # Main machined billet drop-leg (x in [0.233, 0.263] -> inner face 0.233 >= 0.230!)
        leg = create_extruded_profile_yz(
            f"Front_UYoke_DropLeg_{side_tag}",
            leg_zy,
            x_center=sx * 0.248,
            x_thickness=0.030,
            mat="MAT_TITANIUM_MACHINED",
            parent=jnt_hub_pivot,
            coll=coll,
            bevel=0.0024,
        )
        # Carve 3 beveled CNC truss lightening pockets cleanly through each drop-leg
        for pi, (pz_off, py, pr) in enumerate(
            (
                (-0.008, 0.735, 0.024),
                (-0.016, 0.640, 0.023),
                (-0.022, 0.545, 0.021),
            )
        ):
            cutter = _create_cylinder_cutter_x(
                f"_TmpLegCut_{side_tag}_{pi}",
                x_center=sx * 0.248,
                x_depth=0.050,
                y_gltf=py,
                z_gltf=p_axle.z + pz_off,
                radius=pr,
                segments=20,
            )
            _boolean_cut_clean(leg, cutter, operation="DIFFERENCE")

        # Twin CNC radial caliper stanchion arms (x = +-0.256, cleanly outboard of caliper outer jaw 0.2455!)
        p_cal_up = (
            sx * 0.256,
            p_axle.y + 0.266 * math.sin(cal_a_up),
            p_axle.z + 0.266 * math.cos(cal_a_up),
        )
        p_cal_lo = (
            sx * 0.256,
            p_axle.y + 0.266 * math.sin(cal_a_lo),
            p_axle.z + 0.266 * math.cos(cal_a_lo),
        )
        create_cylinder_between(
            f"Front_UYoke_CaliperStrutUpper_{side_tag}",
            (sx * 0.254, 0.605, p_axle.z - 0.072),
            p_cal_up,
            radius=0.0125,
            radius2=0.011,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0014,
            parent=jnt_hub_pivot,
            coll=coll,
        )
        create_cylinder_between(
            f"Front_UYoke_CaliperStrutLower_{side_tag}",
            (sx * 0.254, 0.372, p_axle.z - 0.068),
            p_cal_lo,
            radius=0.013,
            radius2=0.011,
            mat="MAT_TITANIUM_MACHINED",
            segments=18,
            bevel=0.0014,
            parent=jnt_hub_pivot,
            coll=coll,
        )
        # Web tie bar bridging the two caliper stanchions cleanly behind the caliper outer jaw
        create_cylinder_between(
            f"Front_UYoke_CaliperStrutTie_{side_tag}",
            (sx * 0.256, 0.480, p_axle.z - 0.088),
            p_cal_lo,
            radius=0.0095,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=14,
            bevel=0.001,
            parent=jnt_hub_pivot,
            coll=coll,
        )

        # Sleek beveled stealth ceramic leading-edge fairing strip on front edge of drop-leg
        cheek_zy = [
            (p_axle.z + 0.022, 0.818),
            (p_axle.z + 0.018, 0.675),
            (p_axle.z + 0.020, 0.495),
            (p_axle.z + 0.066, 0.475),
            (p_axle.z + 0.060, 0.680),
            (p_axle.z + 0.056, 0.818),
        ]
        create_extruded_profile_yz(
            f"Front_UYoke_ArmorCheek_{side_tag}",
            cheek_zy,
            x_center=sx * 0.266,
            x_thickness=0.010,
            mat="MAT_ARMOR_CERAMIC",
            parent=jnt_hub_pivot,
            coll=coll,
            bevel=0.0022,
        )
        # 3 socket bolts along leading-edge armor trim
        for bi, (bz_off, by) in enumerate(((0.039, 0.790), (0.039, 0.648), (0.042, 0.510))):
            create_hex_bolt(
                f"Front_UYoke_CheekBolt_{side_tag}_{bi}",
                pos_gltf=(sx * 0.271, by, p_axle.z + bz_off),
                normal_gltf=(sx, 0.0, 0.0),
                radius=0.0052,
                height=0.0040,
                parent=jnt_hub_pivot,
                coll=coll,
            )

        # Massive machined hubless-carrier outer ring housing at axle height (r_outer = 0.078 m, OPEN hollow core!)
        create_tube_between(
            f"Front_UYoke_CarrierBossRing_{side_tag}",
            (sx * 0.233, p_axle.y, p_axle.z),
            (sx * 0.276, p_axle.y, p_axle.z),
            outer_radius=0.078,
            inner_radius=0.042,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=32,
            bevel=0.002,
            parent=jnt_hub_pivot,
            coll=coll,
        )
        # Anodized gold accent ring on outer carrier housing
        create_tube_between(
            f"Front_UYoke_CarrierAccentRing_{side_tag}",
            (sx * 0.274, p_axle.y, p_axle.z),
            (sx * 0.280, p_axle.y, p_axle.z),
            outer_radius=0.066,
            inner_radius=0.052,
            mat="MAT_COPPER_COIL",
            segments=32,
            bevel=0.001,
            parent=jnt_hub_pivot,
            coll=coll,
        )
        # 6 bolts around outer carrier housing face
        for bi in range(6):
            ang = 2.0 * math.pi * bi / 6.0
            create_hex_bolt(
                f"Front_UYoke_CarrierBolt_{side_tag}_{bi}",
                pos_gltf=(
                    sx * 0.276,
                    p_axle.y + 0.068 * math.sin(ang),
                    p_axle.z + 0.068 * math.cos(ang),
                ),
                normal_gltf=(sx, 0.0, 0.0),
                radius=0.0055,
                height=0.0045,
                parent=jnt_hub_pivot,
                coll=coll,
            )

        # 3 sculpted radial stator-support spider arms passing cleanly INSIDE rotor bore (R <= 0.173 < 0.185!)
        for ai, a_deg in enumerate((25.0, 145.0, 265.0)):
            ar = math.radians(a_deg)
            p_outer_arm = (
                sx * 0.242,
                p_axle.y + 0.064 * math.sin(ar),
                p_axle.z + 0.064 * math.cos(ar),
            )
            p_inner_stator = (
                sx * 0.168,
                p_axle.y + 0.162 * math.sin(ar),
                p_axle.z + 0.162 * math.cos(ar),
            )
            create_cylinder_between(
                f"Front_UYoke_StatorSpiderArm_{side_tag}_{ai}",
                p_outer_arm,
                p_inner_stator,
                radius=0.0135,
                radius2=0.0115,
                mat="MAT_TITANIUM_MACHINED",
                segments=16,
                bevel=0.0014,
                parent=jnt_hub_pivot,
                coll=coll,
            )

        # Build radial 6-piston bronze brake caliper strictly coplanar with rotor at x = +-0.220 m!
        _build_radial_6piston_caliper(
            side_tag=side_tag,
            sx=sx,
            axle_gltf=p_axle,
            rotor_x_abs=0.220,
            jnt_hub_pivot=jnt_hub_pivot,
            coll=coll,
        )

        # Crown bulkhead exit collar + braided steel brake hose routed cleanly down drop-leg into caliper banjo
        create_hex_bolt(
            f"Front_UYoke_HoseBulkhead_{side_tag}",
            pos_gltf=(sx * 0.148, 0.818, p_axle.z - 0.058),
            normal_gltf=(sx * 0.3, 0.0, -0.95),
            radius=0.0068,
            height=0.0055,
            mat="MAT_FASTENER_STEEL",
            parent=jnt_hub_pivot,
            coll=coll,
        )
        banjo_y = p_axle.y + 0.276 * math.sin(cal_banjo_a)
        banjo_z = p_axle.z + 0.276 * math.cos(cal_banjo_a)
        create_braided_hose(
            f"Front_UYoke_CaliperHose_{side_tag}",
            waypoints_gltf=[
                (sx * 0.145, 0.818, p_axle.z - 0.056),
                (sx * 0.248, 0.785, p_axle.z - 0.064),
                (sx * 0.258, 0.670, p_axle.z - 0.088),
                (sx * 0.252, banjo_y + 0.042, banjo_z + 0.062),
                (sx * 0.244, banjo_y, banjo_z),
            ],
            radius=0.0048,
            mat="MAT_BRAIDED_HOSE",
            parent=jnt_hub_pivot,
            coll=coll,
        )

    # 4. Stationary Hubless / Hollow-Core Rim-Drive Electromagnetic Stator Core + Cross-Roller Bearing Track!
    # Leaves a bold open hollow bore R_inner = 0.146 m straight through the wheel while housing 24 wound copper coils
    # strictly inside R_max = 0.1778 m <= 0.179 m (>= 7.2 mm genuine electromagnetic air gap inside R_in = 0.185 m!)
    stator_housing_prof = [
        (-0.180, 0.146),
        (0.180, 0.146),
        (0.180, 0.166),
        (0.156, 0.166),
        (0.156, 0.159),
        (-0.156, 0.159),
        (-0.156, 0.166),
        (-0.180, 0.166),
    ]
    create_revolved_x_mesh(
        "Front_Hubless_StatorCoreHousing",
        center_gltf=p_axle,
        profile_xr=stator_housing_prof,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_hub_pivot,
        coll=coll,
        segments=48,
        bevel=0.0010,
        bevel_segments=1,
    )
    # 24 stationary wound copper electromagnetic stator coils (rot_x uses -ang to align radial axis exactly ->
    # R_face = 0.1775 m, R_corner = 0.1778 m <= 0.179 m -> genuine +7.2 mm air gap inside R_in = 0.185 m!)
    bm_coils = bmesh.new()
    for ci in range(24):
        ang = 2.0 * math.pi * ci / 24.0
        r_coil = 0.1680
        rot_x = Matrix.Rotation(-ang, 4, "X")
        c_mat = (
            Matrix.Translation((0.0, -r_coil * math.cos(ang), r_coil * math.sin(ang)))
            @ rot_x
            @ Matrix.Diagonal((0.296, 0.019, 0.020, 1.0))
        )
        bmesh.ops.create_cube(bm_coils, size=1.0, matrix=c_mat)
    _attach_bm_object(
        "Front_Hubless_CopperStatorCoils",
        bm_coils,
        "MAT_COPPER_COIL",
        jnt_hub_pivot,
        coll,
        world_matrix_blender=Matrix.Translation(gltf_to_blender_pos(p_axle)),
        bevel=0.0012,
        bevel_segments=1,
    )

    # Twin outboard thin-section hubless cross-roller bearing inner races, 36 chrome rollers, cage & labyrinth dust seals
    # spanning R = 0.165..0.1835 m (crisp +1.5 mm running gap to spinning rim outer bearing race at R = 0.1850 m!)
    bm_rollers = bmesh.new()
    rot_y90 = Matrix.Rotation(math.pi * 0.5, 4, "Y")
    for side_tag, sx in (("L", 1.0), ("R", -1.0)):
        # Machined titanium inner bearing race seated on StatorCoreHousing shoulder (|x| in [0.156, 0.180])
        create_tube_between(
            f"Front_Hubless_BearingInnerRace_{side_tag}",
            (sx * 0.156, p_axle.y, p_axle.z),
            (sx * 0.180, p_axle.y, p_axle.z),
            outer_radius=0.1758,
            inner_radius=0.1650,
            mat="MAT_TITANIUM_MACHINED",
            segments=48,
            bevel=0.0008,
            parent=jnt_hub_pivot,
            coll=coll,
        )
        # Bronze/copper bearing roller retainer cage ring
        create_tube_between(
            f"Front_Hubless_BearingCage_{side_tag}",
            (sx * 0.164, p_axle.y, p_axle.z),
            (sx * 0.172, p_axle.y, p_axle.z),
            outer_radius=0.1818,
            inner_radius=0.1770,
            mat="MAT_COPPER_COIL",
            segments=48,
            bevel=0.0005,
            parent=jnt_hub_pivot,
            coll=coll,
        )
        # Outboard dark anodized labyrinth dust seal bridging stator shoulder across R=0.165..0.1835 m
        create_tube_between(
            f"Front_Hubless_LabyrinthSeal_{side_tag}",
            (sx * 0.1765, p_axle.y, p_axle.z),
            (sx * 0.1815, p_axle.y, p_axle.z),
            outer_radius=0.1835,
            inner_radius=0.1650,
            mat="MAT_ALUMINUM_DARK_ANODIZED",
            segments=48,
            bevel=0.0006,
            parent=jnt_hub_pivot,
            coll=coll,
        )
        # 36 hardened chrome cylindrical bearing rollers per side (R_max = 0.1795 + 0.0038 = 0.1833 < 0.1850!)
        for ri in range(36):
            rang = 2.0 * math.pi * ri / 36.0
            r_roll = 0.1795
            rm = Matrix.Translation((sx * 0.168, -r_roll * math.cos(rang), r_roll * math.sin(rang))) @ rot_y90
            bmesh.ops.create_cone(
                bm_rollers,
                cap_ends=True,
                segments=10,
                radius1=0.0038,
                radius2=0.0038,
                depth=0.0110,
                matrix=rm,
            )
    _attach_bm_object(
        "Front_Hubless_CrossRollers",
        bm_rollers,
        "MAT_STEEL_CHROME_ROD",
        jnt_hub_pivot,
        coll,
        world_matrix_blender=Matrix.Translation(gltf_to_blender_pos(p_axle)),
        bevel=0.0004,
        bevel_segments=1,
    )

    # Inner hollow-bore titanium cooling rib rings on stator inner wall (clean alphanumeric names -> P2-1!)
    for rtag, xi in (("R", -0.115), ("C", 0.0), ("L", 0.115)):
        create_tube_between(
            f"Front_Hubless_BoreRib_{rtag}",
            (xi - 0.012, p_axle.y, p_axle.z),
            (xi + 0.012, p_axle.y, p_axle.z),
            outer_radius=0.148,
            inner_radius=0.140,
            mat="MAT_TITANIUM_MACHINED",
            segments=40,
            bevel=0.0008,
            parent=jnt_hub_pivot,
            coll=coll,
        )


# ---------------------------------------------------------------------------
# Sub-Assembly 7: Spinning Oversized Batpod Tire (0.78 m x 0.42 m),
#                 Hollow-Core Rim-Drive Ring & Drilled/Slotted Brake Rotors
# ---------------------------------------------------------------------------


def _build_batpod_directional_tread(
    axle_gltf: Vector,
    jnt_wheel_spin: bpy.types.Object,
    coll: bpy.types.Collection,
) -> None:
    """Build 32 arrayed sculpted directional chevron tread lug pairs + armored sidewall traction ribs.
    Outer lug crowns hit EXACT radius R = 0.39000 m at the bottom contact patch -> y_min = 0.00000 m!
    """
    R_OUTER = 0.39000
    R_BASE = 0.3765  # embeds 3-4 mm cleanly into tire carcass (carcass crown = 0.3805 m)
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
        taper_x: float = 0.004,
        taper_th: float = 0.012,
    ) -> None:
        """Create a 3-segment curved trapezoidal tread block sitting cleanly on the cylindrical tire crown."""
        arc_steps = 2
        bot_in: list[bmesh.types.BMVert] = []
        bot_out: list[bmesh.types.BMVert] = []
        top_in: list[bmesh.types.BMVert] = []
        top_out: list[bmesh.types.BMVert] = []

        sgn = 1.0 if x_out >= x_in else -1.0
        for s in range(arc_steps + 1):
            f = s / arc_steps
            # Base spans full th0..th1; crown narrows slightly by taper_th for realistic angled lug flanks
            t_b = th0 + (th1 - th0) * f
            t_t = (th0 + taper_th) + ((th1 - taper_th) - (th0 + taper_th)) * f

            # Chevron sweep: outer edge trails behind inner edge by skew_rad (forward V-chevron!)
            ti_b = t_b
            to_b = t_b + skew_rad
            ti_t = t_t
            to_t = t_t + skew_rad

            xi_t = x_in + sgn * taper_x
            xo_t = x_out - sgn * taper_x

            bot_in.append(bm.verts.new((x_in, -r_base_in * math.cos(ti_b), r_base_in * math.sin(ti_b))))
            bot_out.append(bm.verts.new((x_out, -r_base_out * math.cos(to_b), r_base_out * math.sin(to_b))))
            top_in.append(bm.verts.new((xi_t, -r_top_in * math.cos(ti_t), r_top_in * math.sin(ti_t))))
            top_out.append(bm.verts.new((xo_t, -r_top_out * math.cos(to_t), r_top_out * math.sin(to_t))))

        for s in range(arc_steps):
            # Top crown face
            bm.faces.new((top_in[s], top_out[s], top_out[s + 1], top_in[s + 1]))
            # Bottom face
            bm.faces.new((bot_in[s + 1], bot_out[s + 1], bot_out[s], bot_in[s]))
            # Inner sidewall
            bm.faces.new((bot_in[s], top_in[s], top_in[s + 1], bot_in[s + 1]))
            # Outer sidewall
            bm.faces.new((bot_out[s + 1], top_out[s + 1], top_out[s], bot_out[s]))

        # Leading & trailing lug end caps
        bm.faces.new((bot_in[0], bot_out[0], top_out[0], top_in[0]))
        bm.faces.new((bot_out[-1], bot_in[-1], top_in[-1], top_out[-1]))

    for k in range(N_LUGS):
        # k = 0 centers right on theta = -pi/2 (exact bottom ground contact patch y = 0.0000 m!)
        th_c = -0.5 * math.pi + k * dtheta
        half_ang = dtheta * 0.36

        for sx in (1.0, -1.0):
            # Subtle 18% L/R phase stagger on alternate halves looks authentically engineered,
            # while keeping k=0 left inner chevron centered at EXACT -pi/2 for exact y = 0.0000 m!
            phase = 0.0 if sx > 0 else dtheta * 0.22
            tc = th_c + phase

            # Primary central directional chevron bar (|x| in [0.0055, 0.134], exact R = 0.39000 m at inner crown!)
            _add_curved_block(
                x_in=sx * 0.0055,
                x_out=sx * 0.134,
                th0=tc - half_ang,
                th1=tc + half_ang,
                r_base_in=R_BASE,
                r_base_out=R_BASE - 0.002,
                r_top_in=R_OUTER,
                r_top_out=R_OUTER - 0.0025,
                skew_rad=0.145,  # aggressive Batpod V-chevron sweep
                taper_x=0.0035,
                taper_th=0.009,
            )

            # Aggressive stepped outboard shoulder traction block (|x| in [0.144, 0.194])
            _add_curved_block(
                x_in=sx * 0.144,
                x_out=sx * 0.196,
                th0=tc + 0.105 - half_ang * 0.85,
                th1=tc + 0.105 + half_ang * 0.85,
                r_base_in=R_BASE - 0.004,
                r_base_out=0.358,
                r_top_in=R_OUTER - 0.0055,
                r_top_out=0.371,
                skew_rad=0.055,
                taper_x=0.004,
                taper_th=0.009,
            )

    # 32 armored sidewall traction ribs per side (strictly |x| <= 0.2100 m!)
    for k in range(N_LUGS):
        ang = -0.5 * math.pi + k * dtheta
        ca, sa = math.cos(ang), math.sin(ang)
        rot_x = Matrix.Rotation(ang, 4, "X")
        for sx in (1.0, -1.0):
            r_rib = 0.324
            rib_m = (
                Matrix.Translation((sx * 0.2065, -r_rib * ca, r_rib * sa))
                @ rot_x
                @ Matrix.Diagonal((0.007, 0.058, 0.016, 1.0))
            )
            bmesh.ops.create_cube(bm, size=1.0, matrix=rib_m)

    _attach_bm_object(
        "Front_Tire_DirectionalTreadBlocks",
        bm,
        "MAT_TIRE_RUBBER",
        jnt_wheel_spin,
        coll,
        world_matrix_blender=Matrix.Translation(gltf_to_blender_pos(axle_gltf)),
        bevel=0.0012,
        bevel_segments=1,
        angle_limit_deg=42.0,
        weighted_normal=True,
    )


def _build_drilled_slotted_rotor(
    side_tag: str,
    sx: float,
    axle_gltf: Vector,
    rotor_x_abs: float,
    jnt_wheel_spin: bpy.types.Object,
    coll: bpy.types.Collection,
) -> None:
    """Build a ventilated cross-drilled & slotted stainless brake rotor strictly centered at x = +-rotor_x_abs."""
    x_c = sx * rotor_x_abs  # +-0.220 m
    half_t = 0.0035  # 7.0 mm thick disc -> [0.2165, 0.2235]

    # 1. Main stainless friction ring (R in [0.206, 0.252])
    rotor_prof = [
        (x_c - half_t, 0.206),
        (x_c + half_t, 0.206),
        (x_c + half_t, 0.252),
        (x_c - half_t, 0.252),
    ]
    rotor_disc = create_revolved_x_mesh(
        f"Front_BrakeRotor_{side_tag}_Disc",
        center_gltf=axle_gltf,
        profile_xr=rotor_prof,
        mat="MAT_ROTOR_STEEL",
        parent=jnt_wheel_spin,
        coll=coll,
        segments=64,
        bevel=0.0,
    )

    # Batched single-boolean cutter with 36 cross-drilled holes (8-seg) + 12 angled radial slots!
    bm_cut = bmesh.new()
    rot_y90 = Matrix.Rotation(math.pi * 0.5, 4, "Y")
    for s in range(12):
        base_ang = 2.0 * math.pi * s / 12.0
        # 3 staggered drill holes per sector cleanly inside pad sweep track R in [0.2175, 0.2495]
        for hi, (hr, ha_off) in enumerate(((0.221, 0.05), (0.233, 0.13), (0.244, 0.21))):
            ha = base_ang + ha_off
            hm = Matrix.Translation((x_c, -hr * math.cos(ha), hr * math.sin(ha))) @ rot_y90
            bmesh.ops.create_cone(
                bm_cut,
                cap_ends=True,
                segments=8,
                radius1=0.0034,
                radius2=0.0034,
                depth=0.022,
                matrix=hm,
            )
        # 1 swept cooling evacuation slot per sector (12 slots total)
        sa = base_ang + 0.34
        r_slot = 0.232
        slot_rot = Matrix.Rotation(-sa + 0.42, 4, "X")
        sm = (
            Matrix.Translation((x_c, -r_slot * math.cos(sa), r_slot * math.sin(sa)))
            @ slot_rot
            @ Matrix.Diagonal((0.022, 0.030, 0.0036, 1.0))
        )
        bmesh.ops.create_cube(bm_cut, size=1.0, matrix=sm)

    cut_mesh = bpy.data.meshes.new(f"_TmpRotorVentCut_{side_tag}")
    bm_cut.to_mesh(cut_mesh)
    bm_cut.free()
    cut_obj = bpy.data.objects.new(f"_TmpRotorVentCut_{side_tag}", cut_mesh)
    bpy.context.scene.collection.objects.link(cut_obj)
    cut_obj.location = gltf_to_blender_pos(axle_gltf)
    _boolean_cut_clean(rotor_disc, cut_obj, operation="DIFFERENCE", cleanup=True)
    rotor_disc.modifiers.clear()
    _cleanup_mesh_degenerate(rotor_disc, dist=2.5e-4)
    finish_hard_surface(rotor_disc, bevel_width=0.0005, bevel_segments=1, angle_limit_deg=35.0, weighted_normal=True)

    # 2. Anodized inner brake rotor carrier ring (R <= 0.2090 m -> +7.5 mm radial clearance below Caliper r_pad_in=0.2165!)
    carrier_prof = [
        (sx * 0.196, 0.189),
        (sx * 0.215, 0.193),
        (sx * 0.220, 0.209),
        (sx * 0.214, 0.209),
        (sx * 0.209, 0.196),
        (sx * 0.194, 0.196),
    ]
    create_revolved_x_mesh(
        f"Front_BrakeRotor_{side_tag}_CarrierRing",
        center_gltf=axle_gltf,
        profile_xr=carrier_prof,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_wheel_spin,
        coll=coll,
        segments=48,
        bevel=0.0008,
        bevel_segments=1,
    )

    # 3. 10 machined gold floating-rotor bobbins linking carrier ring to stainless disc at R = 0.2075 m (R_max = 0.2143 m)
    bm_bob = bmesh.new()
    for bi in range(10):
        ang = 2.0 * math.pi * bi / 10.0
        r_b = 0.2075
        bm_m = Matrix.Translation((x_c, -r_b * math.cos(ang), r_b * math.sin(ang))) @ rot_y90
        bmesh.ops.create_cone(
            bm_bob,
            cap_ends=True,
            segments=12,
            radius1=0.0068,
            radius2=0.0068,
            depth=0.0098,
            matrix=bm_m,
        )
    _attach_bm_object(
        f"Front_BrakeRotor_{side_tag}_FloatingBobbins",
        bm_bob,
        "MAT_COPPER_COIL",
        jnt_wheel_spin,
        coll,
        world_matrix_blender=Matrix.Translation(gltf_to_blender_pos(axle_gltf)),
        bevel=0.0008,
        bevel_segments=1,
    )


def build_front_wheel_assembly(
    jnt_wheel_spin: bpy.types.Object,
    datums: dict[str, list[float]],
    coll: bpy.types.Collection,
) -> None:
    """Build the 0.78 m x 0.42 m Batpod tire, hollow-core rim-drive ring & twin drilled brake rotors."""
    p_axle = Vector(datums["DATUM_FRONT_AXLE"])  # [0, 0.39, 1.075]

    # 1. Sculpted rounded-square-shoulder Batpod tire carcass (width 0.412 m base + ribs -> 0.420 m max;
    #    crown base r = 0.3820 m with recessed center stability rib at 0.3855 m -> chevron lugs hit EXACT R = 0.39000 m!)
    half_prof_pos = [
        (0.188, 0.252),  # inner bead seat inside rim flange
        (0.196, 0.264),  # rim bead lip transition
        (0.204, 0.292),  # lower sidewall bulge
        (0.2065, 0.326),  # mid sidewall (ribs bring outer extent to exact 0.210 m!)
        (0.202, 0.356),  # rounded tactical shoulder
        (0.190, 0.371),  # shoulder crown transition
        (0.165, 0.3780),  # outer tread belt
        (0.110, 0.3805),  # mid tread belt
        (0.045, 0.3818),  # inner tread belt
        (0.006, 0.3820),  # central drainage channel floor
        (0.003, 0.3855),  # subtle raised center stability spine rib
        (0.000, 0.3858),  # center spine apex
    ]
    # Mirror to complete symmetric closed tire cross-section (inner cavity wall returns at r = 0.250)
    tire_prof = (
        list(reversed([(-x, r) for x, r in half_prof_pos if x > 1e-6]))
        + half_prof_pos
        + [(0.186, 0.250), (-0.186, 0.250)]
    )
    create_revolved_x_mesh(
        "Front_Tire_Carcass",
        center_gltf=p_axle,
        profile_xr=tire_prof,
        mat="MAT_TIRE_RUBBER",
        parent=jnt_wheel_spin,
        coll=coll,
        segments=64,
        bevel=0.0,
        weighted_normal=True,
    )

    # 2. 32 arrayed directional chevron tread lug pairs + shoulder blocks + sidewall traction ribs
    _build_batpod_directional_tread(p_axle, jnt_wheel_spin, coll)

    # 3. Spinning Hollow-Core Rim-Drive Outer Ring (R_inner = 0.185 m, R_outer = 0.255 m, flanged lips at 0.260 m!)
    rim_prof = [
        (-0.200, 0.185),
        (0.200, 0.185),
        (0.200, 0.258),
        (0.191, 0.260),
        (0.185, 0.254),
        (0.185, 0.244),
        (-0.185, 0.244),
        (-0.185, 0.254),
        (-0.191, 0.260),
        (-0.200, 0.258),
    ]
    create_revolved_x_mesh(
        "Front_RimDrive_OuterBarrel",
        center_gltf=p_axle,
        profile_xr=rim_prof,
        mat="MAT_ALUMINUM_DARK_ANODIZED",
        parent=jnt_wheel_spin,
        coll=coll,
        segments=64,
        bevel=0.0012,
    )

    # Inner titanium magnetic rotor sleeve lining R = 0.185 m bore directly over the 24 copper stator coils
    # (rotates with +7.2 mm electromagnetic air gap outside stationary copper coils R_max = 0.1778 m!)
    create_tube_between(
        "Front_RimDrive_MagneticRotorSleeve",
        (-0.154, p_axle.y, p_axle.z),
        (0.154, p_axle.y, p_axle.z),
        outer_radius=0.191,
        inner_radius=0.185,
        mat="MAT_TITANIUM_MACHINED",
        segments=48,
        bevel=0.0008,
        parent=jnt_wheel_spin,
        coll=coll,
    )
    # Twin spinning hubless cross-roller bearing outer races seated in rim bore (R_in = 0.1850 m -> +1.5 mm crisp gap
    # outside stationary cross-rollers & labyrinth seal at R_max = 0.1835 m!)
    for side_tag, sx in (("L", 1.0), ("R", -1.0)):
        create_tube_between(
            f"Front_RimDrive_BearingOuterRace_{side_tag}",
            (sx * 0.156, p_axle.y, p_axle.z),
            (sx * 0.184, p_axle.y, p_axle.z),
            outer_radius=0.192,
            inner_radius=0.185,
            mat="MAT_TITANIUM_MACHINED",
            segments=48,
            bevel=0.0008,
            parent=jnt_wheel_spin,
            coll=coll,
        )

    # 16 angled CNC forged turbine-spoke fins + 24 perimeter beadlock bolts on both rim faces
    bm_spokes = bmesh.new()
    bm_bolts = bmesh.new()
    rot_y90 = Matrix.Rotation(math.pi * 0.5, 4, "Y")
    for sx in (1.0, -1.0):
        for si in range(16):
            ang = 2.0 * math.pi * si / 16.0
            r_sp = 0.221
            rot_x = Matrix.Rotation(ang + sx * 0.24, 4, "X")
            sm = (
                Matrix.Translation((sx * 0.199, -r_sp * math.cos(ang), r_sp * math.sin(ang)))
                @ rot_x
                @ Matrix.Diagonal((0.008, 0.056, 0.011, 1.0))
            )
            bmesh.ops.create_cube(bm_spokes, size=1.0, matrix=sm)

        for bi in range(24):
            ang = 2.0 * math.pi * bi / 24.0
            r_bl = 0.251
            bm_m = Matrix.Translation((sx * 0.201, -r_bl * math.cos(ang), r_bl * math.sin(ang))) @ rot_y90
            bmesh.ops.create_cone(
                bm_bolts,
                cap_ends=True,
                segments=6,
                radius1=0.0042,
                radius2=0.0040,
                depth=0.005,
                matrix=bm_m,
            )

    wm_axle = Matrix.Translation(gltf_to_blender_pos(p_axle))
    _attach_bm_object(
        "Front_RimDrive_TurbineSpokes",
        bm_spokes,
        "MAT_TITANIUM_MACHINED",
        jnt_wheel_spin,
        coll,
        world_matrix_blender=wm_axle,
        bevel=0.0008,
        bevel_segments=1,
    )
    _attach_bm_object(
        "Front_RimDrive_BeadlockBolts",
        bm_bolts,
        "MAT_FASTENER_STEEL",
        jnt_wheel_spin,
        coll,
        world_matrix_blender=wm_axle,
        bevel=0.0005,
        bevel_segments=1,
    )

    # 4. Twin drilled & slotted stainless brake rotors centered at exact x = +-0.220 m
    for side_tag, sx in (("L", 1.0), ("R", -1.0)):
        _build_drilled_slotted_rotor(
            side_tag=side_tag,
            sx=sx,
            axle_gltf=p_axle,
            rotor_x_abs=0.220,
            jnt_wheel_spin=jnt_wheel_spin,
            coll=coll,
        )


# ---------------------------------------------------------------------------
# Master Assembly Entrypoint
# ---------------------------------------------------------------------------


def build(clear: bool = True) -> list[bpy.types.Object]:
    """Build the complete Batpod MK-IV Front Assembly (`front_assembly`) with exact JNT_* hierarchy."""
    if clear:
        clear_scene()

    get_all_materials()
    datums_spec = load_datums()
    tf_spec = load_transformation_spec()
    datums: dict[str, list[float]] = datums_spec["datums"]
    joints_spec: dict[str, dict] = tf_spec["joints"]

    coll = ensure_collection("B2_FrontAssembly")

    def _mk_jnt(name: str, parent: bpy.types.Object | None, display_size: float = 0.065) -> bpy.types.Object:
        jmeta = joints_spec[name]
        return make_joint_empty(
            name=name,
            gltf_pos=jmeta["world_pos_gltf"],
            parent=parent,
            coll=coll,
            joint_meta={
                "joint_type": jmeta["type"],
                "axis": jmeta["axis"],
                "min": jmeta["min"],
                "max": jmeta["max"],
                "units": jmeta["units"],
                "part": jmeta["part"],
                "parent_spec": jmeta["parent"],
            },
            display_size=display_size,
        )

    def _mk_datum(name: str, parent: bpy.types.Object) -> bpy.types.Object:
        return make_joint_empty(
            name=name,
            gltf_pos=datums[name],
            parent=parent,
            coll=coll,
            display_size=0.035,
        )

    # 1. Create exact locked 11-joint kinematic tree from specs/transformation.json
    jnt_spine_attach = _mk_jnt("JNT_FRONT_SPINE_ATTACH", parent=None, display_size=0.075)
    _mk_datum("DATUM_SPINE_FRONT_RAIL_BASE", jnt_spine_attach)
    _mk_datum("DATUM_STEERING_HEAD_TOP", jnt_spine_attach)
    _mk_datum("DATUM_STEERING_HEAD_BOT", jnt_spine_attach)

    jnt_steer = _mk_jnt("JNT_FRONT_STEER", parent=jnt_spine_attach)
    _mk_datum("DATUM_FRONT_SWINGARM_PIVOT_L", jnt_steer)
    _mk_datum("DATUM_FRONT_SWINGARM_PIVOT_R", jnt_steer)
    _mk_datum("DATUM_FRONT_SHOCK_UPPER_L", jnt_steer)
    _mk_datum("DATUM_FRONT_SHOCK_UPPER_R", jnt_steer)

    jnt_shock_upper_l = _mk_jnt("JNT_FRONT_SHOCK_UPPER_L", parent=jnt_steer, display_size=0.045)
    jnt_shock_upper_r = _mk_jnt("JNT_FRONT_SHOCK_UPPER_R", parent=jnt_steer, display_size=0.045)

    jnt_swingarm = _mk_jnt("JNT_FRONT_SWINGARM", parent=jnt_steer)
    _mk_datum("DATUM_FRONT_SHOCK_LOWER_L", jnt_swingarm)
    _mk_datum("DATUM_FRONT_SHOCK_LOWER_R", jnt_swingarm)
    _mk_datum("DATUM_FRONT_PORTAL_TRUNNION", jnt_swingarm)

    jnt_shock_lower_l = _mk_jnt("JNT_FRONT_SHOCK_LOWER_L", parent=jnt_swingarm, display_size=0.045)
    jnt_shock_lower_r = _mk_jnt("JNT_FRONT_SHOCK_LOWER_R", parent=jnt_swingarm, display_size=0.045)

    jnt_portal = _mk_jnt("JNT_FRONT_PORTAL", parent=jnt_swingarm)
    jnt_hub_lock = _mk_jnt("JNT_FRONT_HUB_LOCK", parent=jnt_portal, display_size=0.04)
    jnt_hub_pivot = _mk_jnt("JNT_FRONT_HUB_PIVOT", parent=jnt_portal)

    jnt_wheel_spin = _mk_jnt("JNT_FRONT_WHEEL_SPIN", parent=jnt_hub_pivot, display_size=0.08)
    _mk_datum("DATUM_FRONT_AXLE", jnt_wheel_spin)

    # 2. Build all 7 mechanical sub-assemblies cleanly under their exact parent joints
    build_steering_head_and_flange(jnt_spine_attach, datums, coll)
    build_steering_yoke_and_damper(jnt_steer, datums, coll)
    build_front_coilover_shocks(
        jnt_shock_upper_l,
        jnt_shock_upper_r,
        jnt_shock_lower_l,
        jnt_shock_lower_r,
        datums,
        coll,
    )
    build_swan_neck_swingarms(jnt_swingarm, datums, coll)
    build_portal_slew_and_lock(jnt_portal, jnt_hub_lock, datums, coll)
    build_inverted_u_yoke_and_stator(jnt_hub_pivot, datums, coll)
    build_front_wheel_assembly(jnt_wheel_spin, datums, coll)

    bpy.context.view_layer.update()
    return [jnt_spine_attach]


if __name__ == "__main__":
    roots = build(clear=True)
    manifest = export_part_glb_and_manifest("front_assembly", roots)
    print(
        f"[B2 front_assembly] Exported {manifest['glb_file']} "
        f"({manifest['glb_size_bytes'] / 1024:.1f} KiB, "
        f"{manifest['mesh_count']} meshes, {manifest['total_tris']} tris)"
    )
    print(f"[B2 front_assembly] AABB glTF: min={manifest['aabb_gltf']['min']} max={manifest['aabb_gltf']['max']}")
    print(f"[B2 front_assembly] Joints exported ({len(manifest['joints'])}): {sorted(manifest['joints'].keys())}")

    # Automated engineering contract verification (datums, joints, ground contact, cruise envelope)
    datums_spec = load_datums()
    tf_spec = load_transformation_spec()
    max_jnt_err = 0.0
    for jname, jdata in manifest["joints"].items():
        expected = tf_spec["joints"][jname]["world_pos_gltf"]
        actual = jdata["world_pos_gltf"]
        err = math.dist(expected, actual)
        max_jnt_err = max(max_jnt_err, err)
        assert err <= 1e-4, f"Joint {jname} mismatch: expected {expected}, got {actual} (err={err:.6f} m)"

    max_dat_err = 0.0
    for dname, dpos in manifest["datums"].items():
        expected = datums_spec["datums"][dname]
        err = math.dist(expected, dpos)
        max_dat_err = max(max_dat_err, err)
        assert err <= 1e-4, f"Datum {dname} mismatch: expected {expected}, got {dpos} (err={err:.6f} m)"

    env = datums_spec["part_envelopes_cruise"]["front_assembly"]
    aabb_min = manifest["aabb_gltf"]["min"]
    aabb_max = manifest["aabb_gltf"]["max"]
    assert abs(aabb_min[1]) <= 0.001, f"Ground contact error: y_min={aabb_min[1]:.5f} m (must be 0.000 +-0.001 m)"
    for ax_i, ax_name in enumerate(("X", "Y", "Z")):
        assert aabb_min[ax_i] >= env["min"][ax_i] - 1e-4, (
            f"AABB min {ax_name}={aabb_min[ax_i]:.5f} violates envelope min {env['min'][ax_i]}"
        )
        assert aabb_max[ax_i] <= env["max"][ax_i] + 1e-4, (
            f"AABB max {ax_name}={aabb_max[ax_i]:.5f} violates envelope max {env['max'][ax_i]}"
        )
    print(
        f"[B2 front_assembly] SELF-AUDIT PASS: max_joint_err={max_jnt_err*1000:.4f} mm, "
        f"max_datum_err={max_dat_err*1000:.4f} mm, y_min={aabb_min[1]*1000:.3f} mm, envelope=OK"
    )

    render_path = render_review_sheet(
        "front_assembly",
        roots,
        tile_w=640,
        tile_h=360,
        samples=24,
    )
    print(f"[B2 front_assembly] Rendered Cycles review sheet -> {render_path}")
