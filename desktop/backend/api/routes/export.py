"""
Export API Routes - CAD file export.
"""

import os
import tempfile
from pathlib import Path
from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse

from ..schemas.export import (
    ExportFormat,
    STLResolution,
    ExportSailRequest,
    ExportRigRequest,
    ExportResponse,
    ExportValidationResponse,
    ThreeJSExportResponse,
    GLTFMeshData,
)

from ..services.geometry_service import sail_store
from ..services.validation_service import check_export_allowed

router = APIRouter(prefix="/export", tags=["Export"])

# Temp directory for exports
EXPORT_DIR = Path(tempfile.gettempdir()) / "snipe_sail_exports"
EXPORT_DIR.mkdir(exist_ok=True)


def cleanup_file(filepath: str):
    """Background task to clean up exported file after download."""
    try:
        if os.path.exists(filepath):
            os.remove(filepath)
    except Exception:
        pass


# ============================================================================
# Pre-Export Validation
# ============================================================================

@router.get("/validate/{mainsail_id}/{jib_id}", response_model=ExportValidationResponse)
async def validate_before_export(mainsail_id: str, jib_id: str):
    """
    Check if export should be allowed before starting export.

    Returns blocking violations count and export permission.
    """
    result = check_export_allowed(mainsail_id, jib_id)

    return ExportValidationResponse(
        can_export=result["allowed"],
        blocking_violations=result["violations"],
        warnings=result["warnings"],
        message=result["reason"],
    )


# ============================================================================
# Three.js Export (Real-time)
# ============================================================================

@router.get("/threejs/{mainsail_id}/{jib_id}", response_model=ThreeJSExportResponse)
async def export_threejs(
    mainsail_id: str,
    jib_id: str,
    include_hull: bool = False,
):
    """
    Export meshes in Three.js BufferGeometry format.

    This is the primary endpoint for real-time 3D rendering.
    Returns flat arrays ready for Float32Array consumption.
    """
    mainsail = sail_store.get_sail(mainsail_id)
    jib = sail_store.get_sail(jib_id)

    if mainsail is None or jib is None:
        raise HTTPException(status_code=404, detail="One or both sails not found")

    # Get mesh data from stored sails
    main_X, main_Y, main_Z = mainsail.get_mesh()
    jib_X, jib_Y, jib_Z = jib.get_mesh()

    # Convert to flat arrays for BufferGeometry
    def mesh_to_gltf(X, Y, Z) -> GLTFMeshData:
        num_sections, num_points = X.shape

        # Flatten position array: [x1, y1, z1, x2, y2, z2, ...]
        positions = []
        normals = []

        for i in range(num_sections):
            for j in range(num_points):
                positions.extend([float(X[i, j]), float(Y[i, j]), float(Z[i, j])])
                # Approximate normal (would be more accurate with proper calculation)
                normals.extend([0.0, 1.0, 0.0])

        # Create indices for triangulated mesh
        indices = []
        for i in range(num_sections - 1):
            for j in range(num_points - 1):
                v00 = i * num_points + j
                v10 = (i + 1) * num_points + j
                v01 = i * num_points + (j + 1)
                v11 = (i + 1) * num_points + (j + 1)
                indices.extend([v00, v10, v01, v01, v10, v11])

        # Bounding box
        bbox = {
            "min": [float(X.min()), float(Y.min()), float(Z.min())],
            "max": [float(X.max()), float(Y.max()), float(Z.max())],
        }

        return GLTFMeshData(
            position=positions,
            normal=normals,
            uv=None,  # Can add UV later
            index=indices,
            vertex_count=num_sections * num_points,
            face_count=len(indices) // 3,
            bounding_box=bbox,
        )

    main_gltf = mesh_to_gltf(main_X, main_Y, main_Z)
    jib_gltf = mesh_to_gltf(jib_X, jib_Y, jib_Z)

    # Placeholder rig geometry (would come from Rig object)
    mast_vertices = [0, 0, 0, 0, 0, 6500]  # Simple vertical line
    forestay_vertices = [-2500, 0, 0, 0, 0, 4200]
    upper_band = [0, 0, 6112]
    lower_band = [0, 0, 1000]

    return ThreeJSExportResponse(
        mainsail=main_gltf,
        jib=jib_gltf,
        mast_vertices=mast_vertices,
        forestay_vertices=forestay_vertices,
        upper_band_vertices=upper_band,
        lower_band_vertices=lower_band,
        hull_outline=None,
    )


# ============================================================================
# CAD Export (File-based)
# ============================================================================

@router.post("/sail/step/{sail_id}")
async def export_sail_step(
    sail_id: str,
    background_tasks: BackgroundTasks,
    include_thickness: bool = False,
    thickness_mm: float = 0.5,
):
    """
    Export a single sail to STEP format.

    STEP files are compatible with most CAD systems and CFD pre-processors.
    """
    sail = sail_store.get_sail(sail_id)
    if sail is None:
        raise HTTPException(status_code=404, detail=f"Sail {sail_id} not found")

    try:
        # Import CadQuery (optional dependency)
        from export_engine import SailExporter

        exporter = SailExporter(sail)
        filepath = str(EXPORT_DIR / f"sail_{sail_id}.step")
        exporter.to_step(filepath, include_thickness=include_thickness, thickness=thickness_mm)

        # Schedule cleanup
        background_tasks.add_task(cleanup_file, filepath)

        return FileResponse(
            filepath,
            media_type="application/step",
            filename=f"sail_{sail_id}.step",
        )

    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="CadQuery not installed. STEP export requires CadQuery.",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sail/stl/{sail_id}")
async def export_sail_stl(
    sail_id: str,
    background_tasks: BackgroundTasks,
    resolution: STLResolution = STLResolution.HIGH,
):
    """
    Export a single sail to STL format.

    STL files are triangulated meshes suitable for 3D printing
    and some CFD workflows.
    """
    sail = sail_store.get_sail(sail_id)
    if sail is None:
        raise HTTPException(status_code=404, detail=f"Sail {sail_id} not found")

    try:
        from export_engine import SailExporter

        exporter = SailExporter(sail)
        filepath = str(EXPORT_DIR / f"sail_{sail_id}.stl")

        tolerance_map = {
            STLResolution.LOW: 0.5,
            STLResolution.MEDIUM: 0.2,
            STLResolution.HIGH: 0.1,
        }

        exporter.to_stl(filepath, resolution=resolution.value, tolerance=tolerance_map[resolution])

        background_tasks.add_task(cleanup_file, filepath)

        return FileResponse(
            filepath,
            media_type="model/stl",
            filename=f"sail_{sail_id}.stl",
        )

    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="CadQuery not installed. STL export requires CadQuery.",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/rig/assembly/{mainsail_id}/{jib_id}")
async def export_rig_assembly(
    mainsail_id: str,
    jib_id: str,
    background_tasks: BackgroundTasks,
    include_mast: bool = True,
    include_forestay: bool = True,
    include_black_bands: bool = True,
):
    """
    Export complete rig assembly to STEP format.

    Includes both sails positioned correctly, plus optional
    mast, forestay, and black band markers.
    """
    mainsail = sail_store.get_sail(mainsail_id)
    jib = sail_store.get_sail(jib_id)

    if mainsail is None or jib is None:
        raise HTTPException(status_code=404, detail="One or both sails not found")

    # Check compliance before export
    compliance = check_export_allowed(mainsail_id, jib_id)
    if not compliance["allowed"]:
        raise HTTPException(
            status_code=400,
            detail=f"Export blocked: {compliance['reason']}",
        )

    try:
        from export_engine import RigExporter

        exporter = RigExporter(mainsail, jib)
        filepath = str(EXPORT_DIR / f"rig_{mainsail_id}_{jib_id}.step")

        exporter.to_step_assembly(
            filepath,
            include_rig_geometry=include_mast or include_forestay or include_black_bands,
        )

        background_tasks.add_task(cleanup_file, filepath)

        return FileResponse(
            filepath,
            media_type="application/step",
            filename=f"rig_assembly.step",
        )

    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="CadQuery not installed. STEP export requires CadQuery.",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Export Status
# ============================================================================

@router.get("/status")
async def export_status():
    """Check export capability status."""
    try:
        import cadquery
        cadquery_available = True
        cadquery_version = getattr(cadquery, "__version__", "unknown")
    except ImportError:
        cadquery_available = False
        cadquery_version = None

    return {
        "cadquery_available": cadquery_available,
        "cadquery_version": cadquery_version,
        "supported_formats": ["step", "stl", "iges"] if cadquery_available else ["threejs"],
        "export_directory": str(EXPORT_DIR),
    }
