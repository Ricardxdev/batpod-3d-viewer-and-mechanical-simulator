import datumsRaw from '@specs/datums.json';
import transformationRaw from '@specs/transformation.json';
import { assetUrl } from './assets';
import type {
  CameraPresetId,
  CameraPresetSpec,
  DatumsSpec,
  JointPoseMap,
  JointSpec,
  ModeId,
  PartId,
  TransformationSpec,
  TransitionSpec,
} from './types';

export const DATUMS_SPEC: DatumsSpec = datumsRaw as unknown as DatumsSpec;
export const TRANSFORMATION_SPEC: TransformationSpec =
  transformationRaw as unknown as TransformationSpec;

export const ALL_MODE_IDS: readonly ModeId[] = [
  'cruise',
  'pursuit',
  'combat',
  'crab_strafe',
] as const;

export const ALL_PART_IDS: readonly PartId[] = [
  'chassis',
  'front_assembly',
  'rear_powertrain',
  'ergonomics',
  'armor_aero',
  'weapons',
] as const;

export const ALL_CAMERA_PRESET_IDS: readonly CameraPresetId[] = [
  'hero_orbit',
  'low_wheel',
  'chase_sim',
  'cockpit_hud',
  'weapons_close',
] as const;

export const PART_LABELS: Readonly<Record<PartId, string>> = {
  chassis: 'Chassis & Spine',
  front_assembly: 'Front Fork & Hub',
  rear_powertrain: 'Rear & Turbine',
  ergonomics: 'Ergonomics & Saddle',
  armor_aero: 'Armor & Active Aero',
  weapons: 'Weapons & Grapple',
};

export const PART_MODEL_URLS: Readonly<Record<PartId, string>> = {
  chassis: assetUrl('/models/chassis.glb'),
  front_assembly: assetUrl('/models/front_assembly.glb'),
  rear_powertrain: assetUrl('/models/rear_powertrain.glb'),
  ergonomics: assetUrl('/models/ergonomics.glb'),
  armor_aero: assetUrl('/models/armor_aero.glb'),
  weapons: assetUrl('/models/weapons.glb'),
};

export const ALL_JOINT_IDS: readonly string[] = Object.keys(TRANSFORMATION_SPEC.joints);

export function getJointSpec(jointId: string): JointSpec | undefined {
  return TRANSFORMATION_SPEC.joints[jointId];
}

export function getModeTargetPose(mode: ModeId): JointPoseMap {
  const pose: JointPoseMap = {};
  for (const jointId of ALL_JOINT_IDS) {
    const spec = TRANSFORMATION_SPEC.joints[jointId];
    pose[jointId] = spec.targets[mode];
  }
  return pose;
}

export function getTransitionKey(from: ModeId, to: ModeId): string {
  return `${from}_to_${to}`;
}

export function getCanonicalTransition(from: ModeId, to: ModeId): TransitionSpec | undefined {
  return TRANSFORMATION_SPEC.transitions[getTransitionKey(from, to)];
}

export function getCameraPresetSpec(id: CameraPresetId): CameraPresetSpec {
  return TRANSFORMATION_SPEC.camera_presets[id];
}

export function getModeDurationSec(from: ModeId, to: ModeId): number {
  const key = getTransitionKey(from, to);
  const entry = TRANSFORMATION_SPEC.mode_durations_sec[key];
  if (typeof entry === 'number' && Number.isFinite(entry) && entry > 0) {
    return entry;
  }
  const direct = getCanonicalTransition(from, to);
  if (direct) return direct.duration_s;
  return 2.8;
}
