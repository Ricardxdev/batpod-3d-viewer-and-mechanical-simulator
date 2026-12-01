import { clamp, clamp01, lerp } from '../core/kinematics';
import { TRANSFORMATION_SPEC } from '../core/spec-loader';
import type { JointPoseMap, ModeId, SimInputState, SimPhysicsState } from '../core/types';

export const TIRE_RADIUS_M = TRANSFORMATION_SPEC.ride_height_compensation.tire_radius_m; // 0.39
const RAD_TO_DEG = 180 / Math.PI;
const DEG_TO_RAD = Math.PI / 180;

export function createInitialSimInput(): SimInputState {
  return {
    throttle: 0,
    brake: 0,
    steer: 0,
    spinTurn: 0,
    roadTestEnabled: false,
    bumpAmplitude: 0.7,
    airBrakeManual: false,
    gimbalYawNorm: 0,
    gimbalPitchNorm: 0,
  };
}

export function createInitialSimPhysics(): SimPhysicsState {
  return {
    speedMs: 0,
    lateralSpeedMs: 0,
    yawRateRadS: 0,
    vehicleYawRad: 0,
    worldX: 0,
    worldZ: 0,
    roadScrollZ: 0,
    roadScrollX: 0,
    frontWheelSpinDeg: 0,
    rearWheelSpinDeg: 0,
    steerAngleDeg: 0,
    leanRollDeg: 0,
    bodyPitchDeg: 0,
    chassisDynamicHeaveM: 0,
    frontDynamicBumpM: 0,
    rearDynamicBumpM: 0,
    frontRoadHeightM: 0,
    rearRoadHeightM: 0,
    decelG: 0,
    turbineRpm: 6500,
    airBrakeFlapDeg: 0,
    cannonRecoilL: 0,
    cannonRecoilR: 0,
    cannonFireCooldownS: 0,
    cannonAlternateSide: 'L',
    cannonMuzzleFlashL: 0,
    cannonMuzzleFlashR: 0,
    cannonYawLDeg: 0,
    cannonYawRDeg: 0,
    cannonPitchLDeg: 0,
    cannonPitchRDeg: 0,
    opticsTurretYawDeg: 0,
    simTimeS: 0,
  };
}

function sampleVirtualRoadBump(distanceM: number, amplitudeNorm: number): number {
  if (amplitudeNorm <= 0.001) return 0;
  // Multi-harmonic washboard + speed-bump profile (strictly >= 0, max ~0.048 m)
  const w1 = Math.max(0, Math.sin(distanceM * 1.15));
  const w2 = Math.max(0, Math.sin(distanceM * 2.75 + 0.8));
  const pulse = Math.pow(w1, 3) * 0.036 + w2 * 0.012;
  return pulse * clamp01(amplitudeNorm);
}

export interface PhysicsStepOutput {
  readonly physics: SimPhysicsState;
  readonly airBrakeJustDeployed: boolean;
}

/**
 * Deterministic real-time motorcycle / Batpod physics step.
 * Guarantees ground-locked wheel roll (omega = v / R), valid dive/squat,
 * counter-steer lean, virtual bump propagation (front -> rear delay),
 * and 90-deg lateral crab-strafe / zero-radius spin kinematics.
 */
export function stepSimPhysics(
  prev: SimPhysicsState,
  input: SimInputState,
  activeMode: ModeId,
  isTransitioning: boolean,
  basePose: JointPoseMap,
  dtRaw: number,
): PhysicsStepOutput {
  const dt = clamp(dtRaw, 0, 0.05);
  const simTimeS = prev.simTimeS + dt;

  const modeSpec = TRANSFORMATION_SPEC.modes[activeMode];
  const hubFrontDeg = basePose['JNT_FRONT_HUB_PIVOT'] ?? 0;
  const hubRearDeg = basePose['JNT_REAR_HUB_PIVOT'] ?? 0;
  const isCrabActive =
    activeMode === 'crab_strafe' &&
    !isTransitioning &&
    Math.abs(hubFrontDeg - 90) < 2.0 &&
    Math.abs(hubRearDeg - 90) < 2.0;

  const spineFront = basePose['JNT_SPINE_FRONT_EXTEND'] ?? 0;
  const spineRear = basePose['JNT_SPINE_REAR_EXTEND'] ?? 0;
  const wheelbaseM = 2.15 + spineFront - spineRear;

  const maxSpeedByMode: Record<ModeId, number> = {
    cruise: 48.0, // ~173 km/h
    pursuit: 88.0, // ~317 km/h
    combat: 32.0, // ~115 km/h
    crab_strafe: 0.0,
  };

  let speedMs = prev.speedMs;
  let lateralSpeedMs = prev.lateralSpeedMs;
  let yawRateRadS = prev.yawRateRadS;
  let vehicleYawRad = prev.vehicleYawRad;
  let roadScrollZ = prev.roadScrollZ;
  let roadScrollX = prev.roadScrollX;
  let frontWheelSpinDeg = prev.frontWheelSpinDeg;
  let rearWheelSpinDeg = prev.rearWheelSpinDeg;
  let steerAngleDeg = prev.steerAngleDeg;
  let leanRollDeg = prev.leanRollDeg;
  let decelG = 0;
  let accelLong = 0;

  const effectiveThrottle = isTransitioning ? 0 : clamp01(input.throttle);
  const effectiveBrake = clamp01(input.brake);

  if (isCrabActive) {
    // Smoothly bleed longitudinal speed to zero in Crab-Strafe
    speedMs = lerp(speedMs, 0, Math.min(1, dt * 8));
    steerAngleDeg = lerp(steerAngleDeg, 0, Math.min(1, dt * 12));
    leanRollDeg = lerp(leanRollDeg, 0, Math.min(1, dt * 10));

    // Lateral crab-strafe controlled by A/D (input.steer) or W throttle boost
    const targetLat = clamp(input.steer, -1, 1) * 11.5 * (1 - effectiveBrake * 0.85);
    lateralSpeedMs = lerp(lateralSpeedMs, targetLat, Math.min(1, dt * 6.5));

    // Zero-radius spin controlled by Q/E (input.spinTurn)
    const targetYawRate = clamp(input.spinTurn, -1, 1) * 1.75 * (1 - effectiveBrake * 0.9);
    yawRateRadS = lerp(yawRateRadS, targetYawRate, Math.min(1, dt * 7.5));
    vehicleYawRad += yawRateRadS * dt;

    // Ground-locked wheel spin for combined lateral strafe + zero-radius spin:
    // At +90 deg hub pivot, positive local +X wheel spin rolls toward +X (rider's left).
    // Opposing spin (+front, -rear) creates CCW (+Y) yaw turn about chassis center!
    const halfWb = wheelbaseM * 0.5;
    const vFrontRim = lateralSpeedMs + yawRateRadS * halfWb;
    const vRearRim = lateralSpeedMs - yawRateRadS * halfWb;

    frontWheelSpinDeg += (vFrontRim / TIRE_RADIUS_M) * RAD_TO_DEG * dt;
    rearWheelSpinDeg += (vRearRim / TIRE_RADIUS_M) * RAD_TO_DEG * dt;
    // Rotate lateral velocity by vehicleYawRad so the ground grid scrolls accurately in world frame
    const cosYaw = Math.cos(vehicleYawRad);
    const sinYaw = Math.sin(vehicleYawRad);
    roadScrollX += lateralSpeedMs * cosYaw * dt;
    roadScrollZ -= lateralSpeedMs * sinYaw * dt;
  } else {
    // Ackermann motorcycle dynamics
    lateralSpeedMs = lerp(lateralSpeedMs, 0, Math.min(1, dt * 10));
    yawRateRadS = lerp(yawRateRadS, 0, Math.min(1, dt * 8));

    const maxSpeed = maxSpeedByMode[activeMode];
    const maxAccel = activeMode === 'pursuit' ? 19.5 : 13.5;
    const maxBrakeDecel = 15.5 + (input.airBrakeManual ? 3.5 : 0);
    const aeroDrag = 0.0022 * speedMs * speedMs + 0.14 * speedMs;

    // If virtual road test is enabled and throttle/brake idle, maintain steady 14 m/s treadmill cruise
    const roadTestCruise = input.roadTestEnabled && effectiveThrottle < 0.05 && effectiveBrake < 0.05;
    if (roadTestCruise) {
      const targetRoadSpeed = 14.0;
      accelLong = clamp((targetRoadSpeed - speedMs) * 2.4, -4.0, 5.0);
    } else {
      const driveForce = effectiveThrottle * maxAccel * (1 - clamp01(speedMs / Math.max(maxSpeed, 1)));
      const brakeForce = speedMs > 0.05 ? effectiveBrake * maxBrakeDecel : 0;
      accelLong = driveForce - brakeForce - aeroDrag;
    }

    const nextSpeed = Math.max(0, speedMs + accelLong * dt);
    const actualAccel = dt > 1e-5 ? (nextSpeed - speedMs) / dt : 0;
    speedMs = nextSpeed;
    decelG = clamp(-actualAccel / 9.81, 0, 1.6);

    // Steering with speed-sensitive stability limit (allows full lock at low/medium speeds)
    const maxSteer = isTransitioning ? 0 : modeSpec.max_steer_deg;
    const speedFactor = 1 / (1 + Math.max(0, speedMs - 14) * 0.045);
    const targetSteer = clamp(input.steer, -1, 1) * maxSteer * speedFactor;
    steerAngleDeg = lerp(steerAngleDeg, targetSteer, Math.min(1, dt * 9.0));

    // Counter-steer motorcycle lean angle (roll around +Z into the turn)
    const steerRad = steerAngleDeg * DEG_TO_RAD;
    const latAccel = (speedMs * speedMs * Math.tan(steerRad)) / Math.max(wheelbaseM, 1.0);
    const targetLeanDeg = clamp(-Math.atan(latAccel / 9.81) * RAD_TO_DEG, -26, 26);
    leanRollDeg = lerp(leanRollDeg, targetLeanDeg, Math.min(1, dt * 6.5));

    // Exact ground-locked rolling coupling: omega = v / R
    const dSpinDeg = (speedMs / TIRE_RADIUS_M) * RAD_TO_DEG * dt;
    frontWheelSpinDeg += dSpinDeg;
    rearWheelSpinDeg += dSpinDeg;
    // Project forward velocity by vehicleYawRad so world ground grid matches vehicle heading
    const cosYaw = Math.cos(vehicleYawRad);
    const sinYaw = Math.sin(vehicleYawRad);
    roadScrollZ += speedMs * cosYaw * dt;
    roadScrollX += speedMs * sinYaw * dt;
  }

  // Keep accumulated angles bounded in floating-point precision over long sessions
  if (Math.abs(frontWheelSpinDeg) > 360000) frontWheelSpinDeg %= 360;
  if (Math.abs(rearWheelSpinDeg) > 360000) rearWheelSpinDeg %= 360;

  // Virtual road bump profile (front axle encounters bumps wheelbaseM ahead of rear axle)
  let frontRoadHeightM = 0;
  let rearRoadHeightM = 0;
  if (input.roadTestEnabled) {
    const travel = Math.hypot(roadScrollZ, roadScrollX);
    frontRoadHeightM = sampleVirtualRoadBump(travel + wheelbaseM * 0.5, input.bumpAmplitude);
    rearRoadHeightM = sampleVirtualRoadBump(travel - wheelbaseM * 0.5, input.bumpAmplitude);
  }

  // Dynamic brake dive / acceleration squat + damped bump absorption
  const staticPreload = basePose['JNT_CHASSIS_ROOT'] ?? 0; // 0 or -0.055 in Pursuit
  const availableCompressionHeadroom = Math.max(0.015, 0.11 + staticPreload); // <= 0.11 m total

  const diveCompression = clamp(decelG * 0.036, 0, availableCompressionHeadroom * 0.72);
  const squatCompression = clamp(Math.max(0, accelLong / 9.81) * 0.026, 0, availableCompressionHeadroom * 0.65);

  const targetFrontBump = clamp(
    diveCompression - squatCompression * 0.4 + frontRoadHeightM * 0.85,
    -0.022,
    availableCompressionHeadroom,
  );
  const targetRearBump = clamp(
    squatCompression - diveCompression * 0.35 + rearRoadHeightM * 0.85,
    -0.022,
    availableCompressionHeadroom,
  );

  const frontDynamicBumpM = lerp(prev.frontDynamicBumpM, targetFrontBump, Math.min(1, dt * 14));
  const rearDynamicBumpM = lerp(prev.rearDynamicBumpM, targetRearBump, Math.min(1, dt * 14));

  // Sprung chassis heave & pitch response (keeps tire contact consistent with swingarm solver)
  const targetHeave = clamp(
    (frontRoadHeightM + rearRoadHeightM) * 0.25 - (diveCompression + squatCompression) * 0.32,
    -availableCompressionHeadroom * 0.5,
    0.025,
  );
  const chassisDynamicHeaveM = lerp(prev.chassisDynamicHeaveM, targetHeave, Math.min(1, dt * 10));

  const targetPitchDeg = clamp(
    decelG * 1.35 - Math.max(0, accelLong / 9.81) * 1.1 - (frontRoadHeightM - rearRoadHeightM) * 10,
    -1.6,
    1.8,
  );
  const bodyPitchDeg = lerp(prev.bodyPitchDeg, targetPitchDeg, Math.min(1, dt * 10));

  // Hybrid axial-flux + micro-turbine RPM model
  const idleRpmByMode: Record<ModeId, number> = {
    cruise: 6500,
    pursuit: 14500,
    combat: 9800,
    crab_strafe: 8200,
  };
  const maxRpmByMode: Record<ModeId, number> = {
    cruise: 28000,
    pursuit: 42000,
    combat: 24000,
    crab_strafe: 19500,
  };
  const motionNorm = isCrabActive
    ? clamp01(Math.max(Math.abs(lateralSpeedMs) / 11.5, Math.abs(yawRateRadS) / 1.75))
    : clamp01(Math.max(effectiveThrottle, speedMs / Math.max(maxSpeedByMode[activeMode], 1)));
  const targetRpm = lerp(idleRpmByMode[activeMode], maxRpmByMode[activeMode], motionNorm);
  const turbineRpm = lerp(prev.turbineRpm, targetRpm, Math.min(1, dt * 4.5));

  // Active air-brake aero flaps (mode baseline + hard-brake / manual flare up to +42 deg)
  const modeBaseFlap = basePose['JNT_AERO_FLAP_L'] ?? 0;
  const brakeFlapBoost =
    input.airBrakeManual || (effectiveBrake > 0.2 && speedMs > 6.0)
      ? 42.0
      : effectiveBrake > 0.05
        ? lerp(modeBaseFlap, 34.0, effectiveBrake)
        : modeBaseFlap;
  const targetFlapDeg = clamp(Math.max(modeBaseFlap, brakeFlapBoost), -12, 42);
  const airBrakeFlapDeg = lerp(prev.airBrakeFlapDeg, targetFlapDeg, Math.min(1, dt * 12));
  const airBrakeJustDeployed = prev.airBrakeFlapDeg <= 30 && airBrakeFlapDeg > 30;

  // Combat cannon gimbals, optics turret sweep & hydro-pneumatic recoil recovery
  const weaponsArmed = activeMode === 'combat' && !isTransitioning;
  const targetYawL = weaponsArmed
    ? input.gimbalYawNorm >= 0
      ? input.gimbalYawNorm * 15.0
      : input.gimbalYawNorm * 6.0
    : 0;
  const targetYawR = weaponsArmed
    ? input.gimbalYawNorm <= 0
      ? input.gimbalYawNorm * 15.0
      : input.gimbalYawNorm * 6.0
    : 0;
  const targetPitch = weaponsArmed ? clamp(input.gimbalPitchNorm * 12.0, -12, 12) : 0;

  const cannonYawLDeg = lerp(prev.cannonYawLDeg, targetYawL, Math.min(1, dt * 9));
  const cannonYawRDeg = lerp(prev.cannonYawRDeg, targetYawR, Math.min(1, dt * 9));
  const cannonPitchLDeg = lerp(prev.cannonPitchLDeg, targetPitch, Math.min(1, dt * 9));
  const cannonPitchRDeg = lerp(prev.cannonPitchRDeg, targetPitch, Math.min(1, dt * 9));

  const targetOpticsYaw = weaponsArmed
    ? clamp(Math.sin(simTimeS * 1.3) * 22.0 + input.gimbalYawNorm * 18.0, -45, 45)
    : 0;
  const opticsTurretYawDeg = lerp(prev.opticsTurretYawDeg, targetOpticsYaw, Math.min(1, dt * 6));

  // Exponential hydro-pneumatic recoil sleeve recovery (-0.055 m -> 0.0 m over ~0.22 s)
  const cannonRecoilL = lerp(prev.cannonRecoilL, 0, Math.min(1, dt * 16));
  const cannonRecoilR = lerp(prev.cannonRecoilR, 0, Math.min(1, dt * 16));
  const cannonMuzzleFlashL = Math.max(0, prev.cannonMuzzleFlashL - dt * 10);
  const cannonMuzzleFlashR = Math.max(0, prev.cannonMuzzleFlashR - dt * 10);
  const cannonFireCooldownS = Math.max(0, prev.cannonFireCooldownS - dt);

  return {
    physics: {
      speedMs,
      lateralSpeedMs,
      yawRateRadS,
      vehicleYawRad,
      worldX: prev.worldX + lateralSpeedMs * dt,
      worldZ: prev.worldZ + speedMs * dt,
      roadScrollZ,
      roadScrollX,
      frontWheelSpinDeg,
      rearWheelSpinDeg,
      steerAngleDeg,
      leanRollDeg,
      bodyPitchDeg,
      chassisDynamicHeaveM,
      frontDynamicBumpM,
      rearDynamicBumpM,
      frontRoadHeightM,
      rearRoadHeightM,
      decelG,
      turbineRpm,
      airBrakeFlapDeg,
      cannonRecoilL: Math.abs(cannonRecoilL) < 1e-4 ? 0 : cannonRecoilL,
      cannonRecoilR: Math.abs(cannonRecoilR) < 1e-4 ? 0 : cannonRecoilR,
      cannonFireCooldownS,
      cannonAlternateSide: prev.cannonAlternateSide,
      cannonMuzzleFlashL,
      cannonMuzzleFlashR,
      cannonYawLDeg,
      cannonYawRDeg,
      cannonPitchLDeg,
      cannonPitchRDeg,
      opticsTurretYawDeg,
      simTimeS,
    },
    airBrakeJustDeployed,
  };
}

/**
 * Triggers a single alternating 40mm autocannon hydro-pneumatic recoil impulse in Combat mode.
 */
export function triggerCannonRecoil(
  prev: SimPhysicsState,
  activeMode: ModeId,
  isTransitioning: boolean,
): { readonly physics: SimPhysicsState; readonly fired: boolean } {
  if (activeMode !== 'combat' || isTransitioning || prev.cannonFireCooldownS > 0) {
    return { physics: prev, fired: false };
  }
  const fireLeft = prev.cannonAlternateSide === 'L';
  return {
    fired: true,
    physics: {
      ...prev,
      cannonRecoilL: fireLeft ? -0.055 : prev.cannonRecoilL,
      cannonRecoilR: !fireLeft ? -0.055 : prev.cannonRecoilR,
      cannonMuzzleFlashL: fireLeft ? 1.0 : prev.cannonMuzzleFlashL,
      cannonMuzzleFlashR: !fireLeft ? 1.0 : prev.cannonMuzzleFlashR,
      cannonFireCooldownS: 0.16,
      cannonAlternateSide: fireLeft ? 'R' : 'L',
    },
  };
}
