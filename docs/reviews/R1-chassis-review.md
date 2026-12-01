# Agent R1 — Independent Chassis & Structural Load-Path Audit Report

- **Reviewer:** Agent R1 (Principal Mechanical & 3D Technical Auditor — Chassis & Structural Load-Path)
- **Target Subsystem:** Agent B1 — Main Chassis, Telescoping Spine & Subframe (`chassis`)
- **Audited Artifacts:**
  - Source Script: [modeling/parts/b1_chassis.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py) (`2,013` lines)
  - Exported Binary & Manifest: [public/models/chassis.glb](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/chassis.glb) (`1,073,632` bytes), [public/models/chassis.manifest.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/chassis.manifest.json) (`391` nodes, `367` meshes, `28,888` verts, `55,972` tris)
  - Canonical Contracts: [specs/datums.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/datums.json) (`v1.1.0`), [specs/transformation.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/transformation.json) (`v1.1.0`)
  - Visual Review Sheet: [docs/renders/chassis.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/chassis.png) (plus assembled context in `docs/renders/full_assembly_*.png`)
- **Audit Verdict:** **`VERDICT: FAIL (Remediation Required)`** — **`5` P0 (BLOCKER)**, **`5` P1 (MAJOR)**, **`4` P2 (MINOR)** findings.

---

## Executive Summary

Agent B1's chassis monocoque demonstrates strong mechanical storytelling and industrial silhouette design: all **3 required `JNT_*` joints** and **21 `DATUM_*` references** match `specs/datums.json` and `specs/transformation.json` to **`0.0000 mm`**, all static Cruise outer envelope constraints (`belly_min_y = 0.192 m`, `lower_keel z = 0.543 m`, `|x| = 0.238 m`, `z_max = 0.611 m`, `z_min = -0.470 m`) pass cleanly, telescoping rail engagement meets the `200 mm` structural minimum at full stroke (`340→200 mm` front, `300→200 mm` rear), and all three spine hydraulic cylinders maintain healthy internal rod overlap (`29.3 mm` front, `33.0 mm` rear) and `stroke/barrel <= 56.4%` at maximum travel.

However, exact triangle-level geometric auditing of `chassis.glb` across `dz_front ∈ [0, +0.14 m]` and `dz_rear ∈ [-0.10, 0 m]` uncovered **five P0 blockers** that violate the 7-point Mechanical Compliance Checklist:
1. **`18` floating hex bolts** (`Chassis_SparBolt_{L,R}_07..15`) sitting `1.00 mm` in thin air off the lower titanium rails and diagonal ribs.
2. **Solid moving-vs-static interpenetration (`8.0 mm`)** between `SpineFront_InnerTiRail` and `Chassis_MidRearSpineDeck` in Cruise (`0.00 m`) and Combat (`+0.04 m`).
3. **Solid moving-vs-static interpenetration (`2.3–6.3 mm`)** between `SpineRear_ShockArchLegMain_{L,R}` and `Chassis_RearGuideCollarTop_{L,R}` / `Chassis_RearCollarBolt_{L,R}_0.524` in Cruise & Combat (`0.00 m`).
4. **Fixed hydraulic return hoses (`Chassis_HydHose_FrontReturn_{L,R}`) slicing `3.53 mm` deep through the moving `ChromeRod`** of both front spine actuators across the entire stroke (`0.00 → +0.14 m`).
5. **Rear telescoping hydraulic clevis, thrust yoke, and straight shock-arch struts intruding into the fixed micro-turbine / thruster plenum envelope** (`z = -0.498..-0.578`, `R = 85–91 mm`) by up to `18 mm` axially and `3.2 mm` radially at `-0.09 / -0.10 m` extension.

Additionally, **five P1 major findings** require remediation: poorly terminated rear hydraulic hoses + zero-embed tangent bolts, zero sliding clearance (`0.00 mm` coplanar clipping) on `SpineFront_RailCarbonInlay_{L,R}`, rear powertrain cavity crowding beneath `DATUM_POWERTRAIN_MOUNT`, **`546` degenerate sliver triangles (`34.8%`)** with visible corner shading streaks on the boolean-cut `Chassis_SideSparPlate_{L,R}`, and **`367` unbatched individual mesh draw calls** (consolidatable to `20` `(parent × material)` batches, `-94.6%`).

---

## 7-Point Mechanical Compliance Checklist Matrix

| # | Compliance Gate | Status | Key Quantitative Evidence |
| :---: | :--- | :---: | :--- |
| **1** | **Physical Anchoring** | **FAIL (`P0`)** | 349/367 meshes connect cleanly to their parent chains (`JNT_CHASSIS_ROOT`, `JNT_SPINE_FRONT_EXTEND`, `JNT_SPINE_REAR_EXTEND`), **but 18 `Chassis_SparBolt_{L,R}_07..15` hex bolts float with a `1.00 mm` air gap** (`[P0-1]`); rear hyd hose endpoints graze `4.06 mm` outside barrel OD (`[P1-1]`). |
| **2** | **Valid Joint Kinematics** | **FAIL (`P0`)** | Exact 3/3 `JNT_*` names, parents, axes, limits, and targets (`0.000 mm` error); nested rail engagement `200 mm` front (`58.8%`) & `200 mm` rear (`66.7%`). **However, 3 internal moving-vs-static mesh interpenetrations** occur during telescoping (`[P0-2]`, `[P0-3]`, `[P0-4]`) plus `0.00 mm` coplanar rail inlay rub (`[P1-2]`). |
| **3** | **Hydraulic & Damper Integrity** | **PASS** *(core cyl)* / **FAIL** *(hose/clevis)* | `ACT_SPINE_FRONT_HYD` (L/R): barrel `248.4 mm`, stroke `140 mm` (`56.4%`), `+79.1 mm` rear-cap margin, **`+29.3 mm` barrel overlap (`+43.3 mm` gland)** at `+0.14 m`. `ACT_SPINE_REAR_HYD`: barrel `192.6 mm`, stroke `100 mm` (`51.9%`), `+59.6 mm` rear-cap margin, **`+33.0 mm` barrel overlap (`+47.0 mm` gland)** at `-0.10 m`. Clevis eye clearances `+1.15..+2.35 mm`, axis err `<= 0.005 mm`. Hose clipping & rear clevis protrusion tracked in `[P0-4]`, `[P0-5]`, `[P1-1]`. |
| **4** | **Datum Accuracy (`<= 1.0 mm`)** | **PASS** | All **3 `JNT_*`** and **21 `DATUM_*`** nodes match `specs/datums.json` and `specs/transformation.json` with **`0.0000 mm` max error** (`0.0000 mm <= 1.0 mm`). |
| **5** | **Envelope & Clearance Compliance** | **FAIL (`P0`)** | Outer bounds PASS: `belly_min_y = 0.1920 m (>= 0.190)`, `z(y<0.48) = 0.5430 m (<= 0.560)`, `|x| = 0.2380 m (<= 0.240)`, `y_max = 0.7623 m (<= 0.800)`, `z_max = 0.6110 m (<= 0.620)`, `z_min = -0.4700 m (>= -0.580)`. **FAIL on internal/rear clearances:** rear telescoping yoke & arch clip fixed thruster plenum/shroud at `-0.10 m` (`[P0-5]`), and lower cross-member/cradle rails/HV cables crowd the powertrain cavity (`[P1-3]`). |
| **6** | **Interface Readiness (B2–B6)** | **CONDITIONAL (`P1`)** | Exact datum mounts for B2 (24° head collars), B3 (rear swingarm clevises, shock tower, motor isolators), B4 (saddle clevises, footpeg hangers), B5 (side spar & tail planes), B6 (weapon outriggers). Gaps/duplications noted for powertrain bay (`[P1-3]`), thruster clearance (`[P0-5]`), and upper B4/B5 stanchions (`[P2-2]`, `[P2-3]`). |
| **7** | **Visual, Shading & Performance** | **FAIL (`P1`)** | Excellent industrial silhouette, PBR contrast, zero inverted faces, `55,972` tris (`1.07 MB`). **FAIL on boolean topology & draw calls:** `Chassis_SideSparPlate_{L,R}` has `546` degenerate sliver tris (`34.8%`) with visible corner shading streaks in `docs/renders/chassis.png` (`[P1-4]`), and `367` unbatched meshes create `367` draw calls + `367` cloned materials in R3F (`[P1-5]`). |

---

## Detailed Quantitative Verification Logs

### A. Joint & Datum Audit (`chassis.manifest.json` vs `specs/*.json`)

| Node Name | Parent (Actual / Spec) | Actual glTF Pos (m) | Spec glTF Pos (m) | Error (mm) | Limits / Targets Match |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `JNT_CHASSIS_ROOT` | `null` / `null` | `[0.0, 0.0, 0.0]` | `[0.0, 0.0, 0.0]` | **`0.0000`** | PASS (`+Y`, `[-0.11, +0.03] m`, Pursuit `-0.055`) |
| `JNT_SPINE_FRONT_EXTEND` | `JNT_CHASSIS_ROOT` / match | `[0.0, 0.56, 0.36]` | `[0.0, 0.56, 0.36]` | **`0.0000`** | PASS (`+Z`, `[0.0, +0.14] m`, Pursuit `+0.14`, Combat `+0.04`, Crab `+0.10`) |
| `JNT_SPINE_REAR_EXTEND` | `JNT_CHASSIS_ROOT` / match | `[0.0, 0.48, -0.36]` | `[0.0, 0.48, -0.36]` | **`0.0000`** | PASS (`+Z`, `[-0.10, 0.0] m`, Pursuit `-0.09`, Crab `-0.10`) |
| **All 21 `DATUM_*` Empties** | Correctly split across root/front/rear | Exact match | Exact match | **`0.0000`** | PASS (`11` root, `5` front, `5` rear) |

### B. Spine Hydraulic & Telescoping Rail Integrity Audit

| Mechanism | Nominal Span / Nested Len | Max Stroke | Stroke / Barrel Ratio | Retracted Rear-Cap Margin | Engagement / Overlap at Max Stroke | Clevis Side Clearance & Axis Err |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Chassis_FrontSpineHyd_L/R` | `420.0 mm` span (`248.4 mm` barrel) | `+140.0 mm` | `56.4%` (`< 75%`) | `+79.1 mm` | **`+29.3 mm`** in barrel (`+43.3 mm` in gland) | Base `+1.15 mm` (`0.005 mm`); Rod `+1.18 mm` (`0.000 mm`) |
| `Chassis_RearSpineHyd` | `330.0 mm` span (`192.6 mm` barrel) | `-100.0 mm` | `51.9%` (`< 75%`) | `+59.6 mm` | **`+33.0 mm`** in barrel (`+47.0 mm` in gland) | Base `+2.35 mm` (`0.000 mm`); Rod `+1.42 mm` (`0.000 mm`) |
| `SpineFront_InnerTiRail` | `340.0 mm` nested (`z = 0.020..0.360`) | `+140.0 mm` | — | — | **`200.0 mm`** (`58.8%` inside guideway) | **FAIL:** `0.0 mm` X-clearance on carbon inlays (`[P1-2]`); clips `MidRearSpineDeck` (`[P0-2]`) |
| `SpineRear_InnerTiRail_L/R` | `300.0 mm` nested (`z = -0.360..-0.060`) | `-100.0 mm` | — | — | **`200.0 mm`** (`66.7%` inside channels) | Bore `x=[0.106,0.156]` vs rail `[0.110,0.146]` (`+4 mm` X); `y=[0.438,0.514]` vs `[0.442,0.510]` (`+4 mm` Y; `+0.5 mm` over detent slots) |

### C. Envelope Audit (All Evaluated Vertices in `chassis.glb`, Including Converted Curve Hoses)

| Constraint | Spec Limit | Measured `chassis.glb` Value | Governing Mesh | Margin | Status |
| :--- | :---: | :---: | :--- | :---: | :---: |
| Belly Ground Clearance (`min_y`) | `>= 0.190 m` | `0.19200 m` | `Chassis_BellySkidStrake_0..4` / `BellySkidPlate` | `+2.0 mm` | **PASS** |
| Lower Keel Protrusion (`max_z` for `y < 0.480`) | `<= 0.560 m` | `0.54300 m` | `Chassis_FrontProwTiRidge` (`y = 0.309`) | `+17.0 mm` | **PASS** |
| Max Width (`|x|`) | `<= 0.240 m` | `0.23800 m` | `Chassis_WeaponRecoilBoss_L/R`, `FootpegAnchorBoss_L/R` | `+2.0 mm` | **PASS** |
| Max Height (`max_y`) | `<= 0.800 m` | `0.76228 m` | `SpineFront_SteerHeadCollar_Upper` | `+37.7 mm` | **PASS** |
| Front Bulkhead (`max_z`, Cruise) | `<= 0.620 m` | `0.61101 m` | `SpineFront_SteerHeadCollar_Lower` | `+9.0 mm` | **PASS** |
| Rear Bulkhead (`min_z`, Cruise / `-0.10 m` Crab) | `>= -0.580 m` | `-0.47000 m` (`-0.57000 m` at Crab) | `SpineRear_SwingarmClevis_L/R_EarBoss` | `+110.0 mm` (`+10.0 mm`) | **PASS** |

---

## Classified Findings & Actionable Remediation Instructions

### `P0 (BLOCKER)` — Must Fix Before Sign-Off

#### `[P0-1]` 18 Floating Perimeter Hex Bolts on Side Spar Lower Rails & Diagonal Ribs (`1.00 mm` Air Gap)
- **Location:** [b1_chassis.py:L446-L475](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L446-L475), [b1_chassis.py:L497-L525](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L497-L525)
- **Evidence:** Exact triangle-to-triangle distance audit on `chassis.glb` identifies **`18` detached single-mesh components**: `Chassis_SparBolt_{L,R}_07` through `Chassis_SparBolt_{L,R}_15`, each floating **`1.00 mm`** clear of its parent surface:
  - `Chassis_SparUpperTiRail_{L,R}` (`x_center = ±0.195`, `x_thickness = 0.016`) has its outer face at `|x| = 0.203 m` → bolts `00..06` at `|x| = 0.202 m` embed `1.0 mm` cleanly.
  - `Chassis_SparLowerTiRail_{L,R}` (`x_center = ±0.194`, `x_thickness = 0.014`) and `Chassis_SparRib_{L,R}_0..3` (`x = ±0.194`, `width_x = 0.014`) have their outer faces at **`|x| = 0.201 m`**, yet bolts `07..15` use the same hardcoded `pos_gltf = (sign * 0.202, by, bz)` with outward normal `(sign, 0, 0)`, detaching them by `1.00 mm`.
- **Actionable Fix:** In `b1_chassis.py` lines 497–525, store `(bz, by, x_seat)` per bolt (or branch `x_seat = 0.202 if b_i < 7 else 0.200`) so lower-rail bolts (`07..12`) and rib bolts (`13..15`) start at `sign * 0.200` (`1.0 mm` cleanly seated into the `|x| = 0.201` outer face).

#### `[P0-2]` `SpineFront_InnerTiRail` Clips `Chassis_MidRearSpineDeck` by `8.0 mm` in Cruise (`dz = 0.00 m`) and `5.0 mm` in Combat (`dz = +0.04 m`)
- **Location:** [b1_chassis.py:L659-L678](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L659-L678), [b1_chassis.py:L1529-L1542](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1529-L1542)
- **Evidence:** Exact triangle-triangle collision check confirms solid interpenetration between `SpineFront_InnerTiRail` (`JNT_SPINE_FRONT_EXTEND`: `x ∈ [-0.048, +0.048]`, `y ∈ [0.509, 0.611]`, `z ∈ [0.020, 0.462]`) and `Chassis_MidRearSpineDeck` (`JNT_CHASSIS_ROOT`: `x ∈ [-0.0875, +0.0875]`). The bottom edge of `deck_profile_zy` interpolates linearly from `(-0.080, 0.588)` to `(+0.080, 0.612)`, placing the fixed deck underside at **`y = 0.6030 m` at `z = 0.020 m`** (`8.00 mm` inside the moving rail) and **`y = 0.6060 m` at `z = 0.040 m`** (`5.00 mm` inside the rail in Combat mode).
- **Actionable Fix:** Update `deck_profile_zy` (lines 659–668) so the underside stays strictly at or above `y = 0.617 m` (flush with `Chassis_SpineFrontTopChord`'s underside `y = 0.617 m`) for all `z >= 0.000` — e.g., replace lines 663–665 with `(0.080, 0.635), (0.080, 0.618), (0.000, 0.617), (-0.080, 0.588)` — creating a guaranteed `>= 6.0 mm` vertical clearance above `SpineFront_InnerTiRail` (`y_max = 0.611 m`) across all modes.

#### `[P0-3]` `SpineRear_ShockArchLegMain_{L,R}` Clips `Chassis_RearGuideCollarTop_{L,R}` and `Chassis_RearCollarBolt_{L,R}_0.524` at Cruise/Combat (`dz = 0.00 m`)
- **Location:** [b1_chassis.py:L898-L925](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L898-L925), [b1_chassis.py:L1800-L1811](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1800-L1811)
- **Evidence:** Exact triangle-triangle collision check confirms solid interpenetration at `dz = 0.00 m`: `Chassis_RearGuideCollarTop_{L,R}` terminates at `z = -0.374 m` (`y ∈ [0.514, 0.534]`) with `Chassis_RearCollarBolt_{L,R}_0.524` protruding to `z = -0.378 m`. `SpineRear_ShockArchLegMain_{L,R}` (`thickness_n = 0.042 m`, `±21 mm` in Z) runs from `(±0.128, 0.502, -0.395)` to `(±0.048, 0.646, -0.380)`, placing its forward face at **`z = -0.3717 m`** at `y = 0.524 m` (`z_max = -0.3584 m`) — penetrating **`2.3 mm`** into the fixed titanium wiper collar and **`6.3 mm`** straight through both upper rear collar bolts!
- **Actionable Fix:**
  1. Shift `Chassis_RearGuideCollarTop_{L,R}` and `Chassis_RearGuideCollarBot_{L,R}` centers (lines 900, 909) forward to `rear_z_exit + 0.008` (`z = -0.352`, rear face at `z = -0.366`, recessed bolts at `z = -0.365 → -0.369`), AND
  2. Anchor `SpineRear_ShockArchLegMain_{L,R}` (lines 1803–1806) starting at `(sign * 0.128, 0.502, -0.406)` with `thickness_n = 0.030` (forward face `<= -0.391 m` at the collar height `y = 0.524`), giving `>= 22 mm` clearance at Cruise (`dz = 0.00 m`).

#### `[P0-4]` Fixed Front Hydraulic Return Hoses (`Chassis_HydHose_FrontReturn_{L,R}`) Slice `3.53 mm` Through Moving `ChromeRod` Across Entire Stroke
- **Location:** [b1_chassis.py:L1423-L1436](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1423-L1436)
- **Evidence:** Exact triangle-triangle collision check confirms `Chassis_HydHose_FrontReturn_{L,R}` (`JNT_CHASSIS_ROOT`) intersects `Chassis_FrontSpineHyd_{L,R}_ChromeRod` (`JNT_SPINE_FRONT_EXTEND`) at **every** stroke position (`dz = 0.00, 0.04, 0.10, 0.14 m`). The final waypoint `(sign * 0.095, 0.556, 0.268)` (`radius = 0.0048 m`) sits at radial distance `10.77 mm` from the hydraulic axis `(±0.085, 0.560)`, placing the hose inner surface at `10.77 - 4.80 = 5.97 mm < 9.50 mm` (`rod_radius`) — **`3.53 mm` inside the sliding chrome piston rod**.
- **Actionable Fix:** Move the final waypoint on line 1430 outward to **`(sign * 0.103, 0.558, 0.268)`** (radial distance `18.1 mm` from cylinder axis → hose inner wall at `13.3 mm`, cleanly outside `rod_radius = 9.5 mm` by `+3.8 mm` and terminating on the outer wall of `GlandCollar` `R = 18.8 mm` / `Barrel` `R = 16.5 mm`). Add a compact copper AN-6 elbow port fitting on the barrel exterior at `(sign * 0.101, 0.558, 0.268)`.

#### `[P0-5]` Rear Telescoping Hydraulic Rod Clevis, Thrust Yoke & Straight Shock-Arch Struts Interpenetrate Fixed Micro-Turbine / Thruster Plenum at `-0.09 / -0.10 m` Extension
- **Location:** [b1_chassis.py:L1800-L1836](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1800-L1836), [b1_chassis.py:L1876-L1891](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1876-L1891)
- **Evidence:** Exact triangle-triangle collision and edge-to-axis radial clearance checks against the `R = 85 mm` thruster nozzle duct (`DATUM_THRUSTER_NOZZLE = [0.0, 0.52, -0.64]`, B3's fixed `PT_TurbinePlenumEndCap` at `z = -0.498..-0.508`, `PT_MicroTurbine_PlenumCore` at `z = -0.505..-0.578`, `PT_TurbineArmorShroud` `R = 91 mm` at `z = -0.512..-0.572`):
  1. `SpineRear_HydRodClevis` specifies `arm_dir_gltf = (0.0, 0.0, -1.0)` with `arm_length = 0.026 m` → `EarWeb` reaches `z = -0.416 m` at Cruise, sliding to **`z = -0.516 m`** at `-0.10 m` Crab-Strafe extension on the exact thruster centerline `(0, 0.52)`, punching **`18 mm` deep** through `PT_TurbinePlenumEndCap` into `PT_MicroTurbine_PlenumCore`.
  2. `SpineRear_HydThrustArm_{L,R}` slides to **`z = [-0.509, -0.476]`** at `-0.10 m` (`r_min = 20.4 mm`), intersecting `PT_TurbinePlenumEndCap` (`10 mm`) and `PT_MicroTurbine_PlenumCore` (`4 mm`).
  3. Despite line 1723 claiming *"Arched portal bridge clearing the central thruster duct (R=0.085 m at y=0.52)"*, both `SpineRear_ShockArchLegMain_{L,R}` and `SpineRear_ShockArchStrutRear_{L,R}` are **straight** diagonal prisms whose mid-span inner edges dip to **`r_min = 88.2 mm` and `87.8 mm`** from `(0, 0.52)` — leaving only `2.8 mm` margin to the `85 mm` duct and **slicing `3.2 mm` radially (`47 mm` axially) into `PT_TurbineArmorShroud` (`R = 91 mm`)** when extended to `z = -0.559 m`!
- **Actionable Fix:**
  1. On `SpineRear_HydRodClevis` (line 1881), stop rearward `EarWeb` protrusion beyond `z = -0.396 m` (change `arm_dir_gltf` to `(0.0, 1.0, 0.0)` with `arm_length = 0.014` or tie laterally into a compact cross-beam centered at `z = -0.386`), and slim/shift `SpineRear_HydThrustArm_{L,R}` (lines 1826–1836) to `z = -0.385 → -0.392` with `thickness_n = 0.016` so at `-0.10 m` extension all central yoke hardware terminates at **`z >= -0.494 m`** (`+4 mm` clear ahead of `PT_TurbinePlenumEndCap` at `-0.498 m`).
  2. Convert `SpineRear_ShockArchLegMain_{L,R}` and `SpineRear_ShockArchStrutRear_{L,R}` into true two-segment **high-arch portal knees** (e.g., rising outside `|x| >= 0.125` up to `y = 0.615`, then turning inward to `(±0.048, 0.646)`), raising exact edge `r_min` from `87.8 mm` to **`>= 112 mm`** (`+21 mm` radial clearance outside the `91 mm` turbine shroud).

---

### `P1 (MAJOR)` — Significant Engineering, Shading & Performance Issues

#### `[P1-1]` Rear Hydraulic Hose Endpoints (`Chassis_HydHose_Rear_{L,R}`) Miss Rear Barrel OD + 24 Tangent-Only Zero-Embed Bolts
- **Location:** [b1_chassis.py:L1438-L1450](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1438-L1450) (hoses); [L637](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L637), [L746](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L746), [L784](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L784), [L918](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L918), [L1705](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1705), [L1867](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1867) (bolts)
- **Evidence:**
  - `Chassis_HydHose_Rear_{L,R}` terminates at `(±0.022, 0.525, -0.238)` (`r = 0.0048 m`), which is `22.56 mm` radially from `Chassis_RearSpineHyd_Barrel`'s centerline `(0, 0.520)` — **`4.06 mm` outside the `18.5 mm` barrel OD**, leaving the flat end-cap exposed in open air with only a `0.74 mm` tangential side graze and no port fitting.
  - Four `Chassis_RearCollarBolt` meshes sit at exact `0.00 mm` tangency (`z = -0.374`) where bevel rounding disconnects them at `0.4 mm` exact surface contact; 20 other bolts (`FrontCollarBolt` ×4, `SaddleFrontBolt` ×4, `SaddleRearBolt` ×4, `HeadPinchBolt` ×4, `ShockCrownBolt` ×2, plus `RearCollarBolt` ×4) also sit at exact `0.00 mm` tangency instead of the `1.0 mm` embedment used on `WeaponMountBolt` / `FootpegBolt`.
- **Actionable Fix:** Terminate `Chassis_HydHose_Rear_{L,R}` at `(sign * 0.017, 0.524, -0.238)` into twin copper AN-6 port fittings mounted on `Chassis_RearSpineHyd_Barrel` (staying clear of `rod_radius = 10.8 mm`: `17.5 - 4.8 = 12.7 mm > 10.8 mm`), and offset all 24 tangent-only bolts inward by `0.001 m` along `-normal_gltf`.

#### `[P1-2]` `SpineFront_RailCarbonInlay_{L,R}` Has `0.00 mm` Running Clearance (Coplanar Z-Fighting) Against Guideway Walls & Collar
- **Location:** [b1_chassis.py:L560-L569](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L560-L569), [L604-L613](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L604-L613), [L1545-L1554](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1545-L1554)
- **Evidence:** `SpineFront_RailCarbonInlay_{L,R}` (`center_x = ±0.048`, `size_x = 0.004`) spans `|x| = 0.0460..0.0500 m`, identically coplanar with the inner guideway wall (`Chassis_SpineFrontGuideWall_{L,R}` inner face `|x| = 0.0500 m`) and front wiper collar (`Chassis_FrontGuideCollar_Side_{L,R}` inner face `|x| = 0.0500 m`). Exact triangle intersection triggers across the entire `0.00 → +0.14 m` stroke, risking WebGL Z-fighting during telescoping.
- **Actionable Fix:** Recess `SpineFront_RailCarbonInlay_{L,R}` (lines 1548–1549) to `size_gltf=(0.0030, 0.056, 0.365)` and `center_gltf=(sign * 0.0468, cy, 0.225)` (`|x|_max = 0.0483 m`), establishing a realistic `1.7 mm` linear-bearing sliding clearance inside the `|x| = 0.0500 m` guide walls.

#### `[P1-3]` Rear Powertrain Bay Internal Obstructions Around `DATUM_POWERTRAIN_MOUNT` (`[0.0, 0.38, -0.14]`)
- **Location:** [b1_chassis.py:L1066-L1082](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1066-L1082), [L1234-L1242](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1234-L1242), [L1451-L1464](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1451-L1464)
- **Evidence:** Directly beneath and around `DATUM_POWERTRAIN_MOUNT = [0.0, 0.38, -0.14]`:
  - `Chassis_LowerCrossMember_2` (`z = -0.159..-0.121`, `y = 0.222..0.250`) cuts directly across the lower stator/sump centerline, leaving only `130 mm` vertical radius beneath the motor axis (`0.380 - 0.250`) and directly colliding with B3's `PT_AxialFlux_StatorCore` (`y_min = 0.228`), `PT_StatorCoolingFins` (`y_min = 0.216`), and `PT_LowerCoolantSump` (`y = 0.220..0.264`).
  - `Chassis_PowertrainCradleRail_{L,R}` (`|x| = 0.096..0.120`, `y = 0.238..0.266`) and `Chassis_HVPowerCable_{L,R}` (`|x| = 0.092..0.138`, `y = 0.357..0.454`) encroach inside the `|x| <= 0.125 m` stator/inverter bay, generating extensive overlaps with B3's stator core, end bells, and SiC inverter block.
- **Actionable Fix:**
  1. Drop `Chassis_LowerCrossMember_2` into the skid-plate plane (`center_y = 0.208`, `height = 0.016`, `y = 0.200..0.216`) or relocate it aft of the stator (`z = -0.340`), freeing vertical clearance down to `y = 0.218 m`.
  2. Shift `Chassis_PowertrainCradleRail_{L,R}` outboard against the side-spar inner walls (`center_x = sign * 0.142`, `width_x = 0.022`, `|x| = 0.131..0.153`) to leave a clear `262 mm` interior motor bay width.
  3. Route `Chassis_HVPowerCable_{L,R}` tightly along the inner side-spar wall (`|x| = 0.144..0.148`) instead of dipping inward to `|x| = 0.098..0.125`.

#### `[P1-4]` Boolean-Cut Side Spar Plates (`Chassis_SideSparPlate_{L,R}`) Contain `546` Degenerate Sliver Triangles (`34.8%`) & Visible Shading Streaks
- **Location:** [b1_chassis.py:L383-L410](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L383-L410)
- **Visual & Geometric Evidence:**
  - In [docs/renders/chassis.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/chassis.png) (bottom-left Side Ortho and top-left Hero 3/4), dark diagonal smooth-shading streaks and subtle pinching artifacts radiate across the flat carbon face of `Chassis_SideSparPlate_L` between the CNC boolean lightening windows.
  - Exact mesh topology inspection of `chassis.glb` confirms **every single degenerate triangle in the entire file** comes from these two boolean plates: `Chassis_SideSparPlate_L` and `_R` each have **`273` zero-area/sliver triangles (`area < 1e-8 m²`) out of `784` tris (`34.8%`)** (`546` total), with vertex-to-face normal deviations down to **`dot = 0.000` (`90°` distortion)**. (All other 365 meshes have `0` degenerate tris and `0` normal mismatches!)
- **Actionable Fix:** Immediately after the 4 `boolean_cut()` calls (line 406) and before `finish_hard_surface()` (line 409), clean the BMesh via `bmesh.ops.remove_doubles(bm, dist=1e-4)` + `bmesh.ops.dissolve_degenerate(bm, dist=1e-4)` + planar `bmesh.ops.triangulate` / limited dissolve (angle `1°`) so pocket-to-perimeter bridges are clean, non-sliver faces. Then apply `Bevel` (`width=0.0020`, `segments=2`, `miter_outer='MITER_ARC'`, `use_clamp_overlap=True`) + `WeightedNormal` (`mode='FACE_AREA'`, `weight=100`, `keep_sharp=True`) and verify `tiny_tris == 0` and `min_n_dot >= 0.85` on the exported GLB.

#### `[P1-5]` Excessive Unbatched Mesh / Draw-Call Count (`367` Separate Meshes → `734` Shadow+Main Draw Calls & `367` Material Clones)
- **Location:** [b1_chassis.py:L1977-L2009](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b1_chassis.py#L1977-L2009)
- **Evidence:** `chassis.manifest.json` exports **`367` individual mesh objects**, including **`82` standalone single hex-bolt meshes**, **`24` standalone heat-sink fin meshes**, **`45` separate clevis ear/web/pin meshes**, and **`25` separate battery block/band/terminal meshes**. Verified in [src/components/BatbikeRig.tsx:L224-L250](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L224-L250), Three.js enables `castShadow` + `receiveShadow` and clones a unique `MeshStandardMaterial` on **every** mesh (`367` cloned materials and up to `734` main+shadow draw calls for the chassis alone; `1,865` meshes across all 6 parts).
- **Consolidation Analysis:** All 367 meshes belong to only **3 rigid kinematic parents** (`JNT_CHASSIS_ROOT`, `JNT_SPINE_FRONT_EXTEND`, `JNT_SPINE_REAR_EXTEND`) and **10 PBR materials**, forming exactly **`20` `(parent × material)` combinations** (`-94.6%` draw-call reduction with zero kinematic or visual change!).
- **Actionable Fix:** Add a static mesh-batching pass at the end of `build()` (before `export_part_glb_and_manifest()`) that converts evaluated modifiers cleanly (baking `BEVEL` + `WEIGHTED_NORMAL` custom split normals) and joins non-moving sub-meshes grouped by `(parent, material)` (or by semantic sub-assembly × material, targeting **`<= 30` meshes total** while preserving all `JNT_*` and `DATUM_*` empties untouched).

---

### `P2 (MINOR)` — Polish & Cross-Assembly Refinement Notes

1. **`[P2-1]` Rear Diffuser Tail Silhouette Gusset:** In [docs/renders/chassis.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/chassis.png) (bottom-left Side Ortho), the aft tip of `Chassis_BellySkidPlate` (`z = -0.467`) projects slightly behind `Chassis_RearDiffuserCheek` (`z = -0.462`), creating a sharp thin lower-right notch. Closing the tail bevel flush with `Chassis_RearDiffuserCheek` will tighten the rear diffuser silhouette.
2. **`[P2-2]` Front Steering-Head Gusset Coordination with B2:** `SpineFront_HeadCollarRearBridge` (`z = 0.466..0.529`) and `SpineFront_HeadGusset{Lower,Upper}` overlap spatially with B2's `Front_SteeringHead_GussetWeb_L/R` (`z = 0.476..0.577`). Both parts follow `DATUM_STEERING_HEAD_TOP/BOT`, but widening B1's twin gusset spacing slightly outboard (`|x| = 0.044..0.056` vs B2's `0.025..0.038`) will let them nest cleanly without coplanar overlaps during Phase 4 integration.
3. **`[P2-3]` Upper Mounting Bosses for B4 Handlebars & B5 Aero Flaps:** At `z = 0.30`, `Chassis_SideSparPlate` tops out at `y ≈ 0.649 m` (`45 mm` below B4's `Ergo_HBMountFlange_L/R` at `y = 0.694..0.762`), and at `z = -0.18` sits `17–26 mm` inboard of B5's `HingeFixed_AeroFlap` (`|x| = 0.220..0.258`). Adding lightweight CNC top-rail mounting lugs within `|x| <= 0.24, y <= 0.80` will complete the visual load-path continuity for B4/B5.
4. **`[P2-4]` Rear Swingarm Pivot Cap Bolt Embedment:** `SpineRear_PivotCapBolt_{L,R}` (`pos = ±0.203`) embeds `5 mm` inside the `PivotPin` (`±0.208`), burying its hex head inside the pin cylinder. Moving `pos_gltf` to `(sign * 0.207, p_sw[1], p_sw[2])` seats the hex cap bolt cleanly (`1 mm` embedded) on the end face of the pivot pin.

---

## Final Verdict

**`VERDICT: FAIL (Remediation Required)`**

Agent B1 must resolve all **5 `P0 (BLOCKER)`** items (`[P0-1]`–`[P0-5]`) and all **5 `P1 (MAJOR)`** items (`[P1-1]`–`[P1-5]`), rebuild `public/models/chassis.glb`, `chassis.manifest.json`, and `docs/renders/chassis.png`, and resubmit for R1 re-verification.
