"""
Pydantic schemas for CAD export API endpoints.
"""

from pydantic import BaseModel, Field
from typing import Optional, Literal
from enum import Enum


class ExportFormat(str, Enum):
    STEP = "step"
    STL = "stl"
    IGES = "iges"
    GLTF = "gltf"  # For Three.js (binary)
    GLB = "glb"    # For Three.js (binary packed)


class STLResolution(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ExportSailRequest(BaseModel):
    """Request to export a single sail."""

    sail_id: str = Field(description="ID of the generated sail")
    format: ExportFormat = Field(default=ExportFormat.STEP)
    filename: Optional[str] = Field(default=None, description="Output filename (auto-generated if not provided)")

    # STEP-specific options
    include_thickness: bool = Field(default=False, description="Add sail thickness for structural analysis")
    thickness_mm: float = Field(default=0.5, ge=0.1, le=2.0, description="Sail thickness in mm")

    # STL-specific options
    resolution: STLResolution = Field(default=STLResolution.HIGH)
    tolerance: float = Field(default=0.1, ge=0.01, le=1.0, description="Mesh tolerance (lower = finer)")


class ExportRigRequest(BaseModel):
    """Request to export complete rig assembly."""

    mainsail_id: str
    jib_id: str
    format: ExportFormat = Field(default=ExportFormat.STEP)
    filename: Optional[str] = None

    # Rig options
    include_mast: bool = Field(default=True)
    include_forestay: bool = Field(default=True)
    include_black_bands: bool = Field(default=True)

    # Jib positioning (if no Rig object)
    jib_offset_x: float = Field(default=-800.0, description="Jib X offset from mainsail")


class ExportResponse(BaseModel):
    """Response from export operation."""

    success: bool
    filepath: Optional[str] = None
    filename: str
    format: ExportFormat
    file_size_bytes: Optional[int] = None
    error_message: Optional[str] = None

    # For web downloads
    download_url: Optional[str] = None


class ExportValidationResponse(BaseModel):
    """Pre-export validation check."""

    can_export: bool = Field(description="True if export is allowed")
    blocking_violations: int = Field(description="Number of blocking violations")
    warnings: int = Field(description="Number of warnings")
    message: str


class GLTFMeshData(BaseModel):
    """glTF-compatible mesh for Three.js direct consumption."""

    # BufferGeometry compatible
    position: list  # Float32Array equivalent [x1, y1, z1, x2, y2, z2, ...]
    normal: list    # Float32Array normals
    uv: Optional[list] = None  # Float32Array UVs
    index: Optional[list] = None  # Uint16Array or Uint32Array indices

    # Metadata
    vertex_count: int
    face_count: int
    bounding_box: dict  # {min: [x,y,z], max: [x,y,z]}


class ThreeJSExportResponse(BaseModel):
    """Optimized response for Three.js frontend."""

    mainsail: GLTFMeshData
    jib: GLTFMeshData

    # Rig geometry (lines, not meshes)
    mast_vertices: list  # [x1,y1,z1, x2,y2,z2, ...]
    forestay_vertices: list
    upper_band_vertices: list
    lower_band_vertices: list

    # Hull outline for reference
    hull_outline: Optional[list] = None


class BatchExportRequest(BaseModel):
    """Request to export multiple configurations."""

    configs: list  # List of configuration dicts
    format: ExportFormat
    output_directory: str
    naming_pattern: str = Field(default="{name}_{index}", description="Filename pattern")


class BatchExportResponse(BaseModel):
    """Response from batch export."""

    total: int
    successful: int
    failed: int
    files: list  # List of ExportResponse
    errors: Optional[list] = None
