"""
Validation API Routes - SCIRA compliance checking.
"""

from fastapi import APIRouter, HTTPException
from typing import Optional

from ..schemas.validation import (
    SCIRAConstantsSchema,
    ValidationReportSchema,
    ComplianceGateSchema,
    CombinedValidationResponse,
    AllGirthsResponse,
)

from ..schemas.geometry import RigParametersSchema

from ..services.validation_service import (
    get_scira_constants,
    validate_mainsail,
    validate_jib,
    validate_combined,
    validate_rig_3d,
    get_mainsail_girths,
    get_jib_girths,
    check_export_allowed,
)

router = APIRouter(prefix="/validation", tags=["Validation"])


# ============================================================================
# Constants
# ============================================================================

@router.get("/constants", response_model=SCIRAConstantsSchema)
async def get_constants():
    """
    Get all SCIRA rule constants.

    Returns all maximum dimensions, girths, and tolerances
    for client-side display and validation.
    """
    return get_scira_constants()


# ============================================================================
# Individual Sail Validation
# ============================================================================

@router.get("/mainsail/{sail_id}", response_model=ValidationReportSchema)
async def validate_mainsail_endpoint(sail_id: str):
    """
    Validate a stored mainsail against SCIRA rules.

    Checks:
    - Dimension limits (luff, foot, leech)
    - Girth limits (MGT, MGU, MGM, MGL)
    - Mast band constraints
    - Batten rules
    """
    result = validate_mainsail(sail_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Mainsail {sail_id} not found")
    return result


@router.get("/jib/{sail_id}", response_model=ValidationReportSchema)
async def validate_jib_endpoint(sail_id: str):
    """
    Validate a stored jib against SCIRA rules.

    Checks:
    - Dimension limits (luff, foot, leech)
    - Girth limits (JGU, JGM)
    """
    result = validate_jib(sail_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Jib {sail_id} not found")
    return result


# ============================================================================
# Combined Validation
# ============================================================================

@router.get("/combined/{mainsail_id}/{jib_id}", response_model=CombinedValidationResponse)
async def validate_combined_endpoint(mainsail_id: str, jib_id: str):
    """
    Validate both sails together.

    Returns combined report with overall legal status.
    """
    result = validate_combined(mainsail_id, jib_id)
    if result is None:
        raise HTTPException(status_code=404, detail="One or both sails not found")
    return result


@router.post("/rig-3d/{mainsail_id}/{jib_id}", response_model=ComplianceGateSchema)
async def validate_rig_3d_endpoint(
    mainsail_id: str,
    jib_id: str,
    rig_params: RigParametersSchema,
):
    """
    Validate complete rig in 3D with mast rake applied.

    This checks black band positions accounting for mast rake,
    which affects the vertical positions of sail head and tack.
    """
    result = validate_rig_3d(mainsail_id, jib_id, rig_params.model_dump())
    if result is None:
        raise HTTPException(status_code=404, detail="One or both sails not found")
    return result


# ============================================================================
# Girth Measurements
# ============================================================================

@router.get("/girths/mainsail/{sail_id}", response_model=AllGirthsResponse)
async def get_mainsail_girths_endpoint(sail_id: str):
    """
    Get all mainsail girth measurements with compliance status.

    Returns MGT, MGU, MGM, MGL with measured values and limits.
    """
    result = get_mainsail_girths(sail_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Mainsail {sail_id} not found")
    return result


@router.get("/girths/jib/{sail_id}", response_model=AllGirthsResponse)
async def get_jib_girths_endpoint(sail_id: str):
    """
    Get all jib girth measurements with compliance status.

    Returns JGU, JGM with measured values and limits.
    """
    result = get_jib_girths(sail_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Jib {sail_id} not found")
    return result


# ============================================================================
# Export Gate
# ============================================================================

@router.get("/can-export/{mainsail_id}/{jib_id}")
async def can_export_endpoint(mainsail_id: str, jib_id: str):
    """
    Quick check if export should be allowed.

    Returns boolean and reason.
    """
    return check_export_allowed(mainsail_id, jib_id)
