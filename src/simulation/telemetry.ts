import {
  clamp,
  computeShockAnchorEndpoints,
  solveSwingarmCompensation,
  solveTwoPointHydraulic,
} from '../core/kinematics';
import { TRANSFORMATION_SPEC } from '../core/spec-loader';
import type {
  JointPoseMap,
  ModeId,
  SimPhysicsState,
  TelemetrySnapshot,
  TransformationState,
} from '../core/types';

/**
 * Computes all 12 T3 engineering telemetry channels + shock compliance ratios
 * directly from live physics, joint pose, and interlock status.
 */
export function computeTelemetrySnapshot(
  pose: JointPoseMap,
  physics: SimPhysicsState,
  transform: TransformationState,
  actuatorVelocitySum: number,
): TelemetrySnapshot {
  const mode: ModeId = transform.currentMode;
  const spineFront = pose['JNT_SPINE_FRONT_EXTEND'] ?? 0;
  const spineRear = pose['JNT_SPINE_REAR_EXTEND'] ?? 0; // negative rearward
  // pose['JNT_CHASSIS_ROOT'] already includes chassisDynamicHeaveM from store.ts — subtract it once to isolate static preload
  const totalChassisY = pose['JNT_CHASSIS_ROOT'] ?? 0;
  const staticChassisY = totalChassisY - physics.chassisDynamicHeaveM;

  // 1. Hydraulic Manifold Pressure (bar)
  const baseBarByMode: Record<ModeId, number> = {
    cruise: 185,
    pursuit: 215,
    combat: 205,
    crab_strafe: 210,
  };
  const actLoadBar = Math.min(82, actuatorVelocitySum * 24);
  const brakeSpikeBar = physics.decelG * 22;
  const hydraulicPressureBar = clamp(
    baseBarByMode[mode] + actLoadBar + brakeSpikeBar,
    180,
    310,
  );

  // 2. Wheelbase (m): 2.150 + spineFront - spineRear + swingarm arc delta (no heave double-count)
  const comp = solveSwingarmCompensation(
    totalChassisY,
    -physics.frontDynamicBumpM,
    -physics.rearDynamicBumpM,
  );
  const wheelbaseM = 2.15 + spineFront - spineRear + comp.deltaWheelbaseM;

  // 3. Ride Height (mm)
  const preloadDropM = Math.max(0, -staticChassisY);
  const avgDynamicBumpM = 0.5 * (physics.frontDynamicBumpM + physics.rearDynamicBumpM);
  const rideHeightMm = clamp(190 - 1000 * (preloadDropM + avgDynamicBumpM), 55, 220);

  // 4. Front & Rear Suspension Travel (mm)
  const suspensionTravelFrontMm = clamp(
    1000 * (preloadDropM + physics.frontDynamicBumpM),
    -30,
    135,
  );
  const suspensionTravelRearMm = clamp(
    1000 * (preloadDropM + physics.rearDynamicBumpM),
    -30,
    135,
  );

  // 5. Ground Speed (km/h)
  const groundSpeedMs =
    mode === 'crab_strafe' && !transform.isTransitioning
      ? Math.hypot(physics.speedMs, physics.lateralSpeedMs)
      : Math.abs(physics.speedMs);
  const vehicleSpeedKmh = clamp(groundSpeedMs * 3.6, 0, 320);

  // 6. Hydraulic shock stroke ratios via pure 2-point solver
  const frontShockSpec = TRANSFORMATION_SPEC.hydraulic_actuators['front_coilover_L'];
  const rearShockSpec = TRANSFORMATION_SPEC.hydraulic_actuators['rear_monoshock'];
  const endpoints = computeShockAnchorEndpoints(
    staticChassisY,
    pose['JNT_FRONT_SWINGARM'] ?? 0,
    pose['JNT_REAR_SWINGARM'] ?? 0,
    spineFront,
    spineRear,
  );
  const frontHyd = solveTwoPointHydraulic(
    endpoints.frontUpperL,
    endpoints.frontLowerL,
    frontShockSpec.barrel_length_m,
    frontShockSpec.length_full_bump_m,
  );
  const rearHyd = solveTwoPointHydraulic(
    endpoints.rearUpper,
    endpoints.rearLower,
    rearShockSpec.barrel_length_m,
    rearShockSpec.length_full_bump_m,
  );

  // Static tire ground-contact error (mm)
  const staticComp = solveSwingarmCompensation(staticChassisY);

  return {
    hydraulicPressureBar,
    turbineRpm: physics.turbineRpm,
    wheelbaseM,
    rideHeightMm,
    suspensionTravelFrontMm,
    suspensionTravelRearMm,
    lockPinStatus: transform.lockPinStatus,
    activeInterlockBadge: transform.interlockStatus,
    vehicleSpeedKmh,
    steeringAngleDeg: pose['JNT_FRONT_STEER'] ?? physics.steerAngleDeg,
    hubPivotAngleDeg: pose['JNT_FRONT_HUB_PIVOT'] ?? 0,
    airBrakeFlapDeg: pose['JNT_AERO_FLAP_L'] ?? physics.airBrakeFlapDeg,
    frontShockStrokeRatio: frontHyd.strokeRatio,
    rearShockStrokeRatio: rearHyd.strokeRatio,
    contactErrorMm: staticComp.contactErrorMm,
  };
}
