import { TRANSFORMATION_SPEC } from './spec-loader';
import type {
  EasingProfileId,
  FourBarSaddleResult,
  JointPoseMap,
  SwingarmCompensationResult,
  TwoPointHydraulicResult,
  Vec3,
} from './types';

const DEG_TO_RAD = Math.PI / 180;
const RAD_TO_DEG = 180 / Math.PI;

export function clamp(value: number, min: number, max: number): number {
  if (!Number.isFinite(value)) return min;
  if (value < min) return min;
  if (value > max) return max;
  return value;
}

export function clamp01(u: number): number {
  return clamp(u, 0, 1);
}

export function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

/**
 * Evaluates the 4 canonical piecewise zero-overshoot T3 easing profiles from specs/transformation.json.
 * Every profile strictly satisfies f(0) = 0, f(1) = 1, and f(u) in [0, 1] with zero overshoot.
 */
export function evaluateEasing(profile: EasingProfileId, uRaw: number): number {
  const u = clamp01(uRaw);
  if (u <= 0) return 0;
  if (u >= 1) return 1;

  switch (profile) {
    case 'hydraulic_heavy': {
      // Exact v_max = 1 / (0.10 + 0.52 + 0.07) = 1 / 0.69
      const vMax = 1.0 / 0.69;
      if (u < 0.2) {
        const s = u / 0.2;
        const s3 = s * s * s;
        return clamp01(vMax * 0.2 * (s3 - 0.5 * s3 * s));
      }
      if (u <= 0.72) {
        return clamp01(vMax * (0.1 + (u - 0.2)));
      }
      const w = (u - 0.72) / 0.28;
      const omw = 1.0 - w;
      return clamp01(1.0 - 0.25 * vMax * 0.28 * omw * omw * omw * omw);
    }

    case 'lead_screw_linear': {
      // Exact v_max = 1 / (0.05 + 0.78 + 0.04) = 1 / 0.87
      const vMax = 1.0 / 0.87;
      if (u < 0.1) {
        const s = u / 0.1;
        return clamp01(0.5 * vMax * 0.1 * s * s);
      }
      if (u <= 0.88) {
        return clamp01(vMax * (0.05 + (u - 0.1)));
      }
      const w = (u - 0.88) / 0.12;
      const omw = 1.0 - w;
      return clamp01(1.0 - (1.0 / 3.0) * vMax * 0.12 * omw * omw * omw);
    }

    case 'servo_snappy': {
      if (u <= 0.84) {
        const s = u / 0.84;
        return clamp01(1.0 - Math.pow(1.0 - Math.pow(s, 1.5), 2.4));
      }
      const w = (u - 0.84) / 0.16;
      return clamp01(1.0 - 0.014 * Math.sin(Math.PI * w) * Math.exp(-2.2 * w));
    }

    case 'lock_pin_snap': {
      if (u < 0.15) return 0;
      const s = (u - 0.15) / 0.85;
      const oms = 1.0 - s;
      return clamp01(1.0 - oms * oms * oms * oms);
    }
  }
}

/**
 * Numerical normalized velocity |df/du| for hydraulic manifold load & telemetry calculations.
 */
export function evaluateEasingVelocity(profile: EasingProfileId, uRaw: number): number {
  const u = clamp01(uRaw);
  const eps = 1e-4;
  const u0 = Math.max(0, u - eps);
  const u1 = Math.min(1, u + eps);
  if (u1 <= u0) return 0;
  return Math.abs(evaluateEasing(profile, u1) - evaluateEasing(profile, u0)) / (u1 - u0);
}

/**
 * Exact closed-form T1 swingarm compensation solver keeping both R = 0.39 m tires
 * planted strictly at y = 0.000000 m for any chassis vertical heave deltaYChassisM
 * (negative = chassis drop, e.g., -0.055 m in Pursuit).
 *
 * Optional frontExtraDropM / rearExtraDropM allow individual wheel bump/dive offsets
 * (negative = wheel rises relative to chassis pivot).
 */
export function solveSwingarmCompensation(
  deltaYChassisM: number,
  frontExtraDropM = 0,
  rearExtraDropM = 0,
): SwingarmCompensationResult {
  const spec = TRANSFORMATION_SPEC.ride_height_compensation;
  const front = spec.front_swingarm;
  const rear = spec.rear_swingarm;
  const nominalAxleY = spec.nominal_axle_y_m;

  // Front swingarm geometry (exact hypotenuse from datum dy0/dz0)
  const frontDy0 = front.dy0_m;
  const frontDz0 = front.dz0_m;
  const frontL = Math.hypot(frontDy0, frontDz0);
  const frontAlpha0 = Math.asin(clamp(frontDy0 / frontL, -1, 1));
  const frontTotalDrop = deltaYChassisM + frontExtraDropM;
  const frontDy1 = clamp(frontDy0 - frontTotalDrop, -frontL * 0.999, frontL * 0.999);
  const frontAlpha1 = Math.asin(frontDy1 / frontL);
  const frontThetaXRad = -(frontAlpha1 - frontAlpha0);
  const frontDeltaZM = frontL * Math.cos(frontAlpha1) - frontDz0;
  const frontAxleYWorldM =
    front.pivot_yz_m[0] + frontTotalDrop + frontL * Math.sin(frontAlpha1);

  // Rear swingarm geometry (exact hypotenuse from datum dy0/dz0)
  const rearDy0 = rear.dy0_m;
  const rearDz0 = rear.dz0_m;
  const rearL = Math.hypot(rearDy0, rearDz0);
  const rearAlpha0 = Math.asin(clamp(rearDy0 / rearL, -1, 1));
  const rearTotalDrop = deltaYChassisM + rearExtraDropM;
  const rearDy1 = clamp(rearDy0 - rearTotalDrop, -rearL * 0.999, rearL * 0.999);
  const rearAlpha1 = Math.asin(rearDy1 / rearL);
  const rearThetaXRad = +(rearAlpha1 - rearAlpha0);
  const rearDeltaZM = -rearL * Math.cos(rearAlpha1) - rearDz0;
  const rearAxleYWorldM =
    rear.pivot_yz_m[0] + rearTotalDrop + rearL * Math.sin(rearAlpha1);

  const frontErrMm = Math.abs(frontAxleYWorldM - nominalAxleY) * 1000;
  const rearErrMm = Math.abs(rearAxleYWorldM - nominalAxleY) * 1000;

  return {
    deltaYChassisM,
    frontThetaXRad,
    frontThetaXDeg: frontThetaXRad * RAD_TO_DEG,
    frontDeltaZM,
    rearThetaXRad,
    rearThetaXDeg: rearThetaXRad * RAD_TO_DEG,
    rearDeltaZM,
    deltaWheelbaseM: frontDeltaZM - rearDeltaZM,
    frontAxleYWorldM,
    rearAxleYWorldM,
    contactErrorMm: Math.max(frontErrMm, rearErrMm),
  };
}

/**
 * Analytical closed-loop planar YZ four-bar linkage solver for the Batpod articulated saddle & chest cradle.
 * Computes exact JNT_SADDLE_LINK_FRONT, JNT_SADDLE_CRADLE, and JNT_SADDLE_LINK_REAR angles
 * for any normalized tuck alpha in [0, 1] with 0.000 mm loop closure error.
 */
export function solveFourBarSaddle(alphaRaw: number): FourBarSaddleResult {
  const alpha = clamp01(alphaRaw);
  const fb = TRANSFORMATION_SPEC.four_bar_saddle;

  const az = fb.ground_front_A_gltf[2];
  const ay = fb.ground_front_A_gltf[1];
  const dz = fb.ground_rear_D_gltf[2];
  const dy = fb.ground_rear_D_gltf[1];

  const L1 = fb.link_lengths_m.L1_front_rocker_AB;
  const L3 = fb.link_lengths_m.L3_rear_rocker_DC;

  const theta1CruiseDeg = fb.angles_deg.theta1_zy_cruise;
  const theta1PursuitDeg = fb.angles_deg.theta1_zy_pursuit;
  const theta3CruiseDeg = fb.angles_deg.theta3_zy_cruise;

  // Exact rest coupler length derived from Cruise A, B0, C0, D so alpha=0 has zero closure residual
  const b0z = az + L1 * Math.cos(theta1CruiseDeg * DEG_TO_RAD);
  const b0y = ay + L1 * Math.sin(theta1CruiseDeg * DEG_TO_RAD);
  const c0z = dz + L3 * Math.cos(theta3CruiseDeg * DEG_TO_RAD);
  const c0y = dy + L3 * Math.sin(theta3CruiseDeg * DEG_TO_RAD);
  const L2 = Math.hypot(b0z - c0z, b0y - c0y);
  const phiCruiseDeg = Math.atan2(b0y - c0y, b0z - c0z) * RAD_TO_DEG;

  // Driven front rocker angle in (z, y) plane
  const theta1Deg = lerp(theta1CruiseDeg, theta1PursuitDeg, alpha);
  const theta1Rad = theta1Deg * DEG_TO_RAD;

  const bz = az + L1 * Math.cos(theta1Rad);
  const by = ay + L1 * Math.sin(theta1Rad);

  // Circle-circle intersection: |C - D| = L3 and |C - B| = L2 (upper branch in (z, y) plane)
  const vx = bz - dz;
  const vy = by - dy;
  const dist = Math.hypot(vx, vy);
  const safeDist = Math.max(dist, 1e-9);

  const a = (L3 * L3 - L2 * L2 + safeDist * safeDist) / (2 * safeDist);
  const hSq = Math.max(0, L3 * L3 - a * a);
  const h = Math.sqrt(hSq);

  const uz = vx / safeDist;
  const uy = vy / safeDist;

  // Upper branch normal (-uy, +uz) places C strictly above line D->B across alpha in [0, 1]
  const cz = dz + a * uz - h * uy;
  const cy = dy + a * uy + h * uz;

  const theta3Deg = Math.atan2(cy - dy, cz - dz) * RAD_TO_DEG;
  const phiDeg = Math.atan2(by - cy, bz - cz) * RAD_TO_DEG;

  // Positive glTF +X rotation tilts +Y toward +Z, decreasing the (z, y) plane polar angle
  const linkFrontDeg = theta1CruiseDeg - theta1Deg;
  const linkRearDeg = theta3CruiseDeg - theta3Deg;
  const worldCouplerPitchDeg = phiCruiseDeg - phiDeg;
  const saddleCradleDeg = worldCouplerPitchDeg - linkFrontDeg;

  const distBC = Math.hypot(bz - cz, by - cy);
  const distDC = Math.hypot(cz - dz, cy - dy);
  const loopClosureErrorMm = Math.max(Math.abs(distBC - L2), Math.abs(distDC - L3)) * 1000;

  return {
    alpha,
    linkFrontDeg,
    saddleCradleDeg,
    linkRearDeg,
    worldCouplerPitchDeg,
    pointB: [bz, by],
    pointC: [cz, cy],
    loopClosureErrorMm,
  };
}

/**
 * Pure two-point hydraulic actuator solver computing:
 * - unit direction vector from upper anchor to lower anchor
 * - unit quaternion [x, y, z, w] rotating local +Y onto the actuator axis
 * - span length, active stroke, strokeRatio = stroke / barrelLength
 * - physical compliance boolean: non-negative stroke and stroke <= 0.75 * barrelLength
 *
 * When minCollapsedLengthM is provided (e.g., shock full-bump length including clevises),
 * active stroke is measured from that collapsed stop; otherwise from barrelLengthM.
 */
export function solveTwoPointHydraulic(
  pUpper: Vec3,
  pLower: Vec3,
  barrelLengthM: number,
  minCollapsedLengthM?: number,
): TwoPointHydraulicResult {
  const dx = pLower[0] - pUpper[0];
  const dy = pLower[1] - pUpper[1];
  const dz = pLower[2] - pUpper[2];
  const spanLengthM = Math.hypot(dx, dy, dz);

  let dirX = 0;
  let dirY = 1;
  let dirZ = 0;
  if (spanLengthM > 1e-9) {
    dirX = dx / spanLengthM;
    dirY = dy / spanLengthM;
    dirZ = dz / spanLengthM;
  }

  // Compute minimal rotation quaternion taking +Y (0, 1, 0) -> (dirX, dirY, dirZ)
  let qx = 0;
  let qy = 0;
  let qz = 0;
  let qw = 1;

  const dot = dirY; // dot((0,1,0), dir)
  if (dot < -0.999999) {
    // 180 deg rotation around +X
    qx = 1;
    qy = 0;
    qz = 0;
    qw = 0;
  } else if (dot < 0.999999) {
    // cross((0,1,0), dir) = (dirZ, 0, -dirX)
    qx = dirZ;
    qy = 0;
    qz = -dirX;
    qw = 1 + dot;
    const invLen = 1 / Math.hypot(qx, qy, qz, qw);
    qx *= invLen;
    qy *= invLen;
    qz *= invLen;
    qw *= invLen;
  }

  const safeBarrel = Math.max(barrelLengthM, 1e-6);
  const baseLengthM = minCollapsedLengthM ?? safeBarrel;
  const strokeM = spanLengthM - baseLengthM;
  const strokeRatio = strokeM / safeBarrel;
  const compliant =
    spanLengthM >= safeBarrel &&
    strokeM >= -1e-4 &&
    strokeM <= 0.75 * safeBarrel + 1e-6;

  return {
    direction: [dirX, dirY, dirZ],
    quaternion: [qx, qy, qz, qw],
    spanLengthM,
    barrelLengthM: safeBarrel,
    strokeM,
    strokeRatio,
    compliant,
  };
}

/**
 * Enforces physical DoF limits from specs/transformation.json for any named joint.
 * Continuous revolute joints (wheel axles) remain unclamped for unlimited rotation.
 */
export function clampJointValue(jointId: string, value: number): number {
  const spec = TRANSFORMATION_SPEC.joints[jointId];
  if (!spec) return Number.isFinite(value) ? value : 0;
  if (!Number.isFinite(value)) return spec.targets.cruise;
  if (spec.continuous || spec.type === 'continuous_revolute') {
    return value;
  }
  return clamp(value, spec.min, spec.max);
}

/**
 * Clamps every joint in a pose map against specs/transformation.json limits.
 */
export function clampPoseMap(pose: JointPoseMap): JointPoseMap {
  const clamped: JointPoseMap = {};
  for (const [jointId, val] of Object.entries(pose)) {
    clamped[jointId] = clampJointValue(jointId, val);
  }
  return clamped;
}

/**
 * Computes front/rear coilover/monoshock endpoint world coordinates in the YZ plane
 * as a function of chassis heave and swingarm pitch for mathematical verification & telemetry.
 */
export function computeShockAnchorEndpoints(
  chassisHeaveM: number,
  frontSwingarmDeg: number,
  rearSwingarmDeg: number,
  spineFrontExtendM = 0,
  spineRearExtendM = 0,
): {
  readonly frontUpperL: Vec3;
  readonly frontLowerL: Vec3;
  readonly rearUpper: Vec3;
  readonly rearLower: Vec3;
} {
  const j = TRANSFORMATION_SPEC.joints;

  // Front shock upper anchor is on steering head (moves with heave + front spine)
  const fu = j['JNT_FRONT_SHOCK_UPPER_L'].world_pos_gltf;
  const fl = j['JNT_FRONT_SHOCK_LOWER_L'].world_pos_gltf;
  const fp = j['JNT_FRONT_SWINGARM'].world_pos_gltf;

  // Rotate lower anchor around front swingarm pivot (+X axis)
  const fRad = frontSwingarmDeg * DEG_TO_RAD;
  const fCos = Math.cos(fRad);
  const fSin = Math.sin(fRad);
  const fRelY = fl[1] - fp[1];
  const fRelZ = fl[2] - fp[2];
  // Right-handed +X rotation: y' = y*cos - z*sin, z' = y*sin + z*cos
  const flRotY = fp[1] + (fRelY * fCos - fRelZ * fSin);
  const flRotZ = fp[2] + (fRelY * fSin + fRelZ * fCos);

  const frontUpperL: Vec3 = [fu[0], fu[1] + chassisHeaveM, fu[2] + spineFrontExtendM];
  const frontLowerL: Vec3 = [fl[0], flRotY + chassisHeaveM, flRotZ + spineFrontExtendM];

  // Rear shock upper anchor is on rear telescoping subframe (moves with heave + rear spine)
  const ru = j['JNT_REAR_SHOCK_UPPER'].world_pos_gltf;
  const rl = j['JNT_REAR_SHOCK_LOWER'].world_pos_gltf;
  const rp = j['JNT_REAR_SWINGARM'].world_pos_gltf;

  const rRad = rearSwingarmDeg * DEG_TO_RAD;
  const rCos = Math.cos(rRad);
  const rSin = Math.sin(rRad);
  const rRelY = rl[1] - rp[1];
  const rRelZ = rl[2] - rp[2];
  const rlRotY = rp[1] + (rRelY * rCos - rRelZ * rSin);
  const rlRotZ = rp[2] + (rRelY * rSin + rRelZ * rCos);

  const rearUpper: Vec3 = [ru[0], ru[1] + chassisHeaveM, ru[2] + spineRearExtendM];
  const rearLower: Vec3 = [rl[0], rlRotY + chassisHeaveM, rlRotZ + spineRearExtendM];

  return { frontUpperL, frontLowerL, rearUpper, rearLower };
}
