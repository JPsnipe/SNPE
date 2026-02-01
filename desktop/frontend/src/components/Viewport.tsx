import { Canvas } from '@react-three/fiber';
import { OrbitControls, Grid, Environment, PerspectiveCamera, Line } from '@react-three/drei';
import { useMemo } from 'react';
import * as THREE from 'three';
import { useSailStore } from '../stores/sailStore';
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
    const defaultColor = new THREE.Color(defaultColorHex);
    for (let i = 0; i < numVertices; i++) {
      colors[i * 3] = defaultColor.r;
      colors[i * 3 + 1] = defaultColor.g;
      colors[i * 3 + 2] = defaultColor.b;
    }
    return colors;
  }

  let data: number[];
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
  // Bow is at -1850mm from mast (LOA=4720, mast_from_bow=1900, stemhead ~50mm aft of bow)
  forestayDeckPoint: [-1850, 0, 0] as [number, number, number],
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
  tackPosition: [number, number, number]; // World position of tack (mm)
  headPosition?: [number, number, number]; // World position of head (mm) - for jib forestay alignment
  luffLength: number; // Luff length in mm (needed for rotation calculation)
  sheetAngle: number;
  colorMode: ColorMode;
}

function SailMesh({ meshData, defaultColor, tackPosition, headPosition, luffLength, sheetAngle, colorMode }: SailMeshProps) {
  // Debug: check if color attributes are present
  console.log('SailMesh render - colorMode:', colorMode, 'has color_attributes:', !!meshData.color_attributes);

  const geometry = useMemo(() => {
    const geo = new THREE.BufferGeometry();

    // Transform vertices from local sail coords to world coords
    // Backend returns vertices in local sail coordinates:
    //   - Tack at origin (0,0,0)
    //   - Luff along Z axis (0,0,luffLength)
    //   - X = chord direction, Y = camber depth
    // Frontend positions sails using rig geometry (tackPosition, headPosition)
    const transformedVertices: number[] = [];

    // Calculate rotation if headPosition is provided (for jib forestay alignment)
    // The sail's local coords are: X=chord (luff to leech), Y=camber depth, Z=height
    // We need to orient so chord points AFT (toward stern, +X in boat coords)
    // and camber points to STARBOARD (or port depending on tack)
    let rotationMatrix: THREE.Matrix4 | null = null;
    if (headPosition) {
      // Target luff direction: from tackPosition to headPosition (in Three.js coords)
      // Boat coords: X=fore/aft, Y=transverse, Z=height
      // Three.js: X=fore/aft, Y=height, Z=transverse
      const luffDir = new THREE.Vector3(
        headPosition[0] - tackPosition[0],
        headPosition[2] - tackPosition[2], // Z becomes Y in Three.js
        headPosition[1] - tackPosition[1]  // Y becomes Z in Three.js
      ).normalize();

      // Aft direction: chord should point toward stern (+X in Three.js)
      const aftDir = new THREE.Vector3(1, 0, 0);

      // Project aft direction onto plane perpendicular to luff
      // This gives us the chord direction in the sail plane
      const aftProjected = aftDir.clone().sub(
        luffDir.clone().multiplyScalar(aftDir.dot(luffDir))
      );

      // If aft projection is too small (luff nearly horizontal pointing aft), use down
      let chordDir: THREE.Vector3;
      if (aftProjected.lengthSq() < 0.001) {
        chordDir = new THREE.Vector3(0, -1, 0); // Fallback: chord points down
      } else {
        chordDir = aftProjected.normalize();
      }

      // Camber direction: perpendicular to both luff and chord
      // This will point transversely (toward port or starboard)
      const camberDir = new THREE.Vector3().crossVectors(luffDir, chordDir).normalize();

      // Build rotation matrix from basis vectors
      // Local sail coords: X=chord, Y=camber, Z=height (along luff)
      // Map: local X → chordDir, local Y → camberDir, local Z → luffDir
      rotationMatrix = new THREE.Matrix4().makeBasis(chordDir, luffDir, camberDir);
    }

    for (const vertex of meshData.vertices) {
      const x = vertex[0]; // chord direction (towards leech)
      const y = vertex[1]; // camber depth
      const z = vertex[2]; // height from foot

      // Local Three.js coordinates (before rotation)
      // X stays X, Z (height) becomes Y, Y (camber) becomes Z
      let localX = x * SCALE;
      let localY = z * SCALE;
      let localZ = y * SCALE;

      // Apply rotation if we have headPosition (jib forestay alignment)
      if (rotationMatrix) {
        const vec = new THREE.Vector3(localX, localY, localZ);
        vec.applyMatrix4(rotationMatrix);
        localX = vec.x;
        localY = vec.y;
        localZ = vec.z;
      }

      // Translate to tack position
      const worldX = localX + (tackPosition[0] * SCALE);
      const worldY = localY + (tackPosition[2] * SCALE);
      const worldZ = localZ + (tackPosition[1] * SCALE);

      transformedVertices.push(worldX, worldY, worldZ);
    }

    const positions = new Float32Array(transformedVertices);
    const normals = new Float32Array(meshData.normals.flat());
    const indices = new Uint32Array(meshData.indices);

    // Get vertex colors based on color mode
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

    // Recompute normals for correct lighting
    geo.computeVertexNormals();

    return geo;
  }, [meshData, tackPosition, headPosition, luffLength, colorMode, defaultColor]);

  // Pivot point for sheeting - at tack position
  const tackWorld = useMemo(() => new THREE.Vector3(
    tackPosition[0] * SCALE,
    tackPosition[2] * SCALE,
    tackPosition[1] * SCALE
  ), [tackPosition]);

  // Sheeting axis: along the luff direction
  const sheetingAxis = useMemo(() => {
    if (headPosition) {
      return new THREE.Vector3(
        headPosition[0] - tackPosition[0],
        headPosition[2] - tackPosition[2],
        headPosition[1] - tackPosition[1]
      ).normalize();
    }
    return new THREE.Vector3(0, 1, 0); // Default: vertical
  }, [tackPosition, headPosition]);

  // Create sheeting rotation quaternion
  const sheetingQuaternion = useMemo(() => {
    const q = new THREE.Quaternion();
    q.setFromAxisAngle(sheetingAxis, THREE.MathUtils.degToRad(sheetAngle));
    return q;
  }, [sheetingAxis, sheetAngle]);

  return (
    <group position={tackWorld} quaternion={sheetingQuaternion}>
      <group position={tackWorld.clone().negate()}>
        <mesh geometry={geometry}>
          <meshStandardMaterial
            vertexColors={colorMode !== 'solid'}
            color={colorMode === 'solid' ? defaultColor : undefined}
            side={THREE.DoubleSide}
            roughness={0.6}
            metalness={0.1}
          />
        </mesh>
      </group>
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
  const { rig } = useSailStore();

  const points = useMemo(() => {
    // Stemhead fitting at bow - deck is higher at bow due to sheer
    // Bow freeboard ~450mm, mast freeboard ~300mm, difference = 150mm
    // So stemhead is about 150mm above mast deck level
    const bowDeckHeight = 0.15; // 150mm above mast deck (in meters)

    const deckPoint = new THREE.Vector3(
      rig.forestay_deck_point[0] * SCALE,  // X: forward at bow
      bowDeckHeight,                         // Y: deck height at bow (sheer line)
      0                                      // Z: centerline
    );
    const mastPoint = new THREE.Vector3(
      0,                                     // X: at mast
      rig.forestay_mast_height * SCALE,     // Y: hound height
      0                                      // Z: centerline
    );
    return [deckPoint, mastPoint];
  }, [rig]);

  return (
    <Line
      points={points}
      color="#888888"
      lineWidth={3}
    />
  );
}

function BlackBands() {
  const { rig } = useSailStore();
  const radius = SNIPE_RIG.mastDiameter * SCALE / 2 + 0.005;

  return (
    <>
      <mesh position={[0, rig.upper_band_height * SCALE, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[radius, 0.008, 8, 32]} />
        <meshStandardMaterial color="#000000" />
      </mesh>
      <mesh position={[0, rig.lower_band_height * SCALE, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[radius, 0.008, 8, 32]} />
        <meshStandardMaterial color="#000000" />
      </mesh>
    </>
  );
}

// 3D Hull visualization - simplified hard-chine Snipe hull
// Positioned so mast step (deck at mast position) is at Y=0 in Three.js
function SnipeHull3D() {
  const geometry = useMemo(() => {
    const geo = new THREE.BufferGeometry();

    // Snipe hull parameters (mm) per SCIRA specifications
    const LOA = 4720;           // Length overall: 15'6" = 4724mm, use 4720
    const BEAM = 1520;          // Max beam: 5'0" = 1524mm, use 1520
    const MAST_FROM_BOW = 1900; // Mast position from bow
    const FREEBOARD_BOW = 450;  // Freeboard at bow
    const FREEBOARD_MID = 300;  // Freeboard at mast (deck level = 0 reference)
    const FREEBOARD_STERN = 350;
    const DRAFT = 150;          // Draft with centerboard up

    // Deck at mast is our reference Y=0, so we offset everything
    // to put deck level at Y=0 in Three.js coordinates
    const DECK_OFFSET = -FREEBOARD_MID; // Shift hull down so deck at mast = Y=0

    const numSections = 16;     // More sections for smoother hull
    const vertices: number[] = [];
    const indices: number[] = [];

    // Generate hull sections from bow to stern
    for (let i = 0; i <= numSections; i++) {
      const t = i / numSections; // 0 = bow, 1 = stern
      const xPos = t * LOA - MAST_FROM_BOW; // X relative to mast (negative = forward)

      // Beam variation along hull - Snipe has hard chines
      let beamRatio: number;
      if (t < 0.12) {
        // Bow section - sharp entry
        beamRatio = 0.05 + 0.95 * (t / 0.12);
      } else if (t > 0.82) {
        // Stern section - transom narrows
        beamRatio = 1.0 - 0.35 * ((t - 0.82) / 0.18);
      } else {
        // Mid section - full beam
        beamRatio = 1.0;
      }
      const halfBeam = (BEAM / 2) * beamRatio;

      // Freeboard (sheer line) interpolation
      let freeboard: number;
      if (t < 0.4) {
        freeboard = FREEBOARD_BOW - (FREEBOARD_BOW - FREEBOARD_MID) * (t / 0.4);
      } else {
        freeboard = FREEBOARD_MID - (FREEBOARD_MID - FREEBOARD_STERN) * ((t - 0.4) / 0.6);
      }

      // Hull depth (keel/bottom) - Snipe has relatively flat bottom
      const depth = -DRAFT * (1 - t * 0.25);

      // Section profile points (5 per section for hard chine shape)
      const chineWidth = halfBeam * 0.75;  // Chine at 75% of beam
      const chineHeight = depth + 80;       // Chine above keel

      // Apply deck offset to put deck at mast position = Y=0
      const freeboardY = (freeboard + DECK_OFFSET) * SCALE;
      const chineY = (chineHeight + DECK_OFFSET) * SCALE;
      const keelY = (depth + DECK_OFFSET) * SCALE;

      // Vertices: keel center, chine stbd, sheer stbd, sheer port, chine port
      vertices.push(xPos * SCALE, keelY, 0);                           // Keel center
      vertices.push(xPos * SCALE, chineY, chineWidth * SCALE);         // Chine starboard
      vertices.push(xPos * SCALE, freeboardY, halfBeam * SCALE);       // Sheer starboard
      vertices.push(xPos * SCALE, freeboardY, -halfBeam * SCALE);      // Sheer port
      vertices.push(xPos * SCALE, chineY, -chineWidth * SCALE);        // Chine port
    }

    // Create triangles between sections
    const pointsPerSection = 5;
    for (let i = 0; i < numSections; i++) {
      const baseIdx = i * pointsPerSection;
      const nextBaseIdx = (i + 1) * pointsPerSection;

      // Connect each strip of the hull surface
      for (let j = 0; j < pointsPerSection - 1; j++) {
        const v0 = baseIdx + j;
        const v1 = baseIdx + j + 1;
        const v2 = nextBaseIdx + j;
        const v3 = nextBaseIdx + j + 1;

        // Two triangles per quad
        indices.push(v0, v2, v1);
        indices.push(v1, v2, v3);
      }
      // Close the hull (connect last point to first to complete the section)
      const v0 = baseIdx + pointsPerSection - 1;
      const v1 = baseIdx;
      const v2 = nextBaseIdx + pointsPerSection - 1;
      const v3 = nextBaseIdx;
      indices.push(v0, v2, v1);
      indices.push(v1, v2, v3);
    }

    geo.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
    geo.setIndex(indices);
    geo.computeVertexNormals();

    return geo;
  }, []);

  return (
    <mesh geometry={geometry}>
      <meshStandardMaterial
        color="#1e3a5f"
        transparent
        opacity={0.7}
        side={THREE.DoubleSide}
        roughness={0.6}
      />
    </mesh>
  );
}

// Anchor point markers - shows tack, head, and attachment points
function AnchorMarkers() {
  const { rig, mainsail, jib } = useSailStore();

  const markers = useMemo(() => {
    const mainsailTackHeight = rig.upper_band_height - mainsail.luff_length;

    return [
      // Mainsail tack (on mast)
      {
        pos: [0, mainsailTackHeight * SCALE, 0] as [number, number, number],
        color: '#ff6b6b',
        label: 'Main Tack'
      },
      // Mainsail head (upper black band)
      {
        pos: [0, rig.upper_band_height * SCALE, 0] as [number, number, number],
        color: '#ff6b6b',
        label: 'Main Head'
      },
      // Jib tack (stemhead fitting at bow - deck is 150mm higher due to sheer)
      {
        pos: [
          rig.forestay_deck_point[0] * SCALE,  // X: at bow
          0.15,                                  // Y: bow deck height (150mm above mast deck)
          0                                      // Z: centerline
        ] as [number, number, number],
        color: '#4ecdc4',
        label: 'Jib Tack'
      },
      // Jib head / Hound (forestay mast attachment)
      {
        pos: [0, rig.forestay_mast_height * SCALE, 0] as [number, number, number],
        color: '#4ecdc4',
        label: 'Hound'
      },
    ];
  }, [rig, mainsail, jib]);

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
    rig,
    mainsail,
    jib,
    mainsailSheetAngle,
    jibSheetAngle,
    showMast,
    showForestay,
    showBlackBands,
    showHull,
    showBothSails,
    selectedSail,
    colorMode,
  } = useSailStore();

  // Position arrays use boat coordinates: [X, Y, Z]
  // X = forward/aft (negative = forward toward bow)
  // Y = port/starboard (0 = centerline)
  // Z = height (0 = deck level)
  // SailMesh transforms these to Three.js: X→X, Z→Y(up), Y→Z

  // Mainsail positioning: tack at lower band, head at upper band (both on mast at X=0, Y=0)
  const mainsailTackHeight = rig.upper_band_height - mainsail.luff_length;
  const mainsailTack: [number, number, number] = [0, 0, mainsailTackHeight];
  const mainsailHead: [number, number, number] = [0, 0, rig.upper_band_height];

  // Jib positioning: tack at stemhead fitting (bow), head at hound (on mast)
  // Bow deck is ~150mm higher than mast deck due to sheer line
  const bowDeckHeight = 150; // mm above mast deck
  const jibTack: [number, number, number] = [
    rig.forestay_deck_point[0],  // X: forward at bow (-1850mm)
    0,                            // Y: centerline
    bowDeckHeight                 // Z: bow deck height (sheer line)
  ];
  const jibHead: [number, number, number] = [
    0,                            // X: on mast
    0,                            // Y: centerline
    rig.forestay_mast_height      // Z: hound height (4500mm)
  ];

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

      {showHull && <SnipeHull3D />}
      {showMast && <MastGeometry />}
      {showForestay && <ForestayGeometry />}
      {showBlackBands && <BlackBands />}
      <AnchorMarkers />

      {mainsailMesh && showMainsail && (
        <SailMesh
          meshData={mainsailMesh.mesh}
          defaultColor={0xe8e4d9}
          tackPosition={mainsailTack}
          headPosition={mainsailHead}
          luffLength={mainsail.luff_length}
          sheetAngle={mainsailSheetAngle}
          colorMode={colorMode}
        />
      )}

      {jibMesh && showJib && (
        <SailMesh
          meshData={jibMesh.mesh}
          defaultColor={0xf0ece3}
          tackPosition={jibTack}
          headPosition={jibHead}
          luffLength={jib.luff_length}
          sheetAngle={jibSheetAngle}
          colorMode={colorMode}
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
    setViewSetting
  } = useSailStore();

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
              className={`px-2 py-1 rounded text-left transition-colors ${
                colorMode === mode
                  ? 'bg-blue-600 text-white'
                  : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              {COLOR_MODE_LABELS[mode]}
            </button>
          ))}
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
            onChange={(e) => setMainsailSheetAngle(parseFloat(e.target.value))}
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
            onChange={(e) => setJibSheetAngle(parseFloat(e.target.value))}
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
