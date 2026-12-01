# Agent R4 — Independent Mechanical & 3D Technical Audit: Rider Ergonomics (`B4`)

- **Audited Subsystem**: Rider Ergonomics, Four-Bar Articulated Saddle, Forearm Gauntlets & Controls (`ergonomics`)
- **Builder Audited**: Agent B4 ([`modeling/parts/b4_ergonomics.py`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py))
- **Reviewer**: Agent R4 (Independent Rider Ergonomics, Four-Bar Saddle & Controls Reviewer)
- **Artifacts Inspected**:
  - Canonical Specs: [`specs/datums.json`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/datums.json), [`specs/transformation.json`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/transformation.json)
  - Source Script: [`modeling/parts/b4_ergonomics.py`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py)
  - Exported Asset & Manifest: [`public/models/ergonomics.glb`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/ergonomics.glb), [`public/models/ergonomics.manifest.json`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/ergonomics.manifest.json)
  - Cross-Assembly Context: `chassis.glb`, `armor_aero.glb`, `weapons.glb`, `rear_powertrain.glb`, [`public/models/assembly_validation.json`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/assembly_validation.json), [`src/components/BatbikeRig.tsx`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx)
  - Visual Renders Inspected: [`docs/renders/ergonomics.png`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/ergonomics.png), [`docs/renders/full_assembly_cruise.png`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_cruise.png), [`docs/renders/full_assembly_pursuit.png`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_pursuit.png), [`docs/renders/full_assembly_combat.png`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_combat.png)
- **Verification Method**: Independent GLB binary node/mesh parsing, closed-form four-bar & hydraulic kinematic simulation across all 4 modes + mid-transitions (`α ∈ {0.0, 0.25, 0.50, 0.75, 1.0}`) + steering lock (`±28° / ±18° / ±15°`), exact Möller–Trumbore triangle-triangle mesh intersection tests, and visual review of Cycles renders.

---

## Executive Summary & Verdict

Agent B4 delivered **outstanding visual hard-surface craftsmanship** and **zero-error datum/joint placement (`0.0000 mm` max error across all 10 `JNT_*` pivots and 8 `DATUM_*` empties)**, with a genuinely sculpted Batpod saddle, sternum cradle, forearm gauntlets, telemetry HUD strip, and clean Bevel + WeightedNormal shading (zero degenerate normals, 15 coherent PBR materials).

However, **exact 3D triangle-triangle intersection testing and full-range kinematic simulation** uncovered **5 `P0 (BLOCKER)` mechanical defects** and **3 `P1 (MAJOR)` defects** inside `b4_ergonomics.py` (plus **1 critical cross-assembly `P0` advisory** against B5's Combat bay doors) that violate the 7-point Mechanical Compliance Checklist:

1. **Saddle hydraulic rod (`Ergo_SaddleHyd_ChromeRod`) detaches 162.95 mm sideways out of its stationary barrel in Pursuit mode** (missing 2-point tracking) and stabs straight through B1's chassis deck & rear spine hydraulic.
2. **Pursuit `+22°` four-bar saddle motion causes 58 exact mesh-pair collisions (22–45 mm deep) into B1's chassis top spine** plus **6 internal self-collisions** into B4's own `Ergo_PivotPin_FrontA` and `Ergo_SubframePlate_L/R` (visible in `full_assembly_pursuit.png`). Static `Ergo_SubframeCross_FrontTie` also impales the telescoping `SpineFront_InnerTiRail`.
3. **Handlebar moving hardware (`Ergo_ControlHydLine`, `Ergo_GauntletSpineFront`, `Ergo_HBClipOnYoke`, `Ergo_MasterCylinder`) interpenetrates the stationary steering column housing/upper race even in static Cruise (`0°`)** and clips closed `BayDoor_OuterShell_L/R`.
4. **Footpeg linear slide carriage, wipers, rear brake master cylinder & pushrod interpenetrate the fixed track backplate across the entire `0–80 mm` stroke** and smash straight into `Ergo_FootpegTrackEndBlock_Rear_R` at Pursuit `+80 mm` slide.
5. **Left shift linkage (`Ergo_ShiftLinkRod_L` / `Ergo_ShiftHeim_Fwd_L`) is physically detached/floating** (`8.07 mm` air gap to `Ergo_ToeLeverArm_L` at the rear; forward Heim joint terminates `54.8 mm` out in empty space — clearly visible in `docs/renders/ergonomics.png`).

### **VERDICT: `FAIL (Remediation Required)`**

---

## 7-Point Mechanical Compliance Checklist Scorecard

| # | Compliance Gate (`PLAN.md`) | Status | Summary of Audit Result |
| :-: | :--- | :-: | :--- |
| **1** | **Physical Anchoring** | **FAIL (`P0`/`P1`)** | Floating left shift rod/Heim (`54.8 mm` in air; `8.07 mm` gap to lever); handlebar chassis flange (`Ergo_HBMountFlange_L/R`) floats above `Chassis_SideSparPlate_L/R` (`y_max = 0.695 m`) with all 3 bolts in air; unbracketed `Ergo_RearBrakeMasterCyl_R` & unanchored moving `Ergo_RearBrakeHose_R`. |
| **2** | **Valid Joint Kinematics** | **FAIL (`P0`)** | All 10 canonical `JNT_*` pivots, axes, limits, parents, and four-bar link lengths (`L1=L3=0.130 m`, `L2=0.44839 m`) are exact (`0.0000 mm` error, `0.0068 mm` loop closure). **FAIL** on `Ergo_SaddleHyd`: rod parented rigidly to rotating `JNT_SADDLE_LINK_REAR` while barrel is frozen on `JNT_ERGO_ATTACH`. |
| **3** | **Hydraulic & Damper Integrity** | **FAIL (`P0`)** | `Ergo_SaddleHyd_ChromeRod` shears `55.35°` / `162.95 mm` laterally out of stationary barrel in Pursuit and impales chassis. Even if 2-pt tracked, retracted inner tip leaves only `2.12 mm` before rear-cap punch-through (`14.12 mm` vs `12.0 mm` cap), and barrel sits buried inside `Chassis_MidRearSpineDeck`. |
| **4** | **Datum Accuracy (`≤ 1.0 mm`)** | **PASS** | Max joint position error across all 10 `JNT_*` nodes = **`0.0000 mm`** (both manifest and binary GLB verified). Four-bar lengths match spec within `≤ 0.0042 mm`. |
| **5** | **Zero Interpenetration (All Modes & Extremes)** | **FAIL (`P0`)** | Exact triangle-triangle collisions proven in Pursuit saddle (58 chassis pairs + 6 internal), static subframe vs telescoping spine rail, handlebar vs own steering column (12 pairs) & closed bay door, footpeg carriage/brake cyl vs backplate & rear end-block (13 pairs), plus cross-assembly Combat open bay doors vs handlebar grips. |
| **6** | **Ground Contact Consistency** | **PASS** | N/A for tires; lowest ergonomics geometry (`y_min = 0.2638 m` Cruise, `0.2088 m` Pursuit static, `0.1538 m` full bump) stays strictly above `y = 0.000 m` and inside `ergonomics.min.y = 0.240 m` spec. |
| **7** | **Visual, Shading & Industrial Detail** | **PASS (with `P2`)** | Sculpted saddle/chest pad, forearm shields, telemetry strip, and CNC details look strong in `docs/renders/ergonomics.png`. Zero missing/NaN normals, 15 PBR materials, `80,860` tris. `P2` note: `342` separate meshes is high for WebGL draw calls; floating shift rod and sunken Pursuit chest pad are visibly apparent in renders. |

---

## Quantitative Verification Tables

### 1. Canonical Joint & Datum Accuracy (Manifest + Binary GLB)

| Joint Name | Parent in GLB | Spec `world_pos_gltf` (m) | Actual GLB Pos (m) | Error (mm) | Hierarchy & Meta |
| :--- | :--- | :--- | :--- | ---: | :---: |
| `JNT_ERGO_ATTACH` | `null` (binds to `JNT_CHASSIS_ROOT`) | `[0.000, 0.460, 0.000]` | `[0.00000, 0.46000, 0.00000]` | `0.0000` | PASS |
| `JNT_SADDLE_LINK_FRONT` | `JNT_ERGO_ATTACH` | `[0.000, 0.670, 0.060]` | `[0.00000, 0.67000, 0.06000]` | `0.0000` | PASS |
| `JNT_SADDLE_CRADLE` | `JNT_SADDLE_LINK_FRONT` | `[0.000, 0.79803, 0.08257]` | `[0.00000, 0.79803, 0.08257]` | `0.0000` | PASS |
| `JNT_SADDLE_LINK_REAR` | `JNT_ERGO_ATTACH` | `[0.000, 0.640, -0.260]` | `[0.00000, 0.64000, -0.26000]` | `0.0000` | PASS |
| `JNT_HANDLEBAR_STEER_L` | `JNT_ERGO_ATTACH` | `[+0.230, 0.800, 0.300]` | `[+0.23000, 0.80000, 0.30000]` | `0.0000` | PASS |
| `JNT_HANDLEBAR_TUCK_L` | `JNT_HANDLEBAR_STEER_L` | `[+0.230, 0.800, 0.300]` | `[+0.23000, 0.80000, 0.30000]` | `0.0000` | PASS |
| `JNT_HANDLEBAR_STEER_R` | `JNT_ERGO_ATTACH` | `[-0.230, 0.800, 0.300]` | `[-0.23000, 0.80000, 0.30000]` | `0.0000` | PASS |
| `JNT_HANDLEBAR_TUCK_R` | `JNT_HANDLEBAR_STEER_R` | `[-0.230, 0.800, 0.300]` | `[-0.23000, 0.80000, 0.30000]` | `0.0000` | PASS |
| `JNT_FOOTPEG_SLIDE_L` | `JNT_ERGO_ATTACH` | `[+0.280, 0.310, -0.220]` | `[+0.28000, 0.31000, -0.22000]` | `0.0000` | PASS |
| `JNT_FOOTPEG_SLIDE_R` | `JNT_ERGO_ATTACH` | `[-0.280, 0.310, -0.220]` | `[-0.28000, 0.31000, -0.22000]` | `0.0000` | PASS |

### 2. Four-Bar Linkage Pin Geometry & Closure

| Parameter | Spec Value | Actual Placed Value | Delta | Result |
| :--- | ---: | ---: | ---: | :---: |
| Ground Front `A` (`DATUM_SADDLE_PIVOT_FRONT`) | `[0, 0.67000, 0.06000]` | `[0, 0.67000, 0.06000]` | `0.000 mm` | PASS |
| Ground Rear `D` (`DATUM_SADDLE_PIVOT_REAR`) | `[0, 0.64000, -0.26000]` | `[0, 0.64000, -0.26000]` | `0.000 mm` | PASS |
| Coupler Front `B0` (`DATUM_SADDLE_CRADLE_FRONT`) | `[0, 0.79803, 0.08257]` | `[0, 0.79803, 0.08257]` | `0.000 mm` | PASS |
| Coupler Rear `C0` (`DATUM_SADDLE_CRADLE_REAR`) | `[0, 0.72356, -0.35959]` | `[0, 0.72356, -0.35959]` | `0.000 mm` | PASS |
| Front Rocker `L1 = |B0 - A|` | `0.130000 m` | `0.130004 m` | `+0.0042 mm` | PASS |
| Coupler Span `L2 = |B0 - C0|` | `0.448390 m` | `0.448387 m` | `-0.0026 mm` | PASS |
| Rear Rocker `L3 = |C0 - D|` | `0.130000 m` | `0.130002 m` | `+0.0017 mm` | PASS |
| Pursuit Pin Closure Error (`|C1_rocker - C1_coupler|`) | `≤ 1.000 mm` | `0.0068 mm` | — | PASS |

### 3. Cruise Static Envelope Compliance (`specs/datums.json`)

| Envelope Check | Spec Bound (m) | Actual GLB (m) | Margin (mm) | Result |
| :--- | :--- | :--- | ---: | :---: |
| Overall Ergonomics AABB | `min [-0.46, 0.24, -0.44]`<br>`max [+0.46, 0.94, +0.56]` | `min [-0.45288, 0.26377, -0.42800]`<br>`max [+0.45288, 0.87236, +0.37916]` | `≥ +7.1 mm` all sides | PASS |
| Chest Pad + Telemetry Leading Edge | `z ≤ 0.340`, `y ≤ 0.850`, `|x| ≤ 0.140` | `z = 0.33027`, `y = 0.84554`, `|x| = 0.13782` | `+9.7 / +4.5 / +2.2 mm` | PASS |
| Saddle Rear Half-Width | `|x| ≤ 0.160` | `|x| = 0.15745` | `+2.55 mm` | PASS |
| Handlebar + Gauntlets (Cruise `0°`) | `z ≤ 0.440`, `|x| ≤ 0.460` | `z = 0.37736`, `|x| = 0.45288` | `+62.6 / +7.1 mm` | PASS |

*(Note: Cruise static AABBs pass, which is why B4's internal `_verify_constraints()` printed PASS — it did **not** test Pursuit transformed coordinates, internal triangle intersections, or cross-assembly mating!)*

---

## Detailed Findings & Line-Level Fix Instructions

### `P0 (BLOCKER)` Issues

#### **P0-1: Saddle Hydraulic Actuator (`Ergo_SaddleHyd`) Detaches `162.95 mm` Out of Its Barrel & Impales Chassis in Pursuit**
- **Location**: [`modeling/parts/b4_ergonomics.py#L1055-L1105`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L1055-L1105), [`#L550-L567`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L550-L567), [`#L2808`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L2808)
- **Root Cause**:
  1. `create_hydraulic_actuator_static(...)` parents `Ergo_SaddleHyd_Barrel` directly to static `JNT_ERGO_ATTACH` and `Ergo_SaddleHyd_ChromeRod` directly to rotating `JNT_SADDLE_LINK_REAR` **without** two-point tracking pivots (`BatbikeRig.tsx` only tracks the 6 front/rear shock `two_point_track` joints).
  2. When `JNT_SADDLE_LINK_REAR` rotates `+55.3456°` around `D = [0, 0.64, -0.26]` in Pursuit, the chrome rod swings rigidly by `55.35°` — tearing **`162.95 mm` laterally out of the stationary barrel** and plunging down to `y = 0.4702 m, z = -0.258..-0.171 m`, where exact triangle tests confirm it **impales `Chassis_RearSpineHyd_Barrel` (168 edge-tri hits), `Chassis_MidRearSpineDeck` (160 hits), and `Chassis_SaddleRearBasePlate` (76 hits)**.
  3. Even in static Cruise, `pos_hyd_base = [0.0, 0.595, -0.020]` places `Ergo_SaddleHyd_Barrel` (`y = 0.583..0.658 m`), `Ergo_SaddleHydBaseClevis`, `Ergo_SubframeCross_HydMountTie`, and `Ergo_SaddleHydHose_Supply/Return` (`y = 0.541..0.640 m`) submerged inside B1's `Chassis_MidRearSpineDeck` (`y_top = 0.600..0.635 m`).
  4. Even *with* proper 2-point tracking, `span_0 = 302.51 mm` → `span_1 = 258.40 mm` (`stroke = 44.11 mm`, `barrel_len = 166.38 mm`, ratio `26.5%`), so `hardware.py`'s hardcoded `p_rod_inside = 0.35 * barrel_len = 58.23 mm` retracts to `14.12 mm` from `p0` vs the rear cap at `12.0 mm` — only **`2.12 mm`** before rear-cap punch-through!
- **Required Fix**:
  1. Raise `pos_hyd_base` cleanly above `Chassis_MidRearSpineDeck` (`y_top = 0.635 m` at `z = +0.08`, `0.618 m` at `z = -0.09`), e.g. **`pos_hyd_base = Vector((0.0, 0.642, -0.055))`**, and route `Ergo_SaddleHydHose_Supply/Return` cleanly along the outside/top of the subframe above `y >= 0.625 m` into a bulkhead manifold fitting on the chassis deck.
  2. Replace the static `create_hydraulic_actuator_static` call with a local hydraulic builder using `rod_inside_frac = 0.48` (giving `≥ 20 mm` rear-cap clearance at full Pursuit retraction while keeping `≥ 60 mm` bore engagement in Cruise).
  3. Add two explicit two-point tracking Empty pivots — `JNT_SADDLE_HYD_BASE` (child of `JNT_ERGO_ATTACH` at `pos_hyd_base`, owning barrel + gland + banjos + base eye) and `JNT_SADDLE_HYD_ROD` (child of `JNT_SADDLE_LINK_REAR` at `pos_hyd_lug`, owning chrome rod + rod eye) — and coordinate with B7 (`BatbikeRig.tsx` `TWO_POINT_SHOCK_PAIRS` / `specs/transformation.json`) so barrel & rod continuously aim at each other across `α ∈ [0, 1]`. *(If `specs/transformation.json` stays locked to 62 joints, coordinate with R8/B7 to track named pivots `PIVOT_SADDLE_HYD_BASE` / `PIVOT_SADDLE_HYD_ROD` or use a coaxial rotary harmonic actuator drum directly on `JNT_SADDLE_LINK_FRONT` / `JNT_SADDLE_LINK_REAR` instead of an untracked 2-point piston.)*

---

#### **P0-2: Pursuit `+22°` Four-Bar Saddle Collides Into B1 Chassis Spine (58 Mesh Pairs) & Own Subframe (6 Pairs); Static Subframe Crossbar Impales Telescoping Front Spine Rail**
- **Location**: [`modeling/parts/b4_ergonomics.py#L397-L456`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L397-L456), [`#L529-L548`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L529-L548), [`#L1169-L1281`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L1169-L1281), [`#L1439-L1686`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L1439-L1686)
- **Root Cause**:
  1. Under the locked four-bar kinematics, `B` translates `-125.2 mm` downward and `+107.4 mm` forward (`B0 = [0, 0.79803, 0.08257]` → `B1 = [0, 0.67284, 0.18997]`) while pitching `+22.0°` forward. Consequently, any chest-pad point `dz` ahead of `B0` drops by `Δy ≈ -0.125 - dz · sin(22°)`. Because B4 built the chest cradle (`y_bot = 0.782..0.806`, `z = 0.025..0.296`) and telemetry housing (`y = 0.818, z = 0.308..0.330`) extending to `z = +0.330 m`, in Pursuit (`α = 1.0`) they plunge to **`y_min = 0.5933 m, z_max = 0.4303 m`**, crushing **`22–45 mm` deep into B1's fixed top spine** (`Chassis_SpineFrontTopChord` `y_max = 0.639`, `Chassis_FrontGuideCollar_Top` `0.640`, `Chassis_FrontBulkheadBridge_L/R` `0.645`, and `SpineFront_InnerTiRail` `0.611`) — **58 colliding mesh pairs** (visibly sunken into the spine in `docs/renders/full_assembly_pursuit.png`).
  2. **Internal Pursuit Self-Collision (6 mesh pairs)**: `Ergo_SaddleTrussRail_L/R` (bottom chord `(-0.040, 0.752)`) drops to `y = 0.676 m` at `z = 0.059 m`, cutting straight through `Ergo_PivotPin_FrontA` (`y_max = 0.679 m`, **46 hits/side**). Simultaneously, `Ergo_SaddleCarbonPan` cuts into `Ergo_SubframePlate_L/R` and `Ergo_PivotHousing_FrontA_L/R` (`y_max = 0.690 m`, **44 + 36 + 32 + 4 hits**).
  3. **Static Subframe vs Moving Spine Rail**: `Ergo_SubframeCross_FrontTie` (`y = 0.590 ± 0.011, z = 0.082`, spanning `x = ±0.072`) directly impales B1's moving telescoping `SpineFront_InnerTiRail` (`x = ±0.048, y = 0.509..0.611, z = 0.020..0.462`), and `Ergo_SubframePlate_L/R` + `Ergo_SubframeFoot_Front_L/R` (`y = 0.562..0.574`) intersect `Chassis_MidRearSpineDeck` and `Chassis_FrontSpineHyd_L/R_Barrel` (`|x| = 0.0685..0.1015, y = 0.5435..0.5765`).
- **Required Fix**:
  1. **Reshape & shorten the forward chest cradle cantilever (`lines 1177–1179, 1439–1686`)** so its Pursuit swept bottom stays strictly **`y_pursuit ≥ 0.648 m`** everywhere above `z ≤ 0.377 m`:
     - Slope the chest shell upward cleanly toward the sternum (`y_bot = 0.808 @ z = 0.095` → `y_bot = 0.828 @ z = 0.215`, `y_top ≤ 0.850 m`), terminate `Ergo_ChestCradleCarbonShell` by `z ≤ 0.220 m` (with sculpted chest pad `z ≤ 0.215 m`) and mount the compact tilted telemetry strip at `z = 0.210..0.240 m, y = 0.834..0.850 m` (at `z_cruise = 0.235, y_bot = 0.830`, exact Pursuit position is `y_pursuit = 0.6454 m, z_pursuit = 0.343 m` — clearing `Chassis_SpineFrontTopChord` `0.639` and `Chassis_FrontGuideCollar_Top` `0.640` cleanly, and clearing `Chassis_FrontBulkheadBridge_L/R` at `|x| ≥ 0.0675` by keeping telemetry/shell bottom `y_pursuit ≥ 0.648 m` or `|x| ≤ 0.065 m` ahead of `z_pursuit = 0.333 m`!).
     - Trim `truss_profile_zy` forward cantilever (`lines 1177–1178`) back from `z = 0.292` to `z = 0.210, y_bot = 0.822` and raise the waist belly chord (`line 1174`) from `(-0.040, 0.752)` to `(-0.040, 0.768)` (`y_pursuit = 0.691 m` → **`+12 mm` above `Ergo_PivotPin_FrontA`**).
  2. **Clear Pivot A housing & saddle pan (`lines 401–402, 476, 1264–1266`)**: Reduce `Ergo_PivotHousing_FrontA_L/R` `outer_radius` from `0.020` to `0.0155` (`y_max = 0.6855`) and `side_profile_zy` top ear at `A` from `pos_A.y + 0.020` to `pos_A.y + 0.0155`, and raise `pan_stations` belly (`y_bot`) at `z = -0.085..+0.055` by `+10 mm` (`0.756..0.794`) so `Ergo_SaddleCarbonPan` stays strictly above `y = 0.689 m` in Pursuit.
  3. **Raise fixed subframe above `Chassis_MidRearSpineDeck` & clear `SpineFront_InnerTiRail` (`lines 397–467, 529–548`)**:
     - Trim the lower edge of `Ergo_SubframePlate_L/R` to ride flush on top of B1's sloped spine deck (`y_bot = 0.600` at `z = -0.29`, rising to `y_bot = 0.635` at `z = +0.09`), removing `Ergo_SubframeFoot_Front_L/R` out of `Chassis_FrontSpineHyd_L/R_Barrel` (reposition mounting flanges cleanly onto the top spine deck at `y = 0.635` front / `0.600` rear).
     - Remove or raise `Ergo_SubframeCross_FrontTie` (`line 531`, currently `y = 0.590, z = 0.082`) to `y = 0.642, z = 0.035` (or bolt directly to B1's existing `Chassis_SaddleFrontBasePlate` at `y = 0.646, z = 0.060`), and raise `MidTie`/`RearTie` above `y = 0.618 / 0.602` so ZERO fixed ergo geometry pierces `SpineFront_InnerTiRail` or `Chassis_MidRearSpineDeck`.

---

#### **P0-3: Handlebar Moving Hardware (`JNT_HANDLEBAR_TUCK_L/R`) Interpenetrates Stationary Steering Column Housing & Closed Bay Door**
- **Location**: [`modeling/parts/b4_ergonomics.py#L583-L618`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L583-L618), [`#L1859-L1872`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L1859-L1872), [`#L2076-L2091`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L2076-L2091), [`#L2182-L2196`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L2182-L2196), [`#L2318-L2332`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L2318-L2332)
- **Root Cause**: Exact triangle-triangle testing reveals **12 colliding mesh pairs** inside the handlebar assembly **even in static Cruise (`0°` steer, `0°` tuck)** and across all steering/tuck angles:
  - `Ergo_ControlHydLine_L/R` (parented to `JNT_HANDLEBAR_TUCK_L/R`, lines 2319–2332) dives straight into `Ergo_HBColumnHousing_L/R` (**250 edge-tri hits**, `r = 11.3 mm < R_out = 26.0 mm`) and `Ergo_HBColumn_UpperRace_L/R` (**76 hits**), AND pokes downward/forward into closed `BayDoor_OuterShell_L/R` (**28 hits** in Cruise `0°`, **84 hits** in Pursuit `+18°` steer)!
  - `Ergo_GauntletSpineFront_L/R` (line 2076, starting at `p_base + (s*0.012, -0.018, -0.005)`, `r = 16.4 mm`, `t = -0.0252`) slices directly through stationary `Ergo_HBColumn_UpperRace_L/R` (`t = -0.024..-0.012, R_out = 29.5 mm`, **78 hits**) and `Ergo_HBColumnHousing_L/R` (**58 hits**).
  - `Ergo_HBClipOnYoke_L/R` (`t_min = -0.0172`, **36 hits**) and `Ergo_MasterCylinder_L/R` (`t_min = -0.0216, r_min = 23.6 mm`, **20 hits**) clip directly into `Ergo_HBColumn_UpperRace_L/R`.
- **Required Fix**:
  1. Lower `Ergo_HBColumn_UpperRace_L/R` (`line 602`) from `(-0.024, -0.012)` to **`(-0.038, -0.026)`** and `Ergo_HBColumnHousing_L/R` `p_top` (`line 584`) from `-0.016` to **`-0.028`**, opening `26 mm` axial clearance under the `p_base` tuck clevis!
  2. Start `Ergo_GauntletSpineFront_L/R` (`line 2076`) cleanly outboard on the riser/clip-on bar at `p_bar_root + u_bar * 0.032 - bar_up * 0.012` (`r > 0.050 m` from the steering column axis) instead of `p_base + (s*0.012, -0.018, -0.005)`.
  3. Re-route `Ergo_ControlHydLine_L/R` (`lines 2321–2326`) cleanly rearward/outboard of the column at `r ≥ 0.038 m` and strictly above `y ≥ 0.760 m` (or inboard of `|x| ≤ 0.240 m, z ≤ 0.290 m`) so it has `≥ 6 mm` clearance to both `Ergo_HBColumnHousing_L/R` and closed `BayDoor_OuterShell_L/R` across full `±28°` steer and `+12°` tuck.
  4. Verify `Ergo_MasterCylinder_L/R` (`line 2182`) stays `≥ 4 mm` clear of `UpperRace` across `0..+14°` tuck (moving `UpperRace` down to `-0.026` resolves this automatically).

---

#### **P0-4: Footpeg Linear Slide Carriage & Rear Master Cylinder Interpenetrate Track Backplate (`0–80 mm`) and Smash Into Rear End-Block (`+80 mm` Pursuit)**
- **Location**: [`modeling/parts/b4_ergonomics.py#L734-L765`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L734-L765), [`#L780-L800`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L780-L800), [`#L2443-L2473`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L2443-L2473), [`#L2696-L2724`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L2696-L2724)
- **Root Cause**:
  1. `Ergo_FootpegTrackBackplate_L/R` occupies `|x| ∈ [0.2560, 0.2700]` (`x_center = ±0.263, size_x = 0.014`). Moving `Ergo_FootpegCarriage_L/R` occupies `|x| ∈ [0.2650, 0.2990]` (`x_center = ±0.282, size_x = 0.034`), causing a **`5.0 mm` continuous solid interpenetration** along the entire `0–80 mm` linear travel (**62 edge-tri hits/side**)! All 8 `Ergo_CarriageWiper_*` rings (`|x|_min = 0.2694`) also clip into the backplate (`0.2700`, **36 hits × 8**).
  2. `Ergo_RearBrakeMasterCyl_R` (`x ∈ [-0.2898, -0.2662]`) clips `4.0 mm` into `Ergo_FootpegTrackBackplate_R` (`[-0.2700, -0.2560]`, **48 hits**) at all slide positions.
  3. At Pursuit `slide = +0.080 m`, `Ergo_RearBrakeMasterCyl_R` translates to `s_slide ∈ [0.1022, 0.1514], n_up ∈ [0.0222, 0.0879]` and `Ergo_RearBrakePushrod_R` translates to `s_slide ∈ [0.0898, 0.1176], n_up ∈ [-0.0007, 0.0355]` — **both smash directly through stationary `Ergo_FootpegTrackEndBlock_Rear_R`** (`s_slide ∈ [0.1090, 0.1270], n_up ∈ [-0.0330, +0.0330], x ∈ [-0.292, -0.260]`, **74 hits** and **84 hits**)!
- **Required Fix**:
  1. Shift `Ergo_FootpegTrackBackplate_L/R` inboard (`line 739`) to `x_center = s * 0.254` (`|x| ∈ [0.247, 0.261]`) and adjust `Ergo_FootpegChassisStandoff_*` outer endpoint (`line 839`) to `s * 0.249`.
  2. Keep the twin shafts at `|x| = 0.278` and narrow `Ergo_FootpegCarriage_L/R` (`line 2446`) to `size_x = 0.028` centered at `s * 0.281` (`|x| ∈ [0.267, 0.295]` → **`+6.0 mm` clean running gap** to the backplate; wipers `|x| ∈ [0.2694, 0.2866]` → **`+8.4 mm` clean gap**). Also check `EndBlock` (`line 756`): `x_center = s * 0.276, size_x = 0.030` (`|x| ∈ [0.261, 0.291]`), extending `s_rear` from `+0.118` to `+0.124` for a `12 mm` end-stop buffer at `slide = +0.080 m`.
  3. Relocate `Ergo_RearBrakeMasterCyl_R` (`lines 2697–2710`) cleanly above/outboard of the rear end-block sweep — e.g. `p_rmc_bot = Vector((-0.296, p_fp.y + 0.044, p_fp.z - 0.002))` to `p_rmc_top = Vector((-0.296, p_fp.y + 0.102, p_fp.z - 0.012))` (strictly `n_up ≥ +0.040 m` and `x ∈ [-0.308, -0.284]`), add a machined clevis mounting tab tying the master cylinder body solidly to `Ergo_HeelGuardCarbon_R` / `Ergo_FootpegCarriage_R`, and route `Ergo_RearBrakePushrod_R` strictly outboard of `x = -0.294` (`|x| > EndBlock 0.291`) from a rear bell-tab on `Ergo_ToeLeverArm_R` directly up into `p_rmc_bot`.

---

#### **P0-5: Floating / Detached Left Shift Linkage (`Ergo_ShiftLinkRod_L`, `Ergo_ShiftHeim_Rear_L`, `Ergo_ShiftHeim_Fwd_L`)**
- **Location**: [`modeling/parts/b4_ergonomics.py#L2636-L2678`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L2636-L2678)
- **Visual & Quantitative Evidence**:
  - Clearly visible in [`docs/renders/ergonomics.png`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/ergonomics.png) (top-right and bottom-left tiles): a chrome rod with a gold/bronze Heim ball-joint pokes forward-upward into empty space with nothing attached to its front tip!
  - Exact coordinates confirm:
    - `Ergo_ShiftHeim_Rear_L` (`[+0.308, 0.338, -0.206]`) has an **`8.07 mm` air gap** to `Ergo_ToeLeverArm_L` (`y_max = 0.326 m`) and instead clips into the stationary carbon heel guard (`Ergo_HeelGuardCarbon_L` & `Ergo_HeelGuardBolt_L_0`).
    - `Ergo_ShiftHeim_Fwd_L` (`[+0.265, 0.378, -0.102]`) terminates **`54.8 mm` away from the nearest chassis structure** (`Chassis_FootpegHangerBracket_L`) in open air, and slides rigidly rearward by `-75.9 mm` in Pursuit with nothing anchoring it!
- **Required Fix**:
  1. Add a vertical CNC shift actuator bell-arm ear integral to `Ergo_ToeLeverArm_L` rising cleanly to `p_shift_lug = (+0.312, p_fp.y + 0.024, p_fp.z + 0.018)` (clear of `Ergo_HeelGuardCarbon_L` by `+4 mm` outboard).
  2. Because the Batpod MK-IV uses a **hybrid axial-flux electric + micro-turbine drive** with **sliding rear-set footpegs (`0.08 m` travel)**, terminate the forward end of the compact shift/mode-selector linkage into a **carriage-mounted CNC rotary electronic shift-sensor/detent drum** bolted solidly onto the forward face of `Ergo_FootpegCarriage_L` (or onto a forward outrigger lug extending from `Ergo_FootpegCarriage_L`, e.g. `p_shift_rod_end = (+0.302, p_fp.y + 0.040, p_fp.z + 0.072)` anchored inside a billet sensor housing braced back to the carriage) so BOTH ends of the linkage are 100% physically anchored across the full `0–80 mm` slide!

---

### `P1 (MAJOR)` Issues

#### **P1-1: Handlebar Column Chassis Flange (`Ergo_HBMountFlange_L/R`) & Bolts Float Above `Chassis_SideSparPlate_L/R`**
- **Location**: [`modeling/parts/b4_ergonomics.py#L620-L690`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L620-L690)
- **Evidence**: `Ergo_HBMountFlange_L/R` sits at `|x| ∈ [0.140, 0.156]`, **`y ∈ [0.6939, 0.7619]`**, `z ∈ [0.2812, 0.3372]`, with all 3 hex bolts (`Ergo_HBMountBolt_L/R_0..2`) at `y = 0.706` and `0.750`. B1's `Chassis_SideSparPlate_L/R` tops out at **`y_max = 0.695 m`** (`|x| ∈ [0.156, 0.188]`). Thus `98.4%` of the mounting flange and all 3 bolts float in empty air above the chassis spar (only grazing its corner by `1.1 mm`).
- **Required Fix**: Lower `p_chassis_up` and `p_chassis_dn` (`lines 623–624`) so `Ergo_HBMountFlange_L/R` seats cleanly against the inboard wall of `Chassis_SideSparPlate_L/R` at `|x| ∈ [0.142, 0.157]`, **`y ∈ [0.628, 0.692]`**, `z ∈ [0.280, 0.340]` (bolts facing inboard `-s` so bolt heads sit exposed on the inboard face clamping into the spar!).

#### **P1-2: Rocker Bearing Bosses Overlap Bronze Thrust & Coupler Washers (`1.1–1.2 mm` Interpenetration)**
- **Location**: [`modeling/parts/b4_ergonomics.py#L338-L354`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L338-L354), [`#L485-L499`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L485-L499), [`#L905-L918`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L905-L918), [`#L978-L991`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L978-L991)
- **Evidence**: `create_dogbone_link_yz` creates raised bosses with `boss_span = x_thickness + 0.003 = 0.015 m` centered at `|x| = 0.056` → **`|x| ∈ [0.0485, 0.0635]`**. Meanwhile `Ergo_ThrustWasher_*` spans `|x| ∈ [0.0623, 0.0658]` and `Ergo_Front/RearCouplerWasher_*` spans `|x| ∈ [0.0432, 0.0496]`, creating `1.1–1.2 mm` overlap (**~200 edge-tri hits** on each of the 4 rocker pivot bosses).
- **Required Fix**: Set `boss_span = x_thickness + 0.0006` (`|x| ∈ [0.0497, 0.0623]`) or tighten washer intervals to `[0.0636, 0.0659]` and `[0.0432, 0.0484]` so boss faces kiss the bronze washers with `≥ 0.1 mm` axial clearance.

#### **P1-3: Unanchored Moving `Ergo_RearBrakeHose_R` & Uncoupled `Ergo_TieRodGuide_L/R`**
- **Location**: [`modeling/parts/b4_ergonomics.py#L692-L707`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L692-L707), [`#L2738-L2752`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b4_ergonomics.py#L2738-L2752)
- **Evidence**:
  1. `Ergo_RearBrakeHose_R` (parented to moving `JNT_FOOTPEG_SLIDE_R`) terminates at `(-0.198, 0.398, -0.305)` without a bulkhead bulkhead fitting/clamp, and translates `-75.9 mm` rigidly into empty air in Pursuit.
  2. `Ergo_TieRodGuide_L/R` (parented to fixed `JNT_ERGO_ATTACH`, `x = ±0.195..±0.125`) overlaps stationary `Ergo_HBHeimJoint_L/R` at `0°` steer and terminates at `x = ±0.125` with an unanchored open end (and doesn't move with `JNT_HANDLEBAR_STEER_L/R`).
- **Required Fix**:
  1. Route `Ergo_RearBrakeHose_R` cleanly to a machined bulkhead union block mounted on the carriage-side master cylinder or inboard frame loop, keeping its waypoints clear of `PT_IntakeDuct_R` (`x ≤ -0.210`).
  2. Anchor `Ergo_TieRodGuide_L/R` inboard end cleanly into a rubberized steering-bulkhead grommet seated against `Chassis_SideSparPlate_L/R` (`|x| = 0.156`) and give it a `3 mm` clearance collar around the `Ergo_HBHeimJoint` sweep so steering `±28°` doesn't shear through a rigid tube.

---

### `P2 (MINOR)` Polish Recommendations

1. **Draw-Call Optimization (`342` Mesh Objects → ~`45–60`)**: Currently `ergonomics.glb` exports `342` separate meshes (`80,860` tris, `1.33 MB`), with every hex bolt, seat rib, and collar as an individual node. Joining static sibling meshes that share the same `(parent_joint, material)` before export (keeping named `JNT_*` and `DATUM_*` Empties intact) will cut runtime Three.js draw calls by ~5× without changing silhouette or kinematics.
2. **Expand `_verify_constraints()` in `b4_ergonomics.py`**: Add automated Pursuit (`+22°` 4-bar, `+12°` tuck, `+80 mm` slide) and `±28°` steering envelope & clearance assertions so future edits cannot regress transformed clearances.

---

## Cross-Assembly Integration Advisory (For Agents R5, R8 & B5)

- **CRITICAL (`P0`) — Combat Mode Open Bay Doors (`B5`) vs Handlebar Grips/Levers (`B4`)**:
  - In Combat mode (`JNT_BAY_DOOR_L/R = +72°`), B5's `BayDoor_OuterShell_L/R` spans **`z ∈ [0.242, 0.656]`** and rotates upward into **`y ∈ [0.772, 0.885], |x| ∈ [0.205, 0.391]`**.
  - Because `DATUM_HANDLEBAR_BASE_L/R` is locked at `[±0.230, 0.800, 0.300]` (`specs/datums.json`), B4's handlebar grips (`z ∈ [0.247, 0.303]`), handlebar tubes (`z ∈ [0.252, 0.308]`), brake/clutch levers (`z ∈ [0.292, 0.320]`), and knuckle guards (`z ∈ [0.314, 0.337]`) sit squarely inside that zone — resulting in **10 severe colliding mesh pairs even at `0°` steer** (`Ergo_HBGrip` 256 edge-tri hits, `Ergo_HBTube` 192 hits, `Ergo_Lever_Blade` 112 hits, `Ergo_LeverGuard` 64 hits; visible in `docs/renders/full_assembly_combat.png` bottom-right view).
  - **Attribution & Resolution**: B4 honored its canonical handlebar datum and `z ≤ 0.440 m` envelope (`z_max = 0.379 m`). **Agent B5 (`b5_armor_aero.py`)** must trim the rear of `BayDoor_OuterShell_L/R` forward of **`z ≥ +0.365 m`** (covering the weapon bay from `z = 0.365..0.656` with a fixed side fairing covering `z = 0.24..0.36` below `y = 0.745 m`), AND B4 should verify `Ergo_LeverGuardSpanA/B` clears `z ≤ 0.345 m` at `±15°` Combat steering lock!

---

## Summary of Required Remediation Before Re-Audit

Agent B4 must resolve **all 5 `P0` issues (`P0-1` through `P0-5`)** and **all 3 `P1` issues (`P1-1` through `P1-3`)**, rebuild `ergonomics.glb`, `ergonomics.manifest.json`, and `docs/renders/ergonomics.png`, and verify zero internal & cross-assembly intersections across Cruise (`±28°`), Pursuit (`+22°` saddle, `+12°` tuck, `+80 mm` footpeg slide, `±18°` steer), Combat (`±15°`), and Crab-Strafe before R4 re-review.

**FINAL VERDICT: `FAIL (Remediation Required)`**
