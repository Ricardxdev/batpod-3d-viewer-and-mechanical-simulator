# Batman Bike ("Batpod") — Tech-Realistic 3D Viewer & Mechanical Simulator Plan

## 1. Project Vision & Engineering Goals

Build an interactive, browser-based **3D Viewer & Mechanical Simulator** of a tech-realistic, mechanically compliant Batman tactical motorcycle using a **Headless Blender 5.3 (`bpy`) → glTF/GLB → React Three Fiber** pipeline.

### Core Engineering Pillars
1. **Mechanical Compliance (Zero "Sci-Fi Magic" Parts)**
   - Every moving component is attached via an explicit physical joint (**revolute hinge**, **prismatic linear rail**, **universal/gimbal joint**, or **two-point hydraulic cylinder**).
   - Scene-graph hierarchies mirror real **structural load paths** (`ground → tire → rim/hub → caliper/trunnion → swingarm → shock/linkage → telescoping spine`).
   - Hydraulic pistons and shock dampers use real two-point kinematics (`barrel` and `rod` track opposing anchor pins, enforcing `stroke ≤ barrelLength`).
   - Steering geometry enforces valid **rake (`24°`), trail, steering lock (`±28°`)**, and synchronized handlebar/arm-cradle linkages.
   - Zero mesh interpenetration (clipping) across all valid combinations of steering lock, suspension travel, and transformation progress `t ∈ [0, 1]`.

2. **True Hard-Surface 3D Modeling (Headless Blender 5.3 `bpy`)**
   - Every mechanical subsystem is modeled programmatically in **Blender 5.3** (`--background`) using real hard-surface workflows: **BMesh profiling, Booleans, Bevel + Weighted Normals, Subdivision/Bezier-lofted stealth armor cowls, arrayed directional tire treads, ventilated brake rotors, UV unwrapping, and PBR Principled BSDF shaders**.
   - Every joint axis is exported as a **named glTF Empty pivot node** (e.g., `JNT_FRONT_STEER`, `JNT_SPINE_TELESCOPE`, `JNT_CANNON_L_RAIL`) aligned to sub-millimeter precision with our shared JSON datum contract.
   - Each part build also outputs a **geometric bounding/datum JSON report** and **headless Cycles CPU multi-angle review renders (PNG)** so Reviewer Agents can visually AND mathematically audit every part.

3. **Mechanically Sound Multi-Mode Transformation**
   - Choreographed, interlocked mechanical stages (`latch release → panel clearance → telescoping spine / rotating hubs / saddle shift → weapon gimbal deployment → lock-pin engagement`) with zero mid-transition clipping.

4. **Interactive React Three Fiber Viewer & Physics Simulator**
   - **Inspection Mode**: Orbit/Chase/Wheel/Cockpit cameras, part isolation, exploded assembly view, X-ray / kinematic skeleton overlay, and clickable part inspection.
   - **Simulator Mode**: Live throttle, braking (front dive / rear squat), steering & counter-steer lean, real-time suspension compression over virtual road bumps, exact ground-locked wheel roll (`ω = v / R`), and 90° hub-pivot lateral crab-strafe.
   - **Transformation Deck**: One-click mode transitions plus a **manual 0%–100% timeline scrubber** to inspect every linkage mid-motion.

---

## 2. Locked Tech Stack & Asset Pipeline

| Layer | Technology | Role |
| :--- | :--- | :--- |
| **3D Modeling** | **Headless Blender 5.3.0 (`bpy`)** | Deterministic hard-surface CAD/sub-D modeling, booleans, bevels, UVs, PBR materials, named joint pivots, and `.glb` export. |
| **Review Rendering** | **Blender Cycles (CPU headless)** | Multi-angle shaded + orthographic review sheets (`docs/renders/*.png`) for visual inspection by Reviewer Agents on Ryzen 5 4500U. |
| **Shared Contracts** | **Canonical JSON (`specs/datums.json`, `specs/transformation.json`)** | Single source of truth consumed by **both** Python (`modeling/`) and TypeScript (`src/`). |
| **3D Runtime** | **React 19 + Vite + TypeScript + React Three Fiber (`@react-three/fiber`)** | High-FPS WebGL viewer & deterministic `useFrame` kinematic/physics simulation engine. |
| **Scene & FX** | **`@react-three/drei` + `@react-three/postprocessing`** | Studio `<Environment>`/`<Lightformer>` reflections, wet-asphalt `<MeshReflectorMaterial>` Batcave floor, soft shadows, ACES Filmic tone mapping & subtle bloom. |
| **UI / Telemetry** | **React + CSS Tactical HUD** | Live telemetry gauges, mode selector, transformation scrubber, exploded-view/X-ray toggles, and simulator drive controls. |
| **Automated QA** | **Vitest + Python Geometry Validator** | Automated checks for datum tolerances (`≤ 1 mm`), hydraulic stroke limits, joint clamping, and swept-volume collision envelopes across `t ∈ [0, 1]`. |

### Single-Source Coordinate & Blender→Three.js Mapping
To eliminate axis-conversion bugs across 18 agents, **all specs in `specs/datums.json` use canonical Three.js / glTF meters**:
- **Units**: `1.0 = 1.0 meter` (real-world scale).
- **glTF / Three.js Axes (Canonical)**:
  - `+Y`: Up (`y = 0.000` is ground contact plane).
  - `+Z`: Forward (direction of travel).
  - `+X`: Rider's Left (`-X` = Rider's Right; symmetric parts mirror across `X = 0`).
- **Blender Modeling Axes** (automatically mapped via `modeling/common/coords.py` and `export_yup=True` on glTF export):
  - `blender_point(x, y, z) = (x, -z, y)`
  - Blender `+Z` = Up (`z = 0.0` ground) · Blender `-Y` = Forward · Blender `+X` = Rider's Left.
- **Origin `(0, 0, 0)`**: Ground contact midpoint directly beneath the **nominal mid-wheelbase center** in *Cruise Mode*.
- **Baseline Dimensions (Cruise Mode)**:
  - Wheelbase: `2.15 m` (Front axle `z = +1.075 m`, Rear axle `z = -1.075 m`).
  - Oversized Tactical Tires: Diameter `0.78 m` (`R = 0.39 m`), Width `0.42 m` (axle height `y = 0.39 m`).
  - Overall Length: `~3.05 m` | Width: `~0.98 m` | Saddle Height: `~0.76 m` | Ground Clearance: `0.19 m`.

### Blender 5.3 API Guardrails (Mandatory for All Modeling Agents)
- Use Blender 5.x `Principled BSDF` socket names (`'Specular IOR Level'`, `'Coat Weight'`, `'Emission Color'`, `'Emission Strength'`).
- Do **not** use deprecated `mesh.use_auto_smooth` — use `BEVEL` + `WEIGHTED_NORMAL` modifiers or sharp-edge marking / Geometry Nodes `Smooth by Angle`.
- Export with `bpy.ops.export_scene.gltf(export_format='GLB', export_yup=True, export_apply=True, export_extras=True)` while preserving Empty parent/child joint transforms (`export_apply` applies mesh modifiers without collapsing Empty pivot hierarchy).
- Keep Cycles CPU review renders lightweight (`1280×720`, `32–48` samples with OpenImageDenoise) so each part renders cleanly in seconds on Ryzen 5 4500U.

### Repository Layout
```text
3js-try/
├── PLAN.md
├── package.json
├── tsconfig.json
├── vite.config.ts
├── index.html
├── specs/
│   ├── datums.json                     # Canonical bolt datums, joint axes & envelopes (Python + TS)
│   └── transformation.json             # Canonical modes, stages, interlocks & curves (Python + TS)
├── docs/
│   ├── transformation-kinematics.md    # Output of Agent T1
│   ├── transformation-sequencing.md    # Output of Agent T2
│   ├── transformation-actuation.md     # Output of Agent T3
│   ├── renders/                        # Headless Cycles CPU multi-angle review sheets (*.png)
│   └── reviews/                        # Audit reports from Agents R1–R8 (*.md)
├── modeling/                           # Headless Blender 5.3 bpy modeling pipeline
│   ├── build_all.py                    # Orchestrates part builds, .glb exports & review renders
│   ├── validate_assembly.py            # Loads all .blends/.glbs, checks datums & mesh collisions
│   ├── common/
│   │   ├── coords.py                   # Canonical glTF ↔ Blender coordinate transform helpers
│   │   ├── materials.py                # Shared Blender Principled PBR shader library
│   │   ├── hardware.py                 # Reusable hex bolts, bearings, clevises, braided hoses
│   │   └── render_sheet.py             # Standardized 4-view Cycles CPU review renderer
│   └── parts/
│       ├── b1_chassis.py               # Owned by Agent B1 → public/models/chassis.glb
│       ├── b2_front_assembly.py        # Owned by Agent B2 → public/models/front_assembly.glb
│       ├── b3_rear_powertrain.py       # Owned by Agent B3 → public/models/rear_powertrain.glb
│       ├── b4_ergonomics.py            # Owned by Agent B4 → public/models/ergonomics.glb
│       ├── b5_armor_aero.py            # Owned by Agent B5 → public/models/armor_aero.glb
│       └── b6_weapons.py               # Owned by Agent B6 → public/models/weapons.glb
├── public/
│   └── models/                         # Compiled .glb sub-assemblies + geometry manifests (.json)
└── src/                                # React Three Fiber 3D Viewer & Physics Simulator (Agent B7)
    ├── main.tsx
    ├── App.tsx
    ├── core/
    │   ├── types.ts                    # JointNodeMap, RigState, PartManifest, ModeId
    │   ├── kinematics.ts               # 2-point hydraulic solver, 4-bar linkage, DoF clamping
    │   └── spec-loader.ts              # Typed loader for specs/datums.json & transformation.json
    ├── transformation/
    │   ├── state-machine.ts            # Mode transitions & mechanical interlock enforcement
    │   ├── choreographer.ts            # Evaluates joint transforms at normalized time t ∈ [0,1]
    │   └── audio-vfx.ts                # Procedural WebAudio servo/pneumatic cues & emissive states
    ├── simulation/
    │   ├── physics.ts                  # Throttle, dive/squat, steering, lean, bumps, crab-strafe
    │   └── telemetry.ts                # Live engineering telemetry state
    ├── components/
    │   ├── BatbikeRig.tsx              # Loads B1–B6 .glb files & drives named joint pivots
    │   ├── SceneEnvironment.tsx        # Studio Lightformers, Batcave reflector floor, postprocessing
    │   ├── CameraRig.tsx               # Orbit, Chase, Low-Wheel & Cockpit camera presets
    │   ├── InspectorOverlay.tsx        # Exploded view, X-ray wireframe, part highlight & callouts
    │   └── TacticalHUD.tsx             # Telemetry gauges, drive controls & transformation scrubber
    └── tests/
        ├── kinematics.test.ts          # Hydraulic stroke ratios, joint limits & wheel coupling
        ├── datums.test.ts              # Mount-point alignment tolerance checks against manifests
        └── clearance.test.ts           # Swept-volume collision checks across all 4 modes & t∈[0,1]
```

---

## 3. Multi-Agent Organization & Execution Topology

The project executes in **four phases** across **three specialized agent squads (18 agents total)**:
1. **Transformation Planning Squad (`T1–T3`)** — Runs *first* to lock the kinematic, interlock, and clearance contracts (`specs/transformation.json` & `specs/datums.json`) so every Blender modeler builds transformation-ready hinges, rails, and clearance pockets from day one.
2. **Part Builder Squad (`B1–B7`)** — Six parallel Blender `bpy` modelers (`B1–B6`) + one React Three Fiber Viewer/Simulator architect (`B7`), each owning isolated files with zero write conflicts.
3. **Independent Review Squad (`R1–R8`)** — One dedicated reviewer per builder (`R1–R7`) inspecting both the **code/manifests** and the **headless Cycles review renders**, plus an Integration & Transformation Auditor (`R8`) validating the full assembled bike.

```mermaid
flowchart TD
    P0["Phase 0: Scaffolding, Shared Blender Utils & Base Datums"] --> T1 & T2 & T3

    subgraph Wave1["Phase 1: Transformation Planning Squad (3 Agents)"]
        T1["Agent T1: Kinematics & Modes Architect"]
        T2["Agent T2: Clearance & Phase Sequencing Planner"]
        T3["Agent T3: Actuation, Hydraulics & Sensory Choreographer"]
    end

    T1 & T2 & T3 --> Lock["Contract Lock: specs/datums.json & specs/transformation.json"]
    Lock --> B1 & B2 & B3 & B4 & B5 & B6 & B7

    subgraph Wave2["Phase 2: Part Builder Squad (7 Parallel Agents)"]
        B1["Agent B1: Chassis & Spine (bpy)"]
        B2["Agent B2: Front Fork, Steering & Wheel (bpy)"]
        B3["Agent B3: Rear Swingarm, Powertrain & Wheel (bpy)"]
        B4["Agent B4: Ergonomics & Rotating Saddle (bpy)"]
        B5["Agent B5: Armored Cowling & Active Aero (bpy)"]
        B6["Agent B6: Tactical Weapons & Grapple (bpy)"]
        B7["Agent B7: R3F Viewer, Physics & HUD (TS/React)"]
    end

    B1 --> R1["Agent R1: Chassis Reviewer"]
    B2 --> R2["Agent R2: Front Assembly Reviewer"]
    B3 --> R3["Agent R3: Rear/Powertrain Reviewer"]
    B4 --> R4["Agent R4: Ergonomics Reviewer"]
    B5 --> R5["Agent R5: Armor/Aero Reviewer"]
    B6 --> R6["Agent R6: Weapons Reviewer"]
    B7 --> R7["Agent R7: Viewer & Physics Reviewer"]

    subgraph Wave3["Phase 3: Dedicated Review Squad (7 Part Reviewers + 1 Integration Auditor)"]
        R1 & R2 & R3 & R4 & R5 & R6 & R7 --> R8["Agent R8: Cross-Assembly & Transformation Auditor"]
    end

    R8 --> P4["Phase 4: Remediation, Automated Tests & Live Browser Verification"]
```

---

## 4. Detailed Agent Assignments

### Phase 1 — Transformation Planning Squad (3 Agents)

| Agent ID | Role | Scope & Responsibilities | Deliverables |
| :--- | :--- | :--- | :--- |
| **Agent T1** | **Transformation Kinematics & Modes Architect** | Define the **4 operational modes** and exact physical mechanisms:<br>1. **Cruise / Street**: Nominal `2.15 m` wheelbase, upright saddle, weapons recessed behind flush armor, low-profile aero.<br>2. **Pursuit / High-Speed Aero**: Spine telescopes `+0.18 m`, active hydraulic preload drops ride height `-0.055 m`, saddle & chest-cradle pitch forward `22°` on a four-bar linkage, aero shrouds close flush, rear turbine thruster petals open.<br>3. **Combat / Weapons-Deployed**: Front upper/side armor bay doors slide & hinge clear on dual-link arms, twin 40mm cannon gimbals extend `+0.22 m` on linear rails and engage stabilized pitch/yaw mounts, grapple pod elevates, targeting optics deploy.<br>4. **Tactical Hub-Pivot / Crab-Strafe (Batpod Signature)**: Spine extends `+0.12 m` to open tire clearance; front & rear wheel carrier yokes unlock and rotate `±90°` around vertical trunnion axes, enabling lateral strafing and zero-radius spin turns.<br>Define every named Blender Empty pivot (`JNT_*`), axis vector, and DoF range. | `docs/transformation-kinematics.md`<br>Joint/mode tables in `specs/transformation.json` & `specs/datums.json` |
| **Agent T2** | **Clearance, Collision & Phase Sequencing Planner** | Design the **deterministic multi-stage state machine** guaranteeing zero collisions at every `t ∈ [0, 1]` (including mid-transition reversals):<br>• Define strict **mechanical interlocks** (e.g., *Bay Doors ≥ 85% open before Cannon Rails move*; *Spine Extension = 100% before Wheel Carrier Yokes unlock for 90° pivot*).<br>• Compute swept-volume bounding boxes for all moving groups under combined worst-case suspension compression + steering lock.<br>• Specify the automated test assertions for `modeling/validate_assembly.py` and `src/tests/clearance.test.ts`. | `docs/transformation-sequencing.md`<br>Stage timelines, interlocks & clearance boxes in `specs/transformation.json` |
| **Agent T3** | **Actuation, Hydraulics, Telemetry & Sensory Choreographer** | Design physical actuation realism and sensory choreography:<br>• Bind every joint motion to real actuators (**hydraulic cylinders, lead-screw rails, rotary servo drums, lock pins**).<br>• Define physically weighted easing curves (breakaway inertia, steady hydraulic travel, damped end-stop with subtle mechanical lock-pin snap).<br>• Map diagnostic emissive LED states (cyan = locked, amber = in-transit, red = weapons armed), vent shutters, camera focus presets, and procedural WebAudio foley cues. | `docs/transformation-actuation.md`<br>Easing profiles, actuator bindings & audio/VFX cues in `specs/transformation.json` |

---

### Phase 2 — Part Builder Squad (7 Parallel Agents)

Each Blender agent (`B1–B6`) produces: (1) its parametric `modeling/parts/b*.py` script, (2) compiled `public/models/<part>.glb` with named `JNT_*` pivot empties, (3) `public/models/<part>.manifest.json` (exported pivot coordinates + bounding boxes), and (4) a 4-angle Cycles CPU review sheet (`docs/renders/<part>.png`).

| Agent ID | Subsystem | Owned Paths | Mechanical & Modeling Responsibilities |
| :--- | :--- | :--- | :--- |
| **Agent B1** | **Main Chassis, Telescoping Spine & Subframe** | `modeling/parts/b1_chassis.py` | • Machined CNC carbon-titanium central monocoque spine with **prismatic telescoping inner/outer rail** (`0` to `+0.18 m`) and dual hydraulic drive cylinders.<br>• Structural steering-head bulkhead, rear swingarm pivot clevis, battery/reactor housing with cooling fins, gusseted brackets, recessed lightening pockets (booleans), and bolted datum bosses for B2–B6. |
| **Agent B2** | **Front Assembly, Dual-Swingarm Fork, Steering & Front Wheel** | `modeling/parts/b2_front_assembly.py` | • Batpod-style **dual-sided extended front swingarms** with twin inclined coil-over hydraulic shocks & linkage pins.<br>• Steering head yoke (`24°` rake, valid trail), steering damper, and **90° vertical trunnion hub-pivot yoke** for Crab-Strafe mode.<br>• Oversized `0.78 m × 0.42 m` tactical tire with arrayed directional tread blocks, hubless/rim-drive inner ring, twin drilled/slotted brake rotors, and radial 6-piston brake calipers aligned strictly to the rotor plane. |
| **Agent B3** | **Rear Swingarm, Powertrain, Turbine & Rear Wheel** | `modeling/parts/b3_rear_powertrain.py` | • Reinforced dual-beam rear swingarm coaxial with B1's clevis, progressive rising-rate monoshock linkage.<br>• Hybrid axial-flux electric + micro-turbine core: ribbed stator casing, intake plenum, heat-blued exhaust ducts, and **variable-aperture articulated thruster petals** (open in Pursuit mode).<br>• Rear `0.78 m × 0.42 m` tactical wheel, rim-drive ring, rear brake assembly, and synchronized **90° hub-pivot carrier**. |
| **Agent B4** | **Rider Ergonomics, Articulated Saddle, Arm-Cradles & Controls** | `modeling/parts/b4_ergonomics.py` | • Sculpted **articulated saddle & armored chest-support pad** mounted on a four-bar tilting linkage (`0°` Cruise upright to `22°` Pursuit prone tuck).<br>• Contoured forearm gauntlets/shields integrated with twist-grips, machined brake/clutch levers, tactical switches, and mechanical steering linkage rods.<br>• Adjustable CNC rear-set footpegs, heel guards, and rear master cylinder. |
| **Agent B5** | **Armored Cowling, Active Aero & Lighting** | `modeling/parts/b5_armor_aero.py` | • Multi-plate angular stealth armor panels (beveled ballistic ceramic & woven carbon composite) with clean `3–6 mm` panel gaps and explicit **hinge brackets / sliding tracks**.<br>• Actuated weapon-bay doors (sweep clear of B6), active braking aero flaps, and side radiator louvers.<br>• Dual LED projector headlamps, recessed blade tail/brake light, and emissive mode-status telemetry strips. |
| **Agent B6** | **Tactical Weapons & Utility Systems** | `modeling/parts/b6_weapons.py` | • Twin forward-mounted **40mm autocannons** on prismatic telescoping rails + stabilized pitch/yaw gimbals (`±12°` pitch, `±15°` yaw).<br>• Mechanically linked **recoil barrel sleeves**, perforated muzzle brakes, cooling jackets, and flexible ammunition feed chutes.<br>• Retractable micro-grappling launcher & LiDAR/targeting optics pod fitting strictly inside B5's stowed envelope. |
| **Agent B7** | **R3F 3D Viewer, Physics Simulator & Tactical HUD** | `src/` | • React Three Fiber + Drei + Postprocessing app loading `public/models/*.glb` via `useGLTF` and binding every `JNT_*` Empty to the TypeScript kinematic & transformation engine.<br>• Studio `<Environment>` + `<Lightformer>` lighting + wet-asphalt Batcave `<MeshReflectorMaterial>` floor + Orbit/Chase/Wheel/Cockpit cameras.<br>• Real-time physics simulation (throttle, brake dive/squat, steering, lean, virtual bump terrain, `ω = v / R` wheel lock, lateral crab-strafe) + Exploded View + X-Ray mode + Tactical Telemetry HUD & 0–100% transformation scrubber. |

---

### Phase 3 — Independent Part Review & Integration Audit Squad (8 Agents)

Every builder's output is audited by a **separate Reviewer Agent** who inspects both the source script/manifests **and** the headless Cycles review render (`docs/renders/<part>.png`), writing a Pass/Fail report to `docs/reviews/`.

| Reviewer ID | Audits | Primary Review Focus |
| :--- | :--- | :--- |
| **Agent R1** | **B1 (Chassis)** | Load-path continuity, telescoping rail structural overlap at max `+0.18 m` extension, datum alignment `≤ 1 mm`, bevel/normal shading quality in `docs/renders/chassis.png`. |
| **Agent R2** | **B2 (Front Assembly)** | Steering rake/trail geometry, caliper-to-rotor coplanarity, shock rod stroke `≤` barrel length, zero tire-to-fork clipping at max steer (`±28°`), full bump (`140 mm`), and `90°` hub-pivot. |
| **Agent R3** | **B3 (Rear & Powertrain)** | Swingarm pivot coaxial fit with B1 clevis, rising-rate shock linkage (no dead-center lock), thruster petal clearances, rear tire ground contact at `y = 0`, hub-pivot envelope. |
| **Agent R4** | **B4 (Ergonomics)** | Four-bar saddle linkage accuracy, rider posture clearance (torso/knees/forearms vs frame & shrouds in Cruise & Pursuit), steering linkage synchronization. |
| **Agent R5** | **B5 (Armor & Aero)** | Real hinge/slide pivots (zero floating-door rotations), consistent `3–6 mm` panel seams, bay-door clearance vs B6 weapons, air-brake travel limits, clean weighted-normal shading. |
| **Agent R6** | **B6 (Weapons)** | Stowed volume strictly inside closed B5 bay, linear rail & lock-pin geometry, gimbal limits preventing barrel-to-tire/cowl collisions, recoil barrel slide mechanics. |
| **Agent R7** | **B7 (R3F Viewer & Sim)** | `useGLTF` joint binding fidelity, 60 FPS frame budget & draw-call count, GPU disposal, physics stability (no NaN/drift), wheel rolling lock, HUD usability & scrubber responsiveness. |
| **Agent R8** | **Cross-Assembly & Transformation Auditor** | Full assembled vehicle render & audit across all 4 modes and `t ∈ [0.0, 0.25, 0.5, 0.75, 1.0]`: runs `modeling/validate_assembly.py` + `npm test`, verifies inter-part seam tolerances, confirms T2 interlock compliance, and issues final sign-off or `P0`/`P1` fix list. |

---

## 5. Mechanical Compliance Checklist (Mandatory Gates for R1–R8)

1. **Physical Anchoring**: Zero detached/floating meshes; every component traces a continuous structural chain back to the chassis spine (`B1`).
2. **Valid Joint Kinematics**: Every `JNT_*` pivot enforces a real physical joint (`revolute`, `prismatic`, `gimbal`, or `2-point hydraulic`) with clamped limits.
3. **Hydraulic & Damper Integrity**: Pistons never detach from or punch through cylinder rear caps at any travel extreme.
4. **Datum Accuracy**: All inter-part mount bosses match `specs/datums.json` within `≤ 0.001 m` (`1 mm`).
5. **Zero Interpenetration**: Zero forbidden bounding/mesh collisions across all 4 static modes, mid-transition checkpoints (`t = 0.1, 0.25, 0.5, 0.75, 0.9`), and combined steering + bump extremes.
6. **Ground Contact Accuracy**: Front and rear tire contact patches rest at `y = 0.000 ± 0.002 m` at static ride height across all modes.
7. **Visual & Shading Quality**: Clean weighted normals (zero black shading artifacts on beveled/boolean hard surfaces), consistent PBR material scale, and clean glTF node naming.

---

## 6. Verification & Quality Gates (Phase 4)

- [ ] **Headless Blender Build**: `npm run build:models` cleanly builds all 6 `.glb` assemblies, manifests, and Cycles review renders with Blender 5.3.0.
- [ ] **Python Geometry & Collision Validator**: `modeling/validate_assembly.py` confirms `≤ 1 mm` datum alignment and zero forbidden mesh intersections.
- [ ] **Typecheck, Build & Unit Tests**: `npx tsc --noEmit`, `npm run build`, and `npm test` (Vitest kinematics/datums/clearance) all pass.
- [ ] **Review Sign-Off**: All `P0` and `P1` items across `docs/reviews/R1–R8` resolved and re-verified.
- [ ] **Live Browser Inspection**: Verified running in Vite dev server across all cameras, all 4 transformation modes, manual scrubber positions, exploded view, X-ray mode, and live driving physics.

---

## 7. Design Defaults (Confirm or Adjust Before Launching Phase 0 & 1)

1. **Silhouette**: **Dark Knight Batpod Hybrid** (oversized twin `0.78 m × 0.42 m` tires, exposed dual front swingarms, low stretched stance, angular stealth armor cowling).
2. **Transformation Modes**: **4-Mode Tactical Suite** (`Cruise` ↔ `Pursuit Low-Drag` ↔ `Combat Weapons-Deployed` ↔ `90° Hub-Pivot Crab-Strafe`).
3. **Powertrain**: **Hybrid Electric + Micro-Turbine** (visible stator cooling fins + variable-aperture rear thruster nozzle).
