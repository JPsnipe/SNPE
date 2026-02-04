import { create } from 'zustand';
import type {
  MainsailParameters,
  JibParameters,
  RigParameters,
  TwistDistribution,
  SailMeshResponse,
  ValidationReport,
  SCIRAConstants,
  ColorMode,
  RigMarkers,
  ShadowValidationResult,
  ShadowViolation,
} from '../types';
import { SCIRA_SHADOW_LIMITS } from '../types';

interface SailState {
  // Parameters
  mainsail: MainsailParameters;
  jib: JibParameters;
  rig: RigParameters;
  twistDistribution: TwistDistribution;

  // Generated meshes
  mainsailMesh: SailMeshResponse | null;
  jibMesh: SailMeshResponse | null;
  rigMarkers: RigMarkers | null;

  // Validation
  mainsailValidation: ValidationReport | null;
  jibValidation: ValidationReport | null;
  sciraConstants: SCIRAConstants | null;

  // Shadow validation (instant client-side)
  shadowValidation: ShadowValidationResult | null;

  // UI State
  selectedSail: 'mainsail' | 'jib' | 'rig';
  isLoading: boolean;
  isConnected: boolean;
  error: string | null;

  // Sheeting angles (degrees) - local view state for trimming
  mainsailSheetAngle: number;  // Rotation around mast axis
  jibSheetAngle: number;       // Rotation around forestay axis

  // View settings
  showWireframe: boolean;
  showMast: boolean;
  showForestay: boolean;
  showBlackBands: boolean;
  showHull: boolean;
  showBothSails: boolean;      // Always show both sails
  colorMode: ColorMode;

  // Actions
  setMainsail: (params: Partial<MainsailParameters>) => void;
  setJib: (params: Partial<JibParameters>) => void;
  setRig: (params: Partial<RigParameters>) => void;
  setTwistDistribution: (twist: TwistDistribution) => void;
  setSelectedSail: (sail: 'mainsail' | 'jib' | 'rig') => void;
  setMainsailMesh: (mesh: SailMeshResponse) => void;
  setJibMesh: (mesh: SailMeshResponse) => void;
  setRigMarkers: (markers: RigMarkers) => void;
  setMainsailValidation: (report: ValidationReport) => void;
  setJibValidation: (report: ValidationReport) => void;
  setSciraConstants: (constants: SCIRAConstants) => void;
  setLoading: (loading: boolean) => void;
  setConnected: (connected: boolean) => void;
  setError: (error: string | null) => void;
  setViewSetting: (key: string, value: boolean | string) => void;
  setMainsailSheetAngle: (angle: number) => void;
  setJibSheetAngle: (angle: number) => void;
  loadPreset: (preset: {
    mainsail: MainsailParameters;
    jib: JibParameters;
    twist_distribution: TwistDistribution;
  }) => void;
  reset: () => void;

  // Shadow validation (instant client-side)
  validateLocally: () => ShadowValidationResult;
}

const defaultMainsail: MainsailParameters = {
  luff_length: 5105,  // Maximized: max 5112 (band gap) - VERIFIED
  foot_length: 2554,  // Maximized: max 2559 (boom band) - VERIFIED
  leech_length: 5850, // Near max: max 5900 - VERIFIED
  camber_foot: 0.10,
  camber_head: 0.06,
  draft_position: 0.38,
  max_twist: 15.0,
  // Per-section control (3 sections: Foot, Mid, Head)
  section_draft: [0.10, 0.08, 0.06],
  section_draft_position: [0.38, 0.37, 0.35],
  section_heights: [0.0, 0.50, 1.0],
  roach: 0.05,
  batten_positions: [0.25, 0.50, 0.75],
  mast_vertical_offset: 0,
};

const defaultJib: JibParameters = {
  luff_length: 4110, // Max 4115
  leech_length: 3955, // Max 3962
  foot_length: 1824, // Max 1829
  camber_foot: 0.12,
  camber_head: 0.08,
  draft_position: 0.35,
  max_twist: 8.0,
  // Per-section control (3 sections: Foot, Mid, Head)
  section_draft: [0.12, 0.10, 0.08],
  section_draft_position: [0.35, 0.34, 0.33],
  section_heights: [0.0, 0.50, 1.0],
  leech_hollow: 0.02,
};

const defaultRig: RigParameters = {
  mast_rake: 0,
  mast_deck_pivot: [0, 0, -150],
  mast_length: 6500,
  mast_diameter: 75,
  // Forestay deck point: at bow sheer line (~450mm above waterline)
  // Mast from bow VERIFIED: 1524mm (60"), forestay ~50mm forward
  forestay_deck_point: [-1474, 0, 450],
  // Hound position: per SCIRA, forestay attaches ~4500mm up from step
  forestay_mast_height: 4500,
  // Black bands relative to mast step (Z = -150)
  // VERIFIED: upper band 6109mm from MDP, gap 5112mm
  upper_band_height: 5959,  // 6109 - 150 (step offset)
  lower_band_height: 847,   // 997 - 150 (step offset)
};

export const useSailStore = create<SailState>((set) => ({
  // Initial state
  mainsail: defaultMainsail,
  jib: defaultJib,
  rig: defaultRig,
  twistDistribution: 'linear',
  mainsailMesh: null,
  jibMesh: null,
  rigMarkers: null,
  mainsailValidation: null,
  jibValidation: null,
  sciraConstants: null,
  shadowValidation: null,
  selectedSail: 'mainsail',
  isLoading: false,
  isConnected: false,
  error: null,
  mainsailSheetAngle: 0,    // 0° = centered on centerline (crujía), positive = leeward
  jibSheetAngle: 0,         // 0° = centered on centerline (crujía), positive = leeward
  showWireframe: false,
  showMast: true,
  showForestay: true,
  showBlackBands: true,
  showHull: true,           // Show hull by default for reference
  showBothSails: true,
  colorMode: 'camber',

  // Actions
  setMainsail: (params) =>
    set((state) => ({
      mainsail: { ...state.mainsail, ...params },
    })),

  setJib: (params) =>
    set((state) => ({
      jib: { ...state.jib, ...params },
    })),

  setRig: (params) =>
    set((state) => ({
      rig: { ...state.rig, ...params },
    })),

  setTwistDistribution: (twist) => set({ twistDistribution: twist }),

  setSelectedSail: (sail) => set({ selectedSail: sail }),

  setMainsailMesh: (mesh) => set({ mainsailMesh: mesh }),

  setJibMesh: (mesh) => set({ jibMesh: mesh }),

  setRigMarkers: (markers) => set({ rigMarkers: markers }),

  setMainsailValidation: (report) => set({ mainsailValidation: report }),

  setJibValidation: (report) => set({ jibValidation: report }),

  setSciraConstants: (constants) => set({ sciraConstants: constants }),

  setLoading: (loading) => set({ isLoading: loading }),

  setConnected: (connected) => set({ isConnected: connected }),

  setError: (error) => set({ error }),

  setViewSetting: (key, value) =>
    set((state) => ({
      ...state,
      [key]: value,
    })),

  setMainsailSheetAngle: (angle) => set({ mainsailSheetAngle: angle }),

  setJibSheetAngle: (angle) => set({ jibSheetAngle: angle }),

  loadPreset: (preset) =>
    set({
      mainsail: preset.mainsail,
      jib: preset.jib,
      twistDistribution: preset.twist_distribution,
    }),

  reset: () =>
    set({
      mainsail: defaultMainsail,
      jib: defaultJib,
      rig: defaultRig,
      twistDistribution: 'linear',
      mainsailMesh: null,
      jibMesh: null,
      rigMarkers: null,
      mainsailValidation: null,
      jibValidation: null,
      shadowValidation: null,
    }),

  // Shadow Mode Validation - instant client-side validation without server round-trip
  validateLocally: () => {
    const state = useSailStore.getState();
    const { mainsail, jib } = state;
    const violations: ShadowViolation[] = [];
    const warnings: ShadowViolation[] = [];
    const tolerance = SCIRA_SHADOW_LIMITS.MEASUREMENT_TOLERANCE;

    // Helper to check a dimension
    const checkDimension = (
      paramName: string,
      value: number,
      maxAllowed: number,
      sailType: 'mainsail' | 'jib'
    ) => {
      const overBy = value - maxAllowed;
      if (overBy > 0) {
        violations.push({
          paramName,
          value,
          maxAllowed,
          overBy,
          reason: `${sailType === 'mainsail' ? 'Mainsail' : 'Jib'} ${paramName} exceeds SCIRA limit by ${overBy.toFixed(0)}mm`,
        });
      } else if (overBy > -tolerance) {
        warnings.push({
          paramName,
          value,
          maxAllowed,
          overBy,
          reason: `${sailType === 'mainsail' ? 'Mainsail' : 'Jib'} ${paramName} within ${Math.abs(overBy).toFixed(0)}mm of SCIRA limit`,
        });
      }
    };

    // Mainsail dimension checks
    checkDimension('luff_length', mainsail.luff_length, SCIRA_SHADOW_LIMITS.MAIN_LUFF_MAX, 'mainsail');
    checkDimension('foot_length', mainsail.foot_length, SCIRA_SHADOW_LIMITS.MAIN_FOOT_MAX, 'mainsail');
    checkDimension('leech_length', mainsail.leech_length, SCIRA_SHADOW_LIMITS.MAIN_LEECH_MAX, 'mainsail');

    // Jib dimension checks
    checkDimension('luff_length', jib.luff_length, SCIRA_SHADOW_LIMITS.JIB_LUFF_MAX, 'jib');
    checkDimension('foot_length', jib.foot_length, SCIRA_SHADOW_LIMITS.JIB_FOOT_MAX, 'jib');
    checkDimension('leech_length', jib.leech_length, SCIRA_SHADOW_LIMITS.JIB_LEECH_MAX, 'jib');

    // Roach warning (may exceed girth limits - server validates actual girths)
    if (mainsail.roach > SCIRA_SHADOW_LIMITS.ROACH_WARNING_THRESHOLD) {
      warnings.push({
        paramName: 'roach',
        value: mainsail.roach,
        maxAllowed: SCIRA_SHADOW_LIMITS.ROACH_WARNING_THRESHOLD,
        overBy: mainsail.roach - SCIRA_SHADOW_LIMITS.ROACH_WARNING_THRESHOLD,
        reason: `High roach (${(mainsail.roach * 100).toFixed(0)}%) may exceed girth limits - check server validation`,
      });
    }

    const result: ShadowValidationResult = {
      isLegal: violations.length === 0,
      violations,
      warnings,
      timestamp: Date.now(),
    };

    // Update state with shadow validation result
    set({ shadowValidation: result });

    return result;
  },
}));
