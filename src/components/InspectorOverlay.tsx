import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { ALL_JOINT_IDS, TRANSFORMATION_SPEC } from '../core/spec-loader';
import type { PartId } from '../core/types';
import { useBatpodStore } from '../simulation/store';

export interface CachedJointNode {
  readonly jointId: string;
  readonly partId: PartId;
  readonly node: THREE.Object3D;
  readonly restPos: THREE.Vector3;
  readonly restQuat: THREE.Quaternion;
  readonly localAxis: THREE.Vector3;
  readonly restLocalDirToTarget?: THREE.Vector3;
}

interface InspectorOverlayProps {
  readonly registryRef: React.MutableRefObject<Map<string, CachedJointNode>>;
}

const ACTIVE_GIZMO_JOINTS = ALL_JOINT_IDS.filter((id) => {
  const spec = TRANSFORMATION_SPEC.joints[id];
  return spec.type !== 'fixed_mount';
});

const UP_Y = new THREE.Vector3(0, 1, 0);

/**
 * Lightweight instanced 3D mechanical skeleton overlay rendered when X-Ray mode is active.
 * Displays live glowing cyan pivot rings & axis vectors anchored to actual animated JNT_* nodes.
 */
export function InspectorOverlay({ registryRef }: InspectorOverlayProps) {
  const xrayMode = useBatpodStore((s) => s.xrayMode);
  const isolatedPart = useBatpodStore((s) => s.isolatedPart);

  const ringMeshRef = useRef<THREE.InstancedMesh | null>(null);
  const axisMeshRef = useRef<THREE.InstancedMesh | null>(null);

  const count = ACTIVE_GIZMO_JOINTS.length;

  const { ringGeo, ringMat, axisGeo, axisMat } = useMemo(() => {
    const rGeo = new THREE.TorusGeometry(0.032, 0.0035, 8, 24);
    const rMat = new THREE.MeshBasicMaterial({
      color: new THREE.Color('#19e6ff'),
      transparent: true,
      opacity: 0.92,
      depthTest: false,
      toneMapped: false,
    });
    const aGeo = new THREE.CylinderGeometry(0.0024, 0.0024, 0.11, 8);
    const aMat = new THREE.MeshBasicMaterial({
      color: new THREE.Color('#ff9a1f'),
      transparent: true,
      opacity: 0.88,
      depthTest: false,
      toneMapped: false,
    });
    return { ringGeo: rGeo, ringMat: rMat, axisGeo: aGeo, axisMat: aMat };
  }, []);

  useEffect(() => {
    return () => {
      ringGeo.dispose();
      ringMat.dispose();
      axisGeo.dispose();
      axisMat.dispose();
    };
  }, [ringGeo, ringMat, axisGeo, axisMat]);

  // Scratch math objects to avoid per-frame allocations
  const scratch = useMemo(
    () => ({
      pos: new THREE.Vector3(),
      quat: new THREE.Quaternion(),
      axisWorld: new THREE.Vector3(),
      axisQuat: new THREE.Quaternion(),
      ringQuat: new THREE.Quaternion(),
      scale: new THREE.Vector3(1, 1, 1),
      zeroScale: new THREE.Vector3(0, 0, 0),
      mat: new THREE.Matrix4(),
      zAlign: new THREE.Vector3(0, 0, 1),
    }),
    [],
  );

  useFrame(() => {
    if (!xrayMode) return;
    const rings = ringMeshRef.current;
    const axes = axisMeshRef.current;
    if (!rings || !axes) return;

    const reg = registryRef.current;

    for (let i = 0; i < count; i++) {
      const jointId = ACTIVE_GIZMO_JOINTS[i];
      const spec = TRANSFORMATION_SPEC.joints[jointId];

      if (isolatedPart && spec.part !== isolatedPart) {
        scratch.mat.compose(scratch.pos.set(0, -10, 0), scratch.quat.identity(), scratch.zeroScale);
        rings.setMatrixAt(i, scratch.mat);
        axes.setMatrixAt(i, scratch.mat);
        continue;
      }

      const cached = reg.get(jointId);
      if (cached) {
        cached.node.getWorldPosition(scratch.pos);
        cached.node.getWorldQuaternion(scratch.quat);
        scratch.axisWorld
          .set(spec.axis[0], spec.axis[1], spec.axis[2])
          .normalize()
          .applyQuaternion(scratch.quat)
          .normalize();
      } else {
        // Fallback to spec datum coordinates if part .glb is still loading
        scratch.pos.set(
          spec.world_pos_gltf[0],
          spec.world_pos_gltf[1],
          spec.world_pos_gltf[2],
        );
        scratch.axisWorld
          .set(spec.axis[0], spec.axis[1], spec.axis[2])
          .normalize();
      }

      // Align torus normal (+Z) with joint axis
      scratch.ringQuat.setFromUnitVectors(scratch.zAlign, scratch.axisWorld);
      scratch.mat.compose(scratch.pos, scratch.ringQuat, scratch.scale);
      rings.setMatrixAt(i, scratch.mat);

      // Align cylinder (+Y) with joint axis
      scratch.axisQuat.setFromUnitVectors(UP_Y, scratch.axisWorld);
      scratch.mat.compose(scratch.pos, scratch.axisQuat, scratch.scale);
      axes.setMatrixAt(i, scratch.mat);
    }

    rings.instanceMatrix.needsUpdate = true;
    axes.instanceMatrix.needsUpdate = true;
  });

  if (!xrayMode) return null;

  return (
    <group name="KINEMATIC_SKELETON_OVERLAY">
      <instancedMesh
        ref={ringMeshRef}
        args={[ringGeo, ringMat, count]}
        frustumCulled={false}
        renderOrder={20}
      />
      <instancedMesh
        ref={axisMeshRef}
        args={[axisGeo, axisMat, count]}
        frustumCulled={false}
        renderOrder={21}
      />
    </group>
  );
}
