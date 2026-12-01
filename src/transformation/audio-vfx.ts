import * as THREE from 'three';
import { clamp, clamp01, lerp } from '../core/kinematics';
import { TRANSFORMATION_SPEC } from '../core/spec-loader';
import type { EmissiveMaterialTarget, EmissiveStateSpec, ModeId, Vec3 } from '../core/types';

export type EmissiveMaterialName =
  | 'MAT_EMISSIVE_CYAN'
  | 'MAT_EMISSIVE_AMBER'
  | 'MAT_EMISSIVE_HEADLIGHT'
  | 'MAT_EMISSIVE_TAIL';

export interface EvaluatedEmissiveChannel {
  readonly rgb: readonly [number, number, number];
  readonly intensity: number;
}

export type EvaluatedEmissiveMap = Readonly<Record<EmissiveMaterialName, EvaluatedEmissiveChannel>>;

export interface EmissiveEvalInput {
  readonly activeMode: ModeId;
  readonly isTransitioning: boolean;
  readonly timeS: number;
  readonly turbineRpm: number;
  readonly brakeInput: number;
  readonly decelG: number;
  readonly airBrakeFlapDeg: number;
  readonly cannonMuzzleFlash: number; // 0..1
}

function evalPatternScale(target: EmissiveMaterialTarget, timeS: number, turbineRpm: number): number {
  const minS = target.min_scale ?? 0.5;
  const maxS = target.max_scale ?? 1.0;
  const freq = target.freq_hz ?? 1.0;

  switch (target.pattern) {
    case 'steady':
    case 'steady_dim':
      return 1.0;
    case 'sine_pulse': {
      const s = 0.5 + 0.5 * Math.sin(2 * Math.PI * freq * timeS);
      return lerp(minS, maxS, s);
    }
    case 'square_soft_pulse': {
      const s = Math.sin(2 * Math.PI * freq * timeS);
      const shaped = 0.5 + 0.5 * Math.tanh(4.0 * s);
      return lerp(minS, maxS, shaped);
    }
    case 'double_strobe': {
      const phase = (timeS * freq) % 1.0;
      const pulse =
        (phase >= 0.0 && phase < 0.12) || (phase >= 0.22 && phase < 0.34) ? 1.0 : 0.0;
      return lerp(minS, maxS, pulse);
    }
    case 'turbine_rpm_coupled': {
      const norm = clamp01(turbineRpm / 42000);
      const lo = target.rpm_min_intensity_threejs ?? 0.65;
      const hi = target.rpm_max_intensity_threejs ?? 3.2;
      const base = target.intensity_threejs ?? 1.2;
      return lerp(lo, hi, norm) / Math.max(base, 1e-4);
    }
    default:
      return 1.0;
  }
}

function evalChannel(
  target: EmissiveMaterialTarget,
  timeS: number,
  turbineRpm: number,
  fallbackRgb: Vec3 = [1, 1, 1],
): EvaluatedEmissiveChannel {
  const rgb = target.rgb ?? fallbackRgb;
  const baseIntensity = target.intensity_threejs ?? 1.0;
  const scale = evalPatternScale(target, timeS, turbineRpm);
  return {
    rgb: [rgb[0], rgb[1], rgb[2]],
    intensity: Math.max(0, baseIntensity * scale),
  };
}

/**
 * Pure emissive controller implementing T3's dynamic LED, mode-color, strobe, and braking overlay rules.
 */
export function evaluateEmissiveStates(input: EmissiveEvalInput): EvaluatedEmissiveMap {
  const states = TRANSFORMATION_SPEC.emissive_states.states;
  const stateKey = input.isTransitioning ? 'in_transit' : `locked_${input.activeMode}`;
  const activeSpec: EmissiveStateSpec = states[stateKey] ?? states['locked_cruise'];
  const brakingSpec: EmissiveStateSpec | undefined = states['braking'];

  let cyan = evalChannel(activeSpec.MAT_EMISSIVE_CYAN, input.timeS, input.turbineRpm);
  let amber = evalChannel(activeSpec.MAT_EMISSIVE_AMBER, input.timeS, input.turbineRpm);
  let headlight = evalChannel(activeSpec.MAT_EMISSIVE_HEADLIGHT, input.timeS, input.turbineRpm);
  let tail = evalChannel(activeSpec.MAT_EMISSIVE_TAIL, input.timeS, input.turbineRpm);

  // Dynamic braking overlay
  if (brakingSpec && (input.brakeInput > 0.05 || input.decelG > 0.2)) {
    const brakeBlend = clamp01(Math.max(input.brakeInput, input.decelG / 0.8));
    const tailBrake = brakingSpec.MAT_EMISSIVE_TAIL;
    const hardThreshold = tailBrake.hard_brake_threshold_g ?? 0.65;
    let tailScale = 1.0;
    if (input.decelG >= hardThreshold) {
      const f = tailBrake.freq_hz ?? 6.0;
      const pulse = 0.5 + 0.5 * Math.sin(2 * Math.PI * f * input.timeS);
      tailScale = lerp(tailBrake.min_scale ?? 0.65, tailBrake.max_scale ?? 1.18, pulse);
    }
    const targetTailIntensity = (tailBrake.intensity_threejs ?? 5.5) * tailScale;
    const brakeTailRgb = tailBrake.rgb ?? [1.0, 0.02, 0.01];
    tail = {
      rgb: [
        lerp(tail.rgb[0], brakeTailRgb[0], brakeBlend),
        lerp(tail.rgb[1], brakeTailRgb[1], brakeBlend),
        lerp(tail.rgb[2], brakeTailRgb[2], brakeBlend),
      ],
      intensity: lerp(tail.intensity, targetTailIntensity, brakeBlend),
    };

    if (input.decelG > (brakingSpec.MAT_EMISSIVE_AMBER.trigger_decel_g ?? 0.45) || input.airBrakeFlapDeg > 25) {
      const f = brakingSpec.MAT_EMISSIVE_AMBER.freq_hz ?? 5.0;
      const pulse = 0.5 + 0.5 * Math.sin(2 * Math.PI * f * input.timeS);
      const amberBrakeInt = (brakingSpec.MAT_EMISSIVE_AMBER.intensity_threejs ?? 2.25) * lerp(0.5, 1.1, pulse);
      amber = {
        rgb: [1.0, 0.42, 0.02],
        intensity: Math.max(amber.intensity, amberBrakeInt),
      };
    }
  }

  // Subtle amber/crimson muzzle flash boost when test-firing 40mm cannons in Combat
  if (input.cannonMuzzleFlash > 0.01) {
    amber = {
      rgb: [1.0, 0.55, 0.12],
      intensity: amber.intensity + input.cannonMuzzleFlash * 3.5,
    };
  }

  return {
    MAT_EMISSIVE_CYAN: cyan,
    MAT_EMISSIVE_AMBER: amber,
    MAT_EMISSIVE_HEADLIGHT: headlight,
    MAT_EMISSIVE_TAIL: tail,
  };
}

/**
 * Applies computed emissive colors and intensities directly to cached Three.js PBR materials.
 */
export function applyEmissiveMaterials(
  materialBuckets: ReadonlyMap<EmissiveMaterialName, THREE.MeshStandardMaterial[]>,
  evaluated: EvaluatedEmissiveMap,
): void {
  const keys: EmissiveMaterialName[] = [
    'MAT_EMISSIVE_CYAN',
    'MAT_EMISSIVE_AMBER',
    'MAT_EMISSIVE_HEADLIGHT',
    'MAT_EMISSIVE_TAIL',
  ];

  for (const key of keys) {
    const mats = materialBuckets.get(key);
    if (!mats || mats.length === 0) continue;
    const ch = evaluated[key];
    for (const mat of mats) {
      mat.emissive.setRGB(ch.rgb[0], ch.rgb[1], ch.rgb[2]);
      mat.emissiveIntensity = ch.intensity;
      mat.toneMapped = false;
    }
  }
}

// =============================================================================
// Procedural WebAudio API Foley & Turbine Synthesizer (Muted by default)
// =============================================================================

function dbToLinear(db: number): number {
  return Math.pow(10, db / 20);
}

export class BatpodAudioEngine {
  private ctx: AudioContext | null = null;
  private masterGain: GainNode | null = null;
  private whiteNoiseBuffer: AudioBuffer | null = null;
  private pinkNoiseBuffer: AudioBuffer | null = null;

  // Continuous turbine loop nodes
  private turbinePrimaryOsc: OscillatorNode | null = null;
  private turbineHarmonicOsc: OscillatorNode | null = null;
  private turbineNoiseSrc: AudioBufferSourceNode | null = null;
  private turbineNoiseFilter: BiquadFilterNode | null = null;
  private turbineGain: GainNode | null = null;

  private muted = true;
  private lastCueTimes = new Map<string, number>();

  public isMuted(): boolean {
    return this.muted;
  }

  public setMuted(nextMuted: boolean): void {
    this.muted = nextMuted;
    if (!nextMuted) {
      this.ensureInitialized();
      if (this.ctx && this.ctx.state === 'suspended') {
        void this.ctx.resume();
      }
    }
    if (this.masterGain && this.ctx) {
      const target = this.muted ? 0.0 : dbToLinear(-6.0);
      this.masterGain.gain.setTargetAtTime(target, this.ctx.currentTime, 0.03);
    }
  }

  private ensureInitialized(): void {
    if (this.ctx || typeof window === 'undefined') return;
    const AudioCtxCtor =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtxCtor) return;

    const ctx = new AudioCtxCtor();
    const master = ctx.createGain();
    master.gain.value = this.muted ? 0.0 : dbToLinear(-6.0);
    master.connect(ctx.destination);

    this.ctx = ctx;
    this.masterGain = master;
    this.whiteNoiseBuffer = this.createNoiseBuffer(ctx, 'white');
    this.pinkNoiseBuffer = this.createNoiseBuffer(ctx, 'pink');
    this.initTurbineLoop(ctx, master);
  }

  private createNoiseBuffer(ctx: AudioContext, kind: 'white' | 'pink'): AudioBuffer {
    const length = ctx.sampleRate * 2;
    const buffer = ctx.createBuffer(1, length, ctx.sampleRate);
    const data = buffer.getChannelData(0);

    if (kind === 'white') {
      for (let i = 0; i < length; i++) {
        data[i] = Math.random() * 2 - 1;
      }
      return buffer;
    }

    // Paul Kellet's pink noise filter
    let b0 = 0;
    let b1 = 0;
    let b2 = 0;
    let b3 = 0;
    let b4 = 0;
    let b5 = 0;
    let b6 = 0;
    for (let i = 0; i < length; i++) {
      const white = Math.random() * 2 - 1;
      b0 = 0.99886 * b0 + white * 0.0555179;
      b1 = 0.99332 * b1 + white * 0.0750759;
      b2 = 0.96900 * b2 + white * 0.1538520;
      b3 = 0.86650 * b3 + white * 0.3104856;
      b4 = 0.55000 * b4 + white * 0.5329522;
      b5 = -0.7616 * b5 - white * 0.0168980;
      data[i] = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + white * 0.5362) * 0.11;
      b6 = white * 0.115926;
    }
    return buffer;
  }

  private initTurbineLoop(ctx: AudioContext, dest: GainNode): void {
    const tGain = ctx.createGain();
    tGain.gain.value = 0.0001;
    tGain.connect(dest);

    const osc1 = ctx.createOscillator();
    osc1.type = 'sine';
    osc1.frequency.value = 320;
    const g1 = ctx.createGain();
    g1.gain.value = 0.28;
    osc1.connect(g1).connect(tGain);

    const osc2 = ctx.createOscillator();
    osc2.type = 'triangle';
    osc2.frequency.value = 480;
    const g2 = ctx.createGain();
    g2.gain.value = 0.12;
    osc2.connect(g2).connect(tGain);

    const noiseSrc = ctx.createBufferSource();
    noiseSrc.buffer = this.pinkNoiseBuffer;
    noiseSrc.loop = true;
    const filter = ctx.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.value = 260;
    filter.Q.value = 1.1;
    const g3 = ctx.createGain();
    g3.gain.value = 0.42;
    noiseSrc.connect(filter).connect(g3).connect(tGain);

    osc1.start();
    osc2.start();
    noiseSrc.start();

    this.turbinePrimaryOsc = osc1;
    this.turbineHarmonicOsc = osc2;
    this.turbineNoiseSrc = noiseSrc;
    this.turbineNoiseFilter = filter;
    this.turbineGain = tGain;
  }

  private canTrigger(cueId: string, minGapMs: number): boolean {
    if (this.muted || !this.ctx || !this.masterGain) return false;
    const now = performance.now();
    const prev = this.lastCueTimes.get(cueId) ?? -Infinity;
    if (now - prev < minGapMs) return false;
    this.lastCueTimes.set(cueId, now);
    return true;
  }

  public updateTurbineLoop(rpm: number, thrusterPetalOpenRatio: number): void {
    if (
      this.muted ||
      !this.ctx ||
      !this.turbinePrimaryOsc ||
      !this.turbineHarmonicOsc ||
      !this.turbineNoiseFilter ||
      !this.turbineGain
    ) {
      return;
    }
    const safeRpm = clamp(rpm, 0, 42000);
    const t = this.ctx.currentTime;
    const primaryHz = 220 + 0.052 * safeRpm;
    const harmonicHz = 1.503 * primaryHz;
    const jetHz = 140 + 0.018 * safeRpm;

    this.turbinePrimaryOsc.frequency.setTargetAtTime(primaryHz, t, 0.06);
    this.turbineHarmonicOsc.frequency.setTargetAtTime(harmonicHz, t, 0.06);
    this.turbineNoiseFilter.frequency.setTargetAtTime(jetHz, t, 0.08);

    const rpmNorm = safeRpm / 42000;
    const irisBoost = dbToLinear(4.5 * clamp01(thrusterPetalOpenRatio));
    const level = dbToLinear(-16.0) * (0.35 + 0.9 * rpmNorm) * irisBoost;
    this.turbineGain.gain.setTargetAtTime(level, t, 0.08);
  }

  public playLockPinRelease(): void {
    if (!this.canTrigger('lock_release', 80) || !this.ctx || !this.masterGain) return;
    const ctx = this.ctx;
    const t = ctx.currentTime;
    const bus = ctx.createGain();
    bus.gain.value = dbToLinear(-8.0);
    bus.connect(this.masterGain);

    const osc = ctx.createOscillator();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(1850, t);
    osc.frequency.exponentialRampToValueAtTime(920, t + 0.018);
    const og = ctx.createGain();
    og.gain.setValueAtTime(0.001, t);
    og.gain.linearRampToValueAtTime(0.55, t + 0.002);
    og.gain.exponentialRampToValueAtTime(0.001, t + 0.02);
    osc.connect(og).connect(bus);
    osc.start(t);
    osc.stop(t + 0.025);

    this.spawnNoiseBurst(t, 0.014, 'white', 'bandpass', 3200, 3200, 6.0, 0.45, bus);
  }

  public playLockPinEngage(): void {
    if (!this.canTrigger('lock_engage', 80) || !this.ctx || !this.masterGain) return;
    const ctx = this.ctx;
    const t = ctx.currentTime;
    const bus = ctx.createGain();
    bus.gain.value = dbToLinear(-4.0);
    bus.connect(this.masterGain);

    // Low mechanical thud
    const sub = ctx.createOscillator();
    sub.type = 'sine';
    sub.frequency.setValueAtTime(115, t);
    sub.frequency.exponentialRampToValueAtTime(48, t + 0.065);
    const sg = ctx.createGain();
    sg.gain.setValueAtTime(0.001, t);
    sg.gain.linearRampToValueAtTime(0.8, t + 0.002);
    sg.gain.exponentialRampToValueAtTime(0.001, t + 0.07);
    sub.connect(sg).connect(bus);
    sub.start(t);
    sub.stop(t + 0.08);

    // Metallic titanium ring
    const ring = ctx.createOscillator();
    ring.type = 'square';
    ring.frequency.setValueAtTime(2400, t);
    ring.frequency.linearRampToValueAtTime(2360, t + 0.055);
    const bp = ctx.createBiquadFilter();
    bp.type = 'bandpass';
    bp.frequency.value = 2400;
    bp.Q.value = 8.0;
    const rg = ctx.createGain();
    rg.gain.setValueAtTime(0.001, t);
    rg.gain.linearRampToValueAtTime(0.28, t + 0.001);
    rg.gain.exponentialRampToValueAtTime(0.001, t + 0.058);
    ring.connect(bp).connect(rg).connect(bus);
    ring.start(t);
    ring.stop(t + 0.065);

    this.spawnNoiseBurst(t, 0.014, 'white', 'bandpass', 2800, 2800, 4.5, 0.6, bus);
  }

  public playHydraulicPressurize(): void {
    if (!this.canTrigger('hyd_press', 450) || !this.ctx || !this.masterGain) return;
    const ctx = this.ctx;
    const t = ctx.currentTime;
    const dur = 0.95;
    const bus = ctx.createGain();
    bus.gain.value = dbToLinear(-7.5);
    bus.connect(this.masterGain);

    // Pressurized pink-noise hiss sweep
    if (this.pinkNoiseBuffer) {
      const src = ctx.createBufferSource();
      src.buffer = this.pinkNoiseBuffer;
      const flt = ctx.createBiquadFilter();
      flt.type = 'bandpass';
      flt.Q.value = 2.8;
      flt.frequency.setValueAtTime(620, t);
      flt.frequency.exponentialRampToValueAtTime(1450, t + dur * 0.45);
      flt.frequency.exponentialRampToValueAtTime(480, t + dur);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.001, t);
      g.gain.linearRampToValueAtTime(0.55, t + 0.14);
      g.gain.setValueAtTime(0.55, t + dur - 0.25);
      g.gain.exponentialRampToValueAtTime(0.001, t + dur);
      src.connect(flt).connect(g).connect(bus);
      src.start(t);
      src.stop(t + dur + 0.05);
    }

    // Low hydraulic pump sawtooth
    const pump = ctx.createOscillator();
    pump.type = 'sawtooth';
    pump.frequency.setValueAtTime(82, t);
    pump.frequency.linearRampToValueAtTime(118, t + dur * 0.45);
    pump.frequency.linearRampToValueAtTime(74, t + dur);
    const lp = ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 260;
    const pg = ctx.createGain();
    pg.gain.setValueAtTime(0.001, t);
    pg.gain.linearRampToValueAtTime(0.32, t + 0.12);
    pg.gain.exponentialRampToValueAtTime(0.001, t + dur);
    pump.connect(lp).connect(pg).connect(bus);
    pump.start(t);
    pump.stop(t + dur + 0.05);
  }

  public playServoBayDoor(): void {
    if (!this.canTrigger('servo_bay', 320) || !this.ctx || !this.masterGain) return;
    const ctx = this.ctx;
    const t = ctx.currentTime;
    const dur = 0.65;
    const bus = ctx.createGain();
    bus.gain.value = dbToLinear(-9.0);
    bus.connect(this.masterGain);

    const osc = ctx.createOscillator();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(340, t);
    osc.frequency.exponentialRampToValueAtTime(980, t + dur * 0.45);
    osc.frequency.exponentialRampToValueAtTime(420, t + dur);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.001, t);
    g.gain.linearRampToValueAtTime(0.45, t + 0.06);
    g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    osc.connect(g).connect(bus);
    osc.start(t);
    osc.stop(t + dur + 0.05);

    this.spawnNoiseBurst(t + dur * 0.85, 0.022, 'white', 'bandpass', 2650, 2650, 5.0, 0.35, bus);
  }

  public playLeadScrewRail(): void {
    if (!this.canTrigger('lead_screw', 400) || !this.ctx || !this.masterGain) return;
    const ctx = this.ctx;
    const t = ctx.currentTime;
    const dur = 0.85;
    const bus = ctx.createGain();
    bus.gain.value = dbToLinear(-8.5);
    bus.connect(this.masterGain);

    const osc = ctx.createOscillator();
    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(460, t);
    osc.frequency.linearRampToValueAtTime(640, t + 0.12);
    osc.frequency.setValueAtTime(640, t + dur - 0.16);
    osc.frequency.linearRampToValueAtTime(280, t + dur);

    const bp = ctx.createBiquadFilter();
    bp.type = 'bandpass';
    bp.frequency.value = 950;
    bp.Q.value = 2.5;

    const g = ctx.createGain();
    g.gain.setValueAtTime(0.001, t);
    g.gain.linearRampToValueAtTime(0.38, t + 0.08);
    g.gain.setValueAtTime(0.38, t + dur - 0.12);
    g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    osc.connect(bp).connect(g).connect(bus);
    osc.start(t);
    osc.stop(t + dur + 0.05);
  }

  public playHubHarmonicPivot(): void {
    if (!this.canTrigger('hub_pivot', 600) || !this.ctx || !this.masterGain) return;
    const ctx = this.ctx;
    const t = ctx.currentTime;
    const dur = 1.2;
    const bus = ctx.createGain();
    bus.gain.value = dbToLinear(-7.0);
    bus.connect(this.masterGain);

    const osc1 = ctx.createOscillator();
    osc1.type = 'sine';
    osc1.frequency.setValueAtTime(145, t);
    osc1.frequency.linearRampToValueAtTime(260, t + dur * 0.5);
    osc1.frequency.linearRampToValueAtTime(150, t + dur);
    const g1 = ctx.createGain();
    g1.gain.setValueAtTime(0.001, t);
    g1.gain.linearRampToValueAtTime(0.45, t + 0.2);
    g1.gain.exponentialRampToValueAtTime(0.001, t + dur);
    osc1.connect(g1).connect(bus);
    osc1.start(t);
    osc1.stop(t + dur + 0.05);

    this.spawnNoiseBurst(t, dur, 'pink', 'bandpass', 180, 420, 1.8, 0.35, bus);
  }

  public playAirBrakeWhoosh(): void {
    if (!this.canTrigger('air_brake', 350) || !this.ctx || !this.masterGain) return;
    const ctx = this.ctx;
    const t = ctx.currentTime;
    const bus = ctx.createGain();
    bus.gain.value = dbToLinear(-7.0);
    bus.connect(this.masterGain);
    this.spawnNoiseBurst(t, 0.26, 'white', 'highpass', 1800, 420, 1.4, 0.6, bus);
  }

  public playCannonRecoil(): void {
    if (!this.canTrigger('cannon_fire', 110) || !this.ctx || !this.masterGain) return;
    const ctx = this.ctx;
    const t = ctx.currentTime;
    const bus = ctx.createGain();
    bus.gain.value = dbToLinear(-5.0);
    bus.connect(this.masterGain);

    // 40mm punch thump
    const thump = ctx.createOscillator();
    thump.type = 'sine';
    thump.frequency.setValueAtTime(98, t);
    thump.frequency.exponentialRampToValueAtTime(34, t + 0.085);
    const tg = ctx.createGain();
    tg.gain.setValueAtTime(0.001, t);
    tg.gain.linearRampToValueAtTime(0.85, t + 0.002);
    tg.gain.exponentialRampToValueAtTime(0.001, t + 0.09);
    thump.connect(tg).connect(bus);
    thump.start(t);
    thump.stop(t + 0.1);

    // Muzzle blast burst
    this.spawnNoiseBurst(t, 0.065, 'white', 'bandpass', 1400, 380, 1.2, 0.6, bus);

    // Breech return chirp
    const breech = ctx.createOscillator();
    breech.type = 'triangle';
    breech.frequency.setValueAtTime(780, t + 0.075);
    breech.frequency.exponentialRampToValueAtTime(520, t + 0.21);
    const bg = ctx.createGain();
    bg.gain.setValueAtTime(0.001, t + 0.075);
    bg.gain.linearRampToValueAtTime(0.28, t + 0.082);
    bg.gain.exponentialRampToValueAtTime(0.001, t + 0.22);
    breech.connect(bg).connect(bus);
    breech.start(t + 0.075);
    breech.stop(t + 0.23);
  }

  private spawnNoiseBurst(
    startTime: number,
    durationSec: number,
    kind: 'white' | 'pink',
    filterType: BiquadFilterType,
    freqStart: number,
    freqEnd: number,
    q: number,
    peakGain: number,
    dest: AudioNode,
  ): void {
    if (!this.ctx) return;
    const buffer = kind === 'white' ? this.whiteNoiseBuffer : this.pinkNoiseBuffer;
    if (!buffer) return;

    const src = this.ctx.createBufferSource();
    src.buffer = buffer;
    const flt = this.ctx.createBiquadFilter();
    flt.type = filterType;
    flt.Q.value = q;
    flt.frequency.setValueAtTime(Math.max(20, freqStart), startTime);
    if (freqEnd !== freqStart) {
      flt.frequency.exponentialRampToValueAtTime(Math.max(20, freqEnd), startTime + durationSec);
    }

    const g = this.ctx.createGain();
    g.gain.setValueAtTime(0.001, startTime);
    g.gain.linearRampToValueAtTime(peakGain, startTime + Math.min(0.01, durationSec * 0.2));
    g.gain.exponentialRampToValueAtTime(0.001, startTime + durationSec);

    src.connect(flt).connect(g).connect(dest);
    src.start(startTime);
    src.stop(startTime + durationSec + 0.02);
  }

  public dispose(): void {
    try {
      this.turbinePrimaryOsc?.stop();
      this.turbineHarmonicOsc?.stop();
      this.turbineNoiseSrc?.stop();
    } catch {
      // Ignore already stopped oscillators
    }
    if (this.ctx) {
      void this.ctx.close();
      this.ctx = null;
    }
    this.masterGain = null;
  }
}

export const sharedAudioEngine = new BatpodAudioEngine();
