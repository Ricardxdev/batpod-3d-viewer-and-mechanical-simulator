# Agent R8 — Cross-Assembly Integration & Transformation Compliance Audit

**Auditor**: Agent R8 (Cross-Assembly Integration & Transformation Compliance Auditor)
**Scope**: Full assembled Batpod MK-IV (`chassis.glb`, `front_assembly.glb`, `rear_powertrain.glb`, `ergonomics.glb`, `armor_aero.glb`, `weapons.glb` + `src/` React Three Fiber runtime) across all 4 modes (`cruise`, `pursuit`, `combat`, `crab_strafe`)
**Inputs Audited**: `R1`–`R7` review reports, `public/models/assembly_validation.json`, `specs/datums.json`, `specs/transformation.json`, and 4-mode Cycles renders (`docs/renders/full_assembly_{cruise,pursuit,combat,crab_strafe}.png`)

---

## 1. Executive Summary & Current Baseline

### Verified Cross-Assembly Passes
- **Master Joint & Datum Alignment**: **62 / 62 `JNT_*` pivots** exported across all 6 `.glb` assemblies with **`0.0000 mm` max world-position error** (tolerance `<= 1.000 mm`).
- **Static Ground Contact**: Front tire `y_min = +0.06 mm`, rear tire `y_min = +0.07 mm`, chassis belly `y_min = 192.0 mm (>= 190 mm)`.
- **Automated Typecheck & Unit Suite**: `npx tsc --noEmit` PASS, `vite build` PASS (`674 ms`), `vitest` 39/39 PASS.
- **Visual Silhouette Cohesion**: `full_assembly_cruise.png` and `full_assembly_crab_strafe.png` show an iconic, mechanically grounded Batpod silhouette with exposed dual high-arch portal swingarms, 90° rotating trunnion carriers, drilled stainless brake rotors, bronze 6-piston calipers, and hubless rim-drive rings.

### Why Full Sign-Off Requires Phase 4 Remediation
Independent audits (`R1`–`R7`) identified **44 `P0` blockers** and **26 `P1` major findings** across the 6 Blender parts and the R3F runtime, including **1 spec inconsistency** (`JNT_THRUSTER_PETAL_0..5` hinge Z) and **6 cross-subsystem geometric boundary overlaps** that require unified single-owner arbitration before remediation.

| Subsystem | Reviewer | `P0` | `P1` | `P2` | Initial Verdict |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `chassis` (`B1`) | R1 | 5 | 5 | 4 | `FAIL` |
| `front_assembly` (`B2`) | R2 | 7 | 3 | — | `FAIL` |
| `rear_powertrain` (`B3`) | R3 | 6 | 3 | 3 | `FAIL` |
| `ergonomics` (`B4`) | R4 | 5 | 3 | — | `FAIL` |
| `armor_aero` (`B5`) | R5 | 7 | 3 | — | `FAIL` |
| `weapons` (`B6`) | R6 | 9 | 3 | 3 | `FAIL` |
| `src/` R3F Runtime (`B7`) | R7 | 5 | 6 | 6 | `FAIL` |
| **Total** | **R1–R7** | **44** | **26** | **16** | **`FAIL (Phase 4 Remediation Required)`** |

---

## 2. Canonical Spec & Cross-Part Ownership Arbitration

To ensure parallel Phase 4 fixes eliminate every inter-part collision permanently without shifting overlaps onto neighboring parts, the following single-owner boundaries are **LOCKED**:

1. **Spec Fix — Thruster Petal Hinge Plane (`specs/transformation.json` ↔ `specs/datums.json`)**:
   - `specs/datums.json` locks `thruster_petal_hinge_z = -0.580 m`, `thruster_closed_exit_z = -0.640 m`.
   - **Action**: Update `JNT_THRUSTER_PETAL_0..5` in `specs/transformation.json` from `z = -0.64` to **`z = -0.58`** so petals hinge forward at `z = -0.580 m`, extend rearward to `z = -0.640 m`, and rotate `+24°` radially **outward** in Pursuit (`R3 P0-1`).
2. **Spec Fix — `low_wheel` Camera Polar Angle (`specs/transformation.json`)**:
   - Raise `camera_presets.low_wheel.position_gltf[1]` from `0.34 m` to **`0.56 m`** (target `y = 0.48 m`) so polar angle (`~84.5°`) stays strictly inside `max_polar_deg = 87.5°` (`R7 P1-6`).
3. **B1 ↔ B2 (Steering Head Seam)**:
   - **B1** owns the telescoping front spine rail terminating in a clean front docking flange at `z <= 0.460 m` (remove overlapping B1 steering-head clamp collars/gussets ahead of `z = 0.465 m`).
   - **B2** owns the complete `24.000°` steering head tube, bearing cups, gussets, and bolting flange from `z = 0.460 m` forward (`R2 P1-2`).
4. **B1 ↔ B3 (Rear Telescoping Subframe & Thruster Cavity)**:
   - **B1** owns `JNT_SPINE_REAR_EXTEND`, twin rear rails, swingarm clevis ears (`[±0.17, 0.44, -0.44]`), and upper shock tower (`[0, 0.68, -0.38]`) — keeping the rear hydraulic clevis/thrust yoke strictly forward of `z >= -0.494 m` at `-0.10 m` extension and routing arched shock tower legs cleanly outside `r >= 112 mm` from `(0, 0.52)` (`R1 P0-3, P0-5`).
   - **B3** removes duplicate `RSUB_*` cage slabs already owned by B1, keeps `PT_MicroTurbine_PlenumCore` aft of `z <= -0.525 m` (or tapered cleanly below `r <= 0.088 m`), routes exhaust headers below `y <= 0.345 m` back to `z = -0.545 m`, and harmonizes its rear tire tread & caliper truss with B2's sleek Batpod aesthetic (`R3 P0-5, P1-2`).
5. **B1 ↔ B4 (Pursuit 4-Bar Saddle & Hydraulic Clearance)**:
   - **B1** raises `Chassis_MidRearSpineDeck` underside to `y >= 0.617 m` (clearing `SpineFront_InnerTiRail`) while keeping top deck flush `y <= 0.630 m` (`R1 P0-2`).
   - **B4** raises the Pursuit chest-cradle underside clearance profile and relocates/tracks the compact saddle hydraulic actuator cleanly (`y_base >= 0.635 m` or dual external compact micro-actuators flanking the four-bar rockers) so zero saddle or rod geometry dips into B1's spine deck at `+22°` Pursuit (`R4 P0-1, P0-2`).
6. **B4 ↔ B5 ↔ B6 (Weapons Bay Doors, Handlebars & Fixed Shrouds)**:
   - **B5** trims hinged `JNT_BAY_DOOR_L/R` rear edge forward to **`z >= 0.382 m`** (with a fixed lower flank trim panel for `z = 0.242..0.376 m`), opens the bottom lip to `|x| >= 0.322 m`, keeps `FrontCap` `z <= 0.654 m`, raises `JNT_COWL_NOSE` underside `y_pursuit >= 0.812 m` with exposed LED projectors in the brow (`y_cruise = 0.855–0.905 m`), widens tail fairing inner slot to `|x| >= 0.080 m`, lowers `TailCrossBridge` to `y = 0.631–0.645 m`, and shifts fixed side armor cleanly outside B1 (`|x| >= 0.240 m`) & B4 handlebar columns (`R5 P0-2..P0-7`).
   - **B6** anchors guideway inboard brackets cleanly onto B1 (`|x| = 0.236 m`) and grapple well support legs onto B1 (`y = 0.645 m`), shifts stowed grapple pod rearward to `z ∈ [0.355, 0.452 m]` (clearing B2 upper clamp `z_min = 0.465` by `>= +12 mm`), shifts cannon barrel CL to `|x| = 0.305 m` with muzzle tip `z_stowed <= 0.638 m` / `z_deployed <= 0.858 m` (clearing B2 front tire at Combat `±15°` steer), fixes rail/pillow clearances & ACME screw engagement, adds `build_and_export()`, and cleans recoil/gimbal self-collisions (`R6 P0-1..P0-9`).
7. **Shared Blender Export Pipeline (`export_utils.py` & `validate_assembly.py`)**:
   - Add automatic depsgraph-evaluated **rigid mesh batching by `(parent_joint × material)`** in `export_part_glb_and_manifest()` — cutting total scene draw calls from `1,865` down to `~150` while preserving all 62 `JNT_*` and `DATUM_*` Empties (`R1 P1-5, R2 P1-3, R5 P1-2, R6 P1-3`).
   - Upgrade `validate_assembly.py` to measure **true evaluated vertex min-Y** (eliminating rotated-AABB false `-0.043 m` reading in Pursuit) and render clean white-studio side-profile thumbnails (`public/thumbs/*.png`) for the Wayne Enterprises UI.

---

## 3. Prioritized Phase 4 Remediation Checklist

- **Pipeline & Specs (Coordinator)**:
  - Update `specs/transformation.json` (`JNT_THRUSTER_PETAL_0..5` `z = -0.58`, `low_wheel` `y = 0.56`).
  - Add `(parent × material)` rigid mesh batching in `modeling/common/export_utils.py`.
  - Add vertex-level ground contact check + mode thumbnails in `modeling/validate_assembly.py`.
- **Agent B1 (`b1_chassis.py`)**: Fix `P0-1..P0-5` (bolt seating, mid-rear deck underside, rear shock arch collar clearance & `r >= 112 mm` arch clearance, front return hose termination, rear hydraulic clevis `z >= -0.494`) + `P1-1..P1-4` (rear hose fittings, carbon inlay inset, powertrain cavity framing, clean side spar topology; remove duplicate steering collars ahead of `z = 0.465`).
- **Agent B2 (`b2_front_assembly.py`)**: Fix `P0-1..P0-7` (caliper/rotor radial & axial clearance, `CrownBridge` ±90° detent holes, tie-rod lug webs, steering damper fixed post/body separation, coil-over reservoir/spring/rod clearances, steering clamp axial offset, brake line bulkhead union) + `P1-1..P1-3` (hubless roller bearing track & coil air gap, clean B1 docking flange seam, clean slew-race bevel topology).
- **Agent B3 (`b3_rear_powertrain.py`)**: Fix `P0-1..P0-6` (thruster petals hinged at `z = -0.58` flaring outward to `-0.64`, hard `y = 0.835` fixed-portal vs rotating-U-yoke separation, `Detent90` moved to `(-0.080, 0.0)` with drilled bores, rear caliper/rotor clearance, exhaust/plenum clearance & removal of duplicate B1 `RSUB_*`, monoshock bump-stop/spring/reservoir clearance) + `P1-1..P1-3` (brake hose union, sleek stealth Batpod tire tread & triangulated caliper truss matching B2, chamfered inverter/sump housings).
- **Agent B4 (`b4_ergonomics.py`)**: Fix `P0-1..P0-5` (Pursuit-safe saddle hydraulic geometry/placement, Pursuit `+22°` chest-cradle spine clearance & front tie bar relocation, handlebar-to-column & control-line clearance, footpeg carriage & rear master cylinder track/end-block clearance, anchored left shift linkage) + `P1-1..P1-3` (HB flange seated onto B1 spar, four-bar thrust washer axial clearance, anchored brake hose & tie-rod heim).
- **Agent B5 (`b5_armor_aero.py`)**: Fix `P0-1..P0-7` (rebuild fresh GLB with exposed brow LED projectors, anchor all floating hinges/canopy/tail/skirt brackets/bolts to B1/flanks, clear internal moving-hinge ears across all 5 panel families, trim hinged bay door to `z >= 0.382 m` & open bottom lip `|x| >= 0.322`, raise nose cowl belly `y_pursuit >= 0.812 m`, shift fixed side shrouds clear of B1/B4/B6, widen tail fairing slot `|x| >= 0.080` & lower crossbridge `y = 0.631–0.645`) + `P1-1..P1-3`.
- **Agent B6 (`b6_weapons.py`)**: Fix `P0-1..P0-9` (anchor guideways to B1 `|x|=0.236` & grapple well to B1 `y=0.645`, lengthen ACME screw & telescoping lift posts for full `+0.085 m` engagement, rebuild linear rail carriage clearing front pillow block, clear recoil barrel/rod & `±12°` gimbal pitch/yaw self-collisions, shift stowed grapple pod `z <= 0.452` behind B2 upper clamp, clear closed B5 bay/shoulder & B4 column, add `build_and_export()`/`main()`, offset cannon CL to `|x|=0.305` for `+15°` Combat steer clearance) + `P1-1..P1-2`.
- **Agent B7 (`src/` Runtime + `batman.mp4` UI)**: Fix ALL `R7 P0-1..P0-5` & `P1-1..P1-6` (cache `restLocalDirToTarget` for shocks, persist `state.transform` every frame, separate dynamic dive/squat from `ILK_PURSUIT_SADDLE`, smooth `playDirection = -1` mid-transition redirects with exact `d1/(d1+d2)` timing, clamp dynamic swingarms & lean tire-shoulder roll pivot, enable reverse stow guards, fix `cruise` scrubber start `0.0`, move `<InspectorOverlay>` outside `vehicleRootRef`, deduplicate material clones, rotate road grid by `vehicleYawRad`, fix `telemetry.ts` heave double-count, settle `low_wheel` camera) + redesign the viewer/UI inspired by `batman.mp4` (Wayne Enterprises bright architectural configurator + live Finish & Trim PBR swatches + Studio/Batcave toggle).

---

**VERDICT: `FAIL (Phase 4 Remediation Required)`**
