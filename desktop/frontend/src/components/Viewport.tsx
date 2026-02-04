import { Canvas } from '@react-three/fiber';
import { OrbitControls, Grid, Environment, PerspectiveCamera, Line, Html } from '@react-three/drei';
import { useMemo, useCallback } from 'react';
import * as THREE from 'three';
import { useSailStore } from '../stores/sailStore';
import { useWebSocket } from '../hooks/useWebSocket';
import type { ColorAttributes, ColorMode, MeshData } from '../types';

// Color scales for different visualization modes
const COLOR_SCALES = {
  // Viridis-like for scientific visualization of camber depth
  camber: [
    new THREE.Color(0x440154),  // Purple (low)
    new THREE.Color(0x3b528b),
    new THREE.Color(0x21918c),
    new THREE.Color(0x5ec962),
    new THREE.Color(0xfde725),  // Yellow (high)
  ],
  // Blue to red for twist (cold to hot)
  twist: [
    new THREE.Color(0x0571b0),  // Blue (no twist)
    new THREE.Color(0x92c5de),
    new THREE.Color(0xf7f7f7),
    new THREE.Color(0xf4a582),
    new THREE.Color(0xca0020),  // Red (max twist)
  ],
  // Altitude-style green gradient for height
  height: [
    new THREE.Color(0x1a4d2e),  // Dark green (foot)
    new THREE.Color(0x2d6a4f),
    new THREE.Color(0x40916c),
    new THREE.Color(0x74c69d),
    new THREE.Color(0xb7e4c7),  // Light green (head)
  ],
  // Curvature: magma-like (highlights high-curvature areas)
  curvature: [
    new THREE.Color(0x000004),  // Black (flat)
    new THREE.Color(0x420a68),
    new THREE.Color(0x932667),
    new THREE.Color(0xdd513a),
    new THREE.Color(0xfca50a),  // Orange (high curvature)
  ],
  // Pressure: red (suction/low) to blue (high pressure)
  pressure: [
    new THREE.Color(0xca0020),  // Red (low pressure/suction side)
    new THREE.Color(0xf4a582),
    new THREE.Color(0xf7f7f7),
    new THREE.Color(0x92c5de),
    new THREE.Color(0x0571b0),  // Blue (high pressure)
  ],
  // Draft position: shows fore-aft position of max camber
  draft: [
    new THREE.Color(0x0891b2),  // Cyan (forward draft)
    new THREE.Color(0x6366f1),
    new THREE.Color(0xa855f7),
    new THREE.Color(0xec4899),
    new THREE.Color(0xf43f5e),  // Rose (aft draft)
  ],
};

// Color mode labels for UI
const COLOR_MODE_LABELS: Record<ColorMode, string> = {
  solid: 'Solid',
  camber: 'Camber Depth',
  twist: 'Twist Angle',
  height: 'Height',
  curvature: 'Curvature',
  pressure: 'Pressure',
  draft: 'Draft Position',
};

function interpolateColor(value: number, scale: THREE.Color[]): THREE.Color {
  const v = Math.max(0, Math.min(1, value));
  const numColors = scale.length;
  const scaledValue = v * (numColors - 1);
  const lowerIndex = Math.floor(scaledValue);
  const upperIndex = Math.min(lowerIndex + 1, numColors - 1);
  const t = scaledValue - lowerIndex;

  const result = new THREE.Color();
  result.lerpColors(scale[lowerIndex], scale[upperIndex], t);
  return result;
}

function getVertexColors(
  colorAttributes: ColorAttributes | undefined,
  colorMode: ColorMode,
  numVertices: number,
  defaultColorHex: number = 0xe8e4d9
): Float32Array {
  const colors = new Float32Array(numVertices * 3);

  if (!colorAttributes || colorMode === 'solid') {
    console.log(`[getVertexColors] Using solid color. colorAttributes=${!!colorAttributes}, colorMode=${colorMode}`);
    const defaultColor = new THREE.Color(defaultColorHex);
    for (let i = 0; i < numVertices; i++) {
      colors[i * 3] = defaultColor.r;
      colors[i * 3 + 1] = defaultColor.g;
      colors[i * 3 + 2] = defaultColor.b;
    }
    return colors;
  }

  let data: number[] | undefined;
  let scale: THREE.Color[];

  switch (colorMode) {
    case 'camber':
      data = colorAttributes.camber_depth;
      scale = COLOR_SCALES.camber;
      break;
    case 'twist':
      data = colorAttributes.twist_angle;
      scale = COLOR_SCALES.twist;
      break;
    case 'height':
      data = colorAttributes.height_ratio;
      scale = COLOR_SCALES.height;
      break;
    case 'curvature':
      data = colorAttributes.curvature;
      scale = COLOR_SCALES.curvature;
      break;
    case 'pressure':
      data = colorAttributes.pressure_proxy;
      scale = COLOR_SCALES.pressure;
      break;
    case 'draft':
      data = colorAttributes.draft_position;
      scale = COLOR_SCALES.draft;
      break;
    default:
      data = [];
      scale = COLOR_SCALES.camber;
  }

  // Check if data is valid
  if (!data || data.length === 0) {
    console.warn(`[getVertexColors] No data for colorMode=${colorMode}, falling back to solid`);
    const defaultColor = new THREE.Color(defaultColorHex);
    for (let i = 0; i < numVertices; i++) {
      colors[i * 3] = defaultColor.r;
      colors[i * 3 + 1] = defaultColor.g;
      colors[i * 3 + 2] = defaultColor.b;
    }
    return colors;
  }

  console.log(`[getVertexColors] colorMode=${colorMode}, data.length=${data.length}, numVertices=${numVertices}`);
  console.log(`[getVertexColors] data range: [${Math.min(...data).toFixed(3)}, ${Math.max(...data).toFixed(3)}]`);

  for (let i = 0; i < numVertices; i++) {
    const value = data[i] ?? 0;
    const color = interpolateColor(value, scale);
    colors[i * 3] = color.r;
    colors[i * 3 + 1] = color.g;
    colors[i * 3 + 2] = color.b;
  }

  return colors;
}

// Snipe Rig Geometry Constants (mm) - SCIRA compliant
const SNIPE_RIG = {
  // Mast position (at deck, origin)
  mastDeckPivot: [0, 0, 0] as [number, number, number],
  mastLength: 6500,
  mastDiameter: 75,

  // Black bands from MDP (Mast Datum Point)
  upperBandHeight: 6112,
  lowerBandHeight: 1000,

  // Forestay attachment - SCIRA correct positions
  // Bow is at -1850mm from mast (MDP)
  // Z: 450mm reflects the bow sheer height (accounts for curve)
  forestayDeckPoint: [-1850, 0, 450] as [number, number, number],
  // Hound position: ~4500mm from deck per SCIRA typical setup
  forestayMastHeight: 4500,

  // Hull reference (for visualization)
  hullLength: 4720,
  hullBeam: 1520,
  mastFromBow: 1900,
};

// Scale factor: mm to meters for Three.js
const SCALE = 0.001;

interface SailMeshProps {
  meshData: MeshData;
  defaultColor: number;
  sheetAngle: number;
  colorMode: ColorMode;
  showWireframe: boolean;
  tackPosition?: [number, number, number]; // Global boat coords [X, Y, Z]
  isJib?: boolean;
  // For jib: rotation axis is forestay direction, not vertical
  rotationAxis?: [number, number, number]; // Unit vector in boat coords [X, Y, Z]
  // Flag passed from response:
  isGlobalCoordinates?: boolean;
}

/**
 * SailMesh - Renders a sail surface in 3D
 *
 * UNIFIED COORDINATE SYSTEM:
 * - Reads `isGlobalCoordinates` prop to determine input space.
 * - If Global: Subtracts Tack position to pivot locally, then adds it back via Group position.
 * - If Local: Assumes pivot is at origin, simply rotated and placed at Tack position.
 *
 * This ensures:
 * 1. Global meshes (Rig Mode) are rendered at their exact backend coordinates.
 * 2. Local meshes (Single Mode) are positioned correctly at the mast.
 * 3. Client-side rotation works in both cases (rotating around the Tack/Pivot).
 */
function SailMesh({
  meshData,
  defaultColor,
  sheetAngle,
  colorMode,
  showWireframe,
  tackPosition = [0, 0, 0],
  isJib = false,
  rotationAxis,
  isGlobalCoordinates = false,
}: SailMeshProps) {
  const geometry = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    const transformedVertices: number[] = [];
    const isGlobal = isGlobalCoordinates === true;

    // SCIRA-Compliant Pivot Handling:
    // We want the Group (Three.js Object) to be located at `tackPosition`.
    // We want the Vertices inside to be relative to that pivot (Local).
    //
    // Case A: Global Input (Rig Mode)
    //   Input is at Real World Pos (e.g. 1000).
    //   We subtract Tack (1000) -> 0.
    //   Group adds Tack (1000) -> 1000.
    //   Net result: 1000 (Correct). Rotation happens around Tack.
    //
    // Case B: Local Input (Single Mode)
    //   Input is at Origin (0).
    //   We subtract 0 -> 0.
    //   Group adds Tack (1000) -> 1000.
    //   Net result: 1000 (Placed at Mast). Rotation happens around Tack.

    const tx = tackPosition[0] * SCALE;
    const ty = tackPosition[2] * SCALE; // Z in backend is Y in Three.js
    const tz = tackPosition[1] * SCALE; // Y in backend is Z in Three.js

    for (const vertex of meshData.vertices) {
      // Convert vertex to Three.js coords first
      let vx = vertex[0] * SCALE;
      let vy = vertex[2] * SCALE;
      let vz = vertex[1] * SCALE;

      if (isGlobal) {
        // Pivot around tack position
        vx -= tx;
        vy -= ty;
        vz -= tz;
      }

      transformedVertices.push(vx, vy, vz);
    }

    const positions = new Float32Array(transformedVertices);
    const normals = new Float32Array(meshData.normals.flat());
    const indices = new Uint32Array(meshData.indices);

    const vertexColors = getVertexColors(
      meshData.color_attributes,
      colorMode,
      meshData.vertices.length,
      defaultColor
    );

    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geo.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(vertexColors, 3));
    geo.setIndex(new THREE.BufferAttribute(indices, 1));
    // No need to computeVertexNormals if backend provides them, but safe to keep
    geo.computeVertexNormals();

    return geo;
  }, [meshData, colorMode, defaultColor, tackPosition]);

  const wireframeGeometry = useMemo(() => {
    if (!showWireframe) return null;
    return new THREE.WireframeGeometry(geometry);
  }, [geometry, showWireframe]);

  // Compute rotation quaternion
  const rotationQuaternion = useMemo(() => {
    const angle = THREE.MathUtils.degToRad(sheetAngle);
    const quat = new THREE.Quaternion();

    if (isJib) {
      // JIB: Rotate around forestay axis
      let axis = rotationAxis;
      if (!axis) {
        axis = [1850, 0, 4050]; // Default
      }
      const axisThree = new THREE.Vector3(
        axis[0], axis[2], axis[1]
      ).normalize();
      quat.setFromAxisAngle(axisThree, angle);
    } else {
      // MAINSAIL: Rotate around mast axis (handles rake)
      // Use provided axis or default to vertical
      let axis = rotationAxis;
      if (!axis) {
        axis = [0, 0, 1]; // Default vertical (Z in boats, Y in ThreeJS map below)
      }
      // Map boat coords to ThreeJS: X->X, Y->Z, Z->Y
      const axisThree = new THREE.Vector3(
        axis[0], axis[2], axis[1]
      ).normalize();

      quat.setFromAxisAngle(axisThree, angle);
    }
    return quat;
  }, [sheetAngle, isJib, rotationAxis]);

  // Group Position is ALWAYS tackPosition
  const threePos: [number, number, number] = [
    tackPosition[0] * SCALE,
    tackPosition[2] * SCALE,
    tackPosition[1] * SCALE
  ];

  return (
    <group position={threePos} quaternion={rotationQuaternion}>
      <mesh geometry={geometry}>
        <meshStandardMaterial
          vertexColors={colorMode !== 'solid'}
          color={colorMode === 'solid' ? defaultColor : 0xffffff}
          side={THREE.DoubleSide}
          roughness={0.6}
          metalness={0.1}
        />
      </mesh>
      {showWireframe && wireframeGeometry && (
        <lineSegments geometry={wireframeGeometry}>
          <lineBasicMaterial color={0x000000} opacity={0.3} transparent />
        </lineSegments>
      )}
    </group>
  );
}

function MastGeometry() {
  return (
    <group>
      <mesh position={[0, SNIPE_RIG.mastLength * SCALE / 2, 0]}>
        <cylinderGeometry args={[
          SNIPE_RIG.mastDiameter * SCALE / 2,
          SNIPE_RIG.mastDiameter * SCALE / 2,
          SNIPE_RIG.mastLength * SCALE,
          16
        ]} />
        <meshStandardMaterial color="#505050" metalness={0.8} roughness={0.3} />
      </mesh>
    </group>
  );
}

function ForestayGeometry() {
  const { rig, rigMarkers } = useSailStore();

  const points = useMemo(() => {
    // Use backend markers if available (includes rake calculations)
    if (rigMarkers?.forestay_deck && rigMarkers?.forestay_hound) {
      // Backend coords: X, Y, Z -> Three.js: X, Z, Y (swap Y and Z)
      const deckPoint = new THREE.Vector3(
        rigMarkers.forestay_deck[0] * SCALE,  // X
        rigMarkers.forestay_deck[2] * SCALE,  // Z -> Y (height)
        rigMarkers.forestay_deck[1] * SCALE   // Y -> Z (transverse)
      );
      const houndPoint = new THREE.Vector3(
        rigMarkers.forestay_hound[0] * SCALE,
        rigMarkers.forestay_hound[2] * SCALE,
        rigMarkers.forestay_hound[1] * SCALE
      );
      return [deckPoint, houndPoint];
    }

    // Fallback: use local rig parameters (no rake)
    // Forestay deck point: bow stemhead at Z=450mm (sheer height)
    const bowZ = rig.forestay_deck_point[2] || 450;

    // Mapped to Three.js: X→X, Z→Y(up), Y→Z(transverse)
    const deckPoint = new THREE.Vector3(
      rig.forestay_deck_point[0] * SCALE,  // X: forward at bow
      bowZ * SCALE,                         // Y: deck height at bow (with sheer)
      rig.forestay_deck_point[1] * SCALE   // Z: transverse (centerline = 0)
    );
    const mastPoint = new THREE.Vector3(
      0,                                     // X: at mast
      rig.forestay_mast_height * SCALE,     // Y: hound height
      0                                      // Z: centerline
    );
    return [deckPoint, mastPoint];
  }, [rig, rigMarkers]);

  return (
    <Line
      points={points}
      color="#888888"
      lineWidth={3}
    />
  );
}

function BlackBands() {
  const { rig, mainsail, rigMarkers } = useSailStore();
  // Increased clearance: +25mm outside mast surface for visibility
  const bandRadius = SNIPE_RIG.mastDiameter * SCALE / 2 + 0.025;
  // Thicker tube: 25mm bands for better visibility
  const tubeRadius = 0.025;

  // Get band positions from backend markers (with rake) or fallback to local calculation
  const upperBandPos = useMemo(() => {
    if (rigMarkers) {
      // Backend coords: X, Y, Z -> Three.js: X, Z, Y
      return [
        rigMarkers.upper_band[0] * SCALE,
        rigMarkers.upper_band[2] * SCALE,
        rigMarkers.upper_band[1] * SCALE
      ] as [number, number, number];
    }
    return [0, rig.upper_band_height * SCALE, 0] as [number, number, number];
  }, [rigMarkers, rig.upper_band_height]);

  const lowerBandPos = useMemo(() => {
    if (rigMarkers) {
      return [
        rigMarkers.lower_band[0] * SCALE,
        rigMarkers.lower_band[2] * SCALE,
        rigMarkers.lower_band[1] * SCALE
      ] as [number, number, number];
    }
    return [0, rig.lower_band_height * SCALE, 0] as [number, number, number];
  }, [rigMarkers, rig.lower_band_height]);

  // Calculate mainsail tack position based on vertical offset
  const mainsailTackHeight = rigMarkers
    ? rigMarkers.mainsail_tack[2] * SCALE  // Use backend Z (height)
    : (rig.lower_band_height + mainsail.mast_vertical_offset) * SCALE;

  const tackAboveLowerBand = mainsail.mast_vertical_offset;

  return (
    <>
      {/* Upper black band - SCIRA measurement limit for mainsail head */}
      <group position={upperBandPos}>
        <mesh rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[bandRadius, tubeRadius, 16, 48]} />
          <meshStandardMaterial color="#000000" roughness={0.8} />
        </mesh>
        {/* Height label for upper band */}
        <Html position={[0.15, 0, 0]} center distanceFactor={8}>
          <div className="bg-black/80 text-white text-xs px-2 py-1 rounded whitespace-nowrap font-mono">
            Upper Band: {rig.upper_band_height}mm
          </div>
        </Html>
      </group>

      {/* Lower black band - SCIRA measurement limit for mainsail tack */}
      <group position={lowerBandPos}>
        <mesh rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[bandRadius, tubeRadius, 16, 48]} />
          <meshStandardMaterial color="#000000" roughness={0.8} />
        </mesh>
        {/* Height label for lower band */}
        <Html position={[0.15, 0, 0]} center distanceFactor={8}>
          <div className="bg-black/80 text-white text-xs px-2 py-1 rounded whitespace-nowrap font-mono">
            Lower Band: {rig.lower_band_height}mm
          </div>
        </Html>
      </group>

      {/* Measurement line showing mainsail tack position relative to lower band */}
      {tackAboveLowerBand >= 0 && (
        <group>
          {/* Vertical measurement line from lower band to tack */}
          <Line
            points={[
              new THREE.Vector3(lowerBandPos[0] + 0.08, lowerBandPos[1], lowerBandPos[2]),
              new THREE.Vector3(lowerBandPos[0] + 0.08, mainsailTackHeight, lowerBandPos[2]),
            ]}
            color="#fbbf24"
            lineWidth={2}
          />
          {/* Horizontal ticks */}
          <Line
            points={[
              new THREE.Vector3(lowerBandPos[0] + 0.06, lowerBandPos[1], lowerBandPos[2]),
              new THREE.Vector3(lowerBandPos[0] + 0.10, lowerBandPos[1], lowerBandPos[2]),
            ]}
            color="#fbbf24"
            lineWidth={2}
          />
          <Line
            points={[
              new THREE.Vector3(lowerBandPos[0] + 0.06, mainsailTackHeight, lowerBandPos[2]),
              new THREE.Vector3(lowerBandPos[0] + 0.10, mainsailTackHeight, lowerBandPos[2]),
            ]}
            color="#fbbf24"
            lineWidth={2}
          />
          {/* Clearance label */}
          <Html
            position={[lowerBandPos[0] + 0.18, (lowerBandPos[1] + mainsailTackHeight) / 2, lowerBandPos[2]]}
            center
            distanceFactor={8}
          >
            <div className="bg-yellow-600/90 text-white text-xs px-2 py-1 rounded whitespace-nowrap font-mono">
              Holgura: {tackAboveLowerBand.toFixed(0)}mm
            </div>
          </Html>
        </group>
      )}
    </>
  );
}

// Hull Reference Lines - lightweight technical visualization
// Replaces solid hull mesh with clean reference lines for professional CFD context
function HullReferenceLines() {
  // Snipe hull parameters (mm) per SCIRA specifications
  const LOA = 4720;
  const BEAM = 1520;
  const MAST_FROM_BOW = 1900;
  const FREEBOARD_BOW = 450;
  const FREEBOARD_MID = 300;
  const FREEBOARD_STERN = 350;
  const DECK_OFFSET = -FREEBOARD_MID;

  // Generate sheer line (deck edge) points
  const sheerLine = useMemo(() => {
    const numPoints = 40;
    const starboardPoints: THREE.Vector3[] = [];
    const portPoints: THREE.Vector3[] = [];

    for (let i = 0; i <= numPoints; i++) {
      const t = i / numPoints;
      const xPos = t * LOA - MAST_FROM_BOW;

      // Beam at this station
      let beamRatio: number;
      if (t < 0.12) {
        beamRatio = 0.05 + 0.95 * (t / 0.12);
      } else if (t > 0.82) {
        beamRatio = 1.0 - 0.35 * ((t - 0.82) / 0.18);
      } else {
        beamRatio = 1.0;
      }
      const halfBeam = (BEAM / 2) * beamRatio;

      // Freeboard interpolation
      let freeboard: number;
      if (t < 0.4) {
        freeboard = FREEBOARD_BOW - (FREEBOARD_BOW - FREEBOARD_MID) * (t / 0.4);
      } else {
        freeboard = FREEBOARD_MID - (FREEBOARD_MID - FREEBOARD_STERN) * ((t - 0.4) / 0.6);
      }
      const y = (freeboard + DECK_OFFSET) * SCALE;

      starboardPoints.push(new THREE.Vector3(xPos * SCALE, y, halfBeam * SCALE));
      portPoints.push(new THREE.Vector3(xPos * SCALE, y, -halfBeam * SCALE));
    }

    return { starboard: starboardPoints, port: portPoints };
  }, []);

  // Generate waterline points (at Z=0 in boat coords, Y=0 in Three.js after offset)
  const waterline = useMemo(() => {
    const numPoints = 40;
    const starboardPoints: THREE.Vector3[] = [];
    const portPoints: THREE.Vector3[] = [];
    const waterlineY = DECK_OFFSET * SCALE; // Waterline at deck offset level

    for (let i = 0; i <= numPoints; i++) {
      const t = i / numPoints;
      const xPos = t * LOA - MAST_FROM_BOW;

      // Waterline beam (narrower than sheer, typical hull shape)
      let beamRatio: number;
      if (t < 0.15) {
        beamRatio = 0.02 + 0.98 * (t / 0.15);
      } else if (t > 0.85) {
        beamRatio = 1.0 - 0.5 * ((t - 0.85) / 0.15);
      } else {
        beamRatio = 0.9 + 0.1 * Math.sin(Math.PI * (t - 0.15) / 0.7);
      }
      const halfBeam = (BEAM / 2) * beamRatio * 0.85; // Waterline ~85% of max beam

      starboardPoints.push(new THREE.Vector3(xPos * SCALE, waterlineY, halfBeam * SCALE));
      portPoints.push(new THREE.Vector3(xPos * SCALE, waterlineY, -halfBeam * SCALE));
    }

    return { starboard: starboardPoints, port: portPoints };
  }, []);

  // Deck centerline
  const deckCenterline = useMemo(() => {
    const bowX = -MAST_FROM_BOW * SCALE;
    const sternX = (LOA - MAST_FROM_BOW) * SCALE;
    const bowY = (FREEBOARD_BOW + DECK_OFFSET) * SCALE;
    const midY = 0; // Deck at mast = 0
    const sternY = (FREEBOARD_STERN + DECK_OFFSET) * SCALE;

    return [
      new THREE.Vector3(bowX, bowY, 0),
      new THREE.Vector3(0, midY, 0),
      new THREE.Vector3(sternX, sternY, 0),
    ];
  }, []);

  // Mast step marker
  const mastStepMarker = useMemo(() => {
    const size = 0.05; // 50mm square marker
    return [
      new THREE.Vector3(-size, 0, -size),
      new THREE.Vector3(-size, 0, size),
      new THREE.Vector3(size, 0, size),
      new THREE.Vector3(size, 0, -size),
      new THREE.Vector3(-size, 0, -size),
    ];
  }, []);

  return (
    <group>
      {/* Sheer lines (deck edge) - cyan */}
      <Line points={sheerLine.starboard} color="#22d3ee" lineWidth={1.5} />
      <Line points={sheerLine.port} color="#22d3ee" lineWidth={1.5} />

      {/* Close bow */}
      <Line
        points={[sheerLine.starboard[0], sheerLine.port[0]]}
        color="#22d3ee"
        lineWidth={1.5}
      />
      {/* Close stern (transom) */}
      <Line
        points={[
          sheerLine.starboard[sheerLine.starboard.length - 1],
          sheerLine.port[sheerLine.port.length - 1]
        ]}
        color="#22d3ee"
        lineWidth={1.5}
      />

      {/* Waterline - darker cyan/grey */}
      <Line points={waterline.starboard} color="#64748b" lineWidth={1} />
      <Line points={waterline.port} color="#64748b" lineWidth={1} />
      {/* Close bow waterline */}
      <Line
        points={[waterline.starboard[0], waterline.port[0]]}
        color="#64748b"
        lineWidth={1}
      />
      {/* Close stern waterline */}
      <Line
        points={[
          waterline.starboard[waterline.starboard.length - 1],
          waterline.port[waterline.port.length - 1]
        ]}
        color="#64748b"
        lineWidth={1}
      />

      {/* Deck centerline - subtle grey */}
      <Line points={deckCenterline} color="#475569" lineWidth={1} dashed dashSize={0.1} gapSize={0.05} />

      {/* Mast step marker - white */}
      <Line points={mastStepMarker} color="#ffffff" lineWidth={2} />
    </group>
  );
}

// Anchor point markers - shows tack, head, and attachment points
// Uses backend-calculated positions (single source of truth with rake applied)
function AnchorMarkers() {
  const { rigMarkers, rig, mainsail } = useSailStore();

  const markers = useMemo(() => {
    // If we have backend markers, use them (they include rake calculations)
    if (rigMarkers) {
      // Backend returns boat coords: X=fore/aft, Y=transverse, Z=height
      // Three.js needs: X=fore/aft, Y=height, Z=transverse (swap Y↔Z)
      return [
        {
          pos: [
            rigMarkers.mainsail_tack[0] * SCALE,
            rigMarkers.mainsail_tack[2] * SCALE,
            rigMarkers.mainsail_tack[1] * SCALE
          ] as [number, number, number],
          color: '#ff6b6b',
          label: 'Main Tack'
        },
        {
          pos: [
            rigMarkers.mainsail_head[0] * SCALE,
            rigMarkers.mainsail_head[2] * SCALE,
            rigMarkers.mainsail_head[1] * SCALE
          ] as [number, number, number],
          color: '#ff6b6b',
          label: 'Main Head'
        },
        {
          pos: [
            rigMarkers.jib_tack[0] * SCALE,
            rigMarkers.jib_tack[2] * SCALE,
            rigMarkers.jib_tack[1] * SCALE
          ] as [number, number, number],
          color: '#4ecdc4',
          label: 'Jib Tack'
        },
        {
          pos: [
            rigMarkers.jib_head[0] * SCALE,
            rigMarkers.jib_head[2] * SCALE,
            rigMarkers.jib_head[1] * SCALE
          ] as [number, number, number],
          color: '#4ecdc4',
          label: 'Hound'
        },
      ];
    }

    // Fallback: calculate locally (no rake) when markers not available
    // These use SCIRA-compliant default values
    const mainsailTackHeight = rig.lower_band_height + mainsail.mast_vertical_offset;
    const mainsailHeadHeight = mainsailTackHeight + mainsail.luff_length;
    // Jib tack is at bow stemhead: Z = 450mm (bow sheer height)
    const jibTackZ = rig.forestay_deck_point[2] || 450;

    return [
      {
        pos: [0, mainsailTackHeight * SCALE, 0] as [number, number, number],
        color: '#ff6b6b',
        label: 'Main Tack'
      },
      {
        pos: [0, mainsailHeadHeight * SCALE, 0] as [number, number, number],
        color: '#ff6b6b',
        label: 'Main Head'
      },
      {
        pos: [
          rig.forestay_deck_point[0] * SCALE,
          jibTackZ * SCALE,
          rig.forestay_deck_point[1] * SCALE
        ] as [number, number, number],
        color: '#4ecdc4',
        label: 'Jib Tack'
      },
      {
        pos: [0, rig.forestay_mast_height * SCALE, 0] as [number, number, number],
        color: '#4ecdc4',
        label: 'Hound'
      },
    ];
  }, [rigMarkers, rig, mainsail]);

  return (
    <group>
      {markers.map((marker, idx) => (
        <mesh key={idx} position={marker.pos}>
          <sphereGeometry args={[0.03, 16, 16]} />
          <meshStandardMaterial color={marker.color} emissive={marker.color} emissiveIntensity={0.3} />
        </mesh>
      ))}
    </group>
  );
}

function ColorLegend({ colorMode }: { colorMode: ColorMode }) {
  if (colorMode === 'solid') return null;

  const scale = COLOR_SCALES[colorMode as keyof typeof COLOR_SCALES];
  if (!scale) return null;

  const labels: Record<string, [string, string]> = {
    camber: ['Low', 'High'],
    twist: ['0°', 'Max'],
    height: ['Foot', 'Head'],
    curvature: ['Flat', 'Curved'],
    pressure: ['Suction', 'High P'],
    draft: ['Forward', 'Aft'],
  };

  const [minLabel, maxLabel] = labels[colorMode] || ['Min', 'Max'];

  return (
    <div className="flex flex-col items-center gap-1">
      <div className="text-[10px] text-slate-400">{maxLabel}</div>
      <div
        className="w-3 h-24 rounded"
        style={{
          background: `linear-gradient(to bottom, ${scale.map((c, i) =>
            `#${c.getHexString()} ${(i / (scale.length - 1)) * 100}%`
          ).reverse().join(', ')})`,
        }}
      />
      <div className="text-[10px] text-slate-400">{minLabel}</div>
    </div>
  );
}

function Scene() {
  const {
    mainsailMesh,
    jibMesh,
    mainsailSheetAngle,
    jibSheetAngle,
    showMast,
    showForestay,
    showBlackBands,
    showHull,
    showBothSails,
    showWireframe,
    selectedSail,
    colorMode,
    rigMarkers,
  } = useSailStore();

  // ============================================================================
  // COORDINATE SYSTEMS:
  // ============================================================================
  // Boat coords: X=fore/aft (+aft), Y=transverse, Z=height (+up)
  // Three.js:    X=fore/aft (+aft), Y=height (+up), Z=transverse
  // Transformation: boat.Y ↔ boat.Z (swap Y and Z)
  //
  // Backend ALWAYS returns sails positioned in boat global coordinates.
  // Frontend only swaps Y↔Z for Three.js - no local positioning needed.
  // ============================================================================

  const showMainsail = showBothSails || selectedSail === 'mainsail' || selectedSail === 'rig';
  const showJib = showBothSails || selectedSail === 'jib' || selectedSail === 'rig';

  return (
    <>
      <ambientLight intensity={0.4} />
      <directionalLight position={[10, 10, 5]} intensity={1} castShadow />
      <directionalLight position={[-5, 5, -5]} intensity={0.3} />

      <Environment preset="city" />

      <Grid
        position={[0, 0, 0]}
        args={[20, 20]}
        cellSize={0.5}
        cellThickness={0.5}
        cellColor="#444444"
        sectionSize={2}
        sectionThickness={1}
        sectionColor="#666666"
        fadeDistance={50}
        fadeStrength={1}
        followCamera={false}
      />

      {showHull && <HullReferenceLines />}
      {showMast && <MastGeometry />}
      {showForestay && <ForestayGeometry />}
      {showBlackBands && <BlackBands />}
      <AnchorMarkers />

      {/* Calculate Mainsail Rotation Axis (Mast Vector) */}
      {(() => {
        let mainAxis: [number, number, number] = [0, 0, 1]; // Default vertical Z (boat)
        if (rigMarkers) {
          const head = rigMarkers.mainsail_head;
          const tack = rigMarkers.mainsail_tack;
          // Vector from Tack to Head
          mainAxis = [
            head[0] - tack[0],
            head[1] - tack[1],
            head[2] - tack[2]
          ];
        }

        return mainsailMesh && showMainsail && (
          <SailMesh
            meshData={mainsailMesh.mesh}
            defaultColor={0xe8e4d9}
            sheetAngle={mainsailSheetAngle}
            colorMode={colorMode}
            showWireframe={showWireframe}
            tackPosition={rigMarkers ? (rigMarkers.mainsail_tack as [number, number, number]) : [0, 0, 1000]}
            isJib={false}
            isGlobalCoordinates={mainsailMesh.is_global_coords}
            rotationAxis={mainAxis}
          />
        );
      })()}

      {jibMesh && showJib && (
        <SailMesh
          meshData={jibMesh.mesh}
          defaultColor={0xf0ece3}
          sheetAngle={jibSheetAngle}
          colorMode={colorMode}
          showWireframe={showWireframe}
          tackPosition={rigMarkers ? (rigMarkers.jib_tack as [number, number, number]) : [-1850, 0, 450]}
          isJib={true}
          rotationAxis={rigMarkers?.forestay_unit}
          isGlobalCoordinates={jibMesh.is_global_coords}
        />
      )}

      {mainsailMesh && jibMesh && showBothSails && (
        <SlotGapIndicator />
      )}
    </>
  );
}

function SlotGapIndicator() {
  return null;
}

export function Viewport() {
  const {
    mainsailSheetAngle,
    jibSheetAngle,
    setMainsailSheetAngle,
    setJibSheetAngle,
    colorMode,
    showWireframe,
    setViewSetting
  } = useSailStore();

  const { updateMainsailTrim, updateJibTrim } = useWebSocket();

  // Handlers: update local state immediately for smooth visualization
  // Backend sync happens on mouse release (onMouseUp/onTouchEnd)
  const handleMainsailTrimChange = useCallback((angle: number) => {
    setMainsailSheetAngle(angle);  // Instant local update for smooth 3D rotation
  }, [setMainsailSheetAngle]);

  const handleJibTrimChange = useCallback((angle: number) => {
    setJibSheetAngle(angle);  // Instant local update for smooth 3D rotation
  }, [setJibSheetAngle]);

  // Sync to backend only when slider is released (for export consistency)
  const syncMainsailTrimToBackend = useCallback(() => {
    const { mainsailSheetAngle } = useSailStore.getState();
    updateMainsailTrim(mainsailSheetAngle);
  }, [updateMainsailTrim]);

  const syncJibTrimToBackend = useCallback(() => {
    const { jibSheetAngle } = useSailStore.getState();
    console.log('[TRIM] Syncing jib to backend, angle:', jibSheetAngle);
    updateJibTrim(jibSheetAngle);
  }, [updateJibTrim]);

  const colorModes: ColorMode[] = ['solid', 'camber', 'twist', 'height', 'curvature', 'pressure', 'draft'];

  return (
    <div className="w-full h-full bg-gradient-to-b from-slate-900 to-slate-950 relative">
      <Canvas shadows>
        <PerspectiveCamera
          makeDefault
          position={[8, 6, 8]}
          fov={45}
        />
        <OrbitControls
          enablePan={true}
          enableZoom={true}
          enableRotate={true}
          minDistance={2}
          maxDistance={50}
          target={[0, 3, 0]}
        />
        <Scene />
      </Canvas>

      {/* Color mode selector */}
      <div className="absolute top-4 right-4 bg-slate-900/90 rounded-lg p-3 text-xs backdrop-blur">
        <div className="text-slate-400 font-semibold mb-2">VISUALIZATION</div>
        <div className="flex flex-col gap-1">
          {colorModes.map((mode) => (
            <button
              key={mode}
              onClick={() => setViewSetting('colorMode', mode)}
              className={`px-2 py-1 rounded text-left transition-colors ${colorMode === mode
                ? 'bg-blue-600 text-white'
                : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
                }`}
            >
              {COLOR_MODE_LABELS[mode]}
            </button>
          ))}
        </div>

        {/* Wireframe toggle */}
        <div className="mt-3 pt-2 border-t border-slate-700">
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={showWireframe}
              onChange={(e) => setViewSetting('showWireframe', e.target.checked)}
              className="w-3 h-3 rounded"
            />
            <span className="text-slate-300 text-[11px]">Show Mesh Wireframe</span>
          </label>
        </div>

        {/* Color legend */}
        <div className="mt-3 flex justify-center">
          <ColorLegend colorMode={colorMode} />
        </div>
      </div>

      {/* Sheeting angle controls overlay */}
      <div className="absolute top-4 left-4 bg-slate-900/80 rounded-lg p-3 text-xs">
        <div className="text-slate-400 font-semibold mb-2">TRIM ANGLES</div>

        {/* Position indicator labels */}
        <div className="flex justify-between text-[9px] text-slate-500 mb-1 w-40">
          <span>Windward</span>
          <span>|</span>
          <span>Leeward</span>
        </div>

        <div className="mb-3">
          <div className="flex justify-between text-slate-400 mb-1">
            <span>Mainsail</span>
            <span className="font-mono">
              {mainsailSheetAngle.toFixed(0)}°
              <span className="text-slate-500 ml-1">
                {mainsailSheetAngle < -5 ? '↑W' : mainsailSheetAngle > 5 ? '↓L' : '○'}
              </span>
            </span>
          </div>
          <input
            type="range"
            min={-45}
            max={90}
            step={1}
            value={mainsailSheetAngle}
            onChange={(e) => handleMainsailTrimChange(parseFloat(e.target.value))}
            onPointerUp={syncMainsailTrimToBackend}
            onTouchEnd={syncMainsailTrimToBackend}
            className="w-40 h-1 rounded-lg appearance-none cursor-pointer bg-slate-700"
            style={{
              background: `linear-gradient(to right,
                #ef4444 0%,
                #3b82f6 ${(45 / 135) * 100}%,
                #22c55e 100%)`,
            }}
          />
          {/* Centerline marker */}
          <div className="relative w-40 h-1">
            <div
              className="absolute w-0.5 h-2 bg-white/50 -top-1"
              style={{ left: `${(45 / 135) * 100}%` }}
            />
          </div>
        </div>

        <div className="mb-1">
          <div className="flex justify-between text-slate-400 mb-1">
            <span>Jib</span>
            <span className="font-mono">
              {jibSheetAngle.toFixed(0)}°
              <span className="text-slate-500 ml-1">
                {jibSheetAngle < -5 ? '↑W' : jibSheetAngle > 5 ? '↓L' : '○'}
              </span>
            </span>
          </div>
          <input
            type="range"
            min={-45}
            max={90}
            step={1}
            value={jibSheetAngle}
            onChange={(e) => handleJibTrimChange(parseFloat(e.target.value))}
            onPointerUp={syncJibTrimToBackend}
            onTouchEnd={syncJibTrimToBackend}
            className="w-40 h-1 rounded-lg appearance-none cursor-pointer bg-slate-700"
            style={{
              background: `linear-gradient(to right,
                #ef4444 0%,
                #22c55e ${(45 / 135) * 100}%,
                #60a5fa 100%)`,
            }}
          />
          {/* Centerline marker */}
          <div className="relative w-40 h-1">
            <div
              className="absolute w-0.5 h-2 bg-white/50 -top-1"
              style={{ left: `${(45 / 135) * 100}%` }}
            />
          </div>
        </div>

        {/* Legend */}
        <div className="mt-2 pt-2 border-t border-slate-700 text-[9px] text-slate-500">
          <div>-45° to 0° = Windward (backwinded)</div>
          <div>0° = Centerline</div>
          <div>0° to 90° = Leeward (normal trim)</div>
        </div>
      </div>

      {/* Viewport info overlay */}
      <div className="absolute bottom-4 left-4 text-xs text-slate-500 font-mono">
        <div>LMB: Rotate | RMB: Pan | Scroll: Zoom</div>
      </div>
    </div>
  );
}
