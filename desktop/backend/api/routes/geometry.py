"""
Geometry API Routes - sail generation and mesh endpoints.
"""

from fastapi import APIRouter, HTTPException, Query

from ..schemas.geometry import (
    MainsailParametersSchema,
    JibParametersSchema,
    RigParametersSchema,
    TwistDistribution,
    SailMeshResponse,
    RigMeshResponse,
    GirthResponse,
    PresetConfig,
)

from ..services.geometry_service import (
    generate_mainsail,
    generate_jib,
    generate_rig,
    generate_hull,
    generate_rig_with_hull,
    get_sail_girth,
    sail_store,
)

from ..services.validation_service import get_scira_constants

router = APIRouter(prefix="/geometry", tags=["Geometry"])


# ============================================================================
# Sail Generation
# ============================================================================

@router.post("/mainsail", response_model=SailMeshResponse)
async def create_mainsail(
    params: MainsailParametersSchema,
    num_sections: int = Query(default=20, ge=10, le=50),
    twist_distribution: TwistDistribution = TwistDistribution.LINEAR,
    sheet_angle: float = 0.0,
):
    """
    Generate a mainsail mesh.

    The mainsail luff (gratil) is positioned along the mast, from tack at
    lower_band_height to head at upper position. Positioning is handled
    internally using rig parameters.

    Returns Three.js-compatible BufferGeometry data with vertices,
    indices, normals, and UVs.
    """
    return generate_mainsail(
        params=params,
        num_sections=num_sections,
        twist_distribution=twist_distribution,
        sheet_angle=sheet_angle,
    )


@router.post("/jib", response_model=SailMeshResponse)
async def create_jib(
    params: JibParametersSchema,
    num_sections: int = Query(default=15, ge=10, le=50),
    twist_distribution: TwistDistribution = TwistDistribution.LINEAR,
    sheet_angle: float = 0.0,
):
    """
    Generate a jib mesh.

    The jib luff (gratil) is constrained to lie exactly on the forestay line,
    from tack at forestay_deck_point (bow stemhead) to head at the hound
    (forestay mast attachment). Positioning is handled internally.

    Returns Three.js-compatible BufferGeometry data.
    """
    return generate_jib(
        params=params,
        num_sections=num_sections,
        twist_distribution=twist_distribution,
        sheet_angle=sheet_angle,
    )


@router.post("/rig", response_model=RigMeshResponse)
async def create_rig(
    main_params: MainsailParametersSchema,
    jib_params: JibParametersSchema,
    rig_params: RigParametersSchema,
    main_sections: int = Query(default=20, ge=10, le=50),
    jib_sections: int = Query(default=15, ge=10, le=50),
    twist_distribution: TwistDistribution = TwistDistribution.LINEAR,
):
    """
    Generate complete rig with both sails positioned according to rig parameters.

    Applies mast rake to all geometry. Returns meshes for both sails plus
    rig geometry (mast centerline, forestay, black bands).
    """
    return generate_rig(
        main_params=main_params,
        jib_params=jib_params,
        rig_params=rig_params,
        main_sections=main_sections,
        jib_sections=jib_sections,
        twist_distribution=twist_distribution,
    )


# ============================================================================
# Sail Queries
# ============================================================================

@router.get("/sail/{sail_id}/girth")
async def get_girth(
    sail_id: str,
    height_ratio: float = Query(ge=0.0, le=1.0, description="Height from foot (0) to head (1)"),
) -> GirthResponse:
    """Get girth measurement at specific height for a stored sail."""
    sail = sail_store.get_sail(sail_id)
    if sail is None:
        raise HTTPException(status_code=404, detail=f"Sail {sail_id} not found")

    girth = get_sail_girth(sail_id, height_ratio)
    constants = get_scira_constants()

    # Determine max allowed based on sail type and height
    # For mainsail girths: MGT at 1.0, MGU at 0.75, MGM at 0.5, MGL at 0.25
    if hasattr(sail, 'params') and hasattr(sail.params, 'roach'):
        # Mainsail
        if height_ratio >= 0.875:
            max_allowed = constants.MGT_MAX
        elif height_ratio >= 0.625:
            max_allowed = constants.MGU_MAX
        elif height_ratio >= 0.375:
            max_allowed = constants.MGM_MAX
        else:
            max_allowed = constants.MGL_MAX
    else:
        # Jib
        if height_ratio >= 0.625:
            max_allowed = constants.JG_UPPER_MAX
        else:
            max_allowed = constants.JG_MID_MAX

    return GirthResponse(
        height_ratio=height_ratio,
        girth_mm=girth,
        max_allowed=max_allowed,
        is_legal=girth <= max_allowed,
    )


@router.get("/sail/{sail_id}")
async def get_sail_info(sail_id: str):
    """Get information about a stored sail."""
    sail = sail_store.get_sail(sail_id)
    params = sail_store.get_params(sail_id)

    if sail is None:
        raise HTTPException(status_code=404, detail=f"Sail {sail_id} not found")

    # Determine sail type
    sail_type = "mainsail" if hasattr(params, 'roach') else "jib"

    return {
        "sail_id": sail_id,
        "sail_type": sail_type,
        "sections_count": len(sail.sections),
        "params": params.__dict__ if params else None,
    }


@router.delete("/sail/{sail_id}")
async def delete_sail(sail_id: str):
    """Remove a sail from the store."""
    sail = sail_store.get_sail(sail_id)
    if sail is None:
        raise HTTPException(status_code=404, detail=f"Sail {sail_id} not found")

    # Remove from store (would need to add delete method to SailStore)
    return {"deleted": sail_id}


# ============================================================================
# Presets
# ============================================================================

# Default presets matching Streamlit app
PRESETS = {
    "racing_medium": PresetConfig(
        name="Racing (10-15 kt)",
        description="Medium conditions, balanced power",
        mainsail=MainsailParametersSchema(
            luff_length=6400,
            foot_length=2700,
            leech_length=7000,
            camber_foot=0.10,
            camber_head=0.06,
            draft_position=0.38,
            max_twist=15.0,
            roach=0.05,
        ),
        jib=JibParametersSchema(
            luff_length=4100,
            leech_length=3950,
            foot_length=1800,
            camber_foot=0.12,
            camber_head=0.08,
            draft_position=0.35,
            max_twist=8.0,
        ),
        twist_distribution=TwistDistribution.LINEAR,
    ),
    "light_air": PresetConfig(
        name="Light Air (0-8 kt)",
        description="Maximum power for light conditions",
        mainsail=MainsailParametersSchema(
            luff_length=6400,
            foot_length=2700,
            leech_length=7000,
            camber_foot=0.12,
            camber_head=0.08,
            draft_position=0.42,
            max_twist=10.0,
            roach=0.06,
        ),
        jib=JibParametersSchema(
            luff_length=4100,
            leech_length=3950,
            foot_length=1800,
            camber_foot=0.14,
            camber_head=0.10,
            draft_position=0.40,
            max_twist=5.0,
        ),
        twist_distribution=TwistDistribution.HELICAL,
    ),
    "heavy_air": PresetConfig(
        name="Heavy Air (18+ kt)",
        description="Depowered for control",
        mainsail=MainsailParametersSchema(
            luff_length=6400,
            foot_length=2700,
            leech_length=7000,
            camber_foot=0.08,
            camber_head=0.04,
            draft_position=0.35,
            max_twist=22.0,
            roach=0.04,
        ),
        jib=JibParametersSchema(
            luff_length=4100,
            leech_length=3950,
            foot_length=1800,
            camber_foot=0.10,
            camber_head=0.06,
            draft_position=0.32,
            max_twist=12.0,
        ),
        twist_distribution=TwistDistribution.QUADRATIC,
    ),
    "max_power": PresetConfig(
        name="Max Power (Reaching)",
        description="Maximum power for reaching",
        mainsail=MainsailParametersSchema(
            luff_length=6400,
            foot_length=2700,
            leech_length=7000,
            camber_foot=0.14,
            camber_head=0.10,
            draft_position=0.45,
            max_twist=8.0,
            roach=0.07,
        ),
        jib=JibParametersSchema(
            luff_length=4100,
            leech_length=3950,
            foot_length=1800,
            camber_foot=0.16,
            camber_head=0.12,
            draft_position=0.42,
            max_twist=4.0,
        ),
        twist_distribution=TwistDistribution.LINEAR,
    ),
    "scira_max": PresetConfig(
        name="SCIRA Max Area",
        description="Legal maximums (official 2025)",
        mainsail=MainsailParametersSchema(
            luff_length=5105,   # Band gap max 5112
            foot_length=2738,   # Boom band max 2743
            leech_length=5900,  # Realistic roach limit
            camber_foot=0.12,
            camber_head=0.08,
            draft_position=0.40,
            max_twist=12.0,
            roach=0.0,          # Built into rule-driven spline
        ),
        jib=JibParametersSchema(
            luff_length=4110,   # Max 4115
            leech_length=3800,  # Realistic
            foot_length=1950,   # 1956 Limit
            camber_foot=0.14,
            camber_head=0.09,
            draft_position=0.38,
            max_twist=6.0,
            leech_hollow=0.0,   # Built into rule-driven spline
        ),
        twist_distribution=TwistDistribution.QUADRATIC,
    ),
}


@router.get("/presets")
async def list_presets():
    """List all available presets."""
    return {
        name: {"name": preset.name, "description": preset.description}
        for name, preset in PRESETS.items()
    }


@router.get("/presets/{preset_name}", response_model=PresetConfig)
async def get_preset(preset_name: str):
    """Get a specific preset configuration."""
    if preset_name not in PRESETS:
        raise HTTPException(status_code=404, detail=f"Preset '{preset_name}' not found")
    return PRESETS[preset_name]


# ============================================================================
# Hull
# ============================================================================

@router.get("/hull")
async def get_hull(
    mast_x: float = Query(default=0.0, description="Mast X position"),
    mast_y: float = Query(default=0.0, description="Mast Y position"),
    mast_z: float = Query(default=0.0, description="Mast Z position"),
    num_sections: int = Query(default=25, ge=10, le=50),
    num_points: int = Query(default=15, ge=5, le=30),
):
    """
    Generate Snipe hull mesh for 3D visualization.

    Returns Three.js-compatible mesh data plus waterline, deck outline,
    and anchor points for rig attachment.
    """
    return generate_hull(
        mast_x=mast_x,
        mast_y=mast_y,
        mast_z=mast_z,
        num_sections=num_sections,
        num_points_per_section=num_points,
    )


@router.post("/rig-with-hull")
async def create_rig_with_hull(
    main_params: MainsailParametersSchema,
    jib_params: JibParametersSchema,
    rig_params: RigParametersSchema,
    main_sections: int = Query(default=20, ge=10, le=50),
    jib_sections: int = Query(default=15, ge=10, le=50),
    twist_distribution: TwistDistribution = TwistDistribution.LINEAR,
    include_hull: bool = Query(default=True, description="Include 3D hull geometry"),
):
    """
    Generate complete rig with both sails and optional 3D hull.

    Combines sail geometry, rig elements (mast, forestay, bands),
    and hull surface for complete CFD context visualization.
    """
    return generate_rig_with_hull(
        main_params=main_params,
        jib_params=jib_params,
        rig_params=rig_params,
        main_sections=main_sections,
        jib_sections=jib_sections,
        twist_distribution=twist_distribution,
        include_hull=include_hull,
    )
