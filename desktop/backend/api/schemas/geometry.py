"""
Pydantic schemas for geometry API endpoints.
Maps to snipe_geometry.py dataclasses for JSON serialization.
"""

from pydantic import BaseModel, Field
from typing import List, Tuple, Optional, Dict
from enum import Enum


class TwistDistribution(str, Enum):
    LINEAR = "linear"
    HELICAL = "helical"
    QUADRATIC = "quadratic"


class MainsailParametersSchema(BaseModel):
    """Mainsail configuration - mirrors MainsailParameters dataclass."""

    # Dimensions in mm (SCIRA limits in comments)
    luff_length: float = Field(default=6400.0, ge=100, le=8000, description="Luff length")
    foot_length: float = Field(default=2700.0, ge=100, le=4000, description="Foot length")
    leech_length: float = Field(default=7000.0, ge=100, le=9000, description="Leech length")

    # Legacy shape parameters (used if section_* not provided)
    camber_foot: float = Field(default=0.10, ge=0.04, le=0.18, description="Camber at foot (fraction)")
    camber_head: float = Field(default=0.06, ge=0.02, le=0.12, description="Camber at head (fraction)")
    draft_position: float = Field(default=0.38, ge=0.25, le=0.55, description="Draft position (0-1)")
    max_twist: float = Field(default=15.0, ge=-30, le=30, description="Max twist at head (degrees, negative = windward)")

    # Per-section shape control (3 sections: Foot, Mid, Head)
    # Draft (camber depth) as fraction of chord at each section
    section_draft: List[float] = Field(
        default=[0.10, 0.08, 0.06],
        description="Draft at [Foot, Mid, Head] sections"
    )
    # Draft position (max camber location) as fraction of chord at each section
    section_draft_position: List[float] = Field(
        default=[0.38, 0.37, 0.35],
        description="Draft position at [Foot, Mid, Head] sections"
    )
    # Heights of the control sections (0=foot, 1=head)
    section_heights: List[float] = Field(
        default=[0.0, 0.50, 1.0],
        description="Heights of control sections [Foot, Mid, Head]"
    )

    # Roach
    roach: float = Field(default=0.05, ge=0, le=0.15, description="Roach as fraction of leech")

    # Battens
    batten_positions: List[float] = Field(default=[0.25, 0.50, 0.75], description="Batten positions (0-1)")

    # Mast positioning
    mast_vertical_offset: float = Field(default=0.0, ge=0, le=500, description="Vertical offset (mm)")

    class Config:
        json_schema_extra = {
            "example": {
                "luff_length": 6400.0,
                "foot_length": 2700.0,
                "leech_length": 7000.0,
                "camber_foot": 0.10,
                "camber_head": 0.06,
                "draft_position": 0.38,
                "max_twist": 15.0,
                "section_draft": [0.10, 0.08, 0.06],
                "section_draft_position": [0.38, 0.37, 0.35],
                "section_heights": [0.0, 0.50, 1.0],
                "roach": 0.05,
                "batten_positions": [0.25, 0.50, 0.75],
                "mast_vertical_offset": 0.0
            }
        }


class JibParametersSchema(BaseModel):
    """Jib configuration - mirrors JibParameters dataclass."""

    # Dimensions in mm
    luff_length: float = Field(default=4100.0, ge=100, le=6000, description="Luff length")
    leech_length: float = Field(default=3950.0, ge=100, le=6000, description="Leech length")
    foot_length: float = Field(default=1800.0, ge=100, le=4000, description="Foot length")

    # Legacy shape parameters (used if section_* not provided)
    camber_foot: float = Field(default=0.12, ge=0.06, le=0.20, description="Camber at foot")
    camber_head: float = Field(default=0.08, ge=0.03, le=0.15, description="Camber at head")
    draft_position: float = Field(default=0.35, ge=0.25, le=0.50, description="Draft position")
    max_twist: float = Field(default=8.0, ge=-20, le=20, description="Max twist (degrees, negative = windward)")

    # Per-section shape control (3 sections: Foot, Mid, Head)
    # Draft (camber depth) as fraction of chord at each section
    section_draft: List[float] = Field(
        default=[0.12, 0.10, 0.08],
        description="Draft at [Foot, Mid, Head] sections"
    )
    # Draft position (max camber location) as fraction of chord at each section
    section_draft_position: List[float] = Field(
        default=[0.35, 0.34, 0.33],
        description="Draft position at [Foot, Mid, Head] sections"
    )
    # Heights of the control sections (0=foot, 1=head)
    section_heights: List[float] = Field(
        default=[0.0, 0.50, 1.0],
        description="Heights of control sections [Foot, Mid, Head]"
    )

    # Leech hollow
    leech_hollow: float = Field(default=0.02, ge=0, le=0.08, description="Leech hollow fraction")

    class Config:
        json_schema_extra = {
            "example": {
                "luff_length": 4100.0,
                "leech_length": 3950.0,
                "foot_length": 1800.0,
                "camber_foot": 0.12,
                "camber_head": 0.08,
                "draft_position": 0.35,
                "max_twist": 8.0,
                "section_draft": [0.12, 0.10, 0.08],
                "section_draft_position": [0.35, 0.34, 0.33],
                "section_heights": [0.0, 0.50, 1.0],
                "leech_hollow": 0.02
            }
        }


class RigParametersSchema(BaseModel):
    """Rig positioning - mirrors RigParameters dataclass per SCIRA 2025."""

    mast_rake: float = Field(default=0.0, ge=-5, le=10, description="Mast rake aft (degrees)")
    mast_deck_pivot: Tuple[float, float, float] = Field(default=(0.0, 0.0, -150.0))
    mast_length: float = Field(default=6500.0, ge=6000, le=7000)
    mast_diameter: float = Field(default=75.0, ge=50, le=100)
    # Forestay deck point: at bow sheer line (~450mm above waterline)
    forestay_deck_point: Tuple[float, float, float] = Field(default=(-1850.0, 0.0, 450.0))
    # Hound position (forestay attachment on mast) - SCIRA typical ~4500mm
    forestay_mast_height: float = Field(default=4500.0, ge=4000, le=5000, description="Hound height (mm)")
    upper_band_height: float = Field(default=5812.0, description="Upper black band height (Z = 700 + 5112)")
    lower_band_height: float = Field(default=700.0, description="Lower black band height (Z = 700)")


class MeshPosition(BaseModel):
    """3D positioning for sail mesh generation."""
    tack_pos: Tuple[float, float, float] = Field(default=(0.0, 0.0, 0.0))
    head_pos: Optional[Tuple[float, float, float]] = None
    sheet_angle: float = Field(default=0.0, ge=-45, le=45)


class GenerateSailRequest(BaseModel):
    """Request to generate a sail mesh."""
    params: MainsailParametersSchema | JibParametersSchema
    sail_type: str = Field(default="mainsail", pattern="^(mainsail|jib)$")
    num_sections: int = Field(default=20, ge=10, le=50)
    twist_distribution: TwistDistribution = TwistDistribution.LINEAR
    position: Optional[MeshPosition] = None


class ColorAttributes(BaseModel):
    """Per-vertex color attributes for sail visualization."""
    camber_depth: List[float]    # Local camber depth (0-1 normalized)
    twist_angle: List[float]     # Local twist angle (0-1 normalized)
    height_ratio: List[float]    # Height from foot (0-1)
    curvature: List[float]       # Local gaussian curvature (0-1 normalized)
    draft_position: List[float]  # Local draft position (0-1)
    pressure_proxy: List[float]  # Simplified pressure estimate based on curvature


class MeshData(BaseModel):
    """Three.js compatible mesh data."""
    vertices: List[List[float]]  # [[x, y, z], ...]
    indices: List[int]           # Triangle indices
    normals: List[List[float]]   # Vertex normals
    uvs: List[List[float]]       # UV coordinates for texturing
    color_attributes: Optional[ColorAttributes] = None  # Per-vertex color data


class SailMeshResponse(BaseModel):
    """Response containing generated sail mesh."""
    sail_id: str
    sail_type: str
    mesh: MeshData
    luff_curve: List[List[float]]
    leech_curve: List[List[float]]
    sections_count: int

    # Girths for display
    girths: dict  # {"MGT": 180.0, "MGU": 1000.0, ...}
    
    # Coordinate System Flag
    is_global_coords: bool = False  # True if mesh is already in global rig coordinates


class RigMeshResponse(BaseModel):
    """Response containing full rig geometry."""
    mainsail: SailMeshResponse
    jib: SailMeshResponse
    mast_centerline: List[List[float]]
    forestay_line: List[List[float]]
    upper_band_ring: List[List[float]]
    lower_band_ring: List[List[float]]
    markers: Dict[str, List[float]]  # Anchor positions for visualization


class GirthResponse(BaseModel):
    """Girth measurement at specific height."""
    height_ratio: float
    girth_mm: float
    max_allowed: float
    is_legal: bool


class PresetConfig(BaseModel):
    """Saved sail configuration preset."""
    name: str
    description: str
    mainsail: MainsailParametersSchema
    jib: JibParametersSchema
    rig: Optional[RigParametersSchema] = None
    twist_distribution: TwistDistribution = TwistDistribution.LINEAR
