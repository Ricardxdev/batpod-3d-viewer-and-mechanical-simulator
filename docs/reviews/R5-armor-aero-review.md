# Agent R5 — Independent Mechanical & 3D Technical Audit: Armored Cowling, Active Aero & Tactical Lighting (`B5`)

- **Audited Subsystem**: Armored Stealth Cowling, Active Aero Flaps, Side Radiator Louvers, Gullwing Weapon-Bay Doors, Dorsal Grapple Hatch & Tactical Lighting (`armor_aero`)
- **Builder Audited**: Agent B5 ([`modeling/parts/b5_armor_aero.py`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py))
- **Reviewer**: Agent R5 (Independent Armored Cowling, Active Aero & Tactical Lighting Reviewer)
- **Artifacts Inspected**:
  - Canonical Specs: [`specs/datums.json`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/datums.json), [`specs/transformation.json`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/transformation.json)
  - Source Script: [`modeling/parts/b5_armor_aero.py`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py) (`mtime: 2026-11-30 03:42:14`)
  - Exported Asset & Manifest: [`public/models/armor_aero.glb`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/armor_aero.glb) (`mtime: 03:37:17`), [`public/models/armor_aero.manifest.json`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/armor_aero.manifest.json) (`mtime: 03:37:17`)
  - Cross-Assembly Context: `chassis.glb`, `front_assembly.glb`, `rear_powertrain.glb`, `ergonomics.glb`, `weapons.glb`, [`public/models/assembly_validation.json`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/assembly_validation.json), [`docs/reviews/R4-ergonomics-review.md`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/reviews/R4-ergonomics-review.md)
  - Visual Renders Inspected: [`docs/renders/armor_aero.png`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/armor_aero.png) (`mtime: 03:37:29`), [`docs/renders/full_assembly_combat.png`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_combat.png), [`docs/renders/full_assembly_cruise.png`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_cruise.png), [`docs/renders/full_assembly_pursuit.png`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_pursuit.png), [`docs/renders/full_assembly_crab_strafe.png`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_crab_strafe.png)
- **Verification Method**: Direct binary glTF 2.0 parsing across all 6 compiled `.glb` assemblies, connected-component & exact point-to-triangle surface anchoring checks, full-DoF kinematic sweep simulation across all 4 static modes + 85% interlock checkpoints + steering/bump/air-brake/gimbal extremes, exact Möller–Trumbore triangle-triangle intersection testing, analytical coordinate audit of the unbuilt latest `b5_armor_aero.py`, and visual inspection of Cycles review renders.

---

## Executive Summary & Verdict

Agent B5 achieved **exact `0.0000 mm` pivot accuracy across all 9 canonical `JNT_*` nodes and 6 `DATUM_*` empties**, clean outward watertight mesh normals (`0` invalid/NaN normals, `0` inverted signed volumes, `0` non-manifold edges), compliant static Cruise envelope bounds, and **verified collision-free clearance** for:
- **`JNT_GRAPPLE_HATCH`** across `0° → 80.75° → 95°` against both B6's elevating grapple/LiDAR pod (`+20.39 mm` min vertex distance / `+14.5 mm` axial Z gap) and B4's saddle/chest pad (`+8.09 mm` Combat, `+150.99 mm` Pursuit),
- **`JNT_COWL_NOSE`** against B2's front tire (`+67.82 mm` Cruise full bump, `+182.85 mm` Pursuit full bump) and swan-neck swingarm (`+18.60 mm` Cruise `+28°` steer + full bump, `+117.38 mm` Pursuit full bump),
- **Tail fairing** against B3's rear thruster petals at `+24°` open (`+53.67 mm` 3D / `+42.6 mm` vertical clearance),
- **Moving cannons** inside & beneath `JNT_BAY_DOOR_L/R` (`+6.91 mm` stowed, `+32.86 mm` at 85% interlock, `+50.13–52.26 mm` deployed/gimbaled), and
- **External clearances** of `JNT_AERO_FLAP_L/R` (`+154.75–314.67 mm` to rear tire/swingarm) and `JNT_RADIATOR_LOUVER_L/R` (`+33.97–83.90 mm` to B4 footpegs).

However, **7 `P0 (BLOCKER)` defects** and **3 `P1 (MAJOR)` defects** fail the 7-point Mechanical Compliance Checklist and require remediation before Phase 4 sign-off:

1. **`P0-1` — Stale / Out-of-Sync Build Artifacts (`b5_armor_aero.py` Modified After Export)**: `b5_armor_aero.py` (`03:42:14`) was edited 5 minutes **after** `armor_aero.glb`, `armor_aero.manifest.json`, and `docs/renders/armor_aero.png` (`03:37:17–03:37:29`). The shipped GLB still uses the old enclosed `Cowl_Nose_UpperHood` (completely burying both LED headlamps behind opaque armor in `armor_aero.png`) and lacks all newly added structural bridges (`Armor_IntakeUpperBridge`, `Armor_IntakeLowerBridge`, `Armor_FrontSkirtStrut`, `Armor_DorsalRampFillet`, `Cowl_Nose_UpperBrow`, `Light_HeadlampHalo`, etc.).
2. **`P0-2` — Floating / Detached Fixed Hinges, Sub-Assemblies, Brackets & Bolts**: `HingeFixed_CowlNose_L/R` floats completely detached (`2.31 mm` / `16.66 mm` from coaming, `122.64 mm` from B1); the 43-mesh dorsal canopy/bay-hinge island has `0` contact with B1 (`6.35–16.85 mm` air gap) and a `10.00 mm` gap to `Armor_ShoulderShroud` in the shipped GLB; the 15-mesh tail island floats (`5.87 mm` gap from `Bracket_TailMount` to `Armor_FlankShroud`, `32.32 mm` to B1); `Bracket_SkirtMount_L/R_0..2` miss `Armor_LowerSkirt` by `1.17–21.46 mm`; and 14 bolts + 2 intake beacons float `1.30–8.22 mm` off their panels.
3. **`P0-3` — Severe Internal Moving-Hinge Interpenetrations Across ALL 5 Moving Panel Families**: `AeroFlap_HingeBoss` passes directly through `HingeFixed_AeroFlap_EarBoss_L` (`216` hits) & `HingeFixed_AeroServo` (`92` hits); `RadLouver_HingeEar/FrameRail/LeadingSpine` cut `3.0 mm` into `HingeFixed_RadLouver_Top/Bot` (`130–240` hits) & `Armor_RadIntakeCowl` (`56–110` hits); `BayDoor_HingeArmLink` shears through `HingeFixed_BayServoDrum/Collar` (`70–94` hits) & `Armor_DorsalCoaming` (`28–62` hits at `45°–75°`); `Cowl_Nose_HingeArm/Boss` & `Hatch_Grapple_HingeArm/Eye` cut through their fixed clevis `EarWeb`s.
4. **`P0-4` — CRITICAL R4 Advisory Confirmed: `JNT_BAY_DOOR_L/R` Smashes B4 Handlebars (`+72°` Combat & `61.2°` 85%), B6 Fixed Guideways (`0°` Stowed) & B2 Front Swingarm (`+15°` Combat Steer)**: Because `BayDoor_OuterShell_L/R` extends back to `z = 0.242 m`, opening `+72°` drives it straight through `Ergo_HBGrip` (`308` hits/side, `91.3 × 43.8 × 55.6 mm` overlap), `Ergo_HBTube` (`200–208` hits), `Ergo_HBUpperClamp` (`176` hits), `Ergo_HBTuckClevis` (`164–168` hits), and `Ergo_LeverGuardSpanB` (`160` hits at `+15°` steer). Closed (`0°`), its lower inward return shelf clips B6's `Guideway_BaseBed` (`92–96` hits, `23 × 8 × 360 mm`), `Guideway_Rear/FrontPillow`, and B4's `Ergo_HBColumnHousing`; open at Combat `+15°` steer, `BayDoor_FrontCap_L` hits `Front_Swingarm_SwanNeckSpar_L` (`186` hits).
5. **`P0-5` — `JNT_COWL_NOSE` Impales B2 Steering Head, Steering Damper, Upper Clamp, Front Shocks & B1 `SpineFront_SteerHeadCollar_Upper`**: `Cowl_Nose_OpticsBulkhead`, `Cowl_Nose_UpperHood` (and unbuilt `LowerChinLip` / `Light_HeadlampBezel`), sit at `y = 0.756–0.814 m` directly across the telescoping steering head & damper envelope (`y = 0.724–0.808 m, z = 0.466–0.705 m`), creating **17–84 colliding pairs** vs B2 across Cruise/Combat/Crab-Strafe/Pursuit, **13 colliding pairs** vs B1 in Pursuit (`Light_HeadlampBezel_L/R` × `SpineFront_SteerHeadCollar_Upper`, `312–320` hits), and **104 colliding pairs** vs B2 front coil-over shocks at Cruise `+28°` steer + full bump.
6. **`P0-6` — Fixed Body Armor Interpenetrates B1 Chassis (`36` Pairs), B4 Handlebar Columns (`24` Pairs) & B6 Weapon Ammo Boxes (`10` Pairs)** — AND unbuilt `Armor_DorsalRampFillet_L/R` overlaps **13 additional B4 handlebar mount/clevis/servo meshes**.
7. **`P0-7` — Tail Fairing & Crossbridge Collide With B3 Rear Monoshock & Piggyback Reservoir**: `Armor_TailCrestFin_L` & `Armor_TailCrestRidge_L` intersect `RSHK_NitrogenReservoir` (`60–116` hits, `19 mm` X overlap in ALL modes), and `Armor_TailCrossBridge` + `Light_Taillight_Center_Bezel` intersect `RSHK_PreloadActuatorCollar` (`64` hits), `RSHK_HelicalCoilSpring` (`32–40` hits in Crab-Strafe), and `RSHK_ChromePistonRod` (`52` hits in Pursuit full bump).

### **VERDICT: `FAIL (Remediation Required)`**

---

## 7-Point Mechanical Compliance Checklist Scorecard

| # | Compliance Gate (`PLAN.md`) | Status | Summary of Audit Result |
| :-: | :--- | :-: | :--- |
| **1** | **Physical Anchoring** | **FAIL (`P0-2`, `P1-3`)** | Fixed B5 meshes fragment into 33 standalone islands: `HingeFixed_CowlNose_L/R` floats `2.31–16.66 mm` off coaming (`122.6 mm` to B1); 43-mesh dorsal canopy/bay-hinge island has `0` B1 attachment (`6.35–16.85 mm` gap); 15-mesh tail island floats `5.87 mm` off flank shroud (`32.3 mm` to B1); `Bracket_SkirtMount_*` miss skirt by `1.17–21.46 mm`; 14 shroud/skirt bolts & 2 intake beacons float `1.30–8.22 mm`; `AeroFlap_ActuatorHorn/ClevisPin` is orphaned with no driving rod. |
| **2** | **Valid Joint Kinematics** | **FAIL (`P0-3`)** | All 9 `JNT_*` pivots, axes, DoF ranges, targets, and parent links match `specs/transformation.json` exactly. **FAIL** on mechanical joint clearances: all 5 moving panel hinge assemblies exhibit solid-on-solid hinge boss/arm/ear-web/servo-drum interpenetration across their DoF sweeps. |
| **3** | **Hydraulic & Damper Integrity** | **N/A (`P1-3`)** | B5 has no 2-point hydraulic cylinders (rotary servos/hinges only). However, `AeroFlap_ActuatorHorn_L/R` + `AeroFlap_ActuatorClevisPin_L/R` imply a linear actuator/link that does not exist (`P1-3`). |
| **4** | **Datum Accuracy (`≤ 1.0 mm`)** | **PASS** | Max position error across all 9 `JNT_*` and 6 `DATUM_*` nodes in binary `armor_aero.glb` and manifest = **`0.0000 mm`** (`0.00e+00` rotation deviation). Static Cruise envelope and builder constraint bounds pass. |
| **5** | **Zero Interpenetration (All Modes & Extremes)** | **FAIL (`P0-3`..`P0-7`)** | Exact triangle-triangle collisions proven across all 4 modes: `95` pairs (Cruise), `176` pairs (Pursuit), `128` pairs (Combat), `106` pairs (Crab-Strafe), `133` pairs (Cruise `+28°` steer + full bump), plus internal hinge clashes across every moving panel. |
| **6** | **Ground Contact Consistency** | **PASS** | N/A for tires; lowest B5 point sits at `y = 0.2460 m` Cruise (`+6.0 mm` above `0.240 m` spec), `0.1910 m` Pursuit static, and `0.1360 m` full bump — strictly above chassis belly and `y = 0.000 m`. |
| **7** | **Visual, Shading & Industrial Detail** | **FAIL (`P0-1`, `P1-1`, `P1-2`)** | Clean watertight normals (`0` NaN/inverted/non-manifold) and crisp cyan/amber/taillight emissives, **but** stale GLB/render (`P0-1`) hides both headlamps behind a solid hood and leaves a `22.4 mm` floating gap above the radiator scoop (`P1-1`); `299` separate mesh nodes (`~152` tris/mesh) waste draw calls and `18` `create_faceted_prism` meshes contain **`272` degenerate zero-area triangles** (`P1-2`). |

---

## Quantitative Verification Tables

### 1. Canonical Joint & Datum Accuracy (Binary `armor_aero.glb` + Manifest)

| Node Name | Parent in GLB | Spec `world_pos_gltf` (m) | Actual GLB Pos (m) | Error (mm) | Axis & DoF Limits | Status |
| :--- | :--- | :--- | :--- | ---: | :--- | :---: |
| `JNT_ARMOR_ATTACH` | `null` (binds to `JNT_CHASSIS_ROOT`) | `[0.000, 0.460, 0.000]` | `[0.00000, 0.46000, 0.00000]` | `0.0000` | fixed mount | PASS |
| `JNT_COWL_NOSE` | `JNT_ARMOR_ATTACH` | `[0.000, 0.820, 0.520]` | `[0.00000, 0.82000, 0.52000]` | `0.0000` | `[+1,0,0]`, `-6°..+16°` (Pursuit `+14°`) | PASS |
| `JNT_GRAPPLE_HATCH` | `JNT_ARMOR_ATTACH` | `[0.000, 0.830, 0.340]` | `[0.00000, 0.83000, 0.34000]` | `0.0000` | `[-1,0,0]`, `0°..+95°` (Combat `+95°`) | PASS |
| `JNT_BAY_DOOR_L` | `JNT_ARMOR_ATTACH` | `[+0.200, 0.740, 0.440]` | `[+0.20000, 0.74000, 0.44000]` | `0.0000` | `[0,0,+1]`, `0°..+75°` (Combat `+72°`) | PASS |
| `JNT_BAY_DOOR_R` | `JNT_ARMOR_ATTACH` | `[-0.200, 0.740, 0.440]` | `[-0.20000, 0.74000, 0.44000]` | `0.0000` | `[0,0,-1]`, `0°..+75°` (Combat `+72°`) | PASS |
| `JNT_AERO_FLAP_L` | `JNT_ARMOR_ATTACH` | `[+0.240, 0.660, -0.180]` | `[+0.24000, 0.66000, -0.18000]` | `0.0000` | `[+1,0,0]`, `-12°..+42°` | PASS |
| `JNT_AERO_FLAP_R` | `JNT_ARMOR_ATTACH` | `[-0.240, 0.660, -0.180]` | `[-0.24000, 0.66000, -0.18000]` | `0.0000` | `[+1,0,0]`, `-12°..+42°` | PASS |
| `JNT_RADIATOR_LOUVER_L` | `JNT_ARMOR_ATTACH` | `[+0.290, 0.460, 0.080]` | `[+0.29000, 0.46000, 0.08000]` | `0.0000` | `[0,-1,0]`, `0°..+35°` | PASS |
| `JNT_RADIATOR_LOUVER_R` | `JNT_ARMOR_ATTACH` | `[-0.290, 0.460, 0.080]` | `[-0.29000, 0.46000, 0.08000]` | `0.0000` | `[0,+1,0]`, `0°..+35°` | PASS |
| 6× `DATUM_*_HINGE*` | `JNT_ARMOR_ATTACH` | Exact `specs/datums.json` | Exact match | `0.0000` | Reference datum empties | PASS |

### 2. Static Envelope & Builder Constraint Check (`specs/datums.json`)

| Constraint | Spec Bound (m) | Exported GLB (m) | Margin (mm) | Result |
| :--- | :--- | :--- | ---: | :---: |
| Overall Cruise AABB `min` | `[-0.380, 0.240, -0.720]` | `[-0.3705, 0.2460, -0.5732]` | `+9.5 / +6.0 / +146.8` | PASS |
| Overall Cruise AABB `max` | `[+0.380, 0.940, +0.760]` | `[+0.3705, 0.8657, +0.7360]` | `+9.5 / +74.3 / +24.0` | PASS |
| `nose_cowl_max_z` | `≤ 0.740` | `0.7360` | `+4.0` | PASS |
| `nose_cowl_max_abs_x_ahead_z068` | `≤ 0.120` | `≤ 0.104` | `+16.0` | PASS |
| `bay_door_closed_abs_x` (shell) | `[0.250, 0.375]` | `[0.2500, 0.3670]` | `0.0 / +8.0` | PASS |
| `bay_door_closed_max_z` | `≤ 0.670` | `0.6666` | `+3.4` | PASS |

### 3. Cross-Assembly & Operational Clearance Matrix (Exact 3D Measurements)

| Subsystem / Check | Operating State | Opposing Subsystem | Exact Result (mm / Hits) | Verdict |
| :--- | :--- | :--- | :--- | :---: |
| **`JNT_BAY_DOOR_L/R`** | Combat `+72°` (`0°` / `±15°` steer) | B4 Handlebars (`HBGrip`, `HBTube`, `HBUpperClamp`, `TuckClevis`, `LeverGuard`) | **COLLISION**: `308` hits (`HBGrip`), `208` hits (`HBTube`), `160` hits (`LeverGuard`); overlap **`91.3 × 43.8 × 55.6 mm`** | **FAIL (`P0-4`)** |
| **`JNT_BAY_DOOR_L/R`** | 85% Interlock (`61.2°`) | B4 Handlebars (`0°` steer) | **COLLISION**: `308` hits (`HBGrip`), `236` hits (`HBTube`), overlap **`103.4 × 44.1 × 55.6 mm`** | **FAIL (`P0-4`)** |
| **`JNT_BAY_DOOR_L/R`** | Closed (`0°`) | B6 Fixed Weapon Guideway (`Guideway_BaseBed`, `Rear/FrontPillow`) | **COLLISION**: `92–96` hits (`BaseBed`), **`23 mm` X × `8 mm` Y × `360 mm` Z** | **FAIL (`P0-4`)** |
| **`JNT_BAY_DOOR_L/R`** | Closed (`0°`), `61.2°`, `72°`, Gimbal `-12°/+15°` | B6 Moving 40mm Cannon (`RAIL..RECOIL`) | **CLEAR**: `+6.91 mm` (stowed), `+32.86 mm` (85%), `+50.13 mm` (`72°`), `+52.26 mm` (gimbaled) | **PASS** |
| **`JNT_BAY_DOOR_L`** | Combat `+72°`, `+15°` steer | B2 `Front_Swingarm_SwanNeckSpar_L` & `TitaniumRib_L` | **COLLISION**: `186` hits (`SwanNeckSpar`), `98` hits (`TitaniumRib`) | **FAIL (`P0-4`)** |
| **`JNT_GRAPPLE_HATCH`** | Cruise `0°`, Combat `80.75°` & `95°` (`±45°` yaw) | B6 Grapple / LiDAR Pod (`0..+0.085 m`, shrouds `+45°`) | **CLEAR**: `+11.0 mm` vertical stowed (`+21.30 mm` 3D), `+20.37 mm` @ `80.75°`, `+20.39 mm` (`+14.5 mm` Z) @ `95°` | **PASS** |
| **`JNT_GRAPPLE_HATCH`** | Cruise `0°`, Pursuit `0°`, Combat `80.75°` & `95°` | B4 Saddle & Chest Pad (`0°` / `+22°`) | **CLEAR**: `+16.42 mm` Cruise, `+150.99 mm` Pursuit, `+8.52 mm` @ `80.75°`, `+8.09 mm` @ `95°` | **PASS** |
| **`JNT_COWL_NOSE`** | Cruise / Pursuit `+14°` / Full Bump / Crab `45°–90°` | B2 Front Tire & Swan-Neck Swingarm | **CLEAR**: Tire `+67.82 mm` (Cruise bump), `+182.85 mm` (Pursuit bump), `+164.63 mm` (Crab `45°`); Swingarm `+18.60 mm` (`+28°` bump), `+117.38 mm` (Pursuit bump) | **PASS** |
| **`JNT_COWL_NOSE`** | All 4 Modes + Cruise `+28°` Steer Bump | B2 Steering Head/Damper/Shocks & B1 `SpineFront_SteerHeadCollar_Upper` | **COLLISION**: `17` pairs (Cruise), `84` B2 + `13` B1 pairs (Pursuit `+14°`, `320` hits), `104` pairs (Cruise `+28°` bump, `744` hits) | **FAIL (`P0-5`)** |
| **`JNT_AERO_FLAP_L/R`** | `-12°, -10°, 0°, +15°, +42°` | B1/B3/B4 External vs B5 Fixed Hinge | External **CLEAR** (`+154.75–314.67 mm` to rear tire/swingarm); Internal hinge **COLLISION** (`216` hits vs `EarBoss_L`, `92` hits vs `AeroServo`) | **FAIL (`P0-3`)** |
| **`JNT_RADIATOR_LOUVER`** | `0°, 18°, 22°, 32°, 35°` | B4 Footpegs vs B5 Fixed Sleeves/Intake | External **CLEAR** (`+33.97–83.90 mm` to footpegs); Internal hinge **COLLISION** (`232–240` hits vs `HingeFixed_RadLouver`, `56–110` hits vs `RadIntakeCowl`) | **FAIL (`P0-3`)** |
| **Tail Fairing & Light** | Cruise, Pursuit `+24°`, Crab-Strafe, Full Bump | B3 Thruster Petals (`z = -0.64`) | **CLEAR**: `+53.67 mm` 3D (`+42.6 mm` vertically above `+24°` top petal `y_max = 0.6084 m`) | **PASS** |
| **Tail Fairing & Bridge** | All 4 Modes + Full Bump | B3 `RSHK_NitrogenReservoir`, `HelicalCoilSpring`, `PreloadActuatorCollar`, `ChromePistonRod` | **COLLISION**: `TailCrestFin_L` × `NitrogenReservoir` (`60–116` hits, `19 mm` X overlap); `TailCrossBridge` × `PreloadCollar/CoilSpring/Rod` (`32–64` hits in Crab-Strafe & Pursuit bump) | **FAIL (`P0-7`)** |
| **Fixed Body Armor** | All 4 Modes | B1 Chassis, B4 Handlebar Columns, B6 Ammo Boxes | **COLLISION**: `36` pairs vs B1 (`LowerSkirt` `32 mm` into `SideSparPlate`), `24` pairs vs B4 (`ShoulderShroud` `52 mm` into `HBColumnHousing`), `10` pairs vs B6 (`AmmoBox_LowerCase` `16.8 mm`) | **FAIL (`P0-6`)** |

---

## Detailed Findings & Actionable Line-Level Fix Instructions

### `P0 (BLOCKER)` Issues

#### **P0-1: Stale / Unrebuilt Exported Assets (`armor_aero.glb`, `armor_aero.manifest.json`, `docs/renders/armor_aero.png`) Do Not Match `modeling/parts/b5_armor_aero.py`**
- **Evidence**:
  - File timestamps prove [`modeling/parts/b5_armor_aero.py`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py) (`2026-11-30 03:42:14`) was modified **4 min 57 s after** [`public/models/armor_aero.glb`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/armor_aero.glb) (`03:37:17`), [`public/models/armor_aero.manifest.json`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/armor_aero.manifest.json) (`03:37:17`), and [`docs/renders/armor_aero.png`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/armor_aero.png) (`03:37:29`).
  - Binary GLB inspection confirms the exported `armor_aero.glb` is missing 12 major mesh groups present in `b5_armor_aero.py`: `Armor_IntakeUpperBridge_L/R`, `Armor_IntakeLowerBridge_L/R`, `Armor_FrontSkirtStrut_L/R`, `Armor_DorsalRampFillet_L/R`, `Armor_ChinSkidPlate`, `BayDoor_FrontLockBar_L/R`, `Cowl_Nose_UpperBrow`, `Cowl_Nose_CenterBeakBlade`, `Cowl_Nose_LowerChinLip`, `Cowl_Nose_SideCheek_L/R`, `Light_HeadlampHalo_L/R`, and the updated `Light_HeadlampDRL_L/R`. Instead, the shipped GLB still contains the obsolete enclosed `Cowl_Nose_UpperHood` and `Light_HeadlampBarrel_L/R` (which completely hide both headlights in `docs/renders/armor_aero.png`).
- **Required Fix**: After implementing all `P0`/`P1` fixes below in `modeling/parts/b5_armor_aero.py`, re-run headless Blender to regenerate `public/models/armor_aero.glb`, `public/models/armor_aero.manifest.json`, `docs/renders/armor_aero.png`, and re-run `modeling/validate_assembly.py` to refresh `full_assembly_*.png` and `assembly_validation.json`.

---

#### **P0-2: Floating / Detached Fixed Hinges, Canopy Island, Tail Assembly, Skirt Brackets & Fasteners**
- **Locations**: [`b5_armor_aero.py#L545-L563`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L545-L563), [`#L580-L637`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L580-L637), [`#L913-L923`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L913-L923), [`#L1036-L1058`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L1036-L1058), [`#L1214-L1225`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L1214-L1225), [`#L1282-L1370`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L1282-L1370)
- **Exact Point-to-Triangle Surface Gap Evidence**:
  1. **`HingeFixed_CowlNose_L/R`** (`L1282-L1298`): Completely detached island — `EarWeb_L` has a **`2.31 mm` air gap** to `Armor_DorsalCoaming_L`, `EarWeb_R` has a **`16.66 mm` air gap** to `Armor_DorsalCoaming_L`, and nearest B1 chassis is **`122.64 mm`** away!
  2. **Dorsal Canopy & Bay-Hinge Island (43 meshes, `L580-L637, L1300-L1370`)**: Zero physical contact to B1 chassis (`Armor_DorsalCoaming_L` has a **`6.35 mm` gap** to `Chassis_WeaponOutriggerArm_L`; `HingeFixed_BayDoor_L_Front_EarWeb_L` has a **`12.27 mm` gap** to `Armor_DorsalCoaming_L` and **`12.33 mm` gap** to B1; `Rear_EarWeb_L` is **`16.85 mm`** from B1), and a **`10.00 mm` gap** to `Armor_ShoulderShroud_L` in the shipped GLB.
  3. **Tail Fairing Island (15 meshes, `L1147-L1279`)**: `Bracket_TailMount_L/R` misses `Armor_FlankShroud_L/R` by **`5.87 mm`** and misses B1 (`Chassis_UpperCrossRib_L_-0.29`) by **`32.32 mm`**!
  4. **Skirt Mount Brackets (`L1036-L1048`)**: `Bracket_SkirtMount_L/R_0` floats **`12.15 mm`** from `Armor_LowerSkirt` and **`24.00 mm`** from B1; `_1` floats **`21.46 mm`** from `Armor_LowerSkirt`; `_2` floats **`1.17 mm`** from `Armor_LowerSkirt` and **`2.71 mm`** from B1!
  5. **Floating Fasteners & Intake Beacons**: `Bolt_Shroud_L/R_1..4` float **`3.14–5.02 mm`** (`L545-L563`), `Bolt_Skirt_L/R_0..2` float **`1.30–8.22 mm`** (`L1049-L1058`), and `Light_Beacon_Intake_L/R_Bezel` floats **`1.54 mm`** off `Armor_RadIntakeCowl_L/R` (`L913-L923`).
- **Required Fix**:
  1. Add a machined CNC titanium front nose-hinge bridge (`Armor_CowlHingeCrossbar`) spanning `x = -0.105..+0.105` at `y = 0.810..0.824, z = 0.495..0.514` solidly uniting `Armor_DorsalCoaming_L` ↔ `HingeFixed_CowlNose_L/R_EarWeb_L/R` ↔ `Armor_DorsalCoaming_R` (clearing B6's grapple pod `z_max = 0.488 m` by `+7 mm`!).
  2. Anchor `Armor_DorsalCoaming_L/R` and `HingeFixed_BayDoor_L/R` directly onto B1's `Chassis_WeaponOutriggerArm_L/R` (`|x| = 0.186..0.224, y = 0.625..0.724, z = 0.355..0.525`) with two vertical CNC titanium stanchions (`|x| = 0.190..0.204, y = 0.715..0.742` at `z = 0.375` and `z = 0.505`), and extend `Armor_DorsalCoaming_L/R` forward to `z = 0.538 m` (or keep `HingeFixed_BayDoor_Front` at `z = 0.505` inside `z = 0.514`) so ALL 4 fixed bay-door clevis webs root cleanly into solid titanium structure.
  3. Extend `Bracket_TailMount_L/R` (`L1215-L1224`) inboard & downward from `(s*0.128, 0.650, -0.355)` to **`(s*0.178, 0.618, -0.320)`** so it bolts solidly into both `Armor_FlankShroud_L/R` AND B1's `Chassis_SideSparPlate_L/R` (`|x| = 0.156..0.188, y_max = 0.695`)!
  4. Recompute `Bracket_SkirtMount_L/R_0..2` (`L1036-L1048`) to span exact inner-to-outer coordinates connecting B1 `Chassis_SideSparPlate_L/R` (`|x| = 0.188`) to the revised `Armor_LowerSkirt_L/R` inner wall (`|x| ≈ 0.240..0.258` at each `sz`), and seat every `Bolt_Shroud_*`, `Bolt_Skirt_*`, and `Light_Beacon_Intake_*` directly onto its parent panel's exact interpolated outer face (`exact_gap = 0.00 mm`, recessed `1.0 mm` into the skin).

---

#### **P0-3: Severe Internal Moving-Hinge Solid Interpenetrations Across ALL 5 Moving Panel Families**
- **Locations**: [`b5_armor_aero.py#L1282-L1417`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L1282-L1417), [`#L1717-L1762`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L1717-L1762), [`#L1846-L1870`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L1846-L1870), [`#L2183-L2245`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L2183-L2245), [`#L2391-L2412`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L2391-L2412), [`#L2469-L2530`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L2469-L2530)
- **Root Cause & Exact Collision Evidence** (present in BOTH shipped GLB and current `b5_armor_aero.py`):
  1. **`JNT_AERO_FLAP_L/R`**: Fixed clevis `HingeFixed_AeroFlap_L` spans `|x| = 0.226..0.232` (inner ear) and `0.248..0.254` (outer ear, `inner_gap = 0.016 m`), while moving `AeroFlap_HingeBoss_L` (`L2392-L2394`) spans `|x| = 0.233..0.262` (`r = 11.5 mm`) — **slicing directly through `EarBoss_L` (`216` hits) and `HingeFixed_AeroServo_L` (`|x| = 0.206..0.236`, `92` hits)**, while `AeroFlap_ArmorCap_L` slices `EarBoss_L` (`44–52` hits). Duplicate chrome pins (`AeroFlap_HingePin_L` + `HingeFixed_AeroFlap_L_PivotPin`) also overlap coaxially.
  2. **`JNT_RADIATOR_LOUVER_L/R`**: Fixed bearing tubes `HingeFixed_RadLouver_L_Top/Bot` occupy `y = [0.548, 0.564]` / `[0.356, 0.372]` (`L1405-L1410`), while moving `RadLouver_HingeEar_L_Top/Bot` (`L2492-L2496`) occupy `y = [0.537, 0.551]` / `[0.369, 0.383]` (**`3.0 mm` axial solid overlap, `232–240` hits**) and intersect `Armor_RadIntakeCowl_L` (`98–110` hits). Simultaneously, `RadLouver_FrameRail_Top/Bot` (`130–154` hits) and `RadLouver_LeadingSpine` (`164–178` hits vs fixed sleeves + `56–96` hits vs `Armor_RadIntakeCowl_L` across `18°–35°`) continuously grind through the fixed housing!
  3. **`JNT_BAY_DOOR_L/R`**: Moving secondary link bars `BayDoor_HingeArmLink_L/R_Front/Rear` (`L2209-L2221`, placed at `z = 0.496 / 0.384`, starting at `|x| = 0.204, y = 0.744`) sit inside the radial envelope (`r = 17.5 mm`) of fixed `HingeFixed_BayServoDrum_L` & `HingeFixed_BayServoCollar_L_Front/Rear` (`z = 0.385..0.495`, **`70–94` hits** across `0°–75°`). Additionally, as the door hinges open (`45°–75°`), `BayDoor_HingeArmLink_Front/Rear` (`28–62` hits), `BayDoor_HingeArmMain_Rear` (`28–42` hits), and `BayDoor_HingeBoss_Front` (`86` hits) cut straight into `Armor_DorsalCoaming_L` (`|x|_max = 0.2016, y = 0.729..0.756`).
  4. **`JNT_COWL_NOSE` & `JNT_GRAPPLE_HATCH`**: `Cowl_Nose_HingeArm/Boss` (`58–128` hits) and `Hatch_Grapple_HingeArm/Eye` (`16–88` hits) cut through `HingeFixed_*_EarWeb_L/R` across their entire rotation because `create_clevis_ear_pair` angles `EarWeb` cylinders across the inner gap.
- **Required Fix**:
  1. **Aero Flap (`L1377-L1402`, `L2391-L2412`)**: Size `AeroFlap_HingeBoss_L` strictly inside the fixed clevis gap `|x| = [0.233, 0.247]` (`1.0 mm` axial clearance to both ears `0.226..0.232` and `0.248..0.254`), trim `HingeFixed_AeroServo_L` outer end to `|x| = 0.225` (clearing the inner ear and boss), recess `AeroFlap_ArmorCap_L` leading edge behind `z ≤ -0.196 m` (clearing `EarBoss_L` `z_min = -0.193`), connect `AeroFlap_Wing_L` to the boss via a slim titanium yoke arm spanning outside `r > 0.014 m` of `EarBoss_L`, and delete the duplicate `AeroFlap_HingePin_L` (let `HingeFixed_AeroFlap_L_PivotPin` be the single shaft).
  2. **Radiator Louver (`L1404-L1417`, `L2469-L2530`)**: Shorten `RadLouver_HingeEar_Top/Bot` to `y = [0.534, 0.546]` and `[0.374, 0.386]` (`2.0 mm` axial clearance to fixed tubes `[0.548, 0.564]` / `[0.356, 0.372]`), shorten `RadLouver_LeadingSpine` to `y = [0.386, 0.534]`, lower/raise `RadLouver_FrameRail_Top/Bot` to `y = 0.540` / `0.380` (`height = 0.010`), and shift `RadLouver_LeadingSpine` / `HingeEar` `z_max ≤ 0.082 m` while terminating `Armor_RadIntakeCowl` rear face cleanly at `z ≥ 0.092 m` (or radiusing a `12 mm` hinge relief pocket around `[±0.29, y, 0.08]`) so zero louver parts clip the intake cowl across `0°..35°`!
  3. **Bay Door (`L1331-L1370`, `L2183-L2245`)**: Remove or offset `BayDoor_HingeArmLink_Front/Rear` outboard of `|x| ≥ 0.220 m` (outside `HingeFixed_BayServoCollar` `r = 17.5 mm` → `|x|_max = 0.2175 m`), and trim `Armor_DorsalCoaming_L/R` outer edge inboard to **`|x| ≤ 0.184 m`** (`16 mm` inboard of `JNT_BAY_DOOR_L/R` at `|x| = 0.200 m`) so `BayDoor_HingeBoss` (`r = 12.5 mm`) and rotating arms clear the coaming by `≥ 3.5 mm` across `0°–75°`!
  4. **Nose Cowl & Grapple Hatch (`L1284-L1325`)**: Orient `HingeFixed_CowlNose_*` `arm_dir_gltf = (0.0, -0.75, -0.66)` (strictly perpendicular to `pin_axis = (1,0,0)` so neither ear web crosses the `inner_gap`), increase `inner_gap` by `+3 mm` (`0.017 m` nose, `0.015 m` hatch), and use `create_tube_between` for `HingeBoss` / `HingeEye` (`inner_radius = pin_radius + 0.0005`) so moving eyes run concentrically around the fixed pivot pin without solid-volume overlap!

---

#### **P0-4: CRITICAL R4 Advisory Confirmed — `JNT_BAY_DOOR_L/R` Collides With B4 Handlebars (`+72°` Combat & `61.2°`), B6 Fixed Guideways (`0°` Stowed) & B2 Front Swingarm (`+15°` Steer)**
- **Locations**: [`b5_armor_aero.py#L1903-L2051`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L1903-L2051)
- **Exact Collision Evidence** (identical in shipped GLB and unbuilt `b5_armor_aero.py`):
  1. **Combat Open (`+72°`) & 85% Interlock (`61.2°`) vs. B4 Handlebars (`DATUM_HANDLEBAR_BASE_L/R = [±0.23, 0.80, 0.30]`)**:
     - `BayDoor_OuterShell_L/R` starts at `z = 0.242 m` (`L1906`). At `+72°` Combat open, its rear half sweeps into `|x| ∈ [0.2082, 0.3906], y ∈ [0.7767, 0.8848], z ∈ [0.2420, 0.3774]`, smashing straight through B4's handlebars (**visible in `docs/renders/full_assembly_combat.png` bottom-right view**):
       - `Ergo_HBGrip_L/R`: **`308` hits/side** (`91.3 × 43.8 × 55.6 mm` overlap at `0°` steer; `142–268` hits at `+15°` steer),
       - `Ergo_HBTube_L/R`: **`200–208` hits/side** (`144.9 × 36.7 × 56.0 mm` overlap),
       - `Ergo_HBUpperClamp_L/R`: **`176` hits/side** (`50.0 × 46.3 × 56.5 mm`),
       - `Ergo_HBTuckClevis_L/R` & `Ergo_HBColumn_UpperRace_L/R`: **`122–168` hits/side**,
       - `Ergo_LeverGuardSpanB_R` (Combat `+15°` steer): **`160` hits** (`36.4 × 31.8 × 19.7 mm`; at `-15°` steer `Ergo_LeverGuardSpanB_L` reaches `z_max = 0.3737 m`).
     - Even when closed (`0°`), `BayDoor_OuterShell_L/R` clips stationary `Ergo_HBColumnHousing_L/R` (`92–96` hits, `6.0 × 51.2 × 79.1 mm`).
  2. **Closed (`0°`) vs. B6 Fixed Linear Rail Guideway**:
     - `BayDoor_OuterShell_L/R`'s lower inward return lip (`|x| = [0.286, 0.339], y = [0.578, 0.610], z = [0.242, 0.656]`) slices straight through B6's stationary `Guideway_BaseBed_L/R` (`|x| = [0.249, 0.311], y = [0.602, 0.614], z = [0.242, 0.602]`, **`92–96` hits/side**, **`23 mm` X × `8 mm` Y overlap along `360 mm`**), `Guideway_RearPillow_L/R` (`60` hits/side), and `Guideway_FrontPillow_L/R` (`36–38` hits/side). *(B5's `_audit_geometry()` at `L2659` only checked `y > 0.610`, missing the `y = 0.602..0.614` rail bed!)*
  3. **Combat Open (`+72°`, `+15°` Steer) vs. B2 Front Swan-Neck Swingarm**:
     - At Combat (`+0.04 m` front spine, `+15°` steer), `Front_Swingarm_SwanNeckSpar_L` sweeps back/outward to `x = [0.184, 0.329], y = [0.535, 0.852], z = [0.585, 0.941]`, colliding with open `BayDoor_FrontCap_L` (`x = [0.212, 0.378], y = [0.781, 0.873], z = [0.656, 0.665]`, **`186` hits** vs `SwanNeckSpar_L`, **`98` hits** vs `Front_Swingarm_TitaniumRib_L`).
  4. **Cruise Full Lock (`+28°` Steer + Full Bump) vs. B2 Front Shocks**:
     - Closed `BayDoor_OuterShell_L`, `BayDoor_HingeArmMain/Link_L_Front`, `BayDoor_HingeShaft_L`, and `HingeFixed_BayServoDrum/Collar_L` collide with `Front_Shock_L_HelicalCoil` & `Barrel` (`212–488` hits).
- **Required Fix**:
  1. **Trim the hinged `BayDoor_OuterShell_L/R` (`L1903-L2004`) to start at `z ≥ +0.382 m`** (clearing B4's `Ergo_LeverGuardSpanB_L` `z_max = 0.3737 m` at Combat `±15°` steer by **`+8.3 mm`** and clearing `Ergo_HBColumnHousing_L/R` `z_max = 0.3673 m` by **`+14.7 mm`**!). Shift the rear bay-door hinge (`L1355, L2184`) from `dz = -0.080` (`z = 0.360`) to `dz = -0.045` (`z = 0.395`) and `dz = +0.055` (`z = 0.495`) so both hinges sit strictly inside the trimmed door span and clear `Front_ShockUpperClevis_L` (`z = 0.54`).
  2. **Add a fixed lower cheek fairing** on `JNT_ARMOR_ATTACH` covering the stationary rear ammo-box/guideway flank (`z = 0.242..0.376, |x| = 0.332..0.360, y = 0.600..0.735`) strictly below `y ≤ 0.735 m` and outboard of B4's `Ergo_HBColumnHousing` (`|x|_max = 0.259`) & B6's `AmmoBox` (`|x|_max = 0.329`), so the stowed side silhouette stays seamless while the hinged bay door opens completely free of the handlebars!
  3. **Clear B6's `Guideway_BaseBed` (`|x| ≤ 0.312, y ∈ [0.602, 0.647]`)**: Modify `door_stations` (`L1913-L1999`) so the bay door's bottom wall terminates at **`|x| ≥ 0.322 m`** above `y = 0.594 m` (or stays strictly below `y ≤ 0.595 m` if returning inboard), giving **`≥ 7–10 mm` clearance** around the entire linear rail bed and pillow blocks!
  4. **Clear B2 `SwanNeckSpar_L` at Combat `+15°` steer**: Shorten `BayDoor_FrontCap_L/R` (`L2016-L2051`) to `z ∈ [0.648, 0.654]` (`+6 mm` ahead of stowed cannon `z_max = 0.642 m`) and bevel its lower-inboard edge (`|x| ≥ 0.285` below `y = 0.680` when closed → keeps open cap outboard/rearward of `SwanNeckSpar_L`!). Coordinate with B2/R2 regarding Cruise `+28°` full-bump shock sweep near `z = 0.49..0.54`.

---

#### **P0-5: `JNT_COWL_NOSE` Impales B2 Steering Head, Steering Damper, Upper Clamp, Front Shocks & B1 `SpineFront_SteerHeadCollar_Upper`**
- **Locations**: [`b5_armor_aero.py#L1425-L1715`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L1425-L1715)
- **Exact Collision Evidence**:
  - While `JNT_COWL_NOSE` cleanly clears B2's front tire (`+67.82 mm` Cruise bump; `+182.85 mm` Pursuit bump) and swan-neck swingarm (`+18.60 mm` Cruise `+28°` bump; `+117.38 mm` Pursuit bump), it **violently collides with the steering head, upper triple-clamp, steering damper, and front shocks in ALL 4 modes**:
    - `Front_SteeringHead_BearingCup_Upper` (`y = [0.724, 0.778]`), `Front_Steer_UpperClampCenter` (`y = [0.756, 0.800]`), `Front_Steer_TopStemNut` (`y = [0.774, 0.803]`), `Front_SteeringDamper_Body/ChromeRod/EndPost` (`y = [0.775, 0.808], |x| ≤ 0.094`), and B1's `SpineFront_SteerHeadCollar_Upper` (`y = [0.687, 0.762]`) slide forward with `JNT_SPINE_FRONT_EXTEND` from `z = 0.466..0.565` (Cruise) → `0.506..0.605` (Combat) → `0.566..0.665` (Crab-Strafe) → **`0.606..0.705` (Pursuit)**!
    - Both the shipped `Cowl_Nose_OpticsBulkhead` (`y = [0.756, 0.814], z = [0.520, 0.668]`) + `Cowl_Nose_UpperHood` (`y_min = 0.766`) AND the unbuilt `b5_armor_aero.py` (`Cowl_Nose_OpticsBulkhead` `y = [0.760, 0.812]`, `Cowl_Nose_LowerChinLip` `y = [0.758, 0.772], z = [0.648, 0.708]`, `Light_HeadlampBezel_L/R` `y = [0.766, 0.813], z = [0.646, 0.706]`) occupy that exact volume and pitch **downward `+14°` in Pursuit** (`Δy ≈ -45 mm` at `z = 0.70` → `y_rel ≈ 0.713 m`!):
      - **Cruise (`0°`)**: `17` colliding pairs vs B2 (`196` hits `BearingCup_Upper`, `132` hits `SealRing_Upper`, `120` hits `SteeringHead_Tube`, `80` hits `SteeringDamper_ChromeRod`).
      - **Pursuit (`+14°` cowl, `+0.14 m` front spine)**: **`84` colliding pairs vs B2 + `13` colliding pairs vs B1** (`Light_HeadlampBezel_L/R` × `SpineFront_SteerHeadCollar_Upper` **`312–320` hits**, `Cowl_Nose_OpticsBulkhead` × `BearingCup_Upper` **`332` hits**, `Cowl_Nose_UpperHood` × `SteeringDamper_Body` **`276` hits**).
      - **Combat (`+0.04 m` spine)**: `23` colliding pairs; **Crab-Strafe (`+0.10 m` spine)**: `22` colliding pairs.
      - **Cruise `+28°` Steer + Full Bump**: **`104` colliding pairs** as `Front_Shock_R_HelicalCoil/Barrel/ReservoirCan` swings through the nose cowl (`476–744` hits).
- **Required Fix**:
  1. Redesign `_build_nose_cowl` (`L1425-L1715`) as a **high-bridge stealth brow cowl** sitting cleanly **above the `y = 0.814 m` telescoping steering-damper & upper-clamp ceiling** (plenty of room under `armor_aero.max.y = 0.940 m`!).
  2. Raise `Cowl_Nose_OpticsBulkhead` (`L1537-L1570`), `Cowl_Nose_LowerChinLip` (`L1573-L1606`), `Cowl_Nose_SideCheek_L/R` (`L1611-L1647`), and the dual projector lenses (`L1649-L1715`) so that **even after `+14°` Pursuit downward pitch around `[0, 0.82, 0.52]`**, every nose-cowl vertex stays strictly **`y_pursuit ≥ 0.812 m`** across `z ∈ [0.50, 0.71]` (e.g., set `y_bot_cruise = 0.822 m` at `z = 0.52` rising to **`y_bot_cruise = 0.864 m` at `z = 0.70`** → at `+14°` pitch, `0.864 - (0.70 - 0.52)·sin(14°) = 0.8205 m > 0.8076 m` `Front_SteeringDamper_Body`!), placing compact `R = 0.016 m` predator LED projector pods at `y_cruise = 0.855..0.888 m` (well inside `y_max = 0.940 m`) with the Bat-beak brow peaking at `y = 0.905 m`!
  3. Verify `JNT_COWL_NOSE` clearance at Cruise `±28°` steer + full bump against `Front_Shock_L/R_HelicalCoil` (`y_max = 0.839 m` at `|x| ≥ 0.124 m`) — narrowing the nose cowl to `|x| ≤ 0.098 m` above `z = 0.52` and raising its belly above `y ≥ 0.842 m` eliminates all shock collisions too!

---

#### **P0-6: Fixed Body Armor Interpenetrates B1 Chassis (`36` Pairs), B4 Handlebar Columns (`24` Pairs), B6 Weapon Ammo Boxes (`10` Pairs) & Unbuilt `Armor_DorsalRampFillet` Overlaps 13 B4 Meshes**
- **Locations**: [`b5_armor_aero.py#L367-L542`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L367-L542), [`#L639-L678`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L639-L678), [`#L926-L1010`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L926-L1010), [`#L1062-L1144`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L1062-L1144)
- **Exact Collision Evidence**:
  1. **vs. B1 Chassis (`36` pairs in every mode)**:
     - `Armor_LowerSkirt_L/R` inner wall reaches `|x| = 0.150..0.190` (`L926-L1002`), penetrating **`32.0 mm`** laterally into `Chassis_SideSparPlate_L/R` (`|x| = [0.156, 0.188]`, **`214–216` hits** across `697 mm`), `Chassis_SparRib_0/2/3` (`|x| = [0.187, 0.201]`, **`108–196` hits**), `Chassis_SparLowerTiRail_L/R` (`112–116` hits), and `Chassis_FootpegHangerBracket_L/R` (`124–126` hits).
     - `Armor_FlankShroud_L/R` (`|x|_min = 0.1487`, `L473-L534`) and `Armor_ShoulderSubCowl_L/R` (`|x|_min = 0.1783`, `L439-L462`) cut **`10–16 mm` deep** into `Chassis_SideSparPlate_L/R` (`84–148` hits) and `Chassis_SparUpperTiRail_L/R` (`|x| = [0.187, 0.203]`, `120–154` hits).
     - `Armor_ChinProw` (`L1062-L1126`, inner face `z = 0.490..0.540`) clips B1's `Chassis_FrontProwTiRidge` (`74` hits) & `Chassis_FrontProwLouver_L/R_0` (`24–26` hits; `Chassis_FrontKeelStealthProw` reaches `z = 0.538`).
  2. **vs. B4 Ergonomics Handlebar Columns (`24` pairs in every mode + `13` unbuilt overlaps)**:
     - `Armor_ShoulderShroud_L/R` (`|x| = [0.180, 0.270], y = [0.576, 0.746], z = [0.024, 0.334]`) & `Armor_ShoulderSubCowl_L/R` slice directly through B4's handlebar column assembly (`Ergo_HBColumnHousing_L/R` **`180–182` hits**, `52 × 44 × 46 mm` overlap; `Ergo_HBColumn_LowerRace` `154–158` hits; `Ergo_HBMountStrutDn` `158–162` hits; `Ergo_HBMountDiag` `128` hits; `Ergo_HBKnuckleBoss` `90–98` hits; `Ergo_HBSpindle` `90–96` hits).
     - **Unbuilt `Armor_DorsalRampFillet_L/R`** (`L639-L678`, `z = 0.232..0.340, |x| = 0.128..0.204, y = 0.718..0.822`) directly overlaps **13 B4 meshes** (`Ergo_HBMountStrutUp/Dn/Diag`, `Ergo_HBMountFlange`, `Ergo_HBTuckServo`, `Ergo_HBTuckClevis`, `Ergo_HBColumn_Upper/LowerRace`).
  3. **vs. B6 Fixed Weapons (`10` pairs in every mode)**:
     - `Armor_ShoulderShroud_L/R` & `Light_DiagStrip_Shoulder_L/R_Bezel` cut **`16.8–19.8 mm`** into B6's `AmmoBox_LowerCase_L/R` (`|x| = [0.251, 0.325], y = [0.654, 0.706], z = [0.244, 0.332]`, **`70–72` hits**), `Guideway_RearPillow_L/R` (`42–48` hits), `AmmoBox_Stanchion_In_L/R` (`40–48` hits), and `Guideway_MountFlange_L/R` (`32–34` hits).
- **Required Fix**:
  1. **Keep ALL fixed side armor inner skins strictly outboard of B1's `|x| = 0.204 m` chassis rail envelope** (`Chassis_SparUpper/LowerTiRail` & `SparRib` `|x|_max = 0.203 m`):
     - Move `Armor_LowerSkirt_L/R` inner face (`L926-L1002`) outward to `|x| ≥ 0.206 m` for `z ∈ [-0.145, +0.490]` (tapering inboard only ahead of `z = 0.500` where `Chassis_SideSparPlate` tapers!), and trim `z_min` from `-0.162` to **`-0.145 m`** to clear `Chassis_FootpegHangerBracket`!
     - Move `Armor_FlankShroud_L/R` (`L473-L534`) & `Armor_ShoulderSubCowl_L/R` (`L439-L462`) inner faces outward to `|x| ≥ 0.205 m` below `y = 0.695 m` (only curving inboard above B1's `y_max = 0.695 m` top spar line!).
     - Shift `Armor_ChinProw` (`L1062-L1126`) inner face forward by `+8 mm` (`z_inner ≥ 0.541 m`, `z_outer ≤ 0.558 m` — clearing `Chassis_FrontKeelStealthProw` `z_max = 0.538 m` by `+3 mm` while honoring `z ≤ 0.560 m`!).
  2. **Carve a clean handlebar-column & ammo-box cutout in `Armor_ShoulderShroud_L/R` (`L367-L436`) and `Armor_DorsalRampFillet_L/R` (`L639-L678`)**:
     - Terminate `Armor_ShoulderShroud_L/R` & `Armor_ShoulderSubCowl_L/R` at **`z ≤ 0.236 m`** (leaving `8 mm` clean clearance behind B6's `AmmoBox_LowerCase` `z_min = 0.244 m` AND `42 mm` clear of B4's `Ergo_HBColumnHousing` `z_min = 0.279 m`!).
     - Keep `Armor_DorsalRampFillet_L/R` strictly **inboard of `|x| ≤ 0.136 m`** (between B4's chest pad and B4's `Ergo_HBMountFlange` at `|x| ≥ 0.140 m`, OR sweep it forward only across `z = 0.340..0.380` behind the handlebar struts) so it has ZERO overlap with B4's handlebar mount truss!

---

#### **P0-7: Tail Fairing & Crossbridge Collide With B3 Rear Monoshock & Piggyback Nitrogen Reservoir**
- **Locations**: [`b5_armor_aero.py#L1147-L1254`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L1147-L1254)
- **Exact Collision Evidence**:
  - While the tail fairing clears B3's rear thruster petals at `+24°` open by **`+53.67 mm`** (`+42.6 mm` vertically), it collides with B3's rear monoshock across all 4 modes:
    1. `Armor_TailCrestFin_L` (`x = [+0.056, +0.161]`) & `Armor_TailCrestRidge_L` (`x = [+0.066, +0.094]`) penetrate **`19.0 mm`** laterally into B3's `RSHK_NitrogenReservoir` (`x = [+0.037, +0.075], y = [0.691, 0.768]`, **`60–116` hits** in ALL 4 modes + full bump) and `RSHK_PiggybackBridge` (`46–50` hits in Pursuit/Crab-Strafe).
    2. In **Crab-Strafe** (`JNT_SPINE_REAR_EXTEND = -0.10 m`), `Armor_TailCrossBridge` (`y = [0.651, 0.669], z = [-0.569, -0.543]`) and `Light_Taillight_Center_Bezel` (`z = [-0.569, -0.559]`) collide directly with B3's `RSHK_PreloadActuatorCollar` (`y_min = 0.6582 m`, **`64` hits**) and `RSHK_HelicalCoilSpring` (`y_min = 0.6648 m`, **`32–40` hits**).
    3. In **Pursuit Full Bump** (`-0.11 m`), `Armor_TailCrossBridge` intersects `RSHK_ChromePistonRod` (**`52` hits**).
- **Required Fix**:
  1. Widen the inner face of `Armor_TailCrestFin_L/R` (`L1150-L1192`) from `|x| = 0.056..0.068` to **`|x| ≥ 0.080 m`** (shifting `Armor_TailCrestRidge_L/R` to `|x| = 0.098 m`), giving `+5 mm` clearance outside B3's `RSHK_NitrogenReservoir` (`x_max = 0.075 m`) across all 4 modes!
  2. Lower `Armor_TailCrossBridge` (`L1229-L1240`) and `Light_Taillight_Center` (`L1243-L1254`) from `y = 0.660` to **`y = 0.638 m`** (`height = 0.014 m` → `y ∈ [0.631, 0.645]`), which keeps **`+22.6 mm` clearance above `+24°` open `THR_Petal_0`** (`y_max = 0.6084 m`) AND **`+13.2 mm` clearance below `RSHK_PreloadActuatorCollar` / `HelicalCoilSpring` / `ChromePistonRod`** across Cruise, Pursuit, Crab-Strafe, and Full Bump!

---

### `P1 (MAJOR)` Issues

#### **P1-1: Visual & Silhouette Defects Visible in `docs/renders/armor_aero.png` and `docs/renders/full_assembly_combat.png`**
- **Visual Audit Evidence**:
  - **Buried Headlights (`docs/renders/armor_aero.png`, bottom-right & top-left tiles)**: Both `MAT_EMISSIVE_HEADLIGHT` projector units and DRLs are 100% occluded inside the obsolete `Cowl_Nose_UpperHood` of the stale GLB, leaving the front nose cowl visually dark and featureless.
  - **Floating Lower Fairing (`docs/renders/armor_aero.png`, bottom-left & bottom-right tiles)**: A `22.4 mm` open vertical slot separates the entire radiator intake & lower skirt assembly from the upper shoulder/flank shrouds.
  - **Abrupt Blocky Dorsal Step (`docs/renders/armor_aero.png`, bottom-left tile)**: `Armor_DorsalCoaming_L/R` terminates vertically at `z = 0.340` as a flat box edge above the `10 mm` gap to `Armor_ShoulderShroud_L/R`.
  - **Combat Render Interpenetration (`docs/renders/full_assembly_combat.png`, bottom-right tile)**: The `+72°` opened bay doors visibly collide with B4's handlebar gauntlets/grips.
- **Required Fix**: Resolved together with `P0-1`, `P0-4`, `P0-5`, and `P0-6`: ensure the rebuilt predator-eye dual LED headlamp apertures (`Light_HeadlampBezel`, `Light_HeadlampHalo`, `Light_HeadlampCore`, `Light_HeadlampLens`, `Light_HeadlampDRL`) sit cleanly **unoccluded** in front view, include the structural intake-to-shoulder & intake-to-skirt bridges (`Armor_IntakeUpperBridge`, `Armor_IntakeLowerBridge`, `Armor_FrontSkirtStrut` — verified outboard of `|x| ≥ 0.205 m` to clear B1!), and taper the rear of `Armor_DorsalCoaming_L/R` smoothly without colliding into B4's handlebar mounts.

---

#### **P1-2: Excessive Draw-Call Fragmentation (`299` Separate Meshes) & `272` Degenerate Zero-Area Triangles in `create_faceted_prism`**
- **Locations**: [`b5_armor_aero.py#L156-L213`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L156-L213), [`#L2699-L2775`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L2699-L2775)
- **Evidence**:
  - `armor_aero.glb` exports **`299` separate mesh nodes** (`45,424` tris, average `152` tris/mesh; unbuilt `b5_armor_aero.py` grows this to `~321` meshes), creating ~300 individual WebGL draw calls in React Three Fiber (`BatbikeRig.tsx`).
  - **18 meshes** built via `create_faceted_prism` contain **`272` degenerate zero-area triangles** (`12` each in `BayDoor_HingeArmLink_L/R_Front`, `RadLouver_TrailingLip_L/R`; `16` each in `BayDoor_HingeArmLink_L/R_Rear`, `Cowl_Nose_HingeArm_L/R`, `Hatch_Grapple_HingeArm_L/R`, `RadLouver_FrameRail_L/R_Top/Bot`, `RadLouver_LeadingSpine_L/R`, `RadLouver_SyncBar_L/R`) caused by `BEVEL` clamping on the narrow `chamfer_ratio = 0.18` octagonal bevel flats.
- **Required Fix**:
  1. In `create_faceted_prism` (`L210`), clamp `bevel = min(bevel, min(width, height) * chamfer_ratio * 0.35)` (or set `chamfer_ratio = 0.25` and `angle_limit_deg = 40.0` so the `45°` octagonal chamfers are not double-beveled to zero width!), eliminating all `272` degenerate triangles.
  2. Add a final static mesh-batching pass at the end of `build()` (before export) that applies modifiers cleanly (preserving `BEVEL` + `WEIGHTED_NORMAL` split normals) and joins sibling meshes sharing the same `(parent_joint, material)` while keeping all 9 `JNT_*` and 6 `DATUM_*` Empties intact — cutting draw calls from **`299` → `≤ 45` meshes** (a **6.6× reduction** with zero visual or kinematic change).

---

#### **P1-3: Orphaned `AeroFlap_ActuatorHorn_L/R` & `AeroFlap_ActuatorClevisPin_L/R` With No Driving Linkage**
- **Location**: [`b5_armor_aero.py#L2413-L2438`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b5_armor_aero.py#L2413-L2438)
- **Evidence**: `AeroFlap_ActuatorHorn_L/R` and `AeroFlap_ActuatorClevisPin_L/R` hang beneath `AeroFlap_Wing_L/R` at `(±0.264, 0.636, -0.228)` with **nothing connected to the clevis pin** — while `HingeFixed_AeroServo_L/R` (`L1377-L1387`) already provides direct coaxial rotary servo actuation on `JNT_AERO_FLAP_L/R`.
- **Required Fix**: Either (a) remove the redundant orphaned `AeroFlap_ActuatorHorn_L/R` & `AeroFlap_ActuatorClevisPin_L/R` and show a clean splined torque collar coupling `HingeFixed_AeroServo_L/R` directly into `AeroFlap_HingeBoss_L/R`, **or** (b) add a mechanical push-pull bellcrank/slotted linkage track linking the clevis pin back to a fixed servo housing on `Armor_FlankShroud_L/R`.

---

### `P2 (MINOR)` Polish & Hygiene Notes

1. **Unused Code & Incomplete Self-Audit (`b5_armor_aero.py#L580-L591`, `#L638`, `#L2619-L2691`)**:
   - `coaming_stations[0]` (`L581-L591`) is dead code skipped by `coaming_stations[1:]` at `L632` (and minor comment typo `"Slept"` at `L638`).
   - Expand `_audit_geometry()` (`L2619-L2691`) to assert: (a) `BayDoor_L` clears `z ≥ 0.380` (B4 handlebars) & `Guideway_BaseBed` (`y ∈ [0.602, 0.647], |x| ≤ 0.312`), (b) `Cowl_Nose` stays `y_pursuit ≥ 0.812` over `z ∈ [0.50, 0.71]` (B2 steering head/damper), (c) fixed side armor stays `|x| ≥ 0.205` below `y = 0.695` (B1 chassis), and (d) tail crossbridge clears `y ≤ 0.648` (B3 rear monoshock) & `y ≥ 0.625` (B3 thruster).
2. **Consistent `3–6 mm` Panel Seams (`PLAN.md`)**: `Armor_ShoulderShroud` ↔ `Armor_FlankShroud` already achieves a crisp `6.00 mm` seam; bring the coaming-to-shroud and fixed-cheek-to-bay-door seams into the same `4–6 mm` band.
3. **Contract Hygiene Note (For T2 / R8)**: In `specs/transformation.json`, `state_machine.stages` (`L1845`) and `interlocks` (`L1886, L2204`) still contain older draft prose (`88 deg` bay door, `JNT_COWL_NOSE 75 deg`), whereas the canonical `joints` table (`L1287-L1486`) and `transitions` correctly define `72 deg` bay door and `95 deg` `JNT_GRAPPLE_HATCH`. B5 correctly followed the canonical `joints` table.

---

## Summary of Required Remediation Before Re-Audit

Agent B5 must resolve **all 7 `P0` blockers (`P0-1` through `P0-7`)** and **all 3 `P1` issues (`P1-1` through `P1-3`)**, rebuild `public/models/armor_aero.glb`, `public/models/armor_aero.manifest.json`, and `docs/renders/armor_aero.png`, and verify zero internal and cross-assembly collisions across all 4 static modes (`Cruise`, `Pursuit`, `Combat`, `Crab-Strafe`), 85% interlock checkpoints, full bump (`-0.11 m`), max steering (`±28° / ±18° / ±15°`), and `+42°` air-brake deployment before R5 re-audit.

**FINAL VERDICT: `FAIL (Remediation Required)`**
