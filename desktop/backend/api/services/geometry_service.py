"""
Geometry Service - wraps snipe_geometry.py for API consumption.
Handles sail generation, mesh creation, and Three.js-compatible output.
"""

import sys
import os
import uuid
import numpy as np
from typing import Dict, Tuple, Optional, List
from dataclasses import asdict

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))))

from snipe_geometry import (
    MainsailParameters,
    JibParameters,
    RigParameters,
    SailLoft,
    JibLoft,
    Rig,
    SnipeHull,
    SnipeHullParameters,
)

from ..schemas.geometry import (
    MainsailParametersSchema,
    JibParametersSchema,
    RigParametersSchema,
    TwistDistribution,
    MeshData,
    ColorAttributes,
    SailMeshResponse,
    RigMeshResponse,
)


class SailStore:
    """In-memory store for generated sails."""

    def __init__(self):
        self._sails: Dict[str, SailLoft | JibLoft] = {}
        self._params: Dict[str, MainsailParameters | JibParameters] = {}
        self._sheet_angles: Dict[str, float] = {}  # Store trim angles
        self._is_jib: Dict[str, bool] = {}  # Store sail type
        self._rigs: Dict[str, Rig] = {}
        self._current_rig_params: RigParameters = RigParameters()

    def store_sail(self, sail: SailLoft | JibLoft,
                   params: MainsailParameters | JibParameters,
                   sheet_angle: float = 0.0,
                   is_jib: bool = False) -> str:
        """Store a generated sail and return its ID."""
        sail_id = str(uuid.uuid4())[:8]
        self._sails[sail_id] = sail
        self._params[sail_id] = params
        self._sheet_angles[sail_id] = sheet_angle
        self._is_jib[sail_id] = is_jib
        print(f"[Store] Saved sail {sail_id}: sheet_angle={sheet_angle}, is_jib={is_jib}")
        return sail_id

    def get_sail(self, sail_id: str) -> Optional[SailLoft | JibLoft]:
        return self._sails.get(sail_id)

    def get_params(self, sail_id: str) -> Optional[MainsailParameters | JibParameters]:
        return self._params.get(sail_id)

    def get_sheet_angle(self, sail_id: str) -> float:
        return self._sheet_angles.get(sail_id, 0.0)

    def get_is_jib(self, sail_id: str) -> bool:
        return self._is_jib.get(sail_id, False)

    def update_sheet_angle(self, sail_id: str, sheet_angle: float) -> None:
        """Update the sheet angle for a stored sail."""
        if sail_id in self._sails:
            self._sheet_angles[sail_id] = sheet_angle

    def store_rig(self, rig: Rig) -> str:
        rig_id = str(uuid.uuid4())[:8]
        self._rigs[rig_id] = rig
        return rig_id

    def get_rig(self, rig_id: str) -> Optional[Rig]:
        return self._rigs.get(rig_id)

    def clear(self):
        self._sails.clear()
        self._params.clear()
        self._rigs.clear()


# Global store instance
sail_store = SailStore()


def schema_to_mainsail_params(schema: MainsailParametersSchema) -> MainsailParameters:
    """Convert Pydantic schema to dataclass."""
    return MainsailParameters(
        luff_length=schema.luff_length,
        foot_length=schema.foot_length,
        leech_length=schema.leech_length,
        camber_foot=schema.camber_foot,
        camber_head=schema.camber_head,
        draft_position=schema.draft_position,
        max_twist=schema.max_twist,
        section_draft=schema.section_draft,
        section_draft_position=schema.section_draft_position,
        section_heights=schema.section_heights,
        roach=schema.roach,
        batten_positions=schema.batten_positions,
        mast_vertical_offset=schema.mast_vertical_offset,
    )


def schema_to_jib_params(schema: JibParametersSchema) -> JibParameters:
    """Convert Pydantic schema to dataclass."""
    return JibParameters(
        luff_length=schema.luff_length,
        leech_length=schema.leech_length,
        foot_length=schema.foot_length,
        camber_foot=schema.camber_foot,
        camber_head=schema.camber_head,
        draft_position=schema.draft_position,
        max_twist=schema.max_twist,
        section_draft=schema.section_draft,
        section_draft_position=schema.section_draft_position,
        section_heights=schema.section_heights,
        leech_hollow=schema.leech_hollow,
    )


def schema_to_rig_params(schema: RigParametersSchema) -> RigParameters:
    """Convert Pydantic schema to dataclass."""
    return RigParameters(
        mast_rake=schema.mast_rake,
        mast_deck_pivot=schema.mast_deck_pivot,
        mast_length=schema.mast_length,
        mast_diameter=schema.mast_diameter,
        forestay_deck_point=schema.forestay_deck_point,
        forestay_mast_height=schema.forestay_mast_height,
        upper_band_height=schema.upper_band_height,
        lower_band_height=schema.lower_band_height,
    )


def mesh_arrays_to_threejs(X: np.ndarray, Y: np.ndarray, Z: np.ndarray) -> MeshData:
    """
    Convert (X, Y, Z) mesh arrays to Three.js BufferGeometry format.

    Input arrays are shape (num_sections, num_points).
    Output is triangulated mesh with vertices, indices, normals, UVs.
    """
    num_sections, num_points = X.shape

    # Flatten vertices: [x1, y1, z1, x2, y2, z2, ...]
    vertices = []
    uvs = []

    for i in range(num_sections):
        for j in range(num_points):
            vertices.append([float(X[i, j]), float(Y[i, j]), float(Z[i, j])])
            # UV: u = j / (num_points - 1), v = i / (num_sections - 1)
            u = j / (num_points - 1) if num_points > 1 else 0
            v = i / (num_sections - 1) if num_sections > 1 else 0
            uvs.append([u, v])

    # Create triangle indices (two triangles per quad)
    indices = []
    for i in range(num_sections - 1):
        for j in range(num_points - 1):
            # Vertex indices in flattened array
            v00 = i * num_points + j
            v10 = (i + 1) * num_points + j
            v01 = i * num_points + (j + 1)
            v11 = (i + 1) * num_points + (j + 1)

            # Triangle 1: v00, v10, v01
            indices.extend([v00, v10, v01])
            # Triangle 2: v01, v10, v11
            indices.extend([v01, v10, v11])

    # Calculate normals (per-vertex, averaged from adjacent faces)
    normals = calculate_vertex_normals(vertices, indices)

    return MeshData(
        vertices=vertices,
        indices=indices,
        normals=normals,
        uvs=uvs,
    )


def calculate_vertex_normals(vertices: List[List[float]],
                             indices: List[int]) -> List[List[float]]:
    """Calculate per-vertex normals by averaging face normals."""
    num_vertices = len(vertices)
    normals = [[0.0, 0.0, 0.0] for _ in range(num_vertices)]

    # Iterate through triangles
    for i in range(0, len(indices), 3):
        i0, i1, i2 = indices[i], indices[i + 1], indices[i + 2]

        v0 = np.array(vertices[i0])
        v1 = np.array(vertices[i1])
        v2 = np.array(vertices[i2])

        # Calculate face normal
        edge1 = v1 - v0
        edge2 = v2 - v0
        face_normal = np.cross(edge1, edge2)

        # Normalize
        length = np.linalg.norm(face_normal)
        if length > 1e-10:
            face_normal = face_normal / length

        # Add to vertex normals
        for idx in [i0, i1, i2]:
            normals[idx][0] += face_normal[0]
            normals[idx][1] += face_normal[1]
            normals[idx][2] += face_normal[2]

    # Normalize all vertex normals
    for i in range(num_vertices):
        n = np.array(normals[i])
        length = np.linalg.norm(n)
        if length > 1e-10:
            normals[i] = (n / length).tolist()
        else:
            normals[i] = [0.0, 0.0, 1.0]  # Default up

    return normals


def calculate_color_attributes(
    sail: 'SailLoft | JibLoft',
    X: np.ndarray,
    Y: np.ndarray,
    Z: np.ndarray,
    normals: List[List[float]]
) -> ColorAttributes:
    """
    Calculate per-vertex color attributes for sail visualization.

    Computes multiple scalar fields useful for sail analysis:
    - camber_depth: Local camber depth normalized to max
    - twist_angle: Twist angle normalized to max twist
    - height_ratio: Vertical position from foot (0) to head (1)
    - curvature: Local gaussian curvature estimate
    - draft_position: Position of max camber along chord
    - pressure_proxy: Simplified pressure estimate (higher curvature = lower pressure)
    """
    num_sections, num_points = X.shape
    num_vertices = num_sections * num_points

    camber_depth = []
    twist_angle = []
    height_ratio = []
    curvature = []
    draft_position = []
    pressure_proxy = []

    # Get max values for normalization
    max_camber = max(s.camber for s in sail.sections) if sail.sections else 0.12
    max_twist = sail.params.max_twist if hasattr(sail.params, 'max_twist') else 15.0

    for i in range(num_sections):
        section = sail.sections[i] if i < len(sail.sections) else sail.sections[-1]

        for j in range(num_points):
            # Height ratio (0 = foot, 1 = head)
            h = i / (num_sections - 1) if num_sections > 1 else 0
            height_ratio.append(h)

            # Camber depth - get local Y displacement normalized
            # In local section coords, Y represents camber depth
            section_pts = section.points if section.points is not None else np.zeros((num_points, 2))
            if j < len(section_pts):
                local_y = section_pts[j, 1] if len(section_pts) > j else 0
                max_local_y = np.max(section_pts[:, 1]) if len(section_pts) > 0 else 1
                camber_norm = local_y / max_local_y if max_local_y > 0 else 0
            else:
                camber_norm = 0
            camber_depth.append(float(camber_norm))

            # Twist angle normalized (0 at foot, 1 at max twist)
            twist_norm = section.twist / max_twist if max_twist > 0 else 0
            twist_angle.append(float(twist_norm))

            # Draft position (constant per section but included per vertex)
            draft_position.append(float(section.draft_position))

    # Calculate curvature using vertex normals and positions
    # Use discrete curvature estimation: divergence of normals
    vertices_array = np.column_stack([X.flatten(), Y.flatten(), Z.flatten()])
    normals_array = np.array(normals)

    for i in range(num_sections):
        for j in range(num_points):
            idx = i * num_points + j

            # Estimate gaussian curvature from normal variation
            # Sample neighbors in both directions
            neighbors_idx = []
            if i > 0:
                neighbors_idx.append((i - 1) * num_points + j)
            if i < num_sections - 1:
                neighbors_idx.append((i + 1) * num_points + j)
            if j > 0:
                neighbors_idx.append(i * num_points + (j - 1))
            if j < num_points - 1:
                neighbors_idx.append(i * num_points + (j + 1))

            if len(neighbors_idx) > 0:
                # Curvature ≈ divergence of normals
                current_normal = normals_array[idx]
                normal_diffs = []
                for n_idx in neighbors_idx:
                    neighbor_normal = normals_array[n_idx]
                    diff = np.linalg.norm(current_normal - neighbor_normal)
                    normal_diffs.append(diff)

                # Average normal difference as curvature proxy
                curv = np.mean(normal_diffs)
            else:
                curv = 0

            curvature.append(float(curv))

    # Normalize curvature to 0-1 range
    max_curv = max(curvature) if curvature else 1
    if max_curv > 0:
        curvature = [c / max_curv for c in curvature]

    # Pressure proxy: inverse of curvature (high curvature = low pressure = suction side)
    # Also factor in camber depth (more camber = more lift/pressure difference)
    for i in range(num_vertices):
        # Combine curvature and camber for pressure estimate
        # Higher curvature on suction side correlates with lower pressure
        pressure = 1.0 - curvature[i] * 0.7 - camber_depth[i] * 0.3
        pressure_proxy.append(max(0, min(1, pressure)))

    return ColorAttributes(
        camber_depth=camber_depth,
        twist_angle=twist_angle,
        height_ratio=height_ratio,
        curvature=curvature,
        draft_position=draft_position,
        pressure_proxy=pressure_proxy,
    )


def mesh_arrays_to_threejs_with_colors(
    X: np.ndarray,
    Y: np.ndarray,
    Z: np.ndarray,
    sail: 'SailLoft | JibLoft'
) -> MeshData:
    """
    Convert (X, Y, Z) mesh arrays to Three.js BufferGeometry format with color attributes.
    """
    num_sections, num_points = X.shape

    # Flatten vertices
    vertices = []
    uvs = []

    for i in range(num_sections):
        for j in range(num_points):
            vertices.append([float(X[i, j]), float(Y[i, j]), float(Z[i, j])])
            u = j / (num_points - 1) if num_points > 1 else 0
            v = i / (num_sections - 1) if num_sections > 1 else 0
            uvs.append([u, v])

    # Create triangle indices
    indices = []
    for i in range(num_sections - 1):
        for j in range(num_points - 1):
            v00 = i * num_points + j
            v10 = (i + 1) * num_points + j
            v01 = i * num_points + (j + 1)
            v11 = (i + 1) * num_points + (j + 1)
            indices.extend([v00, v10, v01])
            indices.extend([v01, v10, v11])

    # Calculate normals
    normals = calculate_vertex_normals(vertices, indices)

    # Calculate color attributes
    color_attributes = calculate_color_attributes(sail, X, Y, Z, normals)

    return MeshData(
        vertices=vertices,
        indices=indices,
        normals=normals,
        uvs=uvs,
        color_attributes=color_attributes,
    )


def generate_mainsail(
    params: MainsailParametersSchema,
    num_sections: int = 20,
    twist_distribution: TwistDistribution = TwistDistribution.LINEAR,
    sheet_angle: float = 0.0,
) -> SailMeshResponse:
    """Generate mainsail mesh using full rig context to ensure correct attachment."""

    # Convert schema to dataclass
    main_params = schema_to_mainsail_params(params)

    # Use cached rig params or default
    rig_p = sail_store._current_rig_params
    
    # Create loft
    sail = SailLoft(main_params)
    sail.generate_sections(num_sections)
    sail.apply_twist_distribution(twist_distribution.value)

    # Use Rig logic for consistent transformation
    # NOTE: sheet_angle=0 for visualization (frontend handles rotation)
    # The sheet_angle is stored separately for export only
    rig = Rig(rig_p, mainsail=sail, jib=None)
    X, Y, Z = rig.transform_sail_to_global(sail, is_jib=False, sheet_angle=0.0)

    # Convert to Three.js format with color attributes
    mesh_data = mesh_arrays_to_threejs_with_colors(X, Y, Z, sail)

    # Get curves from global mesh
    luff_curve = np.column_stack([X[:, 0], Y[:, 0], Z[:, 0]]).tolist()
    leech_curve = np.column_stack([X[:, -1], Y[:, -1], Z[:, -1]]).tolist()

    # Calculate girths
    girths = {
        "MGT": sail.get_girth_at_height(1.0),    # Head
        "MGU": sail.get_girth_at_height(0.75),   # 1/4 from head
        "MGM": sail.get_girth_at_height(0.50),   # 1/2 from head
        "MGL": sail.get_girth_at_height(0.25),   # 3/4 from head
    }

    # Store sail with sheet angle for export
    sail_id = sail_store.store_sail(sail, main_params, sheet_angle=sheet_angle, is_jib=False)

    return SailMeshResponse(
        sail_id=sail_id,
        sail_type="mainsail",
        mesh=mesh_data,
        luff_curve=luff_curve,
        leech_curve=leech_curve,
        sections_count=num_sections,
        girths=girths,
        is_global_coords=True,
    )


def generate_jib(
    params: JibParametersSchema,
    num_sections: int = 15,
    twist_distribution: TwistDistribution = TwistDistribution.LINEAR,
    sheet_angle: float = 0.0,
) -> SailMeshResponse:
    """Generate jib mesh using full rig context to ensure correct attachment."""

    # Convert schema to dataclass
    jib_params = schema_to_jib_params(params)
    
    # Use cached rig params or default
    rig_p = sail_store._current_rig_params
    
    # Create loft
    sail = JibLoft(jib_params)
    sail.generate_sections(num_sections)
    sail.apply_twist_distribution(twist_distribution.value)

    # Use Rig logic for consistent transformation
    # NOTE: sheet_angle=0 for visualization (frontend handles rotation)
    # The sheet_angle is stored separately for export only
    rig = Rig(rig_p, mainsail=None, jib=sail)
    X, Y, Z = rig.transform_sail_to_global(sail, is_jib=True, sheet_angle=0.0)

    # Convert to Three.js format with color attributes
    mesh_data = mesh_arrays_to_threejs_with_colors(X, Y, Z, sail)

    # Get curves from global mesh
    luff_curve = np.column_stack([X[:, 0], Y[:, 0], Z[:, 0]]).tolist()
    leech_curve = np.column_stack([X[:, -1], Y[:, -1], Z[:, -1]]).tolist()
    
    # Store sail with sheet angle for export
    sail_id = sail_store.store_sail(sail, jib_params, sheet_angle=sheet_angle, is_jib=True)

    return SailMeshResponse(
        sail_id=sail_id,
        sail_type="jib",
        mesh=mesh_data,
        luff_curve=luff_curve,
        leech_curve=leech_curve,
        sections_count=num_sections,
        girths={
            "JGU": sail.get_girth_at_height(0.75),
            "JGM": sail.get_girth_at_height(0.50),
        },
        is_global_coords=True,
    )


def generate_rig(
    main_params: MainsailParametersSchema,
    jib_params: JibParametersSchema,
    rig_params: RigParametersSchema,
    main_sections: int = 20,
    jib_sections: int = 15,
    twist_distribution: TwistDistribution = TwistDistribution.LINEAR,
) -> RigMeshResponse:
    """Generate complete rig with positioned sails."""

    # Convert schemas
    main_p = schema_to_mainsail_params(main_params)
    jib_p = schema_to_jib_params(jib_params)
    rig_p = schema_to_rig_params(rig_params)

    # Cache rig params for individual updates
    sail_store._current_rig_params = rig_p

    # Create sails
    mainsail = SailLoft(main_p)
    mainsail.generate_sections(main_sections)
    mainsail.apply_twist_distribution(twist_distribution.value)

    jib = JibLoft(jib_p)
    jib.generate_sections(jib_sections)
    jib.apply_twist_distribution(twist_distribution.value)

    # Create rig
    rig = Rig(rig_p, mainsail, jib)

    # Transform sails to global coordinates
    main_X, main_Y, main_Z = rig.transform_sail_to_global(mainsail, is_jib=False)
    jib_X, jib_Y, jib_Z = rig.transform_sail_to_global(jib, is_jib=True)

    # Convert to Three.js format with color attributes
    main_mesh = mesh_arrays_to_threejs_with_colors(main_X, main_Y, main_Z, mainsail)
    jib_mesh = mesh_arrays_to_threejs_with_colors(jib_X, jib_Y, jib_Z, jib)

    # Store sails
    main_id = sail_store.store_sail(mainsail, main_p)
    jib_id = sail_store.store_sail(jib, jib_p)

    # Get rig geometry
    mast_centerline = rig.get_mast_centerline().tolist()
    forestay_line = rig.get_forestay_line().tolist()
    upper_ring, lower_ring = rig.get_black_band_rings()

    # Build responses
    main_response = SailMeshResponse(
        sail_id=main_id,
        sail_type="mainsail",
        mesh=main_mesh,
        luff_curve=np.column_stack([main_X[:, 0], main_Y[:, 0], main_Z[:, 0]]).tolist(),
        leech_curve=np.column_stack([main_X[:, -1], main_Y[:, -1], main_Z[:, -1]]).tolist(),
        sections_count=main_sections,
        girths={
            "MGT": mainsail.get_girth_at_height(1.0),
            "MGU": mainsail.get_girth_at_height(0.75),
            "MGM": mainsail.get_girth_at_height(0.50),
            "MGL": mainsail.get_girth_at_height(0.25),
        },
        is_global_coords=True,
    )

    jib_response = SailMeshResponse(
        sail_id=jib_id,
        sail_type="jib",
        mesh=jib_mesh,
        luff_curve=np.column_stack([jib_X[:, 0], jib_Y[:, 0], jib_Z[:, 0]]).tolist(),
        leech_curve=np.column_stack([jib_X[:, -1], jib_Y[:, -1], jib_Z[:, -1]]).tolist(),
        sections_count=jib_sections,
        girths={
            "JGU": jib.get_girth_at_height(0.75),
            "JGM": jib.get_girth_at_height(0.50),
        },
        is_global_coords=True,
    )

    # Get marker positions (single source of truth for anchor points)
    markers = rig.get_marker_positions()

    return RigMeshResponse(
        mainsail=main_response,
        jib=jib_response,
        mast_centerline=mast_centerline,
        forestay_line=forestay_line,
        upper_band_ring=upper_ring.tolist(),
        lower_band_ring=lower_ring.tolist(),
        markers=markers,
    )


def get_sail_girth(sail_id: str, height_ratio: float) -> Optional[float]:
    """Get girth at specific height for a stored sail."""
    sail = sail_store.get_sail(sail_id)
    if sail is None:
        return None
    return sail.get_girth_at_height(height_ratio)


def generate_hull(
    mast_x: float = 0.0,
    mast_y: float = 0.0,
    mast_z: float = 0.0,
    num_sections: int = 25,
    num_points_per_section: int = 15,
) -> dict:
    """
    Generate Snipe hull mesh for 3D visualization.

    Args:
        mast_x, mast_y, mast_z: Mast position (hull is relative to mast)
        num_sections: Number of longitudinal sections
        num_points_per_section: Points per cross-section

    Returns:
        Dictionary with mesh data, waterline, deck outline, and anchor points
    """
    hull = SnipeHull(mast_position=(mast_x, mast_y, mast_z))

    # Get mesh
    X, Y, Z = hull.get_mesh(num_sections, num_points_per_section)

    # Convert to Three.js format
    mesh_data = mesh_arrays_to_threejs(X, Y, Z)

    # Get waterline and deck outline
    waterline = hull.get_waterline(z_level=0.0).tolist()
    deck_outline = hull.get_deck_outline().tolist()

    # Get anchor points
    anchor_points = {
        name: pos.tolist()
        for name, pos in hull.get_anchor_points().items()
    }

    return {
        "mesh": mesh_data.dict() if hasattr(mesh_data, 'dict') else {
            "vertices": mesh_data.vertices,
            "indices": mesh_data.indices,
            "normals": mesh_data.normals,
            "uvs": mesh_data.uvs,
        },
        "waterline": waterline,
        "deck_outline": deck_outline,
        "anchor_points": anchor_points,
        "params": {
            "loa": hull.params.loa,
            "beam": hull.params.beam,
            "freeboard_bow": hull.params.freeboard_bow,
            "freeboard_stern": hull.params.freeboard_stern,
            "mast_from_bow": hull.params.mast_from_bow,
        }
    }


def generate_rig_with_hull(
    main_params: MainsailParametersSchema,
    jib_params: JibParametersSchema,
    rig_params: RigParametersSchema,
    main_sections: int = 20,
    jib_sections: int = 15,
    twist_distribution: TwistDistribution = TwistDistribution.LINEAR,
    include_hull: bool = True,
) -> dict:
    """
    Generate complete rig with positioned sails and optional hull.

    Returns RigMeshResponse plus hull data if requested.
    """
    # Generate rig (sails + rig geometry)
    rig_response = generate_rig(
        main_params=main_params,
        jib_params=jib_params,
        rig_params=rig_params,
        main_sections=main_sections,
        jib_sections=jib_sections,
        twist_distribution=twist_distribution,
    )

    result = rig_response.dict() if hasattr(rig_response, 'dict') else rig_response

    # Add hull if requested
    if include_hull:
        hull_data = generate_hull(
            mast_x=rig_params.mast_deck_pivot[0],
            mast_y=rig_params.mast_deck_pivot[1],
            mast_z=rig_params.mast_deck_pivot[2],
        )
        result["hull"] = hull_data

    return result
