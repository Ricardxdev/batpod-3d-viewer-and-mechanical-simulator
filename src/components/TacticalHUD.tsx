import { ALL_FINISH_IDS, FINISH_PRESETS } from '../core/finishes';
import { assetUrl } from '../core/assets';
import {
  ALL_CAMERA_PRESET_IDS,
  ALL_PART_IDS,
  PART_LABELS,
  TRANSFORMATION_SPEC,
} from '../core/spec-loader';
import type { CameraPresetId, FooterTabId, ModeId, PartId } from '../core/types';
import { useBatpodStore } from '../simulation/store';

interface ModeItem {
  readonly id: ModeId;
  readonly keycap: string;
  readonly name: string;
  readonly detail: string;
  readonly thumb: string;
  readonly accent: string;
}

const MODES: readonly ModeItem[] = [
  {
    id: 'cruise',
    keycap: '1',
    name: 'Cruise',
    detail: '2.15m · Nominal',
    thumb: assetUrl('/thumbs/cruise.png'),
    accent: '#38bdf8',
  },
  {
    id: 'pursuit',
    keycap: '2',
    name: 'Pursuit',
    detail: '2.28m · Low-Drag',
    thumb: assetUrl('/thumbs/pursuit.png'),
    accent: '#f97316',
  },
  {
    id: 'combat',
    keycap: '3',
    name: 'Combat',
    detail: '40mm · Armed',
    thumb: assetUrl('/thumbs/combat.png'),
    accent: '#ef4444',
  },
  {
    id: 'crab_strafe',
    keycap: '4',
    name: 'Crab',
    detail: '90° · Omni-Hub',
    thumb: assetUrl('/thumbs/crab_strafe.png'),
    accent: '#10b981',
  },
];

const CAMERA_LABELS: Record<CameraPresetId, string> = {
  hero_orbit: 'Hero',
  low_wheel: 'Wheel',
  chase_sim: 'Chase',
  cockpit_hud: 'Cockpit',
  weapons_close: 'Weapons',
};

const STAGE_META: Record<string, { index: number; label: string }> = {
  LOCKED: { index: 0, label: 'Locked' },
  STAGE_A_STOW: { index: 1, label: 'Stow' },
  STAGE_B_REPOSITION: { index: 2, label: 'Spine' },
  STAGE_C_OPEN: { index: 3, label: 'Clear' },
  STAGE_D_DEPLOY: { index: 4, label: 'Deploy' },
};

const PART_SHORT_LABELS: Record<PartId, string> = {
  chassis: 'Chassis',
  front_assembly: 'Front Hub',
  rear_powertrain: 'Powertrain',
  ergonomics: 'Cockpit',
  armor_aero: 'Armor & Aero',
  weapons: 'Weapons',
};

/* ---------------------------------------------------------------------------
   Minimal Precision SVG Icons (16px geometric stroke)
   --------------------------------------------------------------------------- */

function BatMark({ className }: { readonly className?: string }) {
  return (
    <svg className={className} viewBox="0 0 64 26" fill="currentColor" aria-hidden="true">
      <path d="M32 23.5c-2.2-4.6-6.2-6.8-11.2-6.8-3.6 0-6.6 1.5-8.9 4C9.8 14.3 5.7 10.6 1 9.5 6.8 6.4 13.5 5 20.6 5.2c1.4 3.5 3.6 5.1 6.1 5.1 1.4 0 2.5-.9 2.9-2.5L30.8 2l1.2 3.2L33.2 2l1.2 5.8c.4 1.6 1.5 2.5 2.9 2.5 2.5 0 4.7-1.6 6.1-5.1 7.1-.2 13.8 1.2 19.6 4.3-4.7 1.1-8.8 4.8-10.9 11.2-2.3-2.5-5.3-4-8.9-4-5 0-9 2.2-11.2 6.8z" />
    </svg>
  );
}

function IconXray() {
  return (
    <svg viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="9" cy="9" r="3" />
      <circle cx="9" cy="9" r="6.5" strokeDasharray="2.5 2.5" />
      <path d="M9 1.5v2M9 14.5v2M1.5 9h2M14.5 9h2" />
    </svg>
  );
}

function IconExplode() {
  return (
    <svg viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9 2.5L15 5.8 9 9 3 5.8 9 2.5Z" />
      <path d="M3 9.2L9 12.4 15 9.2" />
      <path d="M3 12.6L9 15.8 15 12.6" />
    </svg>
  );
}

function IconPlay({ playing }: { readonly playing: boolean }) {
  return playing ? (
    <svg viewBox="0 0 18 18" fill="currentColor">
      <rect x="4.5" y="4.5" width="9" height="9" rx="1.5" />
    </svg>
  ) : (
    <svg viewBox="0 0 18 18" fill="currentColor">
      <path d="M5.5 3.8l9 5.2-9 5.2V3.8z" />
    </svg>
  );
}

function IconTheme({ isLight }: { readonly isLight: boolean }) {
  return isLight ? (
    <svg viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14.5 11.2A5.8 5.8 0 0 1 6.8 3.5a6 6 0 1 0 7.7 7.7Z" />
    </svg>
  ) : (
    <svg viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
      <circle cx="9" cy="9" r="3.2" />
      <path d="M9 2v1.6M9 14.4V16M2 9h1.6M14.4 9H16M4.05 4.05l1.13 1.13M12.82 12.82l1.13 1.13M13.95 4.05l-1.13 1.13M5.18 12.82l-1.13 1.13" />
    </svg>
  );
}

function IconSound({ muted }: { readonly muted: boolean }) {
  return muted ? (
    <svg viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 6.8h2.8L9.5 3.8v10.4L5.8 11.2H3V6.8Z" />
      <path d="M12.5 7l3 4M15.5 7l-3 4" />
    </svg>
  ) : (
    <svg viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 6.8h2.8L9.5 3.8v10.4L5.8 11.2H3V6.8Z" />
      <path d="M12.3 6.5a3.5 3.5 0 0 1 0 5M14.3 4.5a6.2 6.2 0 0 1 0 9" />
    </svg>
  );
}

function IconSliders() {
  return (
    <svg viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
      <path d="M3 5h12M3 9h12M3 13h12" />
      <circle cx="6.5" cy="5" r="1.6" fill="currentColor" />
      <circle cx="11.5" cy="9" r="1.6" fill="currentColor" />
      <circle cx="7.5" cy="13" r="1.6" fill="currentColor" />
    </svg>
  );
}

function IconEye({ hidden }: { readonly hidden: boolean }) {
  return hidden ? (
    <svg viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
      <path d="M2.2 9s2.5-4.5 6.8-4.5S15.8 9 15.8 9s-2.5 4.5-6.8 4.5S2.2 9 2.2 9Z" />
      <circle cx="9" cy="9" r="2" />
    </svg>
  ) : (
    <svg viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
      <path d="M2.5 2.5l13 13" />
      <path d="M7.6 7.6a2 2 0 0 0 2.8 2.8" />
      <path d="M5.4 5.5C3.5 6.7 2.2 9 2.2 9s2.5 4.5 6.8 4.5c1.4 0 2.6-.4 3.6-1M9 4.5c3.5 0 5.8 2.9 6.8 4.5-.4.7-1.1 1.7-2.1 2.5" />
    </svg>
  );
}

function IconCrosshair() {
  return (
    <svg viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round">
      <circle cx="9" cy="9" r="5" />
      <path d="M9 1.8v2.6M9 13.6v2.6M1.8 9h2.6M13.6 9h2.6" />
    </svg>
  );
}

/* ---------------------------------------------------------------------------
   Main Redesigned Floating Studio HUD
   --------------------------------------------------------------------------- */

export function TacticalHUD() {
  const transform = useBatpodStore((s) => s.transform);
  const telemetry = useBatpodStore((s) => s.telemetry);
  const physics = useBatpodStore((s) => s.physics);
  const input = useBatpodStore((s) => s.input);
  const finish = useBatpodStore((s) => s.finish);
  const studioTheme = useBatpodStore((s) => s.studioTheme);
  const activeFooterTab = useBatpodStore((s) => s.activeFooterTab);
  const configDrawerOpen = useBatpodStore((s) => s.configDrawerOpen);
  const demoTourActive = useBatpodStore((s) => s.demoTourActive);
  const cameraPreset = useBatpodStore((s) => s.cameraPreset);
  const explodedAmount = useBatpodStore((s) => s.explodedAmount);
  const xrayMode = useBatpodStore((s) => s.xrayMode);
  const isolatedPart = useBatpodStore((s) => s.isolatedPart);
  const selectedPart = useBatpodStore((s) => s.selectedPart);
  const hoveredPart = useBatpodStore((s) => s.hoveredPart);
  const audioMuted = useBatpodStore((s) => s.audioMuted);
  const hudHidden = useBatpodStore((s) => s.hudHidden);

  const selectMode = useBatpodStore((s) => s.selectMode);
  const setScrubProgress = useBatpodStore((s) => s.setScrubProgress);
  const togglePlayPause = useBatpodStore((s) => s.togglePlayPause);
  const reverseActiveTransition = useBatpodStore((s) => s.reverseActiveTransition);
  const setFinish = useBatpodStore((s) => s.setFinish);
  const toggleStudioTheme = useBatpodStore((s) => s.toggleStudioTheme);
  const setActiveFooterTab = useBatpodStore((s) => s.setActiveFooterTab);
  const setConfigDrawerOpen = useBatpodStore((s) => s.setConfigDrawerOpen);
  const toggleDemoTour = useBatpodStore((s) => s.toggleDemoTour);
  const setCameraPreset = useBatpodStore((s) => s.setCameraPreset);
  const resetCamera = useBatpodStore((s) => s.resetCamera);
  const setExplodedAmount = useBatpodStore((s) => s.setExplodedAmount);
  const toggleExplodedView = useBatpodStore((s) => s.toggleExplodedView);
  const toggleXrayMode = useBatpodStore((s) => s.toggleXrayMode);
  const setIsolatedPart = useBatpodStore((s) => s.setIsolatedPart);
  const toggleAudioMuted = useBatpodStore((s) => s.toggleAudioMuted);
  const toggleHudHidden = useBatpodStore((s) => s.toggleHudHidden);
  const setInputPartial = useBatpodStore((s) => s.setInputPartial);
  const fireCannons = useBatpodStore((s) => s.fireCannons);
  const resetSimulation = useBatpodStore((s) => s.resetSimulation);

  const activeModeId: ModeId = transform.isTransitioning ? transform.targetMode : transform.currentMode;
  const activeModeMeta = MODES.find((m) => m.id === activeModeId) ?? MODES[0];
  const finishSpec = FINISH_PRESETS[finish];
  const isLight = studioTheme === 'studio_light';
  const isCombatArmed = transform.currentMode === 'combat' && !transform.isTransitioning;
  const isCrabActive = transform.currentMode === 'crab_strafe' && !transform.isTransitioning;
  const isExploded = explodedAmount > 0.05;
  const stageInfo = STAGE_META[transform.activeStage] ?? STAGE_META.LOCKED;

  const inspectorTab: FooterTabId =
    activeFooterTab === 'configure' ? 'performance' : activeFooterTab;

  const inspectedPart = hoveredPart ?? selectedPart ?? isolatedPart;
  const showTimeline = transform.isTransitioning || transform.isScrubbing;
  const showInterlockToast = telemetry.activeInterlockBadge.severity !== 'CLEAR';

  // Zen Mode: 100% unobstructed 3D viewport with a single subtle restore pill
  if (hudHidden) {
    return (
      <div className="hud-zen-layer">
        <button
          className="glass-pill zen-restore-btn"
          onClick={toggleHudHidden}
          title="Restore interface (H)"
        >
          <span className="btn-icon">
            <IconEye hidden />
          </span>
          <span>Show HUD</span>
          <kbd>H</kbd>
        </button>
      </div>
    );
  }

  return (
    <div
      className="studio-hud"
      style={{ '--mode-accent': activeModeMeta.accent } as React.CSSProperties}
    >
      {/* =================================================================== */}
      {/* TOP-LEFT: Minimal Identity + Live State Indicator                   */}
      {/* =================================================================== */}
      <div className="hud-corner hud-top-left">
        <button
          className="brand-anchor"
          onClick={resetCamera}
          title="Click or double-click canvas to reset camera (R)"
        >
          <BatMark className="brand-mark" />
          <div className="brand-stack">
            <div className="brand-title">
              BATPOD <span>MK-IV</span>
            </div>
            <div className="brand-status">
              <span
                className={`status-dot ${transform.isTransitioning ? 'pulsing' : ''}`}
              />
              <span>{activeModeMeta.name.toUpperCase()}</span>
              <span className="status-sep">·</span>
              <span className="status-sub">
                {transform.isTransitioning
                  ? `${stageInfo.label.toUpperCase()} ${Math.round(transform.progress * 100)}%`
                  : isExploded
                    ? `EXPLODED ${Math.round(explodedAmount * 100)}%`
                    : isCombatArmed
                      ? '40MM ARMED'
                      : isCrabActive
                        ? '90° OMNI'
                        : 'LOCKED'}
              </span>
            </div>
          </div>
        </button>
      </div>

      {/* =================================================================== */}
      {/* TOP-CENTER: Interlock Alert Toast (Only When Triggered)             */}
      {/* =================================================================== */}
      {showInterlockToast && (
        <div
          className={`interlock-toast sev-${telemetry.activeInterlockBadge.severity.toLowerCase()}`}
          role="status"
        >
          <span className="toast-dot" />
          <span className="toast-code">
            {telemetry.activeInterlockBadge.code.replace(/_/g, ' ')}
          </span>
          <span className="toast-msg">{telemetry.activeInterlockBadge.message}</span>
        </div>
      )}

      {/* =================================================================== */}
      {/* TOP-RIGHT: Compact Floating Utility Bar                             */}
      {/* =================================================================== */}
      <div className="hud-corner hud-top-right">
        {/* Camera Segmented Pill */}
        <div className="glass-group cam-group" role="group" aria-label="Camera presets">
          {ALL_CAMERA_PRESET_IDS.map((pid) => (
            <button
              key={pid}
              className={`seg-btn ${cameraPreset === pid ? 'active' : ''}`}
              onClick={() => setCameraPreset(pid)}
              title={`Camera: ${CAMERA_LABELS[pid]} (Press C to cycle)`}
            >
              {CAMERA_LABELS[pid]}
            </button>
          ))}
        </div>

        {/* Visual / Audio / Theme Tool Buttons */}
        <div className="glass-group tool-group">
          <button
            className={`icon-btn ${xrayMode ? 'active' : ''}`}
            onClick={toggleXrayMode}
            title="X-Ray 62-Joint Skeleton (X)"
            aria-label="Toggle X-Ray skeleton"
          >
            <IconXray />
          </button>

          <button
            className={`icon-btn ${isExploded ? 'active' : ''}`}
            onClick={toggleExplodedView}
            title="Exploded Assembly View"
            aria-label="Toggle exploded view"
          >
            <IconExplode />
          </button>

          <button
            className={`icon-btn ${demoTourActive ? 'active' : ''}`}
            onClick={toggleDemoTour}
            title={demoTourActive ? 'Stop Auto Showcase' : 'Auto Showcase Tour'}
            aria-label="Toggle auto showcase"
          >
            <IconPlay playing={demoTourActive} />
          </button>

          <span className="group-divider" />

          <button
            className="icon-btn"
            onClick={toggleStudioTheme}
            title={isLight ? 'Switch to Obsidian Lab (B)' : 'Switch to Daylight Studio (B)'}
            aria-label="Toggle studio lighting theme"
          >
            <IconTheme isLight={isLight} />
          </button>

          <button
            className={`icon-btn ${!audioMuted ? 'active' : ''}`}
            onClick={toggleAudioMuted}
            title={audioMuted ? 'Enable Procedural SFX' : 'Mute SFX'}
            aria-label="Toggle sound effects"
          >
            <IconSound muted={audioMuted} />
          </button>

          <button
            className="icon-btn"
            onClick={toggleHudHidden}
            title="Zen Mode — Hide HUD (H)"
            aria-label="Hide HUD"
          >
            <IconEye hidden={false} />
          </button>
        </div>

        {/* Inspector Drawer Toggle */}
        <button
          className={`glass-pill inspector-toggle ${configDrawerOpen ? 'open' : ''}`}
          onClick={() => setConfigDrawerOpen(!configDrawerOpen)}
          title="Open Simulator, Mechanics & Telemetry (I)"
        >
          <span className="btn-icon">
            <IconSliders />
          </span>
          <span>Inspector</span>
        </button>
      </div>

      {/* =================================================================== */}
      {/* RIGHT FLOATING SLIDE-OVER INSPECTOR PANEL (Collapsed by Default)    */}
      {/* =================================================================== */}
      {configDrawerOpen && (
        <aside className="inspector-sheet" aria-label="Engineering Inspector">
          <div className="sheet-header">
            <div className="sheet-tabs" role="tablist">
              {(
                [
                  ['performance', 'Drive'],
                  ['technology', 'Mechanics'],
                  ['telemetry', 'Telemetry'],
                ] as const
              ).map(([tab, label]) => (
                <button
                  key={tab}
                  role="tab"
                  aria-selected={inspectorTab === tab}
                  className={`sheet-tab ${inspectorTab === tab ? 'active' : ''}`}
                  onClick={() => setActiveFooterTab(tab)}
                >
                  {label}
                </button>
              ))}
            </div>
            <button
              className="sheet-close"
              onClick={() => setConfigDrawerOpen(false)}
              title="Close Inspector (I)"
              aria-label="Close Inspector"
            >
              ×
            </button>
          </div>

          <div className="sheet-body">
            {/* ---------------- DRIVE SIMULATOR TAB ---------------- */}
            {inspectorTab === 'performance' && (
              <div className="sheet-stack">
                <div className="sheet-section-row">
                  <span className="section-label">Vehicle Dynamics</span>
                  <button className="ghost-action" onClick={resetSimulation}>
                    Reset All
                  </button>
                </div>

                <label className="control-slider">
                  <div className="control-row">
                    <span>Throttle</span>
                    <strong>{Math.round(input.throttle * 100)}%</strong>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.01}
                    value={input.throttle}
                    onChange={(e) => setInputPartial({ throttle: parseFloat(e.target.value) })}
                  />
                </label>

                <label className="control-slider">
                  <div className="control-row">
                    <span>Brake &amp; Dive</span>
                    <strong>{Math.round(input.brake * 100)}%</strong>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.01}
                    value={input.brake}
                    onChange={(e) => setInputPartial({ brake: parseFloat(e.target.value) })}
                  />
                </label>

                <label className="control-slider">
                  <div className="control-row">
                    <span>{isCrabActive ? 'Lateral Crab Strafe' : 'Steering & Lean'}</span>
                    <strong>
                      {isCrabActive
                        ? `${physics.lateralSpeedMs.toFixed(1)} m/s`
                        : `${telemetry.steeringAngleDeg.toFixed(1)}°`}
                    </strong>
                  </div>
                  <input
                    type="range"
                    min={-1}
                    max={1}
                    step={0.02}
                    value={input.steer}
                    onChange={(e) => setInputPartial({ steer: parseFloat(e.target.value) })}
                  />
                </label>

                {isCrabActive && (
                  <label className="control-slider">
                    <div className="control-row">
                      <span>Zero-Radius Yaw Spin</span>
                      <strong>{((physics.yawRateRadS * 180) / Math.PI).toFixed(0)}°/s</strong>
                    </div>
                    <input
                      type="range"
                      min={-1}
                      max={1}
                      step={0.02}
                      value={input.spinTurn}
                      onChange={(e) => setInputPartial({ spinTurn: parseFloat(e.target.value) })}
                    />
                  </label>
                )}

                <div className="toggle-pair">
                  <button
                    className={`pill-toggle ${input.roadTestEnabled ? 'active' : ''}`}
                    onClick={() => setInputPartial({ roadTestEnabled: !input.roadTestEnabled })}
                  >
                    <span className="mini-dot" />
                    Road Bumps
                  </button>
                  <button
                    className={`pill-toggle ${input.airBrakeManual ? 'active' : ''}`}
                    onClick={() => setInputPartial({ airBrakeManual: !input.airBrakeManual })}
                  >
                    <span className="mini-dot" />
                    Air-Brake 42°
                  </button>
                </div>

                {input.roadTestEnabled && (
                  <label className="control-slider">
                    <div className="control-row">
                      <span>Bump Amplitude</span>
                      <strong>{Math.round(input.bumpAmplitude * 100)}%</strong>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.05}
                      value={input.bumpAmplitude}
                      onChange={(e) => setInputPartial({ bumpAmplitude: parseFloat(e.target.value) })}
                    />
                  </label>
                )}

                {isCombatArmed && (
                  <div className="combat-panel">
                    <div className="sheet-section-row">
                      <span className="section-label combat-label">40mm Autocannons</span>
                      <button className="fire-pill" onClick={fireCannons}>
                        Fire [Space]
                      </button>
                    </div>

                    <label className="control-slider">
                      <div className="control-row">
                        <span>Gimbal Azimuth</span>
                        <strong>{Math.round(input.gimbalYawNorm * 100)}%</strong>
                      </div>
                      <input
                        type="range"
                        min={-1}
                        max={1}
                        step={0.02}
                        value={input.gimbalYawNorm}
                        onChange={(e) => setInputPartial({ gimbalYawNorm: parseFloat(e.target.value) })}
                      />
                    </label>

                    <label className="control-slider">
                      <div className="control-row">
                        <span>Gimbal Elevation</span>
                        <strong>{Math.round(input.gimbalPitchNorm * 100)}%</strong>
                      </div>
                      <input
                        type="range"
                        min={-1}
                        max={1}
                        step={0.02}
                        value={input.gimbalPitchNorm}
                        onChange={(e) => setInputPartial({ gimbalPitchNorm: parseFloat(e.target.value) })}
                      />
                    </label>
                  </div>
                )}

                <div className="keybind-card">
                  <div className="keybind-row">
                    <span>Drive &amp; Steer</span>
                    <kbd>W A S D</kbd>
                  </div>
                  <div className="keybind-row">
                    <span>Crab Zero-Turn Spin</span>
                    <kbd>Q / E</kbd>
                  </div>
                  <div className="keybind-row">
                    <span>Transform Modes</span>
                    <kbd>1 – 4</kbd>
                  </div>
                  <div className="keybind-row">
                    <span>Fire 40mm / Air-Brake</span>
                    <kbd>Space</kbd>
                  </div>
                  <div className="keybind-row">
                    <span>Camera / Theme / Zen</span>
                    <kbd>C · B · H</kbd>
                  </div>
                </div>
              </div>
            )}

            {/* ---------------- MECHANICS & CAD TAB ---------------- */}
            {inspectorTab === 'technology' && (
              <div className="sheet-stack">
                <div className="sheet-section-row">
                  <span className="section-label">Kinematics Timeline</span>
                  <span className="meta-badge">{stageInfo.label}</span>
                </div>

                <div className="stage-stepper" aria-hidden="true">
                  {(['Stow', 'Spine', 'Clear', 'Deploy'] as const).map((label, idx) => {
                    const active = stageInfo.index === idx + 1;
                    const passed = stageInfo.index > idx + 1;
                    return (
                      <div
                        key={label}
                        className={`stage-step ${active ? 'active' : passed ? 'passed' : ''}`}
                      >
                        <span className="step-bar" />
                        <span>{label}</span>
                      </div>
                    );
                  })}
                </div>

                <label className="control-slider">
                  <div className="control-row">
                    <span>Manual Scrubber</span>
                    <strong>{Math.round(transform.progress * 100)}%</strong>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.005}
                    value={transform.progress}
                    onChange={(e) => setScrubProgress(parseFloat(e.target.value))}
                  />
                </label>

                <div className="toggle-pair">
                  <button className="pill-toggle" onClick={togglePlayPause}>
                    {transform.isTransitioning && !transform.isPaused ? '❚❚ Pause' : '▶ Play'}
                  </button>
                  <button className="pill-toggle" onClick={reverseActiveTransition}>
                    ⇄ Reverse
                  </button>
                </div>

                <div className="sheet-divider" />

                <div className="sheet-section-row">
                  <span className="section-label">Assembly Inspector</span>
                  <span className="meta-badge">62 Joints</span>
                </div>

                <label className="control-slider">
                  <div className="control-row">
                    <span>Exploded Separation</span>
                    <strong>{Math.round(explodedAmount * 100)}%</strong>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.01}
                    value={explodedAmount}
                    onChange={(e) => setExplodedAmount(parseFloat(e.target.value))}
                  />
                </label>

                <div className="toggle-pair">
                  <button
                    className={`pill-toggle ${xrayMode ? 'active' : ''}`}
                    onClick={toggleXrayMode}
                  >
                    <span className="mini-dot" />
                    X-Ray Skeleton
                  </button>
                  <button
                    className={`pill-toggle ${isLight ? 'active' : ''}`}
                    onClick={toggleStudioTheme}
                  >
                    <span className="mini-dot" />
                    {isLight ? 'Daylight Studio' : 'Obsidian Lab'}
                  </button>
                </div>

                <div className="sheet-section-row">
                  <span className="section-label">Subsystem Isolation</span>
                  {isolatedPart && (
                    <button className="ghost-action" onClick={() => setIsolatedPart(null)}>
                      Show All
                    </button>
                  )}
                </div>

                <div className="part-matrix">
                  <button
                    className={`part-btn ${isolatedPart === null ? 'active' : ''}`}
                    onClick={() => setIsolatedPart(null)}
                  >
                    All 6 Parts
                  </button>
                  {ALL_PART_IDS.map((pid) => (
                    <button
                      key={pid}
                      className={`part-btn ${isolatedPart === pid ? 'active' : ''}`}
                      onClick={() => setIsolatedPart(isolatedPart === pid ? null : pid)}
                    >
                      {PART_SHORT_LABELS[pid]}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* ---------------- LIVE TELEMETRY TAB ---------------- */}
            {inspectorTab === 'telemetry' && (
              <div className="sheet-stack">
                <div className="sheet-section-row">
                  <span className="section-label">Live Mechanical Channels</span>
                  <span className="meta-badge">
                    {TRANSFORMATION_SPEC.modes[activeModeId].label.split('/')[0].trim()}
                  </span>
                </div>

                <div className={`interlock-card sev-${telemetry.activeInterlockBadge.severity.toLowerCase()}`}>
                  <span className="interlock-dot" />
                  <div>
                    <div className="interlock-title">
                      PLC Interlock · {telemetry.activeInterlockBadge.severity}
                    </div>
                    <div className="interlock-desc">{telemetry.activeInterlockBadge.message}</div>
                  </div>
                </div>

                <div className="telemetry-list">
                  <div className="telem-tile">
                    <span>Ground Speed</span>
                    <strong>
                      {telemetry.vehicleSpeedKmh.toFixed(1)} <small>km/h</small>
                    </strong>
                    <div className="telem-bar">
                      <i style={{ width: `${Math.min(100, (telemetry.vehicleSpeedKmh / 355) * 100)}%` }} />
                    </div>
                  </div>

                  <div className="telem-tile">
                    <span>Turbine Core</span>
                    <strong>
                      {(telemetry.turbineRpm / 1000).toFixed(1)} <small>kRPM</small>
                    </strong>
                    <div className="telem-bar">
                      <i style={{ width: `${Math.min(100, (telemetry.turbineRpm / 95000) * 100)}%` }} />
                    </div>
                  </div>

                  <div className="telem-tile">
                    <span>Hydraulic Line</span>
                    <strong>
                      {telemetry.hydraulicPressureBar.toFixed(0)} <small>bar</small>
                    </strong>
                    <div className="telem-bar">
                      <i style={{ width: `${Math.min(100, (telemetry.hydraulicPressureBar / 320) * 100)}%` }} />
                    </div>
                  </div>

                  <div className="telem-tile">
                    <span>Wheelbase</span>
                    <strong>
                      {telemetry.wheelbaseM.toFixed(3)} <small>m</small>
                    </strong>
                    <div className="telem-bar">
                      <i style={{ width: `${Math.min(100, ((telemetry.wheelbaseM - 2.1) / 0.25) * 100)}%` }} />
                    </div>
                  </div>

                  <div className="telem-tile">
                    <span>Ride Height</span>
                    <strong>
                      {telemetry.rideHeightMm.toFixed(0)} <small>mm</small>
                    </strong>
                  </div>

                  <div className="telem-tile">
                    <span>Contact Error</span>
                    <strong>
                      {telemetry.contactErrorMm.toFixed(3)} <small>mm</small>
                    </strong>
                  </div>

                  <div className="telem-tile">
                    <span>Front Susp</span>
                    <strong>
                      {telemetry.suspensionTravelFrontMm.toFixed(1)} <small>mm</small>
                    </strong>
                  </div>

                  <div className="telem-tile">
                    <span>Rear Susp</span>
                    <strong>
                      {telemetry.suspensionTravelRearMm.toFixed(1)} <small>mm</small>
                    </strong>
                  </div>

                  <div className="telem-tile">
                    <span>Front Shock</span>
                    <strong>
                      {(telemetry.frontShockStrokeRatio * 100).toFixed(0)} <small>%</small>
                    </strong>
                  </div>

                  <div className="telem-tile">
                    <span>Rear Shock</span>
                    <strong>
                      {(telemetry.rearShockStrokeRatio * 100).toFixed(0)} <small>%</small>
                    </strong>
                  </div>

                  <div className="telem-tile">
                    <span>Hub Pivot</span>
                    <strong>
                      {telemetry.hubPivotAngleDeg.toFixed(1)} <small>°</small>
                    </strong>
                  </div>

                  <div className="telem-tile">
                    <span>Aero Flap</span>
                    <strong>
                      {telemetry.airBrakeFlapDeg.toFixed(1)} <small>°</small>
                    </strong>
                  </div>
                </div>
              </div>
            )}
          </div>
        </aside>
      )}

      {/* =================================================================== */}
      {/* BOTTOM FLEX BAR: Swatches (Left) · Mode Dock (Center) · Stats (Right)*/}
      {/* =================================================================== */}
      <div className="hud-bottom-row">
        {/* Left: Precision Surface Finish Swatches */}
        <div className="hud-bottom-slot slot-left">
          <div className="glass-bar finish-strip" title={`${finishSpec.label} — ${finishSpec.subtitle}`}>
            <div className="swatch-row" role="group" aria-label="Surface Finish">
              {ALL_FINISH_IDS.map((fid) => {
                const spec = FINISH_PRESETS[fid];
                return (
                  <button
                    key={fid}
                    className={`swatch-dot ${finish === fid ? 'active' : ''}`}
                    onClick={() => setFinish(fid)}
                    title={`${spec.label} — ${spec.subtitle}`}
                    aria-label={spec.label}
                  >
                    <span style={{ background: spec.swatchGradient }} />
                  </button>
                );
              })}
            </div>
            <span className="strip-label">{finishSpec.label}</span>
          </div>
        </div>

        {/* Center: Context Chip + Inline Timeline + Mode Selector Dock */}
        <div className="hud-bottom-slot slot-center">
          {inspectedPart && (
            <div className="context-chip">
              <span className="context-dot" />
              <span className="context-name">{PART_LABELS[inspectedPart]}</span>
              <button
                className="context-action"
                onClick={() =>
                  setIsolatedPart(isolatedPart === inspectedPart ? null : inspectedPart)
                }
              >
                {isolatedPart === inspectedPart ? 'Show All' : 'Isolate'}
              </button>
            </div>
          )}

          {showTimeline && (
            <div className="timeline-bar">
              <span className="tl-stage">{stageInfo.label}</span>
              <input
                type="range"
                min={0}
                max={1}
                step={0.005}
                value={transform.progress}
                onChange={(e) => setScrubProgress(parseFloat(e.target.value))}
                aria-label="Transformation progress"
              />
              <span className="tl-pct">{Math.round(transform.progress * 100)}%</span>
              <button
                className="tl-btn"
                onClick={togglePlayPause}
                title="Play / Pause transition"
              >
                {transform.isTransitioning && !transform.isPaused ? '❚❚' : '▶'}
              </button>
              <button
                className="tl-btn"
                onClick={reverseActiveTransition}
                title="Reverse transition"
              >
                ⇄
              </button>
            </div>
          )}

          <div className="mode-dock" role="group" aria-label="Batpod transformation modes">
            {MODES.map((m) => {
              const isActive = !isExploded && activeModeId === m.id;
              return (
                <button
                  key={m.id}
                  className={`dock-mode ${isActive ? 'active' : ''}`}
                  style={{ '--item-accent': m.accent } as React.CSSProperties}
                  onClick={() => selectMode(m.id)}
                >
                  <div className="dock-thumb">
                    <img src={m.thumb} alt="" loading="eager" />
                  </div>
                  <div className="dock-copy">
                    <div className="dock-title-row">
                      <span className="dock-name">{m.name}</span>
                      <kbd>{m.keycap}</kbd>
                    </div>
                    <span className="dock-detail">{m.detail}</span>
                  </div>
                </button>
              );
            })}

            {isCombatArmed && (
              <button
                className="dock-fire-btn"
                onClick={fireCannons}
                title="Test-fire twin 40mm autocannons (Space)"
              >
                <span className="btn-icon">
                  <IconCrosshair />
                </span>
                <span>FIRE</span>
              </button>
            )}
          </div>
        </div>

        {/* Right: Compact Live Telemetry Readout Pill */}
        <div className="hud-bottom-slot slot-right">
          <button
            className="glass-bar stats-strip"
            onClick={() => setActiveFooterTab('telemetry')}
            title="Open full 12-channel mechanical telemetry"
          >
            <div className="micro-stat">
              <span className="ms-val">{Math.round(telemetry.vehicleSpeedKmh)}</span>
              <span className="ms-unit">km/h</span>
            </div>
            <span className="group-divider" />
            <div className="micro-stat">
              <span className="ms-val">{telemetry.wheelbaseM.toFixed(2)}</span>
              <span className="ms-unit">m</span>
            </div>
            <span className="group-divider" />
            <div className="micro-stat">
              <span className="ms-val">
                {Math.abs(telemetry.hubPivotAngleDeg) > 1
                  ? `${telemetry.hubPivotAngleDeg.toFixed(0)}°`
                  : `${telemetry.rideHeightMm.toFixed(0)}`}
              </span>
              <span className="ms-unit">
                {Math.abs(telemetry.hubPivotAngleDeg) > 1 ? 'hub' : 'mm'}
              </span>
            </div>
          </button>
        </div>
      </div>
    </div>
  );
}
