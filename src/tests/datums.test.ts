import { describe, expect, it } from 'vitest';
import armorManifest from '../../public/models/armor_aero.manifest.json';
import chassisManifest from '../../public/models/chassis.manifest.json';
import ergonomicsManifest from '../../public/models/ergonomics.manifest.json';
import frontManifest from '../../public/models/front_assembly.manifest.json';
import rearManifest from '../../public/models/rear_powertrain.manifest.json';
import weaponsManifest from '../../public/models/weapons.manifest.json';
import { DATUMS_SPEC, TRANSFORMATION_SPEC } from '../core/spec-loader';
import type { PartId } from '../core/types';

interface ManifestJoint {
  world_pos_gltf: number[];
  parent: string | null;
}

interface PartManifest {
  part_id: string;
  total_tris: number;
  aabb_gltf: {
    min: number[];
    max: number[];
  };
  joints: Record<string, ManifestJoint>;
  datums: Record<string, number[]>;
}

const MANIFESTS: Record<PartId, PartManifest> = {
  chassis: chassisManifest as unknown as PartManifest,
  front_assembly: frontManifest as unknown as PartManifest,
  rear_powertrain: rearManifest as unknown as PartManifest,
  ergonomics: ergonomicsManifest as unknown as PartManifest,
  armor_aero: armorManifest as unknown as PartManifest,
  weapons: weaponsManifest as unknown as PartManifest,
};

const PART_IDS: PartId[] = [
  'chassis',
  'front_assembly',
  'rear_powertrain',
  'ergonomics',
  'armor_aero',
  'weapons',
];

describe('Master Datum & Joint Spec Integrity', () => {
  it('defines all 62 canonical joints with an acyclic tree rooted at JNT_CHASSIS_ROOT', () => {
    const joints = TRANSFORMATION_SPEC.joints;
    const names = Object.keys(joints);
    expect(names.length).toBe(62);
    expect(joints['JNT_CHASSIS_ROOT']?.parent).toBeNull();

    for (const name of names) {
      const visited = new Set<string>();
      let cur: string | null = name;
      while (cur !== null) {
        expect(visited.has(cur)).toBe(false);
        visited.add(cur);
        const j: (typeof joints)[string] | undefined = joints[cur];
        expect(j).toBeDefined();
        cur = j.parent;
      }
      expect(visited.has('JNT_CHASSIS_ROOT')).toBe(true);
    }
  });

  it('enforces exact 24.000 deg front steering rake in datums.json', () => {
    const top = DATUMS_SPEC.datums['DATUM_STEERING_HEAD_TOP'];
    const bot = DATUMS_SPEC.datums['DATUM_STEERING_HEAD_BOT'];
    const dy = top[1] - bot[1];
    const dz = bot[2] - top[2];
    const rakeDeg = (Math.atan2(dz, dy) * 180) / Math.PI;
    expect(rakeDeg).toBeCloseTo(24.0, 2);
  });
});

describe('Exported Blender Manifests Alignment (<= 1.0 mm tolerance)', () => {
  it('exports all 6 part manifests with non-empty geometry', () => {
    for (const pid of PART_IDS) {
      expect(MANIFESTS[pid].total_tris).toBeGreaterThan(500);
    }
  });

  it('matches every single one of the 62 JNT_* pivots within <= 1.0 mm of specs/transformation.json', () => {
    const exportedJoints: Record<string, number[]> = {};
    for (const pid of PART_IDS) {
      for (const [jname, jdata] of Object.entries(MANIFESTS[pid].joints)) {
        exportedJoints[jname] = jdata.world_pos_gltf;
      }
    }

    const errors: string[] = [];
    for (const [jname, jspec] of Object.entries(TRANSFORMATION_SPEC.joints)) {
      const actual = exportedJoints[jname];
      if (!actual) {
        errors.push(`MISSING ${jname} (owner=${jspec.part})`);
        continue;
      }
      const exp = jspec.world_pos_gltf;
      const errMm =
        Math.hypot(actual[0] - exp[0], actual[1] - exp[1], actual[2] - exp[2]) * 1000;
      if (errMm > 1.0) {
        errors.push(`${jname}: err=${errMm.toFixed(3)} mm (expected=${exp}, actual=${actual})`);
      }
    }
    expect(errors).toEqual([]);
  });

  it('grounds both oversized tires at y = 0.000 +- 0.002 m and keeps belly pan >= 0.188 m', () => {
    expect(Math.abs(MANIFESTS.front_assembly.aabb_gltf.min[1])).toBeLessThanOrEqual(0.002);
    expect(Math.abs(MANIFESTS.rear_powertrain.aabb_gltf.min[1])).toBeLessThanOrEqual(0.002);
    expect(MANIFESTS.chassis.aabb_gltf.min[1]).toBeGreaterThanOrEqual(0.188);
  });
});
