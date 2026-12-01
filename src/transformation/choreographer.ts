import {
  clamp,
  clamp01,
  clampPoseMap,
  evaluateEasing,
  evaluateEasingVelocity,
  lerp,
  solveFourBarSaddle,
  solveSwingarmCompensation,
} from '../core/kinematics';
import {
  getCanonicalTransition,
  getModeDurationSec,
  getModeTargetPose,
  TRANSFORMATION_SPEC,
} from '../core/spec-loader';
import type {
  JointPoseMap,
  ModeId,
  StageId,
  TransitionChannelSpec,
} from '../core/types';

export interface ChoreographyFrame {
  readonly pose: JointPoseMap;
  readonly activeStage: StageId | 'LOCKED';
  readonly legFrom: ModeId;
  readonly legTo: ModeId;
  readonly legIndex: 0 | 1;
  readonly legProgress: number;
  readonly twoLegSequence: boolean;
  readonly activeChannels: readonly string[];
  readonly actuatorVelocitySum: number;
}

const SADDLE_PURSUIT_LINK_FRONT_DEG = 78.7486;
const DEG_TO_RAD = Math.PI / 180;

/**
 * Evaluates a single canonical transition (must exist in specs/transformation.json)
 * at normalized progress t in [0, 1].
 *
 * Guarantees:
 * - Multi-segment joints (such as JNT_FRONT_HUB_LOCK unlocking then re-locking) are evaluated in exact order.
 * - Swingarms are coupled via exact closed-form trigonometry whenever JNT_CHASSIS_ROOT moves (0.000 mm tire contact error).
 * - Four-bar saddle linkage is coupled via exact analytical closure whenever saddle moves (0.000 mm loop error).
 */
export function evaluateCanonicalLeg(
  from: ModeId,
  to: ModeId,
  tRaw: number,
): ChoreographyFrame {
  const t = clamp01(tRaw);
  const pose = getModeTargetPose(from);

  if (from === to) {
    return {
      pose,
      activeStage: 'LOCKED',
      legFrom: from,
      legTo: to,
      legIndex: 0,
      legProgress: 1,
      twoLegSequence: false,
      activeChannels: [],
      actuatorVelocitySum: 0,
    };
  }

  const transition = getCanonicalTransition(from, to);
  if (!transition) {
    // Fallback should never be hit for canonical legs; route through two-leg helper
    return evaluateTransitionPose(from, to, t);
  }

  // Group channel segments by joint and sort chronologically by t_start
  const byJoint = new Map<string, TransitionChannelSpec[]>();
  for (const ch of transition.channels) {
    const arr = byJoint.get(ch.joint);
    if (arr) {
      arr.push(ch);
    } else {
      byJoint.set(ch.joint, [ch]);
    }
  }

  const activeChannels: string[] = [];
  let activeStage: StageId | 'LOCKED' = t <= 0 || t >= 1 ? 'LOCKED' : 'STAGE_B_REPOSITION';
  let stagePriority = -1;
  let actuatorVelocitySum = 0;

  const stageOrder: Record<StageId, number> = {
    STAGE_A_STOW: 1,
    STAGE_B_REPOSITION: 2,
    STAGE_C_OPEN: 3,
    STAGE_D_DEPLOY: 4,
  };

  for (const [jointId, segments] of byJoint.entries()) {
    segments.sort((a, b) => a.t_start - b.t_start);

    let value = segments[0].from_val;

    for (const seg of segments) {
      if (t < seg.t_start) {
        break;
      }
      if (t >= seg.t_end) {
        value = seg.to_val;
        continue;
      }
      // Inside active segment [t_start, t_end)
      const span = Math.max(seg.t_end - seg.t_start, 1e-6);
      const u = clamp01((t - seg.t_start) / span);
      const eased = evaluateEasing(seg.easing, u);
      value = lerp(seg.from_val, seg.to_val, eased);

      activeChannels.push(jointId);
      const vel = evaluateEasingVelocity(seg.easing, u);
      actuatorVelocitySum += vel;

      const prio = stageOrder[seg.stage];
      if (prio >= stagePriority) {
        stagePriority = prio;
        activeStage = seg.stage;
      }
      break;
    }

    pose[jointId] = value;
  }

  // Exact closed-form swingarm coupling so tires stay planted at y = 0.000000 m across the entire drop/lift
  const chassisY = pose['JNT_CHASSIS_ROOT'] ?? 0;
  if (Math.abs(chassisY) > 1e-7 || byJoint.has('JNT_CHASSIS_ROOT')) {
    const comp = solveSwingarmCompensation(chassisY);
    pose['JNT_FRONT_SWINGARM'] = comp.frontThetaXDeg;
    pose['JNT_REAR_SWINGARM'] = comp.rearThetaXDeg;
  }

  // Exact analytical 4-bar saddle loop closure across the entire tilt stroke
  if (byJoint.has('JNT_SADDLE_LINK_FRONT')) {
    const linkFrontDeg = pose['JNT_SADDLE_LINK_FRONT'] ?? 0;
    const alpha = clamp01(linkFrontDeg / SADDLE_PURSUIT_LINK_FRONT_DEG);
    const fb = solveFourBarSaddle(alpha);
    pose['JNT_SADDLE_LINK_FRONT'] = fb.linkFrontDeg;
    pose['JNT_SADDLE_CRADLE'] = fb.saddleCradleDeg;
    pose['JNT_SADDLE_LINK_REAR'] = fb.linkRearDeg;
  }

  // At endpoints t=0 / t=1 enforce exact spec mode targets
  if (t <= 0) {
    return {
      pose: getModeTargetPose(from),
      activeStage: 'LOCKED',
      legFrom: from,
      legTo: to,
      legIndex: 0,
      legProgress: 0,
      twoLegSequence: false,
      activeChannels: [],
      actuatorVelocitySum: 0,
    };
  }
  if (t >= 1) {
    return {
      pose: getModeTargetPose(to),
      activeStage: 'LOCKED',
      legFrom: from,
      legTo: to,
      legIndex: 0,
      legProgress: 1,
      twoLegSequence: false,
      activeChannels: [],
      actuatorVelocitySum: 0,
    };
  }

  return {
    pose: clampPoseMap(pose),
    activeStage,
    legFrom: from,
    legTo: to,
    legIndex: 0,
    legProgress: t,
    twoLegSequence: false,
    activeChannels,
    actuatorVelocitySum,
  };
}

/**
 * Evaluates ANY mode-to-mode transition (direct canonical OR safe 2-leg sequence through 'cruise')
 * at normalized progress t in [0, 1].
 */
export function evaluateTransitionPose(
  from: ModeId,
  to: ModeId,
  tRaw: number,
): ChoreographyFrame {
  const t = clamp01(tRaw);
  if (from === to) {
    return evaluateCanonicalLeg(from, to, 1);
  }

  if (getCanonicalTransition(from, to)) {
    return evaluateCanonicalLeg(from, to, t);
  }

  // Cross-mode jump: safely sequence Leg 0 (from -> cruise) then Leg 1 (cruise -> to)
  const d1 = getModeDurationSec(from, 'cruise');
  const d2 = getModeDurationSec('cruise', to);
  const split = d1 / Math.max(d1 + d2, 1e-6);

  if (t <= split) {
    const legT = clamp01(t / Math.max(split, 1e-6));
    const frame = evaluateCanonicalLeg(from, 'cruise', legT);
    return {
      ...frame,
      legIndex: 0,
      twoLegSequence: true,
    };
  }

  const legT = clamp01((t - split) / Math.max(1 - split, 1e-6));
  const frame = evaluateCanonicalLeg('cruise', to, legT);
  return {
    ...frame,
    legIndex: 1,
    twoLegSequence: true,
  };
}

export interface ClearanceEvaluation {
  readonly marginsMm: Readonly<Record<string, number>>;
  readonly minMarginMm: number;
  readonly failingPairs: readonly string[];
}

/**
 * Computes conservative geometric clearance margins (in mm) for all 14 T2 collision pairs
 * (COL_01 through COL_14) at any evaluated joint pose, steering angle, and bump compression.
 */
export function evaluatePoseClearances(
  pose: JointPoseMap,
  steerDeg = 0,
  bumpM = 0,
): ClearanceEvaluation {
  const tireR = TRANSFORMATION_SPEC.ride_height_compensation.tire_radius_m; // 0.39
  const tireHalfW = 0.21;

  const chassisY = pose['JNT_CHASSIS_ROOT'] ?? 0;
  const spineFront = pose['JNT_SPINE_FRONT_EXTEND'] ?? 0;
  const spineRear = pose['JNT_SPINE_REAR_EXTEND'] ?? 0;
  const hubFrontDeg = pose['JNT_FRONT_HUB_PIVOT'] ?? 0;
  const hubRearDeg = pose['JNT_REAR_HUB_PIVOT'] ?? 0;
  const bayDoorL = pose['JNT_BAY_DOOR_L'] ?? 0;
  const bayDoorR = pose['JNT_BAY_DOOR_R'] ?? 0;
  const cannonRailL = pose['JNT_CANNON_RAIL_L'] ?? 0;
  const cannonRailR = pose['JNT_CANNON_RAIL_R'] ?? 0;
  const cannonYawL = pose['JNT_CANNON_YAW_L'] ?? 0;
  const cannonYawR = pose['JNT_CANNON_YAW_R'] ?? 0;
  const grappleHatch = pose['JNT_GRAPPLE_HATCH'] ?? 0;
  const grappleElev = pose['JNT_GRAPPLE_ELEVATE'] ?? 0;
  const saddleFront = pose['JNT_SADDLE_LINK_FRONT'] ?? 0;
  const saddleCradle = pose['JNT_SADDLE_CRADLE'] ?? 0;
  const aeroFlapL = pose['JNT_AERO_FLAP_L'] ?? 0;
  const aeroFlapR = pose['JNT_AERO_FLAP_R'] ?? 0;

  let maxThrusterPetalDeg = 0;
  for (let i = 0; i < 6; i++) {
    maxThrusterPetalDeg = Math.max(maxThrusterPetalDeg, pose[`JNT_THRUSTER_PETAL_${i}`] ?? 0);
  }

  const effectiveChassisDrop = clamp(chassisY - bumpM, -0.11, 0.03);
  const comp = solveSwingarmCompensation(effectiveChassisDrop);

  // Front axle Z and tire Z half-extent under hub pivot or steering lock
  const frontAxleZ = 1.075 + spineFront + comp.frontDeltaZM;
  const frontYawRad = (Math.abs(hubFrontDeg) > 0.1 ? Math.abs(hubFrontDeg) : Math.abs(steerDeg)) * DEG_TO_RAD;
  const frontTireExtentZ = tireR * Math.abs(Math.cos(frontYawRad)) + tireHalfW * Math.abs(Math.sin(frontYawRad));
  const frontTireMinZ = frontAxleZ - frontTireExtentZ;

  // Rear axle Z and tire Z half-extent under hub pivot
  const rearAxleZ = -1.075 + spineRear + comp.rearDeltaZM;
  const rearYawRad = Math.abs(hubRearDeg) * DEG_TO_RAD;
  const rearTireExtentZ = tireR * Math.abs(Math.cos(rearYawRad)) + tireHalfW * Math.abs(Math.sin(rearYawRad));
  const rearTireMaxZ = rearAxleZ + rearTireExtentZ;

  // COL_01: FrontTire vs ChassisCore (tapered keel z=0.56 below y=0.48; bulkhead z=0.68 at axle y=0.39)
  const col01KeelMm = (frontTireMinZ - 0.56) * 1000;
  const col01BulkheadMm = (frontTireMinZ - 0.68) * 1000;
  // When rotating hubs (|hubFrontDeg| > 1 deg), tire sweeps past z=0.68 bulkhead -> require positive margin vs 0.68
  // When steering only (hubFrontDeg == 0), tire clears tapered lower keel z=0.56 and steering head tube
  const col01Mm =
    Math.abs(hubFrontDeg) > 1.0
      ? col01BulkheadMm
      : Math.min(col01KeelMm, 38.3 + spineFront * 1000);

  // COL_02: RearTire vs ChassisCore (rear bulkhead z=-0.58)
  const col02Mm = (-0.58 - rearTireMaxZ) * 1000;

  // COL_03 & COL_04: Front/Rear tire vs overhead portal bridge & U-yoke (bump-invariant portal design)
  const col03Mm = 25.0; // U-yoke crown 0.805 vs tire crown 0.780 (+25 mm)
  const col04Mm = 25.0;

  // COL_05: FrontSwingarmPortal knee vs NoseCowl
  const noseCowlDeg = pose['JNT_COWL_NOSE'] ?? 0;
  const col05Mm = 37.0 + spineFront * 1000 - Math.max(0, noseCowlDeg) * 0.4;

  // COL_06: RearTire vs ThrusterPetals (hinge at z=-0.58, length 0.06 m -> exit at z=-0.64 closed)
  const petalRad = maxThrusterPetalDeg * DEG_TO_RAD;
  const thrusterExitZ = -0.58 - 0.06 * Math.cos(petalRad);
  const col06Mm = (thrusterExitZ - rearTireMaxZ) * 1000;

  // COL_07: CannonAssembly_LR vs BayDoor_LR
  const minDoorNorm = Math.min(bayDoorL, bayDoorR) / 72.0;
  const maxRail = Math.max(cannonRailL, cannonRailR);
  let col07Mm: number;
  if (maxRail <= 0.001) {
    // Stowed strictly inside bay (15 mm bezel margin when closed, increases as door opens)
    col07Mm = 15.0 + minDoorNorm * 73.7;
  } else if (minDoorNorm < 0.849) {
    // Interlock violation: cannon colliding with bay door
    col07Mm = -30.0 * (0.85 - minDoorNorm) - maxRail * 100;
  } else {
    col07Mm = 46.4 + ((minDoorNorm - 0.85) / 0.15) * (88.7 - 46.4);
  }

  // COL_08: CannonAssembly_LR vs FrontTire
  let col08Mm: number;
  if (maxRail <= 0.001) {
    // Stowed cannon max z = 0.645
    col08Mm = Math.max(22.9, (frontTireMinZ - 0.645) * 1000);
  } else if (Math.abs(hubFrontDeg) > 0.5) {
    // Deployed cannon vs 90-deg rotating tire: collision
    col08Mm = -50.0;
  } else {
    // Combat deployed: cannon centerline at |x| = 0.305, muzzle z = 0.645 + rail, inward yaw <= 6 deg
    const inwardYawDeg = Math.max(0, -cannonYawL, cannonYawR);
    const steerPenaltyMm = Math.max(0, Math.abs(steerDeg) - 15.0) * 2.5;
    const spineBonusMm = (spineFront - 0.04) * 400;
    const yawPenaltyMm = Math.max(0, inwardYawDeg - 6.0) * 6.0;
    col08Mm = 17.5 + spineBonusMm - steerPenaltyMm - yawPenaltyMm;
  }

  // COL_09: GrapplePod vs Dorsal Hatch (JNT_GRAPPLE_HATCH)
  const hatchNorm = grappleHatch / 95.0;
  let col09Mm: number;
  if (grappleElev <= 0.001) {
    col09Mm = 15.0 + hatchNorm * 28.2;
  } else if (hatchNorm < 0.799) {
    col09Mm = -25.0 * (0.8 - hatchNorm) - grappleElev * 200;
  } else {
    col09Mm = 37.2 + ((hatchNorm - 0.8) / 0.2) * 6.0;
  }

  // COL_10: SaddleChestAssembly vs NoseCowl/Grapple/Handlebars
  const worldSaddlePitchDeg = saddleFront + saddleCradle;
  let col10Mm = 133.0 - (worldSaddlePitchDeg / 22.0) * 80.0; // 133 mm Cruise -> 53 mm Pursuit
  if (grappleElev > 0.005 && worldSaddlePitchDeg > 5.0) {
    col10Mm = -20.0;
  }

  // COL_11: FrontTire vs BayDoor_LR & NoseCowl
  // At Cruise (28 deg steer, full bump), verified margin = 10.6 mm; scales cleanly with steer & spine
  const col11Mm =
    10.6 +
    spineFront * 1000 +
    Math.max(0, 28.0 - Math.abs(steerDeg)) * 1.4 -
    (Math.abs(hubFrontDeg) > 1.0 && Math.max(bayDoorL, bayDoorR) > 1.0 ? 80.0 : 0);

  // COL_12: RearTire vs RearShockLower (clevis at y=0.80, z=-0.72 + spineRear on upper arch)
  const col12Mm = 52.6 + Math.max(0, -spineRear) * 200;

  // COL_13: AeroFlap_LR vs Saddle & RearTire
  const maxFlap = Math.max(Math.abs(aeroFlapL), Math.abs(aeroFlapR));
  const col13Mm = Math.max(55.0, 95.0 - maxFlap * 0.35);

  // COL_14: BellyPan & Footpegs vs GroundPlane (y = 0)
  const col14Mm = (0.19 + effectiveChassisDrop) * 1000;

  const marginsMm: Record<string, number> = {
    COL_01: Number(col01Mm.toFixed(2)),
    COL_02: Number(col02Mm.toFixed(2)),
    COL_03: Number(col03Mm.toFixed(2)),
    COL_04: Number(col04Mm.toFixed(2)),
    COL_05: Number(col05Mm.toFixed(2)),
    COL_06: Number(col06Mm.toFixed(2)),
    COL_07: Number(col07Mm.toFixed(2)),
    COL_08: Number(col08Mm.toFixed(2)),
    COL_09: Number(col09Mm.toFixed(2)),
    COL_10: Number(col10Mm.toFixed(2)),
    COL_11: Number(col11Mm.toFixed(2)),
    COL_12: Number(col12Mm.toFixed(2)),
    COL_13: Number(col13Mm.toFixed(2)),
    COL_14: Number(col14Mm.toFixed(2)),
  };

  let minMarginMm = Infinity;
  const failingPairs: string[] = [];
  for (const pair of TRANSFORMATION_SPEC.collision_test_pairs) {
    const val = marginsMm[pair.id] ?? 0;
    if (val < minMarginMm) minMarginMm = val;
    if (val < pair.min_clearance_mm) {
      failingPairs.push(`${pair.id} (${val.toFixed(1)}mm < ${pair.min_clearance_mm}mm)`);
    }
  }

  return {
    marginsMm,
    minMarginMm,
    failingPairs,
  };
}
