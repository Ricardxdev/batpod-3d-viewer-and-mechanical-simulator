"""Precision hard-surface mechanical builders for Blender 5.3.
Every builder accepts canonical glTF coordinates (Y-up, +Z forward, +X left) and handles
clean outward normals, bevels, weighted normals, boolean cutouts, and parent attachment.
"""
from __future__ import annotations

import math
from typing import Sequence

import bmesh
import bpy
from mathutils import Matrix, Vector

from .coords import (
    gltf_to_blender_dir,
    gltf_to_blender_pos,
    gltf_to_blender_size,
    link_to_collection,
    rotation_between_vectors,
    set_world_location_gltf,
)
from .materials import assign_material, get_material


def set_smooth_shading(obj: bpy.types.Object, smooth: bool = True) -> None:
    if obj.type != "MESH" or obj.data is None:
        return
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()


def finish_hard_surface(
    obj: bpy.types.Object,
    bevel_width: float = 0.003,
    bevel_segments: int = 2,
    angle_limit_deg: float = 32.0,
    weighted_normal: bool = True,
) -> bpy.types.Object:
    """Apply clean hard-surface shading in Blender 5.3 (Bevel + Weighted Normal, no legacy auto_smooth)."""
    if obj.type != "MESH":
        return obj
    set_smooth_shading(obj, True)
    if bevel_width > 1e-6:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = bevel_width
        bev.segments = bevel_segments
        bev.limit_method = "ANGLE"
        bev.angle_limit = math.radians(angle_limit_deg)
        bev.use_clamp_overlap = True
    if weighted_normal:
        wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
        wn.keep_sharp = True
    return obj


def _finalize_mesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    mat: bpy.types.Material | str | None,
    parent: bpy.types.Object | None,
    coll: bpy.types.Collection | None,
    world_pos_gltf: Sequence[float] | None = None,
    world_matrix_blender: Matrix | None = None,
    bevel: float = 0.003,
    bevel_segments: int = 2,
    weighted_normal: bool = True,
) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, coll)
    if mat is not None:
        assign_material(obj, mat)

    if world_matrix_blender is not None:
        if parent is not None:
            bpy.context.view_layer.update()
            obj.parent = parent
            obj.matrix_basis = parent.matrix_world.inverted() @ world_matrix_blender
        else:
            obj.matrix_world = world_matrix_blender
    elif world_pos_gltf is not None:
        if parent is not None:
            obj.parent = parent
        set_world_location_gltf(obj, world_pos_gltf)
    elif parent is not None:
        obj.parent = parent

    finish_hard_surface(
        obj,
        bevel_width=bevel,
        bevel_segments=bevel_segments,
        weighted_normal=weighted_normal,
    )
    bpy.context.view_layer.update()
    return obj


def create_box(
    name: str,
    size_gltf: Sequence[float],
    center_gltf: Sequence[float],
    mat: bpy.types.Material | str,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
    bevel: float = 0.003,
) -> bpy.types.Object:
    """Create a chamfered rectangular block centered at canonical glTF coordinates."""
    sb = gltf_to_blender_size(size_gltf)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sb.x, sb.y, sb.z, 1.0)))
    return _finalize_mesh_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_pos_gltf=center_gltf,
        bevel=min(bevel, min(sb.x, sb.y, sb.z) * 0.22),
    )


def create_cylinder_between(
    name: str,
    p1_gltf: Sequence[float],
    p2_gltf: Sequence[float],
    radius: float,
    mat: bpy.types.Material | str,
    radius2: float | None = None,
    segments: int = 24,
    bevel: float = 0.0018,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
    cap_ends: bool = True,
) -> bpy.types.Object:
    """Create a cylinder or tapered frustum spanning exact canonical glTF points p1 -> p2."""
    b1 = gltf_to_blender_pos(p1_gltf)
    b2 = gltf_to_blender_pos(p2_gltf)
    delta = b2 - b1
    length = delta.length
    if length < 1e-6:
        raise ValueError(f"Cylinder '{name}' has zero length between {p1_gltf} and {p2_gltf}")

    mid = 0.5 * (b1 + b2)
    rot = rotation_between_vectors(Vector((0.0, 0.0, 1.0)), delta)
    wm = Matrix.Translation(mid) @ rot

    r2 = radius if radius2 is None else radius2
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=r2,
        depth=length,
    )
    return _finalize_mesh_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=min(bevel, min(radius, r2, length * 0.25) * 0.35),
        bevel_segments=2,
    )


def create_tube_between(
    name: str,
    p1_gltf: Sequence[float],
    p2_gltf: Sequence[float],
    outer_radius: float,
    inner_radius: float,
    mat: bpy.types.Material | str,
    segments: int = 28,
    bevel: float = 0.0015,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    """Create a hollow machined sleeve / barrel / bearing race spanning p1 -> p2."""
    b1 = gltf_to_blender_pos(p1_gltf)
    b2 = gltf_to_blender_pos(p2_gltf)
    delta = b2 - b1
    length = delta.length
    if length < 1e-6:
        raise ValueError(f"Tube '{name}' has zero length")
    if inner_radius >= outer_radius:
        raise ValueError(f"Tube '{name}' inner_radius >= outer_radius")

    mid = 0.5 * (b1 + b2)
    rot = rotation_between_vectors(Vector((0.0, 0.0, 1.0)), delta)
    wm = Matrix.Translation(mid) @ rot

    bm = bmesh.new()
    half = length * 0.5
    outer_bot = []
    outer_top = []
    inner_bot = []
    inner_top = []
    for i in range(segments):
        ang = 2.0 * math.pi * i / segments
        ca, sa = math.cos(ang), math.sin(ang)
        outer_bot.append(bm.verts.new((outer_radius * ca, outer_radius * sa, -half)))
        outer_top.append(bm.verts.new((outer_radius * ca, outer_radius * sa, half)))
        inner_bot.append(bm.verts.new((inner_radius * ca, inner_radius * sa, -half)))
        inner_top.append(bm.verts.new((inner_radius * ca, inner_radius * sa, half)))

    for i in range(segments):
        j = (i + 1) % segments
        bm.faces.new((outer_bot[i], outer_bot[j], outer_top[j], outer_top[i]))
        bm.faces.new((inner_top[i], inner_top[j], inner_bot[j], inner_bot[i]))
        bm.faces.new((outer_top[i], outer_top[j], inner_top[j], inner_top[i]))
        bm.faces.new((inner_bot[i], inner_bot[j], outer_bot[j], outer_bot[i]))

    wall = outer_radius - inner_radius
    return _finalize_mesh_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=min(bevel, wall * 0.25, length * 0.15),
    )


def create_extruded_profile_yz(
    name: str,
    points_zy: Sequence[tuple[float, float]],
    x_center: float,
    x_thickness: float,
    mat: bpy.types.Material | str,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
    bevel: float = 0.003,
) -> bpy.types.Object:
    """Extrude a 2D side-profile given as canonical glTF (z_forward, y_up) points
    symmetrically across x_center with width x_thickness. Ideal for chassis side plates,
    swingarms, caliper bodies, brackets, and faceted armor profiles.
    """
    bm = bmesh.new()
    half_x = x_thickness * 0.5
    front_verts = []
    back_verts = []
    for z_g, y_g in points_zy:
        # In Blender: x = x, y = -z_g, z = y_g
        front_verts.append(bm.verts.new((x_center - half_x, -float(z_g), float(y_g))))
        back_verts.append(bm.verts.new((x_center + half_x, -float(z_g), float(y_g))))

    n = len(points_zy)
    bm.faces.new(front_verts)
    bm.faces.new(list(reversed(back_verts)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front_verts[i], front_verts[j], back_verts[j], back_verts[i]))

    # Recenter geometry around its local centroid so object origin is tidy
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
        bevel=min(bevel, x_thickness * 0.25),
    )


def create_extruded_profile_xz(
    name: str,
    points_xz: Sequence[tuple[float, float]],
    y_center: float,
    y_thickness: float,
    mat: bpy.types.Material | str,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
    bevel: float = 0.003,
) -> bpy.types.Object:
    """Extrude a 2D top-plan profile given as canonical glTF (x_left, z_forward) points
    with vertical thickness y_thickness centered at y_center.
    """
    bm = bmesh.new()
    half_y = y_thickness * 0.5
    bot_verts = []
    top_verts = []
    for x_g, z_g in points_xz:
        bot_verts.append(bm.verts.new((float(x_g), -float(z_g), y_center - half_y)))
        top_verts.append(bm.verts.new((float(x_g), -float(z_g), y_center + half_y)))

    n = len(points_xz)
    bm.faces.new(list(reversed(bot_verts)))
    bm.faces.new(top_verts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot_verts[i], bot_verts[j], top_verts[j], top_verts[i]))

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
        bevel=min(bevel, y_thickness * 0.25),
    )


def create_lofted_shell(
    name: str,
    rings_gltf: Sequence[Sequence[Sequence[float]]],
    thickness: float,
    mat: bpy.types.Material | str,
    closed_ring: bool = False,
    cap_ends: bool = False,
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
    bevel: float = 0.002,
    subsurf_levels: int = 0,
) -> bpy.types.Object:
    """Loft a smooth compound-curved armor panel, cowling, or saddle shell through
    a sequence of glTF 3D cross-section rings, thickened cleanly via Solidify + Bevel.
    """
    if len(rings_gltf) < 2:
        raise ValueError(f"Lofted shell '{name}' requires at least 2 cross-section rings")
    ring_len = len(rings_gltf[0])
    bm = bmesh.new()
    v_rings = []
    for ring in rings_gltf:
        if len(ring) != ring_len:
            raise ValueError(f"Lofted shell '{name}' ring length mismatch")
        v_rings.append([bm.verts.new(gltf_to_blender_pos(pt)) for pt in ring])

    seg_count = ring_len if closed_ring else ring_len - 1
    for r_i in range(len(v_rings) - 1):
        r0 = v_rings[r_i]
        r1 = v_rings[r_i + 1]
        for i in range(seg_count):
            j = (i + 1) % ring_len
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))

    if cap_ends and closed_ring:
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
    if thickness > 1e-5:
        sol = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
        sol.thickness = thickness
        sol.offset = 0.0
        sol.use_even_offset = True
    if bevel > 1e-6:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = min(bevel, max(thickness * 0.28, 0.001))
        bev.segments = 2
        bev.limit_method = "ANGLE"
        bev.angle_limit = math.radians(35.0)
        bev.use_clamp_overlap = True
    wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
    wn.keep_sharp = True
    bpy.context.view_layer.update()
    return obj


def create_braided_hose(
    name: str,
    waypoints_gltf: Sequence[Sequence[float]],
    radius: float = 0.007,
    mat: bpy.types.Material | str = "MAT_BRAIDED_HOSE",
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    """Create a smooth hydraulic line / braided cable through glTF 3D waypoints."""
    curve_data = bpy.data.curves.new(name=name, type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = 12
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 4
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("POLY" if len(waypoints_gltf) == 2 else "NURBS")
    spline.points.add(len(waypoints_gltf) - 1)
    for i, pt in enumerate(waypoints_gltf):
        bpt = gltf_to_blender_pos(pt)
        spline.points[i].co = (bpt.x, bpt.y, bpt.z, 1.0)
    if spline.type == "NURBS":
        spline.use_endpoint_u = True
        spline.order_u = min(4, len(waypoints_gltf))

    obj = bpy.data.objects.new(name, curve_data)
    link_to_collection(obj, coll)
    assign_material(obj, mat)
    if parent is not None:
        bpy.context.view_layer.update()
        obj.parent = parent
        obj.matrix_basis = parent.matrix_world.inverted()
    bpy.context.view_layer.update()
    return obj


def create_hex_bolt(
    name: str,
    pos_gltf: Sequence[float],
    normal_gltf: Sequence[float] = (1.0, 0.0, 0.0),
    radius: float = 0.007,
    height: float = 0.0055,
    mat: bpy.types.Material | str = "MAT_FASTENER_STEEL",
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    """Create a hex/socket-head machined fastener oriented along normal_gltf."""
    b_pos = gltf_to_blender_pos(pos_gltf)
    b_dir = gltf_to_blender_dir(normal_gltf)
    rot = rotation_between_vectors(Vector((0.0, 0.0, 1.0)), b_dir)
    wm = Matrix.Translation(b_pos + b_dir * (height * 0.5)) @ rot

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=6,
        radius1=radius,
        radius2=radius * 0.94,
        depth=height,
    )
    return _finalize_mesh_object(
        name,
        bm,
        mat,
        parent,
        coll,
        world_matrix_blender=wm,
        bevel=radius * 0.14,
        bevel_segments=1,
    )


def create_clevis_ear_pair(
    name_prefix: str,
    pivot_gltf: Sequence[float],
    pin_axis_gltf: Sequence[float],
    arm_dir_gltf: Sequence[float],
    inner_gap: float,
    ear_thickness: float,
    ear_radius: float,
    arm_length: float,
    pin_radius: float,
    mat_body: bpy.types.Material | str = "MAT_TITANIUM_MACHINED",
    mat_pin: bpy.types.Material | str = "MAT_STEEL_CHROME_ROD",
    parent: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
) -> list[bpy.types.Object]:
    """Build a mechanically compliant double-ear clevis mount with coaxial pivot pin."""
    axis_g = Vector((float(pin_axis_gltf[0]), float(pin_axis_gltf[1]), float(pin_axis_gltf[2]))).normalized()
    arm_g = Vector((float(arm_dir_gltf[0]), float(arm_dir_gltf[1]), float(arm_dir_gltf[2]))).normalized()
    p0 = Vector((float(pivot_gltf[0]), float(pivot_gltf[1]), float(pivot_gltf[2])))

    objs: list[bpy.types.Object] = []
    half_span = inner_gap * 0.5 + ear_thickness * 0.5
    for side_tag, s in (("L", 1.0), ("R", -1.0)):
        c_ear = p0 + axis_g * (s * half_span)
        e_in = c_ear - axis_g * (ear_thickness * 0.5)
        e_out = c_ear + axis_g * (ear_thickness * 0.5)
        objs.append(
            create_cylinder_between(
                f"{name_prefix}_EarBoss_{side_tag}",
                e_in,
                e_out,
                radius=ear_radius,
                mat=mat_body,
                segments=20,
                bevel=0.0018,
                parent=parent,
                coll=coll,
            )
        )
        # Backing web towards structural mount
        web_end = c_ear + arm_g * arm_length
        objs.append(
            create_cylinder_between(
                f"{name_prefix}_EarWeb_{side_tag}",
                c_ear,
                web_end,
                radius=min(ear_radius * 0.72, ear_thickness * 0.9),
                mat=mat_body,
                segments=12,
                bevel=0.0015,
                parent=parent,
                coll=coll,
            )
        )

    pin_half = inner_gap * 0.5 + ear_thickness + 0.006
    objs.append(
        create_cylinder_between(
            f"{name_prefix}_PivotPin",
            p0 - axis_g * pin_half,
            p0 + axis_g * pin_half,
            radius=pin_radius,
            mat=mat_pin,
            segments=20,
            bevel=0.0015,
            parent=parent,
            coll=coll,
        )
    )
    return objs


def create_hydraulic_actuator_static(
    name_prefix: str,
    p_base_gltf: Sequence[float],
    p_rod_gltf: Sequence[float],
    barrel_radius: float,
    rod_radius: float,
    barrel_ratio: float = 0.56,
    mat_barrel: bpy.types.Material | str = "MAT_ALUMINUM_DARK_ANODIZED",
    mat_rod: bpy.types.Material | str = "MAT_STEEL_CHROME_ROD",
    mat_collar: bpy.types.Material | str = "MAT_COPPER_COIL",
    parent_barrel: bpy.types.Object | None = None,
    parent_rod: bpy.types.Object | None = None,
    coll: bpy.types.Collection | None = None,
) -> dict[str, list[bpy.types.Object]]:
    """Build a compliant two-piece hydraulic cylinder (barrel + chrome rod + gland seal + end eyes)."""
    p0 = Vector((float(p_base_gltf[0]), float(p_base_gltf[1]), float(p_base_gltf[2])))
    p1 = Vector((float(p_rod_gltf[0]), float(p_rod_gltf[1]), float(p_rod_gltf[2])))
    delta = p1 - p0
    dist = delta.length
    if dist < 0.04:
        raise ValueError(f"Hydraulic actuator '{name_prefix}' span too short ({dist:.4f}m)")
    u = delta.normalized()

    barrel_len = dist * barrel_ratio
    p_gland = p0 + u * barrel_len
    p_rod_inside = p0 + u * (barrel_len * 0.35)

    barrel_objs = [
        create_cylinder_between(
            f"{name_prefix}_Barrel",
            p0 + u * 0.012,
            p_gland,
            radius=barrel_radius,
            mat=mat_barrel,
            segments=24,
            bevel=0.0018,
            parent=parent_barrel,
            coll=coll,
        ),
        create_cylinder_between(
            f"{name_prefix}_GlandCollar",
            p_gland - u * 0.012,
            p_gland + u * 0.014,
            radius=barrel_radius * 1.14,
            mat=mat_collar,
            segments=24,
            bevel=0.0015,
            parent=parent_barrel,
            coll=coll,
        ),
        create_cylinder_between(
            f"{name_prefix}_BaseEndEye",
            p0 - Vector((barrel_radius * 0.9, 0.0, 0.0)),
            p0 + Vector((barrel_radius * 0.9, 0.0, 0.0)),
            radius=barrel_radius * 0.85,
            mat=mat_barrel,
            segments=18,
            bevel=0.0015,
            parent=parent_barrel,
            coll=coll,
        ),
    ]

    rod_objs = [
        create_cylinder_between(
            f"{name_prefix}_ChromeRod",
            p_rod_inside,
            p1 - u * 0.010,
            radius=rod_radius,
            mat=mat_rod,
            segments=20,
            bevel=0.001,
            parent=parent_rod,
            coll=coll,
        ),
        create_cylinder_between(
            f"{name_prefix}_RodEndEye",
            p1 - Vector((rod_radius * 1.35, 0.0, 0.0)),
            p1 + Vector((rod_radius * 1.35, 0.0, 0.0)),
            radius=rod_radius * 1.35,
            mat=mat_barrel,
            segments=18,
            bevel=0.0015,
            parent=parent_rod,
            coll=coll,
        ),
    ]
    return {"barrel": barrel_objs, "rod": rod_objs}


def boolean_cut(
    target: bpy.types.Object,
    cutter: bpy.types.Object,
    operation: str = "DIFFERENCE",
) -> None:
    """Apply a clean Boolean modifier on target using cutter and delete cutter afterward."""
    bpy.context.view_layer.update()
    mod = target.modifiers.new(name=f"Bool_{cutter.name}", type="BOOLEAN")
    mod.operation = operation
    mod.object = cutter
    mod.solver = "MANIFOLD" if hasattr(mod, "solver") else "EXACT"

    # Apply modifier safely in Blender 5.3 using depsgraph override
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    try:
        bpy.ops.object.modifier_apply(modifier=mod.name)
    except RuntimeError:
        mod.solver = "FLOAT"
        bpy.ops.object.modifier_apply(modifier=mod.name)

    mesh_data = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    if mesh_data is not None and mesh_data.users == 0:
        bpy.data.meshes.remove(mesh_data)
    bpy.context.view_layer.update()
