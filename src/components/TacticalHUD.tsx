import { ALL_FINISH_IDS, FINISH_PRESETS } from '../core/finishes';
import {
  ALL_CAMERA_PRESET_IDS,
  ALL_PART_IDS,
  PART_LABELS,
  TRANSFORMATION_SPEC,
} from '../core/spec-loader';
import type { CameraPresetId, FooterTabId, ModeId, PartId } from '../core/types';
import { assetUrl } from '../core/assets';
import { useBatpodStore } from '../simulation/store';

interface ModeCardMeta {
  readonly id: ModeId;
  readonly title: string;
  readonly subtitle: string;
  readonly thumb: string;
  readonly topSpeedKmh: number;
  readonly stealthRangeKm: number;
  readonly weightKg: number;
  readonly accelZeroHundred: string;
}

const MODE_CARDS: readonly ModeCardMeta[] = [
  {
    id: 'cruise',
    title: 'STANDARD',
    subtitle: 'Core Pursuit',
    thumb: assetUrl('/thumbs/cruise.png'),
    topSpeedKmh: 320,
    stealthRangeKm: 280,
    weightKg: 600,
    accelZeroHundred: '2.8s',
  },
  {
    id: 'pursuit',
    title: 'PURSUIT MODE',
    subtitle: 'High-Speed Aero',
    thumb: assetUrl('/thumbs/pursuit.png'),
    topSpeedKmh: 355,
    stealthRangeKm: 240,
    weightKg: 585,
    accelZeroHundred: '2.4s',
  },
  {
    id: 'combat',
    title: 'COMBAT MODE',
    subtitle: 'Weapon Systems',
    thumb: assetUrl('/thumbs/combat.png'),
    topSpeedKmh: 300,
    stealthRangeKm: 250,
    weightKg: 690,
    accelZeroHundred: '3.1s',
  },
  {
    id: 'crab_strafe',
    title: 'TACTICAL CRAB',
    subtitle: '90° Hub-Pivot',
    thumb: assetUrl('/thumbs/crab_strafe.png'),
    topSpeedKmh: 95,
    stealthRangeKm: 310,
    weightKg: 655,
    accelZeroHundred: '3.0s',
  },
];

const CAMERA_SHORT_LABELS: Record<CameraPresetId, string> = {
  hero_orbit: 'HERO',
  low_wheel: 'WHEEL',
  chase_sim: 'CHASE',
  cockpit_hud: 'COCKPIT',
  weapons_close: 'WEAPONS',
};

const STAGE_LABELS: Record<string, string> = {
  LOCKED: 'LOCKED',
  STAGE_A_STOW: '01 STOW',
  STAGE_B_REPOSITION: '02 SPINE',
  STAGE_C_OPEN: '03 CLEAR',
  STAGE_D_DEPLOY: '04 DEPLOY',
};

function BatEmblemIcon({ className }: { readonly className?: string }) {
  return (
    <svg className={className} viewBox="0 0 64 26" fill="currentColor" aria-hidden="true">
      <path d="M32 23.5c-2.2-4.6-6.2-6.8-11.2-6.8-3.6 0-6.6 1.5-8.9 4C9.8 14.3 5.7 10.6 1 9.5 6.8 6.4 13.5 5 20.6 5.2c1.4 3.5 3.6 5.1 6.1 5.1 1.4 0 2.5-.9 2.9-2.5L30.8 2l1.2 3.2L33.2 2l1.2 5.8c.4 1.6 1.5 2.5 2.9 2.5 2.5 0 4.7-1.6 6.1-5.1 7.1-.2 13.8 1.2 19.6 4.3-4.7 1.1-8.8 4.8-10.9 11.2-2.3-2.5-5.3-4-8.9-4-5 0-9 2.2-11.2 6.8z" />
    </svg>
  );
}

function WayneLogoMark() {
  return (
    <svg className="wayne-w-mark" viewBox="0 0 46 28" fill="currentColor" aria-hidden="true">
      <path d="M2 2h7.6l4.6 15.8L19.4 2h7.2l5.2 15.8L36.4 2H44l-8.4 24h-7.4L23 10.8 17.8 26h-7.4L2 2z" />
    </svg>
  );
}

function BlueprintWatermark({ wheelbaseMm }: { readonly wheelbaseMm: number }) {
  return (
    <div className="blueprint-layer" aria-hidden="true">
      <div className="bp-left-callout">
        <span className="bp-orange-diamond" />
        <div className="bp-callout-text">
          <div>WAYNETECH</div>
          <div>TACTICAL</div>
          <div>PURSUIT</div>
          <div>VEHICLE</div>
        </div>
        <div className="bp-leader-line" />
      </div>

      <div className="bp-center-schematic">
        <div className="bp-dim-top">
          <span className="bp-dim-tick" />
          <span className="bp-dim-line" />
          <span className="bp-dim-label">{wheelbaseMm} mm</span>
          <span className="bp-dim-line" />
          <span className="bp-dim-tick" />
        </div>
        <svg className="bp-svg" viewBox="0 0 360 118" fill="none" stroke="currentColor" strokeWidth="0.9">
          {/* Technical orthographic wireframe silhouette */}
          <circle cx="62" cy="74" r="34" />
          <circle cx="62" cy="74" r="22" strokeDasharray="3 3" />
          <circle cx="62" cy="74" r="10" />
          <circle cx="298" cy="74" r="34" />
          <circle cx="298" cy="74" r="22" strokeDasharray="3 3" />
          <circle cx="298" cy="74" r="10" />
          {/* Overhead portal swingarms & spine */}
          <path d="M62 34 L126 34 L144 58 L224 58 L244 34 L298 34" strokeWidth="1.2" />
          <path d="M62 34 L62 74 M298 34 L298 74" strokeDasharray="2 2" />
          <path d="M112 62 L248 62 L238 92 L122 92 Z" />
          <path d="M136 52 L176 42 L218 46 L234 58" />
          <line x1="16" y1="108" x2="344" y2="108" strokeDasharray="4 4" opacity="0.55" />
        </svg>
        <div className="bp-dim-right">
          <span>899 mm</span>
        </div>
      </div>

      <div className="bp-right-callout">
        <div className="bp-right-title">BATPOD</div>
        <div className="bp-right-sub">
          PURSUIT
          <br />
          INFILTRATION
          <br />
          RESPONSE
        </div>
        <span className="bp-orange-bar" />
      </div>
    </div>
  );
}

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
  const setInputPartial = useBatpodStore((s) => s.setInputPartial);
  const fireCannons = useBatpodStore((s) => s.fireCannons);
  const resetSimulation = useBatpodStore((s) => s.resetSimulation);

  const activeModeId: ModeId = transform.isTransitioning ? transform.targetMode : transform.currentMode;
  const activeMeta = MODE_CARDS.find((m) => m.id === activeModeId) ?? MODE_CARDS[0];
  const finishSpec = FINISH_PRESETS[finish];
  const isDriving = telemetry.vehicleSpeedKmh > 0.8 || Math.abs(physics.yawRateRadS) > 0.05;
  const isCombatArmed = transform.currentMode === 'combat' && !transform.isTransitioning;
  const isCrabActive = transform.currentMode === 'crab_strafe' && !transform.isTransitioning;
  const isExploded = explodedAmount > 0.08;

  const wheelbaseMm = Math.round(telemetry.wheelbaseM * 1000);
  const rideDeltaMm = Math.round(telemetry.rideHeightMm - 190);
  const wheelbaseDeltaMm = wheelbaseMm - 2150;

  // Dynamic orange-dot telemetry pills matching batman.mp4's live status ribbon
  const statusPills: Array<{ label: string; value: string; alert?: boolean }> = [];
  if (isExploded) {
    statusPills.push({ label: 'ASSEMBLY', value: `EXPLODED ${Math.round(explodedAmount * 100)}%` });
  }
  statusPills.push({
    label: 'RIDE HEIGHT',
    value: rideDeltaMm === 0 ? 'NOMINAL 190 MM' : `${rideDeltaMm > 0 ? '+' : ''}${rideDeltaMm} MM`,
  });
  if (Math.abs(wheelbaseDeltaMm) > 2) {
    statusPills.push({
      label: 'WHEELBASE',
      value: `+${wheelbaseDeltaMm} MM`,
    });
  }
  statusPills.push({
    label: 'HUBS',
    value:
      Math.abs(telemetry.hubPivotAngleDeg) > 1
        ? `${telemetry.hubPivotAngleDeg.toFixed(0)}° OMNI-STRAFE`
        : '0° LOCKED',
  });
  statusPills.push({
    label: 'WEAPONS',
    value: isCombatArmed
      ? '40MM ARMED + GRAPPLE UP'
      : transform.targetMode === 'combat' && transform.isTransitioning
        ? 'DEPLOYING'
        : 'STOWED',
    alert: isCombatArmed,
  });
  if (activeModeId === 'pursuit') {
    statusPills.push({ label: 'SADDLE', value: 'PRONE 22° · THRUSTER OPEN' });
  }
  if (telemetry.activeInterlockBadge.severity !== 'CLEAR') {
    statusPills.push({
      label: 'INTERLOCK',
      value: telemetry.activeInterlockBadge.code.replace(/_/g, ' '),
      alert: true,
    });
  }

  const showScrubberBar =
    transform.isTransitioning || transform.isScrubbing || activeFooterTab === 'technology';

  const openDrawerTab = (tab: FooterTabId) => {
    if (configDrawerOpen && activeFooterTab === tab) {
      setConfigDrawerOpen(false);
    } else {
      setActiveFooterTab(tab);
    }
  };

  return (
    <div className="wayne-hud">
      {/* Subtle architectural CAD blueprint watermark behind center 3D viewport */}
      <BlueprintWatermark wheelbaseMm={wheelbaseMm} />

      {/* =================================================================== */}
      {/* TOP ARCHITECTURAL NAVIGATION BAR                                     */}
      {/* =================================================================== */}
      <header className="wayne-topbar">
        <div className="wayne-brand" onClick={() => resetCamera()} title="Double-click or click to reset view">
          <WayneLogoMark />
          <div className="wayne-brand-text">
            <span className="wayne-brand-main">WAYNE</span>
            <span className="wayne-brand-sub">ENTERPRISES</span>
          </div>
        </div>

        <nav className="wayne-nav" aria-label="Primary sections">
          <button
            className={`wayne-nav-link ${!configDrawerOpen && activeFooterTab === 'configure' ? 'active' : ''}`}
            onClick={() => setConfigDrawerOpen(false)}
          >
            CONFIGURE
          </button>
          <button
            className={`wayne-nav-link ${configDrawerOpen && activeFooterTab === 'performance' ? 'active' : ''}`}
            onClick={() => openDrawerTab('performance')}
          >
            DRIVE SIM
          </button>
          <button
            className={`wayne-nav-link ${configDrawerOpen && activeFooterTab === 'technology' ? 'active' : ''}`}
            onClick={() => openDrawerTab('technology')}
          >
            MECHANICS
          </button>
          <button
            className={`wayne-nav-link ${configDrawerOpen && activeFooterTab === 'telemetry' ? 'active' : ''}`}
            onClick={() => openDrawerTab('telemetry')}
          >
            TELEMETRY
          </button>
          <button
            className={`wayne-nav-link ${studioTheme === 'batcave_dark' ? 'active' : ''}`}
            onClick={toggleStudioTheme}
            title="Toggle Clean-Room Studio Light / Gotham Batcave Dark (Key B)"
          >
            {studioTheme === 'studio_light' ? 'BATCAVE' : 'STUDIO'}
          </button>
        </nav>

        <div className="wayne-top-actions">
          <div className="wayne-cam-pills" title="Cycle camera presets (Key C)">
            {ALL_CAMERA_PRESET_IDS.map((pid) => (
              <button
                key={pid}
                className={`wayne-cam-pill ${cameraPreset === pid ? 'active' : ''}`}
                onClick={() => setCameraPreset(pid)}
              >
                {CAMERA_SHORT_LABELS[pid]}
              </button>
            ))}
          </div>

          <button
            className={`wayne-icon-btn ${xrayMode ? 'active' : ''}`}
            onClick={toggleXrayMode}
            title="Toggle Mechanical X-Ray & 62-Joint Skeleton (Key X)"
          >
            X-RAY
          </button>

          <button
            className={`wayne-icon-btn ${!audioMuted ? 'active' : ''}`}
            onClick={toggleAudioMuted}
            title="Toggle Procedural WebAudio Foley"
          >
            {audioMuted ? 'SFX OFF' : 'SFX ON'}
          </button>

          <button
            className={`wayne-configure-cta ${configDrawerOpen ? 'open' : ''}`}
            onClick={() => setConfigDrawerOpen(!configDrawerOpen)}
          >
            <BatEmblemIcon className="cta-bat-icon" />
            <span>{configDrawerOpen ? 'CLOSE' : 'CONFIGURE'}</span>
            <span className="cta-arrow">{configDrawerOpen ? '×' : '→'}</span>
          </button>
        </div>
      </header>

      {/* =================================================================== */}
      {/* LEFT HERO COLUMN (Headline, KPIs, Finish & Trim, Dark Gotham Card)  */}
      {/* =================================================================== */}
      <aside className="wayne-left-col">
        <div className="hero-block">
          <div className="hero-eyebrow">
            WAYNE ENTERPRISES <span className="eyebrow-slash">//</span> BATPOD MK-IV
          </div>
          <h1 className="hero-title">
            GOTHAM
            <br />
            MOVES
            <br />
            FASTER
            <br />
            IN DARKNESS.<span className="hero-slash">/</span>
          </h1>
          <p className="hero-sub">
            TACTICAL ENGINEERING.
            <br />A SAFER GOTHAM.
          </p>

          <div className="hero-kpis">
            <div className="hero-kpi">
              <span className="kpi-label">0-100 km/h</span>
              <span className="kpi-val">{activeMeta.accelZeroHundred}</span>
            </div>
            <div className="hero-kpi">
              <span className="kpi-label">{isDriving ? 'LIVE SPEED' : 'TOP SPEED'}</span>
              <span className="kpi-val">
                {isDriving ? Math.round(telemetry.vehicleSpeedKmh) : activeMeta.topSpeedKmh}
                <small>km/h</small>
              </span>
            </div>
            <div className="hero-kpi">
              <span className="kpi-label">RANGE (STEALTH)</span>
              <span className="kpi-val">
                {activeMeta.stealthRangeKm}
                <small>km</small>
              </span>
            </div>
          </div>

          <div className="orbit-hint">
            <span className="orbit-hint-icon">⟳</span>
            <span>
              DRAG TO ORBIT · SCROLL TO ZOOM
              <br />
              RIGHT-DRAG TO PAN · DOUBLE-CLICK RESET
              <br />
              WASD DRIVE · 1-4 MODES · SPACE FIRE/BRAKE
            </span>
          </div>
        </div>

        {/* FINISH & TRIM Live PBR Swatch Card */}
        <div className="chamfer-card finish-card">
          <div className="card-kicker">FINISH &amp; TRIM</div>
          <div className="finish-swatches">
            {ALL_FINISH_IDS.map((fid) => {
              const spec = FINISH_PRESETS[fid];
              return (
                <button
                  key={fid}
                  className={`finish-swatch ${finish === fid ? 'active' : ''}`}
                  onClick={() => setFinish(fid)}
                  title={`${spec.label} — ${spec.subtitle}`}
                  aria-label={spec.label}
                >
                  <span className="swatch-fill" style={{ background: spec.swatchGradient }} />
                </button>
              );
            })}
          </div>
          <div className="finish-name-row">
            <span className="finish-name">{finishSpec.label}</span>
            <span className="finish-sub">{finishSpec.subtitle}</span>
          </div>
        </div>

        {/* Bottom-Left Dark Gotham Accent Card */}
        <div className="dark-card gotham-film-card">
          <div className="gotham-skyline" aria-hidden="true" />
          <div className="dark-card-content">
            <div className="gotham-quote">
              A DARKER
              <br />
              GOTHAM.
              <br />A SAFER
              <br />
              TOMORROW.
            </div>
            <button
              className={`gotham-play-btn ${demoTourActive ? 'active' : ''}`}
              onClick={toggleDemoTour}
            >
              <span className="play-dot">{demoTourActive ? '■' : '▶'}</span>
              <span>{demoTourActive ? 'STOP SHOWCASE' : 'AUTO SHOWCASE'}</span>
            </button>
          </div>
        </div>
      </aside>

      {/* =================================================================== */}
      {/* RIGHT COLUMN: 4 CHAMFERED SPEC CARDS + BOTTOM-RIGHT CTA             */}
      {/* (Replaced smoothly by Engineering Drawer when CONFIGURE is open)    */}
      {/* =================================================================== */}
      {!configDrawerOpen ? (
        <aside className="wayne-right-col">
          <button
            className="chamfer-card spec-card"
            onClick={() => setActiveFooterTab('technology')}
          >
            <div className="spec-icon-wrap">
              <BatEmblemIcon className="spec-bat-svg" />
            </div>
            <div className="spec-body">
              <span className="spec-kicker">ARMOR SYSTEM</span>
              <span className="spec-value">WayneTech Composite</span>
              <span className="spec-meta">62 Mechanical Joints · 0.0mm Fit</span>
            </div>
            <span className="spec-chevron">›</span>
          </button>

          <button
            className="chamfer-card spec-card"
            onClick={() => setActiveFooterTab('telemetry')}
          >
            <div className="spec-icon-wrap">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="spec-svg">
                <path d="M4 17a8 8 0 0 1 16 0" />
                <path d="M7.5 17a4.5 4.5 0 0 1 9 0" />
                <circle cx="12" cy="17" r="1.5" fill="currentColor" />
              </svg>
            </div>
            <div className="spec-body">
              <span className="spec-kicker">HYDRAULIC MANIFOLD</span>
              <span className="spec-value">{telemetry.hydraulicPressureBar.toFixed(0)} bar</span>
              <span className="spec-meta">
                WB {telemetry.wheelbaseM.toFixed(2)} m · Ride {telemetry.rideHeightMm.toFixed(0)} mm
              </span>
            </div>
            <span className="spec-chevron">›</span>
          </button>

          <button
            className="chamfer-card spec-card"
            onClick={() => setActiveFooterTab('performance')}
          >
            <div className="spec-icon-wrap">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="spec-svg">
                <path d="M5 18a9 9 0 1 1 14 0" />
                <path d="M12 13l4-4" />
                <circle cx="12" cy="13" r="1.5" fill="currentColor" />
              </svg>
            </div>
            <div className="spec-body">
              <span className="spec-kicker">{isDriving ? 'GROUND VELOCITY' : 'TOP SPEED'}</span>
              <span className="spec-value">
                {isDriving ? `${telemetry.vehicleSpeedKmh.toFixed(0)} km/h` : `${activeMeta.topSpeedKmh} km/h`}
              </span>
              <span className="spec-meta">
                Turbine {(telemetry.turbineRpm / 1000).toFixed(1)}k RPM · {activeMeta.subtitle}
              </span>
            </div>
            <span className="spec-chevron">›</span>
          </button>

          <button
            className="chamfer-card spec-card"
            onClick={() => setActiveFooterTab('telemetry')}
          >
            <div className="spec-icon-wrap">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="spec-svg">
                <circle cx="12" cy="12" r="3" />
                <path d="M12 2v3M12 19v3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M2 12h3M19 12h3M4.9 19.1L7 17M17 7l2.1-2.1" />
              </svg>
            </div>
            <div className="spec-body">
              <span className="spec-kicker">COMBAT MASS &amp; LOCK</span>
              <span className="spec-value">{activeMeta.weightKg} kg</span>
              <span className={`spec-meta ${telemetry.activeInterlockBadge.severity !== 'CLEAR' ? 'warn' : ''}`}>
                {telemetry.lockPinStatus.replace(/_/g, ' ')} · {telemetry.activeInterlockBadge.severity}
              </span>
            </div>
            <span className="spec-chevron">›</span>
          </button>

          {/* Bottom-Right Dark CTA Card */}
          <div className="dark-card configure-cta-card" onClick={() => setActiveFooterTab('performance')}>
            <div className="gotham-skyline right" aria-hidden="true" />
            <div className="cta-card-inner">
              <div className="cta-card-eyebrow">BATPOD</div>
              <div className="cta-card-title">
                CONFIGURE
                <br />
                YOUR BATPOD
              </div>
              <div className="cta-card-footer">
                <span className="cta-dash" />
                <BatEmblemIcon className="cta-card-bat" />
                <span className="cta-orange-box">→</span>
              </div>
            </div>
          </div>
        </aside>
      ) : (
        /* ================================================================= */
        /* EXPANDED WAYNETECH ENGINEERING, SIMULATOR & DIAGNOSTICS DRAWER    */
        /* ================================================================= */
        <aside className="wayne-drawer">
          <div className="drawer-header">
            <div className="drawer-tabs">
              <button
                className={`drawer-tab ${activeFooterTab === 'performance' ? 'active' : ''}`}
                onClick={() => setActiveFooterTab('performance')}
              >
                SIMULATOR
              </button>
              <button
                className={`drawer-tab ${activeFooterTab === 'technology' ? 'active' : ''}`}
                onClick={() => setActiveFooterTab('technology')}
              >
                MECHANICS
              </button>
              <button
                className={`drawer-tab ${activeFooterTab === 'telemetry' ? 'active' : ''}`}
                onClick={() => setActiveFooterTab('telemetry')}
              >
                TELEMETRY
              </button>
            </div>
            <button className="drawer-close" onClick={() => setConfigDrawerOpen(false)} title="Close drawer">
              ×
            </button>
          </div>

          <div className="drawer-body">
            {/* Interlock Banner */}
            <div className={`interlock-strip sev-${telemetry.activeInterlockBadge.severity.toLowerCase()}`}>
              <span className="interlock-dot" />
              <span className="interlock-text">{telemetry.activeInterlockBadge.message}</span>
            </div>

            {activeFooterTab === 'performance' && (
              <div className="drawer-section">
                <div className="section-head">
                  <span>DRIVE &amp; PHYSICS SIMULATOR</span>
                  <button className="mini-pill" onClick={resetSimulation}>
                    RESET
                  </button>
                </div>

                <label className="slider-field">
                  <div className="slider-row">
                    <span>THROTTLE (W)</span>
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

                <label className="slider-field">
                  <div className="slider-row">
                    <span>BRAKE &amp; DIVE (S)</span>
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

                <label className="slider-field">
                  <div className="slider-row">
                    <span>{isCrabActive ? 'LATERAL CRAB STRAFE (A/D)' : 'STEERING & LEAN (A/D)'}</span>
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
                  <label className="slider-field">
                    <div className="slider-row">
                      <span>ZERO-RADIUS YAW SPIN (Q/E)</span>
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

                <div className="drawer-btn-grid">
                  <button
                    className={`drawer-toggle ${input.roadTestEnabled ? 'active' : ''}`}
                    onClick={() => setInputPartial({ roadTestEnabled: !input.roadTestEnabled })}
                  >
                    {input.roadTestEnabled ? '● ROAD BUMPS ON' : '○ ROAD BUMPS'}
                  </button>
                  <button
                    className={`drawer-toggle ${input.airBrakeManual ? 'active' : ''}`}
                    onClick={() => setInputPartial({ airBrakeManual: !input.airBrakeManual })}
                  >
                    {input.airBrakeManual ? '● AIR-BRAKE 42°' : '○ AIR-BRAKE'}
                  </button>
                </div>

                {input.roadTestEnabled && (
                  <label className="slider-field">
                    <div className="slider-row">
                      <span>BUMP AMPLITUDE</span>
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
                  <div className="combat-box">
                    <div className="section-head">
                      <span>40MM AUTOCANNON GIMBALS</span>
                      <button className="fire-btn" onClick={fireCannons}>
                        TEST FIRE [SPACE]
                      </button>
                    </div>
                    <label className="slider-field">
                      <div className="slider-row">
                        <span>GIMBAL AZIMUTH</span>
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
                    <label className="slider-field">
                      <div className="slider-row">
                        <span>GIMBAL ELEVATION</span>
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
              </div>
            )}

            {activeFooterTab === 'technology' && (
              <div className="drawer-section">
                <div className="section-head">
                  <span>TRANSFORMATION TIMELINE</span>
                  <span className="stage-tag">{STAGE_LABELS[transform.activeStage] ?? transform.activeStage}</span>
                </div>

                <label className="slider-field">
                  <div className="slider-row">
                    <span>MANUAL SCRUBBER</span>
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

                <div className="drawer-btn-grid">
                  <button className="drawer-toggle" onClick={togglePlayPause}>
                    {transform.isTransitioning && !transform.isPaused ? '❚❚ PAUSE' : '▶ PLAY'}
                  </button>
                  <button className="drawer-toggle" onClick={reverseActiveTransition}>
                    ⇄ REVERSE
                  </button>
                </div>

                <div className="section-head" style={{ marginTop: 12 }}>
                  <span>CAD ASSEMBLY INSPECTOR</span>
                  <span className="stage-tag">6 SUBSYSTEMS</span>
                </div>

                <label className="slider-field">
                  <div className="slider-row">
                    <span>EXPLODED VIEW</span>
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

                <div className="drawer-btn-grid">
                  <button
                    className={`drawer-toggle ${xrayMode ? 'active' : ''}`}
                    onClick={toggleXrayMode}
                  >
                    {xrayMode ? '● X-RAY SKELETON ON' : '○ X-RAY SKELETON'}
                  </button>
                  <button className="drawer-toggle" onClick={toggleStudioTheme}>
                    {studioTheme === 'studio_light' ? '☾ BATCAVE DARK' : '☀ STUDIO LIGHT'}
                  </button>
                </div>

                <div className="part-chip-grid">
                  <button
                    className={`part-chip ${isolatedPart === null ? 'active' : ''}`}
                    onClick={() => setIsolatedPart(null)}
                  >
                    ALL PARTS
                  </button>
                  {ALL_PART_IDS.map((pid: PartId) => (
                    <button
                      key={pid}
                      className={`part-chip ${isolatedPart === pid ? 'active' : ''}`}
                      onClick={() => setIsolatedPart(isolatedPart === pid ? null : pid)}
                    >
                      {PART_LABELS[pid].split(' ')[0].toUpperCase()}
                    </button>
                  ))}
                </div>

                {(selectedPart || hoveredPart) && (
                  <div className="selected-part-bar">
                    <span>INSPECTING:</span>
                    <strong>{PART_LABELS[selectedPart ?? hoveredPart!]}</strong>
                  </div>
                )}
              </div>
            )}

            {activeFooterTab === 'telemetry' && (
              <div className="drawer-section">
                <div className="section-head">
                  <span>12-CHANNEL MECHANICAL TELEMETRY</span>
                  <span className="stage-tag">
                    {TRANSFORMATION_SPEC.modes[activeModeId].label.split('/')[0].trim().toUpperCase()}
                  </span>
                </div>

                <div className="telemetry-grid">
                  <div className="t-cell">
                    <span>GROUND SPEED</span>
                    <strong>{telemetry.vehicleSpeedKmh.toFixed(1)} km/h</strong>
                  </div>
                  <div className="t-cell">
                    <span>TURBINE CORE</span>
                    <strong>{Math.round(telemetry.turbineRpm).toLocaleString()} RPM</strong>
                  </div>
                  <div className="t-cell">
                    <span>HYD MANIFOLD</span>
                    <strong>{telemetry.hydraulicPressureBar.toFixed(0)} bar</strong>
                  </div>
                  <div className="t-cell">
                    <span>WHEELBASE</span>
                    <strong>{telemetry.wheelbaseM.toFixed(3)} m</strong>
                  </div>
                  <div className="t-cell">
                    <span>RIDE HEIGHT</span>
                    <strong>{telemetry.rideHeightMm.toFixed(0)} mm</strong>
                  </div>
                  <div className="t-cell">
                    <span>GROUND ERR</span>
                    <strong>{telemetry.contactErrorMm.toFixed(3)} mm</strong>
                  </div>
                  <div className="t-cell">
                    <span>FRONT SUSP</span>
                    <strong>{telemetry.suspensionTravelFrontMm.toFixed(1)} mm</strong>
                  </div>
                  <div className="t-cell">
                    <span>REAR SUSP</span>
                    <strong>{telemetry.suspensionTravelRearMm.toFixed(1)} mm</strong>
                  </div>
                  <div className="t-cell">
                    <span>FRONT SHOCK</span>
                    <strong>{(telemetry.frontShockStrokeRatio * 100).toFixed(1)}%</strong>
                  </div>
                  <div className="t-cell">
                    <span>REAR SHOCK</span>
                    <strong>{(telemetry.rearShockStrokeRatio * 100).toFixed(1)}%</strong>
                  </div>
                  <div className="t-cell">
                    <span>HUB PIVOT</span>
                    <strong>{telemetry.hubPivotAngleDeg.toFixed(1)}°</strong>
                  </div>
                  <div className="t-cell">
                    <span>AERO FLAP</span>
                    <strong>{telemetry.airBrakeFlapDeg.toFixed(1)}°</strong>
                  </div>
                </div>
              </div>
            )}
          </div>
        </aside>
      )}

      {/* =================================================================== */}
      {/* BOTTOM CENTER: STATUS PILLS, SCRUBBER & 5-CARD MODE SELECTOR        */}
      {/* =================================================================== */}
      <section className="wayne-bottom-deck">
        {/* Live orange-dot status pill ribbon */}
        <div className="status-ribbon">
          {statusPills.map((pill) => (
            <span key={pill.label} className={`status-pill ${pill.alert ? 'alert' : ''}`}>
              <span className="pill-dot" />
              <span className="pill-key">{pill.label}</span>
              <strong className="pill-val">{pill.value}</strong>
            </span>
          ))}
        </div>

        {/* Inline slim timeline scrubber when transitioning or inspecting mechanics */}
        {showScrubberBar && (
          <div className="inline-scrubber">
            <span className="scrub-stage">{STAGE_LABELS[transform.activeStage] ?? 'TRANSIT'}</span>
            <input
              type="range"
              min={0}
              max={1}
              step={0.005}
              value={transform.progress}
              onChange={(e) => setScrubProgress(parseFloat(e.target.value))}
              aria-label="Transformation timeline scrubber"
            />
            <span className="scrub-pct">{Math.round(transform.progress * 100)}%</span>
            <button className="scrub-mini-btn" onClick={togglePlayPause}>
              {transform.isTransitioning && !transform.isPaused ? '❚❚' : '▶'}
            </button>
          </div>
        )}

        <div className="deck-divider">
          <span className="deck-line" />
          <span className="deck-title">// BATPOD //</span>
          <span className="deck-line" />
        </div>

        {/* 5-Card Mode Selector Deck (4 Mode Thumbnails + Custom/Explode Card) */}
        <div className="mode-cards-row">
          {MODE_CARDS.map((card) => {
            const isSelected = !isExploded && activeModeId === card.id;
            return (
              <button
                key={card.id}
                className={`mode-card ${isSelected ? 'active' : ''}`}
                onClick={() => selectMode(card.id)}
              >
                <div className="mode-thumb-wrap">
                  <img
                    src={card.thumb}
                    alt={`${card.title} configuration`}
                    className="mode-thumb-img"
                    loading="eager"
                  />
                </div>
                <div className="mode-card-title">{card.title}</div>
                <div className="mode-card-sub">{card.subtitle}</div>
              </button>
            );
          })}

          <button
            className={`mode-card custom-card ${isExploded ? 'active' : ''}`}
            onClick={toggleExplodedView}
          >
            <div className="custom-plus-box">{isExploded ? '⤡' : '+'}</div>
            <div className="mode-card-title">{isExploded ? 'ASSEMBLE' : 'EXPLODED'}</div>
            <div className="mode-card-sub">
              {isExploded ? 'Collapse 6 Parts' : 'Inspect Internals'}
            </div>
          </button>
        </div>
      </section>

      {/* =================================================================== */}
      {/* BOTTOM ARCHITECTURAL FOOTER                                          */}
      {/* =================================================================== */}
      <footer className="wayne-footer">
        <div className="footer-side">
          PROTECTING
          <br />
          WHAT MATTERS
        </div>

        <div className="footer-steps">
          {(
            [
              ['01', 'CONFIGURE', 'configure'],
              ['02', 'PERFORMANCE', 'performance'],
              ['03', 'TECHNOLOGY', 'technology'],
              ['04', 'TELEMETRY', 'telemetry'],
            ] as const
          ).map(([num, label, tab]) => {
            const isCurrent =
              tab === 'configure'
                ? !configDrawerOpen && activeFooterTab === 'configure'
                : configDrawerOpen && activeFooterTab === tab;
            return (
              <button
                key={tab}
                className={`footer-step ${isCurrent ? 'active' : ''}`}
                onClick={() => (tab === 'configure' ? setConfigDrawerOpen(false) : openDrawerTab(tab))}
              >
                <span className="step-num">{num}</span>
                <span className="step-label">{label}</span>
              </button>
            );
          })}
        </div>

        <div className="footer-side right">
          A SAFER GOTHAM
          <br />
          THROUGH INNOVATION
        </div>
      </footer>
    </div>
  );
}
