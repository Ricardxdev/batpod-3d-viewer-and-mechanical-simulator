"""glTF 2.0 (.glb) export + rigid (parent x material) mesh batching + manifest + 4-angle Cycles CPU review sheet renderer."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

import bpy
from mathutils import Vector

from .coords import (
    MODELS_OUT_DIR,
    RENDERS_OUT_DIR,
    blender_to_gltf_pos,
    ensure_collection,
    world_aabb_gltf,
)


def collect_hierarchy(roots: Iterable[bpy.types.Object]) -> list[bpy.types.Object]:
    seen: set[str] = set()
    ordered: list[bpy.types.Object] = []

    def visit(o: bpy.types.Object) -> None:
        if o.name in seen:
            return
        seen.add(o.name)
        ordered.append(o)
        for ch in o.children:
            visit(ch)

    for r in roots:
        visit(r)
    return ordered


def _build_batched_export_scene(
    all_objs: list[bpy.types.Object],
) -> tuple[list[bpy.types.Object], bpy.types.Collection, list[bpy.types.Mesh]]:
    """Build a temporary batched copy of the hierarchy where rigid sibling meshes
    sharing the exact same (parent joint, single material) are merged into one
    evaluated mesh — cutting WebGL draw calls by ~90% while preserving every JNT_* / DATUM_*
    Empty, parent-child chain, custom properties, and evaluated bevel/weighted-normal geometry.
    """
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    temp_coll = ensure_collection("_TempBatchedExport")
    created_meshes: list[bpy.types.Mesh] = []
    export_objs: list[bpy.types.Object] = []

    # 1. Duplicate all Empty nodes preserving exact hierarchy, local transforms & custom extras
    empty_map: dict[str, bpy.types.Object] = {}
    for obj in all_objs:
        if obj.type != "EMPTY":
            continue
        dup = bpy.data.objects.new(obj.name + "__TMP", None)
        dup.empty_display_type = obj.empty_display_type
        dup.empty_display_size = obj.empty_display_size
        temp_coll.objects.link(dup)
        for k in obj.keys():
            if k not in ("_RNA_UI", "cycles"):
                dup[k] = obj[k]
        empty_map[obj.name] = dup
        export_objs.append(dup)

    for obj in all_objs:
        if obj.type != "EMPTY":
            continue
        dup = empty_map[obj.name]
        if obj.parent is not None and obj.parent.name in empty_map:
            dup.parent = empty_map[obj.parent.name]
            dup.matrix_parent_inverse = obj.matrix_parent_inverse.copy()
            dup.matrix_basis = obj.matrix_basis.copy()
        else:
            dup.matrix_world = obj.matrix_world.copy()
    bpy.context.view_layer.update()

    # 2. Group evaluated MESH/CURVE objects by (nearest Empty parent name, material signature)
    groups: dict[tuple[str | None, str], list[bpy.types.Object]] = {}
    for obj in all_objs:
        if obj.type not in ("MESH", "CURVE"):
            continue
        # Walk up to nearest Empty parent (in case a mesh was parented to another mesh)
        p = obj.parent
        while p is not None and p.type != "EMPTY":
            p = p.parent
        parent_name = p.name if p is not None and p.name in empty_map else None

        mats = list(obj.data.materials) if obj.data is not None else []
        if len(mats) == 1 and mats[0] is not None:
            mat_key = mats[0].name
        elif len(mats) > 1:
            mat_key = f"__MULTI__{obj.name}"
        else:
            mat_key = "__NONE__"

        groups.setdefault((parent_name, mat_key), []).append(obj)

    # 3. For each group, bake modifiers into temporary evaluated meshes and join into 1 clean mesh
    for (parent_name, mat_key), members in groups.items():
        temp_members: list[bpy.types.Object] = []
        for m_obj in members:
            eval_obj = m_obj.evaluated_get(depsgraph)
            mesh_copy = bpy.data.meshes.new_from_object(
                eval_obj, preserve_all_data_layers=True, depsgraph=depsgraph
            )
            if len(mesh_copy.vertices) == 0:
                bpy.data.meshes.remove(mesh_copy)
                continue
            created_meshes.append(mesh_copy)
            tmp_o = bpy.data.objects.new(f"__bake_{m_obj.name}", mesh_copy)
            temp_coll.objects.link(tmp_o)
            tmp_o.matrix_world = m_obj.matrix_world.copy()
            temp_members.append(tmp_o)

        if not temp_members:
            continue

        if len(temp_members) > 1:
            bpy.ops.object.select_all(action="DESELECT")
            for t in temp_members:
                t.select_set(True)
            bpy.context.view_layer.objects.active = temp_members[0]
            bpy.ops.object.join()
        merged = temp_members[0]

        safe_p = parent_name or "ROOT"
        safe_m = mat_key.replace("__MULTI__", "")
        merged.name = f"{safe_p}__{safe_m}__TMP"

        if parent_name is not None:
            parent_dup = empty_map[parent_name]
            wm = merged.matrix_world.copy()
            merged.parent = parent_dup
            merged.matrix_parent_inverse = parent_dup.matrix_world.inverted()
            merged.matrix_world = wm

        export_objs.append(merged)

    bpy.context.view_layer.update()
    return export_objs, temp_coll, created_meshes


def export_part_glb_and_manifest(
    part_id: str,
    roots: Iterable[bpy.types.Object],
    out_dir: Path = MODELS_OUT_DIR,
    batch_by_material: bool = True,
) -> dict[str, Any]:
    """Export the given root hierarchy to `<part_id>.glb` and `<part_id>.manifest.json`.
    When `batch_by_material=True`, sibling rigid meshes under the same parent joint and
    material are merged on export for high-FPS WebGL rendering while keeping every JNT_*
    and DATUM_* Empty exact.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    all_objs = collect_hierarchy(roots)
    if not all_objs:
        raise ValueError(f"No objects provided for export of part '{part_id}'")

    bpy.context.view_layer.update()

    # Compute detailed manifest stats from the original unbatched scene BEFORE temporary batching
    depsgraph = bpy.context.evaluated_depsgraph_get()
    total_verts = 0
    total_tris = 0
    mesh_summaries: list[dict[str, Any]] = []
    joints: dict[str, dict[str, Any]] = {}
    datums: dict[str, list[float]] = {}

    for obj in all_objs:
        pos_g = [round(v, 5) for v in blender_to_gltf_pos(obj.matrix_world.translation)]
        if obj.type == "EMPTY":
            meta = {
                k: obj[k]
                for k in obj.keys()
                if k not in ("_RNA_UI", "cycles") and isinstance(obj[k], (str, int, float, bool))
            }
            if obj.name.startswith("JNT_"):
                joints[obj.name] = {
                    "world_pos_gltf": pos_g,
                    "parent": obj.parent.name if obj.parent else None,
                    "meta": meta,
                }
            elif obj.name.startswith("DATUM_"):
                datums[obj.name] = pos_g
        elif obj.type in ("MESH", "CURVE"):
            eval_obj = obj.evaluated_get(depsgraph)
            eval_mesh = eval_obj.to_mesh()
            if eval_mesh is not None:
                v_cnt = len(eval_mesh.vertices)
                eval_mesh.calc_loop_triangles()
                t_cnt = len(eval_mesh.loop_triangles)
                total_verts += v_cnt
                total_tris += t_cnt
                eval_obj.to_mesh_clear()
            else:
                v_cnt, t_cnt = 0, 0
            mesh_summaries.append(
                {
                    "name": obj.name,
                    "parent": obj.parent.name if obj.parent else None,
                    "verts": v_cnt,
                    "tris": t_cnt,
                    "aabb_gltf": world_aabb_gltf([obj]) if obj.type == "MESH" else None,
                }
            )

    glb_path = out_dir / f"{part_id}.glb"
    batched_mesh_count = len(mesh_summaries)

    if batch_by_material:
        export_objs, temp_coll, created_meshes = _build_batched_export_scene(all_objs)
        # Temporarily swap names so exported glTF nodes carry exact clean JNT_* / DATUM_* names
        saved_names: list[tuple[bpy.types.Object, str]] = []
        for orig in all_objs:
            if orig.type == "EMPTY":
                saved_names.append((orig, orig.name))
                orig.name = f"__ORIG__{orig.name}"
        for dup in export_objs:
            if dup.name.endswith("__TMP"):
                dup.name = dup.name[:-5]

        batched_mesh_count = sum(1 for o in export_objs if o.type == "MESH")
        try:
            bpy.ops.object.select_all(action="DESELECT")
            for obj in export_objs:
                obj.select_set(True)
            bpy.context.view_layer.objects.active = export_objs[0]
            bpy.ops.export_scene.gltf(
                filepath=str(glb_path),
                export_format="GLB",
                use_selection=True,
                export_yup=True,
                export_apply=True,
                export_extras=True,
            )
        finally:
            for obj in list(temp_coll.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.collections.remove(temp_coll)
            for m in created_meshes:
                if m.users == 0:
                    bpy.data.meshes.remove(m)
            for orig, old_name in saved_names:
                orig.name = old_name
            bpy.context.view_layer.update()
    else:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in all_objs:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = all_objs[0]
        bpy.ops.export_scene.gltf(
            filepath=str(glb_path),
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_extras=True,
        )

    manifest = {
        "part_id": part_id,
        "glb_file": glb_path.name,
        "glb_size_bytes": glb_path.stat().st_size if glb_path.exists() else 0,
        "object_count": len(all_objs),
        "mesh_count": batched_mesh_count,
        "unbatched_mesh_count": len(mesh_summaries),
        "total_verts": total_verts,
        "total_tris": total_tris,
        "aabb_gltf": world_aabb_gltf(all_objs),
        "joints": joints,
        "datums": datums,
        "meshes": mesh_summaries,
    }
    manifest_path = out_dir / f"{part_id}.manifest.json"
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    return manifest


def _setup_studio_lighting(
    center_b: Vector,
    radius: float,
    studio_coll: bpy.types.Collection,
    light_mode: bool = False,
) -> None:
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("ReviewWorld")
    w = scene.world
    if w.node_tree is None:
        w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        if light_mode:
            bg.inputs["Color"].default_value = (0.78, 0.82, 0.86, 1.0)
            bg.inputs["Strength"].default_value = 1.15
        else:
            bg.inputs["Color"].default_value = (0.045, 0.052, 0.068, 1.0)
            bg.inputs["Strength"].default_value = 0.85

    def add_area(name: str, offset: tuple[float, float, float], energy: float, size: float, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy * max(radius * radius, 0.4)
        ldata.size = size * max(radius, 0.6)
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        studio_coll.objects.link(lobj)
        lobj.location = center_b + Vector(offset) * max(radius, 0.7)
        direction = center_b - lobj.location
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lobj

    add_area("KeyLight", (2.2, -2.4, 2.3), energy=380.0, size=2.2, color=(1.0, 0.98, 0.95))
    add_area("FillLight", (-2.6, -1.5, 1.4), energy=180.0, size=2.6, color=(0.82, 0.90, 1.0))
    add_area("RimLight", (-0.8, 2.8, 2.2), energy=300.0, size=1.8, color=(0.86, 0.94, 1.0))
    add_area("TopStrip", (0.0, 0.0, 3.2), energy=220.0, size=2.8, color=(0.97, 0.98, 1.0))

    # Ground contact reference plane at z = 0 (glTF y = 0)
    mesh = bpy.data.meshes.new("StudioFloorMesh")
    s = max(radius * 5.0, 4.0)
    mesh.from_pydata(
        [
            (center_b.x - s, center_b.y - s, 0.0),
            (center_b.x + s, center_b.y - s, 0.0),
            (center_b.x + s, center_b.y + s, 0.0),
            (center_b.x - s, center_b.y + s, 0.0),
        ],
        [],
        [(0, 1, 2, 3)],
    )
    floor = bpy.data.objects.new("StudioFloor", mesh)
    studio_coll.objects.link(floor)
    floor_mat = bpy.data.materials.new("StudioFloorMat")
    if floor_mat.node_tree is None:
        floor_mat.use_nodes = True
    bsdf = floor_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if light_mode:
            bsdf.inputs["Base Color"].default_value = (0.82, 0.85, 0.88, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.0
            bsdf.inputs["Roughness"].default_value = 0.65
        else:
            bsdf.inputs["Base Color"].default_value = (0.032, 0.036, 0.044, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.08
            bsdf.inputs["Roughness"].default_value = 0.42
    floor.data.materials.append(floor_mat)


def render_review_sheet(
    part_id: str,
    roots: Iterable[bpy.types.Object],
    out_dir: Path = RENDERS_OUT_DIR,
    tile_w: int = 640,
    tile_h: int = 360,
    samples: int = 24,
) -> Path:
    """Render a 2x2 multi-angle Cycles CPU review sheet (Hero 3/4, Rear 3/4, Side Ortho, Front Ortho)
    and composite natively in Blender into `docs/renders/<part_id>.png`.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    all_objs = collect_hierarchy(roots)
    aabb = world_aabb_gltf(all_objs)
    cx, cy, cz = aabb["center"]
    sx, sy, sz = aabb["size"]
    center_b = Vector((cx, -cz, cy))
    span = max(sx, sy, sz, 0.35)
    radius = span * 0.65

    studio_coll = ensure_collection("_ReviewStudio")
    _setup_studio_lighting(center_b, radius, studio_coll, light_mode=False)

    cam_data = bpy.data.cameras.new("ReviewCam")
    cam_obj = bpy.data.objects.new("ReviewCam", cam_data)
    studio_coll.objects.link(cam_obj)

    scene = bpy.context.scene
    scene.camera = cam_obj
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.resolution_x = tile_w
    scene.render.resolution_y = tile_h
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    dist = span * 1.95
    views = [
        ("hero", "PERSP", center_b + Vector((dist * 0.72, -dist * 0.85, dist * 0.42)), 42.0),
        ("rear", "PERSP", center_b + Vector((-dist * 0.72, dist * 0.85, dist * 0.46)), 42.0),
        ("side", "ORTHO", center_b + Vector((dist * 1.4, 0.0, 0.0)), span * 1.38),
        ("front", "ORTHO", center_b + Vector((0.0, -dist * 1.4, 0.0)), max(sx, sy) * 1.65 + 0.15),
    ]

    tile_paths: list[Path] = []
    for tag, ctype, loc, param in views:
        cam_data.type = ctype
        if ctype == "PERSP":
            cam_data.lens = param
        else:
            cam_data.ortho_scale = param
        cam_obj.location = loc
        direction = center_b - loc
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        tpath = out_dir / f"_{part_id}_{tag}.png"
        scene.render.filepath = str(tpath)
        bpy.ops.render.render(write_still=True)
        tile_paths.append(tpath)

    full_w, full_h = tile_w * 2, tile_h * 2
    out_img = bpy.data.images.new(f"Sheet_{part_id}", width=full_w, height=full_h, alpha=True)
    buf = [0.04, 0.045, 0.055, 1.0] * (full_w * full_h)

    placements = [
        (0, tile_h),
        (tile_w, tile_h),
        (0, 0),
        (tile_w, 0),
    ]
    for tpath, (ox, oy) in zip(tile_paths, placements):
        timg = bpy.data.images.load(str(tpath))
        tpix = list(timg.pixels)
        for y in range(tile_h):
            src_start = y * tile_w * 4
            dst_start = ((oy + y) * full_w + ox) * 4
            buf[dst_start : dst_start + tile_w * 4] = tpix[src_start : src_start + tile_w * 4]
        bpy.data.images.remove(timg)
        tpath.unlink(missing_ok=True)

    for x in range(full_w):
        for dy in (-1, 0, 1):
            idx = ((tile_h + dy) * full_w + x) * 4
            buf[idx : idx + 4] = [0.06, 0.55, 0.72, 1.0]
    for y in range(full_h):
        for dx in (-1, 0, 1):
            idx = (y * full_w + (tile_w + dx)) * 4
            buf[idx : idx + 4] = [0.06, 0.55, 0.72, 1.0]

    out_img.pixels.foreach_set(buf)
    final_path = out_dir / f"{part_id}.png"
    out_img.filepath_raw = str(final_path)
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)

    for obj in list(studio_coll.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.collections.remove(studio_coll)

    return final_path


def render_mode_thumbnail(
    mode_id: str,
    roots: Iterable[bpy.types.Object],
    out_dir: Path,
    width: int = 384,
    height: int = 192,
    samples: int = 20,
) -> Path:
    """Render a clean, bright architectural WayneTech side-3/4 thumbnail for UI mode selector cards."""
    out_dir.mkdir(parents=True, exist_ok=True)
    all_objs = collect_hierarchy(roots)
    aabb = world_aabb_gltf(all_objs)
    cx, cy, cz = aabb["center"]
    sx, sy, sz = aabb["size"]
    center_b = Vector((cx, -cz, cy * 0.94))
    span = max(sx, sy, sz, 2.8)
    radius = span * 0.65

    studio_coll = ensure_collection("_ThumbStudio")
    _setup_studio_lighting(center_b, radius, studio_coll, light_mode=True)

    cam_data = bpy.data.cameras.new("ThumbCam")
    cam_data.type = "PERSP"
    cam_data.lens = 48.0
    cam_obj = bpy.data.objects.new("ThumbCam", cam_data)
    studio_coll.objects.link(cam_obj)

    scene = bpy.context.scene
    scene.camera = cam_obj
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "AgX"

    floor = studio_coll.objects.get("StudioFloor")
    if floor is not None:
        floor.is_shadow_catcher = True

    loc = center_b + Vector((4.65, -1.65, 0.90))
    cam_obj.location = loc
    cam_obj.rotation_euler = (center_b - loc).to_track_quat("-Z", "Y").to_euler()

    out_path = out_dir / f"{mode_id}.png"
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)

    scene.render.film_transparent = False
    for obj in list(studio_coll.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.collections.remove(studio_coll)
    return out_path
