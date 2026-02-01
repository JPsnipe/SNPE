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
} from '../types';

interface SailState {
  // Parameters
  mainsail: MainsailParameters;
  jib: JibParameters;
  rig: RigParameters;
  twistDistribution: TwistDistribution;

  // Generated meshes
  mainsailMesh: SailMeshResponse | null;
  jibMesh: SailMeshResponse | null;

  // Validation
  mainsailValidation: ValidationReport | null;
  jibValidation: ValidationReport | null;
  sciraConstants: SCIRAConstants | null;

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
}

const defaultMainsail: MainsailParameters = {
  luff_length: 6400,
  foot_length: 2700,
  leech_length: 7000,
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
  luff_length: 4100,
  leech_length: 3950,
  foot_length: 1800,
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
  mast_deck_pivot: [0, 0, 0],
  mast_length: 6500,
  mast_diameter: 75,
  // Forestay deck point: at stemhead fitting on bow
  // LOA = 4720mm, mast from bow = 1900mm
  // Stemhead fitting is ~50mm aft of actual bow tip
  forestay_deck_point: [-1850, 0, 0],
  // Hound position: per SCIRA, forestay attaches ~4500mm up the mast
  forestay_mast_height: 4500,
  // Black bands per SCIRA Rule 6
  upper_band_height: 6112,  // Max mainsail hoist
  lower_band_height: 1000,  // Boom band
};

export const useSailStore = create<SailState>((set) => ({
  // Initial state
  mainsail: defaultMainsail,
  jib: defaultJib,
  rig: defaultRig,
  twistDistribution: 'linear',
  mainsailMesh: null,
  jibMesh: null,
  mainsailValidation: null,
  jibValidation: null,
  sciraConstants: null,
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
      mainsailValidation: null,
      jibValidation: null,
    }),
}));
