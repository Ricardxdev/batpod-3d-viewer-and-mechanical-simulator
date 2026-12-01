import React, { Component, Suspense, useEffect, useMemo, useRef } from 'react';
import { useFrame, type ThreeEvent } from '@react-three/fiber';
import { Html, useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import { FINISH_PRESETS } from '../core/finishes';
import { clamp, clampJointValue, lerp } from '../core/kinematics';
import {
  ALL_PART_IDS,
  DATUMS_SPEC,
  PART_LABELS,
  PART_MODEL_URLS,
  TRANSFORMATION_SPEC,
} from '../core/spec-loader';
import type { FinishId, PartId } from '../core/types';
import { useBatpodStore } from '../simulation/store';
import {
  applyEmissiveMaterials,
  evaluateEmissiveStates,
  type EmissiveMaterialName,
} from '../transformation/audio-vfx';
import { InspectorOverlay, type CachedJointNode } from './InspectorOverlay';

const DEG_TO_RAD = Math.PI / 180;

const EXPLODE_OFFSETS: Readonly<Record<PartId, readonly [number, number, number]>> = {
  chassis: [0, 0, 0],
  front_assembly: [0, 0.02, 0.72],
  rear_powertrain: [0, 0.02, -0.72],
  ergonomics: [0, 0.56, -0.36],
  armor_aero: [0, 0.36, 0.14],
  weapons: [0, 0.74, 0.42],
};

const TWO_POINT_SHOCK_PAIRS: readonly (readonly [string, string])[] = [
  ['JNT_FRONT_SHOCK_UPPER_L', 'JNT_FRONT_SHOCK_LOWER_L'],
  ['JNT_FRONT_SHOCK_LOWER_L', 'JNT_FRONT_SHOCK_UPPER_L'],
  ['JNT_FRONT_SHOCK_UPPER_R', 'JNT_FRONT_SHOCK_LOWER_R'],
  ['JNT_FRONT_SHOCK_LOWER_R', 'JNT_FRONT_SHOCK_UPPER_R'],
  ['JNT_REAR_SHOCK_UPPER', 'JNT_REAR_SHOCK_LOWER'],
  ['JNT_REAR_SHOCK_LOWER', 'JNT_REAR_SHOCK_UPPER'],
];

const EMISSIVE_NAMES: readonly EmissiveMaterialName[] = [
  'MAT_EMISSIVE_CYAN',
  'MAT_EMISSIVE_AMBER',
  'MAT_EMISSIVE_HEADLIGHT',
  'MAT_EMISSIVE_TAIL',
];

function matchEmissiveName(matName: string): EmissiveMaterialName | null {
  for (const key of EMISSIVE_NAMES) {
    if (matName === key || matName.startsWith(`${key}.`)) {
      return key;
    }
  }
  return null;
}

// =============================================================================
// Resilient ErrorBoundary + Wireframe Envelope Fallback for each .glb part
// =============================================================================

interface PartFallbackProps {
  readonly partId: PartId;
  readonly statusLabel: string;
}

function PartEnvelopeFallback({ partId, statusLabel }: PartFallbackProps) {
  const env = DATUMS_SPEC.part_envelopes_cruise[partId];
  const sx = Math.max(0.1, env.max[0] - env.min[0]);
  const sy = Math.max(0.1, env.max[1] - env.min[1]);
  const sz = Math.max(0.1, env.max[2] - env.min[2]);
  const cx = 0.5 * (env.min[0] + env.max[0]);
  const cy = 0.5 * (env.min[1] + env.max[1]);
  const cz = 0.5 * (env.min[2] + env.max[2]);

  return (
    <group position={[cx, cy, cz]}>
      <mesh>
        <boxGeometry args={[sx, sy, sz]} />
        <meshStandardMaterial
          color="#0a2433"
          emissive="#0ea5e9"
          emissiveIntensity={0.45}
          wireframe
          transparent
          opacity={0.45}
        />
      </mesh>
      <Html center distanceFactor={6} style={{ pointerEvents: 'none' }}>
        <div className="part-fallback-tag">
          <span>{PART_LABELS[partId]}</span>
          <small>{statusLabel}</small>
        </div>
      </Html>
    </group>
  );
}

interface PartBoundaryProps {
  readonly partId: PartId;
  readonly children: React.ReactNode;
}

interface PartBoundaryState {
  readonly hasError: boolean;
}

class PartErrorBoundary extends Component<PartBoundaryProps, PartBoundaryState> {
  public constructor(props: PartBoundaryProps) {
    super(props);
    this.state = { hasError: false };
  }

  public static getDerivedStateFromError(): PartBoundaryState {
    return { hasError: true };
  }

  public override componentDidCatch(): void {
    // Gracefully show wireframe envelope fallback when a .glb is not yet compiled
  }

  public override render(): React.ReactNode {
    if (this.state.hasError) {
      return <PartEnvelopeFallback partId={this.props.partId} statusLabel="AWAITING GLB" />;
    }
    return this.props.children;
  }
}

// =============================================================================
// Loaded GLB Sub-Assembly Component
// =============================================================================

interface LoadedPartSceneProps {
  readonly partId: PartId;
  readonly registryRef: React.MutableRefObject<Map<string, CachedJointNode>>;
  readonly emissiveBucketsRef: React.MutableRefObject<
    Map<EmissiveMaterialName, THREE.MeshStandardMaterial[]>
  >;
  readonly finish: FinishId;
  readonly xrayMode: boolean;
  readonly isolatedPart: PartId | null;
  readonly selectedPart: PartId | null;
}

function LoadedPartScene({
  partId,
  registryRef,
  emissiveBucketsRef,
  finish,
  xrayMode,
  isolatedPart,
  selectedPart,
}: LoadedPartSceneProps) {
  const url = PART_MODEL_URLS[partId];
  const gltf = useGLTF(url);

  // Clone scene graph once per mount so multi-mount / StrictMode never corrupts cached GLTF scenes
  const sceneClone = useMemo(() => gltf.scene.clone(true), [gltf.scene]);

  // Original material backup (deduplicated per unique material!) for instant X-ray / finish / isolation
  const originalMaterialsRef = useRef<Map<THREE.Mesh, THREE.Material | THREE.Material[]>>(
    new Map(),
  );
  const uniqueClonedMatsRef = useRef<Set<THREE.Material>>(new Set());
  const finishMaterialsRef = useRef<{
    armor: THREE.MeshStandardMaterial[];
    carbon: THREE.MeshStandardMaterial[];
  }>({ armor: [], carbon: [] });

  // Shared disposable holographic & ghost materials for this sub-assembly
  const overlayMaterials = useMemo(() => {
    const xrayArmor = new THREE.MeshStandardMaterial({
      color: new THREE.Color('#0c4a6e'),
      emissive: new THREE.Color('#00d8ff'),
      emissiveIntensity: 0.85,
      wireframe: true,
      transparent: true,
      opacity: 0.34,
      depthWrite: false,
      roughness: 0.2,
      metalness: 0.1,
    });
    const xrayFrame = new THREE.MeshStandardMaterial({
      color: new THREE.Color('#1e293b'),
      emissive: new THREE.Color('#38bdf8'),
      emissiveIntensity: 0.28,
      transparent: true,
      opacity: 0.72,
      roughness: 0.35,
      metalness: 0.85,
    });
    const ghostDim = new THREE.MeshStandardMaterial({
      color: new THREE.Color('#0f172a'),
      transparent: true,
      opacity: 0.14,
      depthWrite: false,
      roughness: 0.8,
      metalness: 0.2,
    });
    return { xrayArmor, xrayFrame, ghostDim };
  }, []);

  useEffect(() => {
    return () => {
      overlayMaterials.xrayArmor.dispose();
      overlayMaterials.xrayFrame.dispose();
      overlayMaterials.ghostDim.dispose();
    };
  }, [overlayMaterials]);

  // Index all JNT_* pivot nodes and emissive materials once when sceneClone mounts
  useEffect(() => {
    sceneClone.updateMatrixWorld(true);
    const registeredJointIds: string[] = [];
    const addedEmissives: Array<{
      key: EmissiveMaterialName;
      mat: THREE.MeshStandardMaterial;
    }> = [];
    const origMap = originalMaterialsRef.current;
    origMap.clear();
    const dedupeBySource = new Map<THREE.Material, THREE.Material>();
    const uniqueSet = new Set<THREE.Material>();
    const finishBuckets = {
      armor: [] as THREE.MeshStandardMaterial[],
      carbon: [] as THREE.MeshStandardMaterial[],
    };

    const getOrCloneMaterial = (src: THREE.Material): THREE.Material => {
      const existing = dedupeBySource.get(src);
      if (existing) return existing;
      const cloned = src.clone();
      dedupeBySource.set(src, cloned);
      uniqueSet.add(cloned);
      if (cloned instanceof THREE.MeshStandardMaterial) {
        const eKey = matchEmissiveName(cloned.name);
        if (eKey) {
          addedEmissives.push({ key: eKey, mat: cloned });
        } else if (cloned.name.includes('MAT_ARMOR_CERAMIC')) {
          finishBuckets.armor.push(cloned);
        } else if (cloned.name.includes('MAT_CARBON_MATTE')) {
          finishBuckets.carbon.push(cloned);
        }
      }
      return cloned;
    };

    const parentWorldQuat = new THREE.Quaternion();
    const invParentQuat = new THREE.Quaternion();
    const localJointNodes = new Map<string, THREE.Object3D>();

    sceneClone.traverse((obj) => {
      if (obj.name.startsWith('JNT_')) {
        localJointNodes.set(obj.name, obj);
      }
      if (obj instanceof THREE.Mesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        obj.userData.partId = partId;

        // Deduplicated clone per unique source material (~18 clones instead of 1,865)
        if (Array.isArray(obj.material)) {
          const clonedArr = obj.material.map((m) => getOrCloneMaterial(m));
          obj.material = clonedArr;
          origMap.set(obj, clonedArr);
        } else if (obj.material) {
          const clonedMat = getOrCloneMaterial(obj.material);
          obj.material = clonedMat;
          origMap.set(obj, clonedMat);
        }
      }
    });
    uniqueClonedMatsRef.current = uniqueSet;
    finishMaterialsRef.current = finishBuckets;

    // Register every JNT_* node with cached rest position, rest quaternion, and parent-frame rest axis/target
    for (const [jointId, obj] of localJointNodes.entries()) {
      const spec = TRANSFORMATION_SPEC.joints[jointId];
      const axisVec = spec
        ? new THREE.Vector3(spec.axis[0], spec.axis[1], spec.axis[2]).normalize()
        : new THREE.Vector3(0, 1, 0);

      invParentQuat.identity();
      if (obj.parent) {
        obj.parent.getWorldQuaternion(parentWorldQuat);
        invParentQuat.copy(parentWorldQuat).invert();
        axisVec.applyQuaternion(invParentQuat).normalize();
      }

      // R7 P0-1 FIX: Cache rest target direction in the parent's REST local frame (never re-rotated by current parent quat!)
      let restLocalDirToTarget: THREE.Vector3 | undefined;
      if (spec?.type === 'two_point_track' && spec.track_target) {
        const targetNode = localJointNodes.get(spec.track_target);
        if (targetNode) {
          const pA = new THREE.Vector3();
          const pB = new THREE.Vector3();
          obj.getWorldPosition(pA);
          targetNode.getWorldPosition(pB);
          const dir = pB.sub(pA);
          if (dir.lengthSq() > 1e-10) {
            dir.normalize();
            if (obj.parent) {
              dir.applyQuaternion(invParentQuat).normalize();
            }
            restLocalDirToTarget = dir;
          }
        }
      }

      registryRef.current.set(jointId, {
        jointId,
        partId,
        node: obj,
        restPos: obj.position.clone(),
        restQuat: obj.quaternion.clone(),
        localAxis: axisVec,
        restLocalDirToTarget,
      });
      registeredJointIds.push(jointId);
    }

    // Register cloned emissive materials in shared buckets
    const buckets = emissiveBucketsRef.current;
    for (const { key, mat } of addedEmissives) {
      const list = buckets.get(key) ?? [];
      list.push(mat);
      buckets.set(key, list);
    }

    return () => {
      for (const jId of registeredJointIds) {
        if (registryRef.current.get(jId)?.partId === partId) {
          registryRef.current.delete(jId);
        }
      }
      for (const { key, mat } of addedEmissives) {
        const list = buckets.get(key);
        if (list) {
          const idx = list.indexOf(mat);
          if (idx >= 0) list.splice(idx, 1);
        }
      }
      // Restore mesh material slots cleanly before disposing clones (StrictMode safe!)
      for (const [mesh, origMat] of origMap.entries()) {
        mesh.material = origMat;
      }
      for (const m of uniqueSet) {
        m.dispose();
      }
      uniqueSet.clear();
      origMap.clear();
    };
  }, [sceneClone, partId, registryRef, emissiveBucketsRef]);

  // Apply live Wayne Enterprises Finish & Trim PBR presets (Stealth Black / Graphite / Titanium Silver / Tactical Slate)
  useEffect(() => {
    const preset = FINISH_PRESETS[finish];
    for (const m of finishMaterialsRef.current.armor) {
      m.color.set(preset.armorColor);
      m.metalness = preset.armorMetalness;
      m.roughness = preset.armorRoughness;
      m.needsUpdate = true;
    }
    for (const m of finishMaterialsRef.current.carbon) {
      m.color.set(preset.carbonColor);
      m.metalness = preset.carbonMetalness;
      m.roughness = preset.carbonRoughness;
      m.needsUpdate = true;
    }
  }, [finish, sceneClone]);

  // Apply X-ray / Part Isolation / Selection visual overrides
  useEffect(() => {
    const isDimmedByIsolation = isolatedPart !== null && isolatedPart !== partId;
    const isArmorShell = partId === 'armor_aero' || partId === 'ergonomics';
    const isHighlighted = selectedPart === partId;

    for (const [mesh, origMat] of originalMaterialsRef.current.entries()) {
      if (isDimmedByIsolation) {
        mesh.material = overlayMaterials.ghostDim;
        mesh.castShadow = false;
      } else if (xrayMode) {
        mesh.material = isArmorShell ? overlayMaterials.xrayArmor : overlayMaterials.xrayFrame;
        mesh.castShadow = !isArmorShell;
      } else {
        mesh.material = origMat;
        mesh.castShadow = true;
        // Subtle highlight rim tint when part is selected in inspector
        const mats = Array.isArray(origMat) ? origMat : [origMat];
        for (const m of mats) {
          if (m instanceof THREE.MeshStandardMaterial && !matchEmissiveName(m.name)) {
            if (isHighlighted) {
              m.emissive.setRGB(0.03, 0.22, 0.34);
              m.emissiveIntensity = 0.55;
            } else {
              m.emissive.setRGB(0, 0, 0);
              m.emissiveIntensity = 0;
            }
          }
        }
      }
    }
  }, [xrayMode, isolatedPart, selectedPart, partId, overlayMaterials]);

  const setSelectedPart = useBatpodStore((s) => s.setSelectedPart);
  const setHoveredPart = useBatpodStore((s) => s.setHoveredPart);

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    const cur = useBatpodStore.getState().selectedPart;
    setSelectedPart(cur === partId ? null : partId);
  };

  const handlePointerOver = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    setHoveredPart(partId);
  };

  const handlePointerOut = () => {
    if (useBatpodStore.getState().hoveredPart === partId) {
      setHoveredPart(null);
    }
  };

  return (
    <primitive
      object={sceneClone}
      onClick={handleClick}
      onPointerOver={handlePointerOver}
      onPointerOut={handlePointerOut}
    />
  );
}

// =============================================================================
// Master Batpod Rig: Loads B1–B6, Drives 62 JNT_* Nodes + 2-Point Hydraulics
// =============================================================================

export function BatbikeRig() {
  const finish = useBatpodStore((s) => s.finish);
  const xrayMode = useBatpodStore((s) => s.xrayMode);
  const isolatedPart = useBatpodStore((s) => s.isolatedPart);
  const selectedPart = useBatpodStore((s) => s.selectedPart);

  const vehicleRootRef = useRef<THREE.Group | null>(null);
  const sprungBodyRef = useRef<THREE.Group | null>(null);
  const partGroupRefs = useRef<Record<PartId, THREE.Group | null>>({
    chassis: null,
    front_assembly: null,
    rear_powertrain: null,
    ergonomics: null,
    armor_aero: null,
    weapons: null,
  });

  const muzzleLightLRef = useRef<THREE.PointLight | null>(null);
  const muzzleLightRRef = useRef<THREE.PointLight | null>(null);

  const registryRef = useRef<Map<string, CachedJointNode>>(new Map());
  const emissiveBucketsRef = useRef<Map<EmissiveMaterialName, THREE.MeshStandardMaterial[]>>(
    new Map(),
  );
  const currentExplodeRef = useRef<number>(0);

  // Zero-allocation reusable math scratch buffers for 60 FPS useFrame
  const scratch = useMemo(
    () => ({
      deltaQuat: new THREE.Quaternion(),
      parentWorldQuat: new THREE.Quaternion(),
      invParentWorldQuat: new THREE.Quaternion(),
      pSelf: new THREE.Vector3(),
      pTarget: new THREE.Vector3(),
      dirNowWorld: new THREE.Vector3(),
      dirRestLocal: new THREE.Vector3(),
      dirNowLocal: new THREE.Vector3(),
      trackQuat: new THREE.Quaternion(),
    }),
    [],
  );

  useFrame((_, delta) => {
    const safeDt = clamp(delta, 0, 0.05);

    // 1. Advance central simulation & transformation FSM
    const store = useBatpodStore.getState();
    store.tick(safeDt);

    const { pose, physics, transform, input, explodedAmount } = useBatpodStore.getState();
    const reg = registryRef.current;

    // Smoothly damp exploded assembly offset
    currentExplodeRef.current = lerp(
      currentExplodeRef.current,
      explodedAmount,
      Math.min(1, safeDt * 8.5),
    );
    const exp = currentExplodeRef.current;

    // 2. Whole-vehicle rigid body orientation (yaw spin + tire-shoulder ground-contact lean!)
    if (vehicleRootRef.current) {
      const leanRad = physics.leanRollDeg * DEG_TO_RAD;
      // R7 P0-5 FIX: Lift root by half-tire-width * |sin(lean)| so 0.42 m tire shoulders pivot on y=0 instead of clipping floor
      const leanContactLiftY = Math.abs(Math.sin(leanRad)) * 0.205;
      vehicleRootRef.current.position.set(0, leanContactLiftY, 0);
      vehicleRootRef.current.rotation.set(0, physics.vehicleYawRad, leanRad, 'YXZ');
    }

    // 3. Unified sprung chassis heave (JNT_CHASSIS_ROOT) + brake dive / accel squat pitch
    const chassisY = pose['JNT_CHASSIS_ROOT'] ?? 0;
    const pitchRad = physics.bodyPitchDeg * DEG_TO_RAD;
    if (sprungBodyRef.current) {
      sprungBodyRef.current.position.set(0, chassisY, 0);
      sprungBodyRef.current.rotation.set(pitchRad, 0, 0);
    }

    // 4. Cross-part telescoping attachment + radial Exploded View offsets
    const spineFrontExt = pose['JNT_SPINE_FRONT_EXTEND'] ?? 0;
    const spineRearExt = pose['JNT_SPINE_REAR_EXTEND'] ?? 0;

    for (const partId of ALL_PART_IDS) {
      const grp = partGroupRefs.current[partId];
      if (!grp) continue;
      const off = EXPLODE_OFFSETS[partId];
      const extraZ = partId === 'front_assembly' ? spineFrontExt : 0;
      grp.position.set(off[0] * exp, off[1] * exp, off[2] * exp + extraZ);
    }

    // Rear bogie root inside rear_powertrain.glb telescopes independently of fixed powertrain core!
    const rearSpineNode = reg.get('JNT_REAR_SPINE_ATTACH');
    if (rearSpineNode) {
      rearSpineNode.node.position.copy(rearSpineNode.restPos);
      rearSpineNode.node.position.z += spineRearExt;
    }

    // 5. Apply all 62 canonical JNT_* joint transforms around their exact local axes
    for (const [jointId, cached] of reg.entries()) {
      const spec = TRANSFORMATION_SPEC.joints[jointId];
      if (!spec) continue;

      if (
        jointId === 'JNT_CHASSIS_ROOT' ||
        jointId === 'JNT_REAR_SPINE_ATTACH' ||
        spec.type === 'fixed_mount' ||
        spec.type === 'two_point_track'
      ) {
        continue;
      }

      let value = pose[jointId] ?? 0;

      // Cancel body dive/squat pitch on swingarms while strictly honoring physical DoF limits (R7 P0-5 FIX)
      if (jointId === 'JNT_FRONT_SWINGARM' || jointId === 'JNT_REAR_SWINGARM') {
        value = clampJointValue(jointId, value - physics.bodyPitchDeg);
      }

      if (spec.type === 'prismatic') {
        cached.node.position
          .copy(cached.restPos)
          .addScaledVector(cached.localAxis, value);
      } else {
        scratch.deltaQuat.setFromAxisAngle(cached.localAxis, value * DEG_TO_RAD);
        cached.node.quaternion.copy(scratch.deltaQuat).multiply(cached.restQuat);
      }
    }

    // 6. Live 2-point hydraulic orientation tracking (R7 P0-1 FIX: uses cached restLocalDirToTarget!)
    if (vehicleRootRef.current) {
      vehicleRootRef.current.updateMatrixWorld(true);
    }

    for (const [selfId, targetId] of TWO_POINT_SHOCK_PAIRS) {
      const selfCached = reg.get(selfId);
      const targetCached = reg.get(targetId);
      if (!selfCached || !targetCached || !selfCached.restLocalDirToTarget) continue;

      selfCached.node.getWorldPosition(scratch.pSelf);
      targetCached.node.getWorldPosition(scratch.pTarget);
      scratch.dirNowWorld.subVectors(scratch.pTarget, scratch.pSelf);
      if (scratch.dirNowWorld.lengthSq() < 1e-10) continue;
      scratch.dirNowWorld.normalize();

      const parent = selfCached.node.parent;
      if (parent) {
        parent.getWorldQuaternion(scratch.parentWorldQuat);
        scratch.invParentWorldQuat.copy(scratch.parentWorldQuat).invert();
        scratch.dirNowLocal
          .copy(scratch.dirNowWorld)
          .applyQuaternion(scratch.invParentWorldQuat)
          .normalize();
      } else {
        scratch.dirNowLocal.copy(scratch.dirNowWorld);
      }

      scratch.trackQuat.setFromUnitVectors(selfCached.restLocalDirToTarget, scratch.dirNowLocal);
      selfCached.node.quaternion.copy(scratch.trackQuat).multiply(selfCached.restQuat);
    }

    // 7. Dynamic emissive material states (mode shift, amber transit strobes, crimson Combat, braking flare)
    const emissives = evaluateEmissiveStates({
      activeMode: transform.currentMode,
      isTransitioning: transform.isTransitioning,
      timeS: physics.simTimeS,
      turbineRpm: physics.turbineRpm,
      brakeInput: input.brake,
      decelG: physics.decelG,
      airBrakeFlapDeg: physics.airBrakeFlapDeg,
      cannonMuzzleFlash: Math.max(physics.cannonMuzzleFlashL, physics.cannonMuzzleFlashR),
    });
    applyEmissiveMaterials(emissiveBucketsRef.current, emissives);

    // 8. Combat 40mm cannon muzzle flash point lights
    if (muzzleLightLRef.current) {
      muzzleLightLRef.current.intensity = physics.cannonMuzzleFlashL * 14.0;
    }
    if (muzzleLightRRef.current) {
      muzzleLightRRef.current.intensity = physics.cannonMuzzleFlashR * 14.0;
    }
  });

  return (
    <>
      <group ref={vehicleRootRef} name="BATPOD_VEHICLE_ROOT">
        <group ref={sprungBodyRef} name="BATPOD_SPRUNG_BODY">
          {ALL_PART_IDS.map((partId) => (
            <group
              key={partId}
              name={`SUBASSEMBLY_${partId.toUpperCase()}`}
              ref={(el) => {
                partGroupRefs.current[partId] = el;
              }}
            >
              <PartErrorBoundary partId={partId}>
                <Suspense
                  fallback={<PartEnvelopeFallback partId={partId} statusLabel="LOADING..." />}
                >
                  <LoadedPartScene
                    partId={partId}
                    registryRef={registryRef}
                    emissiveBucketsRef={emissiveBucketsRef}
                    finish={finish}
                    xrayMode={xrayMode}
                    isolatedPart={isolatedPart}
                    selectedPart={selectedPart}
                  />
                </Suspense>
              </PartErrorBoundary>
            </group>
          ))}

          {/* Dynamic 40mm muzzle flash lights (zero intensity unless firing in Combat) */}
          <pointLight
            ref={muzzleLightLRef}
            position={[0.31, 0.68, 0.96]}
            color="#ffaa44"
            intensity={0}
            distance={3.2}
            decay={2}
          />
          <pointLight
            ref={muzzleLightRRef}
            position={[-0.31, 0.68, 0.96]}
            color="#ffaa44"
            intensity={0}
            distance={3.2}
            decay={2}
          />
        </group>
      </group>

      {/* R7 P1-3 FIX: Mounted outside vehicleRootRef in world frame so world-space joint gizmos never double-rotate! */}
      <InspectorOverlay registryRef={registryRef} />
    </>
  );
}
