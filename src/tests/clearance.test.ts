import { describe, expect, it } from 'vitest';
import { getModeTargetPose, TRANSFORMATION_SPEC } from '../core/spec-loader';
import type { ModeId } from '../core/types';
import { evaluatePoseClearances, evaluateTransitionPose } from '../transformation/choreographer';
import {
  createInitialTransformationState,
  enforceInterlocks,
  requestModeTransition,
  stepTransformation,
} from '../transformation/state-machine';

const ALL_MODES: ModeId[] = ['cruise', 'pursuit', 'combat', 'crab_strafe'];
const CHECKPOINTS = TRANSFORMATION_SPEC.test_checkpoints; // [0.0, 0.1, 0.25, 0.4, 0.5, 0.65, 0.75, 0.9, 1.0]

describe('Choreographed Transitions — Zero Interlock Violations & Positive Clearances', () => {
  for (const from of ALL_MODES) {
    for (const to of ALL_MODES) {
      if (from === to) continue;

      it(`${from} -> ${to} passes all 7 interlocks and 14 collision pairs across all 9 checkpoints`, () => {
        let prevPose = getModeTargetPose(from);

        for (const t of CHECKPOINTS) {
          const frame = evaluateTransitionPose(from, to, t);
          const guarded = enforceInterlocks(prevPose, frame.pose, {
            activeMode: frame.legFrom,
            targetMode: frame.legTo,
            vehicleSpeedMs: 0,
            isTransitioning: t > 0 && t < 1,
          });

          expect(guarded.status.severity).toBe('CLEAR');
          expect(guarded.status.activeGuards).toEqual([]);

          const clearance = evaluatePoseClearances(guarded.pose, 0, 0);
          expect(clearance.failingPairs).toEqual([]);
          expect(clearance.minMarginMm).toBeGreaterThan(0);

          prevPose = guarded.pose;
        }
      });
    }
  }
});

describe('Hard Runtime PLC Interlock Guards (Out-of-Order Command Rejection)', () => {
  it('ILK_WEAPONS_BAY clamps cannon rails to 0 when bay doors are < 85% open', () => {
    const cruise = getModeTargetPose('cruise');
    const badCmd = {
      ...cruise,
      JNT_BAY_DOOR_L: 40, // 55.6% < 85%
      JNT_BAY_DOOR_R: 40,
      JNT_CANNON_RAIL_L: 0.18,
      JNT_CANNON_RAIL_R: 0.18,
    };
    const res = enforceInterlocks(cruise, badCmd);
    expect(res.status.activeGuards).toContain('ILK_WEAPONS_BAY');
    expect(res.pose['JNT_CANNON_RAIL_L']).toBe(0);
    expect(res.pose['JNT_CANNON_RAIL_R']).toBe(0);
  });

  it('ILK_CANNON_GIMBAL locks yaw/pitch/recoil to 0 when cannon rails are < 95% extended', () => {
    const combat = getModeTargetPose('combat');
    const badCmd = {
      ...combat,
      JNT_CANNON_RAIL_L: 0.12,
      JNT_CANNON_RAIL_R: 0.12,
      JNT_CANNON_YAW_L: 10,
      JNT_CANNON_PITCH_L: 8,
    };
    const res = enforceInterlocks(combat, badCmd);
    expect(res.status.activeGuards).toContain('ILK_CANNON_GIMBAL');
    expect(res.pose['JNT_CANNON_YAW_L']).toBe(0);
    expect(res.pose['JNT_CANNON_PITCH_L']).toBe(0);
  });

  it('ILK_HUB_PIVOT_CLEARANCE locks 90-deg hub pivots to 0 if spine is retracted or steering is non-zero', () => {
    const cruise = getModeTargetPose('cruise');
    const badSpine = {
      ...cruise,
      JNT_SPINE_FRONT_EXTEND: 0.04,
      JNT_SPINE_REAR_EXTEND: -0.04,
      JNT_FRONT_HUB_PIVOT: 45,
      JNT_REAR_HUB_PIVOT: 45,
    };
    const r1 = enforceInterlocks(cruise, badSpine);
    expect(r1.status.activeGuards).toContain('ILK_HUB_PIVOT_CLEARANCE');
    expect(r1.pose['JNT_FRONT_HUB_PIVOT']).toBe(0);
    expect(r1.pose['JNT_REAR_HUB_PIVOT']).toBe(0);

    const badSteer = {
      ...cruise,
      JNT_SPINE_FRONT_EXTEND: 0.1,
      JNT_SPINE_REAR_EXTEND: -0.1,
      JNT_FRONT_STEER: 12,
      JNT_FRONT_HUB_PIVOT: 30,
      JNT_REAR_HUB_PIVOT: 30,
    };
    const r2 = enforceInterlocks(cruise, badSteer);
    expect(r2.status.activeGuards).toContain('ILK_HUB_PIVOT_CLEARANCE');
    expect(r2.pose['JNT_FRONT_HUB_PIVOT']).toBe(0);
  });

  it('ILK_THRUSTER_CLEARANCE blocks thruster petals if rear spine > -0.085 m', () => {
    const cruise = getModeTargetPose('cruise');
    const badCmd = {
      ...cruise,
      JNT_SPINE_REAR_EXTEND: -0.02,
      JNT_THRUSTER_PETAL_0: 24,
      JNT_THRUSTER_PETAL_3: 24,
    };
    const res = enforceInterlocks(cruise, badCmd);
    expect(res.status.activeGuards).toContain('ILK_THRUSTER_CLEARANCE');
    expect(res.pose['JNT_THRUSTER_PETAL_0']).toBe(0);
  });

  it('ILK_GRAPPLE_COWL blocks grapple elevation when dorsal hatch < 80% open', () => {
    const cruise = getModeTargetPose('cruise');
    const badCmd = {
      ...cruise,
      JNT_GRAPPLE_HATCH: 30,
      JNT_GRAPPLE_ELEVATE: 0.06,
    };
    const res = enforceInterlocks(cruise, badCmd);
    expect(res.status.activeGuards).toContain('ILK_GRAPPLE_COWL');
    expect(res.pose['JNT_GRAPPLE_ELEVATE']).toBe(0);
  });

  it('blocks entering crab_strafe above 2.0 m/s forward speed', () => {
    const s0 = createInitialTransformationState('cruise');
    const blocked = requestModeTransition(s0, 'crab_strafe', 12.5);
    expect(blocked.isTransitioning).toBe(false);
    expect(blocked.interlockStatus.severity).toBe('BLOCKED');
    expect(blocked.interlockStatus.code).toBe('BLOCKED_SPEED_CRAB');
  });
});

describe('Mid-Transition Interruption Redirects (INT_01, INT_02, INT_03)', () => {
  const interruptions: Array<{ id: string; startTo: ModeId; stopAt: number; redirectTo: ModeId }> =
    [
      { id: 'INT_01', startTo: 'combat', stopAt: 0.6, redirectTo: 'crab_strafe' },
      { id: 'INT_02', startTo: 'crab_strafe', stopAt: 0.72, redirectTo: 'pursuit' },
      { id: 'INT_03', startTo: 'pursuit', stopAt: 0.85, redirectTo: 'combat' },
    ];

  it.each(interruptions)(
    '$id safely redirects mid-flight (cruise -> $startTo @ $stopAt -> $redirectTo) with zero violations',
    ({ startTo, stopAt, redirectTo }) => {
      let state = requestModeTransition(createInitialTransformationState('cruise'), startTo, 0);
      let pose = getModeTargetPose('cruise');

      // Advance until stopAt
      while (state.isTransitioning && state.progress < stopAt) {
        const step = stepTransformation(state, pose, 0.05, 0);
        state = step.state;
        pose = step.pose;
      }

      // Interrupt and redirect to a conflicting target mode
      state = requestModeTransition(state, redirectTo, 0);
      expect(state.isTransitioning).toBe(true);
      expect(state.legTo).toBe('cruise'); // Must stow back to cruise first!

      // Run to completion
      let safetyTicks = 0;
      while (state.isTransitioning && safetyTicks < 500) {
        const step = stepTransformation(state, pose, 0.05, 0);
        state = step.state;
        pose = step.pose;
        const clearance = evaluatePoseClearances(pose, 0, 0);
        expect(clearance.failingPairs).toEqual([]);
        safetyTicks++;
      }

      expect(state.isTransitioning).toBe(false);
      expect(state.currentMode).toBe(redirectTo);
    },
  );
});

describe('R7 Runtime Remediation Regressions', () => {
  it('R7 P0-3: dynamic brake dive heave in Cruise does not falsely trigger ILK_PURSUIT_SADDLE', () => {
    const cruise = getModeTargetPose('cruise');
    const brakedCmd = {
      ...cruise,
      JNT_CHASSIS_ROOT: -0.022, // dynamic front brake dive heave
    };
    const res = enforceInterlocks(cruise, brakedCmd, {
      activeMode: 'cruise',
      targetMode: 'cruise',
      allowDynamicSuspensionHeave: true,
    });
    expect(res.status.severity).toBe('CLEAR');
    expect(res.pose['JNT_CHASSIS_ROOT']).toBeCloseTo(-0.022, 5);
  });

  it('R7 P1-1: reverse stow interlock prevents closing bay doors below 85% while cannons remain extended', () => {
    const combat = getModeTargetPose('combat');
    const unsafeClose = {
      ...combat,
      JNT_BAY_DOOR_L: 20, // trying to slam door shut while cannon still at 0.22 m
      JNT_BAY_DOOR_R: 20,
    };
    const res = enforceInterlocks(combat, unsafeClose, {
      activeMode: 'combat',
      targetMode: 'cruise',
    });
    expect(res.status.activeGuards).toContain('ILK_WEAPONS_BAY');
    expect(res.pose['JNT_BAY_DOOR_L']).toBeGreaterThanOrEqual(72 * 0.85 - 1e-3);
  });

  it('R7 P1-2: initial Cruise state starts at progress 0 so manual scrubber drags cleanly 0% -> 100%', () => {
    const init = createInitialTransformationState('cruise');
    expect(init.progress).toBe(0);
    expect(init.legProgress).toBe(0);
  });
});
