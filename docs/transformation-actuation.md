# Batpod MK-IV — Actuation, Hydraulics, Telemetry & Sensory Choreography Specification

> **Owner**: Agent T3 — Actuation, Hydraulics, Telemetry & Sensory Choreographer  
> **Machine-Readable Contract**: [`specs/_t3_actuation.json`](../specs/_t3_actuation.json)  
> **Datum Baseline**: [`specs/datums.json`](../specs/datums.json) · [`modeling/common/materials.py`](../modeling/common/materials.py)  
> **Canonical Coordinate Frame (glTF / Three.js)**: Meters (`1.0 = 1.0 m`), `+Y` Up (`y = 0.000` ground plane), `+Z` Forward, `+X` Rider's Left (symmetric across `X = 0`).

---

## 1. Physical Actuator Inventory & Hydraulic Compliance Proofs

Every moving subsystem on the Batpod MK-IV maps directly to a grounded physical actuator with an unbroken structural load path back to the central carbon-titanium spine (`B1`). All linear and hydraulic cylinders strictly satisfy:

$$\text{stroke} = L_{\max} - L_{\min} < 0.75 \times L_{\text{barrel}}$$

with positive retracted rod clearance (clevis never strikes the gland collar) and positive extended internal bore overlap (piston head never exits the barrel or cants in the bushing).

### 1.1 Master Actuator Inventory Table

| Actuator ID | Subsystem | Type & Qty | Driven Joint(s) | Datum / Anchor Reference (glTF m) | Range / Stroke | Easing Profile | Peak Force / Torque |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`ACT_SPINE_FRONT_HYD`** | B1 Chassis | Dual 2-pt hydraulic (`×2`) | `JNT_SPINE_FRONT_TELESCOPE` | `DATUM_SPINE_FRONT_RAIL_BASE` (`[±0.085, 0.560, 0.020 → 0.560]`) | `0 → +0.060 m` (Crab) / `+0.120 m` (Pursuit) | `hydraulic_heavy` | `44.2 kN` @ `280 bar` |
| **`ACT_SPINE_REAR_HYD`** | B1 Chassis | Central 2-pt hydraulic (`×1`) | `JNT_SPINE_REAR_TELESCOPE` | `DATUM_SPINE_REAR_RAIL_BASE` (`[0.0, 0.520, -0.060 → -0.450]`) | `0 → -0.060 m` (Pursuit & Crab) | `hydraulic_heavy` | `34.8 kN` @ `280 bar` |
| **`ACT_FRONT_SHOCK_L/R`** | B2 Front | Twin coil-over + active hydraulic preload (`×2`) | `JNT_FRONT_SWINGARM_PIVOT`, `JNT_FRONT_SHOCK_L/R_*` | `DATUM_FRONT_SHOCK_UPPER_L/R` `[±0.150, 0.740, 0.540]` ↔ Upper Portal Fork Lug `[±0.250, 0.820, 0.880]` | `0.0592 m` damper stroke (`0.165 m` wheel travel) | `hydraulic_heavy` | `115 N/mm` spring; `220 bar` preload |
| **`ACT_REAR_MONOSHOCK`** | B3 Rear | Progressive rising-rate monoshock + preload (`×1`) | `JNT_REAR_SWINGARM_PIVOT`, `JNT_REAR_SHOCK_*` | `DATUM_REAR_SHOCK_UPPER` `[0, 0.680, -0.380]` ↔ `DATUM_REAR_SHOCK_LOWER` `[0, 0.460, -0.660]` | `0.0412 m` direct / `0.0560 m` rising-rate stroke | `hydraulic_heavy` | `168 N/mm` spring; `235 bar` preload |
| **`ACT_HUB_ROTARY_FRONT`** | B2 Front | 100:1 Harmonic-drive servo drum + 2 shear pins (`×1`) | `JNT_FRONT_HUB_PIVOT` | `DATUM_FRONT_PORTAL_TRUNNION` `[0, 0.835, 1.075 (+ext)]` | `[-90°, +90°]` around `+Y` (locks `-90°/0°/+90°`) | `hydraulic_heavy` / `lock_pin_snap` | `480 N·m` (`2.67×` scrub SF); `169.3 kN` pin shear |
| **`ACT_HUB_ROTARY_REAR`** | B3 Rear | 100:1 Harmonic-drive servo drum + 2 shear pins (`×1`) | `JNT_REAR_HUB_PIVOT` | `DATUM_REAR_PORTAL_TRUNNION` `[0, 0.835, -1.075 (-ext)]` | `[-90°, +90°]` around `+Y` (locks `-90°/0°/+90°`) | `hydraulic_heavy` / `lock_pin_snap` | `480 N·m` (`2.67×` scrub SF); `169.3 kN` pin shear |
| **`ACT_SADDLE_FOURBAR_HYD`** | B4 Ergonomics | Compact 2-pt hydraulic on 4-bar rear rocker (`×1`) | `JNT_SADDLE_REAR_ROCKER`, `JNT_SADDLE_FRONT_ROCKER`, `JNT_SADDLE_PAN` | `DATUM_SADDLE_PIVOT_FRONT/REAR`; cyl `[0, 0.595, -0.020]` ↔ rocker lug | `0.0569 m` stroke → `0° → +22.0°` saddle pitch | `hydraulic_heavy` | `8.4 kN` @ `210 bar` |
| **`ACT_BAY_DOOR_SERVOS_L/R`** | B5 Armor | Hollow-shaft planetary hinge servo + dual-link (`×2`) | `JNT_BAY_DOOR_L`, `JNT_BAY_DOOR_R` | `DATUM_BAY_DOOR_HINGE_L/R` `[±0.200, 0.740, 0.440]` | `0° → ±68.0°` around `+Z` (`+25 mm` outboard link) | `servo_snappy` / `lock_pin_snap` | `42 N·m` @ `105°/s` |
| **`ACT_CANNON_LEAD_SCREWS_L/R`** | B6 Weapons | Rolled ball-screw linear rail + recoil buffer (`×2`) | `JNT_CANNON_L/R_RAIL`, `JNT_CANNON_L/R_RECOIL` | `DATUM_WEAPON_BAY_MOUNT_L/R` `[±0.240, 0.630, 0.460 → 0.680]` | `+0.220 m` rail stroke; `0.055 m` recoil buffer | `lead_screw_linear` / `lock_pin_snap` | `3.6 kN` @ `0.20 m/s` (`2400 RPM`) |
| **`ACT_CANNON_GIMBAL_SERVOS`** | B6 Weapons | Dual-axis pancake direct-drive gimbals (`×4` axes) | `JNT_CANNON_L/R_YAW`, `JNT_CANNON_L/R_PITCH` | Deployed gimbal pivots `[±0.295, 0.630, 0.680]` | Pitch `[-12°, +12°]`; Yaw `[-5°, +15°]` L / `[-15°, +5°]` R | `servo_snappy` | `32 N·m`/axis @ `140°/s` |
| **`ACT_GRAPPLE_LIFTER`** | B6 Weapons | Micro-leadscrew crossed-scissor lifter (`×1`) | `JNT_GRAPPLE_LIFT` | `DATUM_GRAPPLE_MOUNT` `[0, 0.790 → 0.885, 0.480]` | `+0.095 m` vertical lift (`0.0863 m` screw travel) | `lead_screw_linear` | `650 N` @ `0.095 m/s` |
| **`ACT_THRUSTER_IRIS_RING`** | B3 Rear | Concentric cam-slotted 8-petal sync ring (`×1`) | `JNT_THRUSTER_IRIS_RING`, `JNT_THRUSTER_PETAL_0..7` | `DATUM_THRUSTER_NOZZLE` `[0, 0.520, -0.640]` | `0° → 24°` ring → `0° → +18°` petal splay (`Ø116→164 mm`) | `servo_snappy` | `55 N·m` (`0.64 s` sweep) |
| **`ACT_AERO_FLAP_SERVOS_L/R`** | B5 Armor | High-speed direct-drive flap / air-brake servos (`×2`) | `JNT_AERO_FLAP_L`, `JNT_AERO_FLAP_R` | `DATUM_AERO_FLAP_HINGE_L/R` `[±0.240, 0.660, -0.180]` | `0°` Pursuit / `8°` Cruise / `18°` Combat / `48°` Air-Brake | `servo_snappy` | `28 N·m` @ `240°/s` (`0.20 s` brake) |

> **Wheelbase Split Accounting**:  
> - **Cruise & Combat**: Front `+0.000 m`, Rear `-0.000 m` → Wheelbase = `2.150 m`.  
> - **Crab-Strafe**: Front `+0.060 m`, Rear `-0.060 m` → Wheelbase = `2.270 m` (`+0.120 m` symmetric stretch preserves CG centering at `z = 0.000 m` for zero-radius spin turns!).  
> - **Pursuit**: Front `+0.120 m`, Rear `-0.060 m` → Wheelbase = `2.330 m` (`+0.180 m` stretch; rear spine reuses the exact same `-0.060 m` mechanical lock detent as Crab-Strafe!).

---

### 1.2 Hydraulic & Linear Stroke Compliance Proofs (`stroke < 0.75 * barrel_length`)

| Actuator ID | `min_span` (m) | `max_span` (m) | `stroke` (mm) | `barrel_length` (mm) | `0.75 × barrel` (mm) | Ratio (`stroke / barrel`) | Margin Below 75% (mm) | Retracted Exposed Rod (mm) | Extended Internal Overlap (mm) | Result |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`ACT_SPINE_FRONT_HYD`** | `0.4200` | `0.5400` | `120.00` | `340.0` | `255.0` | **`35.29%`** | **`+135.0 mm`** | `+32.0 mm` | `+120.0 mm` | **PASS** |
| **`ACT_SPINE_REAR_HYD`** | `0.3300` | `0.3900` | `60.00` | `250.0` | `187.5` | **`24.00%`** | **`+127.5 mm`** | `+36.0 mm` | `+102.0 mm` | **PASS** |
| **`ACT_FRONT_SHOCK_L/R`** | `0.3152` | `0.3744` | `59.20` | `215.0` | `161.3` | **`27.53%`** | **`+102.0 mm`** | `+72.2 mm` | `+91.8 mm` | **PASS** |
| **`ACT_REAR_MONOSHOCK` (direct)** | `0.3220` | `0.3632` | `41.20` | `210.0` | `157.5` | **`19.62%`** | **`+116.3 mm`** | `+84.0 mm` | `+98.0 mm` | **PASS** |
| **`ACT_REAR_MONOSHOCK` (rising-rate)** | `0.3072` | `0.3632` | `56.00` | `210.0` | `157.5` | **`26.67%`** | **`+101.5 mm`** | `+69.2 mm` | `+83.2 mm` | **PASS** |
| **`ACT_SADDLE_FOURBAR_HYD`** | `0.2821` | `0.3390` | `56.90` | `165.0` | `123.8` | **`34.48%`** | **`+66.9 mm`** | `+87.1 mm` | `+64.1 mm` | **PASS** |
| **`ACT_CANNON_LEAD_SCREWS_L/R`** | `0.1600`* | `0.3800`* | `220.00` | `380.0` (rail) | `285.0` | **`57.89%`** | **`+65.0 mm`** | N/A (ball-screw) | `+160.0 mm` rail guide | **PASS** |
| **`ACT_CANNON_RECOIL_BUFFER_L/R`** | `0.1050` | `0.1600` | `55.00` | `160.0` (sleeve) | `120.0` | **`34.38%`** | **`+65.0 mm`** | `+25.0 mm` | `+80.0 mm` | **PASS** |
| **`ACT_GRAPPLE_LIFTER` (screw)** | `0.0531` | `0.1394` | `86.30` | `140.0` (screw) | `105.0` | **`61.64%`** | **`+18.7 mm`** | N/A (scissor screw) | `+53.7 mm` nut lead | **PASS** |

\*For `ACT_CANNON_LEAD_SCREWS_L/R`, `min_span = 0.1600 m` represents residual structural carriage guide overlap at maximum `+0.220 m` extension on the `0.380 m` hardened profile rail (`42.1%` overlap).

---

### 1.3 Detailed Suspension, Four-Bar & Clearance Proofs

#### Front Suspension (`ACT_FRONT_SHOCK_L/R`) — `0.11 m` Travel + `-0.055 m` Pursuit Drop
- **Swingarm Pivot**: `DATUM_FRONT_SWINGARM_PIVOT_L/R = [±0.160, 0.580, 0.620]`; Front Axle `DATUM_FRONT_AXLE = [0.0, 0.390, 1.075]` (`L_arm = 0.4931 m`).
- **Shock Anchors**: Upper `DATUM_FRONT_SHOCK_UPPER_L/R = [±0.150, 0.740, 0.540]` (on steering triple-yoke); Lower forged lug on upper portal fork arch at `[±0.250, 0.820, 0.880]` (`motion ratio MR = 0.362`). Because the lower lug sits `+0.240 m` above the swingarm pivot, upward wheel bump rotates the lug cleanly rearward (`-Z`) into the upper mount, compressing the shock without binding.
- **Combined Envelope Verification** (`0.110 m` Cruise travel `[-0.030 m droop, +0.080 m bump]` + `0.055 m` Pursuit preload drop = **`0.165 m` combined wheel travel** `[-0.030 m, +0.135 m]`):
  - Full Droop (`-0.030 m`): `span = 0.3744 m` (`max_span`)
  - Cruise Static (`0.000 m`, ground clearance `190 mm`): `span = 0.3633 m`
  - Pursuit Static (`+0.055 m`, ground clearance `135 mm`): `span = 0.3434 m` (active hydraulic preload collar strokes `19.9 mm` to lower static equilibrium cleanly while retaining `+80 mm` bump headroom down to `55 mm` skid-plate bump-stop)
  - Pursuit Full Bump (`+0.135 m`): `span = 0.3152 m` (`min_span`) → Total damper stroke = **`59.20 mm`** (`27.53%` of `215 mm` barrel, **`+102.0 mm` margin** below `75%` cap).
  - Even under an extreme hypothetical `195 mm` wheel excursion (`-0.030 m` to `+0.165 m`): stroke = `69.5 mm` (`32.35% < 75%` — **PASS**).
- **Tire Clearance Proof** (coil outer radius `R_coil = 28 mm`, tire `Ø780 × 420 mm`):
  - Minimum spring-OD-to-tire clearance across full droop to full bump: **`+63.4 mm`** (steers rigidly with `JNT_FRONT_STEER`, so invariant across `±28°` steering lock).
  - Minimum spring-OD-to-tire clearance across `0° → 90°` Crab-Strafe hub-pivot sweep: **`+63.3 mm`**.

#### Rear Suspension (`ACT_REAR_MONOSHOCK`) & Crab-Strafe Interlock Proof
- **Exact Datums**: `DATUM_REAR_SHOCK_UPPER = [0.0, 0.680, -0.380]`, `DATUM_REAR_SHOCK_LOWER = [0.0, 0.460, -0.660]`, Rear Swingarm Pivot `[±0.170, 0.440, -0.440]`, Rear Axle `[0.0, 0.390, -1.075]`.
- **Combined Envelope (`-0.030 m` droop to `+0.135 m` Pursuit full bump = `165 mm` wheel range)**:
  - Direct eye-to-eye span: `0.3632 m` (droop) → `0.3561 m` (Cruise static) → `0.3427 m` (Pursuit static, `13.4 mm` direct / `18.2 mm` preload collar shift) → `0.3220 m` (Pursuit full bump).
  - Progressive rising-rate bellcrank increases effective damper leverage from `0.250` to `0.340` at deep bump, yielding `56.0 mm` effective damper stroke on a `210.0 mm` barrel (**`26.67% < 75%`**, **`+101.5 mm` margin**).
- **Critical Geometric Finding & Interlock Proof**:
  - In Cruise (`yaw = 0°`), the spring coil (`u ∈ [0.12, 0.72]`, `R_coil = 36 mm`) clears the rear tire by **`+85.0 mm`**, and the lower clevis eye (`R_eye = 14 mm` at `z = -0.660 m`) clears the rear tire (`z = -0.691 m` at `y = 0.460 m`) by **`+16.9 mm`**.
  - At `25°` hub-pivot yaw **without** spine extension, the rotating rear tire's diagonal chord (`R_slice_diag = 0.4374 m > 0.4150 m`) would intersect `z = -0.660 m` by `-22.4 mm`.
  - When `ACT_SPINE_REAR_HYD` completes its **`-0.060 m` rear spine extension** (interlocked BEFORE rear hub shear pins release), the rear axle moves to `z = -1.135 m` relative to the fixed forward shock rocker mount, increasing minimum clevis-to-tire clearance across the entire `0°–90°` sweep to **`+24.7 mm`** (`38.7 mm` centerline minus `14.0 mm` clevis radius).

#### Four-Bar Saddle Linkage (`ACT_SADDLE_FOURBAR_HYD`) — Deadlock-Free Proof
- **Fixed Ground Pivots**: `O_front = DATUM_SADDLE_PIVOT_FRONT [0, 0.670, +0.060]`, `O_rear = DATUM_SADDLE_PIVOT_REAR [0, 0.640, -0.260]` (`L_ground = 0.3214 m`).
- **Link Lengths**: `L_rear = 0.1800 m` (twin side-straddle plates at `x = ±0.055 m` clearing central `DATUM_REAR_SHOCK_UPPER` by `+54.3 mm` in YZ), `L_front = 0.1300 m`, `L_coupler = 0.4395 m`.
- **Kinematic Sweep**: Rear rocker rotates from `165.0°` (Cruise: `Ar0 = [0, 0.6866, -0.4339]` inside `ergonomics` `z_min = -0.440 m` by `+6.1 mm`, `Af0 = [0, 0.7826, -0.0050]`) to `93.0°` (Pursuit: `Ar1 = [0, 0.8198, -0.2694]`, `Af1 = [0, 0.7478, +0.1641]`), tilting the saddle coupler by exactly **`+22.0°` forward** into prone tuck.
- **Transmission Angle**: $\mu \in [46.2^\circ, 107.4^\circ]$ across the entire `0° → +22.0°` path — strictly inside the deadlock-free mechanical standard `[45°, 135°]`.
- **Actuator Clearances**: Cylinder base at `[0, 0.595, -0.020]`, rod clevis on rear rocker at `r = 0.095 m`. Strictly monotonic retraction `0.3390 m → 0.2821 m` (`stroke = 56.9 mm`, `34.48%` of `165.0 mm` barrel), clearing the top of `ACT_SPINE_REAR_HYD` (`y = 0.546 m`) by **`+33.0 mm`**.

#### Weapons, Grapple, Thruster & Hub-Pivot Clearance Summary (mm)
- **Portal Trunnion Drums (`ACT_HUB_ROTARY_FRONT/REAR`)**: Yoke crown (`y = 0.805–0.840 m`) clears tire top (`y = 0.780 m`) by **`+25.0 mm`**; harmonic drum (`y = 0.835–0.895 m`) sits **`+5.0 mm`** below `y_max = 0.900 m`. Dual `Ø14 mm` Ti-6Al-4V shear pins at `r = 52 mm` deliver `169.3 kN` shear capacity (`8.8 kN·m` holding torque), spring-engaged fail-safe.
- **40mm Autocannon Gimbals (`ACT_CANNON_GIMBAL_SERVOS`)**: Deployed pivot at `[±0.295, 0.630, 0.680]`, barrel length `0.440 m`, jacket `R = 0.032 m` (`x_outer = 0.327 m`, **`+13.0 mm`** inside `weapons` `x_max = 0.340 m`). Asymmetric tire-avoidance hard/soft yaw stops (`-5°` inboard / `+15°` outboard on Left; mirrored Right) maintain **`+14.6 mm`** barrel-to-tire clearance; `-12°` max downward pitch maintains **`+36.5 mm`** clearance above the front swingarm beam.
- **Dorsal Grapple Lifter (`ACT_GRAPPLE_LIFTER`)**: Stowed **`+8.0 mm`** below closed nose cowl lid; deployed `+0.095 m` (`y = 0.885 m`) clears nose crest by **`+25.0 mm`** for unobstructed forward LiDAR/targeting FoV.
- **Rear Thruster Iris (`ACT_THRUSTER_IRIS_RING`)**: Petal tips at `z = -0.665 m` clear the rear tire (`z = -0.707 m` at `y = 0.52 m`) by **`+42.3 mm`** in Cruise and **`+102.3 mm`** in Pursuit (after `-0.060 m` rear spine extension).

---

## 2. Weighted Mechanical Easing Curves & TypeScript Reference

All easing functions map normalized stage progress $u \in [0, 1] \to [0, 1]$, enforce $f(0) = 0$ and $f(1) = 1$, and **never exceed `1.0`** (zero hard-stop penetration or swept-volume violation).

### 2.1 Parametric Equations

1. **`hydraulic_heavy(u)`** — Slow breakaway inertia (`[0, 0.20)`), steady pressurized fluid flow (`[0.20, 0.72]`), quartic hydraulic cushion settle (`(0.72, 1.0]`). Constant $v_{\max} = \frac{1}{0.5(0.20) + (0.72 - 0.20) + 0.25(0.28)} = \frac{1}{0.69} \approx 1.44927536$.
   $$f_{\text{hyd}}(u) = \begin{cases} v_{\max}\, u_1 \left(s^3 - \tfrac{1}{2}s^4\right), & u \in [0, 0.20),\quad s = u / 0.20 \\ v_{\max}\left(\tfrac{1}{2}u_1 + (u - u_1)\right), & u \in [0.20, 0.72] \\ 1 - \tfrac{1}{4} v_{\max}(1 - u_2)(1 - w)^4, & u \in (0.72, 1.0],\quad w = (u - 0.72) / 0.28 \end{cases}$$

2. **`lead_screw_linear(u)`** — Crisp CNC parabolic ramp (`[0, 0.10)`), constant-RPM ball-screw travel (`[0.10, 0.88]`), hard mechanical detent stop (`(0.88, 1.0]`). Constant $v_{\max} = \frac{1}{0.5(0.10) + 0.78 + \frac{1}{3}(0.12)} = \frac{1}{0.87} \approx 1.14942529$.
   $$f_{\text{screw}}(u) = \begin{cases} \tfrac{1}{2} v_{\max}\, u_1\, s^2, & u \in [0, 0.10),\quad s = u / 0.10 \\ v_{\max}\left(\tfrac{1}{2}u_1 + (u - u_1)\right), & u \in [0.10, 0.88] \\ 1 - \tfrac{1}{3} v_{\max}(1 - u_2)(1 - w)^3, & u \in (0.88, 1.0],\quad w = (u - 0.88) / 0.12 \end{cases}$$

3. **`servo_snappy(u)`** — High-speed rotary swing striking end-stop at $u = 0.84$, followed by a tactile inward mechanical latch-rebound click (`1.000 → 0.993 → 1.000`, strictly $\le 1.0$ so doors/flaps never clip stops):
   $$f_{\text{servo}}(u) = \begin{cases} 1 - \left(1 - s^{1.5}\right)^{2.4}, & u \in [0, 0.84],\quad s = u / 0.84 \\ 1 - 0.014\,\sin(\pi w)\,e^{-2.2 w}, & u \in (0.84, 1.0],\quad w = (u - 0.84) / 0.16 \end{cases}$$

4. **`lock_pin_snap(u)`** — Rapid `40 ms` electromagnetic shear-pin / detent actuation with `15%` (`6 ms`) coil flux buildup dead-time before static-friction breakaway:
   $$f_{\text{pin}}(u) = \begin{cases} 0, & u \in [0, 0.15) \\ 1 - (1 - s)^4, & u \in [0.15, 1.0],\quad s = (u - 0.15) / 0.85 \end{cases}$$

### 2.2 Drop-In TypeScript Implementation (`src/transformation/choreographer.ts`)

```ts
export type EasingProfileId =
  | 'hydraulic_heavy'
  | 'lead_screw_linear'
  | 'servo_snappy'
  | 'lock_pin_snap';

const clamp01 = (u: number): number => (u <= 0 ? 0 : u >= 1 ? 1 : u);

export function evaluateEasing(profile: EasingProfileId, rawU: number): number {
  const u = clamp01(rawU);
  switch (profile) {
    case 'hydraulic_heavy': {
      const u1 = 0.20, u2 = 0.72, vmax = 1.0 / 0.69;
      if (u < u1) {
        const s = u / u1;
        return vmax * u1 * (s * s * s - 0.5 * s * s * s * s);
      }
      if (u <= u2) return vmax * (0.5 * u1 + (u - u1));
      const w = (u - u2) / (1.0 - u2);
      const r = 1.0 - w;
      return 1.0 - 0.25 * vmax * (1.0 - u2) * (r * r * r * r);
    }
    case 'lead_screw_linear': {
      const u1 = 0.10, u2 = 0.88, vmax = 1.0 / 0.87;
      if (u < u1) {
        const s = u / u1;
        return 0.5 * vmax * u1 * s * s;
      }
      if (u <= u2) return vmax * (0.5 * u1 + (u - u1));
      const w = (u - u2) / (1.0 - u2);
      const r = 1.0 - w;
      return 1.0 - (1.0 / 3.0) * vmax * (1.0 - u2) * (r * r * r);
    }
    case 'servo_snappy': {
      const uStop = 0.84;
      if (u <= uStop) {
        const s = u / uStop;
        return 1.0 - Math.pow(1.0 - Math.pow(s, 1.5), 2.4);
      }
      const w = (u - uStop) / (1.0 - uStop);
      return 1.0 - 0.014 * Math.sin(Math.PI * w) * Math.exp(-2.2 * w);
    }
    case 'lock_pin_snap': {
      if (u < 0.15) return 0.0;
      const s = (u - 0.15) / 0.85;
      const r = 1.0 - s;
      return 1.0 - r * r * r * r;
    }
  }
}
```

### 2.3 Transition Durations & Stage-Boundary Choreography

| Transition Pair | Total Duration | Stage Choreography & Interlock Boundaries (Forward `t ∈ [0, 1]`) |
| :--- | :---: | :--- |
| **`cruise ↔ pursuit`** | **`2.2 s`** | `0.00–0.02` Spine/saddle pins unlock (`40 ms`) → `0.02–0.52` Spine extends `+0.18 m` & aero flaps flush (`0.08–0.34`) → `0.25–0.78` Active shock preload drops `-0.055 m` → `0.30–0.84` Saddle tilts `+22°` → `0.65–0.94` Thruster iris opens `+18°` → `0.96–1.00` Lock pins seat. |
| **`cruise ↔ combat`** | **`2.4 s`** | `0.00–0.02` Bay latches release (`40 ms`) → `0.02–0.32` Bay doors swing `±68°` & aero flaps `18°` → **[GATE `t=0.28`: Doors ≥ 85%]** → `0.28–0.76` Cannons extend `+0.22 m` & Grapple lifts `+0.095 m` (`0.32–0.74`) → `0.74–0.95` Gimbal bore-sight sweep → `0.96–1.00` Carriage pins lock. |
| **`cruise ↔ crab_strafe`** | **`2.8 s`** | **[PRE-GATE: Speed ≤ 2.0 m/s]** `0.00–0.02` Spine unlocks & steer centers `0°` (`0.00–0.14`) → `0.02–0.40` Spine extends `+0.12 m` (`+0.06` F / `-0.06` R) → `0.40–0.43` Spine detent locks + **[GATE: Spine 100% & Steer 0°]** → Hub shear pins retract (`40 ms`) → `0.44–0.95` Harmonic drums pivot hubs `±90°` → `0.96–1.00` Hub shear pins seat (`40 ms`). |
| **`pursuit ↔ combat`** | **`3.4 s`** | Overlapping safe retract of Pursuit stance (`0.00–0.48`) while opening Combat bays (`0.30–0.96`) once clearance envelopes separate. |
| **`pursuit ↔ crab_strafe`** | **`3.2 s`** | Lift ride height/saddle & retract front spine `+0.12 → +0.06 m` (`0.00–0.44`), lock spine detent, unlock & rotate hubs `±90°` (`0.46–0.96`). |
| **`combat ↔ crab_strafe`** | **`3.8 s`** | Strictly enforces Combat stow (`0.00–0.46`, cannons 100% stowed → doors closed) before spine `+0.12 m` stretch (`0.46–0.66`) and hub `±90°` pivot (`0.68–0.98`). |

> Reversing any transition executes stages in strict inverse order so interlocks hold symmetrically in both directions (including mid-transition scrubbing or reversal).

---

## 3. Emissive Diagnostic Lighting State Machine

Material keys match [`modeling/common/materials.py`](../modeling/common/materials.py) 1:1. Three.js `MeshStandardMaterial.emissiveIntensity` applies a **`0.25×`** scale factor relative to Blender Cycles `Emission Strength` so ACES Filmic + `<Bloom luminanceThreshold={1.0} />` renders crisp accents without blowing out adjacent matte ceramic armor.

| State | `MAT_EMISSIVE_CYAN` (RGB / Blender / R3F / Pattern) | `MAT_EMISSIVE_AMBER` (RGB / Blender / R3F / Pattern) | `MAT_EMISSIVE_HEADLIGHT` (RGB / Blender / R3F) | `MAT_EMISSIVE_TAIL` (RGB / Blender / R3F / Pattern) |
| :--- | :--- | :--- | :--- | :--- |
| **`locked_cruise`** | `[0.06, 0.80, 1.00]` · `5.5` / `1.38` · `steady` | `[1.00, 0.54, 0.02]` · `0.4` / `0.10` · `steady_dim` | `[0.90, 0.96, 1.00]` · `14.0` / `3.50` | `[1.00, 0.04, 0.02]` · `6.5` / `1.62` · `steady` |
| **`in_transit`** | `[0.06, 0.60, 0.85]` · `1.8` / `0.45` · `sine 1.2 Hz` | `[1.00, 0.52, 0.02]` · `11.0` / `2.75` · `pulse 3.5 Hz` | `[0.92, 0.96, 1.00]` · `12.0` / `3.00` | `[1.00, 0.14, 0.02]` · `8.0` / `2.00` · `sine 3.5 Hz` |
| **`locked_pursuit`** | `[0.04, 0.92, 1.00]` · `10.5` / `2.62` · `steady` | `[1.00, 0.36, 0.04]` · `4.8` / `1.20` · `RPM-coupled (0.65–3.20)` | `[0.95, 0.98, 1.00]` · `20.0` / `5.00` | `[1.00, 0.03, 0.02]` · `8.5` / `2.12` · `steady` |
| **`locked_combat`** | `[0.95, 0.10, 0.08]`* · `8.0` / `2.00` · `steady` (Red Armed) | `[1.00, 0.28, 0.02]` · `7.5` / `1.88` · `sine 0.8 Hz` | `[0.86, 0.94, 1.00]` · `11.0` / `2.75` | `[1.00, 0.02, 0.02]` · `10.5` / `2.62` · `steady` |
| **`locked_crab_strafe`** | `[0.04, 1.00, 0.72]` · `8.5` / `2.12` · `steady` (Omni Teal) | `[1.00, 0.62, 0.04]` · `6.5` / `1.62` · `double-strobe 1.5 Hz` | `[0.90, 0.96, 1.00]` · `10.0` / `2.50` | `[1.00, 0.06, 0.02]` · `7.0` / `1.75` · `steady` |
| **`braking`** *(overlay)* | Inherits active mode (`×0.90`) | `[1.00, 0.42, 0.02]` · `9.0` / `2.25` · `5 Hz` if decel `> 0.45 g` | Inherits active mode (`×1.00`) | `[1.00, 0.02, 0.01]` · `22.0` / `5.50` · `6 Hz` flash if `> 0.65 g` |

\*In `locked_combat`, the runtime material controller overrides `MAT_EMISSIVE_CYAN.emissive` to tactical crimson-red `[0.95, 0.10, 0.08]` so chassis telemetry bars visually indicate live ordnance armed.

---

## 4. Tactical HUD Telemetry Specification

| Channel ID | HUD Label | Range & Units | Nominal (Cruise) | Live Simulation Formula / Warning Threshold |
| :--- | :--- | :--- | :---: | :--- |
| `hydraulic_pressure_bar` | `HYD MANIFOLD` | `180 – 310 bar` | `185 bar` | `base(mode) + Σ(\|v_act\| · load_bar) + brake_spike`; warn `≥ 295 bar` (Pursuit hold `235 bar`, active peak `295–310 bar`) |
| `turbine_rpm` | `TURBINE CORE` | `0 – 42,000 RPM` | `6,500 RPM` | `idle(mode) + throttle · (max(mode) - idle(mode))`; Pursuit idle `18,500`, peak `42,000`; warn `≥ 38,500` |
| `wheelbase_m` | `WHEELBASE` | `2.150 – 2.330 m` | `2.150 m` | `2.150 + spine_front_ext_m + spine_rear_ext_m` (Crab `2.270 m`, Pursuit `2.330 m`) |
| `ride_height_mm` | `RIDE HEIGHT` | `55 – 220 mm` | `190 mm` | `190 - 1000 · (preload_drop_m + 0.5 · (front_bump + rear_bump))`; Pursuit static `135 mm`; warn `≤ 75 mm` |
| `suspension_travel_front_mm` | `SUSP FRONT` | `-30.0 – +135.0 mm` | `0.0 mm` | `1000 · (preload_drop_m + front_dynamic_bump_m)`; warn `≥ 120 mm` |
| `suspension_travel_rear_mm` | `SUSP REAR` | `-30.0 – +135.0 mm` | `0.0 mm` | `1000 · (preload_drop_m + rear_dynamic_bump_m)`; warn `≥ 120 mm` |
| `lock_pin_status` | `LOCK PINS` | Enum + 4 sub-LEDs | `ALL_LOCKED` | Sub-channels: `SPINE_LOCKS`, `HUB_SHEAR_PINS_F_R`, `BAY_DOOR_LATCHES`, `CANNON_CARRIAGE_LOCKS` |
| `active_interlock_badge` | `INTERLOCK GATE` | `CLEAR` / `HOLD` / `BLOCKED` | `CLEAR` | Displays exact physical gate string (e.g., `HOLD: BAY DOORS >= 85% BEFORE RAILS`, `BLOCKED: DECELERATE <= 2.0 M/S FOR CRAB-STRAFE`) |
| `vehicle_speed_kmh` | `GROUND SPEED` | `0 – 320 km/h` | `0 km/h` | `\|ω_wheel\| · 0.39 · 3.6` (exact ground-locked rolling speed) |
| `steering_angle_deg` | `STEER LOCK` | `-28.0° – +28.0°` | `0.0°` | Active steering angle (clamped `0.0°` in `crab_strafe`) |
| `hub_pivot_angle_deg` | `HUB PIVOT` | `-90.0° – +90.0°` | `0.0°` | Synchronized portal trunnion rotation (`±90.0°` in `crab_strafe`) |
| `air_brake_flap_deg` | `AERO FLAP` | `0° – 48°` | `8°` | Mode aero angle or live air-brake deployment (`48°` at `> 0.45 g` braking) |

---

## 5. Camera Presets & Focus Choreography

All presets are verified strictly outside the worst-case combined Pursuit + Combat bounding box (`x ∈ [-0.46, +0.46]`, `y ∈ [0.00, 0.94]`, `z ∈ [-1.54, +1.60]`) and safely above the `y = 0.000` Batcave reflector floor.

| Preset ID | Mode | Position (glTF m) | Target (glTF m) | FOV | Dist to Target | Clearance Outside Vehicle AABB | Choreography Notes |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **`hero_orbit`** | Orbit | `[2.35, 1.32, 2.55]` | `[0.00, 0.48, 0.05]` | `38°` | `3.53 m` | **`+2,149 mm`** (`+1,320 mm` floor) | Default inspection angle; polar clamped `12°–86°`, distance `1.40–7.50 m`. |
| **`low_wheel`** | Orbit Focus | `[1.28, 0.34, 1.72]` | `[0.04, 0.48, 0.98]` | `36°` | `1.45 m` | **`+829 mm`** (`+340 mm` floor) | Frames oversized front tire, twin coil-overs, caliper & `90°` Crab-Strafe portal yoke. |
| **`chase_sim`** | Chase Follow | `[0.00, 1.48, -3.35]` | `[0.00, 0.62, 0.45]` | `48°→58°` | `3.90 m` | **`+1,889 mm`** (`+1,480 mm` floor) | Vehicle-relative damped spring (`k = 6.5, ζ = 0.88`), dynamic speed FOV boost in Pursuit/Sim. |
| **`cockpit_hud`** | Vehicle POV | `[0.00, 1.24, -0.32]` | `[0.00, 0.72, 1.85]` | `56°` | `2.23 m` | **`+300 mm`** (`+215 mm` Pursuit tuck) | Rider visor POV; dynamically applies `[0, -0.14, +0.16]` tuck offset during Pursuit `+22°` saddle pitch. |
| **`weapons_close`** | Orbit Focus | `[1.12, 0.88, 1.46]` | `[0.18, 0.69, 0.72]` | `34°` | `1.21 m` | **`+660 mm`** (`+880 mm` floor) | Frames open left bay door, 40mm ball-screw rail, stabilized gimbal & raised dorsal grapple/LiDAR pod. |

- **Smooth Camera Focus Choreography**: Switching presets or triggering optional Auto-Focus on mode change (`combat → weapons_close`, `crab_strafe → low_wheel`, `pursuit → chase_sim`, `cruise → hero_orbit`) interpolates camera position, target, and FOV over **`0.85 s`** (`cubic-in-out`) and immediately yields control if the user drags the pointer or scrolls.

---

## 6. Procedural WebAudio Foley Synthesis Cue Sheet

All sound effects synthesize 100% procedurally via the WebAudio API (`AudioContext` initialized lazily on first user gesture; master bus at `-6.0 dB` with a gentle dynamics compressor to prevent clipping).

| Cue ID | Trigger Boundary / Stage Event | Duration | Synthesis Graph (Oscillators, Noise & Filters) | Gain |
| :--- | :--- | :---: | :--- | :---: |
| **`cue_lock_pin_release`** | Stage 0 of every mode transition; Crab hub shear-pin retract | `0.045 s` | Triangle sweep `1,850 → 920 Hz` (`18 ms`) + white noise bandpass `3,200 Hz` (`Q = 6.0`, `14 ms`) — crisp solenoid release click. | `-8.0 dB` |
| **`cue_lock_pin_engage`** | Final lock stage (`t = 0.96`); Crab mid-transition spine lock (`t = 0.40`) | `0.085 s` | Sub-impact sine `115 → 48 Hz` (`65 ms`) + square bandpass ring `2,400 Hz` (`Q = 8.0`, `55 ms`) + white noise impulse `2,800 Hz` (`Q = 4.5`, `14 ms`) — heavy titanium shear-pin clack. | `-4.0 dB` |
| **`cue_hydraulic_spine_pressurize`** | Spine extension/retraction (`ACT_SPINE_*`), ride-height drop & saddle pitch | `1.10 s` | Bandpass pink noise (`620 → 1,450 → 480 Hz`, `Q = 2.8`, envelope shaped by `hydraulic_heavy` velocity) + lowpass sawtooth pump hum (`82 → 118 → 74 Hz`, LPF `260 Hz`). | `-7.5 dB` |
| **`cue_servo_bay_door`** | Bay door open/close (`ACT_BAY_DOOR_*`), thruster iris, aero flap reposition | `0.72 s` | Sine whine `340 → 980 → 420 Hz` + 2nd-harmonic triangle (`680 → 1,960 → 840 Hz`, BPF `1,100 Hz`) + end-stop latch click at `+0.60 s` (`2,650 Hz`, `22 ms`, synced to `servo_snappy` rebound). | `-9.0 dB` |
| **`cue_lead_screw_rail`** | 40mm cannon rails (`ACT_CANNON_LEAD_SCREWS_*`) & dorsal grapple scissor lift | `1.15 s` | Bandpass sawtooth (`460 → 640 Hz` steady → `280 Hz`, `24 Hz` AM bearing-flutter `depth = 0.15`, BPF `950 Hz`) + metallic slide noise (`2,100 Hz`, `Q = 4.5`). | `-8.5 dB` |
| **`cue_hub_harmonic_pivot`** | Front & rear `±90°` portal hub rotation (`ACT_HUB_ROTARY_*`, `t = 0.44 → 0.95`) | `1.43 s` | Dual detuned harmonic-drive whine (sine `145 → 260 → 150 Hz` + triangle `291 → 522 → 300 Hz`) + low-mid asphalt tire-scrub pink noise (`180 → 420 → 210 Hz`, `Q = 1.8`). | `-7.0 dB` |
| **`cue_turbine_spool`** | Continuous powertrain loop + burst accent when thruster iris opens in Pursuit | Continuous | Dual jet-turbine oscillators (`f1 = 220 + 0.052·RPM`, `f2 = 1.503·f1`) + bandpass pink-noise jet roar (`fc = 140 + 0.018·RPM`, `Q = 1.1`); iris opening (`+18°`) boosts roar `+4.5 dB`. | `-11.0 dB` |
| **`cue_air_brake_whoosh`** | Active air-brake flaps snap `> 30°` under braking decel `> 0.45 g` | `0.28 s` | High-pass swept white noise (`1,800 → 420 Hz`, `Q = 1.4`, `240 ms` decay) + snappy servo pitch sweep (`520 → 1,100 Hz`, `120 ms`). | `-7.0 dB` |
| **`cue_cannon_recoil_test`** | Optional dry-fire / recoil buffer inspection cycle in Combat mode | `0.22 s` | Mechanical breech punch sine (`95 → 36 Hz`, `80 ms`) + delayed hydro-pneumatic counter-recoil return triangle (`+75 ms`, `780 → 520 Hz`, `145 ms`). | `-5.0 dB` |
