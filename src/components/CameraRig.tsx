import { useEffect, useMemo, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import type { ComponentRef } from 'react';
import * as THREE from 'three';
import { clamp, lerp } from '../core/kinematics';
import { getCameraPresetSpec } from '../core/spec-loader';
import { useBatpodStore } from '../simulation/store';

const DEG_TO_RAD = Math.PI / 180;

/**
 * Smoothly damped camera preset controller integrating all 5 T3 presets
 * (hero_orbit, low_wheel, chase_sim, cockpit_hud, weapons_close) with Drei OrbitControls.
 */
export function CameraRig() {
  const { camera } = useThree();
  const controlsRef = useRef<ComponentRef<typeof OrbitControls> | null>(null);

  const cameraPreset = useBatpodStore((s) => s.cameraPreset);
  const cameraResetNonce = useBatpodStore((s) => s.cameraResetNonce);

  const isAnimatingPresetRef = useRef<boolean>(true);
  const userInteractingRef = useRef<boolean>(false);

  const scratch = useMemo(
    () => ({
      desiredPos: new THREE.Vector3(),
      desiredTarget: new THREE.Vector3(),
      yawQuat: new THREE.Quaternion(),
      upAxis: new THREE.Vector3(0, 1, 0),
    }),
    [],
  );

  // Trigger smooth camera glide whenever preset or reset nonce changes
  useEffect(() => {
    isAnimatingPresetRef.current = true;
    userInteractingRef.current = false;
  }, [cameraPreset, cameraResetNonce]);

  useFrame((_, delta) => {
    const safeDt = clamp(delta, 0, 0.05);
    const controls = controlsRef.current;
    const state = useBatpodStore.getState();
    const spec = getCameraPresetSpec(state.cameraPreset);

    const isFollowMode = spec.mode === 'chase_follow' || spec.mode === 'vehicle_attached';
    const dampingRate = spec.mode === 'vehicle_attached' ? 14.0 : 5.2;
    const alpha = 1 - Math.exp(-dampingRate * safeDt);

    // Compute preset target position & look-at
    scratch.desiredPos.set(
      spec.position_gltf[0],
      spec.position_gltf[1],
      spec.position_gltf[2],
    );
    scratch.desiredTarget.set(
      spec.target_gltf[0],
      spec.target_gltf[1],
      spec.target_gltf[2],
    );

    // Rotate follow/cockpit camera with vehicle yaw during Crab-Strafe zero-turn spin
    if (isFollowMode) {
      if (spec.mode === 'vehicle_attached') {
        const chassisY = state.pose['JNT_CHASSIS_ROOT'] ?? 0;
        const pursuitAlpha = clamp((state.pose['JNT_SADDLE_LINK_FRONT'] ?? 0) / 78.7486, 0, 1);
        if (spec.pursuit_tuck_position_offset_gltf) {
          scratch.desiredPos.x += spec.pursuit_tuck_position_offset_gltf[0] * pursuitAlpha;
          scratch.desiredPos.y += spec.pursuit_tuck_position_offset_gltf[1] * pursuitAlpha;
          scratch.desiredPos.z += spec.pursuit_tuck_position_offset_gltf[2] * pursuitAlpha;
        }
        scratch.desiredPos.y += chassisY;
      }

      scratch.yawQuat.setFromAxisAngle(scratch.upAxis, state.physics.vehicleYawRad);
      scratch.desiredPos.applyQuaternion(scratch.yawQuat);
      scratch.desiredTarget.applyQuaternion(scratch.yawQuat);
    }

    // Dynamic FOV (speed-coupled in chase_sim)
    let targetFov = spec.fov_deg;
    if (spec.dynamic_speed_fov_max_deg) {
      const speedNorm = clamp(Math.abs(state.physics.speedMs) / 70, 0, 1);
      targetFov = lerp(spec.fov_deg, spec.dynamic_speed_fov_max_deg, speedNorm);
    }

    if (camera instanceof THREE.PerspectiveCamera && Math.abs(camera.fov - targetFov) > 0.02) {
      camera.fov = lerp(camera.fov, targetFov, alpha);
      camera.updateProjectionMatrix();
    }

    if (isFollowMode) {
      camera.position.lerp(scratch.desiredPos, alpha);
      if (controls) {
        controls.target.lerp(scratch.desiredTarget, alpha);
        controls.update();
      } else {
        camera.lookAt(scratch.desiredTarget);
      }
      return;
    }

    // Orbit presets: smoothly glide to preset, then yield seamlessly to user pointer drag
    if (isAnimatingPresetRef.current && !userInteractingRef.current) {
      camera.position.lerp(scratch.desiredPos, alpha);
      if (controls) {
        controls.target.lerp(scratch.desiredTarget, alpha);
        controls.update();
      }
      const posErr = camera.position.distanceTo(scratch.desiredPos);
      const tgtErr = controls ? controls.target.distanceTo(scratch.desiredTarget) : 0;
      if (posErr < 0.015 && tgtErr < 0.015) {
        isAnimatingPresetRef.current = false;
      }
    }
  });

  const spec = getCameraPresetSpec(cameraPreset);
  const isOrbitAllowed = spec.mode !== 'vehicle_attached';
  const minDist = spec.orbit_constraints?.min_distance_m ?? 1.1;
  const maxDist = spec.orbit_constraints?.max_distance_m ?? 8.0;
  const minPolar = (spec.orbit_constraints?.min_polar_deg ?? 10) * DEG_TO_RAD;
  const maxPolar = (spec.orbit_constraints?.max_polar_deg ?? 87) * DEG_TO_RAD;

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping
      dampingFactor={0.07}
      enableRotate={isOrbitAllowed}
      enableZoom={isOrbitAllowed}
      enablePan={isOrbitAllowed}
      minDistance={minDist}
      maxDistance={maxDist}
      minPolarAngle={minPolar}
      maxPolarAngle={maxPolar}
      onStart={() => {
        userInteractingRef.current = true;
        isAnimatingPresetRef.current = false;
      }}
    />
  );
}
