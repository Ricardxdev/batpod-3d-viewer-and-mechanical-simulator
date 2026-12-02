import { create } from 'zustand';
import { clamp01, solveSwingarmCompensation } from '../core/kinematics';
import { getModeTargetPose } from '../core/spec-loader';
import type {
  CameraPresetId,
  FinishId,
  FooterTabId,
  JointPoseMap,
  ModeId,
  PartId,
  SimInputState,
  SimPhysicsState,
  StudioTheme,
  TelemetrySnapshot,
  TransformationState,
} from '../core/types';
import { sharedAudioEngine } from '../transformation/audio-vfx';
import {
  createInitialTransformationState,
  enforceInterlocks,
  requestModeTransition,
  scrubTransformation,
  stepTransformation,
} from '../transformation/state-machine';
import {
  createInitialSimInput,
  createInitialSimPhysics,
  stepSimPhysics,
  triggerCannonRecoil,
} from './physics';
import { computeTelemetrySnapshot } from './telemetry';

export interface BatpodStoreState {
  // Core simulation & kinematic state
  transform: TransformationState;
  lastScrubTarget: ModeId;
  pose: JointPoseMap;
  physics: SimPhysicsState;
  input: SimInputState;
  telemetry: TelemetrySnapshot;

  // Viewer / Configurator / Inspector / UI state (batman.mp4 Wayne Enterprises inspired)
  finish: FinishId;
  studioTheme: StudioTheme;
  activeFooterTab: FooterTabId;
  configDrawerOpen: boolean;
  demoTourActive: boolean;
  cameraPreset: CameraPresetId;
  cameraResetNonce: number;
  explodedAmount: number;
  xrayMode: boolean;
  isolatedPart: PartId | null;
  selectedPart: PartId | null;
  hoveredPart: PartId | null;
  audioMuted: boolean;
  hudHidden: boolean;
  rightPanelOpen: boolean;
  leftHelpOpen: boolean;

  // Actions
  selectMode: (mode: ModeId) => void;
  setScrubProgress: (t: number) => void;
  togglePlayPause: () => void;
  reverseActiveTransition: () => void;
  setFinish: (finish: FinishId) => void;
  setStudioTheme: (theme: StudioTheme) => void;
  toggleStudioTheme: () => void;
  setActiveFooterTab: (tab: FooterTabId) => void;
  setConfigDrawerOpen: (open: boolean) => void;
  toggleDemoTour: () => void;
  setCameraPreset: (preset: CameraPresetId) => void;
  resetCamera: () => void;
  setExplodedAmount: (amount: number) => void;
  toggleExplodedView: () => void;
  toggleXrayMode: () => void;
  setIsolatedPart: (part: PartId | null) => void;
  setSelectedPart: (part: PartId | null) => void;
  setHoveredPart: (part: PartId | null) => void;
  toggleAudioMuted: () => void;
  toggleHudHidden: () => void;
  setRightPanelOpen: (open: boolean) => void;
  setLeftHelpOpen: (open: boolean) => void;
  setInputPartial: (partial: Partial<SimInputState>) => void;
  fireCannons: () => void;
  resetSimulation: () => void;
  tick: (dt: number) => void;
}

const initialTransform = createInitialTransformationState('cruise');
const initialPose = getModeTargetPose('cruise');
const initialPhysics = createInitialSimPhysics();
const initialInput = createInitialSimInput();
const initialTelemetry = computeTelemetrySnapshot(
  initialPose,
  initialPhysics,
  initialTransform,
  0,
);

let uiSyncAccumulator = 0;
let demoTourTimerS = 0;
const DEMO_SEQUENCE: readonly ModeId[] = ['pursuit', 'combat', 'crab_strafe', 'cruise'];
let demoTourIndex = 0;

export const useBatpodStore = create<BatpodStoreState>((set, get) => ({
  transform: initialTransform,
  lastScrubTarget: 'pursuit',
  pose: initialPose,
  physics: initialPhysics,
  input: initialInput,
  telemetry: initialTelemetry,

  finish: 'stealth_black',
  studioTheme: 'batcave_dark',
  activeFooterTab: 'configure',
  configDrawerOpen: false,
  demoTourActive: false,
  cameraPreset: 'hero_orbit',
  cameraResetNonce: 0,
  explodedAmount: 0,
  xrayMode: false,
  isolatedPart: null,
  selectedPart: null,
  hoveredPart: null,
  audioMuted: true,
  hudHidden: false,
  rightPanelOpen: false,
  leftHelpOpen: false,

  selectMode: (mode) => {
    const state = get();
    const nextTransform = requestModeTransition(
      state.transform,
      mode,
      Math.abs(state.physics.speedMs),
    );

    if (nextTransform.isTransitioning && !state.transform.isTransitioning) {
      sharedAudioEngine.playLockPinRelease();
      if (mode === 'combat') {
        sharedAudioEngine.playServoBayDoor();
      } else if (mode === 'pursuit' || mode === 'crab_strafe') {
        sharedAudioEngine.playHydraulicPressurize();
      }
    }

    set({
      transform: nextTransform,
      lastScrubTarget: mode === 'cruise' ? state.lastScrubTarget : mode,
      explodedAmount: 0,
    });
  },

  setScrubProgress: (t) => {
    const state = get();
    const nextTransform = scrubTransformation(state.transform, t, state.lastScrubTarget);
    const stepRes = stepTransformation(
      nextTransform,
      state.pose,
      0,
      Math.abs(state.physics.speedMs),
    );
    const telemetry = computeTelemetrySnapshot(
      stepRes.pose,
      state.physics,
      stepRes.state,
      stepRes.actuatorVelocitySum,
    );
    set({
      transform: stepRes.state,
      pose: stepRes.pose,
      telemetry,
      demoTourActive: false,
    });
  },

  togglePlayPause: () => {
    const state = get();
    if (!state.transform.isTransitioning) {
      const nextTarget: ModeId =
        state.transform.currentMode === 'cruise' ? state.lastScrubTarget : 'cruise';
      get().selectMode(nextTarget);
      return;
    }
    set({
      transform: {
        ...state.transform,
        isScrubbing: false,
        isPaused: !state.transform.isPaused,
      },
    });
  },

  reverseActiveTransition: () => {
    const state = get();
    if (!state.transform.isTransitioning) {
      const nextTarget: ModeId =
        state.transform.currentMode === 'cruise' ? state.lastScrubTarget : 'cruise';
      get().selectMode(nextTarget);
      return;
    }
    const nextDir: 1 | -1 = state.transform.playDirection === 1 ? -1 : 1;
    set({
      transform: {
        ...state.transform,
        isScrubbing: false,
        isPaused: false,
        playDirection: nextDir,
      },
    });
  },

  setFinish: (finish) => set({ finish }),

  setStudioTheme: (studioTheme) => set({ studioTheme }),

  toggleStudioTheme: () =>
    set((s) => ({
      studioTheme: s.studioTheme === 'studio_light' ? 'batcave_dark' : 'studio_light',
    })),

  setActiveFooterTab: (tab) =>
    set({
      activeFooterTab: tab,
      configDrawerOpen: tab !== 'configure',
      rightPanelOpen: tab !== 'configure',
    }),

  setConfigDrawerOpen: (open) =>
    set((s) => ({
      configDrawerOpen: open,
      rightPanelOpen: open,
      activeFooterTab: open && s.activeFooterTab === 'configure' ? 'performance' : open ? s.activeFooterTab : 'configure',
    })),

  toggleDemoTour: () => {
    const next = !get().demoTourActive;
    demoTourTimerS = 0;
    demoTourIndex = 0;
    set({ demoTourActive: next, explodedAmount: 0 });
    if (next) {
      get().selectMode(DEMO_SEQUENCE[0]);
    }
  },

  setCameraPreset: (preset) =>
    set((s) => ({
      cameraPreset: preset,
      cameraResetNonce: s.cameraResetNonce + 1,
    })),

  resetCamera: () =>
    set((s) => ({
      cameraResetNonce: s.cameraResetNonce + 1,
    })),

  setExplodedAmount: (amount) => set({ explodedAmount: clamp01(amount) }),

  toggleExplodedView: () =>
    set((s) => ({
      explodedAmount: s.explodedAmount > 0.1 ? 0 : 0.85,
      demoTourActive: false,
    })),

  toggleXrayMode: () => set((s) => ({ xrayMode: !s.xrayMode })),

  setIsolatedPart: (part) => set({ isolatedPart: part }),

  setSelectedPart: (part) => set({ selectedPart: part }),

  setHoveredPart: (part) => set({ hoveredPart: part }),

  toggleAudioMuted: () => {
    const nextMuted = !get().audioMuted;
    sharedAudioEngine.setMuted(nextMuted);
    set({ audioMuted: nextMuted });
  },

  toggleHudHidden: () => set((s) => ({ hudHidden: !s.hudHidden })),

  setRightPanelOpen: (open) => set({ rightPanelOpen: open, configDrawerOpen: open }),
  setLeftHelpOpen: (open) => set({ leftHelpOpen: open }),

  setInputPartial: (partial) =>
    set((s) => ({
      input: {
        ...s.input,
        ...partial,
      },
    })),

  fireCannons: () => {
    const state = get();
    const res = triggerCannonRecoil(
      state.physics,
      state.transform.currentMode,
      state.transform.isTransitioning,
    );
    if (res.fired) {
      sharedAudioEngine.playCannonRecoil();
      set({ physics: res.physics });
    }
  },

  resetSimulation: () => {
    const resetPose = getModeTargetPose('cruise');
    const resetTransform = createInitialTransformationState('cruise');
    const resetPhysics = createInitialSimPhysics();
    const resetInput = createInitialSimInput();
    demoTourTimerS = 0;
    set({
      transform: resetTransform,
      pose: resetPose,
      physics: resetPhysics,
      input: resetInput,
      telemetry: computeTelemetrySnapshot(resetPose, resetPhysics, resetTransform, 0),
      explodedAmount: 0,
      isolatedPart: null,
      selectedPart: null,
      demoTourActive: false,
    });
  },

  tick: (dt) => {
    const state = get();

    // Optional automated WayneTech showcase tour cycling cleanly through all 4 modes
    if (state.demoTourActive && !state.transform.isTransitioning) {
      demoTourTimerS += dt;
      if (demoTourTimerS >= 2.2) {
        demoTourTimerS = 0;
        demoTourIndex = (demoTourIndex + 1) % DEMO_SEQUENCE.length;
        get().selectMode(DEMO_SEQUENCE[demoTourIndex]);
        return;
      }
    }

    // 1. Advance transformation FSM & evaluate base interlock-guarded pose
    const stepRes = stepTransformation(
      state.transform,
      state.pose,
      dt,
      Math.abs(state.physics.speedMs),
    );

    // Trigger T3 WebAudio transformation stage foley cues
    if (stepRes.stageChanged) {
      if (stepRes.state.activeStage === 'STAGE_B_REPOSITION') {
        sharedAudioEngine.playHydraulicPressurize();
      } else if (stepRes.state.activeStage === 'STAGE_C_OPEN') {
        if (stepRes.state.legTo === 'combat') {
          sharedAudioEngine.playServoBayDoor();
        } else if (stepRes.state.legTo === 'crab_strafe') {
          sharedAudioEngine.playLockPinRelease();
        }
      } else if (stepRes.state.activeStage === 'STAGE_D_DEPLOY') {
        if (stepRes.state.legTo === 'combat') {
          sharedAudioEngine.playLeadScrewRail();
        } else if (stepRes.state.legTo === 'crab_strafe') {
          sharedAudioEngine.playHubHarmonicPivot();
        } else if (stepRes.state.legTo === 'pursuit') {
          sharedAudioEngine.playServoBayDoor();
        }
      }
    }
    if (stepRes.completed) {
      sharedAudioEngine.playLockPinEngage();
    }

    // 2. Step vehicle physics
    const physRes = stepSimPhysics(
      state.physics,
      state.input,
      stepRes.state.currentMode,
      stepRes.state.isTransitioning,
      stepRes.pose,
      dt,
    );
    if (physRes.airBrakeJustDeployed) {
      sharedAudioEngine.playAirBrakeWhoosh();
    }

    // 3. Overlay live dynamic simulator channels onto base transformation pose
    const composedPose: JointPoseMap = { ...stepRes.pose };
    const phys = physRes.physics;

    // Continuous wheel spin
    composedPose['JNT_FRONT_WHEEL_SPIN'] = phys.frontWheelSpinDeg;
    composedPose['JNT_REAR_WHEEL_SPIN'] = phys.rearWheelSpinDeg;

    // Steering & 1:1 synchronized handlebars
    if (!stepRes.state.isTransitioning) {
      composedPose['JNT_FRONT_STEER'] = phys.steerAngleDeg;
      composedPose['JNT_HANDLEBAR_STEER_L'] = phys.steerAngleDeg;
      composedPose['JNT_HANDLEBAR_STEER_R'] = phys.steerAngleDeg;
    }

    // Dynamic suspension bump + dive/squat on top of static Pursuit ride-height compensation
    const staticChassisY = stepRes.pose['JNT_CHASSIS_ROOT'] ?? 0;
    const totalChassisY = staticChassisY + phys.chassisDynamicHeaveM;
    const dynComp = solveSwingarmCompensation(
      totalChassisY,
      -phys.frontDynamicBumpM,
      -phys.rearDynamicBumpM,
    );
    composedPose['JNT_CHASSIS_ROOT'] = totalChassisY;
    composedPose['JNT_FRONT_SWINGARM'] = dynComp.frontThetaXDeg;
    composedPose['JNT_REAR_SWINGARM'] = dynComp.rearThetaXDeg;

    // Dynamic air-brake aero flaps when settled
    if (!stepRes.state.isTransitioning) {
      composedPose['JNT_AERO_FLAP_L'] = phys.airBrakeFlapDeg;
      composedPose['JNT_AERO_FLAP_R'] = phys.airBrakeFlapDeg;
    }

    // Combat weapons gimbal, optics turret & recoil sleeves
    if (stepRes.state.currentMode === 'combat' && !stepRes.state.isTransitioning) {
      composedPose['JNT_CANNON_YAW_L'] = phys.cannonYawLDeg;
      composedPose['JNT_CANNON_YAW_R'] = phys.cannonYawRDeg;
      composedPose['JNT_CANNON_PITCH_L'] = phys.cannonPitchLDeg;
      composedPose['JNT_CANNON_PITCH_R'] = phys.cannonPitchRDeg;
      composedPose['JNT_CANNON_RECOIL_L'] = phys.cannonRecoilL;
      composedPose['JNT_CANNON_RECOIL_R'] = phys.cannonRecoilR;
      composedPose['JNT_OPTICS_TURRET_YAW'] = phys.opticsTurretYawDeg;
    }

    // Final hard runtime PLC interlock enforcement (exempts dynamic dive/bump heave from ILK_PURSUIT_SADDLE)
    const finalGuarded = enforceInterlocks(state.pose, composedPose, {
      activeMode: stepRes.state.currentMode,
      targetMode: stepRes.state.targetMode,
      vehicleSpeedMs: Math.abs(phys.speedMs),
      isTransitioning: stepRes.state.isTransitioning,
      allowDynamicSuspensionHeave: true,
    });

    const resolvedTransform: TransformationState = {
      ...stepRes.state,
      interlockStatus:
        stepRes.state.interlockStatus.severity === 'BLOCKED'
          ? stepRes.state.interlockStatus
          : finalGuarded.status,
    };

    // Update continuous WebAudio turbine loop
    const thrusterOpenRatio = (finalGuarded.pose['JNT_THRUSTER_PETAL_0'] ?? 0) / 24.0;
    sharedAudioEngine.updateTurbineLoop(phys.turbineRpm, thrusterOpenRatio);

    // R7 P0-2 FIX: Persist transform, pose & physics in-place EVERY 60 FPS frame so transitions
    // advance smoothly at exact T3 durations (2.2s/2.4s/2.8s) with zero 20 Hz stair-step stall!
    const prevTransform = state.transform;
    state.transform = resolvedTransform;
    state.pose = finalGuarded.pose;
    state.physics = phys;

    uiSyncAccumulator += dt;
    const stateChanged =
      stepRes.stageChanged ||
      stepRes.completed ||
      resolvedTransform.isTransitioning !== prevTransform.isTransitioning ||
      resolvedTransform.interlockStatus.code !== prevTransform.interlockStatus.code;

    if (stateChanged || uiSyncAccumulator >= 0.05) {
      uiSyncAccumulator = 0;
      const telemetry = computeTelemetrySnapshot(
        finalGuarded.pose,
        phys,
        resolvedTransform,
        stepRes.actuatorVelocitySum,
      );
      set({
        transform: resolvedTransform,
        pose: finalGuarded.pose,
        physics: phys,
        telemetry,
      });
    }
  },
}));
