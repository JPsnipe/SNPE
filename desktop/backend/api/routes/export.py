"""
Export API Routes - CAD file export.
"""

import os
import tempfile
from pathlib import Path
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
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
from ..schemas.geometry import (
    MainsailParametersSchema,
    JibParametersSchema,
    RigParametersSchema,
    TwistDistribution,
)

from ..services.geometry_service import sail_store, generate_mainsail, generate_jib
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
    Uses the current trim (sheet_angle) settings from the viewer.
    """
    sail = sail_store.get_sail(sail_id)
    if sail is None:
        raise HTTPException(status_code=404, detail=f"Sail {sail_id} not found")

    # Get stored sheet angle and sail type
    sheet_angle = sail_store.get_sheet_angle(sail_id)
    is_jib = sail_store.get_is_jib(sail_id)

    try:
        # Import CadQuery (optional dependency)
        from export_engine import SailExporterWithTrim

        exporter = SailExporterWithTrim(sail, sheet_angle=sheet_angle, is_jib=is_jib,
                                         rig_params=sail_store._current_rig_params)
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
    and some CFD workflows. Uses current trim settings.
    """
    sail = sail_store.get_sail(sail_id)
    if sail is None:
        raise HTTPException(status_code=404, detail=f"Sail {sail_id} not found")

    # Get stored sheet angle and sail type
    sheet_angle = sail_store.get_sheet_angle(sail_id)
    is_jib = sail_store.get_is_jib(sail_id)

    try:
        from export_engine import SailExporterWithTrim

        exporter = SailExporterWithTrim(sail, sheet_angle=sheet_angle, is_jib=is_jib,
                                         rig_params=sail_store._current_rig_params)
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

    Includes both sails positioned correctly with current trim settings,
    plus optional mast, forestay, and black band markers.
    """
    mainsail = sail_store.get_sail(mainsail_id)
    jib = sail_store.get_sail(jib_id)

    if mainsail is None or jib is None:
        raise HTTPException(status_code=404, detail="One or both sails not found")

    # Get stored sheet angles
    main_sheet_angle = sail_store.get_sheet_angle(mainsail_id)
    jib_sheet_angle = sail_store.get_sheet_angle(jib_id)

    # Check compliance before export
    compliance = check_export_allowed(mainsail_id, jib_id)
    if not compliance["allowed"]:
        raise HTTPException(
            status_code=400,
            detail=f"Export blocked: {compliance['reason']}",
        )

    try:
        from export_engine import RigExporterWithTrim
        from snipe_geometry import Rig

        rig = Rig(sail_store._current_rig_params, mainsail, jib)
        exporter = RigExporterWithTrim(mainsail, jib, rig,
                                        main_sheet_angle=main_sheet_angle,
                                        jib_sheet_angle=jib_sheet_angle)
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
# Positioned Sails Export (Both sails with correct spatial placement)
# ============================================================================

@router.post("/sails/positioned/{mainsail_id}/{jib_id}")
async def export_positioned_sails(
    mainsail_id: str,
    jib_id: str,
    background_tasks: BackgroundTasks,
    main_sheet_angle: float = Query(0.0),
    jib_sheet_angle: float = Query(0.0),
    lower_band_height: float = Query(1000.0),
    mast_vertical_offset: float = Query(0.0),
    forestay_deck_x: float = Query(-1850.0),
    forestay_deck_y: float = Query(0.0),
    forestay_deck_z: float = Query(450.0),
    forestay_mast_height: float = Query(4500.0),
    mast_rake: float = Query(0.0),
):
    """
    Export both sails to a single STEP file with correct spatial positioning.

    The sails are positioned using rigorous rig parameters provided by the frontend.
    """
    mainsail = sail_store.get_sail(mainsail_id)
    jib_sail = sail_store.get_sail(jib_id)

    if mainsail is None or jib_sail is None:
        raise HTTPException(status_code=404, detail="One or both sails not found")

    try:
        import cadquery as cq
        from snipe_geometry import Rig, RigParameters

        # Use parameters from query to recreate the exact rig state seen in the UI
        rig_params = RigParameters(
            mast_rake=mast_rake,
            lower_band_height=lower_band_height,
            forestay_deck_point=(forestay_deck_x, forestay_deck_y, forestay_deck_z),
            forestay_mast_height=forestay_mast_height
        )

        # Update mainsail mast offset if needed
        mainsail.params.mast_vertical_offset = mast_vertical_offset

        rig = Rig(rig_params, mainsail, jib_sail)

        # Get positioned meshes WITH sheet angles
        # Mainsail: angle applied directly (rotation around mast/Z axis)
        main_X, main_Y, main_Z = rig.transform_sail_to_global(
            mainsail, is_jib=False, sheet_angle=main_sheet_angle)

        # Jib: NEGATE angle to match frontend Three.js visualization
        # The Rodrigues rotation in get_mesh() uses opposite sign convention
        # compared to Three.js quaternion rotation around forestay axis
        jib_X, jib_Y, jib_Z = rig.transform_sail_to_global(
            jib_sail, is_jib=True, sheet_angle=-jib_sheet_angle)

        def mesh_to_loft(X, Y, Z):
            """Convert mesh arrays to CadQuery lofted surface with 3D fidelity."""
            sections = []
            for i in range(X.shape[0]):
                # Use cq.Vector to maintain 3D coordinates instead of 2D projection
                points = [cq.Vector(float(X[i, j]), float(Y[i, j]), float(Z[i, j]))
                         for j in range(X.shape[1])]
                sections.append(points)

            wires = []
            for section_pts in sections:
                # Use cq.Edge.makeSpline for true 3D splines (no projection to plane)
                edge = cq.Edge.makeSpline(section_pts)
                wire = cq.Wire.assembleEdges([edge])
                wires.append(wire)

            # ruled=True creates open ruled surface without end caps (no solid volume)
            # If ruled=False, it uses spline interpolation but might try to close the solid.
            # For sails, ruled=True is often more stable for CFD.
            return cq.Solid.makeLoft(wires, ruled=True)

        # Create lofted solids
        main_loft = mesh_to_loft(main_X, main_Y, main_Z)
        jib_loft = mesh_to_loft(jib_X, jib_Y, jib_Z)

        # Create assembly with both sails
        assembly = cq.Assembly()
        assembly.add(cq.Workplane("XY").add(main_loft), name="mainsail")
        assembly.add(cq.Workplane("XY").add(jib_loft), name="jib")

        # Export
        filepath = str(EXPORT_DIR / f"sails_positioned_{mainsail_id}_{jib_id}.step")
        assembly.save(filepath)

        background_tasks.add_task(cleanup_file, filepath)

        return FileResponse(
            filepath,
            media_type="application/step",
            filename="snipe_sails_positioned.step",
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
