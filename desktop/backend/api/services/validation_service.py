"""
Validation Service - wraps scira_rules.py for API consumption.
"""

import sys
import os
from typing import Optional, List

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))))

from scira_rules import (
    SCIRA,
    SCIRAValidator,
    RigValidator,
    RuleViolation,
    ValidationReport,
    ComplianceGate,
    Severity as SCIRASeverity,
)

from snipe_geometry import Rig, RigParameters

from ..schemas.validation import (
    Severity,
    RuleViolationSchema,
    ValidationReportSchema,
    ComplianceGateSchema,
    SCIRAConstantsSchema,
    CombinedValidationResponse,
    GirthCheckResponse,
    AllGirthsResponse,
)

from .geometry_service import sail_store, schema_to_rig_params


def violation_to_schema(v: RuleViolation) -> RuleViolationSchema:
    """Convert RuleViolation dataclass to Pydantic schema."""
    severity_map = {
        SCIRASeverity.ERROR: Severity.ERROR,
        SCIRASeverity.WARNING: Severity.WARNING,
        SCIRASeverity.OPTIMIZATION: Severity.OPTIMIZATION
    }
    return RuleViolationSchema(
        rule_id=v.rule_id,
        description=v.description,
        measured_value=v.measured_value,
        max_allowed=v.max_allowed,
        severity=severity_map.get(v.severity, Severity.WARNING),
        margin=v.margin,
    )


def report_to_schema(report: ValidationReport) -> ValidationReportSchema:
    """Convert ValidationReport dataclass to Pydantic schema."""
    return ValidationReportSchema(
        sail_type=report.sail_type,
        violations=[violation_to_schema(v) for v in report.violations],
        warnings=[violation_to_schema(v) for v in report.warnings],
        passed=report.passed,
    )


def gate_to_schema(gate: ComplianceGate) -> ComplianceGateSchema:
    """Convert ComplianceGate dataclass to Pydantic schema."""
    return ComplianceGateSchema(
        is_legal=gate.is_legal,
        blocking_violations=[violation_to_schema(v) for v in gate.blocking_violations],
        warnings=[violation_to_schema(v) for v in gate.warnings],
        can_export=gate.can_export(),
        summary=gate.summary(),
    )


def get_scira_constants() -> SCIRAConstantsSchema:
    """Get all SCIRA constants for client-side display."""
    return SCIRAConstantsSchema(
        MGT_MAX=SCIRA.MGT_MAX,
        MGU_MAX=SCIRA.MGU_MAX,
        MGM_MAX=SCIRA.MGM_MAX,
        MGL_MAX=SCIRA.MGL_MAX,
        MAIN_LUFF_MAX=SCIRA.MAIN_LUFF_MAX,
        MAIN_FOOT_MAX=SCIRA.MAIN_FOOT_MAX,
        MAIN_LEECH_MAX=SCIRA.MAIN_LEECH_MAX,
        JIB_LUFF_MAX=SCIRA.JIB_LUFF_MAX,
        JIB_LEECH_MAX=SCIRA.JIB_LEECH_MAX,
        JIB_FOOT_MAX=SCIRA.JIB_FOOT_MAX,
        JG_UPPER_MAX=SCIRA.JG_UPPER_MAX,
        JG_MID_MAX=SCIRA.JG_MID_MAX,
        UPPER_BAND_MDP_MAX=SCIRA.UPPER_BAND_MDP_MAX,
        LOWER_BAND_MDP_MIN=SCIRA.LOWER_BAND_MDP_MIN,
        MAST_BAND_GAP_MAX=SCIRA.MAST_BAND_GAP_MAX,
        MEASUREMENT_TOLERANCE=SCIRA.MEASUREMENT_TOLERANCE,
        MAX_BATTENS=SCIRA.MAX_BATTENS,
        MAX_BATTEN_LENGTH=SCIRA.MAX_BATTEN_LENGTH,
        HULL_LOA=SCIRA.HULL_LOA,
        HULL_BEAM=SCIRA.HULL_BEAM,
    )


def validate_mainsail(sail_id: str) -> Optional[ValidationReportSchema]:
    """Validate a stored mainsail."""
    sail = sail_store.get_sail(sail_id)
    params = sail_store.get_params(sail_id)

    if sail is None or params is None:
        return None

    validator = SCIRAValidator(sail_type='mainsail')
    report = validator.full_validation_mainsail(sail, params)

    return report_to_schema(report)


def validate_jib(sail_id: str) -> Optional[ValidationReportSchema]:
    """Validate a stored jib."""
    sail = sail_store.get_sail(sail_id)
    params = sail_store.get_params(sail_id)

    if sail is None or params is None:
        return None

    validator = SCIRAValidator(sail_type='jib')
    report = validator.full_validation_jib(sail, params)

    return report_to_schema(report)


def validate_combined(
    mainsail_id: str,
    jib_id: str,
    rig_params: Optional[dict] = None
) -> Optional[CombinedValidationResponse]:
    """Validate both sails together."""
    mainsail = sail_store.get_sail(mainsail_id)
    main_params = sail_store.get_params(mainsail_id)
    jib = sail_store.get_sail(jib_id)
    jib_params = sail_store.get_params(jib_id)

    if None in (mainsail, main_params, jib, jib_params):
        return None

    validator = SCIRAValidator()
    main_report = validator.full_validation_mainsail(mainsail, main_params)
    jib_report = validator.full_validation_jib(jib, jib_params)

    overall_legal = main_report.is_legal() and jib_report.is_legal()

    return CombinedValidationResponse(
        mainsail=report_to_schema(main_report),
        jib=report_to_schema(jib_report),
        overall_legal=overall_legal,
        total_violations=len(main_report.violations) + len(jib_report.violations),
        total_warnings=len(main_report.warnings) + len(jib_report.warnings),
    )


def validate_rig_3d(
    mainsail_id: str,
    jib_id: str,
    rig_params_schema: dict
) -> Optional[ComplianceGateSchema]:
    """Validate complete rig in 3D with rake applied."""
    mainsail = sail_store.get_sail(mainsail_id)
    jib = sail_store.get_sail(jib_id)

    if mainsail is None or jib is None:
        return None

    # Create rig with sails
    from ..schemas.geometry import RigParametersSchema
    rig_schema = RigParametersSchema(**rig_params_schema)
    rig_params = schema_to_rig_params(rig_schema)

    rig = Rig(rig_params, mainsail, jib)

    # Run 3D validation
    validator = RigValidator(rig)
    gate = validator.full_validation()

    return gate_to_schema(gate)


def get_mainsail_girths(sail_id: str) -> Optional[AllGirthsResponse]:
    """Get all mainsail girth measurements with status."""
    sail = sail_store.get_sail(sail_id)
    if sail is None:
        return None

    girth_specs = [
        ("MGT", 0.0, SCIRA.MGT_MAX),
        ("MGU", 0.25, SCIRA.MGU_MAX),
        ("MGM", 0.50, SCIRA.MGM_MAX),
        ("MGL", 0.75, SCIRA.MGL_MAX),
    ]

    girths = []
    all_legal = True

    for code, height_from_head, max_val in girth_specs:
        height_from_foot = 1.0 - height_from_head
        measured = sail.get_girth_at_height(height_from_foot)
        margin = measured - max_val

        if measured > max_val:
            status = Severity.ERROR
            all_legal = False
        elif measured > max_val - SCIRA.MEASUREMENT_TOLERANCE:
            status = Severity.WARNING
        else:
            status = Severity.WARNING  # Just for display, actually OK
            margin = max_val - measured  # Show positive margin when under

        girths.append(GirthCheckResponse(
            girth_code=code,
            height_from_head=height_from_head,
            measured_mm=measured,
            max_allowed_mm=max_val,
            margin_mm=margin,
            status=status if measured > max_val - SCIRA.MEASUREMENT_TOLERANCE else Severity.WARNING,
        ))

    return AllGirthsResponse(
        sail_type="Mainsail",
        girths=girths,
        all_legal=all_legal,
    )


def get_jib_girths(sail_id: str) -> Optional[AllGirthsResponse]:
    """Get all jib girth measurements with status."""
    sail = sail_store.get_sail(sail_id)
    if sail is None:
        return None

    girth_specs = [
        ("JGU", 0.25, SCIRA.JG_UPPER_MAX),  # 3/4 from foot = 1/4 from head
        ("JGM", 0.50, SCIRA.JG_MID_MAX),
    ]

    girths = []
    all_legal = True

    for code, height_from_head, max_val in girth_specs:
        height_from_foot = 1.0 - height_from_head
        measured = sail.get_girth_at_height(height_from_foot)
        margin = measured - max_val

        if measured > max_val:
            status = Severity.ERROR
            all_legal = False
        elif measured > max_val - SCIRA.MEASUREMENT_TOLERANCE:
            status = Severity.WARNING
        else:
            status = Severity.WARNING
            margin = max_val - measured

        girths.append(GirthCheckResponse(
            girth_code=code,
            height_from_head=height_from_head,
            measured_mm=measured,
            max_allowed_mm=max_val,
            margin_mm=margin,
            status=status if measured > max_val - SCIRA.MEASUREMENT_TOLERANCE else Severity.WARNING,
        ))

    return AllGirthsResponse(
        sail_type="Jib",
        girths=girths,
        all_legal=all_legal,
    )


def check_export_allowed(mainsail_id: str, jib_id: str) -> dict:
    """Quick check if export should be allowed."""
    result = validate_combined(mainsail_id, jib_id)

    if result is None:
        return {
            "allowed": False,
            "reason": "Sails not found",
            "violations": 0,
            "warnings": 0,
        }

    return {
        "allowed": result.overall_legal,
        "reason": "LEGAL" if result.overall_legal else f"{result.total_violations} blocking violations",
        "violations": result.total_violations,
        "warnings": result.total_warnings,
    }
