"""
Snipe Sail Studio - SCIRA Compliance Engine

Enforce all SCIRA Snipe class rules with real-time validation.
Based on official SCIRA measurement rules.
"""

from dataclasses import dataclass, field
from typing import List, Optional, TYPE_CHECKING
from enum import Enum

if TYPE_CHECKING:
    from snipe_geometry import SailLoft, JibLoft, MainsailParameters, JibParameters, Rig


class Severity(Enum):
    """Violation severity levels."""
    ERROR = "ERROR"      # Must be fixed before racing
    WARNING = "WARNING"  # Within tolerance but close to limit
    OPTIMIZATION = "OPTIMIZATION"  # Legal but significant area left on table


@dataclass
class SCIRAConstants:
    """Constants from Official SCIRA Rules."""

    # Mainsail Girths (Rule 11) - measured perpendicular to luff
    MGT_MAX: float = 185.0       # mm - Headboard width
    MGU_MAX: float = 1035.0      # mm - Upper quarter girth (CORRECTED from 1067)
    MGM_MAX: float = 1800.0      # mm - Mid-girth (CORRECTED from 1755)
    MGL_MAX: float = 2400.0      # mm - Lower quarter girth (CORRECTED from 2238)

    # Mainsail Dimensions (SCIRA Rule 11)
    # NOTE: Luff/foot not measured directly - limited by mast/boom bands
    MAIN_LUFF_MAX: float = 5112.0    # mm (VERIFIED: equals MAST_BAND_GAP_MAX)
    MAIN_FOOT_MAX: float = 2559.0    # mm (VERIFIED: boom band position from mast)
    MAIN_LEECH_MAX: float = 5900.0   # mm (derived geometrically, not directly specified)

    # Jib Dimensions
    JIB_LUFF_MAX: float = 4115.0     # mm
    JIB_LEECH_MAX: float = 3962.0    # mm (CORRECTED from 3800)
    JIB_FOOT_MAX: float = 1829.0     # mm (CORRECTED from 1956 - CRITICAL: ACCEPTED ILLEGAL)

    # Jib Girths (VERIFIED: SCIRA General Restrictions)
    JG_UPPER_MAX: float = 650.0      # mm - Upper girth (estimated, no official spec found)
    JG_MID_MAX: float = 1025.0       # mm - Mid-girth (VERIFIED: "1025mm maximum" per SCIRA)

    # Mast Black Bands (SCIRA Rule 6 - VERIFIED)
    # MDP = Mast Datum Point (sheer line intersection)
    # Pre-2001 boats: upper band at 6109mm from MDP
    # Post-2001 boats: upper band at 6499mm from heel point
    UPPER_BAND_MDP_MAX: float = 6109.0    # mm - Upper band max (pre-2001 from MDP)
    LOWER_BAND_MDP_MIN: float = 410.0     # mm - Lower band min height from MDP
    MAST_BAND_GAP_MAX: float = 5112.0     # mm - Max distance between bands (VERIFIED)

    # Legacy compatibility (derived from new constants)
    UPPER_BAND_HEIGHT: float = 6109.0     # mm from MDP (pre-2001)
    LOWER_BAND_HEIGHT: float = 997.0      # mm from MDP (derived: 6109 - 5112)

    # Tolerances
    MEASUREMENT_TOLERANCE: float = 5.0  # mm (+/-)

    # Battens (VERIFIED: 2013+ rules allow 800mm pockets)
    MAX_BATTENS: int = 3
    MAX_BATTEN_LENGTH: float = 800.0    # mm (VERIFIED: 2013+ rules for lower/mid pockets)
    FULL_TOP_BATTEN_ALLOWED: bool = True  # Permitted since Jan 1, 2013

    # Hull Dimensions (Snipe Class - Rule 3 - VERIFIED)
    HULL_LOA: float = 4720.0            # mm - Length Overall (15'6") - VERIFIED
    HULL_BEAM: float = 1520.0           # mm - Maximum beam (5'0") - VERIFIED
    MAST_FROM_BOW: float = 1524.0       # mm - Mast position from bow (60" historical rule)
    FORESTAY_FROM_BOW: float = 50.0     # mm - Stemhead fitting ~50mm aft of bow tip
    HULL_FREEBOARD_BOW: float = 450.0   # mm - Freeboard at bow (sheer)
    HULL_FREEBOARD_MID: float = 300.0   # mm - Freeboard at mast (sheer)
    HULL_FREEBOARD_STERN: float = 350.0 # mm - Freeboard at stern (sheer)
    HULL_DRAFT: float = 150.0           # mm - Draft with centerboard up

    # Rig Positioning (derived from hull/mast dimensions)
    # MDP (Mast Datum Point) is at deck level where mast intersects sheer
    FORESTAY_DECK_X: float = -1850.0    # mm - Forward of MDP (MAST_FROM_BOW - FORESTAY_FROM_BOW)
    FORESTAY_DECK_Y: float = 0.0        # mm - Centerline
    FORESTAY_DECK_Z: float = 450.0      # mm - Bow sheer height (above waterline datum)
    FORESTAY_HOUND_HEIGHT: float = 4500.0  # mm - Standard hound position from MDP
    MAST_STEP_Z: float = -150.0         # mm - Mast step below deck (on hull bottom)


# Global constants instance
SCIRA = SCIRAConstants()


@dataclass
class RuleViolation:
    """Represents a single rule violation."""

    rule_id: str           # e.g., "RULE_11_MGT"
    description: str       # Human-readable description
    measured_value: float  # Actual measured value
    max_allowed: float     # Maximum allowed value
    severity: Severity     # ERROR or WARNING
    margin: float = 0.0    # How much over/under the limit

    def __post_init__(self):
        self.margin = self.measured_value - self.max_allowed

    def __str__(self) -> str:
        status = "OVER" if self.margin > 0 else "OK"
        return f"[{self.severity.value}] {self.rule_id}: {self.description} - " \
               f"{self.measured_value:.1f}mm (max: {self.max_allowed:.1f}mm) [{status}]"


@dataclass
class ValidationReport:
    """Complete validation report for a sail."""

    sail_type: str
    violations: List[RuleViolation] = field(default_factory=list)
    warnings: List[RuleViolation] = field(default_factory=list)
    passed: bool = True

    def add_violation(self, violation: RuleViolation) -> None:
        if violation.severity == Severity.ERROR:
            self.violations.append(violation)
            self.passed = False
        else:
            self.warnings.append(violation)

    def is_legal(self) -> bool:
        """Check if sail is legal for racing."""
        return len(self.violations) == 0

    def summary(self) -> str:
        """Get summary string."""
        status = "LEGAL" if self.is_legal() else "ILLEGAL"
        return f"{self.sail_type} - {status}: {len(self.violations)} errors, {len(self.warnings)} warnings"


@dataclass
class ComplianceGate:
    """Hard-blocking validation - gates export and racing legality."""
    is_legal: bool = True
    blocking_violations: List[RuleViolation] = field(default_factory=list)
    warnings: List[RuleViolation] = field(default_factory=list)

    def add_violation(self, v: RuleViolation) -> None:
        """Add a violation, updating legal status if ERROR."""
        if v.severity == Severity.ERROR:
            self.is_legal = False
            self.blocking_violations.append(v)
        else:
            self.warnings.append(v)

    def can_export(self) -> bool:
        """Check if export should be allowed."""
        return self.is_legal

    def summary(self) -> str:
        """Get summary string."""
        status = "LEGAL" if self.is_legal else "ILLEGAL"
        return f"Rig {status}: {len(self.blocking_violations)} blocking, {len(self.warnings)} warnings"


class SCIRAValidator:
    """Main validation engine for SCIRA compliance."""

    def __init__(self, sail_type: str = 'mainsail'):
        self.sail_type = sail_type
        self.constants = SCIRA

    def validate_mainsail_girths(self, sail: 'SailLoft') -> List[RuleViolation]:
        """Check MGT, MGU, MGM, MGL against maximums."""
        violations = []

        # Girth measurement points (fraction from head)
        girth_specs = [
            (0.0, 'MGT', self.constants.MGT_MAX, "Top girth at head"),
            (0.25, 'MGU', self.constants.MGU_MAX, "Upper girth at 1/4 from head"),
            (0.50, 'MGM', self.constants.MGM_MAX, "Middle girth at 1/2 from head"),
            (0.75, 'MGL', self.constants.MGL_MAX, "Lower girth at 3/4 from head"),
        ]

        for height_from_head, code, max_val, desc in girth_specs:
            # Convert to height from foot (our coordinate system)
            height_from_foot = 1.0 - height_from_head
            measured = sail.get_girth_at_height(height_from_foot)

            if measured > max_val:
                severity = Severity.ERROR
            elif measured > max_val - self.constants.MEASUREMENT_TOLERANCE:
                severity = Severity.WARNING
            else:
                continue  # No violation

            violations.append(RuleViolation(
                rule_id=f"RULE_11_{code}",
                description=desc,
                measured_value=measured,
                max_allowed=max_val,
                severity=severity
            ))

        return violations

    def validate_mainsail_dimensions(self, params: 'MainsailParameters') -> List[RuleViolation]:
        """Check luff, foot, leech lengths for mainsail."""
        violations = []

        dimension_specs = [
            (params.luff_length, self.constants.MAIN_LUFF_MAX, 'MAIN_LUFF', 'Mainsail luff length'),
            (params.foot_length, self.constants.MAIN_FOOT_MAX, 'MAIN_FOOT', 'Mainsail foot length'),
            (params.leech_length, self.constants.MAIN_LEECH_MAX, 'MAIN_LEECH', 'Mainsail leech length'),
        ]

        for measured, max_val, code, desc in dimension_specs:
            if measured > max_val:
                severity = Severity.ERROR
            elif measured > max_val - self.constants.MEASUREMENT_TOLERANCE:
                severity = Severity.WARNING
            else:
                continue

            violations.append(RuleViolation(
                rule_id=f"RULE_{code}",
                description=desc,
                measured_value=measured,
                max_allowed=max_val,
                severity=severity
            ))

        return violations

    def check_maximization(self, params: 'MainsailParameters') -> List[RuleViolation]:
        """Check if sails are maximized (within 15mm of limit)."""
        suggestions = []
        
        # Mainsail Foot
        if params.foot_length < self.constants.MAIN_FOOT_MAX - 15.0:
            suggestions.append(RuleViolation(
                rule_id="OPT_MAIN_FOOT",
                description="Mainsail foot can be extended for more area",
                measured_value=params.foot_length,
                max_allowed=self.constants.MAIN_FOOT_MAX,
                severity=Severity.OPTIMIZATION
            ))
            
        return suggestions

    def validate_jib_dimensions(self, params: 'JibParameters') -> List[RuleViolation]:
        """Check luff, foot, leech lengths for jib."""
        violations = []

        dimension_specs = [
            (params.luff_length, self.constants.JIB_LUFF_MAX, 'JIB_LUFF', 'Jib luff length'),
            (params.foot_length, self.constants.JIB_FOOT_MAX, 'JIB_FOOT', 'Jib foot length'),
            (params.leech_length, self.constants.JIB_LEECH_MAX, 'JIB_LEECH', 'Jib leech length'),
        ]

        for measured, max_val, code, desc in dimension_specs:
            if measured > max_val:
                severity = Severity.ERROR
            elif measured > max_val - self.constants.MEASUREMENT_TOLERANCE:
                severity = Severity.WARNING
            else:
                continue

            violations.append(RuleViolation(
                rule_id=f"RULE_{code}",
                description=desc,
                measured_value=measured,
                max_allowed=max_val,
                severity=severity
            ))

        return violations

    def validate_mast_bands(self, luff_length: float,
                           vertical_offset: float = 0.0) -> List[RuleViolation]:
        """
        Ensure sail stays within black band limits per 2025 SCIRA Rule 6.

        Args:
            luff_length: Mainsail luff length in mm
            vertical_offset: "Holgura" - how much the sail is dropped from upper band

        Checks:
            1. Luff length cannot exceed the band gap (5112mm)
            2. When dropped, tack must stay above lower band minimum (410mm from MDP)
        """
        violations = []

        # Check 1: Luff length vs band gap
        if luff_length > self.constants.MAST_BAND_GAP_MAX:
            violations.append(RuleViolation(
                rule_id="RULE_6_BAND_GAP",
                description="Luff exceeds mast band gap (5112mm max)",
                measured_value=luff_length,
                max_allowed=self.constants.MAST_BAND_GAP_MAX,
                severity=Severity.ERROR
            ))
        elif luff_length > self.constants.MAST_BAND_GAP_MAX - self.constants.MEASUREMENT_TOLERANCE:
            violations.append(RuleViolation(
                rule_id="RULE_6_BAND_GAP",
                description="Luff near mast band gap limit",
                measured_value=luff_length,
                max_allowed=self.constants.MAST_BAND_GAP_MAX,
                severity=Severity.WARNING
            ))

        # Check 2: Position within bands
        # Current logic: Tack is at lower_band + vertical_offset
        # head is at tack + luff_length
        lower_band_pos = self.constants.UPPER_BAND_MDP_MAX - self.constants.MAST_BAND_GAP_MAX
        upper_band_pos = self.constants.UPPER_BAND_MDP_MAX
        
        tack_height = lower_band_pos + vertical_offset
        head_height = tack_height + luff_length

        # Tack must be at or above lower band (vertical_offset >= 0 confirmed by schema)
        if tack_height < lower_band_pos - self.constants.MEASUREMENT_TOLERANCE:
             violations.append(RuleViolation(
                rule_id="RULE_6_TACK_LOW",
                description="Mainsail tack is below the lower black band",
                measured_value=tack_height,
                max_allowed=lower_band_pos,
                severity=Severity.ERROR
            ))

        # Head must be at or below upper band
        if head_height > upper_band_pos + self.constants.MEASUREMENT_TOLERANCE:
            violations.append(RuleViolation(
                rule_id="RULE_6_HEAD_HIGH",
                description="Mainsail head is above the upper black band",
                measured_value=head_height,
                max_allowed=upper_band_pos,
                severity=Severity.ERROR
            ))

        return violations

    def validate_battens(self, batten_positions: List[float],
                        batten_lengths: Optional[List[float]] = None) -> List[RuleViolation]:
        """Check batten count and positioning."""
        violations = []

        # Check batten count
        if len(batten_positions) > self.constants.MAX_BATTENS:
            violations.append(RuleViolation(
                rule_id="RULE_BATTEN_COUNT",
                description=f"Too many battens ({len(batten_positions)})",
                measured_value=float(len(batten_positions)),
                max_allowed=float(self.constants.MAX_BATTENS),
                severity=Severity.ERROR
            ))

        # Check batten lengths if provided
        if batten_lengths:
            for i, length in enumerate(batten_lengths):
                if length > self.constants.MAX_BATTEN_LENGTH:
                    violations.append(RuleViolation(
                        rule_id=f"RULE_BATTEN_{i+1}_LENGTH",
                        description=f"Batten {i+1} exceeds maximum length",
                        measured_value=length,
                        max_allowed=self.constants.MAX_BATTEN_LENGTH,
                        severity=Severity.ERROR
                    ))

        return violations

    def full_validation_mainsail(self, sail: 'SailLoft',
                                 params: 'MainsailParameters') -> ValidationReport:
        """Run all mainsail checks and return comprehensive report."""
        report = ValidationReport(sail_type="Mainsail")

        # Dimension checks
        for v in self.validate_mainsail_dimensions(params):
            report.add_violation(v)

        # Optimization checks
        for v in self.check_maximization(params):
            report.add_violation(v)

        # Girth checks
        for v in self.validate_mainsail_girths(sail):
            report.add_violation(v)

        # Mast band checks
        for v in self.validate_mast_bands(params.luff_length, params.mast_vertical_offset):
            report.add_violation(v)

        # Batten checks
        for v in self.validate_battens(params.batten_positions):
            report.add_violation(v)

        return report

    def validate_jib_girths(self, sail: 'JibLoft') -> List[RuleViolation]:
        """Check jib girths at quarter points (JGU, JGM)."""
        violations = []

        girth_specs = [
            (0.75, 'JGU', self.constants.JG_UPPER_MAX, "Jib upper girth"),
            (0.50, 'JGM', self.constants.JG_MID_MAX, "Jib middle girth"),
        ]

        for height_from_foot, code, max_val, desc in girth_specs:
            measured = sail.get_girth_at_height(height_from_foot)

            if measured > max_val:
                severity = Severity.ERROR
            elif measured > max_val - self.constants.MEASUREMENT_TOLERANCE:
                severity = Severity.WARNING
            else:
                continue

            violations.append(RuleViolation(
                rule_id=f"RULE_{code}",
                description=desc,
                measured_value=measured,
                max_allowed=max_val,
                severity=severity
            ))

        return violations

    def full_validation_jib(self, sail: 'JibLoft',
                           params: 'JibParameters') -> ValidationReport:
        """Run all jib checks and return comprehensive report."""
        report = ValidationReport(sail_type="Jib")

        # Dimension checks
        for v in self.validate_jib_dimensions(params):
            report.add_violation(v)

        # Girth checks
        for v in self.validate_jib_girths(sail):
            report.add_violation(v)

        return report


class RigValidator:
    """3D rig validation with rake-aware mast band checking."""

    def __init__(self, rig: 'Rig'):
        self.rig = rig
        self.constants = SCIRA

    def validate_mast_bands_3d(self) -> List[RuleViolation]:
        """Check head/tack positions WITH rake applied against black bands."""
        violations = []

        if self.rig.mainsail is None:
            return violations

        head_pos = self.rig.get_head_position_3d()
        tack_pos = self.rig.get_tack_position_3d()

        # Head must not exceed upper band (6112mm from MDP)
        if head_pos[2] > self.constants.UPPER_BAND_MDP_MAX:
            violations.append(RuleViolation(
                rule_id="RULE_6_UPPER_BAND_3D",
                description="Head exceeds upper black band (with rake)",
                measured_value=head_pos[2],
                max_allowed=self.constants.UPPER_BAND_MDP_MAX,
                severity=Severity.ERROR
            ))
        elif head_pos[2] > self.constants.UPPER_BAND_MDP_MAX - self.constants.MEASUREMENT_TOLERANCE:
            violations.append(RuleViolation(
                rule_id="RULE_6_UPPER_BAND_3D",
                description="Head near upper black band limit (with rake)",
                measured_value=head_pos[2],
                max_allowed=self.constants.UPPER_BAND_MDP_MAX,
                severity=Severity.WARNING
            ))

        # Tack must not drop below lower band
        lower_band = self.constants.UPPER_BAND_MDP_MAX - self.constants.MAST_BAND_GAP_MAX
        if tack_pos[2] < lower_band:
            violations.append(RuleViolation(
                rule_id="RULE_6_LOWER_BAND_3D",
                description="Tack below lower black band (with rake)",
                measured_value=tack_pos[2],
                max_allowed=lower_band,
                severity=Severity.ERROR
            ))
        elif tack_pos[2] < lower_band + self.constants.MEASUREMENT_TOLERANCE:
            violations.append(RuleViolation(
                rule_id="RULE_6_LOWER_BAND_3D",
                description="Tack near lower black band limit (with rake)",
                measured_value=tack_pos[2],
                max_allowed=lower_band,
                severity=Severity.WARNING
            ))

        return violations

    def validate_luff_length(self) -> List[RuleViolation]:
        """Validate mainsail luff length against band gap."""
        violations = []

        if self.rig.mainsail is None:
            return violations

        luff = self.rig.mainsail.params.luff_length

        if luff > self.constants.MAST_BAND_GAP_MAX:
            violations.append(RuleViolation(
                rule_id="RULE_6_BAND_GAP",
                description="Luff exceeds mast band gap",
                measured_value=luff,
                max_allowed=self.constants.MAST_BAND_GAP_MAX,
                severity=Severity.ERROR
            ))
        elif luff > self.constants.MAST_BAND_GAP_MAX - self.constants.MEASUREMENT_TOLERANCE:
            violations.append(RuleViolation(
                rule_id="RULE_6_BAND_GAP",
                description="Luff near mast band gap limit",
                measured_value=luff,
                max_allowed=self.constants.MAST_BAND_GAP_MAX,
                severity=Severity.WARNING
            ))

        return violations

    def full_validation(self) -> ComplianceGate:
        """Run all 3D rig validation and return ComplianceGate."""
        gate = ComplianceGate()

        # 3D mast band checks
        for v in self.validate_mast_bands_3d():
            gate.add_violation(v)

        # Luff length check
        for v in self.validate_luff_length():
            gate.add_violation(v)

        # Mainsail dimension and girth checks
        if self.rig.mainsail is not None:
            validator = SCIRAValidator()
            for v in validator.validate_mainsail_dimensions(self.rig.mainsail.params):
                gate.add_violation(v)
            for v in validator.validate_mainsail_girths(self.rig.mainsail):
                gate.add_violation(v)
            for v in validator.validate_battens(self.rig.mainsail.params.batten_positions):
                gate.add_violation(v)

        # Jib dimension and girth checks
        if self.rig.jib is not None:
            validator = SCIRAValidator()
            for v in validator.validate_jib_dimensions(self.rig.jib.params):
                gate.add_violation(v)
            for v in validator.validate_jib_girths(self.rig.jib):
                gate.add_violation(v)

        return gate


class MastBandConstraint:
    """Specialized handler for mast band positioning experiments."""

    def __init__(self):
        self.constants = SCIRA

    def max_vertical_drop(self, sail_luff: float) -> float:
        """Calculate maximum allowed mainsail drop for slot optimization."""
        band_gap = self.constants.UPPER_BAND_HEIGHT - self.constants.LOWER_BAND_HEIGHT
        return band_gap - sail_luff

    def slot_width_at_offset(self, main_luff: float, jib_luff: float,
                             main_offset: float, overlap: float = 0.3) -> float:
        """
        Calculate jib-mainsail slot width at given vertical offset.

        Args:
            main_luff: Mainsail luff length in mm
            jib_luff: Jib luff length in mm
            main_offset: Mainsail vertical drop in mm
            overlap: Jib overlap ratio (0-1)

        Returns:
            Estimated slot width in mm at mid-height
        """
        # Simplified slot width calculation
        # Real calculation would need actual sail positions
        base_slot = 200.0  # Base slot width in mm

        # Lowering main opens slot
        slot_effect = main_offset * 0.1

        return base_slot + slot_effect

    def is_offset_legal(self, sail_luff: float, offset: float) -> bool:
        """Check if vertical offset is within legal limits."""
        max_drop = self.max_vertical_drop(sail_luff)
        return 0 <= offset <= max_drop


def validate_complete_rig(mainsail: 'SailLoft', main_params: 'MainsailParameters',
                         jib: 'JibLoft', jib_params: 'JibParameters') -> dict:
    """
    Validate both sails and return combined report.

    Returns:
        Dictionary with 'mainsail', 'jib', and 'overall' validation results
    """
    validator = SCIRAValidator()

    main_report = validator.full_validation_mainsail(mainsail, main_params)
    jib_report = validator.full_validation_jib(jib, jib_params)

    overall_legal = main_report.is_legal() and jib_report.is_legal()

    return {
        'mainsail': main_report,
        'jib': jib_report,
        'overall_legal': overall_legal,
        'total_violations': len(main_report.violations) + len(jib_report.violations),
        'total_warnings': len(main_report.warnings) + len(jib_report.warnings)
    }
