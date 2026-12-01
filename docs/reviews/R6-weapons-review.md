# Agent R6 — Independent Audit Report: Tactical Weapons & Micro-Grapple Pod (`B6`)

**Reviewer**: Agent R6 (Independent Tactical Weapons & Micro-Grapple Pod Reviewer)  
**Target Subsystem**: `weapons` (`modeling/parts/b6_weapons.py` → `public/models/weapons.glb`)  
**Audited Artifacts**:
- [specs/datums.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/datums.json) & [specs/transformation.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/transformation.json)
- [modeling/parts/b6_weapons.py](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py) (2,497 lines)
- [public/models/weapons.manifest.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/weapons.manifest.json) (`366` meshes, `40,916` verts, `80,504` tris, `1,350.0 KB`)
- [public/models/weapons.glb](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/weapons.glb) (exact vertex/triangle/topology verification against `chassis.glb`, `front_assembly.glb`, `ergonomics.glb`, `armor_aero.glb`)
- [docs/renders/weapons.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/weapons.png) & [docs/renders/full_assembly_combat.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_combat.png)

---

## Executive Verdict

> **VERDICT: `FAIL (Remediation Required)`**  
> **Findings Summary**: **`9` P0 (BLOCKER)** · **`3` P1 (MAJOR)** · **`3` P2 (MINOR)**

Agent B6 delivered **excellent visual/industrial aesthetics, zero-error joint/datum alignment (`0.0000 mm` across all 13 `JNT_*` pivots), and clean PBR shading** with zero inverted meshes or normal artifacts. However, exact 3D geometric, kinematic, and cross-assembly triangle-intersection auditing reveals **critical P0 mechanical blockers**:

1. **All three sub-assemblies float detached from `B1` chassis** (`+10.4 mm` air gap on L/R cannon rails; `+47.3 mm` air gap under the central grapple well).
2. **Grapple elevator disengages & floats at `+0.085 m` stroke** (ACME lift screw pulls `45 mm` completely out of its drive nut; rigid scissor struts hover `4.5 mm` above the top of the base well).
3. **Cannon linear rail crashes straight through its own front pillow block during `+0.22 m` deployment** (gliders, slide beam, bushing block, sleeves, and front ball-nut penetrate `Guideway_FrontPillow` by `5.5–18.0 mm`, while `FwdGlider` overhangs `55–101 mm` past the rail in mid-air).
4. **Cannon recoil (`-0.055 m`) & gimbal (`±12°` pitch / `-6°..+15°` yaw) cause severe self-interpenetration** (`Recoil_BarrelYokeRing` and `YokeStruts` crash `7.0–8.6 mm` into the cooling jacket front ring; `Cannon_Barrel40mm` punches `8.3 mm` out the bottom of the breech and slices through `Gimbal_PitchPin`, `YokeCrossbar`, `YawTurntable`, and `Carriage_SlideBeam`; `Recoil_ChromeRod` clips through `Breech_ArmorHood` and `EjectDeflector`; `Breech_HydLine` passes through the gimbal trunnion).
5. **Stowed grapple pod punches `21.4 mm` straight into `B2`'s steering head stem & upper triple clamp** in Cruise mode (`z_max = 0.488 m` vs steering head rear face `z ≈ 0.454 m`).
6. **Stowed cannon guideways & rear ammo boxes clip `B5` closed bay doors (`2–4.5 mm`), `B5` shoulder shrouds (`16–21 mm`), and `B4` handlebar columns (`5–8 mm`)**.
7. **Deployed cannons smash into `B2`'s front tire (`-28.3 mm` neutral gimbal / `-43.0 mm` worst gimbal) and front swingarm (`-102.8 mm`) at Combat max steer (`±15°`)**.
8. **`b6_weapons.py` breaks `npm run build:models` (`modeling/build_all.py`)** because it exposes neither `build_and_export()` nor `main()`, and `build()` returns a `dict` instead of `bpy.types.Object`.

---

## 7-Point Mechanical Compliance Checklist Scorecard

| # | Compliance Gate | Status | Key Verification Metrics |
| :-: | :--- | :---: | :--- |
| 1 | **Physical Anchoring & Load Path** | **FAIL (P0)** | Left/Right rails float `+10.36 mm` outside `B1` (`Chassis_WeaponMountPlate_L/R`); GrappleWell floats `+47.32 mm` above `B1` fixed chassis; Grapple scissor struts float `+5.0 mm` stowed & `+4.5 mm` above well rim deployed. |
| 2 | **Valid Joint Kinematics (13 `JNT_*` Pivots)** | **PASS*** | All 13 `JNT_*` nodes present with `0.0000 mm` position error, exact parents, types, axes, limits, targets, and identity rest rotations. *(Build entrypoint breaks `build_all.py` → tracked as P0-8.)* |
| 3 | **Rail, Recoil & Scissor-Lift Integrity** | **FAIL (P0)** | Rail `+0.22 m` crashes `5.5–18.0 mm` into `Guideway_FrontPillow`; Recoil `-0.055 m` crashes `7.0–8.6 mm` into `Barrel_JacketFrontRing` and punches `8.3 mm` below breech; Grapple ACME screw exits drive nut by `45.0 mm` and guide posts retain only `2.0 mm` overlap at `+0.085 m`. |
| 4 | **Datum Accuracy (`≤ 1.0 mm`)** | **PASS** | `DATUM_WEAPON_BAY_MOUNT_L/R` and `DATUM_GRAPPLE_MOUNT` exact at `0.0000 mm` error. |
| 5 | **Zero Interpenetration (4 Modes & Transitions)** | **FAIL (P0)** | Cruise stowed clips `B2` steering head (`27` pairs, up to `21.4 mm`), `B5` bay door lip & shoulder shroud (`16` pairs, up to `21.0 mm`), `B4` HB column (`4` pairs, up to `8.0 mm`); Combat `+15°` steer clips `B2` front tire (`-28.3` to `-43.0 mm`) & swingarm (`-102.8 mm`); Optics shrouds clip `SideBracket` (`-3.2 mm` at `+45°`). *(Pass: `B5` open bay doors at `72°`/`61.2°`, `B5` open grapple hatch at `95°`/`80.8°`, Pursuit cowl, Crab-Strafe `90°` hub-pivot.)* |
| 6 | **Ground Contact Consistency (`y = 0.000 ± 0.002 m`)** | **N/A (PASS)** | Subsystem resides strictly in `y ∈ [0.602, 0.821] m` stowed (`[0.602, 0.906] m` deployed), clear of ground & belly pan. |
| 7 | **Visual, Shading & Draw-Call Quality** | **FAIL (P1)** | Visual detail, silhouette, PBR materials, and normals (`0` bad normals, `0` inverted meshes) are excellent; however, ammo chute severs by `218 mm` on deploy (P1), `366` draw calls are overly fragmented (`87` standalone fasteners, P1), and `Barrel_CoolingJacket_L/R` contain `256` bevel-clamped micro-sliver tris (P2). |

---

## Detailed Joint & Datum Verification Matrix (All 13 `JNT_*` Nodes)

All 13 canonical weapons joints in [weapons.manifest.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/weapons.manifest.json) and [weapons.glb](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/weapons.glb) were cross-checked against [specs/transformation.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/transformation.json):

| Joint Name | Parent (Actual = Spec) | World Pos (glTF, m) | Pos Error | Type & Axis | Limits | Combat Target | Meshes / Tris |
| :--- | :--- | :--- | :---: | :--- | :---: | :---: | :---: |
| `JNT_WEAPONS_ATTACH` | `null` *(bound to `JNT_CHASSIS_ROOT`)* | `[0.00, 0.46, 0.00]` | `0.0000 mm` | `fixed_mount` `[0,0,1]` | `0..0 m` | `0.0` | `133` / `25,508` |
| `JNT_CANNON_RAIL_L` | `JNT_WEAPONS_ATTACH` | `[+0.28, 0.68, 0.46]` | `0.0000 mm` | `prismatic` `[0,0,1]` | `0..+0.22 m` | `+0.22` | `16` / `2,352` |
| `JNT_CANNON_RAIL_R` | `JNT_WEAPONS_ATTACH` | `[-0.28, 0.68, 0.46]` | `0.0000 mm` | `prismatic` `[0,0,1]` | `0..+0.22 m` | `+0.22` | `16` / `2,352` |
| `JNT_CANNON_YAW_L` | `JNT_CANNON_RAIL_L` | `[+0.28, 0.68, 0.46]` | `0.0000 mm` | `revolute` `[0,1,0]` | `-6..+15°` | `0.0°` | `12` / `1,912` |
| `JNT_CANNON_YAW_R` | `JNT_CANNON_RAIL_R` | `[-0.28, 0.68, 0.46]` | `0.0000 mm` | `revolute` `[0,1,0]` | `-15..+6°` | `0.0°` | `12` / `1,912` |
| `JNT_CANNON_PITCH_L` | `JNT_CANNON_YAW_L` | `[+0.28, 0.68, 0.46]` | `0.0000 mm` | `revolute` `[1,0,0]` | `-12..+12°` | `0.0°` | `38` / `8,776` |
| `JNT_CANNON_PITCH_R` | `JNT_CANNON_YAW_R` | `[-0.28, 0.68, 0.46]` | `0.0000 mm` | `revolute` `[1,0,0]` | `-12..+12°` | `0.0°` | `38` / `8,776` |
| `JNT_CANNON_RECOIL_L` | `JNT_CANNON_PITCH_L` | `[+0.28, 0.68, 0.54]` | `0.0000 mm` | `prismatic` `[0,0,1]` | `-0.055..0 m` | `0.0` | `23` / `6,192` |
| `JNT_CANNON_RECOIL_R` | `JNT_CANNON_PITCH_R` | `[-0.28, 0.68, 0.54]` | `0.0000 mm` | `prismatic` `[0,0,1]` | `-0.055..0 m` | `0.0` | `23` / `6,192` |
| `JNT_GRAPPLE_ELEVATE` | `JNT_WEAPONS_ATTACH` | `[0.00, 0.79, 0.42]` | `0.0000 mm` | `prismatic` `[0,1,0]` | `0..+0.085 m` | `+0.085` | `32` / `10,456` |
| `JNT_OPTICS_SHROUD_L` | `JNT_GRAPPLE_ELEVATE` | `[+0.055, 0.79, 0.42]` | `0.0000 mm` | `revolute` `[0,0,-1]` | `0..+48°` | `+45.0°` | `3` / `596` |
| `JNT_OPTICS_SHROUD_R` | `JNT_GRAPPLE_ELEVATE` | `[-0.055, 0.79, 0.42]` | `0.0000 mm` | `revolute` `[0,0,+1]` | `0..+48°` | `+45.0°` | `3` / `596` |
| `JNT_OPTICS_TURRET_YAW` | `JNT_GRAPPLE_ELEVATE` | `[0.00, 0.815, 0.42]` | `0.0000 mm` | `revolute` `[0,1,0]` | `-45..+45°` | `0.0°` | `17` / `4,884` |

**Datums Checked**: `DATUM_WEAPON_BAY_MOUNT_L` (`[0.28, 0.68, 0.46]`), `DATUM_WEAPON_BAY_MOUNT_R` (`[-0.28, 0.68, 0.46]`), `DATUM_GRAPPLE_MOUNT` (`[0.0, 0.79, 0.42]`) — all **`0.0000 mm` error**.

---

## Findings & Actionable Line-Level Remediation Instructions

### P0 (BLOCKER) Findings

#### `P0-1`: Zero Physical Anchoring — Both Cannon Guideways and the Central Grapple Base Well Float Detached from `B1` Chassis
- **Evidence**:
  - **L/R Cannon Guideways** ([b6_weapons.py#L766-L785](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L766-L785)): `Guideway_MountFlange_L/R` sits at `|x| ∈ [0.24675, 0.25125]`, `y ∈ [0.606, 0.642]`, `z ∈ [0.262, 0.582]` (`Guideway_MountBolt` tips at `|x| = 0.2455`). In `chassis.glb` (`b1_chassis.py:1278-1318`), `Chassis_WeaponMountPlate_L/R` outer face is at `|x| = 0.2360` (`y ∈ [0.636, 0.724]`, `z ∈ [0.382, 0.528]`), with recoil boss outer face at `|x| = 0.2380` (`y = 0.680, z = 0.460`). Minimum 3D distance to `B1` is a **`+10.36 mm` air gap** (`+10.75 mm` flange-to-plate), and the flange sits almost entirely below `B1`'s mount plate in `Y`.
  - **Central Grapple Base Well** ([b6_weapons.py#L1623-L1727](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1623-L1727)): `GrappleWell_Floor` (`y ∈ [0.692, 0.701]`, `|x| ≤ 0.062`, `z ∈ [0.364, 0.458]`) hovers **`+47.32 mm` above** `B1`'s closest fixed structure (`Chassis_FrontBulkheadBridge_L/R`, `y_max = 0.645`) and **`+52.00 mm` above** `Chassis_FrontGuideCollar_Top` (`y_max = 0.640`). It makes zero physical contact with ANY other assembly (`chassis` fixed `+47.3 mm`, `front_assembly` `+7.6 mm`, `armor_aero` `+15.5 mm`, `ergonomics` `+34.9 mm`).
- **Exact Fix**:
  1. **Cannon Guideway Anchor** (`b6_weapons.py:765-785`): Replace the isolated `Guideway_MountFlange` with an L-shaped CNC titanium mounting bracket + gussets attached to `JNT_WEAPONS_ATTACH` spanning `z ∈ [0.382, 0.528]` (strictly clear of `B5` shoulder shroud `z ≤ 0.330` and `B4` handlebar column `z ≤ 0.367`) that reaches inboard to **`|x| = 0.235 m`** (flush-mated with `1 mm` seating into `B1`'s `Chassis_WeaponMountPlate` at `|x| = 0.236 m`) and rises vertically across `y ∈ [0.614, 0.718]` with a mating bore/socket for `B1`'s `Chassis_WeaponRecoilBoss` (`y = 0.680, z = 0.460`) and 4 bolts matching `B1`'s bolt pattern `(y = 0.652 / 0.708, z = 0.408 / 0.506)`. Update the left/right bay X check in `verify_weapons_assembly()` (`b6_weapons.py:2438-2443`) to allow inboard mounting lugs down to `|x| ≥ 0.234 m` (within `B1`'s outrigger mating zone `z ∈ [0.380, 0.530]`).
  2. **Grapple Base Well Anchor** (`b6_weapons.py:1633-1727`): Add twin machined titanium rear-and-lateral subframe pedestal legs/cradle arms descending from `GrappleWell_Floor` (`y = 0.692`) at `z ∈ [0.340, 0.376]` (`|x| ∈ [0.045, 0.085]` or directly onto `Chassis_FrontGuideCollar_Top` at `|x| ≤ 0.062, z ∈ [0.340, 0.372]`, `y = 0.638–0.640`) and bolting cleanly down onto `B1`'s fixed `Chassis_FrontGuideCollar_Top` (`y_max = 0.640, z ∈ [0.338, 0.374]`) and `Chassis_FrontBulkheadBridge_L/R` (`y_max = 0.645, |x| ∈ [0.068, 0.163], z ∈ [0.333, 0.377]`), while keeping `z ≥ 0.380` strictly above `y ≥ 0.660` so `B1`'s telescoping `SpineFront` rail (`JNT_SPINE_FRONT_EXTEND`) slides unobstructed underneath!

---

#### `P0-2`: Grapple Lift ACME Screw Exits Drive Nut (`45 mm` Gap) & Scissor Struts Float Above Base Well at `+0.085 m` Elevation
- **Evidence**:
  - `GrappleLift_AcmeScrew` ([b6_weapons.py#L1829-L1840](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1829-L1840)) spans `y ∈ [0.698, 0.756]` on `JNT_GRAPPLE_ELEVATE`. At Combat `+0.085 m`, it moves to `y ∈ [0.783, 0.841]`. Fixed `GrappleWell_BronzeNut` ([b6_weapons.py#L1740-L1750](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1740-L1750)) sits at `y ∈ [0.724, 0.738]` — leaving a **`45.0 mm` vertical void** between screw bottom and drive nut!
  - `GrappleLift_GuidePost_L/R` ([b6_weapons.py#L1781-L1792](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1781-L1792)) spans `y ∈ [0.698, 0.758]`. At `+0.085 m`, `y_min = 0.783`, leaving only **`2.0 mm`** overlap in `GrappleWell_UpperCollar` (`y ∈ [0.770, 0.785]`, barely `1 mm` below `well_y_top = 0.784`).
  - `GrappleLift_ScissorStrutA/B_L/R` ([b6_weapons.py#L1794-L1827](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1794-L1827)) are rigidly parented to `JNT_GRAPPLE_ELEVATE` (`y ∈ [0.706, 0.754]`). Stowed, their bottom tips float **`5.0 mm`** above `GrappleWell_Floor` (`y_max = 0.701`); at `+0.085 m` elevation, their bottom tips rise to `y = 0.7885 m` — **`4.5 mm` ABOVE the entire base well** (`well_y_top = 0.784`), floating detached in mid-air!
- **Exact Fix**:
  1. **True Telescoping Lead-Screw Architecture** (`b6_weapons.py:1728-1840`): Make the vertical **ACME lead screw FIXED** on `JNT_WEAPONS_ATTACH` spanning the full height from `GrappleWell_MotorBase` (`y = 0.665` if well floor lowered to `0.655`, or `0.698`) up to `y = 0.756` (or make it a **2-stage telescoping lift column** where a fixed hollow drive sleeve spans `y ∈ [0.650, 0.782]` with the `BronzeNut` mounted at the **TOP** of the fixed housing at `y ∈ [0.764, 0.784]`, and the elevating threaded screw/guide posts extend down to `y = 0.668` inside the deepened well `well_y_bot = 0.655`!). That way at `+0.085 m` elevation, `y_min = 0.668 + 0.085 = 0.753 m`, guaranteeing **`31 mm` continuous engagement** inside the fixed upper bronze nut (`y ∈ [0.764, 0.784]`) AND **`32 mm` guide-post engagement** inside `GrappleWell_UpperCollar` (`y ∈ [0.760, 0.785]`)!
  2. **Remove Fake Rigid Scissor Struts** (`b6_weapons.py:1794-1827`): Because `JNT_GRAPPLE_ELEVATE` is a single prismatic DoF (no animated scissor hinge joints exist in `specs/transformation.json`), rigid X-struts parented to `JNT_GRAPPLE_ELEVATE` will ALWAYS detach from the well floor. Replace them with **true rigid twin-column telescoping linear guide sleeves** (fixed outer honed-titanium cylinders on `JNT_WEAPONS_ATTACH` spanning `y ∈ [0.660, 0.784]`, with inner hardened chrome guide rods on `JNT_GRAPPLE_ELEVATE` spanning `y ∈ [0.668, 0.758]`), which are 100% kinematically accurate under a single prismatic joint and maintain `> 30 mm` engagement at full `+0.085 m` stroke! *(Verify well bottom `y = 0.655` stays clear above `SpineFront` top at `z ∈ [0.364, 0.450]`.)*

---

#### `P0-3`: Cannon Linear Carriage Crashes Through `Guideway_FrontPillow` & Overhangs Rail at `+0.22 m` Deployment
- **Evidence**:
  - Fixed `Guideway_FrontPillow_L/R` ([b6_weapons.py#L798-L832](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L798-L832)) occupies `z ∈ [0.580, 0.602]`, `y ∈ [0.603, 0.643]` (top bolts up to `y = 0.6445`, bumpers `z ∈ [0.575, 0.581]`), with `Guideway_LeadScrew` ending at `z = 0.592` and `Guideway_LinearShaft` ending at `z = 0.586`.
  - Exact triangle-intersection stepping across `JNT_CANNON_RAIL_L ∈ [0.00, 0.22 m]` proves:
    - `Carriage_FwdGlider_In/Out` (`z ∈ [0.437, 0.483], y ∈ [0.6315, 0.6405]`) crashes **`11.5 mm` deep** through `Guideway_FrontPillow` at `dz ∈ [0.097, 0.165]` and terminates at `z ∈ [0.657, 0.703]` — **`55–101 mm` past the front of the entire guideway**, hanging in empty space!
    - `Carriage_SlideBeam` (`z ∈ [0.287, 0.491], y ∈ [0.6375, 0.6485]`) slices **`5.5 mm` deep** through `Guideway_FrontPillow` and **`6.5 mm` deep** through `Guideway_FrontBolt_In/Out` across `dz ∈ [0.089, 0.220]`.
    - At full deployment `dz = +0.22 m`: `Carriage_BushingBlock` (`z ∈ [0.506, 0.594]`) penetrates **`14.0 mm`** into `Guideway_FrontPillow` (`19.0 mm` through bumpers), `Carriage_GuideSleeve_In/Out` (`z ∈ [0.502, 0.598]`) penetrates **`18.0 mm`** into `Guideway_FrontPillow` and overhangs **`12.0 mm` past** `Guideway_LinearShaft`, and `Carriage_BallNut_Front` (`z ∈ [0.593, 0.603]`) sits completely inside `Guideway_FrontPillow` and **`11.0 mm` past** `Guideway_LeadScrew`!
- **Exact Fix** (`b6_weapons.py:716-863, 992-1050`):
  1. Lower `Guideway_FrontPillow` top strictly below the slide beam underside (`y_max ≤ 0.636 m`, with countersunk/side-mounted bolts instead of protruding top bolts at `y = 0.6445`), and shift `Guideway_FrontPillow` forward to `z ∈ [0.618, 0.636]` (still `≤ 0.642 m` stowed envelope!), extending `Guideway_LeadScrew` to `z = 0.628` and `Guideway_LinearShaft` to `z = 0.620`.
  2. Shorten and position `Carriage_BushingBlock` + `Carriage_GuideSleeve` + `Carriage_BallNut_Rear/Front` to **`z ∈ [0.295, 0.388]`** stowed → **`z ∈ [0.515, 0.608]`** at `dz = +0.22 m`, leaving **`+10 mm` stop clearance** before `Guideway_FrontPillow` (`z = 0.618`) and **100% continuous engagement (`93 mm` bearing span)** on both `Guideway_LeadScrew` (`z ≤ 0.628`) and `Guideway_LinearShaft` (`z ≤ 0.620`)!
  3. **Delete `Carriage_FwdGlider_In/Out`** (`b6_weapons.py:1040-1050`) — a cantilevered slide beam (`Carriage_SlideBeam` at `y ∈ [0.638, 0.649]`) riding cleanly above `Guideway_FrontPillow` (`y_max ≤ 0.636`) cannot have downward-hanging gliders at `z = 0.460` that collide with the front bearing block and then float off the rail; instead add a machined **fixed forward bronze slide-support pad** on top of `Guideway_FrontPillow` (`y ∈ [0.635, 0.638]`) that supports the underside of `Carriage_SlideBeam` continuously as it cantilevers forward!

---

#### `P0-4`: Severe Self-Interpenetration During Recoil (`-0.055 m`) & Barrel/Recoil-Rod Interference
- **Evidence** (exact triangle intersections at `JNT_CANNON_RECOIL_L = 0.000` and `-0.055 m`):
  1. **Recoil Yoke Crashes Into Cooling Jacket**: `Recoil_BarrelYokeRing` ([b6_weapons.py#L1477-L1488](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1477-L1488), `z ∈ [0.590, 0.600]`, `r_outer = 0.0232`) and `Recoil_YokeStrut_In/Out` (`z ∈ [0.5894, 0.6006]`) travel `-0.055 m` to `z ∈ [0.535, 0.545]`, crashing **`7.0–8.6 mm`** directly into `Barrel_JacketFrontRing` (`z ∈ [0.538, 0.544]`, `r_inner = 0.0216 < 0.0232`), `Barrel_CoolingJacket` (`z_end = 0.543`), `Breech_LowerClamp` (`-7.0 mm`), and `Breech_LowerRecuperator` (`-3.4 mm`).
  2. **Barrel Punches Out Bottom of Breech & Slices Gimbal Hardware**: `Cannon_Barrel40mm` ([b6_weapons.py#L1460-L1473](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1460-L1473), `y = 0.680, r_outer = 0.020` → `y ∈ [0.660, 0.700]`, `z_rear = 0.442`) extends `3.0 mm` below `Breech_ReceiverCore` (`y_min = 0.663`) at rest and punches **`8.3 mm` out through the sloped receiver belly** (`y = 0.6683` at `z = 0.387`) at `-0.055 m` recoil, while slicing straight through `Gimbal_PitchPin` (`z = 0.460, y = 0.680`), `Gimbal_YokeCrossbar` (`-2.75 mm`), `Gimbal_YawDriveDrum` (`-4.0 mm`), and `Gimbal_YawTurntable` (`-1.0 mm`)!
  3. **Recoil Chrome Rods Slice Through Breech Hood & Ejector Deflector**: `RecoilCyl_Barrel` / `Recoil_ChromeRod` ([b6_weapons.py#L1341-L1389](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1341-L1389), [L1492-L1526](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1492-L1526)) sit at `dx = ±0.025, y = 0.708`, embedding the reciprocating chrome rods (`|dx| ∈ [0.0204, 0.0296]`) **`5.6 mm` inside `Breech_ArmorHood`** (`|dx| ≤ 0.026`), **`6.1 mm` inside `Breech_EjectDeflector`**, **`1.6 mm` inside `Breech_ReceiverCore`**, and straight through `Breech_SideBolt_1/2`!
- **Exact Fix**:
  1. **Clear `-55 mm` Recoil Travel Window**: End `Barrel_CoolingJacket`, `Barrel_JacketFrontRing`, `Breech_LowerRecuperator`, and `Breech_LowerClamp` at **`z ≤ 0.530 m`** (instead of `0.544 m`). Then at `-0.055 m` recoil, `Recoil_BarrelYokeRing` (`z ∈ [0.590, 0.600]` → `[0.535, 0.545]`) and `Recoil_YokeStrut` (`z_min = 0.5344`) clear the cooling jacket front ring and lower clamp by **`+4.4 mm` to `+5.0 mm`**!
  2. **Contain Barrel Inside Breech & Split Pitch Trunnions**: Set `Cannon_Barrel40mm` rear termination at `z_rear = 0.485 m` (so at `-0.055 m` recoil, `z_rear = 0.430 m` stays strictly forward of the sloped rear belly AND encloses cleanly inside `Breech_ReceiverCore` if `Breech_ReceiverCore` underside at `z ∈ [0.425, 0.502]` is lowered to `y = 0.659 m`, OR reduce barrel rear section radius inside the receiver to `r = 0.017 m` with `Breech_ReceiverCore` lower floor at `y = 0.661 m`), AND replace the continuous through-shaft `Gimbal_PitchPin` (`sx(-0.033)..sx(+0.033)`) with **two coaxial outboard/inboard stub trunnion pins** (`sx(-0.033)..sx(-0.021)` and `sx(+0.021)..sx(+0.033)`) anchored into the receiver side walls!
  3. **Clear Recoil Cylinders from Armor Hood**: Narrow `Breech_ArmorHood` upper waist from `x_thickness = 0.052` to `0.034` (`|dx| ≤ 0.017`) beside the twin recoil cylinders (`|dx| = 0.026`, `r_cyl = 0.008` → inner edge `0.018 > 0.017`), and relocate `Breech_EjectDeflector` and `Breech_SideBolt` below `y = 0.696` (strictly beneath the recoil cylinder belly `y_min = 0.700`).

---

#### `P0-5`: Internal Cannon Gimbal Self-Collisions Across `±12°` Pitch & `-6°..+15°` Yaw
- **Evidence**:
  - At `pitch = +12°` (nose down): `Cannon_Barrel40mm` plunges **`-31.7 mm`** into `Gimbal_YokeCrossbar`, **`-30.0 mm`** into `Gimbal_YawTurntable`, and **`-25.0 mm`** into `Carriage_YawRaceRing`; `Breech_LowerRecuperator` plunges **`-12.1 to -13.5 mm`** into `Carriage_SlideBeam` and **`-7.5 mm`** into `Carriage_YawBearingBase`; `Barrel_CoolingJacket` slices **`-5.4 to -9.7 mm`** into `Carriage_SlideBeam`.
  - At `pitch = -12°` (nose up): rear of `Breech_ReceiverCore` plunges **`-13.4 mm`** into `Gimbal_YawDriveDrum`, **`-12.2 mm`** into `Gimbal_YokeCrossbar`, and **`-10.4 mm`** into `Gimbal_YawTurntable`.
  - Even at `(0°, 0°)` neutral: `Breech_HydLine_L/R` ([b6_weapons.py#L1414-L1426](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1414-L1426)) routes straight through `Gimbal_PitchPin`, `Gimbal_TrunnionBoss_Out`, and `Gimbal_YokeArm_Out` (up to **`-20.4 mm`** at `+15°` yaw).
- **Exact Fix**:
  - Compute exact pitch clearance radius around `(x0, 0.680, 0.460)`: at `±12°`, a point `Δz` from `z0 = 0.460` drops by `|Δz| * sin(12°) = 0.208 * |Δz|`.
    - Forward (`z = 0.530`, `Δz = +0.070`): drops `14.6 mm`. Move `Breech_LowerRecuperator` / `Breech_LowerClamp` UP (or tuck into twin lateral tubes alongside the cooling jacket at `y = 0.672`), and terminate `Carriage_SlideBeam` cleanly behind/at the yaw pedestal (`z_max = 0.484` instead of `0.491`) at `y_top ≤ 0.646`, lowering `Gimbal_YokeCrossbar` to `y_center = 0.653` (`size_y = 0.006`, `y_max = 0.656`) and `Gimbal_YawTurntable` to `y_max = 0.655`!
    - Rearward (`z = 0.350`, `Δz = -0.110`): drops `22.9 mm` at `pitch = -12°`. Relocate `Gimbal_YawDriveDrum` to the underside of the yaw pedestal (`y ≤ 0.650`) and taper the rear underside of `Breech_ReceiverCore` along the exact `12°` clearance ray (`y_min(z) ≥ 0.658 + (0.460 - z) * tan(13°)` → `y ≥ 0.683` at `z = 0.350`).
    - Re-route `Breech_HydLine_L/R` strictly **above** `y = 0.696` (above the `Gimbal_YokeArm` top `y = 0.694`) or **inboard** of the yoke arm inside `|dx| ≤ 0.020` with a clean clearance loop!

---

#### `P0-6`: Stowed Grapple Pod Punches `21.4 mm` Into `B2` Steering Head Stem & Upper Triple Clamp (Cruise Mode)
- **Evidence**:
  - [specs/datums.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/specs/datums.json) defines `DATUM_STEERING_HEAD_TOP = [0.0, 0.76, 0.50]` (`24°` rake, `head_tube_outer_radius_m = 0.036 m`, so the rear surface of the steering head at `y = 0.775` sits at `z ≈ 0.454 m`).
  - While `GrappleWell` stays at `z ≤ 0.458 m`, B6 extended the stowed moving pod (`y ∈ [0.753, 0.787]`) all the way to **`z = 0.488 m`** ([b6_weapons.py#L1843-L1958](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1843-L1958)), producing **27 exact triangle-intersection collisions** against `front_assembly.glb` in Cruise mode:
    - `Grapple_DartTip` (`z = 0.488`) ↔ `Front_Steer_UpperClampCenter`: **`-21.36 mm`**
    - `Grapple_HookProng_L/R` (`z = 0.486`) ↔ `Front_Steer_UpperClampCenter` / `CenterStem`: **`-19.06 mm` / `-15.94 mm`**
    - `Grapple_DartShaft` / `MuzzleCollar` / `LauncherTube` (`z = 0.478–0.481`) ↔ `Front_Steer_TopStemNut` / `UpperClampCenter` / `CenterStem`: **`-11.4 to -14.4 mm`**
    - `GrapplePod_ElevatorDeck` (`z = 0.476`) ↔ `Front_SteeringHead_SealRing_Upper`: **`-10.65 mm`**
- **Exact Fix** (`b6_weapons.py:1843-1984`):
  - Enforce a hard stowed forward boundary of **`z_max ≤ 0.458 m`** for ALL `JNT_GRAPPLE_ELEVATE` meshes below `y = 0.805 m` (keeping `≥ 7 mm` clearance behind `Front_SteeringHead_SealRing_Upper` `z_min = 0.4653` and `Front_Steer_UpperClampCenter` `z_min = 0.4666`!):
    - Trim `GrapplePod_ElevatorDeck` front nose (`b6_weapons.py:1848-1849`) from `z = 0.476` to `z = 0.455`.
    - Shift `Grapple_LauncherTube` (`z ∈ [0.396, 0.448]`), `Grapple_MuzzleCollar` (`z ∈ [0.440, 0.449]`), `Grapple_DartShaft` (`z ∈ [0.415, 0.451]`), `Grapple_DartTip` (`z ∈ [0.450, 0.458]`), `Grapple_HookProng_L/R` (`z_max ≤ 0.457`), and `Grapple_GasValve_L/R` (`z_max ≤ 0.455`) rearward by `30 mm` (compact winch drum slightly rearward at `z = 0.376`, `r_flange = 0.013`).
    - Update `verify_weapons_assembly()` (`b6_weapons.py:2458`) to enforce `aabb_g["max"][2] <= 0.460`!

---

#### `P0-7`: Stowed Cannons Clip `B5` Closed Bay Doors, `B5` Shoulder Shrouds & `B4` Handlebar Steering Column
- **Evidence** (exact triangle intersections in Cruise & Combat):
  1. **vs `B5` Closed `BayDoor_OuterShell_L/R`** (`b5_armor_aero.py:1916-2002`): B5's closed bay door bottom return lip slopes up to `y = 0.604–0.608` for `|x| ≥ 0.288` at `z = 0.242` and `z = 0.605`. B6's `Guideway_BaseBed_L/R` (`y_min = 0.602`), `Guideway_FrontPillow_L/R` (`y_min = 0.603`), and `Guideway_RearPillow_L/R` (`y_min = 0.603`, `|x|_max = 0.311–0.312`) clip **`2.0–4.5 mm`** through the closed bay door underside!
  2. **vs `B5` `Armor_ShoulderShroud_L/R` (`z ≤ 0.330, |x| ≤ 0.2678`) & `Light_DiagStrip_Shoulder_Bezel`**: B6's fixed guideway and rear ammo box extend rearward to `z = 0.242 m`, clipping **`-21.0 mm`** (`Guideway_MountFlange`), **`-19.8 mm`** (`Guideway_RearPillow`), **`-16.8 mm`** (`AmmoBox_LowerCase`), **`-15.8 mm`** (`AmmoBox_Stanchion_In`), and **`-7.0 mm`** (`AmmoBox_LowerCase` vs `Light_DiagStrip_Shoulder_Bezel`) in **BOTH Cruise AND Combat**!
  3. **vs `B4` `Ergo_HBColumn_LowerRace_L/R`** (`|x| ∈ [0.201, 0.259], y ∈ [0.696, 0.731], z ∈ [0.310, 0.367]`): `AmmoBox_LowerCase_L/R` clips **`-8.0 mm`** (in Cruise & Combat) and stowed `Breech_ArmorHood_L/R` (`|x|_min = 0.254, z_min = 0.352`) clips **`-5.0 mm`** (in Cruise)!
- **Exact Fix**:
  1. **Raise Guideway Underside to Clear Closed Bay Door Lip** (`b6_weapons.py:722-806`): Raise `Guideway_BaseBed` bottom from `y = 0.602` to **`y ≥ 0.610 m`** (or chamfer the lower outboard edge above `y = 0.611` for `|x| > 0.282`), giving `+3 to +6 mm` clearance inside B5's closed bay door cavity at every Z station.
  2. **Shorten Guideway Rear & Repackage Ammo Cassette Forward of `z = 0.335`** (`b6_weapons.py:716, 864-988`): Start the fixed guideway at **`z_rail_rear = 0.336 m`** (strictly forward of `B5` `Armor_ShoulderShroud` `z_max = 0.330` with `+6 mm` clearance!) — paired with `z_rail_front = 0.636 m`, rail length is `0.300 m`, which accommodates `+0.22 m` stroke with `80 mm` bearing engagement! Relocate the compact 40mm ammunition cassette outboard onto the moving carriage (`|x| ∈ [0.264, 0.332]`, `z ≥ 0.372` stowed — strictly clear of `B4`'s `Ergo_HBColumn_LowerRace` at `|x| ≤ 0.259, z ≤ 0.367`!), and keep `Breech_ArmorHood` strictly within `|x| ≥ 0.262` (or `z ≥ 0.370`) to eliminate the `-5.0 mm` `B4` clip!

---

#### `P0-8`: `b6_weapons.py` Breaks `npm run build:models` (`modeling/build_all.py`)
- **Evidence**:
  - [modeling/build_all.py#L33-L49](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/build_all.py#L33-L49) invokes `mod.build_and_export()`, else `mod.main()`, else `roots = mod.build()` expecting `bpy.types.Object | list[bpy.types.Object]`.
  - [b6_weapons.py#L2293-L2383](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L2293-L2383) defines **neither** `build_and_export()` **nor** `main()`, and its `build()` returns a `dict` (`{"root": jnt_weapons_attach, ...}`). Running `npm run build:models` will crash in `collect_hierarchy([dict])` with `AttributeError: 'dict' object has no attribute 'name'`.
- **Exact Fix** (`b6_weapons.py:2479-2497`):
  - Extract lines `2480-2497` into a top-level `def build_and_export() -> dict[str, Any]:` function returning `manifest` (and call `build_and_export()` from `if __name__ == "__main__":`).

---

#### `P0-9`: Deployed 40mm Autocannons Collide with `B2` Front Tire (`-28.3` to `-43.0 mm`) & Swan-Neck Swingarm (`-102.8 mm`) at Combat Max Steer (`±15°`)
- **Evidence**:
  - In Combat mode (`JNT_SPINE_FRONT_EXTEND = +0.04 m`, `max_steer_deg = 15.0°`, `JNT_CANNON_RAIL = +0.22 m`), exact signed-distance & triangle checks against `front_assembly.glb` show:
    - At `steer = 0.0°`: **PASS** across all gimbal angles (`+45.5 mm` neutral, `+26.5 mm` tire / `+16.3 mm` rotor at worst `(-6°, +12°)`, `+10.2 mm` to `Front_Swingarm_SwanNeckSpar` at `(+15°, -12°)`).
    - At `steer = +9.3°`: Front tire rear-left shoulder hits the neutral `(0°, 0°)` left cannon muzzle brake (`z = 0.862 m, x = +0.280 m`).
    - At `steer = +15.0°` (within Combat's allowed `±15°` steer!):
      - Neutral gimbal `(0°, 0°)`: **`-28.34 mm` penetration** into `Front_Tire_Carcass` / `TreadBlocks` (`9` mesh hits).
      - Worst inward/down gimbal `(-6°, +12°)`: **`-43.00 mm` penetration** (`19` mesh hits).
      - Outward yaw `(+15°, 0°/+12°/-12°)`: `Breech_ArmorHood_L` and `RecoilCyl_Barrel_In_L` crash **`-96.2 to -102.8 mm`** into `Front_Swingarm_SwanNeckSpar_L`!
  - **Root-Cause Note**: `specs/transformation.json:1977-1979` (`ILK_CANNON_GIMBAL.verified_clearance_mm`) computed `+13.6 mm` clearance assuming cannons at `x = ±0.305 m` (`+34.4 mm` at `x = ±0.320 m`), whereas `specs/datums.json` placed `DATUM_WEAPON_BAY_MOUNT_L/R` at `x = ±0.280 m` (25 mm further inboard!).
- **Exact Fix** (B6 + Cross-Spec Coordination):
  1. **Within `b6_weapons.py` (without violating `datums.json`)**: Cant/offset the barrel & muzzle centerline outboard by `+20 mm` relative to the rail datum (`x_barrel = ±0.300 m`, muzzle brake `half_w = 0.022 m` → `|x|_max = 0.322 ≤ 0.335 m`) AND trim stowed muzzle tip from `z = 0.642 m` to `z = 0.618 m` (deployed `z = 0.838 m`, saving `24 mm` axial reach!).
  2. **Recommended Cross-Spec Verification (with Agent R8/B7)**: Verify the updated `x = ±0.300 m, z_deployed = 0.838 m` muzzle against `±15°` Combat steer; if residual contact remains with `Front_Swingarm_SwanNeckSpar` at `+15°` steer + `+15°` yaw, tighten Combat `max_steer_deg` from `15°` to `8°` (or increase Combat `JNT_SPINE_FRONT_EXTEND` from `+0.04 m` to `+0.10 m`) in `specs/transformation.json`.

---

### P1 (MAJOR) Findings

#### `P1-1`: `Optics_ArmorShroud_L/R` Clips `GrapplePod_SideBracket_L/R` by `3.2 mm` When Unfolding `+45°/+48°`
- **Evidence**:
  - `Optics_ArmorShroud_L` ([b6_weapons.py#L2043-L2063](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L2043-L2063)) lower heel vertex is at `(0.051, 0.785)`, overlapping `GrapplePod_SideBracket_L` (`x ∈ [0.04525, 0.05175], y ∈ [0.758, 0.794]`, [b6_weapons.py#L1865-L1873](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1865-L1873)) even at `0°` (`0.75 mm × 9 mm`). Rotating `+45°` around `(0.055, 0.790)` swings the heel inward to `(0.0486, 0.7893)`, penetrating **`3.18 mm`** into `GrapplePod_SideBracket_L`.
  - *(Positive check: Shrouds cleanly clear `OpticsTurret` across `±45°` yaw with `0` hits, and clear `B5` open `JNT_GRAPPLE_HATCH` at both `+95°` (`+17.5 mm` gap) and `85%` interlock `+80.75°` (`+2.9 mm` gap).)*
- **Exact Fix** (`b6_weapons.py:1866-1869, 2043-2063`):
  - Trim `GrapplePod_SideBracket_L/R` top to `y_max = 0.786` (center `y = 0.772, size_y = 0.028`, leaving a recessed hinge clevis ear only at the front/rear ends `z = 0.42 ± 0.032` around the pin), AND start `Optics_ArmorShroud` cross-section above `y ≥ 0.788` with its inner lower edge outside `|x| ≥ 0.053` so the heel sweeps cleanly outside `GrapplePod_SideBracket` from `0°` to `+48°`!

#### `P1-2`: Severed Ammunition Feed Chute & Loose Shells on `+0.22 m` Cannon Deployment
- **Evidence**:
  - `AmmoBox_*`, `AmmoChute_BaseThroat`, and `AmmoShell_Casing_0..2` ([b6_weapons.py#L864-L988](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L864-L988)) are fixed on `JNT_WEAPONS_ATTACH` (`z ≤ 0.356`), whereas `Breech_FeedChuteHood` and `Breech_FeedShell_0..2` ([b6_weapons.py#L1303-L1335](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L1303-L1335)) ride on `JNT_CANNON_PITCH` (`z ∈ [0.354, 0.410]` stowed → `[0.574, 0.630]` deployed).
  - Stowed, `AmmoShell_Casing_2` clips `1.8 mm` into `Breech_FeedChuteHood`. Deployed `+0.22 m`, the feed chute completely severs with a **`218 mm` empty gap** between two disconnected sets of exposed brass cartridges!
- **Exact Fix**:
  - Re-parent the compact 40mm ammunition cassette & linked feed throat onto **`JNT_CANNON_RAIL_L/R`** (immediately behind the yaw pedestal on the sliding carriage, `z ∈ [0.340, 0.405]` stowed → `[0.560, 0.625]` deployed) with a short articulated chute mouth meeting `Breech_FeedChuteHood` at `z = 0.405..0.420`. This maintains an uninterrupted, mechanically credible ammunition feed path in BOTH stowed and Combat-deployed stances AND eliminates the `B5` shoulder shroud & `B4` handlebar collisions (`P0-7`)!

#### `P1-3`: Excessive Draw-Call Fragmentation (`366` Standalone Mesh Objects / `87` Individual Fastener Nodes)
- **Evidence**:
  - [weapons.manifest.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/weapons.manifest.json) exports **`366` separate mesh nodes** (`80,504` tris; `82` meshes `< 100` tris, `251` meshes `100–299` tris, including **`87` individual bolt/nut objects** totaling `6,756` tris). In React Three Fiber (`BatbikeRig.tsx`), every unmerged GLB mesh emits a separate WebGL draw call (plus shadow-pass draw call = `732` draw calls for weapons alone!), unnecessarily pressuring the 60 FPS budget.
- **Exact Fix**:
  - After building each rigid joint group (`JNT_WEAPONS_ATTACH`, `JNT_CANNON_RAIL_L/R`, `JNT_CANNON_YAW_L/R`, `JNT_CANNON_PITCH_L/R`, `JNT_CANNON_RECOIL_L/R`, `JNT_GRAPPLE_ELEVATE`, `JNT_OPTICS_SHROUD_L/R`, `JNT_OPTICS_TURRET_YAW`), join static child meshes sharing the same parent joint (applying modifiers first, preserving multi-material slots or grouping by `(parent_joint, material)`) before GLB export. This cuts draw calls by **`>80%`** (from `366` down to `~45–65`) with identical visuals, materials, and exact `13`-joint kinematics!

---

### P2 (MINOR) Findings

#### `P2-1`: `256` Bevel-Clamped Micro-Sliver Triangles on `Barrel_CoolingJacket_L/R`
- **Evidence**: In `_create_slotted_cooling_jacket` ([b6_weapons.py#L212-L223](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L212-L223), [L296](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L296)), collar transition rings are only `0.51 mm` wide (`0.051 * 0.01`), while `bevel = 0.0006` (`0.60 mm`) forces Blender's `BEVEL` clamp-overlap to collapse `128` triangles per side (`256` total) to `< 10 μm` slivers (`64`/`92` `< 0.1 μm`).
- **Exact Fix**: Widen collar transition steps to `≥ 1.5 mm` (`0.03 * total_len`) or reduce `bevel` from `0.0006` to `0.00025` on line 296.

#### `P2-2`: `Breech_HydLine_L/R` Exported as Blender `CURVE` → `aabb_gltf: null` in Manifest & Skipped in Self-Verification
- **Evidence**: [weapons.manifest.json](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/public/models/weapons.manifest.json) records `"aabb_gltf": null` for `Breech_HydLine_L` and `Breech_HydLine_R` because `create_braided_hose` returns a `CURVE` object, and `verify_weapons_assembly()` ([b6_weapons.py#L2429-L2434](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L2429-L2434)) filters `o.type == "MESH"`, silently excluding hoses from envelope checks.
- **Exact Fix**: Convert `Breech_HydLine_L/R` curves to evaluated meshes immediately after creation (or build via BMesh tube sweep) so their exact AABBs populate `weapons.manifest.json` and pass `verify_weapons_assembly()`.

#### `P2-3`: Unused `recoil_pos` Parameter in `_build_autocannon_side()`
- **Evidence**: [b6_weapons.py#L644](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/modeling/parts/b6_weapons.py#L644) takes `recoil_pos: Sequence[float]` but never references it (`L706` reads `joints_spec[recoil_name]["world_pos_gltf"]` directly).
- **Exact Fix**: Remove the unused `recoil_pos` parameter and its call-site arguments (`L2350`, `L2361`).

---

## Visual Inspection Summary (`docs/renders/weapons.png` & `docs/renders/full_assembly_combat.png`)

- **Positives**:
  - Outstanding hard-surface silhouette and ordnance realism in [weapons.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/weapons.png): heavy dual-chamber ported 40mm muzzle brakes with diagonal port struts, crisp barrel fluting & cooling slots, exposed chrome recoil rods with copper gland seals, sculpted stealth breech hoods, coiled copper winch drum, twin barbed titanium grapple prongs, and clean sapphire/cyan/amber LiDAR targeting turret optics.
  - Exact mirror symmetry across `X = 0`, well-balanced 15-material PBR separation, and zero dark bevel shading artifacts under Cycles AgX.
  - In [full_assembly_combat.png](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/docs/renders/full_assembly_combat.png), open bay doors (`+72°`), deployed twin 40mm muzzles, open dorsal hatch (`+95°`), and elevated LiDAR/grapple pod read strongly and cleanly from Front Ortho and 3/4 angles.
- **Visual Defects Confirming Geometric Audit**:
  - In `weapons.png` (Bottom-Left Side Ortho), `Carriage_FwdGlider` sits visibly aligned dead-center into `Guideway_FrontPillow`, visually corroborating `P0-3`.
  - In `weapons.png` (Bottom-Left Side Ortho & Top-Right Rear 3/4), the rear `AmmoBox` cantilevers forward above the sliding carriage while connected only to the rear pillow block, visually corroborating `P1-2` (disconnected feed path once deployed).

---

## Final Sign-Off

**`VERDICT: FAIL (Remediation Required)`** — Agent B6 must resolve `P0-1` through `P0-9` and `P1-1` through `P1-3`, re-run `npm run build:models` and `npm run validate:models`, and submit updated `weapons.glb`, `weapons.manifest.json`, and `docs/renders/weapons.png` / `full_assembly_combat.png` for R6 re-verification.
