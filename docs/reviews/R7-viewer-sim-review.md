# Agent R7 — Independent React Three Fiber Viewer, Kinematics & Physics Simulator Audit Report

| Field | Value |
| :--- | :--- |
| **Reviewer** | Agent R7 (Independent R3F Viewer, Kinematics & Physics Simulator Reviewer) |
| **Audited Builder / Subsystem** | Agent B7 — React Three Fiber 3D Viewer, Transformation Engine, Physics Simulator & Tactical HUD (`src/`) |
| **Artifacts Inspected** | All 19 TypeScript/CSS files under `src/` (`core/`, `transformation/`, `simulation/`, `components/`, `tests/`, `App.tsx`, `main.tsx`, `styles.css`), `specs/datums.json`, `specs/transformation.json`, all 6 GLBs & manifests under `public/models/`, `docs/reviews/R2-front-assembly-review.md`, plus `npx tsc --noEmit` and `npm test` (39/39 passing) |
| **Findings Summary** | **5 × `P0 (BLOCKER)`** · **6 × `P1 (MAJOR)`** · **6 × `P2 (MINOR)`** |
| **Final Verdict** | **`VERDICT: FAIL (Remediation Required)`** |

---

## 1. Executive Summary

Agent B7 built a well-structured, cleanly typed TypeScript + React Three Fiber runtime architecture: `npx tsc --noEmit` and all `39` Vitest tests pass cleanly, all **62 `JNT_*` nodes** in the 6 compiled `.glb` sub-assemblies match `specs/transformation.json` within `<= 1.0 mm`, all 4 T3 easing curves (`hydraulic_heavy`, `lead_screw_linear`, `servo_snappy`, `lock_pin_snap`), the closed-form T1 swingarm solver, and the analytical 4-bar saddle closure solver are mathematically exact, `useFrame` loops avoid per-frame `new THREE.*` allocations, WebAudio stays strictly muted until user gesture and disposes on unmount, and the glassmorphic HUD exposes all 12 telemetry channels plus error-bounded GLB fallbacks.

However, **deep mathematical tracing of runtime frame loops, quaternion algebra, FSM transitions, physics-to-rig coupling, and rendering state** uncovered **5 `P0 (BLOCKER)` defects** and **6 `P1 (MAJOR)` defects** that break mechanical compliance, animation playback, ground contact, and mid-transition integrity in live operation:

1. **`P0-1` — Two-point hydraulic shock tracking double-rotates across swingarm pitch, steering lock, lean, and yaw spin** (`BatbikeRig.tsx:270-293, 532-562`, confirming and expanding R2's advisory): Transforming `restWorldDirToTarget` by the *current* `invParentWorldQuat` instead of caching `restLocalDirToTarget` in the parent's *rest* frame misaligns shocks by **`6.78°–13.33°`** under front swingarm pitch, **`4.95°–9.91°`** under rear swingarm pitch, **`27.83°`** on both upper/lower front shocks at `28°` steering lock, and **`84.63°`** on **all 6 shock joints** during a `90°` Crab-Strafe zero-turn spin (shocks rip completely sideways out of their clevises).
2. **`P0-2` — `store.ts` drops `state.transform` updates between 20 Hz HUD syncs, causing 3×–7× slower transformations & 20 Hz animation stutter** (`store.ts:254-397`): `tick()` mutates `state.pose` and `state.physics` in-place every frame, but forgets to persist `state.transform` until `uiSyncAccumulator >= 0.05`. At 60 FPS, 2 of every 3 ticks re-evaluate from the stale `progress`, stretching a `2.2 s` Pursuit transform to `~6.6 s` (`~13.2 s` at 120 Hz) with visible 20 Hz stair-stepping.
3. **`P0-3` — False `ILK_PURSUIT_SADDLE` interlock alarm & tire lift on every throttle/brake press in Cruise/Combat** (`store.ts:318-352`, `state-machine.ts:247-261`): `store.ts` folds dynamic brake-dive/accel-squat `chassisDynamicHeaveM` (`-11` to `-18 mm`) into `composedPose['JNT_CHASSIS_ROOT']` *before* calling `enforceInterlocks()`, tripping `ILK_PURSUIT_SADDLE` (`HOLD: SPINE >= +-60mm & WEAPONS STOWED BEFORE TUCK`) on the first frame of pressing `W` or `S`, clamping `JNT_CHASSIS_ROOT` back to `0` while leaving swingarms deflected upward.
4. **`P0-4` — Mid-transition interruption redirects teleport mechanisms up to `74.7°` or skip Leg 0 completely** (`state-machine.ts:487-522`): Line 497 hardcodes `* 0.5` instead of `d1 / (d1 + d2)` (`5.45°` hub jump in `INT_02`; skips Leg 0 completely if `cruise -> combat` redirects at `t < 0.077`); lines 510–521 (`legTo === 'cruise'`) never rescale `progress` at all (`combat -> cruise @ 75% → crab_strafe` teleports bay doors `31.8° → 0°`, hatch `49.7° → 0°`, hubs `0° → 4.5°`; `pursuit -> combat Leg 0 @ 40% → cruise` teleports saddle back `+29.3°`); and mirroring asymmetric `servo_snappy` curves causes a `39.1°` bay-door / `51.6°` hatch jump.
5. **`P0-5` — Uncoupled dynamic body pitch, suspension heave & lean roll violate swingarm DoF limits and break ground contact** (`BatbikeRig.tsx:457-515`, `physics.ts:211-245`): Subtracting `bodyPitchDeg` *after* `enforceInterlocks()` pushes `JNT_FRONT_SWINGARM` to **`-15.81°`** (`-13.33°` max) and `JNT_REAR_SWINGARM` to **`+11.80°`** (`+9.91°` max); flat-ground Cruise hard braking floats the front tire **`+25.9 mm`** airborne; road bumps sink the non-bumped tire **`-9.4 mm`** underground; and `26°` lean around `(0, 0, 0)` drives the `0.42 m` tire shoulder **`~75–92 mm`** through the floor.

Six `P1 (MAJOR)` issues also require remediation: unreachable reverse stow interlock guards & unclamped high-speed scrub hubs (`P1-1`), scrubber `progress = 1` Cruise teleport (`P1-2`), X-Ray skeleton double-rotation inside `vehicleRootRef` (`P1-3`), `1,865` un-deduplicated per-mesh material clones + StrictMode X-Ray corruption hazard (`P1-4`), floor grid scroll ignoring `vehicleYawRad` + telemetry double-counting `chassisDynamicHeaveM` (`P1-5`), and `low_wheel` camera preset fighting `OrbitControls.maxPolarAngle` forever (`P1-6`).

---

## 2. Compliance Audit Matrix

| # | Audit Criterion | Status | Verified Audit Summary |
| :-: | :--- | :-: | :--- |
| **1** | **glTF 62-Joint Binding & Cross-Part Sync** | **FAIL** | All 62 `JNT_*` nodes exist in GLBs with identity rest rotation (`0` missing/extra), cross-part telescoping (`front_assembly`, `JNT_REAR_SPINE_ATTACH` vs `JNT_POWERTRAIN_ATTACH`, heave-only parts), 1:1 handlebar steer sync, air-brake flap flare, and wheel spin signs (`ω = v/R`, Crab-Strafe lateral & opposing zero-turn spin) are correct; **HOWEVER**, `two_point_track` double-rotates (`P0-1`), post-clamp `bodyPitchDeg` subtraction violates swingarm DoF stops (`P0-5`), and X-Ray skeleton double-rotates (`P1-3`). |
| **2** | **State Machine, Interlocks & Scrubber** | **FAIL** | Canonical 12-pair checkpoint poses pass `clearance.test.ts`; **HOWEVER**, `store.ts` drops `state.transform` between 20 Hz syncs (`P0-2`), `ILK_PURSUIT_SADDLE` misfires on Cruise/Combat throttle/brake (`P0-3`), mid-transition redirects teleport/skip Leg 0 (`P0-4`), all 5 reverse stow guards are dead code + `BLOCKED_SPEED_CRAB` doesn't clamp scrub hubs (`P1-1`), and initial/post-Cruise scrubber drags teleport (`P1-2`). |
| **3** | **Physics Stability, Ground Contact & Telemetry** | **FAIL** | `dt` is clamped cleanly (`[0, 0.05]`), NaN/Infinity guards exist in `clamp`/`clamp01`, wheel rolling lock (`ω = v/R`) and lean/spin signs are exact, and all 12 telemetry channels are wired; **HOWEVER**, dive/squat/bump/lean break ground contact (`+25.9 mm` hover to `-92 mm` floor clipping, `P0-5`), floor scroll ignores `vehicleYawRad` (`P1-5`), and `telemetry.ts` double-counts `chassisDynamicHeaveM` (`P1-5`). |
| **4** | **Rendering, Disposal, Audio, Performance & UX** | **FAIL** | Zero `new THREE.*` allocations inside any `useFrame`, clean `dispose()` of overlay materials/geometries/canvas texture, clean X-Ray material restoration (outside StrictMode remount edge case), autoplay-safe WebAudio with unmount cleanup, resilient `PartErrorBoundary` fallbacks; **HOWEVER**, `1,865` per-mesh material clones hurt WebGL performance & risk StrictMode X-Ray corruption (`P1-4`), and `low_wheel` camera preset never settles (`P1-6`). |
| **5** | **Typecheck, Build & Automated Tests** | **PASS (with coverage gaps)** | `npx tsc --noEmit` exits `0`; `npm test` passes `39/39` tests (`kinematics`, `datums`, `clearance`); production bundle exists (`1.6 MiB` JS, `8.4 KiB` CSS). Missing regression tests for `store.tick()`, 2-point tracking, redirect continuity, reverse stow guards, and `stepSimPhysics` (`P2-6`). |

---

## 3. Quantitative Verification Tables

### 3.1 Two-Point Hydraulic Shock Tracking Misalignment (`BatbikeRig.tsx:532-562`)

| Operating Condition | Parent Joint Rotated | Current Buggy Error (`deg`) | Fixed (`restLocalDirToTarget`) Error | Physical Impact |
| :--- | :--- | ---: | ---: | :--- |
| Pursuit Static (`-6.7746°` front swingarm) | `JNT_FRONT_SWINGARM` | **`6.775°`** (lower L/R) | `0.000°` | Rod tip shears `~26 mm` out of barrel |
| Full Bump (`-13.3272°` front swingarm) | `JNT_FRONT_SWINGARM` | **`13.327°`** (lower L/R) | `0.000°` | Rod tip shears `~52 mm` out of barrel |
| Pursuit Static (`+4.9519°` rear swingarm) | `JNT_REAR_SWINGARM` | **`4.952°`** (rear lower) | `0.000°` | Rear monoshock rod bends out of bore |
| Full Bump (`+9.9073°` rear swingarm) | `JNT_REAR_SWINGARM` | **`9.907°`** (rear lower) | `0.000°` | Rear monoshock rod tears out of barrel |
| Cruise Max Steer (`28.0°`, zero bump) | `JNT_FRONT_STEER` | **`27.834°`** (upper & lower L/R) | `0.000°` | Entire front shock pair twists sideways |
| Crab-Strafe Zero-Turn (`90.0°` yaw spin) | `BATPOD_VEHICLE_ROOT` | **`84.627°`** (ALL 6 shock joints) | `0.000°` | Front & rear shocks rip sideways out of clevises |

### 3.2 Dynamic Ground Contact & Swingarm DoF Verification (`store.ts` + `BatbikeRig.tsx`)

| Scenario (`roadHeight = 0` except bump rows) | Front Tire `y` (`mm`) | Rear Tire `y` (`mm`) | Applied Front Swingarm (`deg`, limit `[-13.33, +3.83]`) | Applied Rear Swingarm (`deg`, limit `[-2.71, +9.91]`) | Status |
| :--- | ---: | ---: | ---: | ---: | :-: |
| Cruise Static | `0.0` | `0.0` | `0.00°` | `0.00°` | PASS |
| Pursuit Static (`-0.055 m` drop) | `0.0` | `0.0` | `-6.77°` | `+4.95°` | PASS |
| Cruise Hard Brake (`1.58 g`, flat floor) | **`+25.9`** (hover) | `+1.1` | `-11.99°` | **`-2.95°`** (OVER LIMIT) | **FAIL** |
| Pursuit Hard Brake (`1.58 g`, flat floor) | `+1.8` | **`+11.5`** (hover) | **`-15.81°`** (OVER LIMIT) | `+2.04°` | **FAIL** |
| Pursuit Full Accel (`1.99 g`, flat floor) | **`+19.6`** (hover) | **`+11.3`** (hover) | `-3.82°` | **`+11.80°`** (OVER LIMIT) | **FAIL** |
| Cruise Road Bump (`front=48 mm, rear=0`) | `+50.1` | **`-6.7`** (underground) | `-2.72°` | `-0.22°` | **FAIL** |
| Cruise Road Bump (`front=0, rear=48 mm`) | **`-9.4`** (underground) | `+47.4` | `+0.66°` | `+1.73°` | **FAIL** |
| Counter-Steer Lean (`26°` roll about `y=0`) | **`-74.5 to -92.1`** | **`-74.5 to -92.1`** | `0.00°` | `0.00°` | **FAIL** |

### 3.3 Mid-Transition Interruption Redirect Discontinuities (`state-machine.ts:487-522`)

| Interrupt Case | Expected Continuity | Actual Single-Frame Jump | Root Cause |
| :--- | :--- | :--- | :--- |
| `cruise -> combat @ t=0.21` → `crab_strafe` | `0.0°` smooth stow | **`74.70°`** hatch, **`53.89°`** bay doors | Hardcoded `0.5` split + asymmetric `servo_snappy` mirror |
| `cruise -> combat @ t=0.05` → `crab_strafe` | Leg 0 `combat -> cruise` @ `0.95` | **Skips Leg 0 completely** → enters Leg 1 (`cruise -> crab_strafe` @ `0.025`) | `0.95 * 0.5 = 0.475 > split (0.4615)` |
| `combat -> cruise @ t=0.75` → `crab_strafe` | Leg 0 `combat -> cruise` @ `0.75` | **Teleports straight to Leg 1**: hatch `49.7° → 0°`, doors `31.8° → 0°`, hubs `0° → 4.5°` | `legTo === 'cruise'` (`L510-521`) never rescales `progress` |
| `pursuit -> combat` (Leg 0 @ `0.40`, `legT=0.836`) → `cruise` | `pursuit -> cruise` @ `0.836` | **Teleports backward to `0.40`**: saddle `+29.3°`, swingarms `-2.5°` | `legTo === 'cruise'` (`L510-521`) never rescales `progress` |
| `INT_02`: `cruise -> crab_strafe @ t=0.72` → `pursuit` | Leg 0 `legT = 0.280` | Jumps backward to `legT = 0.250`: hubs jump **`5.45°`** | `0.28 * 0.5 / 0.56 = 0.25` |

### 3.4 Camera Preset Orbit Constraint Verification (`CameraRig.tsx:106-126`)

| Preset ID | Distance (`m`) | Allowed Dist (`m`) | Preset Polar (`deg`) | `max_polar_deg` | Status |
| :--- | ---: | :---: | ---: | ---: | :-: |
| `hero_orbit` | `3.532` | `[1.40, 7.50]` | `76.24°` | `86.0°` | PASS |
| `low_wheel` | `1.451` | `[0.95, 4.20]` | **`95.54°`** | **`87.5°`** | **FAIL (clamped & never settles)** |
| `chase_sim` | `3.896` | `[1.10, 8.00]` | `77.25°` | `87.0°` | PASS |
| `cockpit_hud` | `2.231` | orbit disabled | `76.52°` | `87.0°` | PASS |
| `weapons_close` | `1.211` | `[0.85, 3.80]` | `80.98°` | `84.0°` | PASS |

### 3.5 Runtime GLB Draw-Call & Material Clone Budget (`BatbikeRig.tsx:229-253`)

| Sub-Assembly | Exported Meshes | Triangles | GLB Size | Cloned Materials in `BatbikeRig` | Deduplicated Target |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `chassis` | `367` | `55,972` | `1,048.5 KiB` | `367` | `~12` |
| `front_assembly` | `255` | `130,626` | `2,908.2 KiB` | `255` | `~14` |
| `rear_powertrain` | `236` | `99,792` | `1,699.5 KiB` | `236` | `~14` |
| `ergonomics` | `342` | `80,860` | `1,364.8 KiB` | `342` | `~11` |
| `armor_aero` | `299` | `45,424` | `827.7 KiB` | `299` | `~12` |
| `weapons` | `366` | `80,504` | `1,350.0 KiB` | `366` | `~12` |
| **TOTAL** | **`1,865`** | **`493,178`** | **`8.98 MiB`** | **`1,865`** *(~25× bloated)* | **`~75`** |

---

## 4. Detailed Findings & Actionable Remediation Instructions

### `P0 (BLOCKER)` Findings

#### `P0-1`: Two-Point Hydraulic Shocks Double-Rotate Under Swingarm Pitch, Steering, Lean & Crab-Strafe Yaw Spin (R2 Advisory Confirmed & Expanded)
- **Location**: [`src/components/BatbikeRig.tsx:269-294`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L269-L294), [`src/components/BatbikeRig.tsx:532-562`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L532-L562), and [`src/components/InspectorOverlay.tsx:15`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/InspectorOverlay.tsx#L15).
- **Evidence**:
  At mount (`L270-283`), `BatbikeRig.tsx` stores `restWorldDirToTarget` (unit vector in world rest coordinates). Every frame (`L545-561`), it transforms **both** `restWorldDirToTarget` AND `dirNowWorld` by the **current** `invParentWorldQuat`:
  ```ts
  scratch.dirRestLocal.copy(selfCached.restWorldDirToTarget).applyQuaternion(scratch.invParentWorldQuat).normalize();
  scratch.dirNowLocal.copy(scratch.dirNowWorld).applyQuaternion(scratch.invParentWorldQuat).normalize();
  scratch.trackQuat.setFromUnitVectors(scratch.dirRestLocal, scratch.dirNowLocal);
  ```
  Because the shock mesh is a child of `selfCached.node` (whose parent ALREADY rotated by `Q_parent`), the mesh's unrotated rest direction in its parent's local frame is invariant: $v_{\text{rest,local}} = Q_{\text{parent,rest}}^{-1} \, d_0$, **not** $Q_{\text{parent,now}}^{-1} \, d_0$. Rotating `restWorldDirToTarget` by the *current* `invParentWorldQuat` introduces a parasitic extra rotation $Q_{\text{parent,now}} Q_{\text{parent,rest}}^{-1}$, misaligning:
  - `JNT_FRONT_SHOCK_LOWER_L/R` by **`6.775°`** in Pursuit and **`13.327°`** at Full Bump;
  - `JNT_REAR_SHOCK_LOWER` by **`4.952°`** in Pursuit and **`9.907°`** at Full Bump;
  - **Both** `JNT_FRONT_SHOCK_UPPER_L/R` and `LOWER_L/R` by **`27.834°`** at `28°` steering lock;
  - **All 6 shock joints** by **`84.627°`** during a `90°` Crab-Strafe zero-radius yaw spin.
- **Required Fix**:
  1. In [`src/components/InspectorOverlay.tsx:15`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/InspectorOverlay.tsx#L15), rename `restWorldDirToTarget?: THREE.Vector3` to `restLocalDirToTarget?: THREE.Vector3`.
  2. In [`src/components/BatbikeRig.tsx:269-293`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L269-L293), transform `dir` once at rest by `invParentQuat` (computed from `obj.parent.getWorldQuaternion(parentWorldQuat)` at rest — which cancels any ancestor world rotation identically since both `pA` and `pB` share the same ancestor):
     ```ts
     let restLocalDirToTarget: THREE.Vector3 | undefined;
     if (spec?.type === 'two_point_track' && spec.track_target) {
       const targetNode = localJointNodes.get(spec.track_target);
       if (targetNode) {
         const pA = new THREE.Vector3();
         const pB = new THREE.Vector3();
         obj.getWorldPosition(pA);
         targetNode.getWorldPosition(pB);
         const dir = pB.sub(pA);
         if (dir.lengthSq() > 1e-10) {
           dir.normalize();
           if (obj.parent) {
             dir.applyQuaternion(invParentQuat).normalize();
           }
           restLocalDirToTarget = dir;
         }
       }
     }
     ```
  3. In [`src/components/BatbikeRig.tsx:532-562`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L532-L562), remove the `dirRestLocal` re-rotation and track directly from `selfCached.restLocalDirToTarget` to `scratch.dirNowLocal`:
     ```ts
     if (!selfCached || !targetCached || !selfCached.restLocalDirToTarget) continue;
     ...
     if (parent) {
       parent.getWorldQuaternion(scratch.parentWorldQuat);
       scratch.invParentWorldQuat.copy(scratch.parentWorldQuat).invert();
       scratch.dirNowLocal
         .copy(scratch.dirNowWorld)
         .applyQuaternion(scratch.invParentWorldQuat)
         .normalize();
     } else {
       scratch.dirNowLocal.copy(scratch.dirNowWorld);
     }
     scratch.trackQuat.setFromUnitVectors(selfCached.restLocalDirToTarget, scratch.dirNowLocal);
     selfCached.node.quaternion.copy(scratch.trackQuat).multiply(selfCached.restQuat);
     ```

#### `P0-2`: `store.ts` Discards `state.transform` Progress Between 20 Hz HUD Syncs (3×–7× Slowdown & 20 Hz Stutter)
- **Location**: [`src/simulation/store.ts:254-397`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/simulation/store.ts#L254-L397).
- **Evidence**:
  In `tick(dt)`, lines 360–361 persist high-frequency `state.pose` and `state.physics` in-place, **but never update `state.transform` unless `stateChanged || uiSyncAccumulator >= 0.05` (line 370)**. At 60 FPS (`dt = 16.67 ms`), frames 1 and 2 advance `stepRes.state.progress` and then throw `stepRes.state` away; frame 3 re-reads the unchanged `state.transform.progress` from 50 ms ago and only advances by a single `16.67 ms` step. As a result:
  - A canonical `2.2 s` Pursuit transformation takes **`~6.6 s`** at 60 Hz (`~13.2 s` at 120 Hz, `~15.8 s` at 144 Hz), violating `specs/transformation.json` `mode_durations_sec`;
  - Visual joint motion freezes for 2 out of every 3 frames (or 5 of 6 at 120 Hz), creating obvious 20 Hz stair-step jitter.
- **Required Fix**:
  Construct `nextTransform` on every tick, compare `stateChanged` against `prevTransform` (`state.transform`), and write `state.transform = nextTransform` alongside `state.pose` and `state.physics` BEFORE the 20 Hz `set()` gate (lines 358–396):
  ```ts
  const prevTransform = state.transform;
  const nextTransform: TransformationState = {
    ...stepRes.state,
    interlockStatus:
      stepRes.state.interlockStatus.severity === 'BLOCKED'
        ? stepRes.state.interlockStatus
        : finalGuarded.status,
  };

  state.transform = nextTransform;
  state.pose = finalGuarded.pose;
  state.physics = phys;

  uiSyncAccumulator += dt;
  const stateChanged =
    stepRes.stageChanged ||
    stepRes.completed ||
    nextTransform.isTransitioning !== prevTransform.isTransitioning ||
    nextTransform.interlockStatus.code !== prevTransform.interlockStatus.code;

  if (stateChanged || uiSyncAccumulator >= 0.05) {
    uiSyncAccumulator = 0;
    const telemetry = computeTelemetrySnapshot(
      finalGuarded.pose,
      phys,
      nextTransform,
      stepRes.actuatorVelocitySum,
    );
    set({
      transform: nextTransform,
      pose: finalGuarded.pose,
      physics: phys,
      telemetry,
    });
  }
  ```

#### `P0-3`: False `ILK_PURSUIT_SADDLE` Interlock Alarm & Tire Lift on Every Throttle/Brake Input in Cruise & Combat
- **Location**: [`src/simulation/store.ts:317-352`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/simulation/store.ts#L317-L352) and [`src/transformation/state-machine.ts:233-261`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/transformation/state-machine.ts#L233-L261).
- **Evidence**:
  Pressing throttle (`W`) or brake (`S`) in Cruise or Combat drives `physics.chassisDynamicHeaveM` negative (`-11.4 mm` under Cruise accel, `-18.2 mm` under hard braking; crosses `-1.0 mm` on the very first 16.7 ms frame). `store.ts:325` writes `composedPose['JNT_CHASSIS_ROOT'] = staticChassisY + phys.chassisDynamicHeaveM` and solves swingarms for `totalChassisY`, then passes `composedPose` into `enforceInterlocks()`. Inside `enforceInterlocks()` (`state-machine.ts:247-261`), `ILK_PURSUIT_SADDLE` checks `(out['JNT_CHASSIS_ROOT'] ?? 0) < -0.001`:
  - In Cruise (`spineFront = 0 < 0.06`, `spinePursuitReady = false`) and Combat (`weaponsStowed = false`), this **immediately trips an amber `HOLD: SPINE >= +-60mm & WEAPONS STOWED BEFORE TUCK` badge** during normal street driving;
  - It then clamps `out['JNT_CHASSIS_ROOT'] = 0` while leaving `JNT_FRONT_SWINGARM` and `JNT_REAR_SWINGARM` still compensated for `-11` to `-18 mm` of heave, lifting both tires off the floor!
- **Required Fix**:
  Separate **transformation preload** (`stepRes.pose['JNT_CHASSIS_ROOT']`, which `ILK_PURSUIT_SADDLE` guards during `stepTransformation`) from **live dynamic suspension heave** (`phys.chassisDynamicHeaveM`). Pass an optional `staticChassisPreloadM?: number` field in `InterlockRuntimeContext` (`state-machine.ts:29-34`) and have `ILK_PURSUIT_SADDLE` (`L248`) test `(ctx.staticChassisPreloadM ?? out['JNT_CHASSIS_ROOT'] ?? 0) < -0.001` (clamping `JNT_CHASSIS_ROOT` only when static preload violates the guard, never clamping valid dynamic street suspension travel).

#### `P0-4`: Mid-Transition Interruption Redirects Teleport Mechanisms (`5.5°–74.7°`) or Skip Leg 0 Entirely
- **Location**: [`src/transformation/state-machine.ts:484-522`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/transformation/state-machine.ts#L484-L522) and [`src/transformation/choreographer.ts:196-232`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/transformation/choreographer.ts#L196-L232).
- **Evidence** (quantified in Section 3.3):
  1. **Hardcoded `0.5` split (`state-machine.ts:497`)**: Sets `progress: twoLeg ? mirroredProgress * 0.5 : mirroredProgress`, whereas `evaluateTransitionPose` (`choreographer.ts:213`) splits legs at `split = d1 / (d1 + d2)` (`0.4615` for `combat -> crab_strafe`, `0.56` for `crab_strafe -> pursuit`). In `INT_02` (`cruise -> crab_strafe @ 0.72 → pursuit`), hubs instantly jump **`5.45°`** backward. Worse, interrupting `cruise -> combat` at `t = 0.05` yields `progress = 0.475 > split (0.4615)`, **skipping Leg 0 completely** and jumping directly into `cruise -> crab_strafe`.
  2. **Missing `progress` rescaling when `state.legTo === 'cruise'` (`state-machine.ts:510-521`)**: Updates `targetMode` and `twoLegSequence` without converting `progress` to `legProgress * newSplit`. Redirecting `combat -> cruise @ 0.75` to `crab_strafe` keeps `progress = 0.75 > 0.4615`, teleporting bay doors `31.8° → 0°`, grapple hatch `49.7° → 0°`, spine to `±0.10 m`, and hubs `0° → 4.5°` in 1 frame. Redirecting `pursuit -> combat` (Leg 0 @ `progress = 0.40`, `legProgress = 0.836`) to `cruise` keeps `progress = 0.40`, teleporting the saddle backward `+29.3°`.
  3. **Asymmetric easing mirror jump (`state-machine.ts:487-506`)**: Switching mid-flight from `cruise -> combat` (`t = 0.21`) onto `combat -> cruise` (`1 - t = 0.79`) evaluates forward `servo_snappy(0.5) = 0.7713` instead of reversing `1 - 0.7713 = 0.2287`, causing an instantaneous **`39.1°` bay-door / `51.6°` hatch jump** even after fixing `split`.
- **Required Fix**:
  1. In `state-machine.ts:487-507` (when `legFrom === 'cruise' && legTo !== 'cruise'`): instead of jumping onto the asymmetric `X_to_cruise` curve with `* 0.5`, **rewind Leg 0 along the exact active `cruise -> legTo` curve (`playDirection = -1`) with `pendingFinalMode = targetMode`** (and when `stepTransformation` reaches `progress <= 0` with `pendingFinalMode !== null`, seamlessly start `cruise -> pendingFinalMode` forward with `progress = 0, playDirection = 1`!). That guarantees **`0.000°` pose discontinuity** across all 62 joints and all asymmetric easing profiles.
  2. In `state-machine.ts:510-521` (when `state.legTo === 'cruise'`): compute the new duration split `split = twoLeg ? d1 / (d1 + d2) : 1` (where `d1 = getModeDurationSec(state.legFrom, 'cruise')`, `d2 = getModeDurationSec('cruise', targetMode)`) and set `progress: clamp01(state.legProgress * split)` (and `currentMode: state.legFrom, legIndex: 0`).

#### `P0-5`: Uncoupled Dynamic Body Pitch, Suspension Heave & Lean Roll Violate Swingarm DoF Stops and Break Ground Contact
- **Location**: [`src/components/BatbikeRig.tsx:456-515`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L456-L515), [`src/simulation/physics.ts:211-245`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/simulation/physics.ts#L211-L245), and [`src/simulation/store.ts:317-328`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/simulation/store.ts#L317-L328).
- **Evidence** (quantified in Section 3.2):
  1. **Post-interlock DoF limit violation (`BatbikeRig.tsx:511-514`)**: `value -= physics.bodyPitchDeg` modifies `JNT_FRONT_SWINGARM` and `JNT_REAR_SWINGARM` *after* `enforceInterlocks()` / `clampPoseMap()`, driving `JNT_FRONT_SWINGARM` to **`-15.81°`** (beyond `-13.3272°` bump stop) under Pursuit hard braking and `JNT_REAR_SWINGARM` to **`+11.80°`** (beyond `+9.9073°` bump stop) under Pursuit full acceleration.
  2. **Broken dynamic tire ground contact**: `physics.ts:215-245` computes `frontDynamicBumpM`, `rearDynamicBumpM`, `chassisDynamicHeaveM`, and `bodyPitchDeg` independently without satisfying rigid-body pitch geometry. Combined with `BatbikeRig.tsx:471` pitching around `(0, 0, 0)` (not `y = 0.46` as the comment claims) and subtracting `bodyPitchDeg` on both swingarms, flat-ground Cruise hard braking lifts the front tire **`+25.9 mm`** into mid-air, Pursuit full accel floats both tires (`+19.6 mm` / `+11.3 mm`), and single-wheel road bumps push the non-bumped tire **`-6.7` to `-9.4 mm`** underground.
  3. **Lean roll floor clipping (`BatbikeRig.tsx:457-464`)**: Rotating `vehicleRootRef` up to `±26°` around `(0, 0, 0)` sinks the `0.42 m` flat-crowned tactical tire shoulders **`74.5–92.1 mm` beneath `y = 0.000 m`** through the reflective Batcave floor.
- **Required Fix**:
  1. Remove the post-clamp `value -= physics.bodyPitchDeg` hack at [`BatbikeRig.tsx:511-514`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L511-L514).
  2. Couple `chassisDynamicHeaveM`, `bodyPitchDeg`, and swingarm pitch geometrically in `store.ts` / `kinematics.ts`: given `chassisY = staticChassisY + chassisDynamicHeaveM`, `pitchRad = bodyPitchDeg * DEG_TO_RAD`, and desired world tire heights `y_tire_F = frontRoadHeightM` and `y_tire_R = rearRoadHeightM` (`0.000 m` on flat ground!), compute each swingarm pivot's exact world height after pitching `sprungBodyRef` and solve the exact local swingarm angle placing each axle at `y = 0.39 + roadHeightM` — then clamp `JNT_FRONT_SWINGARM` / `JNT_REAR_SWINGARM` inside `enforceInterlocks()` (clamping `chassisDynamicHeaveM` / `bodyPitchDeg` to stay strictly inside the bump stops).
  3. In [`BatbikeRig.tsx:457-464`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L457-L464), lift `vehicleRootRef.current.position.y = 0.185 * Math.sin(Math.abs(leanRollRad))` (or pivot lean about the inner contact edge `x = -Math.sign(leanRollRad) * 0.185`) so the leaning tire edge stays planted on `y = 0.000 m` without sinking underground.

---

### `P1 (MAJOR)` Findings

#### `P1-1`: All 5 Reverse Stow Interlock Guards Are Unreachable Dead Code & `BLOCKED_SPEED_CRAB` Fails to Clamp Scrub Hubs
- **Location**: [`src/transformation/state-machine.ts:83-113`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/transformation/state-machine.ts#L83-L113), [`L118-154`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/transformation/state-machine.ts#L118-L154), [`L159-196`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/transformation/state-machine.ts#L159-L196), [`L201-230`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/transformation/state-machine.ts#L201-L230), [`L270-312`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/transformation/state-machine.ts#L270-L312), and [`L348-359`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/transformation/state-machine.ts#L348-L359).
- **Evidence**:
  In `enforceInterlocks(qPrev, qCmd)`, every single forward deploy guard runs *before* its paired reverse stow guard and immediately zeros the payload joint without checking `qPrev`:
  - `ILK_WEAPONS_BAY` (`L85-87`): If `qPrev` has extended cannons (`0.22 m`) and `qCmd` closes doors to `30°`, line 86 teleports cannons to `0` so line 99 (`out['JNT_CANNON_RAIL_L'] > 0.001`) is **always false** — doors close instead of holding `>= 85%`.
  - `ILK_CANNON_GIMBAL` (`L121-154`): `else if (prevGimbalActive)` only executes when `railsReady` is *already* true (`>= 0.2089 m`), making line 144 (`< 0.209 m`) dead code.
  - `ILK_GRAPPLE_COWL` (`L160-196`), `ILK_THRUSTER_CLEARANCE` (`L210-230`), and `ILK_HUB_PIVOT_CLEARANCE` (`L281-311`): Identical shadowing — e.g., retracting the spine while hubs are at `90°` teleports hubs straight to `0°` instead of holding the spine at `±0.10 m`.
  - `BLOCKED_SPEED_CRAB` (`L348-359`): Flags `severity = 'BLOCKED'` without clamping `JNT_FRONT_HUB_PIVOT` / `JNT_REAR_HUB_PIVOT` to `0`, allowing manual scrubbing to pivot wheels `90°` sideways at `170 km/h`.
- **Required Fix**:
  Evaluate **reverse stow guards FIRST** using `qPrev` (e.g., if `prevRailL > 0.001 || prevRailR > 0.001` and `cmdDoor < 85%`, clamp `out['JNT_BAY_DOOR_L/R'] = Math.max(..., 0.85 * 72)`; if `prevHubRotated` and spine tries to retract or steer tries to move, hold spine `>= ±0.10 m` and `steer = 0`; etc.), and ONLY apply forward deploy clamping when the payload was stowed in `qPrev`. Inside `BLOCKED_SPEED_CRAB` (`L348-359`), also clamp `out['JNT_FRONT_HUB_PIVOT'] = 0` and `out['JNT_REAR_HUB_PIVOT'] = 0` whenever `qPrev` hubs are at `0°`.

#### `P1-2`: Manual Scrubber Teleports on Initial Cruise Drag (`progress: 1`) and 2-Leg `0%` Re-Drag
- **Location**: [`src/transformation/state-machine.ts:394-420`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/transformation/state-machine.ts#L394-L420), [`L573-615`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/transformation/state-machine.ts#L573-L615), and [`src/simulation/store.ts:121-125`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/simulation/store.ts#L121-L125).
- **Evidence**:
  1. `createInitialTransformationState('cruise')` (`L401`) initializes `progress: 1` (`100%` on the HUD slider!). When the user grabs the scrubber at `100%` and nudges left to `99%`, `scrubTransformation()` sees `from === to === 'cruise'`, sets `from = 'cruise', to = 'crab_strafe'`, and evaluates `t = 0.99` — **instantly teleporting the bike from Cruise (`0%`) to `99%` Crab-Strafe (wheels snap `90°`!)**. The exact same teleport happens after completing any `X -> cruise` transition (which also ends at `progress: 1`).
  2. Dragging a 2-leg transition (e.g. `pursuit -> combat`) down to `0%` settles `currentMode = targetMode = 'pursuit'`; nudging back right to `1%` hits `L588-589` (`from = 'cruise', to = 'pursuit'`), **teleporting from Pursuit (`100%`) straight to Cruise (`1%`)**.
  3. `store.ts:123` updates `lastScrubTarget` to `mode` even when `requestModeTransition()` returns `BLOCKED_SPEED_CRAB`.
- **Required Fix**:
  1. Initialize `createInitialTransformationState('cruise')` with `progress: 0, legProgress: 0` (and add explicit `scrubFrom` / `scrubTo` fields on `TransformationState`, initialized to `'cruise'` / `'crab_strafe'`, updated whenever a transition starts, and preserved upon completion so dragging backward from `100%` or forward from `0%` ALWAYS scrubs continuously along the exact settled pair with zero teleport).
  2. In `store.ts:123`, only update `lastScrubTarget` when `nextTransform.interlockStatus.severity !== 'BLOCKED'`.

#### `P1-3`: X-Ray Kinematic Skeleton Overlay Double-Rotates and Detaches During Lean & Crab-Strafe Yaw Spin
- **Location**: [`src/components/BatbikeRig.tsx:587-635`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L587-L635) and [`src/components/InspectorOverlay.tsx:106-136`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/InspectorOverlay.tsx#L106-L136).
- **Evidence**:
  `<InspectorOverlay registryRef={registryRef} />` is mounted as a **child** of `<group ref={vehicleRootRef}>` (which carries `vehicleYawRad` and `leanRollDeg`). Yet `InspectorOverlay.tsx:108-135` reads **world-space** `cached.node.getWorldPosition(scratch.pos)` and `cached.node.getWorldQuaternion(scratch.quat)` and composes them directly into local `InstancedMesh` matrices. Thus whenever the bike leans or performs a Crab-Strafe zero-turn spin, all 56 cyan pivot rings and orange axis vectors **double-rotate** and fly completely off the bike.
- **Required Fix**:
  Move `<InspectorOverlay registryRef={registryRef} />` outside `<group ref={vehicleRootRef}>` as a sibling inside a fragment `<>...</>` in [`src/components/BatbikeRig.tsx:586-636`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L586-L636).

#### `P1-4`: `1,865` Un-Deduplicated Per-Mesh Material Clones Degrade WebGL Performance & Risk StrictMode X-Ray Corruption
- **Location**: [`src/components/BatbikeRig.tsx:206-361`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L206-L361).
- **Evidence**:
  1. The 6 GLBs contain **`1,865` meshes** sharing only `~12–14` unique materials per part (`~75` across all 6 parts). `BatbikeRig.tsx:231, 243` calls `obj.material.clone()` **per mesh**, creating **`1,865` separate `MeshStandardMaterial` instances** (~25× overhead in material state bindings, uniform uploads, and `applyEmissiveMaterials` bucket iterations across 3 render passes: main + 2048 shadow + 512 reflector = `~5,600` draw calls/frame).
  2. In React 19 `<StrictMode>` (`src/main.tsx:12`), if Effect 1 cleanup disposes `origMap` while `xrayMode === true` (after Effect 2 swapped `mesh.material = overlayMaterials.xrayFrame`), remounting Effect 1 on the retained `sceneClone` reads `obj.material` (`xrayFrame`) and clones it as the "original material", permanently breaking X-Ray OFF restoration.
- **Required Fix**:
  1. Deduplicate material clones per `LoadedPartScene` using `const matCloneCache = new Map<THREE.Material, THREE.Material>()` (reducing `1,865` clones to `~75` and keeping `emissiveBucketsRef` to `<= 4` entries per part). Dispose each unique value of `matCloneCache.values()` once on unmount.
  2. Store a `sourceMaterialMap` captured once inside `useMemo` when `sceneClone` is created (before any X-Ray swap), or restore `mesh.material = origMat` before disposing in Effect 1's cleanup (`L319-326`), so remounting under StrictMode always clones the true PBR material.

#### `P1-5`: Floor Speed Grid Scrolls Sideways/Backwards After Crab-Strafe Spin & Telemetry Double-Counts `chassisDynamicHeaveM`
- **Location**: [`src/simulation/physics.ts:152, 195, 315-316`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/simulation/physics.ts#L152), [`src/components/SceneEnvironment.tsx:74-81`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/SceneEnvironment.tsx#L74-L81), and [`src/simulation/telemetry.ts:29, 47-69`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/simulation/telemetry.ts#L29).
- **Evidence**:
  1. `physics.ts:152, 195` integrates `roadScrollX += lateralSpeedMs * dt` and `roadScrollZ += speedMs * dt` in vehicle-local axes without rotating by `vehicleYawRad`, while `TacticalSpeedGrid` (`SceneEnvironment.tsx:84-91`) stays aligned to world axes. After spinning `90°` or `180°` with `Q`/`E` in Crab-Strafe, driving forward (`W`) or strafing (`A`/`D`) scrolls the floor **perpendicular or opposite** to the rolling tires!
  2. `store.ts:325` stores `totalChassisY = staticChassisY + phys.chassisDynamicHeaveM` in `pose['JNT_CHASSIS_ROOT']`, then passes that pose to `computeTelemetrySnapshot()`. `telemetry.ts:29` reads `pose['JNT_CHASSIS_ROOT']` as `staticChassisY`, then line 48 adds `physics.chassisDynamicHeaveM` a **second time**, and lines 55–69 double-count dynamic heave on top of `frontDynamicBumpM` / `rearDynamicBumpM` (`~15 mm` error in Pursuit braking/accel telemetry).
- **Required Fix**:
  1. In [`src/simulation/physics.ts:152, 195, 315-316`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/simulation/physics.ts#L152), transform vehicle velocity into world XZ via `vehicleYawRad`:
     ```ts
     const cosY = Math.cos(vehicleYawRad);
     const sinY = Math.sin(vehicleYawRad);
     const worldVx = speedMs * sinY + lateralSpeedMs * cosY;
     const worldVz = speedMs * cosY - lateralSpeedMs * sinY;
     roadScrollX += worldVx * dt;
     roadScrollZ += worldVz * dt;
     ```
     (and use `worldVx * dt` / `worldVz * dt` for `worldX` / `worldZ`).
  2. In [`src/simulation/telemetry.ts:29, 47-69`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/simulation/telemetry.ts#L29), recover `staticPreloadY = pose['JNT_CHASSIS_ROOT'] - physics.chassisDynamicHeaveM` (or pass `staticChassisY` explicitly from `store.ts`) so `solveSwingarmCompensation`, `rideHeightMm`, and `suspensionTravelFront/RearMm` never double-count `chassisDynamicHeaveM`.

#### `P1-6`: `low_wheel` Camera Preset (`polar = 95.54°`) Fights `OrbitControls.maxPolarAngle` (`87.5°`) Every Frame Forever
- **Location**: [`src/components/CameraRig.tsx:106-126`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/CameraRig.tsx#L106-L126).
- **Evidence**:
  `specs/transformation.json:4235-4254` defines `low_wheel` with `position_gltf: [1.28, 0.34, 1.72]` and `target_gltf: [0.04, 0.48, 0.98]`, which has an upward-looking polar angle of **`95.54°`**, while `orbit_constraints.max_polar_deg` is **`87.5°`**. Every frame, `CameraRig.tsx:107` lerps toward `y = 0.34`, then line 110 calls `controls.update()`, which clamps `camera.position` back up to `y = 0.543 m` (`87.5°`). Because `posErr >= 0.203 m > 0.015 m`, `isAnimatingPresetRef.current` **never clears** and fights `OrbitControls` on every frame indefinitely, never reaching the intended low-wheel hero framing.
- **Required Fix**:
  In [`src/components/CameraRig.tsx:125`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/CameraRig.tsx#L125), compute the preset's native polar angle `presetPolarRad = Math.acos(clamp((pos[1] - tgt[1]) / dist, -1, 1))` and set `maxPolar = Math.max(specMaxPolarRad, presetPolarRad + 0.02)` (clamping `camera.position.y = Math.max(0.08, camera.position.y)` so the lens never dips below the Batcave floor).

---

### `P2 (MINOR)` Findings

1. **`P2-1` — Ancestor-immune `localAxis` caching & `sceneClone` effect dep** ([`BatbikeRig.tsx:257-268, 361`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L257-L268)): Compute `invParentQuat` for `axisVec` strictly relative to `sceneClone` (walking up to `sceneClone`, excluding `vehicleRootRef`) so late `<Suspense>` mounts during vehicle yaw/lean never skew joint axes; add `sceneClone` to Effect 2's dependency array (`L361`).
2. **`P2-2` — Frame-rate-independent damping, steering auto-center & gimbal input clamping** ([`physics.ts:130-304`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/simulation/physics.ts#L130-L304), [`BatbikeRig.tsx:452`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/BatbikeRig.tsx#L452), [`store.ts:311`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/simulation/store.ts#L311)): Replace `Math.min(1, dt * k)` with `1 - Math.exp(-k * dt)` (matching `CameraRig.tsx:50`) for identical damping from 20–144 FPS; clamp `input.gimbalYawNorm` to `[-1, 1]` before scaling (`L281-289`); blend `JNT_FRONT_STEER` smoothly from its pre-transition angle to `0°` during `t ∈ [0, 0.2]` instead of 1-frame snapping on Crab-Strafe entry.
3. **`P2-3` — Keyboard shortcut blocking on focused `<input type="range">` & slider overwrite** ([`App.tsx:24-36, 40-55, 98-100`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/App.tsx#L24-L36)): After dragging any HUD range slider (scrubber, exploded view, throttle), `<input type="range">` keeps focus and blocks `1–4`, `WASD`, `Space`, `X`, `C`, `R` (`target.tagName === 'INPUT'`). Only suppress Arrow keys on `type="range"` inputs (or blur on pointer-up), add `!e.repeat` to `Digit1`–`Digit4`, and don't overwrite manual HUD `throttle`/`airBrakeManual` sliders when pressing unrelated steering/cannon keys.
4. **`P2-4` — WebAudio node disconnection & `dispose()` hygiene** ([`audio-vfx.ts:342-630`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/transformation/audio-vfx.ts#L342-L630)): Disconnect short-lived one-shot `bus` GainNodes via `onended`, and null out `turbinePrimaryOsc`, `turbineHarmonicOsc`, `turbineNoiseSrc`, `turbineNoiseFilter`, `turbineGain`, and noise buffers inside `dispose()` (`L617-630`).
5. **`P2-5` — Minor rendering, HUD responsive & telemetry polish** ([`SceneEnvironment.tsx:101-116, 261`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/SceneEnvironment.tsx#L101-L116), [`styles.css:62-74, 610-620`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/styles.css#L62-L74), [`TacticalHUD.tsx:378-381`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/components/TacticalHUD.tsx#L378-L381), [`store.ts:83, 237`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/simulation/store.ts#L83)): Cache the 5 `TurntableRing` `THREE.Color` instances outside `useFrame`; hoist `keys` in `applyEmissiveMaterials` (`audio-vfx.ts:151`); keep `.hud-interlock-badge` visible in compact form below `960px` instead of `display: none` and guard topbar flex crowding around `960–1150px`; add `warn` highlight for `turbineRpm > 38500`; reset `uiSyncAccumulator = 0` in `resetSimulation()`.
6. **`P2-6` — Expand Vitest regression suite** ([`src/tests/kinematics.test.ts`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/tests/kinematics.test.ts), [`src/tests/clearance.test.ts`](file:///home/rxdev/dev/proyectos-valer-verga/3js-try/src/tests/clearance.test.ts)): Add automated tests for: (a) `useBatpodStore.getState().tick(1/60)` completing `cruise -> pursuit` in `~2.2 s` (±1 frame) and zero false `HOLD` under Cruise throttle/brake, (b) 2-point shock quaternion tracking under swingarm pitch + `28°` steer + `90°` yaw (`< 0.01°` error), (c) max single-frame joint jump (`< 1°`) across all mid-transition redirects & scrubber edge drags, (d) all 5 reverse stow interlock guards, and (e) `stepSimPhysics` wheel spin coupling (`ω = v / R`) and Crab-Strafe opposing spin.

---

## 5. Final Verdict

**`VERDICT: FAIL (Remediation Required)`**

Resolve all **5 `P0 (BLOCKER)`** and **6 `P1 (MAJOR)`** defects above in `src/`, add the regression tests in `P2-6`, verify `npx tsc --noEmit && npm test && npm run build`, and resubmit for R7 re-verification.
