# Batman Bike — 3D Viewer & Mechanical Simulator

Interactive, browser-based 3D viewer and mechanical simulator for a tech-realistic Batman tactical motorcycle (“Batpod”), built with Blender, React Three Fiber and Three.js.

The project combines procedural hard-surface modeling, named mechanical joints, transformation choreography, real-time suspension physics and a tactical telemetry interface.

> **Unofficial fan project:** Batman, Batpod and related names are trademarks of their respective owners. This project is not affiliated with or endorsed by DC or Warner Bros.

## Features

- Four operational modes:
  - Cruise
  - Pursuit / high-speed aero
  - Combat / weapons deployed
  - Crab-strafe / hub-pivot
- Manual 0–100% transformation timeline
- Mechanical joint and actuator visualization
- Orbit, chase, wheel and cockpit cameras
- Throttle, braking, steering, bumps and zero-radius spin-turn simulation
- Suspension dive/squat and ground-locked wheel rolling
- Exploded-view, X-ray and part-inspection modes
- Tactical HUD with live telemetry
- Procedural Web Audio and emissive state feedback
- Blender-generated GLB assemblies and geometry manifests

## Tech Stack

- **3D runtime:** React 19, Three.js, React Three Fiber
- **Three.js helpers:** Drei, postprocessing
- **State:** Zustand
- **Build:** Vite and TypeScript
- **Modeling:** Blender 5.3 headless (`bpy`)
- **Assets:** GLB, JSON manifests and datum contracts
- **Tests:** Vitest
- **Geometry QA:** Python/Blender assembly validator

## Project Structure

```text
src/                    React Three Fiber viewer, physics and HUD
modeling/               Headless Blender modeling pipeline
specs/                  Canonical datum and transformation contracts
docs/                   Engineering documents and review reports
public/models/          Generated GLB assemblies and manifests
public/thumbs/          Preview thumbnails
docs/renders/           Blender review renders
```

## Requirements

- Node.js 20 or newer
- npm
- Blender 5.3
- Python 3, provided by the Blender runtime
- Git

Verify the tools are available:

```bash
node --version
npm --version
blender --version
```

## Installation

```bash
npm install
```

## Run the Viewer

```bash
npm run dev
```

Open the local URL printed by Vite, typically `http://localhost:5173`.

## Controls

| Action | Input |
|---|---|
| Throttle | `W` / `Arrow Up` |
| Brake | `S` / `Arrow Down` |
| Steer | `A` / `D` or arrow keys |
| Spin turn left/right | `Q` / `E` |
| Cruise mode | `1` |
| Pursuit mode | `2` |
| Combat mode | `3` |
| Crab-strafe mode | `4` |
| Toggle X-ray | `X` |
| Change theme | `B` |
| Reset camera | `R` |
| Cycle camera | `C` |
| Fire cannons or engage air brake | `Space` |

## Build the 3D Models

Requires Blender 5.3 on `PATH`:

```bash
npm run build:models
```

This builds all six assemblies and writes assets to `public/models/` plus review renders to `docs/renders/`.

## Validate the Assembly

```bash
npm run validate:models
```

The validator checks shared datums, mechanical limits and assembly geometry. It uses the canonical contracts in:

- `specs/datums.json`
- `specs/transformation.json`

## Test and Build

```bash
npm test
npm run build
```

For a continuous test watch:

```bash
npm run test:watch
```

To preview the production build:

```bash
npm run preview
```

## Engineering Documentation

- [`PLAN.md`](PLAN.md) — project architecture and delivery plan
- [`docs/transformation-kinematics.md`](docs/transformation-kinematics.md) — joints and mode kinematics
- [`docs/transformation-sequencing.md`](docs/transformation-sequencing.md) — phase sequencing and interlocks
- [`docs/transformation-actuation.md`](docs/transformation-actuation.md) — actuators, easing and sensory choreography
- [`docs/reviews/`](docs/reviews/) — subsystem and integration audit reports

## Coordinate System

Runtime assets use canonical glTF/Three.js coordinates:

- `+Y`: up
- `+Z`: forward
- `+X`: rider's left
- Ground plane: `y = 0`
- Wheelbase: `2.15 m`
- Wheel diameter: `0.78 m`

Blender conversion is handled by `modeling/common/coords.py` with glTF Y-up export.

## Visual Gallery

### Full Assembly — Transformation Modes

<table>
  <tr>
    <th>Cruise</th>
    <th>Pursuit</th>
  </tr>
  <tr>
    <td><img src="./docs/renders/full_assembly_cruise.png" alt="Cruise mode" width="640"></td>
    <td><img src="./docs/renders/full_assembly_pursuit.png" alt="Pursuit mode" width="640"></td>
  </tr>
  <tr>
    <th>Combat</th>
    <th>Crab-Strafe</th>
  </tr>
  <tr>
    <td><img src="./docs/renders/full_assembly_combat.png" alt="Combat mode" width="640"></td>
    <td><img src="./docs/renders/full_assembly_crab_strafe.png" alt="Crab-strafe mode" width="640"></td>
  </tr>
</table>

### Subsystems

<table>
  <tr>
    <th>Chassis</th>
    <th>Front Assembly</th>
  </tr>
  <tr>
    <td><img src="./docs/renders/chassis.png" alt="Chassis" width="640"></td>
    <td><img src="./docs/renders/front_assembly.png" alt="Front assembly" width="640"></td>
  </tr>
  <tr>
    <th>Rear Powertrain</th>
    <th>Ergonomics</th>
  </tr>
  <tr>
    <td><img src="./docs/renders/rear_powertrain.png" alt="Rear powertrain" width="640"></td>
    <td><img src="./docs/renders/ergonomics.png" alt="Ergonomics" width="640"></td>
  </tr>
  <tr>
    <th>Armor &amp; Aero</th>
    <th>Weapons</th>
  </tr>
  <tr>
    <td><img src="./docs/renders/armor_aero.png" alt="Armor and aero" width="640"></td>
    <td><img src="./docs/renders/weapons.png" alt="Weapons" width="640"></td>
  </tr>
</table>

## License

MIT License. See [`LICENSE`](LICENSE).

Design and trademark notice: this repository is an independent technical fan project. It does not grant rights to Batman, Batpod, DC or Warner Bros. intellectual property.
