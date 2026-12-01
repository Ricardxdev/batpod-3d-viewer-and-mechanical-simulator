"""Shared Blender 5.3 Principled PBR material library for the Batpod.
Uses clean Principled BSDF parameters so glTF 2.0 export matches Cycles and React Three Fiber 1:1.
"""
from __future__ import annotations

import bpy

MATERIAL_DEFS: dict[str, dict] = {
    "MAT_CARBON_MATTE": {
        "base_color": (0.042, 0.046, 0.054, 1.0),
        "metallic": 0.12,
        "roughness": 0.42,
        "coat_weight": 0.18,
        "coat_roughness": 0.30,
        "specular": 0.55,
    },
    "MAT_ARMOR_CERAMIC": {
        "base_color": (0.028, 0.031, 0.036, 1.0),
        "metallic": 0.18,
        "roughness": 0.48,
        "coat_weight": 0.12,
        "coat_roughness": 0.38,
        "specular": 0.50,
    },
    "MAT_TITANIUM_MACHINED": {
        "base_color": (0.24, 0.255, 0.28, 1.0),
        "metallic": 0.92,
        "roughness": 0.27,
        "specular": 0.65,
    },
    "MAT_ALUMINUM_DARK_ANODIZED": {
        "base_color": (0.095, 0.105, 0.125, 1.0),
        "metallic": 0.88,
        "roughness": 0.32,
        "specular": 0.60,
    },
    "MAT_STEEL_CHROME_ROD": {
        "base_color": (0.84, 0.86, 0.89, 1.0),
        "metallic": 1.0,
        "roughness": 0.07,
        "specular": 0.85,
    },
    "MAT_ROTOR_STEEL": {
        "base_color": (0.48, 0.50, 0.53, 1.0),
        "metallic": 0.96,
        "roughness": 0.24,
        "specular": 0.75,
    },
    "MAT_EXHAUST_TITANIUM_HEAT": {
        "base_color": (0.24, 0.19, 0.16, 1.0),
        "metallic": 0.94,
        "roughness": 0.28,
        "specular": 0.70,
    },
    "MAT_COPPER_COIL": {
        "base_color": (0.58, 0.38, 0.15, 1.0),
        "metallic": 0.93,
        "roughness": 0.24,
        "specular": 0.72,
    },
    "MAT_CALIPER_BRONZE": {
        "base_color": (0.34, 0.25, 0.13, 1.0),
        "metallic": 0.86,
        "roughness": 0.30,
        "specular": 0.65,
    },
    "MAT_TIRE_RUBBER": {
        "base_color": (0.024, 0.025, 0.028, 1.0),
        "metallic": 0.0,
        "roughness": 0.78,
        "specular": 0.30,
    },
    "MAT_GRIP_RUBBER": {
        "base_color": (0.042, 0.045, 0.05, 1.0),
        "metallic": 0.0,
        "roughness": 0.66,
        "specular": 0.35,
    },
    "MAT_SADDLE_LEATHER": {
        "base_color": (0.048, 0.050, 0.056, 1.0),
        "metallic": 0.0,
        "roughness": 0.56,
        "coat_weight": 0.08,
        "coat_roughness": 0.45,
        "specular": 0.40,
    },
    "MAT_BRAIDED_HOSE": {
        "base_color": (0.14, 0.15, 0.165, 1.0),
        "metallic": 0.74,
        "roughness": 0.38,
        "specular": 0.55,
    },
    "MAT_GUNMETAL_WEAPON": {
        "base_color": (0.072, 0.078, 0.088, 1.0),
        "metallic": 0.86,
        "roughness": 0.35,
        "specular": 0.60,
    },
    "MAT_FASTENER_STEEL": {
        "base_color": (0.36, 0.38, 0.42, 1.0),
        "metallic": 0.94,
        "roughness": 0.22,
        "specular": 0.70,
    },
    "MAT_OPTIC_LENS": {
        "base_color": (0.03, 0.07, 0.12, 1.0),
        "metallic": 0.15,
        "roughness": 0.04,
        "coat_weight": 1.0,
        "coat_roughness": 0.02,
        "specular": 0.90,
    },
    "MAT_EMISSIVE_HEADLIGHT": {
        "base_color": (0.94, 0.97, 1.0, 1.0),
        "metallic": 0.0,
        "roughness": 0.12,
        "emission_color": (0.90, 0.96, 1.0, 1.0),
        "emission_strength": 14.0,
    },
    "MAT_EMISSIVE_TAIL": {
        "base_color": (0.85, 0.04, 0.02, 1.0),
        "metallic": 0.0,
        "roughness": 0.18,
        "emission_color": (1.0, 0.04, 0.02, 1.0),
        "emission_strength": 9.0,
    },
    "MAT_EMISSIVE_CYAN": {
        "base_color": (0.06, 0.76, 1.0, 1.0),
        "metallic": 0.0,
        "roughness": 0.16,
        "emission_color": (0.06, 0.80, 1.0, 1.0),
        "emission_strength": 6.0,
    },
    "MAT_EMISSIVE_AMBER": {
        "base_color": (1.0, 0.56, 0.04, 1.0),
        "metallic": 0.0,
        "roughness": 0.18,
        "emission_color": (1.0, 0.54, 0.02, 1.0),
        "emission_strength": 5.5,
    },
}


def get_material(name: str) -> bpy.types.Material:
    """Return or create a named Batpod PBR material compatible with Blender 5.3+."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing

    spec = MATERIAL_DEFS.get(name)
    if spec is None:
        raise KeyError(f"Unknown Batpod material '{name}'. Valid: {sorted(MATERIAL_DEFS.keys())}")

    mat = bpy.data.materials.new(name=name)
    # In Blender 5.x node_tree exists by default; fall back cleanly if needed.
    if mat.node_tree is None:
        mat.use_nodes = True

    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        nt.nodes.clear()
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = spec["base_color"]
    bsdf.inputs["Metallic"].default_value = spec.get("metallic", 0.0)
    bsdf.inputs["Roughness"].default_value = spec.get("roughness", 0.5)

    if "specular" in spec and "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec["specular"]
    if "coat_weight" in spec and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = spec["coat_weight"]
    if "coat_roughness" in spec and "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = spec["coat_roughness"]
    if "emission_color" in spec and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = spec["emission_color"]
    if "emission_strength" in spec and "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = spec["emission_strength"]

    return mat


def get_all_materials() -> dict[str, bpy.types.Material]:
    return {name: get_material(name) for name in MATERIAL_DEFS}


def assign_material(obj: bpy.types.Object, mat: bpy.types.Material | str) -> None:
    material = get_material(mat) if isinstance(mat, str) else mat
    if obj.data is None:
        return
    if len(obj.data.materials) == 0:
        obj.data.materials.append(material)
    else:
        obj.data.materials[0] = material
