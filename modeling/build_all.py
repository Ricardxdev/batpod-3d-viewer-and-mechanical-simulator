"""Master headless Blender 5.3 build script: builds all 6 Batpod sub-assemblies,
exports public/models/*.glb + *.manifest.json, and renders docs/renders/*.png.
Run via: blender --background --python modeling/build_all.py
"""
from __future__ import annotations

import importlib
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PARTS = [
    ("chassis", "modeling.parts.b1_chassis"),
    ("front_assembly", "modeling.parts.b2_front_assembly"),
    ("rear_powertrain", "modeling.parts.b3_rear_powertrain"),
    ("ergonomics", "modeling.parts.b4_ergonomics"),
    ("armor_aero", "modeling.parts.b5_armor_aero"),
    ("weapons", "modeling.parts.b6_weapons"),
]


def main() -> None:
    t0 = time.time()
    built = []
    for part_id, mod_name in PARTS:
        print(f"\n=== [BUILD] {part_id} ({mod_name}) ===", flush=True)
        pt0 = time.time()
        mod = importlib.import_module(mod_name)
        if hasattr(mod, "build_and_export"):
            manifest = mod.build_and_export()
        elif hasattr(mod, "build_rear_powertrain"):
            manifest = mod.build_rear_powertrain(render_sheet=True)
        elif hasattr(mod, "main"):
            manifest = mod.main()
        elif hasattr(mod, "build"):
            from modeling.common.coords import clear_scene
            from modeling.common.export_utils import (
                export_part_glb_and_manifest,
                render_review_sheet,
            )

            clear_scene()
            roots = mod.build()
            if not isinstance(roots, (list, tuple)):
                roots = [roots]
            manifest = export_part_glb_and_manifest(part_id, roots)
            render_review_sheet(part_id, roots)
        else:
            raise RuntimeError(f"Module {mod_name} exposes neither build_and_export(), main(), nor build()")
        dt = time.time() - pt0
        tris = manifest.get("total_tris", "?") if isinstance(manifest, dict) else "?"
        print(f"=== [DONE] {part_id}: {tris} tris in {dt:.1f}s ===", flush=True)
        built.append(part_id)

    print(f"\nALL {len(built)} PARTS BUILT IN {time.time() - t0:.1f}s.", flush=True)


if __name__ == "__main__":
    main()
