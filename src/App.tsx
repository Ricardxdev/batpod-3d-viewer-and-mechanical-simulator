import { useEffect } from 'react';
import { Canvas } from '@react-three/fiber';
import * as THREE from 'three';
import { BatbikeRig } from './components/BatbikeRig';
import { CameraRig } from './components/CameraRig';
import { SceneEnvironment } from './components/SceneEnvironment';
import { TacticalHUD } from './components/TacticalHUD';
import { ALL_CAMERA_PRESET_IDS } from './core/spec-loader';
import { useBatpodStore } from './simulation/store';
import { sharedAudioEngine } from './transformation/audio-vfx';

function useKeyboardControls(): void {
  useEffect(() => {
    const held = new Set<string>();

    const syncAxesFromKeys = (): void => {
      const throttle = held.has('KeyW') || held.has('ArrowUp') ? 1 : 0;
      const brake = held.has('KeyS') || held.has('ArrowDown') ? 1 : 0;
      const left = held.has('KeyA') || held.has('ArrowLeft') ? 1 : 0;
      const right = held.has('KeyD') || held.has('ArrowRight') ? 1 : 0;
      const spinL = held.has('KeyQ') ? 1 : 0;
      const spinR = held.has('KeyE') ? 1 : 0;

      useBatpodStore.getState().setInputPartial({
        throttle,
        brake,
        steer: left - right,
        spinTurn: spinL - spinR,
      });
    };

    const onKeyDown = (e: KeyboardEvent): void => {
      const target = e.target as HTMLElement | null;
      if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA')) {
        return;
      }

      const store = useBatpodStore.getState();

      if (e.code === 'Digit1') {
        store.selectMode('cruise');
        return;
      }
      if (e.code === 'Digit2') {
        store.selectMode('pursuit');
        return;
      }
      if (e.code === 'Digit3') {
        store.selectMode('combat');
        return;
      }
      if (e.code === 'Digit4') {
        store.selectMode('crab_strafe');
        return;
      }
      if (e.code === 'KeyX' && !e.repeat) {
        store.toggleXrayMode();
        return;
      }
      if (e.code === 'KeyB' && !e.repeat) {
        store.toggleStudioTheme();
        return;
      }
      if (e.code === 'KeyH' && !e.repeat) {
        store.toggleHudHidden();
        return;
      }
      if (e.code === 'KeyI' && !e.repeat) {
        store.setConfigDrawerOpen(!store.configDrawerOpen);
        return;
      }
      if (e.code === 'KeyR' && !e.repeat) {
        store.resetCamera();
        return;
      }
      if (e.code === 'KeyC' && !e.repeat) {
        const idx = ALL_CAMERA_PRESET_IDS.indexOf(store.cameraPreset);
        const next = ALL_CAMERA_PRESET_IDS[(idx + 1) % ALL_CAMERA_PRESET_IDS.length];
        store.setCameraPreset(next);
        return;
      }
      if (e.code === 'Space') {
        e.preventDefault();
        if (store.transform.currentMode === 'combat' && !store.transform.isTransitioning) {
          store.fireCannons();
        } else {
          store.setInputPartial({ airBrakeManual: true });
        }
        return;
      }

      if (
        e.code === 'KeyW' ||
        e.code === 'KeyS' ||
        e.code === 'KeyA' ||
        e.code === 'KeyD' ||
        e.code === 'KeyQ' ||
        e.code === 'KeyE' ||
        e.code === 'ArrowUp' ||
        e.code === 'ArrowDown' ||
        e.code === 'ArrowLeft' ||
        e.code === 'ArrowRight'
      ) {
        e.preventDefault();
        held.add(e.code);
        syncAxesFromKeys();
      }
    };

    const onKeyUp = (e: KeyboardEvent): void => {
      if (e.code === 'Space') {
        useBatpodStore.getState().setInputPartial({ airBrakeManual: false });
        return;
      }
      if (held.delete(e.code)) {
        syncAxesFromKeys();
      }
    };

    const onBlur = (): void => {
      if (held.size > 0) {
        held.clear();
        syncAxesFromKeys();
      }
      useBatpodStore.getState().setInputPartial({ airBrakeManual: false });
    };

    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);
    window.addEventListener('blur', onBlur);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
      window.removeEventListener('blur', onBlur);
      sharedAudioEngine.dispose();
    };
  }, []);
}

export function App() {
  useKeyboardControls();
  const studioTheme = useBatpodStore((s) => s.studioTheme);
  const resetCamera = useBatpodStore((s) => s.resetCamera);

  return (
    <div className={`app-shell theme-${studioTheme}`}>
      <div className="canvas-viewport" onDoubleClick={resetCamera}>
        <Canvas
          shadows="percentage"
          dpr={[1, 2]}
          camera={{ position: [2.35, 1.32, 2.55], fov: 38, near: 0.05, far: 120 }}
          gl={{
            antialias: true,
            toneMapping: THREE.ACESFilmicToneMapping,
            toneMappingExposure: studioTheme === 'studio_light' ? 1.04 : 1.12,
            powerPreference: 'high-performance',
          }}
        >
          <SceneEnvironment />
          <BatbikeRig />
          <CameraRig />
        </Canvas>
      </div>
      <TacticalHUD />
    </div>
  );
}

export default App;
