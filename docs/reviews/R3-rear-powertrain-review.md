# Agent R3 — Independent Technical Audit Report: Rear Swingarm, Powertrain & Thruster (`B3`)

- **Audited Subsystem**: Rear Swingarm, Hybrid Electric-Turbine Powertrain, Variable Thruster & Rear Wheel (`rear_powertrain`)
- **Builder Agent**: Agent B3
- **Reviewer Agent**: Agent R3 (Independent Mechanical & 3D Technical Auditor)
- **Audited Artifacts**:
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py)
  - [public/models/rear_powertrain.manifest.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/rear_powertrain.manifest.json)
  - [public/models/rear_powertrain.glb](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/rear_powertrain.glb) *(direct glTF binary vertex, triangle, transform & kinematic verification)*
  - [specs/datums.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/datums.json) & [specs/transformation.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/transformation.json)
  - [docs/renders/rear_powertrain.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/rear_powertrain.png) *(plus cross-comparison against [front_assembly.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/front_assembly.png) and [full_assembly_cruise.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_cruise.png), [full_assembly_pursuit.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_pursuit.png), [full_assembly_crab_strafe.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_crab_strafe.png))*

---

## Executive Verdict

> **VERDICT: `FAIL (Remediation Required)`**

**Severity Summary**: **`6 P0 (BLOCKER)`** · **`3 P1 (MAJOR)`** · **`3 P2 (MINOR)`**

While Agent B3 nailed several foundational contracts—exact **16/16 `JNT_*` pivot coordinates (`<= 0.0001 mm` error)**, exact **two-root scene graph separation** (`JNT_POWERTRAIN_ATTACH` vs `JNT_REAR_SPINE_ATTACH`), exact **rear tire ground contact (`y_min = +0.00007 m`)**, clean weighted normals (`0` invalid normals across `99,792` tris), and valid monoshock barrel/rod containment (`29.0%` stroke ratio)—direct 3D mesh-level kinematic simulation on the exported `rear_powertrain.glb` uncovered **six P0 mechanical blockers** that prevent the thruster, 90° Crab-Strafe portal, hub lock pin, spinning wheel/calipers, telescoping rear bogie, and compressed monoshock from functioning without severe solid-through-solid interpenetration.

---

## 7-Point Mechanical Compliance Checklist Summary

| # | Compliance Gate | Status | Key Quantitative Evidence |
| :---: | :--- | :---: | :--- |
| 1 | **Physical Anchoring & Two-Root Load Paths** | **FAIL** (`P0-5`, `P1-1`) | Two GLB scene roots (`JNT_POWERTRAIN_ATTACH`, `JNT_REAR_SPINE_ATTACH`) are cleanly separated in hierarchy, and each branch forms 1 connected component in Cruise (`tol = 4 mm`). **Fails** due to detached rear brake hoses (`14.2 mm` air gap / `25.8 mm` to banjo center, `P1-1`), severe Branch A↔B crash at `-0.09/-0.10 m` spine travel (`P0-5`), and duplicated subframe cage colliding with B1's `SpineRear_*` (`P0-5`). |
| 2 | **Valid Joint Kinematics** | **FAIL** (`P0-1`, `P0-3`) | All **16/16** `JNT_*` nodes match `specs/transformation.json` within **`0.0001 mm`** with exact hierarchy, identity rest rotations, and unit scales. **Fails** because `JNT_THRUSTER_PETAL_0..5` are mechanically inverted (collapsing inward at `+24°`, `P0-1`) and `RHP_LockDetent90Socket` is placed `180°` opposite the lock pin (`160.0 mm` miss at `+90°`, `P0-3`). |
| 3 | **Hydraulic & Damper Integrity** | **FAIL** (`P0-6`) | Anchors exact (`[0, 0.68, -0.38]` ↔ `[0, 0.80, -0.72]`); barrel `185.0 mm`, stroke `53.62 mm` (**`29.0% < 75%`**); chrome rod tip stays inside `[60.6, 114.2] mm` of barrel `[16.0, 201.0] mm`; `+35.7 mm` vertical clearance above thruster & `+171.3 mm` clear of 90° tire. **Fails** because rigid coil spring, lower spring retainer, and bump stop interpenetrate the seal gland/barrel by **`9.6–39.4 mm`** in Pursuit & Full Bump (`P0-6`). |
| 4 | **Datum Accuracy (`<= 1.0 mm`)** | **PASS*** *(with spec conflict in `P0-1`)* | All 16 joints match `specs/transformation.json` to **`<= 0.0001 mm`**. Overall Cruise AABB `[-0.2965, 0.00007, -1.46493]` to `[+0.2965, 0.8930, +0.0595]` fits inside `part_envelopes_cruise.rear_powertrain` (`[-0.34, 0.0, -1.48]` to `[+0.34, 0.90, +0.10]`). *Note*: `specs/datums.json` (`DATUM_THRUSTER_PETAL_HINGE_Z = -0.58`) conflicts with `specs/transformation.json` (`JNT_THRUSTER_PETAL_0..5` `z = -0.64`), directly causing `P0-1`. |
| 5 | **Zero Interpenetration (All 4 Modes & Transitions)** | **FAIL** (`P0-1`, `P0-2`, `P0-4`, `P0-5`, `P0-6`) | Exact 3D triangle checks found solid-through-solid collisions in: **(a)** Thruster petals vs iris ring/core (`48` hits @ `0°`, `42` hits @ `24°`, up to `27.2 mm`), **(b)** Fixed portal/swingarm vs rotating U-yoke across `0°–90°` Crab-Strafe (`12–20` hits, up to `44.0 mm`), **(c)** Spinning rear rotors/spider/rim vs calipers (`6` hits, `6–29.1 mm`), **(d)** Branch A vs Branch B at `-0.09 m` (`4` hits) and `-0.10 m` (`14` hits, up to `61.7 mm`), **(e)** Monoshock spring/bump stop vs gland/barrel (`6–9` hits). |
| 6 | **Ground Contact (`y = 0.000 ± 0.002 m`)** | **PASS** | `RWH_TacticalTire` Cruise vertex bounds: `x ∈ [-0.20950, +0.20950]` (`W = 0.4190 m`), `y ∈ [+0.00007, +0.77993]` (**`+0.07 mm`** ground error, well within `±2.0 mm`), `z ∈ [-1.46493, -0.68507]` (`D = 0.77986 m`). |
| 7 | **Visual, Shading & Industrial Detail Quality** | **FAIL** (`P1-2`, `P1-3`) | Clean weighted normals (`0` invalid normals, `1` degenerate tri in `99,792` tris, `1.70 MB` GLB, all 16 canonical PBR materials). **Fails** visual integration because rear tire's blocky mud-terrain/tractor lugs clash strongly with B2's sleek stealth-slick front tire (`P1-2`), caliper bracket is a flat slab (`P1-2`), and forward inverter/sump blocks read as plain rectangular bricks (`P1-3`). |

---

## Detailed Quantitative Verification Tables

### A. Joint Pivot & Hierarchy Verification (All 16 `JNT_*` Nodes in `rear_powertrain.glb`)

| Joint Name | GLB Parent | Spec Parent | Actual GLB World Pos (m) | Error (mm) | Status |
| :--- | :--- | :--- | :---: | ---: | :---: |
| `JNT_POWERTRAIN_ATTACH` | `None` *(Root A)* | `JNT_CHASSIS_ROOT` | `[0.00000, 0.38000, -0.14000]` | `0.0000` | PASS |
| `JNT_THRUSTER_ROOT` | `JNT_POWERTRAIN_ATTACH` | `JNT_POWERTRAIN_ATTACH` | `[0.00000, 0.52000, -0.64000]` | `0.0000` | PASS |
| `JNT_THRUSTER_PETAL_0` | `JNT_THRUSTER_ROOT` | `JNT_THRUSTER_ROOT` | `[0.00000, 0.60500, -0.64000]` | `0.0000` | FAIL (`P0-1` inverted) |
| `JNT_THRUSTER_PETAL_1` | `JNT_THRUSTER_ROOT` | `JNT_THRUSTER_ROOT` | `[+0.07361, 0.56250, -0.64000]` | `0.0000` | FAIL (`P0-1` inverted) |
| `JNT_THRUSTER_PETAL_2` | `JNT_THRUSTER_ROOT` | `JNT_THRUSTER_ROOT` | `[+0.07361, 0.47750, -0.64000]` | `0.0000` | FAIL (`P0-1` inverted) |
| `JNT_THRUSTER_PETAL_3` | `JNT_THRUSTER_ROOT` | `JNT_THRUSTER_ROOT` | `[0.00000, 0.43500, -0.64000]` | `0.0000` | FAIL (`P0-1` inverted) |
| `JNT_THRUSTER_PETAL_4` | `JNT_THRUSTER_ROOT` | `JNT_THRUSTER_ROOT` | `[-0.07361, 0.47750, -0.64000]` | `0.0000` | FAIL (`P0-1` inverted) |
| `JNT_THRUSTER_PETAL_5` | `JNT_THRUSTER_ROOT` | `JNT_THRUSTER_ROOT` | `[-0.07361, 0.56250, -0.64000]` | `0.0000` | FAIL (`P0-1` inverted) |
| `JNT_REAR_SPINE_ATTACH` | `None` *(Root B)* | `JNT_SPINE_REAR_EXTEND` | `[0.00000, 0.48000, -0.36000]` | `0.0000` | PASS *(collides `P0-5`)* |
| `JNT_REAR_SWINGARM` | `JNT_REAR_SPINE_ATTACH` | `JNT_REAR_SPINE_ATTACH` | `[0.00000, 0.44000, -0.44000]` | `0.0000` | PASS |
| `JNT_REAR_SHOCK_UPPER` | `JNT_REAR_SPINE_ATTACH` | `JNT_REAR_SPINE_ATTACH` | `[0.00000, 0.68000, -0.38000]` | `0.0000` | PASS |
| `JNT_REAR_SHOCK_LOWER` | `JNT_REAR_SWINGARM` | `JNT_REAR_SWINGARM` | `[0.00000, 0.80000, -0.72000]` | `0.0000` | PASS |
| `JNT_REAR_PORTAL` | `JNT_REAR_SWINGARM` | `JNT_REAR_SWINGARM` | `[0.00000, 0.83500, -1.07500]` | `0.0001` | FAIL (`P0-2` < `0.835`) |
| `JNT_REAR_HUB_LOCK` | `JNT_REAR_PORTAL` | `JNT_REAR_PORTAL` | `[0.00000, 0.85500, -0.99500]` | `0.0000` | FAIL (`P0-3` miss @ 90°) |
| `JNT_REAR_HUB_PIVOT` | `JNT_REAR_PORTAL` | `JNT_REAR_PORTAL` | `[0.00000, 0.83500, -1.07500]` | `0.0001` | FAIL (`P0-2`, `P0-4`) |
| `JNT_REAR_WHEEL_SPIN` | `JNT_REAR_HUB_PIVOT` | `JNT_REAR_HUB_PIVOT` | `[0.00000, 0.39000, -1.07500]` | `0.0000` | FAIL (`P0-4` caliper hit) |

### B. Clearance & Monoshock Axial Stackup Audit

| Clearance / Structural Metric | Spec Requirement | Measured Value | Verdict |
| :--- | :---: | :---: | :---: |
| Closed thruster exit `min_z` | `>= -0.645 m` | `-0.64220 m` | PASS *(static Z only; `P0-1` inverted)* |
| Closed thruster → Cruise rear tire (`z = -0.68507 m`) | `>= +40.0 mm` | `+42.87 mm` | PASS *(static Z only)* |
| Swan-neck swingarm over-tire `min_y` (`z < -0.680 m`) | `>= 0.815 m` (bridge `>= 0.835 m`) | `0.81538 m` (`RPRT/Arm: 0.818 m`) | **FAIL** (`-17.0 mm` vs `portal_bridge_min_y = 0.835 m`, `P0-2`) |
| U-yoke crown `min_y` | `>= 0.805 m` | `0.80600 m` (`+26.0 mm` over tire) | PASS *(top `0.8375 m` clips portal, `P0-2`)* |
| U-yoke drop-leg inner `|x|` | `>= 0.230 m` | `0.23400 m` (`+24.0 mm` over tire) | PASS |
| Rim-drive stator coil OD (`0.1572 m`) → rotor ID (`0.1680 m`) | `> 0 mm` air gap | `+10.8 mm` radial air gap | PASS |
| Monoshock stroke / barrel length (`53.62 / 185.0 mm`) | `<= 75%` | `29.0%` (`rod_tip ∈ [60.6, 114.2] mm`) | PASS *(rod only; spring/bump stop FAIL `P0-6`)* |
| Monoshock lowest Y (`0.6578 m`) → Thruster top (`0.6221 m`) | `> 0 mm` | `+35.7 mm` | PASS |
| Monoshock spring / bump-stop axial gap (Pursuit / Full Bump) | `>= 0 mm` | **Pursuit: `-18.6 mm` / `-9.6 mm`** · **Bump: `-39.4 mm` / `-30.4 mm`** | **FAIL (`P0-6`)** |
| Rear tire Cruise ground contact `min_y` | `0.000 ± 0.002 m` | `+0.00007 m` (`+0.07 mm`) | PASS |

---

## Findings & Actionable Line-Level Fix Instructions

### `P0 (BLOCKER)` Issues — Must Fix Before Sign-Off

---

#### `P0-1`: Inverted Thruster Petal Kinematics (`+24°` Collapses Petals Inward Into Turbine Core Instead of Flaring Outward)
- **Files & Lines**:
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L763-L915) (`create_thruster_petal_mesh`)
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1358-L1512) (`JNT_THRUSTER_ROOT` & `JNT_THRUSTER_PETAL_0..5`)
  - Spec discrepancy: [specs/datums.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/datums.json#L258-L262) & [L372-L374](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/datums.json#L372-L374) (`thruster_petal_hinge_z = -0.58`, `thruster_closed_exit_z = -0.64`) vs. [specs/transformation.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/transformation.json#L659-L808) (`JNT_THRUSTER_PETAL_0..5.world_pos_gltf[2] = -0.64`).
- **Root Cause & Measured Failure**:
  - `JNT_THRUSTER_PETAL_0..5` pivots and `THR_Petal_k_HingePin` sit at the **rear exit lip (`z = -0.640 m`)**, while the petal body (`THR_Petal_k_Feather`, `HeatLiner`, `SpineRib`) extends **forward (`+Z`, `z_l ∈ [-0.002, +0.060]`, i.e., `z ∈ [-0.642, -0.580]`)**.
  - Because each petal's tangent axis (e.g., `JNT_THRUSTER_PETAL_0` axis `[+1, 0, 0]`) follows the right-hand rule designed for *rearward-extending* petals (`dz < 0` flares `+Y`), rotating `+24°` in Pursuit swings the **forward** (`dz = +0.060`) edge **radially inward (`dy = -0.060 * sin(24°) = -24.4 mm`)**:
    - `THR_Petal_0_Feather` front radial band collapses from `r = [0.0822, 0.0957] m` down to **`r = [0.0654, 0.0772] m`**.
    - `THR_Petal_0_HeatLiner` collapses to **`r_min = 0.0624 m`**, punching **`27.2 mm`** through `THR_InnerExhaustLiner` (`r = 0.056..0.064 m`), `THR_InnerSealFeather_0..5`, and `THR_IrisActuatorRing`.
    - Meanwhile the rear nozzle exit (`z = -0.6485 m`) actually **closes slightly** (`r = [0.0706, 0.0817] m` vs `[0.0715, 0.0835] m` at `0°`) instead of opening!
  - Even at `0°` (Cruise), exact triangle tests show **48 intersections** where all 6 petals overlap `THR_IrisActuatorRing` (`12.0 mm`), `THR_HingeBracket_*` (`7.2–9.3 mm`), and `THR_ActuatorRod_*` (`4.5–6.1 mm`).
- **Actionable Fix Instructions**:
  1. **Contract Reconciliation (Orchestrator / T1–T2 Lock)**: Update `JNT_THRUSTER_PETAL_0..5` `world_pos_gltf[2]` in `specs/transformation.json` from `-0.64` to **`-0.58`** so it matches `specs/datums.json` (`DATUM_THRUSTER_PETAL_HINGE_Z: [0, 0.52, -0.58]`, `thruster_petal_hinge_z: -0.58`, `thruster_closed_exit_z: -0.64`). *(Note: `datums.test.ts` reads directly from `specs/transformation.json`, so both stay synced.)*
  2. **Rebuild `create_thruster_petal_mesh` ([L785-L914](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L785-L914))**:
     - Place `HingePin` at `z_l = 0.000` (`z = -0.580 m`).
     - Sweep `stations` **rearward** along `-Z`: `z_l = [0.000, -0.022, -0.046, -0.060]` (`z ∈ [-0.580, -0.640]`, closed exit strictly at `-0.640 m >= -0.645 m`, `+45.0 mm` clear of Cruise tire!).
     - Sweep `HeatLiner` (`z_l ∈ [-0.004, -0.059]`) and `SpineRib` (`z_l ∈ [-0.004, -0.056]`) rearward so `+24°` flares the rear nozzle exit tips **radially outward** by `+24.4 mm` (`bottom tip: y = 0.4106 m, z = -0.6348 m` → **`+142.7 mm`** clear of Pursuit rear tire at `z = -0.7775 m`!).
  3. **Clear Static Thruster Ring & Liner ([L1369-L1511](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1369-L1511))**:
     - Shift `THR_IrisActuatorRing` forward to `z ∈ [-0.576, -0.554]` (`4 mm` ahead of petal front edge `z = -0.580`).
     - Shorten `THR_HingeBracket_k_A/B` to stub clevis ears spanning `z = -0.562 → -0.580` outboard of the petal knuckle (`s_t = ±0.020 m` with `0.003 m` clearance to the feather edge).
     - Reduce `THR_InnerExhaustLiner` to `outer_radius = 0.060, inner_radius = 0.053, z ∈ [-0.565, -0.618]` and `THR_InnerSealFeather_k` to `r = 0.066 → 0.060 m` so zero petals touch static thruster parts across `0°..26°`.

---

#### `P0-2`: Overhead Portal / Swingarm vs. Rotating U-Yoke Vertical Collision Across `0° → +90°` Crab-Strafe Sweep
- **Files & Lines**:
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1843-L1951) (`RSW_SwanNeckBeam`, `RSW_UpperReinforcePlate`, `RSW_PortalConvergenceArm`, `RSW_AftPortalCrossBridge`, `RSW_SwingarmConduit`)
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2063-L2075) (`RPRT_SlewBearingHousing`)
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2208-L2290) (`RHP_TrunnionInnerHub`, `RHP_LockDetent*Socket`, `RHP_UYokeCrownBridge`, `RHP_UYokeCrownStrap`, `RHP_UYokeLeg`)
- **Root Cause & Measured Failure**:
  - [specs/datums.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/datums.json#L369-L370) mandates **`portal_bridge_min_y = 0.835 m`** (fixed overhead swingarm/portal underside) and **`u_yoke_crown_min_y = 0.805 m`** (rotating U-yoke underside) so the rotating U-yoke sweeps cleanly beneath `y = 0.835 m`.
  - B3 lowered the fixed swingarm & portal underside to **`y = 0.8154–0.8230 m`** (`12–19.6 mm` below `0.835 m`), while raising the rotating U-yoke crown & legs up to **`y = 0.8280–0.8375 m`**.
  - Exact 3D triangle checks on `rear_powertrain.glb` confirm **12 solid collisions at `0°`**, **20 at `28.3°`**, **19 at `45°`**, and **15 at `90°`**:
    - `RHP_UYokeLeg_R` slices **`44.0 mm`** straight through `RSW_SwanNeckBeam_R` at `45°` (`18.9 mm` at `28.3°`).
    - `RHP_UYokeCrownBridge` (`y ∈ [0.806, 0.832]`) & `RHP_UYokeCrownStrap` (`y ∈ [0.8285, 0.8375]`) shear `9–26 mm` through `RPRT_SlewBearingHousing`, `RSW_PortalConvergenceArm_L/R`, `RSW_AftPortalCrossBridge`, `RSW_SwanNeckBeam_R`, `RSW_UpperReinforcePlate_R`, and `RSW_SwingarmConduit_R`.
    - `RHP_LockDetent0Socket` & `Detent90Socket` (`y ∈ [0.808, 0.830]`) cut `12.0 mm` through solid `RPRT_SlewBearingHousing` (`y ∈ [0.818, 0.856]`).
    - Directly visible as overlapping/clipping horizontal plates in [docs/renders/full_assembly_crab_strafe.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_crab_strafe.png) (bottom-left rear wheel).
- **Actionable Fix Instructions**:
  1. **Enforce `y_min >= 0.836 m` on ALL fixed over-tire swingarm & portal meshes** (matching `b2_front_assembly.py`):
     - `RSW_SwanNeckBeam` ([L1846-L1850](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1846-L1850)): raise knee/horizontal underside from `0.818` to **`0.836 m`** (`(-0.688, 0.836)`, `(-0.975, 0.836)`, top `0.874 m`).
     - `RSW_UpperReinforcePlate` ([L1884](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1884)): raise `center_gltf` `y` from `0.842` to **`0.855`** (`sy = 0.024` → `y ∈ [0.843, 0.867]`).
     - `RSW_PortalConvergenceArm` ([L1924-L1925](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1924-L1925)): raise `y_center = 0.854, y_thickness = 0.036` (`y ∈ [0.836, 0.872]`).
     - `RSW_AftPortalCrossBridge` ([L1945-L1946](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1945-L1946)): raise `center_gltf` `y = 0.854, sy = 0.032` (`y ∈ [0.838, 0.870]`).
     - `RSW_SwingarmConduit` ([L1976-L1978](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1976-L1978)): route at `y = 0.856..0.862 m` (strictly `>= 0.845 m` behind `z = -0.680`).
     - `RPRT_SlewBearingHousing` ([L2066-L2067](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2066-L2067)): raise to **`y ∈ [0.836, 0.872]`**; adjust `RPRT_HarmonicServoDrum` to `y ∈ [0.868, 0.890]` and `RPRT_ServoEncoderCap` to `y ∈ [0.889, 0.898]` (`< 0.900 m` envelope!).
  2. **Enforce `y_max <= 0.834 m` on ALL rotating `JNT_REAR_HUB_PIVOT` crown/leg/detent meshes** (except central slew shaft `RHP_TrunnionInnerHub`, `r = 0.066 m < bore 0.068 m`):
     - `RHP_UYokeCrownBridge` ([L2251-L2252](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2251-L2252)): `y_center = 0.818, y_thickness = 0.024` (`y ∈ [0.806, 0.830]`, `+26 mm` above tire, `6 mm` below portal!).
     - `RHP_UYokeCrownStrap` ([L2261-L2262](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2261-L2262)): `sy = 0.004, y = 0.832` (`y ∈ [0.830, 0.834]`, `2 mm` running clearance below `0.836 m` portal!).
     - `RHP_UYokeLeg` ([L2280, L2289](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2280-L2289)): cap top at `y = 0.830` (strictly below `0.836 m` swan-neck beams!).
     - `RHP_LockDetent*Socket` ([L2223-L2224](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2223-L2224)): span `y ∈ [0.808, 0.833]` (`3 mm` below `RPRT_SlewBearingHousing` underside `0.836 m`).

---

#### `P0-3`: Rear Hub Lock `Detent90` Socket Placed `180°` Opposite Lock Pin (`160.0 mm` Miss in `+90°` Crab-Strafe)
- **Files & Lines**: [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2158-L2168) (`RHL_ShearLockPinShaft`) & [L2220-L2232](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2220-L2232) (`RHP_LockDetent90Socket`).
- **Root Cause & Measured Failure**:
  - `JNT_REAR_HUB_LOCK` is positioned at `[0.0, 0.855, -0.995]` (`dx = 0.0, dz = +0.080` from `JNT_REAR_PORTAL`).
  - Line 2220 defines `("Detent90", 0.080, 0.0)`. Under right-handed `+90°` rotation about `+Y` (`x' = z, z' = -x`), `(+0.080, 0.0)` rotates to **`(0.0, -0.080)`** (`z = -1.255` at `-0.10 m` rear spine extension), while the lock pin sits at `(0.0, +0.080)` (`z = -1.095`) — a **`160.00 mm` XZ miss**!
  - Consequently, when `JNT_REAR_HUB_LOCK` re-engages at `0.000 m` in Crab-Strafe (`+90°`), `RHL_ShearLockPinShaft` (`y ∈ [0.818, 0.872]`) drops straight into solid `RHP_UYokeCrownBridge` (`14.0 mm` overlap) and `RHP_UYokeCrownStrap` (`9.0 mm` overlap) with no receiver bore beneath it.
- **Actionable Fix Instructions**:
  1. At [L2220](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2220), change `("Detent90", 0.080, 0.0)` to **`("Detent90", -0.080, 0.0)`** (or include all three `("Detent0", 0.0, 0.080)`, `("Detent90", -0.080, 0.0)`, `("DetentNeg90", +0.080, 0.0)` so both `+90°` and `-90°` detents align with `0.00 mm` error).
  2. Boolean-cut `Ø24 mm` (`r = 0.012 m`) through-bores in `RHP_UYokeCrownBridge` and `RHP_UYokeCrownStrap` at each detent `(px + dx_d, pz + dz_d)` before beveling (since `r = 0.080 m` along `-X` passes directly through the crown bridge span `x ∈ [-0.276, +0.276]`) so `RHL_ShearLockPinShaft` (`r = 0.011 m`, `y ∈ [0.818, 0.872]`, retracting `+0.018 m` to `y_min = 0.836 m`) drops into the socket cleanly with `1.0 mm` radial clearance and zero solid collision.

---

#### `P0-4`: Spinning Rear Wheel (`JNT_REAR_WHEEL_SPIN`) Interpenetrates Stationary Radial Brake Calipers (`JNT_REAR_HUB_PIVOT`) in 3 Locations Per Side
- **Files & Lines**:
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L506-L624) (`create_drilled_wave_rotor`)
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L668-L688) (`create_radial_brake_caliper`)
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2482-L2493) (`RWH_WheelRimBarrel`)
- **Root Cause & Measured Failure**:
  - Although calipers are properly parented to `JNT_REAR_HUB_PIVOT` and rotors to `JNT_REAR_WHEEL_SPIN`, exact triangle intersection checks show **6 collisions (3 per side)** that physically jam the spinning wheel:
    1. **Caliper Top Bridge vs. Rotor OD**: Bridge sits at `r = 0.197 + 0.032 ± 0.007 = [0.222, 0.236] m` (`|x| ∈ [0.183, 0.229]`), slicing **`8.2 mm` radially (`6.0 mm` axial)** into spinning `RWH_BrakeRotor_L/R_Disc` (`r_max = 0.228 + 0.0022 = 0.2302 m`, `|x| ∈ [0.203, 0.209]`).
    2. **Caliper Inner Piston Housing vs. Rotor Carrier Spider**: Inner housing extends down to `r_min = 0.197 - 0.024 = 0.173 m` at `|x| ∈ [0.1835, 0.1995]`, slicing **`8.3 mm` radially (`29.1 mm` AABB overlap)** through spinning `RWH_BrakeRotor_L/R_CarrierSpider` (`r ∈ [0.1583, 0.1813]`, `|x| ∈ [0.1819, 0.2121]`) and touching `FloatingBobbins` (`r_max = 0.1735 m`).
    3. **Caliper Inner Corner vs. Spinning Wheel Rim Barrel**: Top bridge & inner housing reach `|x| = 0.183 m` at tangential corner radius `r = 0.2427 m`, penetrating **`11.0 mm` laterally and `6.7 mm` radially** into `RWH_WheelRimBarrel` (`r_inner = 0.2360 m`, `|x| <= 0.1940 m`).
- **Actionable Fix Instructions**:
  1. Move rotor plane slightly outboard to `x_rotor_plane = 0.209 m` ([L2275](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2275)), with `r_inner = 0.170 m, r_outer = 0.221 m` (`r_wave_max = 0.223 m`, `thickness = 0.006 m` → `|x| ∈ [0.206, 0.212]`), and slope `CarrierSpider` spokes cleanly inboard (`x_hub = x_plane - s * 0.024`, connecting to rim/rotor drum strictly at `r <= 0.168 m`, `r_bobbin = 0.0055 m` at `r = 0.168 m` → `r_max = 0.1735 m`).
  2. Resize `create_radial_brake_caliper` ([L668-L676](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L668-L676)) around `r_rotor_mid = 0.199 m`:
     - Outer piston housing: `c_mid + u_x * (s * 0.0135)`, `(sx=0.015, sr=0.040, st=0.104)` → `|x| ∈ [0.215, 0.230]`, `r ∈ [0.179, 0.219]`.
     - Inner piston housing: `c_mid - u_x * (s * 0.0095)`, `(sx=0.009, sr=0.040, st=0.100)` → `|x| ∈ [0.195, 0.204]` (strictly outboard of `RWH_WheelRimBarrel` `|x| <= 0.194 m` AND `+5.5 mm` clear above `CarrierSpider`/`Bobbins`!).
     - Top monoblock bridge: `c_mid + u_r * 0.0295`, `(sx=0.035, sr=0.009, st=0.092)` centered at `x = s * 0.2125` (`|x| ∈ [0.195, 0.230]`, `r ∈ [0.224, 0.233]` → `+1.0 mm` clear above `0.223 m` wave rotor OD and strictly outboard of `|x| <= 0.194 m` rim barrel!).

---

#### `P0-5`: Branch A (Powertrain) vs. Branch B (Telescoping Rear Bogie) Severe Interpenetration at `-0.09 m` / `-0.10 m` Extension + Duplicate Subframe Clash with Chassis (`B1`)
- **Files & Lines**:
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1251-L1353) (`PT_TurbinePlenumSupportStrut`, `PT_FuelLine`, `PT_InconelExhaustHeader`, `PT_MicroTurbine_PlenumCore`)
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1544-L1686) (`RSUB_SpineDockCollar`, `RSUB_OutriggerUpper/Lower`, `RSUB_SwingarmClevis`, `RSUB_ShockTowerCrown`, `RSUB_ShockUpperClevis`)
- **Root Cause & Measured Failure**:
  - When `JNT_REAR_SPINE_ATTACH` translates rearward `-0.09 m` (Pursuit) and `-0.10 m` (Crab-Strafe) while Branch A (`JNT_POWERTRAIN_ATTACH`) remains fixed on the chassis core, exact 3D triangle checks detect **4 collisions in Pursuit** and **14 collisions in Crab-Strafe** inside `rear_powertrain.glb`:
    - `RSUB_SpineDockCollar` (`z` slides to `[-0.498, -0.410]`) rams through `PT_InconelExhaustHeader_L/R` (**`61.7 mm` overlap**) and `PT_TurbinePlenumSupportStrut_L/R` (**`25.3 mm` overlap**).
    - `RSUB_OutriggerLower_L/R` rams through `PT_InconelExhaustHeader_L/R` (**`45.3 mm`**), `PT_FuelLine_L/R` (**`45.2 mm`**), and `PT_TurbinePlenumSupportStrut_L/R` (**`37.8 mm`**).
    - `RSUB_SwingarmClevis_L/R_EarWeb_*` rams through `PT_InconelExhaustHeader_L/R` (**`36.8 mm`**) and `PT_FuelLine_L/R` (**`32.6 mm`**).
  - **Cross-Assembly Conflict (`B1` ↔ `B3`)**: `chassis.glb` (`JNT_SPINE_REAR_EXTEND`) already models the complete telescoping rear bogie (`SpineRear_ShockTowerCrown`, `SpineRear_ShockUpperClevis_*` at `[0, 0.68, -0.38]`, `SpineRear_SwingarmClevis_L/R_*` at `[±0.17, 0.44, -0.44]`, `SpineRear_HydRodClevis_*`). B3's `RSUB_*` duplicates all of those clevises in the exact same coordinates (causing direct z-fighting & interpenetration with B1 in every mode), AND B3's fixed `PT_MicroTurbine_PlenumCore` / `PT_TurbineArmorShroud` (`z_front = -0.505 m`) intersect B1's `SpineRear_HydRodClevis_*` & `SpineRear_ShockArchStrutRear_*` at `-0.10 m` Crab-Strafe, while `PT_IntakeDuct_L/R` (`|x_min| = 0.106 m`) clips B1's `SpineRear_InnerTiRail_L/R` even in Cruise!
- **Actionable Fix Instructions**:
  1. **Re-route Exhaust Headers, Plenum Support Struts & Fuel Lines ([L1251-L1353](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1251-L1353))**:
     - Keep `PT_InconelExhaustHeader_L/R`, `PT_TurbinePlenumSupportStrut_L/R`, and `PT_FuelLine_L/R` strictly **below `y <= 0.345 m`** all the way rearward to **`z = -0.545 m`** before curving vertically up into the turbine plenum, and trim `PT_MicroTurbine_PlenumCore` / `PT_TurbinePlenumEndCap` front face from `z = -0.498 m` back to **`z = -0.525 m`** (so even at `-0.10 m` Crab-Strafe, both B3's `RSUB_*` and B1's `SpineRear_*` stay `>= 15 mm` clear!).
  2. **Clear B1's Telescoping Spine Tunnel ([L1185-L1227](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1185-L1227))**:
     - Shift `PT_IntakeDuct_L/R` inner wall outboard from `|x| = 0.106..0.126 m` to **`|x| >= 0.145 m`** (`|x| ∈ [0.145, 0.198]`) so it completely clears B1's `SpineRear_InnerTiRail_L/R` (`|x| <= 0.140 m`).
  3. **Resolve Duplicate Rear Subframe Ownership (`B1` vs `B3`, [L1544-L1686](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1544-L1686))**:
     - Because B1's `JNT_SPINE_REAR_EXTEND` owns the telescoping structural rail, shock arch, and pivot clevises (`SpineRear_SwingarmClevis_L/R` and `SpineRear_ShockUpperClevis`), remove B3's duplicated `RSUB_SpineDockCollar`, `RSUB_OutriggerUpper/Lower`, `RSUB_SwingarmClevis_*`, `RSUB_ShockTowerLeg/Gusset/Crown`, and `RSUB_ShockUpperClevis_*`—or replace them with slim coaxial titanium bearing races/dust seals seated cleanly inside B1's clevis ear gaps (`x ∈ [±0.154, ±0.186]` for swingarm pivots and `x ∈ [-0.016, +0.016]` for upper shock eye). *(If B3 standalone render readability is desired without B1, keep only slim compact collar plates strictly `z ∈ [-0.390, -0.330], y >= 0.440 m` verified against `SpineRear_*` and `PT_*` at `-0.10 m`!)*

---

#### `P0-6`: Monoshock Coil Spring, Rubber Bump-Stop & Lower Spring Retainer Interpenetrate Damper Barrel/Seal Gland Under Compression (Pursuit & Full Bump)
- **Files & Lines**:
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1767-L1822) (`RSHK_NitrogenReservoir`, `RSHK_HelicalCoilSpring`)
  - [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2023-L2047) (`RSHK_LowerSpringRetainer`, `RSHK_BumpStopRubber`)
- **Root Cause & Measured Failure**:
  - Axial stackup along the shock axis (`L_rebound = 372.24 mm`, `L_cruise = 360.56 mm`, `L_pursuit = 339.40 mm`, `L_bump = 318.62 mm`):
    - `RSHK_DamperBarrel` (`s ∈ [16.0, 201.0] mm`) and `RSHK_ChromePistonRod` (`tip = L - 258.0 mm ∈ [60.6, 114.2] mm`) are **compliant** (`29.0%` stroke ratio, zero detachment/punch-through).
    - **HOWEVER**, `RSHK_HelicalCoilSpring` is a rigid mesh on `JNT_REAR_SHOCK_UPPER` extending to `s = 252.0 mm`, while `RSHK_LowerSpringRetainer` (`s_rev ∈ [88.0, 106.0] mm`) and `RSHK_BumpStopRubber` (`s_rev ∈ [106.0, 138.0] mm`) ride rigidly on `JNT_REAR_SHOCK_LOWER`:
      - **Cruise (`360.56 mm`)**: Coil spring clips `RSHK_LowerSpringRetainer` (`23.3 mm` AABB overlap).
      - **Pursuit (`339.40 mm`)**: `LowerSpringRetainer` (`s = 233.4 mm`) punches **`18.6 mm`** into the rigid coil spring (`252.0 mm`); `BumpStopRubber` (`s = 201.4 mm`) punches **`9.6 mm`** into `RSHK_SealGland` (`211.0 mm`).
      - **Full Bump (`318.62 mm`)**: `LowerSpringRetainer` (`s = 212.6 mm`) punches **`39.4 mm`** through the rigid coil spring and clips `RSHK_SealGland` (`23.9 mm`); `BumpStopRubber` (`s = 180.6 mm`) penetrates **`30.4 mm`** through `RSHK_SealGland` and **`20.4 mm`** into solid `RSHK_DamperBarrel`!
  - Additionally, in full assembly, `RSHK_NitrogenReservoir` (`x ∈ [+0.037, +0.075]`) intersects B5's `Armor_TailCrestFin_L` and `Armor_TailCrestRidge_L`.
- **Actionable Fix Instructions**:
  1. Move `RSHK_BumpStopRubber` ([L2036-L2047](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2036-L2047)) onto `jnt_rshu` seated directly against the seal gland face (`s ∈ [0.208, 0.230]`, `r = 0.017 m` coaxial with the `0.0105 m` chrome rod), where real motorcycle shock bump-stops sit.
  2. Move `RSHK_LowerSpringRetainer` ([L2024-L2035](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2024-L2035)) closer to the lower eye (`s_rev ∈ [0.026, 0.044]` → at Full Bump `L = 0.3186 m`, `ret_top = 0.2746 m`, leaving **`+44.6 mm`** clearance to the bump stop!).
  3. Set `RSHK_HelicalCoilSpring` ([L1810-L1822](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1810-L1822)) span to `s ∈ [0.068, 0.272]` (or add a hollow cup collar on `LowerSpringRetainer` with `r_in = 0.041 m > r_spring_od = 0.0401 m` spanning `s_rev ∈ [0.026, 0.095]`) so the rigid coil spring NEVER collides with the retainer at Full Bump (`0.2746 m > 0.272 m`) and seats visually cleanly in Cruise/Pursuit!
  4. Tuck `RSHK_NitrogenReservoir` ([L1769](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1769)) inboard/upward (`res_off = Vector((0.036, 0.040, 0.008))`, `radius = 0.016`) to clear B5's `Armor_TailCrestFin_L`.

---

### `P1 (MAJOR)` Issues — Must Fix for Production Quality

---

#### `P1-1`: Detached / Floating Rear Hydraulic Brake Hoses (`RHP_BrakeHose_L/R`) Missing Caliper Banjo Fittings by `14.2 mm`
- **Files & Lines**: [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2375-L2387) (`RHP_BrakeHose_L/R`) vs. [L746-L759](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L746-L759) (`RHP_BrakeCaliper_L/R_BanjoFitting`).
- **Evidence**:
  - `RHP_BrakeCaliper_L_BanjoFitting` sits at `z ∈ [-0.9002, -0.8783], y ∈ [0.5335, 0.5541]` (center `[0.2200, 0.5438, -0.8893]`).
  - `RHP_BrakeHose_L` terminates at `[0.220, 0.545, -0.917]` (mesh ends at `z = -0.9144`), leaving a **`14.2 mm` visible air gap** (`25.8 mm` to banjo center) clearly visible in [docs/renders/rear_powertrain.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/rear_powertrain.png) (bottom-left side ortho).
- **Actionable Fix**:
  - Compute the exact banjo fitting coordinates in `create_radial_brake_caliper` (return or share `p_banjo`), and terminate `RHP_BrakeHose_L/R` directly at `p_banjo` (`[s * 0.220, 0.544, -0.889]` after `P0-4` caliper adjustments).

---

#### `P1-2`: Severe Visual & Stylistic Mismatch Between Rear Wheel/Tire/Caliper Bracket (`B3`) and Front Wheel/Tire/Caliper Truss (`B2`)
- **Files & Lines**: [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L335-L486) (`create_batpod_rear_tire`), [L690-L715](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L690-L715) (`RadialCarrierBracket`), [L2277-L2341](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L2277-L2341) (`RHP_UYokeLeg` & `AxleCarrierBoss`).
- **Visual Audit Evidence** ([full_assembly_cruise.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_cruise.png), [full_assembly_crab_strafe.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_crab_strafe.png), [rear_powertrain.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/rear_powertrain.png) vs. [front_assembly.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/front_assembly.png)):
  - **Tire Tread Silhouette**: B2's front tire uses sleek `8 mm` wide low-profile curved stealth-slick chevron blocks (`r_carcass = 0.382 m` → `R = 0.390 m`) giving a continuous circular Dark Knight Batpod silhouette. B3's rear tire uses `10.8 mm` proud narrow trapezoidal cleats (`r_carcass = 0.3792 m`, `hw_top = 0.24 * pitch`) with deep sawtooth gaps that read like an agricultural tractor or knobby dirt-bike tire—clashing dramatically right next to the front tire in every full-vehicle render.
  - **U-Yoke & Caliper Carrier**: B3's `RHP_BrakeCaliper_L/R_RadialCarrierBracket` is a flat rectangular slab protruding forward from the drop leg, whereas B2's front carrier features sculpted chamfered circular lightening bores through the drop leg, twin triangulated tubular caliper trusses, and a bronze trim ring around the hollow axle bore.
- **Actionable Fix**:
  1. Align `create_batpod_rear_tire` ([L352-L474](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L352-L474)) to B2's tactical Batpod tire profile: raise carcass crown to `0.3820 m`, widen chevron blocks (`hw_base = d_pitch * 0.43`, `hw_top = d_pitch * 0.37`) using curved 3-segment arc blocks flush to `R = 0.3900 m` with crisp directional sipes so front and rear tires read as a matched OEM tactical pair.
  2. Replace the flat `RadialCarrierBracket` plate ([L690-L715](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L690-L715)) with a triangulated tubular CNC caliper stanchion truss + circular lightening bores in `RHP_UYokeLeg` and a `MAT_CALIPER_BRONZE` accent ring on `RHP_AxleCarrierBoss` to unify front/rear visual language.

---

#### `P1-3`: Boxy Forward Powertrain Blocks (`PT_SiC_InverterBlock` & `PT_LowerCoolantSump`)
- **Files & Lines**: [modeling/parts/b3_rear_powertrain.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b3_rear_powertrain.py#L1095-L1148).
- **Visual Audit Evidence** ([rear_powertrain.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/rear_powertrain.png) top-left & bottom-left):
  - While the axial-flux copper stator coils (`PT_CopperStatorPoles`), radial cooling fins (`PT_StatorCoolingFins`), and heat-blued Inconel exhaust headers look crisp and realistic, the forward inverter block (`create_box` `0.24 × 0.145 × 0.115`) and lower coolant sump (`create_box` `0.22 × 0.044 × 0.36`) read as stark, unchamfered rectangular bricks right at the front of the powertrain assembly.
- **Actionable Fix**:
  - Replace `PT_SiC_InverterBlock` with an extruded hexagonal/faceted CNC inverter housing (`create_extruded_profile_yz` or lofted armor shell) featuring a bolted top access cover, high-voltage phase bulkhead collars where `PT_HV_PhaseBus_L/R` exit, and tapered lower sump fins (`PT_LowerCoolantSump`) matching B1's `Chassis_PowertrainCradleRail` spacing (`|x| = 0.096..0.120 m`).

---

### `P2 (MINOR)` Polish Recommendations

1. **`P2-1` — Draw-Call / Object Batching (`236` discrete mesh nodes, `99,792` tris)**:
   - Triangle budget (`99,792` tris, `1.70 MB` GLB) is healthy (below B2's `130,626` tris), with `0` invalid normals and only `1` degenerate triangle. However, `236` separate mesh objects create unnecessary Three.js draw calls. Batching static same-material arrays per joint (`THR_StatorGuideVane_0..7`, `THR_HingeBracket_*`, `THR_InnerSealFeather_*`, `THR_ActuatorRod_*`, `RHP_StatorTorqueWeb_*`, `PT_EndBellGuardStrut_*`) can cut mesh count from `236` to `< 100` with zero visual change.
2. **`P2-2` — Manifest Missing AABBs for 10 Blender `CURVE` Objects**:
   - `PT_FuelLine_L/R`, `PT_HV_PhaseBus_L/R`, `RHP_BrakeHose_L/R`, `RHP_RimDrivePowerBusbar_L/R`, and `RSW_SwingarmConduit_L/R` have `"aabb_gltf": null` in `rear_powertrain.manifest.json` because `export_utils.world_aabb_gltf` skips `CURVE` objects even though `export_scene.gltf` tessellates them into `.glb` meshes. Converting hoses to meshes (or using `create_curved_pipe_mesh`) gives full manifest AABB visibility.
3. **`P2-3` — Thruster Actuator Rod Attachment (`THR_ActuatorRod_0..5`)**:
   - Currently `THR_ActuatorRod_0..5` float statically on `JNT_THRUSTER_ROOT` and clip the petal spine ribs. When remediating `P0-1`, anchor each pushrod cleanly between `THR_IrisActuatorRing` (`z = -0.562`) and the petal hinge bellcrank clevis (`z = -0.580`) with zero interpenetration.

---

## Re-Verification Checklist for Builder B3 (Gate to `PASS`)

After remediation, re-run `b3_rear_powertrain.py`, `validate_assembly.py`, and `npm test`, and confirm all 6 gates:
1. **Thruster Petals**: Hinged at `z = -0.580` (synced with `specs/transformation.json` & `specs/datums.json`), closed exit `z = -0.640 m >= -0.645 m`, `+24°` opens rear nozzle tips **radially outward** (`r` increases, `+142.7 mm` clear of Pursuit tire), `0` petal↔core intersections across `0°..26°`.
2. **Portal / U-Yoke Separation Plane**: All fixed over-tire swingarm/portal meshes `y_min >= 0.836 m`; all rotating U-yoke crown/leg/detent meshes `y_max <= 0.834 m`; `0` collisions across `0°, 28.3°, 45°, 90°` Crab-Strafe.
3. **Lock Pin & Detent Alignment**: `RHP_LockDetent90Socket` at `(-0.080, 0.0)` aligns with `RHL_ShearLockPinShaft` within `<= 0.1 mm` at `+90°` with drilled crown bores (`0` solid collisions).
4. **Brake Rotor / Caliper / Rim Separation**: `0` triangle intersections between `JNT_REAR_WHEEL_SPIN` and `JNT_REAR_HUB_PIVOT` (`>= 1.5 mm` radial & axial clearance to wave rotor OD, carrier spider, floating bobbins, and wheel rim barrel).
5. **Branch A ↔ Branch B & Chassis Clearance**: `0` collisions between `JNT_POWERTRAIN_ATTACH` and `JNT_REAR_SPINE_ATTACH` (and `B1` `SpineRear_*`) at `0.0 m`, `-0.09 m`, and `-0.10 m` rear spine extension.
6. **Monoshock Compression Stackup & Visual Polish**: `0` collisions between `RSHK_HelicalCoilSpring`, `RSHK_BumpStopRubber`, `RSHK_LowerSpringRetainer`, and `RSHK_SealGland`/`DamperBarrel` across Rebound → Cruise → Pursuit → Full Bump; brake hoses anchored flush into caliper banjos (`0 mm` gap); rear tire tread & caliper carrier visually matched to `B2` front assembly.
