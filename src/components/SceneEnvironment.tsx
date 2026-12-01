import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { ContactShadows, Environment, Lightformer, MeshReflectorMaterial } from '@react-three/drei';
import { Bloom, EffectComposer, Vignette } from '@react-three/postprocessing';
import * as THREE from 'three';
import { useBatpodStore } from '../simulation/store';

/**
 * Procedural scrolling calibration floor grid synced to world-projected roadScrollX/Z
 * so forward driving, road tests, and 90-deg lateral Crab-Strafe motion read unmistakably.
 */
function TacticalSpeedGrid({ isLight }: { readonly isLight: boolean }) {
  const { texture, material } = useMemo(() => {
    const size = 512;
    const canvas = document.createElement('canvas');
    canvas.width = size;
    canvas.height = size;
    const ctx = canvas.getContext('2d');
    if (ctx) {
      ctx.clearRect(0, 0, size, size);

      ctx.strokeStyle = isLight ? 'rgba(20, 30, 42, 0.08)' : 'rgba(30, 144, 180, 0.14)';
      ctx.lineWidth = 1.5;
      const step = size / 4;
      for (let i = 0; i <= 4; i++) {
        const p = i * step;
        ctx.beginPath();
        ctx.moveTo(p, 0);
        ctx.lineTo(p, size);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(0, p);
        ctx.lineTo(size, p);
        ctx.stroke();
      }

      ctx.strokeStyle = isLight ? 'rgba(17, 22, 27, 0.16)' : 'rgba(56, 200, 240, 0.34)';
      ctx.lineWidth = 2.5;
      ctx.strokeRect(0, 0, size, size);

      ctx.fillStyle = isLight ? 'rgba(242, 101, 34, 0.52)' : 'rgba(56, 215, 255, 0.55)';
      ctx.fillRect(0, 0, 12, 3);
      ctx.fillRect(0, 0, 3, 12);
    }

    const tex = new THREE.CanvasTexture(canvas);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(22, 22);
    tex.anisotropy = 4;

    const mat = new THREE.MeshBasicMaterial({
      map: tex,
      transparent: true,
      opacity: isLight ? 0.42 : 0.44,
      depthWrite: false,
      blending: isLight ? THREE.NormalBlending : THREE.AdditiveBlending,
    });
    return { texture: tex, material: mat };
  }, [isLight]);

  useEffect(() => {
    return () => {
      texture.dispose();
      material.dispose();
    };
  }, [texture, material]);

  useFrame(() => {
    const { physics } = useBatpodStore.getState();
    texture.offset.set(
      (physics.roadScrollX * 0.5) % 1,
      -(physics.roadScrollZ * 0.5) % 1,
    );
  });

  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.001, 0]} material={material}>
      <planeGeometry args={[44, 44]} />
    </mesh>
  );
}

/**
 * Architectural WayneTech turntable calibration ring & wheelbase index marks at y = 0.
 */
function TurntableRing({ isLight }: { readonly isLight: boolean }) {
  const ringMatRef = useRef<THREE.MeshBasicMaterial | null>(null);

  useFrame(() => {
    const { transform } = useBatpodStore.getState();
    const mat = ringMatRef.current;
    if (!mat) return;
    if (transform.isTransitioning) {
      mat.color.set('#f26522');
    } else if (transform.currentMode === 'combat') {
      mat.color.set('#e11d2e');
    } else if (transform.currentMode === 'crab_strafe') {
      mat.color.set('#059669');
    } else if (transform.currentMode === 'pursuit') {
      mat.color.set(isLight ? '#f26522' : '#38e8ff');
    } else {
      mat.color.set(isLight ? '#8a96a3' : '#0ea5e9');
    }
  });

  const subtleStroke = isLight ? '#9aa6b2' : '#1e3a5f';

  return (
    <group position={[0, 0.002, 0]}>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[2.12, 2.138, 96]} />
        <meshBasicMaterial
          ref={ringMatRef}
          color={isLight ? '#8a96a3' : '#0ea5e9'}
          transparent
          opacity={isLight ? 0.55 : 0.78}
          toneMapped={isLight}
        />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[2.68, 2.69, 96]} />
        <meshBasicMaterial color={subtleStroke} transparent opacity={isLight ? 0.28 : 0.45} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 1.075]}>
        <planeGeometry args={[0.88, 0.009]} />
        <meshBasicMaterial color={subtleStroke} transparent opacity={isLight ? 0.32 : 0.5} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, -1.075]}>
        <planeGeometry args={[0.88, 0.009]} />
        <meshBasicMaterial color={subtleStroke} transparent opacity={isLight ? 0.32 : 0.5} />
      </mesh>
    </group>
  );
}

/**
 * Dual-mode studio environment:
 * - `studio_light` (default, inspired by batman.mp4): Bright Wayne Enterprises clean-room
 *   architectural cyclorama, crisp overhead softbox IBL, realistic soft ContactShadows.
 * - `batcave_dark`: Moody Gotham night wet-asphalt reflective turntable & tactical bloom.
 */
export function SceneEnvironment() {
  const studioTheme = useBatpodStore((s) => s.studioTheme);
  const isLight = studioTheme === 'studio_light';

  return (
    <>
      <color attach="background" args={[isLight ? '#dde3e8' : '#05070b']} />
      <fog attach="fog" args={[isLight ? '#dde3e8' : '#05070b', isLight ? 13 : 11, isLight ? 36 : 34]} />

      {/* Deterministic offline studio IBL using Lightformer softbox strips */}
      <Environment resolution={256} frames={1} key={studioTheme}>
        <group rotation={[-Math.PI / 3, 0, 0]}>
          {/* Main overhead clean-room softbox strip */}
          <Lightformer
            form="rect"
            intensity={isLight ? 4.2 : 3.6}
            color={isLight ? '#ffffff' : '#e8f1ff'}
            position={[0, 5.5, 1.2]}
            rotation={[Math.PI / 2, 0, 0]}
            scale={[3.2, 10.5, 1]}
          />
          {/* Key softbox highlighting matte ceramic, carbon weave & machined titanium bevels */}
          <Lightformer
            form="rect"
            intensity={isLight ? 3.2 : 2.8}
            color="#fff8f0"
            position={[5.2, 3.4, 3.6]}
            rotation={[0, -Math.PI / 3, 0]}
            scale={[5.2, 2.8, 1]}
          />
          {/* Cool architectural fill strip along rider's right side */}
          <Lightformer
            form="rect"
            intensity={isLight ? 2.6 : 3.1}
            color={isLight ? '#d8e6f4' : '#8bc6ff'}
            position={[-5.4, 2.8, -2.5]}
            rotation={[0, Math.PI / 2.2, 0]}
            scale={[6.5, 2.4, 1]}
          />
          {/* Rear silhouette kick lightformer */}
          <Lightformer
            form="ring"
            intensity={isLight ? 2.4 : 2.2}
            color={isLight ? '#edf4fb' : '#a5d8ff'}
            position={[0, 3.6, -6.2]}
            scale={4.0}
          />
          {/* Ground bounce panel */}
          <Lightformer
            form="rect"
            intensity={isLight ? 1.4 : 0.9}
            color={isLight ? '#eef3f7' : '#0ea5e9'}
            position={[0, -2.0, 0]}
            rotation={[-Math.PI / 2, 0, 0]}
            scale={[8, 8, 1]}
          />
        </group>
      </Environment>

      {/* Physical direct lighting rig */}
      <hemisphereLight
        args={[isLight ? '#f4f8fc' : '#8fb8e6', isLight ? '#c0cad4' : '#0b0e14', isLight ? 0.95 : 0.35]}
      />

      <directionalLight
        position={[4.2, 6.8, 4.8]}
        intensity={isLight ? 2.4 : 2.6}
        color={isLight ? '#fffdf9' : '#f5f7ff'}
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-camera-near={0.5}
        shadow-camera-far={20}
        shadow-camera-left={-3.2}
        shadow-camera-right={3.2}
        shadow-camera-top={3.2}
        shadow-camera-bottom={-3.2}
        shadow-bias={-0.0003}
        shadow-normalBias={0.02}
      />

      <directionalLight
        position={[-4.6, 3.8, -4.0]}
        intensity={isLight ? 1.1 : 1.35}
        color={isLight ? '#dceaff' : '#7cc4ff'}
      />

      {!isLight && (
        <spotLight
          position={[0, 5.2, 0.2]}
          angle={0.58}
          penumbra={0.75}
          intensity={18}
          color="#d6eaff"
          distance={14}
          decay={2}
        />
      )}

      {/* Ground floor strictly at y = -0.001 m */}
      {isLight ? (
        <>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.001, 0]} receiveShadow>
            <planeGeometry args={[52, 52]} />
            <meshStandardMaterial color="#dde3e8" roughness={0.84} metalness={0.04} />
          </mesh>
          <ContactShadows
            position={[0, 0.0005, 0]}
            opacity={0.56}
            scale={7.2}
            blur={1.7}
            far={2.4}
            resolution={512}
            color="#111822"
          />
        </>
      ) : (
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.001, 0]} receiveShadow>
          <planeGeometry args={[48, 48]} />
          <MeshReflectorMaterial
            blur={[320, 96]}
            resolution={512}
            mixBlur={0.92}
            mixStrength={2.1}
            roughness={0.58}
            depthScale={1.1}
            minDepthThreshold={0.4}
            maxDepthThreshold={1.4}
            color="#0a0d13"
            metalness={0.32}
            mirror={0.45}
          />
        </mesh>
      )}

      <TacticalSpeedGrid isLight={isLight} />
      <TurntableRing isLight={isLight} />

      {/* Selective emissive Bloom tuned cleanly for both Light Studio & Dark Batcave */}
      <EffectComposer multisampling={4}>
        <Bloom
          mipmapBlur
          luminanceThreshold={isLight ? 1.55 : 1.05}
          intensity={isLight ? 0.24 : 0.45}
          radius={0.55}
        />
        <Vignette eskil={false} offset={isLight ? 0.42 : 0.32} darkness={isLight ? 0.14 : 0.48} />
      </EffectComposer>
    </>
  );
}
