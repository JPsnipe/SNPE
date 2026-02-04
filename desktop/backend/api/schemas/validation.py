"""
Pydantic schemas for SCIRA validation API endpoints.
Maps to scira_rules.py classes for JSON serialization.
"""

from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


class Severity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    OPTIMIZATION = "OPTIMIZATION"


class RuleViolationSchema(BaseModel):
    """Single rule violation - mirrors RuleViolation dataclass."""

    rule_id: str = Field(description="Rule identifier (e.g., RULE_11_MGT)")
    description: str = Field(description="Human-readable description")
    measured_value: float = Field(description="Actual measured value (mm)")
    max_allowed: float = Field(description="Maximum allowed value (mm)")
    severity: Severity
    margin: float = Field(description="Amount over/under limit (mm)")

    class Config:
        json_schema_extra = {
            "example": {
                "rule_id": "RULE_11_MGU",
                "description": "Upper girth at 1/4 from head",
                "measured_value": 1040.0,
                "max_allowed": 1035.0,
                "severity": "ERROR",
                "margin": 5.0
            }
        }


class ValidationReportSchema(BaseModel):
    """Complete validation report for a sail."""

    sail_type: str = Field(description="'Mainsail' or 'Jib'")
    violations: List[RuleViolationSchema] = Field(default_factory=list)
    warnings: List[RuleViolationSchema] = Field(default_factory=list)
    passed: bool = Field(description="True if no ERROR violations")

    def is_legal(self) -> bool:
        return len(self.violations) == 0


class ComplianceGateSchema(BaseModel):
    """Hard-blocking validation result - gates export and racing legality."""

    is_legal: bool = Field(description="True if rig is legal for racing")
    blocking_violations: List[RuleViolationSchema] = Field(default_factory=list)
    warnings: List[RuleViolationSchema] = Field(default_factory=list)
    can_export: bool = Field(description="True if export is allowed")
    summary: str = Field(description="Human-readable summary")


class SCIRAConstantsSchema(BaseModel):
    """All SCIRA rule constants for client-side display.

    SYNCHRONIZED with scira_rules.py (Feb 2026 - VERIFIED values)
    """

    # Mainsail Girths (VERIFIED)
    MGT_MAX: float = 185.0      # VERIFIED
    MGU_MAX: float = 1035.0     # VERIFIED
    MGM_MAX: float = 1800.0     # VERIFIED
    MGL_MAX: float = 2400.0     # VERIFIED

    # Mainsail Dimensions (limited by mast/boom bands)
    MAIN_LUFF_MAX: float = 5112.0   # VERIFIED: equals band gap
    MAIN_FOOT_MAX: float = 2559.0   # VERIFIED: boom band position
    MAIN_LEECH_MAX: float = 5900.0  # Derived geometrically

    # Jib Dimensions
    JIB_LUFF_MAX: float = 4115.0
    JIB_LEECH_MAX: float = 3962.0
    JIB_FOOT_MAX: float = 1829.0

    # Jib Girths (VERIFIED)
    JG_UPPER_MAX: float = 650.0     # Estimated
    JG_MID_MAX: float = 1025.0      # VERIFIED: SCIRA General Restrictions

    # Mast Bands (VERIFIED)
    UPPER_BAND_MDP_MAX: float = 6109.0  # Pre-2001 from MDP
    LOWER_BAND_MDP_MIN: float = 410.0
    MAST_BAND_GAP_MAX: float = 5112.0   # VERIFIED

    # Tolerance
    MEASUREMENT_TOLERANCE: float = 5.0

    # Battens (VERIFIED: 2013+ rules)
    MAX_BATTENS: int = 3
    MAX_BATTEN_LENGTH: float = 800.0    # VERIFIED: 2013+ pocket length

    # Hull (VERIFIED)
    HULL_LOA: float = 4720.0    # VERIFIED
    HULL_BEAM: float = 1520.0   # VERIFIED


class ValidateMainsailRequest(BaseModel):
    """Request to validate a mainsail."""
    sail_id: str
    include_girths: bool = True
    include_dimensions: bool = True
    include_mast_bands: bool = True
    include_battens: bool = True


class ValidateJibRequest(BaseModel):
    """Request to validate a jib."""
    sail_id: str
    include_girths: bool = True
    include_dimensions: bool = True


class ValidateRigRequest(BaseModel):
    """Request to validate complete rig in 3D."""
    mainsail_id: str
    jib_id: str
    rig_params: Optional[dict] = None


class CombinedValidationResponse(BaseModel):
    """Combined validation result for both sails."""
    mainsail: ValidationReportSchema
    jib: ValidationReportSchema
    overall_legal: bool
    total_violations: int
    total_warnings: int


class GirthCheckResponse(BaseModel):
    """Response for single girth measurement check."""
    girth_code: str  # MGT, MGU, MGM, MGL
    height_from_head: float  # 0.0, 0.25, 0.50, 0.75
    measured_mm: float
    max_allowed_mm: float
    margin_mm: float
    status: Severity


class AllGirthsResponse(BaseModel):
    """Response containing all girth measurements."""
    sail_type: str
    girths: List[GirthCheckResponse]
    all_legal: bool
