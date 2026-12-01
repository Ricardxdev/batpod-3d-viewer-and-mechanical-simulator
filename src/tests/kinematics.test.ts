import { describe, expect, it } from 'vitest';
import {
  clampJointValue,
  computeShockAnchorEndpoints,
  evaluateEasing,
  solveFourBarSaddle,
  solveSwingarmCompensation,
  solveTwoPointHydraulic,
} from '../core/kinematics';
import { DATUMS_SPEC, TRANSFORMATION_SPEC } from '../core/spec-loader';
import type { EasingProfileId } from '../core/types';

describe('T3 Easing Curves (Zero-Overshoot Mechanical Profiles)', () => {
  const profiles: EasingProfileId[] = [
    'hydraulic_heavy',
    'lead_screw_linear',
    'servo_snappy',
    'lock_pin_snap',
  ];

  it.each(profiles)('%s satisfies exact endpoints and strict [0, 1] bounds', (profile) => {
    expect(evaluateEasing(profile, 0)).toBe(0);
    expect(evaluateEasing(profile, 1)).toBe(1);
    expect(evaluateEasing(profile, -0.5)).toBe(0);
    expect(evaluateEasing(profile, 1.5)).toBe(1);

    for (let i = 0; i <= 100; i++) {
      const u = i / 100;
      const y = evaluateEasing(profile, u);
      expect(Number.isFinite(y)).toBe(true);
      expect(y).toBeGreaterThanOrEqual(0);
      expect(y).toBeLessThanOrEqual(1);
    }
  });

  it('monotonic profiles never decrease across u in [0, 1]', () => {
    const monotonic: EasingProfileId[] = ['hydraulic_heavy', 'lead_screw_linear', 'lock_pin_snap'];
    for (const profile of monotonic) {
      let prev = 0;
      for (let i = 1; i <= 100; i++) {
        const y = evaluateEasing(profile, i / 100);
        expect(y).toBeGreaterThanOrEqual(prev - 1e-9);
        prev = y;
      }
    }
  });

  it('lock_pin_snap respects the 15% magnetic flux buildup delay', () => {
    expect(evaluateEasing('lock_pin_snap', 0.149)).toBe(0);
    expect(evaluateEasing('lock_pin_snap', 0.5)).toBeGreaterThan(0.85);
  });
});

describe('T1 Ride-Height Swingarm Compensation (Exact Ground Contact)', () => {
  it('maintains < 0.01 mm ground contact error in Pursuit (-0.055 m drop)', () => {
    const res = solveSwingarmCompensation(-0.055);
    expect(res.contactErrorMm).toBeLessThan(0.01);
    expect(res.frontThetaXDeg).toBeCloseTo(-6.7746, 3);
    expect(res.rearThetaXDeg).toBeCloseTo(4.9519, 3);
    expect(res.frontAxleYWorldM).toBeCloseTo(0.39, 5);
    expect(res.rearAxleYWorldM).toBeCloseTo(0.39, 5);
    expect(res.deltaWheelbaseM).toBeCloseTo(0.021182, 4);
  });

  it('maintains < 0.01 mm ground contact error across full suspension travel [-0.11, +0.03]', () => {
    for (const drop of [-0.11, -0.08, -0.055, -0.02, 0.0, 0.015, 0.03]) {
      const res = solveSwingarmCompensation(drop);
      expect(res.contactErrorMm).toBeLessThan(0.01);
      expect(res.frontAxleYWorldM).toBeCloseTo(0.39, 5);
      expect(res.rearAxleYWorldM).toBeCloseTo(0.39, 5);
    }
  });
});

describe('T1 Four-Bar Articulated Saddle Linkage', () => {
  it('closes the YZ four-bar loop with < 0.001 mm error across alpha in [0, 1]', () => {
    for (let i = 0; i <= 20; i++) {
      const alpha = i / 20;
      const res = solveFourBarSaddle(alpha);
      expect(res.loopClosureErrorMm).toBeLessThan(0.001);
    }
  });

  it('hits exact +22.000 deg world forward pitch in Pursuit (alpha = 1)', () => {
    const pursuit = solveFourBarSaddle(1);
    expect(pursuit.worldCouplerPitchDeg).toBeCloseTo(22.0, 3);
    expect(pursuit.linkFrontDeg).toBeCloseTo(78.7486, 2);
    expect(pursuit.saddleCradleDeg).toBeCloseTo(-56.7486, 2);
    expect(pursuit.linkRearDeg).toBeCloseTo(55.3456, 2);
  });
});

describe('Two-Point Hydraulic Actuator Stroke Compliance (stroke <= 0.75 * barrelLength)', () => {
  it('keeps front coil-overs and rear monoshock compliant across Cruise, Pursuit, Bump & Rebound', () => {
    const fSpec = TRANSFORMATION_SPEC.hydraulic_actuators.front_coilover_L;
    const rSpec = TRANSFORMATION_SPEC.hydraulic_actuators.rear_monoshock;

    for (const drop of [0.0, -0.055, -0.11, 0.03]) {
      const comp = solveSwingarmCompensation(drop);
      const pts = computeShockAnchorEndpoints(drop, comp.frontThetaXDeg, comp.rearThetaXDeg);

      const frontHyd = solveTwoPointHydraulic(
        pts.frontUpperL,
        pts.frontLowerL,
        fSpec.barrel_length_m,
        fSpec.length_full_bump_m,
      );
      expect(frontHyd.compliant).toBe(true);
      expect(frontHyd.strokeRatio).toBeLessThanOrEqual(0.75);
      expect(Math.hypot(...frontHyd.quaternion)).toBeCloseTo(1.0, 5);

      const rearHyd = solveTwoPointHydraulic(
        pts.rearUpper,
        pts.rearLower,
        rSpec.barrel_length_m,
        rSpec.length_full_bump_m,
      );
      expect(rearHyd.compliant).toBe(true);
      expect(rearHyd.strokeRatio).toBeLessThanOrEqual(0.75);
      expect(Math.hypot(...rearHyd.quaternion)).toBeCloseTo(1.0, 5);
    }
  });

  it('keeps telescoping front & rear spine hydraulic cylinders well under 75% stroke ratio', () => {
    // Front spine: max stroke 0.14 m on 0.34 m barrel -> 41.2%
    const frontMax = solveTwoPointHydraulic([0.085, 0.56, 0.02], [0.085, 0.56, 0.58], 0.34, 0.42);
    expect(frontMax.compliant).toBe(true);
    expect(frontMax.strokeRatio).toBeLessThan(0.5);

    // Rear spine: max stroke 0.10 m on 0.25 m barrel -> 40.0%
    const rearMax = solveTwoPointHydraulic([0, 0.52, -0.06], [0, 0.52, -0.49], 0.25, 0.33);
    expect(rearMax.compliant).toBe(true);
    expect(rearMax.strokeRatio).toBeLessThan(0.5);
  });

  it('clamps non-continuous joints strictly and leaves wheel spin axles continuous', () => {
    expect(clampJointValue('JNT_FRONT_STEER', 99)).toBe(28);
    expect(clampJointValue('JNT_FRONT_STEER', -99)).toBe(-28);
    expect(clampJointValue('JNT_FRONT_WHEEL_SPIN', 1440)).toBe(1440);
    expect(DATUMS_SPEC.baseline_dimensions.tire_radius).toBe(0.39);
  });
});
