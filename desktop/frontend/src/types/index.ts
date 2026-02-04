// Type definitions for Snipe Sail Studio

export type TwistDistribution = 'linear' | 'helical' | 'quadratic';

// Thermal zone types for SmartSliders 2.0
export type ThermalZone = 'safe' | 'risk' | 'illegal';

export interface ShadowViolation {
  paramName: string;
  value: number;
  maxAllowed: number;
  overBy: number;
  reason: string;
}

export interface ShadowValidationResult {
  isLegal: boolean;
  violations: ShadowViolation[];
  warnings: ShadowViolation[];
  timestamp: number;
}

// SCIRA limits for client-side shadow validation (must match scira_rules.py)
export const SCIRA_SHADOW_LIMITS = {
  // Mainsail
  MAIN_LUFF_MAX: 5112,
  MAIN_FOOT_MAX: 2559,
  MAIN_LEECH_MAX: 5900,
  // Jib
  JIB_LUFF_MAX: 4115,
  JIB_FOOT_MAX: 1829,
  JIB_LEECH_MAX: 3962,
  // Tolerance for warnings (5mm before limit)
  MEASUREMENT_TOLERANCE: 5,
  // Roach warning threshold (may exceed girth limits)
  ROACH_WARNING_THRESHOLD: 0.12,
} as const;

export interface MainsailParameters {
  luff_length: number;
  foot_length: number;
  leech_length: number;
  camber_foot: number;
  camber_head: number;
  draft_position: number;
  max_twist: number;
  // Per-section shape control (3 sections: Foot, Mid, Head)
  section_draft: number[];          // Draft at [Foot, Mid, Head]
  section_draft_position: number[]; // Draft position at [Foot, Mid, Head]
  section_heights: number[];        // Heights [0.0, 0.5, 1.0]
  roach: number;
  batten_positions: number[];
  mast_vertical_offset: number;
}

export interface JibParameters {
  luff_length: number;
  leech_length: number;
  foot_length: number;
  camber_foot: number;
  camber_head: number;
  draft_position: number;
  max_twist: number;
  // Per-section shape control (3 sections: Foot, Mid, Head)
  section_draft: number[];          // Draft at [Foot, Mid, Head]
  section_draft_position: number[]; // Draft position at [Foot, Mid, Head]
  section_heights: number[];        // Heights [0.0, 0.5, 1.0]
  leech_hollow: number;
}

export interface RigParameters {
  mast_rake: number;
  mast_deck_pivot: [number, number, number];
  mast_length: number;
  mast_diameter: number;
  forestay_deck_point: [number, number, number];
  forestay_mast_height: number;
  upper_band_height: number;
  lower_band_height: number;
}

export interface ColorAttributes {
  camber_depth: number[];    // Local camber depth (0-1 normalized)
  twist_angle: number[];     // Local twist angle (0-1 normalized)
  height_ratio: number[];    // Height from foot (0-1)
  curvature: number[];       // Local gaussian curvature (0-1 normalized)
  draft_position: number[];  // Local draft position (0-1)
  pressure_proxy: number[];  // Simplified pressure estimate
}

export type ColorMode = 'solid' | 'camber' | 'twist' | 'height' | 'curvature' | 'pressure' | 'draft';

export interface MeshData {
  vertices: number[][];
  indices: number[];
  normals: number[][];
  uvs: number[][];
  color_attributes?: ColorAttributes;
}

export interface SailMeshResponse {
  sail_id: string;
  sail_type: 'mainsail' | 'jib';
  mesh: MeshData;
  luff_curve: number[][];
  leech_curve: number[][];
  sections_count: number;
  girths: Record<string, number>;
  is_global_coords?: boolean; // New Flag
}

export interface RigMarkers {
  mainsail_tack: [number, number, number];
  mainsail_head: [number, number, number];
  jib_tack: [number, number, number];
  jib_head: [number, number, number];
  upper_band: [number, number, number];
  lower_band: [number, number, number];
  // Forestay geometry for jib rotation axis
  forestay_deck: [number, number, number];
  forestay_hound: [number, number, number];
  forestay_unit: [number, number, number];
}

export interface RigMeshResponse {
  mainsail: SailMeshResponse;
  jib: SailMeshResponse;
  mast_centerline: number[][];
  forestay_line: number[][];
  upper_band_ring: number[][];
  lower_band_ring: number[][];
  markers: RigMarkers;
}

export type Severity = 'ERROR' | 'WARNING' | 'OPTIMIZATION';

export interface RuleViolation {
  rule_id: string;
  description: string;
  measured_value: number;
  max_allowed: number;
  severity: Severity;
  margin: number;
}

export interface ValidationReport {
  sail_type: string;
  violations: RuleViolation[];
  warnings: RuleViolation[];
  passed: boolean;
}

export interface SCIRAConstants {
  MGT_MAX: number;
  MGU_MAX: number;
  MGM_MAX: number;
  MGL_MAX: number;
  MAIN_LUFF_MAX: number;
  MAIN_FOOT_MAX: number;
  MAIN_LEECH_MAX: number;
  JIB_LUFF_MAX: number;
  JIB_LEECH_MAX: number;
  JIB_FOOT_MAX: number;
  JG_UPPER_MAX: number;
  JG_MID_MAX: number;
  UPPER_BAND_MDP_MAX: number;
  LOWER_BAND_MDP_MIN: number;
  MAST_BAND_GAP_MAX: number;
  MEASUREMENT_TOLERANCE: number;
  MAX_BATTENS: number;
  MAX_BATTEN_LENGTH: number;
  HULL_LOA: number;
  HULL_BEAM: number;
}

export interface PresetConfig {
  name: string;
  description: string;
  mainsail: MainsailParameters;
  jib: JibParameters;
  rig?: RigParameters;
  twist_distribution: TwistDistribution;
}

// WebSocket message types
export type WSMessageType =
  | 'update_mainsail'
  | 'update_jib'
  | 'update_rig'
  | 'get_constants'
  | 'mesh_update'
  | 'rig_update'
  | 'validation'
  | 'validation_combined'
  | 'constants'
  | 'error'
  | 'ping'
  | 'pong';

export interface WSMessage {
  type: WSMessageType;
  data?: unknown;
  sail?: string;
  message?: string;
  params?: Record<string, unknown>;
}

// Electron API (exposed via preload)
declare global {
  interface Window {
    electronAPI?: {
      saveFile: (options: unknown) => Promise<{ canceled: boolean; filePath?: string }>;
      openFile: (options: unknown) => Promise<{ canceled: boolean; filePaths?: string[] }>;
      onNewProject: (callback: () => void) => void;
      onOpenProject: (callback: (path: string) => void) => void;
      onSaveProject: (callback: () => void) => void;
      onExport: (callback: (format: string) => void) => void;
      onPreset: (callback: (preset: string) => void) => void;
      platform: string;
    };
  }
}
