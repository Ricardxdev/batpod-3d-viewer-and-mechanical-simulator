import { clamp, clamp01, clampPoseMap } from '../core/kinematics';
import {
  getCanonicalTransition,
  getModeDurationSec,
  getModeTargetPose,
  getTransitionKey,
  TRANSFORMATION_SPEC,
} from '../core/spec-loader';
import type {
  InterlockSeverity,
  InterlockStatus,
  JointPoseMap,
  LockPinStatus,
  ModeId,
  TransformationState,
} from '../core/types';
import { evaluateTransitionPose } from './choreographer';

const BAY_DOOR_FULL_DEG = 72.0;
const GRAPPLE_HATCH_FULL_DEG = 95.0;
const CANNON_RAIL_95PCT_M = 0.209;
const GRAPPLE_ELEV_80PCT_M = 0.068;

export interface InterlockEnforcementResult {
  readonly pose: JointPoseMap;
  readonly status: InterlockStatus;
}

export interface InterlockRuntimeContext {
  readonly activeMode?: ModeId;
  readonly targetMode?: ModeId;
  readonly vehicleSpeedMs?: number;
  readonly isTransitioning?: boolean;
  /** True when JNT_CHASSIS_ROOT includes pure dynamic brake dive / road heave (exempt from ILK_PURSUIT_SADDLE). */
  readonly allowDynamicSuspensionHeave?: boolean;
}

/**
 * Hard Runtime PLC Interlock Guard enforcing all 7 T2 mechanical interlocks
 * (ILK_WEAPONS_BAY, ILK_CANNON_GIMBAL, ILK_HUB_PIVOT_CLEARANCE, ILK_PURSUIT_SADDLE,
 * ILK_THRUSTER_CLEARANCE, ILK_GRAPPLE_COWL, ILK_OPERATIONAL_ENVELOPE_GUARD)
 * on every simulation tick and manual scrubber frame.
 */
export function enforceInterlocks(
  qPrev: JointPoseMap,
  qCmd: JointPoseMap,
  ctx: InterlockRuntimeContext = {},
): InterlockEnforcementResult {
  const out: JointPoseMap = clampPoseMap({ ...qCmd });
  const activeGuards: string[] = [];
  const clampedJoints: string[] = [];
  let severity: InterlockSeverity = 'CLEAR';
  let code = 'CLEAR';
  let message = 'INTERLOCK CLEAR — ALL PINS SEATED';

  const markHold = (guardId: string, holdCode: string, holdMsg: string, joints: string[]): void => {
    if (!activeGuards.includes(guardId)) activeGuards.push(guardId);
    for (const j of joints) {
      if (!clampedJoints.includes(j)) clampedJoints.push(j);
    }
    if (severity === 'CLEAR') {
      severity = 'HOLD';
      code = holdCode;
      message = holdMsg;
    }
  };

  // Helper getters
  const prevRailL = qPrev['JNT_CANNON_RAIL_L'] ?? 0;
  const prevRailR = qPrev['JNT_CANNON_RAIL_R'] ?? 0;
  const prevGimbalActive =
    Math.abs(qPrev['JNT_CANNON_YAW_L'] ?? 0) > 0.25 ||
    Math.abs(qPrev['JNT_CANNON_YAW_R'] ?? 0) > 0.25 ||
    Math.abs(qPrev['JNT_CANNON_PITCH_L'] ?? 0) > 0.25 ||
    Math.abs(qPrev['JNT_CANNON_PITCH_R'] ?? 0) > 0.25;

  const prevDoorLNorm = (qPrev['JNT_BAY_DOOR_L'] ?? 0) / BAY_DOOR_FULL_DEG;
  const prevDoorRNorm = (qPrev['JNT_BAY_DOOR_R'] ?? 0) / BAY_DOOR_FULL_DEG;
  // ---------------------------------------------------------------------------
  // 1. ILK_WEAPONS_BAY: Bay doors >= 85% open before cannon rails move; cannons 0% before doors close < 85%
  // ---------------------------------------------------------------------------
  const minDoorDeg = 0.85 * BAY_DOOR_FULL_DEG;
  const cmdDoorLNorm = (out['JNT_BAY_DOOR_L'] ?? 0) / BAY_DOOR_FULL_DEG;
  const cmdDoorRNorm = (out['JNT_BAY_DOOR_R'] ?? 0) / BAY_DOOR_FULL_DEG;
  const minDoorNormEffective = Math.min(cmdDoorLNorm, cmdDoorRNorm);

  // Reverse stow guard FIRST: if cannons were already extended in qPrev, doors cannot close < 85% until rails <= 1 mm
  if (
    (prevRailL > 0.001 || prevRailR > 0.001 || prevGimbalActive) &&
    ((out['JNT_BAY_DOOR_L'] ?? 0) < minDoorDeg - 1e-3 ||
      (out['JNT_BAY_DOOR_R'] ?? 0) < minDoorDeg - 1e-3) &&
    ((out['JNT_CANNON_RAIL_L'] ?? 0) > 0.001 ||
      (out['JNT_CANNON_RAIL_R'] ?? 0) > 0.001 ||
      prevGimbalActive)
  ) {
    out['JNT_BAY_DOOR_L'] = Math.max(out['JNT_BAY_DOOR_L'] ?? 0, minDoorDeg);
    out['JNT_BAY_DOOR_R'] = Math.max(out['JNT_BAY_DOOR_R'] ?? 0, minDoorDeg);
    markHold(
      'ILK_WEAPONS_BAY',
      'HOLD_CANNONS_STOW',
      'HOLD: CANNONS 100% STOWED BEFORE DOORS',
      ['JNT_BAY_DOOR_L', 'JNT_BAY_DOOR_R'],
    );
  } else if ((out['JNT_CANNON_RAIL_L'] ?? 0) > 0.001 || (out['JNT_CANNON_RAIL_R'] ?? 0) > 0.001) {
    if (minDoorNormEffective < 0.85 - 1e-4) {
      out['JNT_CANNON_RAIL_L'] = 0;
      out['JNT_CANNON_RAIL_R'] = 0;
      markHold(
        'ILK_WEAPONS_BAY',
        'HOLD_BAY_DOORS',
        'HOLD: BAY DOORS >= 85% BEFORE RAILS',
        ['JNT_CANNON_RAIL_L', 'JNT_CANNON_RAIL_R'],
      );
    }
  }

  // ---------------------------------------------------------------------------
  // 2. ILK_CANNON_GIMBAL: Gimbals locked (0,0) unless rails >= 95% (0.209 m)
  // ---------------------------------------------------------------------------
  const railsReady =
    (out['JNT_CANNON_RAIL_L'] ?? 0) >= CANNON_RAIL_95PCT_M - 1e-4 &&
    (out['JNT_CANNON_RAIL_R'] ?? 0) >= CANNON_RAIL_95PCT_M - 1e-4;
  if (
    prevGimbalActive &&
    ((out['JNT_CANNON_RAIL_L'] ?? 0) < CANNON_RAIL_95PCT_M - 1e-4 ||
      (out['JNT_CANNON_RAIL_R'] ?? 0) < CANNON_RAIL_95PCT_M - 1e-4)
  ) {
    out['JNT_CANNON_RAIL_L'] = Math.max(out['JNT_CANNON_RAIL_L'] ?? 0, CANNON_RAIL_95PCT_M);
    out['JNT_CANNON_RAIL_R'] = Math.max(out['JNT_CANNON_RAIL_R'] ?? 0, CANNON_RAIL_95PCT_M);
    out['JNT_CANNON_YAW_L'] = 0;
    out['JNT_CANNON_YAW_R'] = 0;
    out['JNT_CANNON_PITCH_L'] = 0;
    out['JNT_CANNON_PITCH_R'] = 0;
    markHold(
      'ILK_CANNON_GIMBAL',
      'HOLD_GIMBAL_CENTER',
      'HOLD: CENTER GIMBALS BEFORE RAIL RETRACT',
      ['JNT_CANNON_RAIL_L', 'JNT_CANNON_RAIL_R'],
    );
  } else if (!railsReady) {
    const gimbalTrying =
      Math.abs(out['JNT_CANNON_YAW_L'] ?? 0) > 0.05 ||
      Math.abs(out['JNT_CANNON_YAW_R'] ?? 0) > 0.05 ||
      Math.abs(out['JNT_CANNON_PITCH_L'] ?? 0) > 0.05 ||
      Math.abs(out['JNT_CANNON_PITCH_R'] ?? 0) > 0.05 ||
      Math.abs(out['JNT_CANNON_RECOIL_L'] ?? 0) > 0.001 ||
      Math.abs(out['JNT_CANNON_RECOIL_R'] ?? 0) > 0.001;
    out['JNT_CANNON_YAW_L'] = 0;
    out['JNT_CANNON_YAW_R'] = 0;
    out['JNT_CANNON_PITCH_L'] = 0;
    out['JNT_CANNON_PITCH_R'] = 0;
    out['JNT_CANNON_RECOIL_L'] = 0;
    out['JNT_CANNON_RECOIL_R'] = 0;
    if (gimbalTrying) {
      markHold(
        'ILK_CANNON_GIMBAL',
        'HOLD_CANNON_GIMBAL',
        'HOLD: CANNON RAILS >= 95% BEFORE GIMBAL UNLOCK',
        ['JNT_CANNON_YAW_L', 'JNT_CANNON_YAW_R', 'JNT_CANNON_PITCH_L', 'JNT_CANNON_PITCH_R'],
      );
    }
  }

  // ---------------------------------------------------------------------------
  // 3. ILK_GRAPPLE_COWL: Upper spine hatch >= 80% before grapple elevates; optics shrouds after >= 80% elevation
  // ---------------------------------------------------------------------------
  const minHatchDeg = 0.8 * GRAPPLE_HATCH_FULL_DEG;
  const cmdHatchNorm = (out['JNT_GRAPPLE_HATCH'] ?? 0) / GRAPPLE_HATCH_FULL_DEG;
  if (
    (qPrev['JNT_GRAPPLE_ELEVATE'] ?? 0) > 0.001 &&
    (out['JNT_GRAPPLE_ELEVATE'] ?? 0) > 0.001 &&
    (out['JNT_GRAPPLE_HATCH'] ?? 0) < minHatchDeg - 1e-3
  ) {
    out['JNT_GRAPPLE_HATCH'] = minHatchDeg;
    markHold(
      'ILK_GRAPPLE_COWL',
      'HOLD_GRAPPLE_STOW',
      'HOLD: GRAPPLE STOWED BEFORE HATCH CLOSES',
      ['JNT_GRAPPLE_HATCH'],
    );
  } else if ((out['JNT_GRAPPLE_ELEVATE'] ?? 0) > 0.001 && cmdHatchNorm < 0.8 - 1e-4) {
    out['JNT_GRAPPLE_ELEVATE'] = 0;
    out['JNT_OPTICS_SHROUD_L'] = 0;
    out['JNT_OPTICS_SHROUD_R'] = 0;
    out['JNT_OPTICS_TURRET_YAW'] = 0;
    markHold(
      'ILK_GRAPPLE_COWL',
      'HOLD_GRAPPLE_HATCH',
      'HOLD: GRAPPLE HATCH >= 80% BEFORE LIFT',
      ['JNT_GRAPPLE_ELEVATE'],
    );
  }
  if ((out['JNT_GRAPPLE_ELEVATE'] ?? 0) < GRAPPLE_ELEV_80PCT_M - 1e-4) {
    if ((out['JNT_OPTICS_SHROUD_L'] ?? 0) > 0.5 || (out['JNT_OPTICS_SHROUD_R'] ?? 0) > 0.5) {
      out['JNT_OPTICS_SHROUD_L'] = 0;
      out['JNT_OPTICS_SHROUD_R'] = 0;
      out['JNT_OPTICS_TURRET_YAW'] = 0;
      markHold(
        'ILK_GRAPPLE_COWL',
        'HOLD_OPTICS_SHROUD',
        'HOLD: GRAPPLE ELEV >= 80% BEFORE OPTICS SHROUDS',
        ['JNT_OPTICS_SHROUD_L', 'JNT_OPTICS_SHROUD_R'],
      );
    }
  }

  // ---------------------------------------------------------------------------
  // 4. ILK_THRUSTER_CLEARANCE: Rear hub locked at 0 deg & rear spine <= -0.085 m before thruster petals open
  // ---------------------------------------------------------------------------
  let maxPetalCmd = 0;
  let maxPetalPrev = 0;
  for (let i = 0; i < 6; i++) {
    maxPetalCmd = Math.max(maxPetalCmd, out[`JNT_THRUSTER_PETAL_${i}`] ?? 0);
    maxPetalPrev = Math.max(maxPetalPrev, qPrev[`JNT_THRUSTER_PETAL_${i}`] ?? 0);
  }
  const thrusterClear =
    Math.abs(out['JNT_REAR_HUB_PIVOT'] ?? 0) <= 0.5 &&
    (out['JNT_SPINE_REAR_EXTEND'] ?? 0) <= -0.085 + 1e-4;
  if (maxPetalPrev > 0.5 && maxPetalCmd > 0.5 && (out['JNT_SPINE_REAR_EXTEND'] ?? 0) > -0.085) {
    out['JNT_SPINE_REAR_EXTEND'] = -0.085;
    markHold(
      'ILK_THRUSTER_CLEARANCE',
      'HOLD_THRUSTER_CLOSE',
      'HOLD: CLOSE THRUSTER PETALS BEFORE SPINE RETRACT',
      ['JNT_SPINE_REAR_EXTEND'],
    );
  } else if (maxPetalCmd > 0.25 && !thrusterClear) {
    for (let i = 0; i < 6; i++) {
      out[`JNT_THRUSTER_PETAL_${i}`] = 0;
    }
    markHold(
      'ILK_THRUSTER_CLEARANCE',
      'HOLD_THRUSTER_CLEARANCE',
      'HOLD: REAR SPINE <= -85mm & HUB 0 DEG FOR THRUSTER',
      ['JNT_THRUSTER_PETAL_0'],
    );
  }

  // ---------------------------------------------------------------------------
  // 5. ILK_PURSUIT_SADDLE: Saddle tilt & static Pursuit ride drop require weapons stowed + spine >= +-0.06 m
  //    (Dynamic braking dive / road bump heave is exempt when allowDynamicSuspensionHeave is true.)
  // ---------------------------------------------------------------------------
  const weaponsStowed =
    (out['JNT_CANNON_RAIL_L'] ?? 0) <= 0.001 &&
    (out['JNT_CANNON_RAIL_R'] ?? 0) <= 0.001 &&
    (out['JNT_GRAPPLE_ELEVATE'] ?? 0) <= 0.001 &&
    (out['JNT_BAY_DOOR_L'] ?? 0) <= 1.0 &&
    (out['JNT_BAY_DOOR_R'] ?? 0) <= 1.0 &&
    (out['JNT_GRAPPLE_HATCH'] ?? 0) <= 1.0;

  const spinePursuitReady =
    (out['JNT_SPINE_FRONT_EXTEND'] ?? 0) >= 0.06 - 1e-4 &&
    (out['JNT_SPINE_REAR_EXTEND'] ?? 0) <= -0.06 + 1e-4;

  const tryingPursuitSaddle =
    (out['JNT_SADDLE_LINK_FRONT'] ?? 0) > 0.5 ||
    (!ctx.allowDynamicSuspensionHeave && (out['JNT_CHASSIS_ROOT'] ?? 0) < -0.001);

  if (tryingPursuitSaddle && (!weaponsStowed || !spinePursuitReady)) {
    out['JNT_SADDLE_LINK_FRONT'] = 0;
    out['JNT_SADDLE_CRADLE'] = 0;
    out['JNT_SADDLE_LINK_REAR'] = 0;
    if (!ctx.allowDynamicSuspensionHeave) {
      out['JNT_CHASSIS_ROOT'] = Math.max(0, out['JNT_CHASSIS_ROOT'] ?? 0);
    }
    markHold(
      'ILK_PURSUIT_SADDLE',
      'HOLD_PURSUIT_SADDLE',
      'HOLD: SPINE >= +-60mm & WEAPONS STOWED BEFORE TUCK',
      ['JNT_SADDLE_LINK_FRONT', 'JNT_CHASSIS_ROOT'],
    );
  }

  // ---------------------------------------------------------------------------
  // 6. ILK_HUB_PIVOT_CLEARANCE: Spine +-0.10 m, steer centered (<=1 deg), payloads stowed before 90-deg hub pivot
  // ---------------------------------------------------------------------------
  let maxPetalNow = 0;
  for (let i = 0; i < 6; i++) {
    maxPetalNow = Math.max(maxPetalNow, out[`JNT_THRUSTER_PETAL_${i}`] ?? 0);
  }
  const prevHubRotated =
    Math.abs(qPrev['JNT_FRONT_HUB_PIVOT'] ?? 0) > 0.5 ||
    Math.abs(qPrev['JNT_REAR_HUB_PIVOT'] ?? 0) > 0.5;
  const hubClearanceReady =
    (out['JNT_SPINE_FRONT_EXTEND'] ?? 0) >= 0.099 - 1e-4 &&
    (out['JNT_SPINE_REAR_EXTEND'] ?? 0) <= -0.099 + 1e-4 &&
    Math.abs(out['JNT_FRONT_STEER'] ?? 0) <= 1.0 + 1e-4 &&
    weaponsStowed &&
    maxPetalNow <= 0.5;

  const hubTrying =
    Math.abs(out['JNT_FRONT_HUB_PIVOT'] ?? 0) > 0.5 ||
    Math.abs(out['JNT_REAR_HUB_PIVOT'] ?? 0) > 0.5;

  // Reverse hub guard first when hubs were already rotated in qPrev
  if (
    prevHubRotated &&
    hubTrying &&
    ((out['JNT_SPINE_FRONT_EXTEND'] ?? 0) < 0.099 ||
      (out['JNT_SPINE_REAR_EXTEND'] ?? 0) > -0.099 ||
      Math.abs(out['JNT_FRONT_STEER'] ?? 0) > 0.5)
  ) {
    out['JNT_SPINE_FRONT_EXTEND'] = Math.max(out['JNT_SPINE_FRONT_EXTEND'] ?? 0, 0.1);
    out['JNT_SPINE_REAR_EXTEND'] = Math.min(out['JNT_SPINE_REAR_EXTEND'] ?? 0, -0.1);
    out['JNT_FRONT_STEER'] = 0;
    markHold(
      'ILK_HUB_PIVOT_CLEARANCE',
      'HOLD_HUB_CENTER',
      'HOLD: HUBS 0 DEG LOCKED BEFORE SPINE RETRACT',
      ['JNT_SPINE_FRONT_EXTEND', 'JNT_SPINE_REAR_EXTEND', 'JNT_FRONT_STEER'],
    );
  } else if (hubTrying && !hubClearanceReady) {
    out['JNT_FRONT_HUB_PIVOT'] = 0;
    out['JNT_REAR_HUB_PIVOT'] = 0;
    markHold(
      'ILK_HUB_PIVOT_CLEARANCE',
      'HOLD_SPINE_CRAB',
      'HOLD: SPINE +-100mm & STEER 0 DEG BEFORE HUB PIVOT',
      ['JNT_FRONT_HUB_PIVOT', 'JNT_REAR_HUB_PIVOT'],
    );
  }

  // Reverse hub guard: keep spine extended & steer zeroed while hubs are rotated
  const hubRotatedNow =
    Math.abs(out['JNT_FRONT_HUB_PIVOT'] ?? 0) > 0.5 ||
    Math.abs(out['JNT_REAR_HUB_PIVOT'] ?? 0) > 0.5;
  if (hubRotatedNow) {
    if (
      (out['JNT_SPINE_FRONT_EXTEND'] ?? 0) < 0.099 ||
      (out['JNT_SPINE_REAR_EXTEND'] ?? 0) > -0.099 ||
      Math.abs(out['JNT_FRONT_STEER'] ?? 0) > 0.5
    ) {
      out['JNT_SPINE_FRONT_EXTEND'] = Math.max(out['JNT_SPINE_FRONT_EXTEND'] ?? 0, 0.1);
      out['JNT_SPINE_REAR_EXTEND'] = Math.min(out['JNT_SPINE_REAR_EXTEND'] ?? 0, -0.1);
      out['JNT_FRONT_STEER'] = 0;
      markHold(
        'ILK_HUB_PIVOT_CLEARANCE',
        'HOLD_HUB_CENTER',
        'HOLD: HUBS 0 DEG LOCKED BEFORE SPINE RETRACT',
        ['JNT_SPINE_FRONT_EXTEND', 'JNT_SPINE_REAR_EXTEND', 'JNT_FRONT_STEER'],
      );
    }

    // Synchronization guard: |theta_F - theta_R| <= 2.0 deg
    const fHub = out['JNT_FRONT_HUB_PIVOT'] ?? 0;
    const rHub = out['JNT_REAR_HUB_PIVOT'] ?? 0;
    if (Math.abs(fHub - rHub) > 2.0) {
      const avg = 0.5 * (fHub + rHub);
      out['JNT_FRONT_HUB_PIVOT'] = avg;
      out['JNT_REAR_HUB_PIVOT'] = avg;
      markHold(
        'ILK_HUB_PIVOT_CLEARANCE',
        'HOLD_HUB_SYNC',
        'HOLD: SYNCHRONIZING FRONT/REAR HUB TRUNNIONS',
        ['JNT_FRONT_HUB_PIVOT', 'JNT_REAR_HUB_PIVOT'],
      );
    }
  }

  // ---------------------------------------------------------------------------
  // 7. ILK_OPERATIONAL_ENVELOPE_GUARD: Mode steering lock, asymmetric cannon stops & speed check
  // ---------------------------------------------------------------------------
  const effectiveMode = ctx.activeMode ?? 'cruise';
  const maxSteer = hubRotatedNow
    ? 0
    : TRANSFORMATION_SPEC.modes[effectiveMode].max_steer_deg;
  out['JNT_FRONT_STEER'] = clamp(out['JNT_FRONT_STEER'] ?? 0, -maxSteer, maxSteer);
  // Sync handlebars 1:1 with front steer
  out['JNT_HANDLEBAR_STEER_L'] = out['JNT_FRONT_STEER'];
  out['JNT_HANDLEBAR_STEER_R'] = out['JNT_FRONT_STEER'];

  // Enforce asymmetric inward cannon yaw stops
  out['JNT_CANNON_YAW_L'] = clamp(out['JNT_CANNON_YAW_L'] ?? 0, -6.0, 15.0);
  out['JNT_CANNON_YAW_R'] = clamp(out['JNT_CANNON_YAW_R'] ?? 0, -15.0, 6.0);
  out['JNT_CANNON_PITCH_L'] = clamp(out['JNT_CANNON_PITCH_L'] ?? 0, -12.0, 12.0);
  out['JNT_CANNON_PITCH_R'] = clamp(out['JNT_CANNON_PITCH_R'] ?? 0, -12.0, 12.0);

  // Speed interlock for Crab-Strafe entry (also clamps hub pivots if user scrubs while driving > 2 m/s)
  if (
    ctx.targetMode === 'crab_strafe' &&
    ctx.activeMode !== 'crab_strafe' &&
    (ctx.vehicleSpeedMs ?? 0) > 2.0
  ) {
    out['JNT_FRONT_HUB_PIVOT'] = 0;
    out['JNT_REAR_HUB_PIVOT'] = 0;
    severity = 'BLOCKED';
    code = 'BLOCKED_SPEED_CRAB';
    message = 'BLOCKED: DECELERATE <= 2.0 M/S FOR CRAB-STRAFE';
    if (!activeGuards.includes('ILK_OPERATIONAL_ENVELOPE_GUARD')) {
      activeGuards.push('ILK_OPERATIONAL_ENVELOPE_GUARD');
    }
  }

  // Keep reference to prevDoor vars to ensure clean lint
  void prevDoorLNorm;
  void prevDoorRNorm;

  return {
    pose: clampPoseMap(out),
    status: {
      severity,
      code,
      message,
      activeGuards,
      clampedJoints,
    },
  };
}

export function deriveLockPinStatus(
  pose: JointPoseMap,
  isTransitioning: boolean,
): LockPinStatus {
  const fLock = pose['JNT_FRONT_HUB_LOCK'] ?? 0;
  const rLock = pose['JNT_REAR_HUB_LOCK'] ?? 0;
  if (fLock > 0.002 || rLock > 0.002) {
    return 'HUB_PINS_OPEN';
  }
  if (isTransitioning) {
    const door = Math.max(pose['JNT_BAY_DOOR_L'] ?? 0, pose['JNT_BAY_DOOR_R'] ?? 0);
    if (door > 5 && door < 68) return 'BAY_UNLOCKED';
    return 'TRANSIT_ACTIVE';
  }
  return 'ALL_LOCKED';
}

export function createInitialTransformationState(mode: ModeId = 'cruise'): TransformationState {
  const settledProgress = mode === 'cruise' ? 0 : 1;
  return {
    currentMode: mode,
    targetMode: mode,
    legFrom: mode,
    legTo: mode,
    pendingFinalMode: null,
    progress: settledProgress,
    legProgress: settledProgress,
    isTransitioning: false,
    isScrubbing: false,
    isPaused: false,
    playDirection: 1,
    activeStage: 'LOCKED',
    activeTransitionKey: null,
    twoLegSequence: false,
    legIndex: 0,
    interlockStatus: {
      severity: 'CLEAR',
      code: 'CLEAR',
      message: 'INTERLOCK CLEAR — ALL PINS SEATED',
      activeGuards: [],
      clampedJoints: [],
    },
    lockPinStatus: 'ALL_LOCKED',
  };
}

/**
 * Requests an automated transition to targetMode from any current or mid-transition state.
 * - Rejects entry into crab_strafe if vehicleSpeedMs > 2.0 m/s (reports BLOCKED_SPEED_CRAB).
 * - Handles mid-transition same-pair reversal seamlessly.
 * - Handles arbitrary cross-mode jumps via automatic 2-leg routing through 'cruise'.
 */
export function requestModeTransition(
  state: TransformationState,
  targetMode: ModeId,
  vehicleSpeedMs = 0,
): TransformationState {
  if (targetMode === 'crab_strafe' && state.currentMode !== 'crab_strafe' && vehicleSpeedMs > 2.0) {
    return {
      ...state,
      interlockStatus: {
        severity: 'BLOCKED',
        code: 'BLOCKED_SPEED_CRAB',
        message: 'BLOCKED: DECELERATE <= 2.0 M/S FOR CRAB-STRAFE',
        activeGuards: ['ILK_OPERATIONAL_ENVELOPE_GUARD'],
        clampedJoints: ['JNT_FRONT_HUB_PIVOT', 'JNT_REAR_HUB_PIVOT'],
      },
    };
  }

  // Already locked at targetMode
  if (!state.isTransitioning && state.currentMode === targetMode && state.targetMode === targetMode) {
    return {
      ...state,
      isScrubbing: false,
      isPaused: false,
      interlockStatus: {
        severity: 'CLEAR',
        code: 'CLEAR',
        message: 'INTERLOCK CLEAR — ALL PINS SEATED',
        activeGuards: [],
        clampedJoints: [],
      },
    };
  }

  // Mid-transition interruption handling
  if (state.isTransitioning) {
    // Same destination already active -> ensure forward playback
    if (targetMode === state.targetMode) {
      return {
        ...state,
        isScrubbing: false,
        isPaused: false,
        playDirection: 1,
      };
    }

    // Reversing back to the starting mode of the current active transition -> exact time mirror!
    if (targetMode === state.currentMode) {
      return {
        ...state,
        isScrubbing: false,
        isPaused: false,
        playDirection: -1,
      };
    }

    // Arbitrary cross-mode redirect mid-transition:
    // Use exact duration ratio split = d1 / (d1 + d2) so evaluateTransitionPose stays seamless with zero pose jumps!
    if (state.legFrom === 'cruise' && state.legTo !== 'cruise') {
      const mirroredProgress = clamp01(1 - state.legProgress);
      const twoLeg = targetMode !== 'cruise';
      const d1 = getModeDurationSec(state.legTo, 'cruise');
      const d2 = twoLeg ? getModeDurationSec('cruise', targetMode) : 0;
      const split = twoLeg ? d1 / Math.max(d1 + d2, 1e-6) : 1;
      return {
        ...state,
        currentMode: state.legTo,
        targetMode,
        legFrom: state.legTo,
        legTo: 'cruise',
        pendingFinalMode: twoLeg ? targetMode : null,
        progress: mirroredProgress * split,
        legProgress: mirroredProgress,
        isTransitioning: true,
        isScrubbing: false,
        isPaused: false,
        playDirection: 1,
        activeTransitionKey: getTransitionKey(state.legTo, 'cruise'),
        twoLegSequence: twoLeg,
        legIndex: 0,
      };
    }

    // If currently stowing toward cruise (legTo === 'cruise'), rescale progress by exact new split so legProgress is preserved!
    if (state.legTo === 'cruise') {
      const twoLeg = targetMode !== 'cruise';
      const d1 = getModeDurationSec(state.legFrom, 'cruise');
      const d2 = twoLeg ? getModeDurationSec('cruise', targetMode) : 0;
      const split = twoLeg ? d1 / Math.max(d1 + d2, 1e-6) : 1;
      return {
        ...state,
        currentMode: state.legFrom,
        targetMode,
        pendingFinalMode: twoLeg ? targetMode : null,
        progress: clamp01(state.legProgress * split),
        isScrubbing: false,
        isPaused: false,
        playDirection: 1,
        twoLegSequence: twoLeg,
        legIndex: 0,
      };
    }
  }

  // Starting from a settled mode -> build direct or 2-leg sequence
  const from = state.currentMode;
  const direct = getCanonicalTransition(from, targetMode);
  if (direct) {
    return {
      ...state,
      currentMode: from,
      targetMode,
      legFrom: from,
      legTo: targetMode,
      pendingFinalMode: null,
      progress: 0,
      legProgress: 0,
      isTransitioning: true,
      isScrubbing: false,
      isPaused: false,
      playDirection: 1,
      activeStage: 'STAGE_A_STOW',
      activeTransitionKey: getTransitionKey(from, targetMode),
      twoLegSequence: false,
      legIndex: 0,
    };
  }

  // 2-leg sequence: from -> cruise -> targetMode
  return {
    ...state,
    currentMode: from,
    targetMode,
    legFrom: from,
    legTo: 'cruise',
    pendingFinalMode: targetMode,
    progress: 0,
    legProgress: 0,
    isTransitioning: true,
    isScrubbing: false,
    isPaused: false,
    playDirection: 1,
    activeStage: 'STAGE_A_STOW',
    activeTransitionKey: getTransitionKey(from, 'cruise'),
    twoLegSequence: true,
    legIndex: 0,
  };
}

/**
 * Sets manual scrubber position t in [0, 1] along the active transition (or starts a scrub preview pair if idle).
 * Allows dragging forward AND backward smoothly with full interlock safety.
 */
export function scrubTransformation(
  state: TransformationState,
  tRaw: number,
  previewTargetIfIdle: ModeId = 'crab_strafe',
): TransformationState {
  const t = clamp01(tRaw);

  let from = state.currentMode;
  let to = state.targetMode;

  if (from === to) {
    // If settled in Cruise, scrub toward previewTargetIfIdle; if in another mode, scrub Cruise <-> currentMode
    if (from === 'cruise') {
      to = previewTargetIfIdle === 'cruise' ? 'crab_strafe' : previewTargetIfIdle;
    } else {
      from = 'cruise';
      to = state.currentMode;
    }
  }

  const frame = evaluateTransitionPose(from, to, t);
  const settledAtStart = t <= 0.0001;
  const settledAtEnd = t >= 0.9999;

  return {
    ...state,
    currentMode: settledAtEnd ? to : from,
    targetMode: settledAtStart ? from : to,
    legFrom: frame.legFrom,
    legTo: frame.legTo,
    pendingFinalMode: frame.twoLegSequence && frame.legIndex === 0 ? to : null,
    progress: t,
    legProgress: frame.legProgress,
    isTransitioning: !settledAtStart && !settledAtEnd,
    isScrubbing: true,
    isPaused: true,
    activeStage: frame.activeStage,
    activeTransitionKey: getTransitionKey(frame.legFrom, frame.legTo),
    twoLegSequence: frame.twoLegSequence,
    legIndex: frame.legIndex,
    lockPinStatus: deriveLockPinStatus(frame.pose, !settledAtStart && !settledAtEnd),
  };
}

export interface StepTransformationResult {
  readonly state: TransformationState;
  readonly pose: JointPoseMap;
  readonly actuatorVelocitySum: number;
  readonly activeChannels: readonly string[];
  readonly stageChanged: boolean;
  readonly completed: boolean;
}

/**
 * Advances the transformation FSM by dt seconds and evaluates the interlock-guarded 62-joint pose.
 */
export function stepTransformation(
  state: TransformationState,
  prevPose: JointPoseMap,
  dt: number,
  vehicleSpeedMs = 0,
): StepTransformationResult {
  const safeDt = clamp(dt, 0, 0.1);

  if (!state.isTransitioning) {
    const basePose = getModeTargetPose(state.currentMode);
    const guarded = enforceInterlocks(prevPose, basePose, {
      activeMode: state.currentMode,
      targetMode: state.targetMode,
      vehicleSpeedMs,
      isTransitioning: false,
    });
    return {
      state: {
        ...state,
        activeStage: 'LOCKED',
        lockPinStatus: deriveLockPinStatus(guarded.pose, false),
        interlockStatus:
          state.interlockStatus.severity === 'BLOCKED' && vehicleSpeedMs > 2.0
            ? state.interlockStatus
            : guarded.status,
      },
      pose: guarded.pose,
      actuatorVelocitySum: 0,
      activeChannels: [],
      stageChanged: false,
      completed: false,
    };
  }

  let nextProgress = state.progress;
  let nextState = state;
  let completed = false;

  const from = state.currentMode;
  const to = state.targetMode;
  const totalDuration = Math.max(
    state.twoLegSequence
      ? getModeDurationSec(from, 'cruise') + getModeDurationSec('cruise', to)
      : getModeDurationSec(from, to),
    0.2,
  );

  if (!state.isPaused && !state.isScrubbing) {
    nextProgress = clamp01(state.progress + (state.playDirection * safeDt) / totalDuration);
  }

  const frame = evaluateTransitionPose(from, to, nextProgress);

  // Check completion at either end
  if (!state.isScrubbing && !state.isPaused) {
    if (state.playDirection === 1 && nextProgress >= 1) {
      completed = true;
      const settledProg = to === 'cruise' ? 0 : 1;
      nextState = {
        ...state,
        currentMode: to,
        targetMode: to,
        legFrom: to,
        legTo: to,
        pendingFinalMode: null,
        progress: settledProg,
        legProgress: settledProg,
        isTransitioning: false,
        activeStage: 'LOCKED',
        activeTransitionKey: null,
        twoLegSequence: false,
        legIndex: 0,
      };
    } else if (state.playDirection === -1 && nextProgress <= 0) {
      completed = true;
      const settledProg = from === 'cruise' ? 0 : 1;
      nextState = {
        ...state,
        currentMode: from,
        targetMode: from,
        legFrom: from,
        legTo: from,
        pendingFinalMode: null,
        progress: settledProg,
        legProgress: settledProg,
        isTransitioning: false,
        playDirection: 1,
        activeStage: 'LOCKED',
        activeTransitionKey: null,
        twoLegSequence: false,
        legIndex: 0,
      };
    } else {
      nextState = {
        ...state,
        progress: nextProgress,
        legFrom: frame.legFrom,
        legTo: frame.legTo,
        legProgress: frame.legProgress,
        legIndex: frame.legIndex,
        twoLegSequence: frame.twoLegSequence,
        activeStage: frame.activeStage,
        activeTransitionKey: getTransitionKey(frame.legFrom, frame.legTo),
      };
    }
  } else {
    nextState = {
      ...state,
      progress: nextProgress,
      legFrom: frame.legFrom,
      legTo: frame.legTo,
      legProgress: frame.legProgress,
      legIndex: frame.legIndex,
      twoLegSequence: frame.twoLegSequence,
      activeStage: frame.activeStage,
      activeTransitionKey: getTransitionKey(frame.legFrom, frame.legTo),
    };
  }

  const guarded = enforceInterlocks(prevPose, frame.pose, {
    activeMode: nextState.currentMode,
    targetMode: nextState.targetMode,
    vehicleSpeedMs,
    isTransitioning: nextState.isTransitioning,
  });

  const lockPinStatus = deriveLockPinStatus(guarded.pose, nextState.isTransitioning);
  const stageChanged = nextState.activeStage !== state.activeStage;

  return {
    state: {
      ...nextState,
      lockPinStatus,
      interlockStatus: guarded.status,
    },
    pose: guarded.pose,
    actuatorVelocitySum: frame.actuatorVelocitySum,
    activeChannels: frame.activeChannels,
    stageChanged,
    completed,
  };
}
