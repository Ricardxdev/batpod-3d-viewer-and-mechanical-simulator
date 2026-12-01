export type ModeId = 'cruise' | 'pursuit' | 'combat' | 'crab_strafe';

export type FinishId = 'stealth_black' | 'graphite_carbon' | 'titanium_silver' | 'tactical_slate';

export type StudioTheme = 'studio_light' | 'batcave_dark';

export type FooterTabId = 'configure' | 'performance' | 'technology' | 'telemetry';

export type PartId =
  | 'chassis'
  | 'front_assembly'
  | 'rear_powertrain'
  | 'ergonomics'
  | 'armor_aero'
  | 'weapons';

export type EasingProfileId =
  | 'hydraulic_heavy'
  | 'lead_screw_linear'
  | 'servo_snappy'
  | 'lock_pin_snap';

export type StageId =
  | 'STAGE_A_STOW'
  | 'STAGE_B_REPOSITION'
  | 'STAGE_C_OPEN'
  | 'STAGE_D_DEPLOY';

export type CameraPresetId =
  | 'hero_orbit'
  | 'low_wheel'
  | 'chase_sim'
  | 'cockpit_hud'
  | 'weapons_close';

export type JointType =
  | 'prismatic'
  | 'revolute'
  | 'continuous_revolute'
  | 'fixed_mount'
  | 'two_point_track';

export type Vec3 = readonly [number, number, number];

export interface Aabb3D {
  readonly min: Vec3;
  readonly max: Vec3;
  readonly size?: Vec3;
  readonly center?: Vec3;
}

export interface ModeSpec {
  readonly id: ModeId;
  readonly label: string;
  readonly description: string;
  readonly wheelbase_spine_m: number;
  readonly wheelbase_effective_m: number;
  readonly ride_height_drop_m: number;
  readonly ground_clearance_m: number;
  readonly steering_allowed: boolean;
  readonly max_steer_deg: number;
  readonly hub_pivot_locked_deg: number;
  readonly weapons_armed: boolean;
  readonly drive_kinematics: string;
}

export interface JointSpec {
  readonly part: PartId;
  readonly parent: string | null;
  readonly type: JointType;
  readonly continuous?: boolean;
  readonly axis: Vec3;
  readonly world_pos_gltf: Vec3;
  readonly min: number;
  readonly max: number;
  readonly units: 'm' | 'deg';
  readonly targets: Readonly<Record<ModeId, number>>;
  readonly track_target?: string;
  readonly notes?: string;
}

export interface TransitionChannelSpec {
  readonly joint: string;
  readonly stage: StageId;
  readonly t_start: number;
  readonly t_end: number;
  readonly from_val: number;
  readonly to_val: number;
  readonly easing: EasingProfileId;
}

export interface TransitionSpec {
  readonly from: ModeId;
  readonly to: ModeId;
  readonly duration_s: number;
  readonly channels: readonly TransitionChannelSpec[];
}

export interface HydraulicActuatorSpec {
  readonly upper_anchor_joint: string;
  readonly lower_anchor_joint: string;
  readonly length_cruise_m: number;
  readonly length_pursuit_m: number;
  readonly length_full_bump_m: number;
  readonly length_full_rebound_m: number;
  readonly barrel_length_m: number;
  readonly max_stroke_m: number;
  readonly motion_ratio: number;
}

export interface FourBarSaddleSpec {
  readonly ground_front_A_gltf: Vec3;
  readonly ground_rear_D_gltf: Vec3;
  readonly coupler_front_B0_gltf: Vec3;
  readonly coupler_rear_C0_gltf: Vec3;
  readonly coupler_front_B1_pursuit_gltf: Vec3;
  readonly coupler_rear_C1_pursuit_gltf: Vec3;
  readonly link_lengths_m: {
    readonly L1_front_rocker_AB: number;
    readonly L2_coupler_BC: number;
    readonly L3_rear_rocker_DC: number;
    readonly L0_ground_AD: number;
  };
  readonly angles_deg: {
    readonly theta1_zy_cruise: number;
    readonly theta1_zy_pursuit: number;
    readonly theta3_zy_cruise: number;
    readonly theta3_zy_pursuit: number;
    readonly coupler_phi_zy_cruise: number;
    readonly coupler_phi_zy_pursuit: number;
    readonly net_forward_pitch_x: number;
    readonly transmission_angle_min_deg: number;
    readonly transmission_angle_max_deg: number;
  };
  readonly max_loop_closure_error_mm: number;
}

export interface SwingarmGeometrySpec {
  readonly pivot_yz_m: readonly [number, number];
  readonly axle_yz_m: readonly [number, number];
  readonly dy0_m: number;
  readonly dz0_m: number;
  readonly arm_length_m: number;
  readonly alpha0_rad: number;
  readonly alpha0_deg: number;
}

export interface RideHeightCompensationSpec {
  readonly tire_radius_m: number;
  readonly nominal_axle_y_m: number;
  readonly front_swingarm: SwingarmGeometrySpec;
  readonly rear_swingarm: SwingarmGeometrySpec;
}

export interface CameraPresetSpec {
  readonly label: string;
  readonly mode: string;
  readonly position_gltf: Vec3;
  readonly target_gltf: Vec3;
  readonly fov_deg: number;
  readonly dynamic_speed_fov_max_deg?: number;
  readonly pursuit_tuck_position_offset_gltf?: Vec3;
  readonly spring_stiffness?: number;
  readonly spring_damping?: number;
  readonly orbit_constraints?: {
    readonly min_distance_m: number;
    readonly max_distance_m: number;
    readonly min_polar_deg: number;
    readonly max_polar_deg: number;
  };
}

export interface EmissiveMaterialTarget {
  readonly rgb: Vec3 | null;
  readonly inherit_active_mode?: boolean;
  readonly intensity_scale?: number;
  readonly intensity_threejs?: number;
  readonly pattern: string;
  readonly freq_hz?: number;
  readonly min_scale?: number;
  readonly max_scale?: number;
  readonly rpm_min_intensity_threejs?: number;
  readonly rpm_max_intensity_threejs?: number;
  readonly trigger_decel_g?: number;
  readonly hard_brake_threshold_g?: number;
}

export interface EmissiveStateSpec {
  readonly description: string;
  readonly is_overlay?: boolean;
  readonly MAT_EMISSIVE_CYAN: EmissiveMaterialTarget;
  readonly MAT_EMISSIVE_AMBER: EmissiveMaterialTarget;
  readonly MAT_EMISSIVE_HEADLIGHT: EmissiveMaterialTarget;
  readonly MAT_EMISSIVE_TAIL: EmissiveMaterialTarget;
}

export interface CollisionTestPair {
  readonly id: string;
  readonly part_a: PartId;
  readonly group_a: string;
  readonly part_b: PartId | 'WORLD';
  readonly group_b: string;
  readonly applies_to_modes: readonly ModeId[];
  readonly min_clearance_mm: number;
  readonly verified_design_margin_mm: number;
  readonly check_extremes: readonly string[];
}

export interface InterlockSpec {
  readonly id: string;
  readonly description: string;
  readonly gated_joints: readonly string[];
}

export interface DatumsSpec {
  readonly schema_version: string;
  readonly locked_by: string;
  readonly units: string;
  readonly baseline_dimensions: Readonly<Record<string, number>>;
  readonly datums: Readonly<Record<string, Vec3>>;
  readonly part_envelopes_cruise: Readonly<Record<PartId, Aabb3D>>;
}

export interface TransformationSpec {
  readonly schema_version: string;
  readonly locked_by: string;
  readonly modes: Readonly<Record<ModeId, ModeSpec>>;
  readonly ride_height_compensation: RideHeightCompensationSpec;
  readonly four_bar_saddle: FourBarSaddleSpec;
  readonly steering_geometry: {
    readonly rake_deg: number;
    readonly axis_gltf: Vec3;
    readonly max_steer_deg: number;
  };
  readonly hydraulic_actuators: Readonly<Record<string, HydraulicActuatorSpec>>;
  readonly joints: Readonly<Record<string, JointSpec>>;
  readonly interlocks: readonly InterlockSpec[];
  readonly transitions: Readonly<Record<string, TransitionSpec>>;
  readonly test_checkpoints: readonly number[];
  readonly collision_test_pairs: readonly CollisionTestPair[];
  readonly mode_durations_sec: Readonly<Record<string, number | Record<string, number>>>;
  readonly emissive_states: {
    readonly threejs_intensity_scale_from_blender: number;
    readonly states: Readonly<Record<string, EmissiveStateSpec>>;
  };
  readonly camera_presets: Readonly<
    Record<CameraPresetId, CameraPresetSpec> & { readonly transition_damping_sec: number }
  >;
}

export type JointPoseMap = Record<string, number>;

export interface SwingarmCompensationResult {
  readonly deltaYChassisM: number;
  readonly frontThetaXRad: number;
  readonly frontThetaXDeg: number;
  readonly frontDeltaZM: number;
  readonly rearThetaXRad: number;
  readonly rearThetaXDeg: number;
  readonly rearDeltaZM: number;
  readonly deltaWheelbaseM: number;
  readonly frontAxleYWorldM: number;
  readonly rearAxleYWorldM: number;
  readonly contactErrorMm: number;
}

export interface FourBarSaddleResult {
  readonly alpha: number;
  readonly linkFrontDeg: number;
  readonly saddleCradleDeg: number;
  readonly linkRearDeg: number;
  readonly worldCouplerPitchDeg: number;
  readonly pointB: readonly [number, number]; // [z, y]
  readonly pointC: readonly [number, number]; // [z, y]
  readonly loopClosureErrorMm: number;
}

export interface TwoPointHydraulicResult {
  readonly direction: readonly [number, number, number];
  readonly quaternion: readonly [number, number, number, number]; // [x, y, z, w] aligning +Y to direction
  readonly spanLengthM: number;
  readonly barrelLengthM: number;
  readonly strokeM: number;
  readonly strokeRatio: number;
  readonly compliant: boolean;
}

export type InterlockSeverity = 'CLEAR' | 'HOLD' | 'BLOCKED';

export interface InterlockStatus {
  readonly severity: InterlockSeverity;
  readonly code: string;
  readonly message: string;
  readonly activeGuards: readonly string[];
  readonly clampedJoints: readonly string[];
}

export type LockPinStatus =
  | 'ALL_LOCKED'
  | 'SPINE_UNLOCKED'
  | 'HUB_PINS_OPEN'
  | 'BAY_UNLOCKED'
  | 'TRANSIT_ACTIVE';

export interface TransformationState {
  readonly currentMode: ModeId;
  readonly targetMode: ModeId;
  readonly legFrom: ModeId;
  readonly legTo: ModeId;
  readonly pendingFinalMode: ModeId | null;
  readonly progress: number; // 0..1 across active transition (single or 2-leg)
  readonly legProgress: number; // 0..1 across current canonical leg
  readonly isTransitioning: boolean;
  readonly isScrubbing: boolean;
  readonly isPaused: boolean;
  readonly playDirection: 1 | -1;
  readonly activeStage: StageId | 'LOCKED';
  readonly activeTransitionKey: string | null;
  readonly twoLegSequence: boolean;
  readonly legIndex: 0 | 1;
  readonly interlockStatus: InterlockStatus;
  readonly lockPinStatus: LockPinStatus;
}

export interface SimInputState {
  readonly throttle: number; // 0..1
  readonly brake: number; // 0..1
  readonly steer: number; // -1..1 (+1 = left)
  readonly spinTurn: number; // -1..1 (Crab-Strafe Q/E zero-radius spin)
  readonly roadTestEnabled: boolean;
  readonly bumpAmplitude: number; // 0..1 (scales virtual road bumps)
  readonly airBrakeManual: boolean;
  readonly gimbalYawNorm: number; // -1..1
  readonly gimbalPitchNorm: number; // -1..1
}

export interface SimPhysicsState {
  readonly speedMs: number;
  readonly lateralSpeedMs: number;
  readonly yawRateRadS: number;
  readonly vehicleYawRad: number;
  readonly worldX: number;
  readonly worldZ: number;
  readonly roadScrollZ: number;
  readonly roadScrollX: number;
  readonly frontWheelSpinDeg: number;
  readonly rearWheelSpinDeg: number;
  readonly steerAngleDeg: number;
  readonly leanRollDeg: number;
  readonly bodyPitchDeg: number;
  readonly chassisDynamicHeaveM: number;
  readonly frontDynamicBumpM: number;
  readonly rearDynamicBumpM: number;
  readonly frontRoadHeightM: number;
  readonly rearRoadHeightM: number;
  readonly decelG: number;
  readonly turbineRpm: number;
  readonly airBrakeFlapDeg: number;
  readonly cannonRecoilL: number;
  readonly cannonRecoilR: number;
  readonly cannonFireCooldownS: number;
  readonly cannonAlternateSide: 'L' | 'R';
  readonly cannonMuzzleFlashL: number;
  readonly cannonMuzzleFlashR: number;
  readonly cannonYawLDeg: number;
  readonly cannonYawRDeg: number;
  readonly cannonPitchLDeg: number;
  readonly cannonPitchRDeg: number;
  readonly opticsTurretYawDeg: number;
  readonly simTimeS: number;
}

export interface TelemetrySnapshot {
  readonly hydraulicPressureBar: number;
  readonly turbineRpm: number;
  readonly wheelbaseM: number;
  readonly rideHeightMm: number;
  readonly suspensionTravelFrontMm: number;
  readonly suspensionTravelRearMm: number;
  readonly lockPinStatus: LockPinStatus;
  readonly activeInterlockBadge: InterlockStatus;
  readonly vehicleSpeedKmh: number;
  readonly steeringAngleDeg: number;
  readonly hubPivotAngleDeg: number;
  readonly airBrakeFlapDeg: number;
  readonly frontShockStrokeRatio: number;
  readonly rearShockStrokeRatio: number;
  readonly contactErrorMm: number;
}

export interface PartManifestJointEntry {
  readonly world_pos_gltf: Vec3;
  readonly parent: string | null;
  readonly meta?: Readonly<Record<string, string | number | boolean>>;
}

export interface PartManifest {
  readonly part_id: PartId;
  readonly glb_file: string;
  readonly glb_size_bytes: number;
  readonly object_count: number;
  readonly mesh_count: number;
  readonly total_verts: number;
  readonly total_tris: number;
  readonly aabb_gltf: Aabb3D;
  readonly joints: Readonly<Record<string, PartManifestJointEntry>>;
  readonly datums: Readonly<Record<string, Vec3>>;
}
