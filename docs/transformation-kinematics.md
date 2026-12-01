# Batpod MK-IV — Transformation Kinematics & Operational Modes Specification

> **Owner:** Agent T1 (Transformation Kinematics & Modes Architect)  
> **Machine-Readable Contract:** [`specs/_t1_kinematics.json`](../specs/_t1_kinematics.json)  
> **Base Datums:** [`specs/datums.json`](../specs/datums.json) (see Section 7 for math-verified `datum_updates`)

---

## 1. Canonical Coordinate System & Sign Conventions

All coordinates, unit axis vectors, joint origins, and motion ranges use the canonical **glTF 2.0 / Three.js right-handed meter frame**:

| Axis | Physical Direction | Blender 5.3 Mapping (`export_yup=True`) | Positive Right-Hand Rotation (`+θ`) |
| :--- | :--- | :--- | :--- |
| **`+X`** | Rider's Left (`X = 0` symmetry plane) | `blender.x = gltf.x` | Pitch forward / nose-down (`+Y → +Z`); **forward wheel spin** (`ω = +v / R`) |
| **`+Y`** | Up (`y = 0.000 m` ground contact plane) | `blender.z = gltf.y` | Yaw left (`+Z → +X`); **+90° Crab-Strafe hub pivot** faces tires toward `+X` |
| **`+Z`** | Forward (direction of travel) | `blender.y = -gltf.z` | Roll counter-clockwise looking from front (`+X → +Y`); lifts left bay door upward |

**Transformation Application Rule (Three.js / `BatbikeRig.tsx`):**
- `revolute` & `continuous_revolute`: `q_local = Quaternion.setFromAxisAngle(axis_unit, degToRad(value))` applied about the joint's canonical `world_pos_gltf` rest origin.
- `prismatic`: `p_local = p_rest + axis_unit * displacement_m`.
- `two_point_track`: Slaved 2-point hydraulic/damper clevis; barrel and rod anchors continuously track their paired `track_target` empty, enforcing `stroke ≤ barrel_length_m`.
- `fixed_mount`: Rigid bolted sub-assembly interface; cross-part mounts (`JNT_FRONT_SPINE_ATTACH`, `JNT_REAR_SPINE_ATTACH`, `JNT_POWERTRAIN_ATTACH`, `JNT_ERGO_ATTACH`, `JNT_ARMOR_ATTACH`, `JNT_WEAPONS_ATTACH`) bind each `.glb` to its exact parent Empty in `chassis.glb`.

---

## 2. Mechanically Truthful Kinematic Tree (62 `JNT_*` Nodes)

Every moving part traces an unbroken structural load path back to `JNT_CHASSIS_ROOT` (`B1`). Zero detached or floating meshes exist in any mode.

```mermaid
flowchart TD
    ROOT["JNT_CHASSIS_ROOT [chassis]<br/>Prismatic +Y Ride Height (-0.110..+0.030 m)"]

    %% Telescoping Spine Branches
    ROOT --> SF["JNT_SPINE_FRONT_EXTEND [chassis]<br/>Prismatic +Z (0..+0.14 m)"]
    ROOT --> SR["JNT_SPINE_REAR_EXTEND [chassis]<br/>Prismatic +Z (-0.10..0 m)"]

    %% Front Assembly (B2)
    SF --> FA["JNT_FRONT_SPINE_ATTACH [front_assembly]"]
    FA --> FST["JNT_FRONT_STEER<br/>Revolute 24 deg rake (±28 deg)"]
    FST --> FSW["JNT_FRONT_SWINGARM<br/>Revolute +X (-13.33..+3.83 deg)"]
    FST --> FSHU["JNT_FRONT_SHOCK_UPPER_L / R<br/>2-Pt Track"]
    FSW --> FSHL["JNT_FRONT_SHOCK_LOWER_L / R<br/>2-Pt Track"]
    FSW --> FP["JNT_FRONT_PORTAL<br/>Overhead Crown (y=0.835 m)"]
    FP --> FHL["JNT_FRONT_HUB_LOCK<br/>Prismatic +Y Pin (0..18 mm)"]
    FP --> FHP["JNT_FRONT_HUB_PIVOT<br/>Revolute +Y (±90 deg Crab)"]
    FHP --> FWS["JNT_FRONT_WHEEL_SPIN<br/>Continuous +X (w = v / R)"]

    %% Rear Powertrain Fixed Core (B3 Branch A)
    ROOT --> PT["JNT_POWERTRAIN_ATTACH [rear_powertrain]"]
    PT --> THR["JNT_THRUSTER_ROOT (R=0.085 m)"]
    THR --> PET["JNT_THRUSTER_PETAL_0..5<br/>6x Revolute Tangent (0..26 deg)"]

    %% Rear Telescoping Bogie (B3 Branch B)
    SR --> RA["JNT_REAR_SPINE_ATTACH [rear_powertrain]"]
    RA --> RSW["JNT_REAR_SWINGARM<br/>Revolute +X (-2.71..+9.91 deg)"]
    RA --> RSHU["JNT_REAR_SHOCK_UPPER<br/>2-Pt Track"]
    RSW --> RSHL["JNT_REAR_SHOCK_LOWER<br/>2-Pt Track"]
    RSW --> RP["JNT_REAR_PORTAL<br/>Overhead Crown (y=0.835 m)"]
    RP --> RHL["JNT_REAR_HUB_LOCK<br/>Prismatic +Y Pin (0..18 mm)"]
    RP --> RHP["JNT_REAR_HUB_PIVOT<br/>Revolute +Y (±90 deg Crab)"]
    RHP --> RWS["JNT_REAR_WHEEL_SPIN<br/>Continuous +X (w = v / R)"]

    %% Ergonomics (B4)
    ROOT --> EA["JNT_ERGO_ATTACH [ergonomics]"]
    EA --> SLF["JNT_SADDLE_LINK_FRONT<br/>4-Bar Input +X (0..80 deg)"]
    SLF --> SC["JNT_SADDLE_CRADLE<br/>4-Bar Coupler +X (-58..0 deg; Net +22 deg)"]
    EA --> SLR["JNT_SADDLE_LINK_REAR<br/>4-Bar Follower +X (0..58 deg)"]
    EA --> HBS["JNT_HANDLEBAR_STEER_L / R<br/>1:1 Rake Sync (±28 deg)"]
    HBS --> HBT["JNT_HANDLEBAR_TUCK_L / R<br/>Revolute +X (0..14 deg)"]
    EA --> FPX["JNT_FOOTPEG_SLIDE_L / R<br/>Prismatic Rear-Set (0..80 mm)"]

    %% Armor & Active Aero (B5)
    ROOT --> AA["JNT_ARMOR_ATTACH [armor_aero]"]
    AA --> CN["JNT_COWL_NOSE<br/>Revolute +X (-6..+16 deg)"]
    AA --> BD["JNT_BAY_DOOR_L / R<br/>Revolute ±Z (0..75 deg)"]
    AA --> AF["JNT_AERO_FLAP_L / R<br/>Revolute +X (-12..+42 deg)"]
    AA --> RL["JNT_RADIATOR_LOUVER_L / R<br/>Revolute ∓Y (0..35 deg)"]
    AA --> GH["JNT_GRAPPLE_HATCH<br/>Revolute -X (0..95 deg)"]

    %% Tactical Weapons (B6)
    ROOT --> WA["JNT_WEAPONS_ATTACH [weapons]"]
    WA --> CR["JNT_CANNON_RAIL_L / R<br/>Prismatic +Z (0..+0.22 m)"]
    CR --> CY["JNT_CANNON_YAW_L / R<br/>Revolute +Y (L:-6..15 / R:-15..6 deg)"]
    CY --> CP["JNT_CANNON_PITCH_L / R<br/>Revolute +X (±12 deg)"]
    CP --> CRE["JNT_CANNON_RECOIL_L / R<br/>Prismatic +Z (-55..0 mm)"]
    WA --> GE["JNT_GRAPPLE_ELEVATE<br/>Prismatic +Y (0..+0.085 m)"]
    GE --> OS["JNT_OPTICS_SHROUD_L / R<br/>Revolute ∓Z (0..48 deg)"]
    GE --> OT["JNT_OPTICS_TURRET_YAW<br/>Revolute +Y (±45 deg)"]
```

### Key Architectural Load-Path Rules
1. **Modular Telescoping Bogies (Zero Parasitic Shock Stretch):** Both `JNT_FRONT_SHOCK_UPPER_L/R` (on `JNT_FRONT_STEER`) and `JNT_REAR_SHOCK_UPPER` (on `JNT_REAR_SPINE_ATTACH`) travel *with* their respective telescoping spine carriages. Extending `JNT_SPINE_FRONT_EXTEND` or `JNT_SPINE_REAR_EXTEND` never stretches or compresses the suspension dampers.
2. **Swan-Neck Overhead Portal Swingarms (Mandatory for `B2` & `B3`):** Straight diagonal beams from the swingarm pivots to the overhead trunnions (`y = 0.835 m`) would intersect the tire's 90° swept shoulder by up to `74.2 mm` (front) / `83.4 mm` (rear). Both front and rear swingarms MUST use an arched **swan-neck overhead beam** profile rising to `y ≥ 0.815 m` before `|z - z_axle| < 0.41 m`, clearing the `y = 0.780 m` tire crown by `≥ 25 mm` through the full `360°` hub rotation.
3. **Inverted Portal Wheel Carrier Yoke:** Hanging beneath `JNT_FRONT_HUB_PIVOT` and `JNT_REAR_HUB_PIVOT` (`y = 0.835 m`), twin outboard legs (`x_local = ±0.245 m`, `35 mm` sidewall clearance) carry the axle, rim-drive stator ring, twin brake rotors, and radial 6-piston calipers so the entire wheel+brake assembly rotates as one rigid unit during `+90°` Crab-Strafe.
4. **Splined Telescoping Steering Tie-Rods (`B4` ↔ `B2`):** Chassis-mounted forearm-gauntlet columns (`JNT_HANDLEBAR_STEER_L/R`) couple 1:1 to the telescoping front steering yoke (`JNT_FRONT_STEER`) via dual splined slip-joint push-pull rods that absorb the `+0.14 m` spine stroke cleanly.

---

## 3. Complete Joint Table (Grouped by Owning Part)

Summary: **62 named `JNT_*` Empties** (`chassis`: 3, `front_assembly`: 11, `rear_powertrain`: 16, `ergonomics`: 10, `armor_aero`: 9, `weapons`: 13) comprising **12 prismatic**, **33 revolute**, **2 continuous revolute**, **6 two-point hydraulic trackers**, and **9 fixed mounts**.

### 3.1 `chassis` (`b1_chassis.py` — 3 Joints)

| Joint Name | Parent | Type | Axis (glTF) | World Pos (glTF, m) | Limits | Units | Cruise | Pursuit | Combat | Crab-Strafe |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| `JNT_CHASSIS_ROOT` | `null` | `prismatic` | `[0, 1, 0]` | `[0.000, 0.000, 0.000]` | `[-0.110, +0.030]` | `m` | `0.000` | `-0.055` | `0.000` | `0.000` |
| `JNT_SPINE_FRONT_EXTEND` | `JNT_CHASSIS_ROOT` | `prismatic` | `[0, 0, 1]` | `[0.000, 0.560, 0.360]` | `[0.000, +0.140]` | `m` | `0.000` | `+0.140` | `+0.040` | `+0.100` |
| `JNT_SPINE_REAR_EXTEND` | `JNT_CHASSIS_ROOT` | `prismatic` | `[0, 0, 1]` | `[0.000, 0.480, -0.360]` | `[-0.100, 0.000]` | `m` | `0.000` | `-0.080` | `0.000` | `-0.100` |

### 3.2 `front_assembly` (`b2_front_assembly.py` — 11 Joints)

| Joint Name | Parent | Type | Axis (glTF) | World Pos (glTF, m) | Limits | Units | Cruise | Pursuit | Combat | Crab-Strafe |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| `JNT_FRONT_SPINE_ATTACH` | `JNT_SPINE_FRONT_EXTEND` | `fixed_mount` | `[0, 0, 1]` | `[0.000, 0.560, 0.360]` | `[0, 0]` | `m` | `0.000` | `0.000` | `0.000` | `0.000` |
| `JNT_FRONT_STEER` | `JNT_FRONT_SPINE_ATTACH` | `revolute` | `[0, 0.913545, -0.406737]` | `[0.000, 0.650, 0.54897]` | `[-28.0, +28.0]` | `deg` | `0.0` | `0.0` | `0.0` | `0.0` |
| `JNT_FRONT_SWINGARM` | `JNT_FRONT_STEER` | `revolute` | `[1, 0, 0]` | `[0.000, 0.580, 0.620]` | `[-13.3272, +3.8342]` | `deg` | `0.0` | `-6.7746` | `0.0` | `0.0` |
| `JNT_FRONT_SHOCK_UPPER_L` | `JNT_FRONT_STEER` | `two_point_track` | `[1, 0, 0]` | `[+0.150, 0.740, 0.540]` | `[-25.0, +25.0]` | `deg` | `track` | `track` | `track` | `track` |
| `JNT_FRONT_SHOCK_UPPER_R` | `JNT_FRONT_STEER` | `two_point_track` | `[1, 0, 0]` | `[-0.150, 0.740, 0.540]` | `[-25.0, +25.0]` | `deg` | `track` | `track` | `track` | `track` |
| `JNT_FRONT_SHOCK_LOWER_L` | `JNT_FRONT_SWINGARM` | `two_point_track` | `[1, 0, 0]` | `[+0.150, 0.830, 0.820]` | `[-25.0, +25.0]` | `deg` | `track` | `track` | `track` | `track` |
| `JNT_FRONT_SHOCK_LOWER_R` | `JNT_FRONT_SWINGARM` | `two_point_track` | `[1, 0, 0]` | `[-0.150, 0.830, 0.820]` | `[-25.0, +25.0]` | `deg` | `track` | `track` | `track` | `track` |
| `JNT_FRONT_PORTAL` | `JNT_FRONT_SWINGARM` | `fixed_mount` | `[0, 1, 0]` | `[0.000, 0.835, 1.075]` | `[0, 0]` | `deg` | `0.0` | `0.0` | `0.0` | `0.0` |
| `JNT_FRONT_HUB_LOCK` | `JNT_FRONT_PORTAL` | `prismatic` | `[0, 1, 0]` | `[0.000, 0.855, 0.995]` | `[0.000, +0.018]` | `m` | `0.000` | `0.000` | `0.000` | `0.000`* |
| `JNT_FRONT_HUB_PIVOT` | `JNT_FRONT_PORTAL` | `revolute` | `[0, 1, 0]` | `[0.000, 0.835, 1.075]` | `[-90.0, +90.0]` | `deg` | `0.0` | `0.0` | `0.0` | `+90.0` |
| `JNT_FRONT_WHEEL_SPIN` | `JNT_FRONT_HUB_PIVOT` | `continuous_revolute` | `[1, 0, 0]` | `[0.000, 0.390, 1.075]` | `unbounded` | `deg` | `ω=v/R` | `ω=v/R` | `ω=v/R` | `ω=v/R` |

*\*`JNT_FRONT_HUB_LOCK` and `JNT_REAR_HUB_LOCK` retract to `+0.018 m` ONLY during mid-transition hub slew, then re-engage (`0.000 m`) into the `0°` or `+90°` slew-ring detent bores to carry full lateral/braking torque.*

### 3.3 `rear_powertrain` (`b3_rear_powertrain.py` — 16 Joints)

| Joint Name | Parent | Type | Axis (glTF) | World Pos (glTF, m) | Limits | Units | Cruise | Pursuit | Combat | Crab-Strafe |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| `JNT_POWERTRAIN_ATTACH` | `JNT_CHASSIS_ROOT` | `fixed_mount` | `[0, 0, 1]` | `[0.000, 0.380, -0.140]` | `[0, 0]` | `m` | `0.000` | `0.000` | `0.000` | `0.000` |
| `JNT_THRUSTER_ROOT` | `JNT_POWERTRAIN_ATTACH` | `fixed_mount` | `[0, 0, -1]` | `[0.000, 0.520, -0.640]` | `[0, 0]` | `deg` | `0.0` | `0.0` | `0.0` | `0.0` |
| `JNT_THRUSTER_PETAL_0` | `JNT_THRUSTER_ROOT` | `revolute` | `[+1.000, 0.000, 0]` | `[0.000, 0.6050, -0.640]` | `[0.0, +26.0]` | `deg` | `0.0` | `+24.0` | `0.0` | `0.0` |
| `JNT_THRUSTER_PETAL_1` | `JNT_THRUSTER_ROOT` | `revolute` | `[+0.500, -0.866025, 0]` | `[+0.07361, 0.5625, -0.640]` | `[0.0, +26.0]` | `deg` | `0.0` | `+24.0` | `0.0` | `0.0` |
| `JNT_THRUSTER_PETAL_2` | `JNT_THRUSTER_ROOT` | `revolute` | `[-0.500, -0.866025, 0]` | `[+0.07361, 0.4775, -0.640]` | `[0.0, +26.0]` | `deg` | `0.0` | `+24.0` | `0.0` | `0.0` |
| `JNT_THRUSTER_PETAL_3` | `JNT_THRUSTER_ROOT` | `revolute` | `[-1.000, 0.000, 0]` | `[0.000, 0.4350, -0.640]` | `[0.0, +26.0]` | `deg` | `0.0` | `+24.0` | `0.0` | `0.0` |
| `JNT_THRUSTER_PETAL_4` | `JNT_THRUSTER_ROOT` | `revolute` | `[-0.500, +0.866025, 0]` | `[-0.07361, 0.4775, -0.640]` | `[0.0, +26.0]` | `deg` | `0.0` | `+24.0` | `0.0` | `0.0` |
| `JNT_THRUSTER_PETAL_5` | `JNT_THRUSTER_ROOT` | `revolute` | `[+0.500, +0.866025, 0]` | `[-0.07361, 0.5625, -0.640]` | `[0.0, +26.0]` | `deg` | `0.0` | `+24.0` | `0.0` | `0.0` |
| `JNT_REAR_SPINE_ATTACH` | `JNT_SPINE_REAR_EXTEND` | `fixed_mount` | `[0, 0, 1]` | `[0.000, 0.480, -0.360]` | `[0, 0]` | `m` | `0.000` | `0.000` | `0.000` | `0.000` |
| `JNT_REAR_SWINGARM` | `JNT_REAR_SPINE_ATTACH` | `revolute` | `[1, 0, 0]` | `[0.000, 0.440, -0.440]` | `[-2.7130, +9.9073]` | `deg` | `0.0` | `+4.9519` | `0.0` | `0.0` |
| `JNT_REAR_SHOCK_UPPER` | `JNT_REAR_SPINE_ATTACH` | `two_point_track` | `[1, 0, 0]` | `[0.000, 0.680, -0.380]` | `[-25.0, +25.0]` | `deg` | `track` | `track` | `track` | `track` |
| `JNT_REAR_SHOCK_LOWER` | `JNT_REAR_SWINGARM` | `two_point_track` | `[1, 0, 0]` | `[0.000, 0.800, -0.720]` | `[-25.0, +25.0]` | `deg` | `track` | `track` | `track` | `track` |
| `JNT_REAR_PORTAL` | `JNT_REAR_SWINGARM` | `fixed_mount` | `[0, 1, 0]` | `[0.000, 0.835, -1.075]` | `[0, 0]` | `deg` | `0.0` | `0.0` | `0.0` | `0.0` |
| `JNT_REAR_HUB_LOCK` | `JNT_REAR_PORTAL` | `prismatic` | `[0, 1, 0]` | `[0.000, 0.855, -0.995]` | `[0.000, +0.018]` | `m` | `0.000` | `0.000` | `0.000` | `0.000`* |
| `JNT_REAR_HUB_PIVOT` | `JNT_REAR_PORTAL` | `revolute` | `[0, 1, 0]` | `[0.000, 0.835, -1.075]` | `[-90.0, +90.0]` | `deg` | `0.0` | `0.0` | `0.0` | `+90.0` |
| `JNT_REAR_WHEEL_SPIN` | `JNT_REAR_HUB_PIVOT` | `continuous_revolute` | `[1, 0, 0]` | `[0.000, 0.390, -1.075]` | `unbounded` | `deg` | `ω=v/R` | `ω=v/R` | `ω=v/R` | `ω=v/R` |

### 3.4 `ergonomics` (`b4_ergonomics.py` — 10 Joints)

| Joint Name | Parent | Type | Axis (glTF) | World Pos (glTF, m) | Limits | Units | Cruise | Pursuit | Combat | Crab-Strafe |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| `JNT_ERGO_ATTACH` | `JNT_CHASSIS_ROOT` | `fixed_mount` | `[0, 0, 1]` | `[0.000, 0.460, 0.000]` | `[0, 0]` | `m` | `0.000` | `0.000` | `0.000` | `0.000` |
| `JNT_SADDLE_LINK_FRONT` | `JNT_ERGO_ATTACH` | `revolute` | `[1, 0, 0]` | `[0.000, 0.670, 0.060]` | `[0.0, +80.0]` | `deg` | `0.0` | `+78.7486` | `0.0` | `0.0` |
| `JNT_SADDLE_CRADLE` | `JNT_SADDLE_LINK_FRONT` | `revolute` | `[1, 0, 0]` | `[0.000, 0.79803, 0.08257]` | `[-58.0, 0.0]` | `deg` | `0.0` | `-56.7486` | `0.0` | `0.0` |
| `JNT_SADDLE_LINK_REAR` | `JNT_ERGO_ATTACH` | `revolute` | `[1, 0, 0]` | `[0.000, 0.640, -0.260]` | `[0.0, +58.0]` | `deg` | `0.0` | `+55.3456` | `0.0` | `0.0` |
| `JNT_HANDLEBAR_STEER_L` | `JNT_ERGO_ATTACH` | `revolute` | `[0, 0.913545, -0.406737]` | `[+0.230, 0.800, 0.300]` | `[-28.0, +28.0]` | `deg` | `0.0` | `0.0` | `0.0` | `0.0` |
| `JNT_HANDLEBAR_STEER_R` | `JNT_ERGO_ATTACH` | `revolute` | `[0, 0.913545, -0.406737]` | `[-0.230, 0.800, 0.300]` | `[-28.0, +28.0]` | `deg` | `0.0` | `0.0` | `0.0` | `0.0` |
| `JNT_HANDLEBAR_TUCK_L` | `JNT_HANDLEBAR_STEER_L` | `revolute` | `[1, 0, 0]` | `[+0.230, 0.800, 0.300]` | `[0.0, +14.0]` | `deg` | `0.0` | `+12.0` | `0.0` | `0.0` |
| `JNT_HANDLEBAR_TUCK_R` | `JNT_HANDLEBAR_STEER_R` | `revolute` | `[1, 0, 0]` | `[-0.230, 0.800, 0.300]` | `[0.0, +14.0]` | `deg` | `0.0` | `+12.0` | `0.0` | `0.0` |
| `JNT_FOOTPEG_SLIDE_L` | `JNT_ERGO_ATTACH` | `prismatic` | `[0, 0.316228, -0.948683]` | `[+0.280, 0.310, -0.220]` | `[0.000, +0.080]` | `m` | `0.000` | `+0.080` | `0.000` | `0.000` |
| `JNT_FOOTPEG_SLIDE_R` | `JNT_ERGO_ATTACH` | `prismatic` | `[0, 0.316228, -0.948683]` | `[-0.280, 0.310, -0.220]` | `[0.000, +0.080]` | `m` | `0.000` | `+0.080` | `0.000` | `0.000` |

### 3.5 `armor_aero` (`b5_armor_aero.py` — 9 Joints)

| Joint Name | Parent | Type | Axis (glTF) | World Pos (glTF, m) | Limits | Units | Cruise | Pursuit | Combat | Crab-Strafe |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| `JNT_ARMOR_ATTACH` | `JNT_CHASSIS_ROOT` | `fixed_mount` | `[0, 0, 1]` | `[0.000, 0.460, 0.000]` | `[0, 0]` | `m` | `0.000` | `0.000` | `0.000` | `0.000` |
| `JNT_COWL_NOSE` | `JNT_ARMOR_ATTACH` | `revolute` | `[1, 0, 0]` | `[0.000, 0.820, 0.520]` | `[-6.0, +16.0]` | `deg` | `0.0` | `+14.0` | `0.0` | `0.0` |
| `JNT_BAY_DOOR_L` | `JNT_ARMOR_ATTACH` | `revolute` | `[0, 0, +1]` | `[+0.200, 0.740, 0.440]` | `[0.0, +75.0]` | `deg` | `0.0` | `0.0` | `+72.0` | `0.0` |
| `JNT_BAY_DOOR_R` | `JNT_ARMOR_ATTACH` | `revolute` | `[0, 0, -1]` | `[-0.200, 0.740, 0.440]` | `[0.0, +75.0]` | `deg` | `0.0` | `0.0` | `+72.0` | `0.0` |
| `JNT_AERO_FLAP_L` | `JNT_ARMOR_ATTACH` | `revolute` | `[1, 0, 0]` | `[+0.240, 0.660, -0.180]` | `[-12.0, +42.0]` | `deg` | `0.0` | `-10.0` | `+15.0` | `0.0` |
| `JNT_AERO_FLAP_R` | `JNT_ARMOR_ATTACH` | `revolute` | `[1, 0, 0]` | `[-0.240, 0.660, -0.180]` | `[-12.0, +42.0]` | `deg` | `0.0` | `-10.0` | `+15.0` | `0.0` |
| `JNT_RADIATOR_LOUVER_L` | `JNT_ARMOR_ATTACH` | `revolute` | `[0, -1, 0]` | `[+0.290, 0.460, 0.080]` | `[0.0, +35.0]` | `deg` | `+18.0` | `0.0` | `+32.0` | `+22.0` |
| `JNT_RADIATOR_LOUVER_R` | `JNT_ARMOR_ATTACH` | `revolute` | `[0, +1, 0]` | `[-0.290, 0.460, 0.080]` | `[0.0, +35.0]` | `deg` | `+18.0` | `0.0` | `+32.0` | `+22.0` |
| `JNT_GRAPPLE_HATCH` | `JNT_ARMOR_ATTACH` | `revolute` | `[-1, 0, 0]` | `[0.000, 0.830, 0.340]` | `[0.0, +95.0]` | `deg` | `0.0` | `0.0` | `+95.0` | `0.0` |

### 3.6 `weapons` (`b6_weapons.py` — 13 Joints)

| Joint Name | Parent | Type | Axis (glTF) | World Pos (glTF, m) | Limits | Units | Cruise | Pursuit | Combat | Crab-Strafe |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| `JNT_WEAPONS_ATTACH` | `JNT_CHASSIS_ROOT` | `fixed_mount` | `[0, 0, 1]` | `[0.000, 0.460, 0.000]` | `[0, 0]` | `m` | `0.000` | `0.000` | `0.000` | `0.000` |
| `JNT_CANNON_RAIL_L` | `JNT_WEAPONS_ATTACH` | `prismatic` | `[0, 0, 1]` | `[+0.280, 0.680, 0.460]` | `[0.000, +0.220]` | `m` | `0.000` | `0.000` | `+0.220` | `0.000` |
| `JNT_CANNON_RAIL_R` | `JNT_WEAPONS_ATTACH` | `prismatic` | `[0, 0, 1]` | `[-0.280, 0.680, 0.460]` | `[0.000, +0.220]` | `m` | `0.000` | `0.000` | `+0.220` | `0.000` |
| `JNT_CANNON_YAW_L` | `JNT_CANNON_RAIL_L` | `revolute` | `[0, 1, 0]` | `[+0.280, 0.680, 0.460]` | `[-6.0, +15.0]` | `deg` | `0.0` | `0.0` | `0.0` | `0.0` |
| `JNT_CANNON_YAW_R` | `JNT_CANNON_RAIL_R` | `revolute` | `[0, 1, 0]` | `[-0.280, 0.680, 0.460]` | `[-15.0, +6.0]` | `deg` | `0.0` | `0.0` | `0.0` | `0.0` |
| `JNT_CANNON_PITCH_L` | `JNT_CANNON_YAW_L` | `revolute` | `[1, 0, 0]` | `[+0.280, 0.680, 0.460]` | `[-12.0, +12.0]` | `deg` | `0.0` | `0.0` | `0.0` | `0.0` |
| `JNT_CANNON_PITCH_R` | `JNT_CANNON_YAW_R` | `revolute` | `[1, 0, 0]` | `[-0.280, 0.680, 0.460]` | `[-12.0, +12.0]` | `deg` | `0.0` | `0.0` | `0.0` | `0.0` |
| `JNT_CANNON_RECOIL_L` | `JNT_CANNON_PITCH_L` | `prismatic` | `[0, 0, 1]` | `[+0.280, 0.680, 0.540]` | `[-0.055, 0.000]` | `m` | `0.000` | `0.000` | `0.000` | `0.000` |
| `JNT_CANNON_RECOIL_R` | `JNT_CANNON_PITCH_R` | `prismatic` | `[0, 0, 1]` | `[-0.280, 0.680, 0.540]` | `[-0.055, 0.000]` | `m` | `0.000` | `0.000` | `0.000` | `0.000` |
| `JNT_GRAPPLE_ELEVATE` | `JNT_WEAPONS_ATTACH` | `prismatic` | `[0, 1, 0]` | `[0.000, 0.790, 0.420]` | `[0.000, +0.085]` | `m` | `0.000` | `0.000` | `+0.085` | `0.000` |
| `JNT_OPTICS_SHROUD_L` | `JNT_GRAPPLE_ELEVATE` | `revolute` | `[0, 0, -1]` | `[+0.055, 0.790, 0.420]` | `[0.0, +48.0]` | `deg` | `0.0` | `0.0` | `+45.0` | `0.0` |
| `JNT_OPTICS_SHROUD_R` | `JNT_GRAPPLE_ELEVATE` | `revolute` | `[0, 0, +1]` | `[-0.055, 0.790, 0.420]` | `[0.0, +48.0]` | `deg` | `0.0` | `0.0` | `+45.0` | `0.0` |
| `JNT_OPTICS_TURRET_YAW` | `JNT_GRAPPLE_ELEVATE` | `revolute` | `[0, 1, 0]` | `[0.000, 0.815, 0.420]` | `[-45.0, +45.0]` | `deg` | `0.0` | `0.0` | `0.0` | `0.0` |

---

## 4. Exact Ground-Contact Trigonometry Proof (Ride-Height Drop Compensation)

When the chassis drops by `Δy_chassis < 0` (Pursuit target: **`Δy_chassis = -0.055 m`**), both swingarm pivots drop rigidly with the chassis by `Δy_chassis`. To hold both tire contact patches strictly at **`y_contact = y_axle - R_tire = 0.0000 m`** (`R_tire = 0.390 m`, `y_axle_target = 0.390 m`), each swingarm MUST rotate upward in the chassis frame to raise its axle by exact `-Δy_chassis = +0.055 m`.

### 4.1 Front Swingarm Derivation (`JNT_FRONT_SWINGARM`)

Given nominal Cruise coordinates projected to the YZ symmetry plane:
- Pivot `P_f`: `y_fp = 0.580 m`, `z_fp = 0.620 m` (`DATUM_FRONT_SWINGARM_PIVOT_L/R`)
- Axle `A_f`: `y_fa = 0.390 m`, `z_fa = 1.075 m` (`DATUM_FRONT_AXLE`)
- Relative vector at Cruise:
  $$\Delta y_{f0} = 0.390 - 0.580 = -0.190\text{ m}, \qquad \Delta z_{f0} = 1.075 - 0.620 = +0.455\text{ m}$$
- Effective rigid arm length:
  $$L_f = \sqrt{(-0.190)^2 + (0.455)^2} = \sqrt{0.0361 + 0.207025} = 0.493077\text{ m}$$
- Nominal elevation angle from `+Z` toward `+Y`:
  $$\alpha_{f0} = \operatorname{atan2}(-0.190,\; 0.455) = -0.395572\text{ rad} = -22.6646^\circ$$
- Target relative vertical offset for chassis heave `Δy_chassis = -0.055 m`:
  $$\Delta y_{f1} = \Delta y_{f0} - \Delta y_{\text{chassis}} = -0.190 - (-0.055) = -0.135\text{ m}$$
- New elevation angle:
  $$\alpha_{f1} = \arcsin\!\left(\frac{-0.135}{0.493077}\right) = -0.277333\text{ rad} = -15.8900^\circ$$
- Required glTF **`+X` rotation** (since positive `+X` pitches forward `+Z` *downward*, upward axle lift is **negative**):
  $$\theta_{x,f} = -(\alpha_{f1} - \alpha_{f0}) = -(+0.118239\text{ rad}) = \mathbf{-0.118239\text{ rad} = -6.7746^\circ}$$
- **Exact Forward-Kinematics Verification:**
  $$y_{\text{axle,world}} = (0.580 - 0.055) + \left(-0.190\cos\theta_{x,f} - 0.455\sin\theta_{x,f}\right) = 0.525 - 0.135000 = \mathbf{0.390000\text{ m}}$$
  $$y_{\text{contact,front}} = 0.390000 - 0.390000 = \mathbf{0.0000\text{ mm}}$$
- **Horizontal Swingarm Arc Shift:**
  $$\Delta z_{f1} = L_f \cos\alpha_{f1} = 0.474236\text{ m} \implies \delta z_f = 0.474236 - 0.455000 = \mathbf{+19.236\text{ mm}}\text{ (forward)}$$

### 4.2 Rear Swingarm Derivation (`JNT_REAR_SWINGARM`)

Given nominal Cruise coordinates projected to the YZ symmetry plane:
- Pivot `P_r`: `y_rp = 0.440 m`, `z_rp = -0.440 m` (`DATUM_REAR_SWINGARM_PIVOT_L/R`)
- Axle `A_r`: `y_ra = 0.390 m`, `z_ra = -1.075 m` (`DATUM_REAR_AXLE`)
- Relative vector at Cruise:
  $$\Delta y_{r0} = 0.390 - 0.440 = -0.050\text{ m}, \qquad \Delta z_{r0} = -1.075 - (-0.440) = -0.635\text{ m}$$
- Effective rigid arm length:
  $$L_r = \sqrt{(-0.050)^2 + (-0.635)^2} = \sqrt{0.0025 + 0.403225} = 0.636965\text{ m}$$
- Nominal elevation angle from `-Z` toward `+Y`:
  $$\alpha_{r0} = \operatorname{atan2}(-0.050,\; +0.635) = -0.078578\text{ rad} = -4.5022^\circ$$
- Target relative vertical offset for `Δy_chassis = -0.055 m`:
  $$\Delta y_{r1} = -0.050 - (-0.055) = +0.005\text{ m}\quad(\text{passes slightly above horizontal})$$
- New elevation angle:
  $$\alpha_{r1} = \arcsin\!\left(\frac{+0.005}{0.636965}\right) = +0.007850\text{ rad} = +0.4498^\circ$$
- Required glTF **`+X` rotation** (since positive `+X` lifts rearward `-Z` *upward*, upward axle lift is **positive**):
  $$\theta_{x,r} = +(\alpha_{r1} - \alpha_{r0}) = \mathbf{+0.086428\text{ rad} = +4.9519^\circ}$$
- **Exact Forward-Kinematics Verification:**
  $$y_{\text{axle,world}} = (0.440 - 0.055) + \left(-0.050\cos\theta_{x,r} - (-0.635)\sin\theta_{x,r}\right) = 0.385 + 0.005000 = \mathbf{0.390000\text{ m}}$$
  $$y_{\text{contact,rear}} = 0.390000 - 0.390000 = \mathbf{0.0000\text{ mm}}$$
- **Horizontal Swingarm Arc Shift:**
  $$\Delta z_{r1} = -L_r \cos\alpha_{r1} = -0.636946\text{ m} \implies \delta z_r = -0.636946 - (-0.635000) = \mathbf{-1.946\text{ mm}}\text{ (rearward)}$$

### 4.3 Combined Wheelbase Arc Delta & Full Suspension Travel Table

Because both swingarms flatten toward horizontal during the `-0.055 m` Pursuit drop, their arcs lengthen the wheelbase by:
$$\delta\text{WB}_{\text{arc}} = \delta z_f - \delta z_r = +19.236\text{ mm} - (-1.946\text{ mm}) = \mathbf{+21.182\text{ mm}}$$
$$\text{WB}_{\text{Pursuit,effective}} = 2.150 + 0.140 + 0.080 + 0.021182 = \mathbf{2.39118\text{ m}}$$

| Suspension State | `Δy_chassis` | Front `θ_x` | Front `δz` | Rear `θ_x` | Rear `δz` | Net Arc `δWB` | Tire Contact Error |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Full Rebound** | `+0.030 m` | `+3.8342° (+0.066919 rad)` | `-13.72 mm` | `-2.7130° (-0.047350 rad)` | `+3.08 mm` | `-16.80 mm` | `0.000 mm` |
| **Cruise / Nominal** | `0.000 m` | `0.0000° (0.000000 rad)` | `0.00 mm` | `0.0000° (0.000000 rad)` | `0.00 mm` | `0.00 mm` | `0.000 mm` |
| **Pursuit Drop** | `-0.055 m` | `-6.7746° (-0.118239 rad)` | `+19.24 mm` | `+4.9519° (+0.086428 rad)` | `-1.95 mm` | `+21.18 mm` | `≤ 0.001 mm` |
| **Full Bump (110 mm)** | `-0.110 m` | `-13.3272° (-0.232604 rad)` | `+31.54 mm` | `+9.9073° (+0.172915 rad)` | `+0.87 mm` | `+30.68 mm` | `0.000 mm` |

> **Runtime Rule for `src/core/kinematics.ts`:** Never linearly interpolate `θ_x(t)` while linearly interpolating `Δy_chassis(t)`—evaluate the exact `asin((Δy_0 - Δy_chassis(t)) / L)` formula every frame so tires remain locked to `y = 0.0000 m` throughout the entire `t ∈ [0, 1]` transition.

### 4.4 Two-Point Damper Stroke Integrity Check

| Damper Assembly | Upper Pin (glTF) | Lower Pin (glTF) | `L_cruise` | `L_pursuit` (`ΔL`) | `L_bump` (`ΔL`) | `L_rebound` | Total Stroke | Barrel Length | Motion Ratio |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Front Twin Coil-Overs (L/R)** | `[±0.15, 0.74, 0.54]` | `[±0.15, 0.83, 0.82]` | `294.1 mm` | `273.1 mm (-21.0)` | `252.6 mm (-41.5)` | `305.9 mm` | `53.3 mm` | `150.0 mm` | `2.65 : 1` |
| **Rear Cantilever Monoshock** | `[0.00, 0.68, -0.38]` | `[0.00, 0.80, -0.72]` | `360.6 mm` | `339.4 mm (-21.2)` | `318.6 mm (-41.9)` | `372.2 mm` | `53.6 mm` | `185.0 mm` | `2.62 : 1` |

Both dampers satisfy `total_stroke < 0.36 × barrel_length`, guaranteeing zero piston pull-out or rear-cap punch-through across all extremes.

---

## 5. Planar Four-Bar Saddle & Chest-Support Linkage (`0° → +22.000°`)

Mounted between fixed chassis datums `A = [0, 0.67, 0.06]` (`DATUM_SADDLE_PIVOT_FRONT`) and `D = [0, 0.64, -0.26]` (`DATUM_SADDLE_PIVOT_REAR`, ground span `L_0 = 0.32140 m`), twin identical machined rockers (`L_1 = L_3 = 0.1300 m`) carry the saddle + armored chest-support cradle coupler (`L_2 = 0.44839 m`):

- **Cruise (`t = 0`):** `B_0 = [0, 0.79803, 0.08257]` (`θ_1 = 80.0°` from `+Z`), `C_0 = [0, 0.72356, -0.35959]` (`θ_3 = 140.0°`). Saddle midpoint height `y = 0.7608 m` (within `0.8 mm` of `0.76 m` spec).
- **Pursuit (`t = 1`):** `JNT_SADDLE_LINK_FRONT` rotates **`+78.7486°`** around `+X` (`B_1 = [0, 0.67284, 0.18997]`), `JNT_SADDLE_LINK_REAR` rotates **`+55.3456°`** around `+X` (`C_1 = [0, 0.76943, -0.24789]`), and local `JNT_SADDLE_CRADLE` rotates **`-56.7486°`** relative to `JNT_SADDLE_LINK_FRONT` → exact net world pitch **`+78.7486° - 56.7486° = +22.0000°`** forward prone tuck!
- **Transmission Angle & Closure Integrity:** Across 101 continuous evaluation steps `t ∈ [0, 1]`, transmission angle stays strictly within **`μ ∈ [49.6°, 83.0°]`** (ideal mechanical advantage, zero toggle risk) and loop-closure error is **`0.000000 mm`**.

---

## 6. Mode-by-Mode Pose Summary & Numerical Clearance Verification

### 6.1 Operational Modes Comparison

| Metric | `cruise` | `pursuit` | `combat` | `crab_strafe` |
| :--- | :--- | :--- | :--- | :--- |
| **Front / Rear Spine Extension** | `0.00 / 0.00 m` | `+0.14 / -0.08 m` | `+0.04 / 0.00 m` | `+0.10 / -0.10 m` |
| **Wheelbase (Spine / Effective)** | `2.150 / 2.150 m` | `2.370 / 2.391 m` | `2.190 / 2.190 m` | `2.350 / 2.350 m` |
| **Chassis Ride Height / Clearance** | `0.000 / 0.190 m` | `-0.055 / 0.135 m` | `0.000 / 0.190 m` | `0.000 / 0.190 m` |
| **Front / Rear Swingarm Pitch (`+X`)** | `0.00° / 0.00°` | `-6.7746° / +4.9519°` | `0.00° / 0.00°` | `0.00° / 0.00°` |
| **Hub-Pivot Angle (`+Y`)** | `0°` (locked) | `0°` (locked) | `0°` (locked) | **`+90°`** (re-locked) |
| **Saddle Pitch / Footpeg Shift** | `0° / 0 mm` | **`+22.0°` / `+80 mm`** | `0° / 0 mm` | `0° / 0 mm` |
| **Nose Cowl / Aero Flaps / Louvers** | `0° / 0° / +18°` | **`+14° / -10° / 0°`** | `0° / +15° / +32°` | `0° / 0° / +22°` |
| **Thruster Petals (6x)** | `0°` (closed) | **`+24°`** (open) | `0°` (closed) | `0°` (closed) |
| **Bay Doors / Cannons / Grapple** | Stowed | Stowed | **`+72°` / `+0.22 m` / `+0.085 m` (+45° shrouds)** | Stowed |

### 6.2 Verified Numerical Clearances (All Margins Strictly Positive)

| Interference Pair Checked | Governing Bounds (glTF, m) | Computed Margin |
| :--- | :--- | ---: |
| **Crab-Strafe:** Front tire 90° swept corner (`R_diag = 0.4429 m` around `z=+1.175`) vs fixed chassis front bulkhead (`z=+0.560`) | `z_tire_min = +0.7321` vs `z_chassis = +0.5600` | **`+172.1 mm`** |
| **Crab-Strafe:** Front tire 90° swept corner vs fixed lower armor cowl (`z=+0.600` below `y=0.780`) | `z_tire_min = +0.7321` vs `z_cowl = +0.6000` | **`+132.1 mm`** |
| **Crab-Strafe:** Rear tire 90° swept corner (`R_diag = 0.4429 m` around `z=-1.175`) vs fixed chassis rear core (`z=-0.580`) | `z_tire_max = -0.7321` vs `z_chassis = -0.5800` | **`+152.1 mm`** |
| **Crab-Strafe:** Rear tire swept shoulder (`y=0.435`, `r_swept=0.4406`) vs closed thruster petal tips (`z=-0.710`) | `z_tire_max = -0.7344` vs `z_petal = -0.7100` | **`+24.3 mm`** |
| **Crab-Strafe:** Front tire swept shoulder (`y=0.540`, `r_swept=0.4168`) vs steering head tube (`z=+0.6980`, `r=0.036`) | `z_tire_min = +0.7582` vs `z_tube = +0.7340` | **`+24.3 mm`** |
| **Crab-Strafe:** Rear tire 90° swept volume vs cantilevered rear monoshock (`r=0.032 m` along full length) | Entire damper above/ahead of tire cylinder | **`+171.3 mm`** |
| **All Modes:** Overhead portal trunnion crown (`y=0.835`) above tire crown (`y=0.780`) | `0.835 - 0.780` | **`+55.0 mm`** |
| **Combat:** Open `72°` gullwing bay door bottom-inner edge (`x=0.408, y=0.799`) vs cannon receiver (`x=0.28, y=0.68, r=0.045`) | Euclidean gap outside receiver radius | **`+129.6 mm`** |
| **Combat:** Deployed 40mm barrel (`r=0.028, L=0.24`) at worst inward yaw (`-6°` L / `+6°` R) + `+12°` down pitch vs straight front tire (`z=1.115`) | 3D barrel-to-tire cylinder gap | **`+17.5 mm`** |
| **Combat:** Deployed 40mm barrel at neutral gimbal (`0°, 0°`) vs front tire at full `+28°` steering lock | 3D barrel-to-steered-tire gap | **`+24.7 mm`** |
| **Combat:** Open `+95°` grapple hatch tip (`y=0.970, z=0.328`) vs elevated grapple pod rear (`z=0.365`) | `0.3650 - 0.3278` | **`+37.2 mm`** |
| **Pursuit:** Tucked `+14°` nose cowl tip (`y_world=0.726, z=0.758`) vs Pursuit front tire rear tread (`z=1.234 - 0.390 = 0.844`) | `0.8442 - 0.7577` | **`+86.5 mm`** |
| **Pursuit / Crab:** Telescoping spine rail structural overlap at max stroke (`+0.14 m` front / `-0.10 m` rear) | Front `200 / 340 mm` (`58.8%`), Rear `200 / 300 mm` (`66.7%`) | **`200.0 mm`** |

---

## 7. Required `specs/datums.json` Refinements (`datum_updates`)

During full 3D pairwise proximity and 90° hub-pivot swept-volume auditing of `specs/datums.json`, **five genuine geometric conflicts** and **one rake inaccuracy** were discovered and resolved cleanly in `specs/_t1_kinematics.json → datum_updates`:

| Datum | Original (`datums.json`) | Refined (`datum_updates`) | Engineering Justification |
| :--- | :--- | :--- | :--- |
| `DATUM_STEERING_HEAD_TOP` | `[0.00, 0.78, 0.56]` | **`[0.00, 0.76, 0.50]`** | Original pair had `23.20°` rake (not `24.00°`); updated pair locks exact **`24.000°`** rake (`240.8 mm` bearing span) and clears nose cowl hinge by `+63.2 mm`. |
| `DATUM_STEERING_HEAD_BOT` | `[0.00, 0.50, 0.68]` | **`[0.00, 0.54, 0.59795]`** | Eliminates **`-74.1 mm`** collision between `r=36 mm` head tube and 90° Crab-Strafe front tire sweep → **`+24.3 mm`** clearance. |
| `DATUM_FRONT_SHOCK_LOWER_L/R` | *(new)* | **`[±0.15, 0.83, 0.82]`** | Anchors twin front coil-overs to the upper swan-neck swingarm arch (`+50 mm` above tire crown, `2.65:1` motion ratio, zero 90° tire interference). |
| `DATUM_REAR_SHOCK_LOWER` | `[0.00, 0.46, -0.66]` | **`[0.00, 0.80, -0.72]`** | Eliminates dual collision with thruster nozzle (`63.2 mm` proximity) AND 90° rear tire sweep (`-22.4 mm`) → **`+171.3 mm`** tire clearance & `2.62:1` motion ratio. |
| `DATUM_HANDLEBAR_BASE_L/R` | `[±0.22, 0.74, 0.44]` | **`[±0.23, 0.80, 0.30]`** | Eliminates **`20.0 mm`** overlap with `DATUM_BAY_DOOR_HINGE_L/R ([±0.20, 0.74, 0.44])`, opening `155.2 mm` bay-door clearance and realistic forearm reach. |
| `DATUM_WEAPON_BAY_MOUNT_L/R` | `[±0.24, 0.63, 0.46]` | **`[±0.28, 0.68, 0.46]`** | Prevents deployed 40mm barrel (`r=28 mm`) from grazing front tire sidewall (`+2.0 mm` old margin at `0°` yaw) → **`+17.5 mm`** at worst gimbal, **`+24.7 mm`** at full `+28°` steer, still strictly inside closed bay (`x ≤ 0.36`). |
| `DATUM_GRAPPLE_MOUNT` | `[0.00, 0.79, 0.48]` | **`[0.00, 0.79, 0.42]`** | Opens `104.4 mm` clearance behind nose cowl hinge (`z=0.52`) and `85.4 mm` behind steering head top for vertical `+0.085 m` pod lift. |
| `DATUM_GRAPPLE_HATCH_HINGE` | *(new)* | **`[0.00, 0.83, 0.34]`** | Exact rear hinge for upper-spine grapple cover hatch (`+95°` opening clears elevated pod by `+37.2 mm`). |
| `DATUM_SADDLE_CRADLE_FRONT/REAR` | *(new)* | **`[0, 0.79803, 0.08257]` / `[0, 0.72356, -0.35959]`** | Locks exact `0.000 mm` four-bar loop-closure pins shared by `b4_ergonomics.py` and `src/core/kinematics.ts`. |
