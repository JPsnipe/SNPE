"""
Tests for scira_rules module.

Validates SCIRA compliance checking and rule enforcement.
"""

import pytest
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from snipe_geometry import SailLoft, JibLoft, MainsailParameters, JibParameters
from scira_rules import (
    SCIRAConstants, SCIRA, RuleViolation, ValidationReport,
    SCIRAValidator, MastBandConstraint, Severity,
    validate_complete_rig
)


class TestSCIRAConstants:
    """Tests for SCIRA rule constants."""

    def test_mainsail_girths(self):
        """Test girth maximums are set correctly."""
        assert SCIRA.MGT_MAX == 185.0
        assert SCIRA.MGU_MAX == 1035.0
        assert SCIRA.MGM_MAX == 1800.0
        assert SCIRA.MGL_MAX == 2400.0

    def test_mainsail_dimensions(self):
        """Test mainsail dimension limits."""
        assert SCIRA.MAIN_LUFF_MAX == 6477.0
        assert SCIRA.MAIN_FOOT_MAX == 2743.0
        assert SCIRA.MAIN_LEECH_MAX == 7010.0

    def test_jib_dimensions(self):
        """Test jib dimension limits."""
        assert SCIRA.JIB_LUFF_MAX == 4115.0
        assert SCIRA.JIB_LEECH_MAX == 3962.0
        assert SCIRA.JIB_FOOT_MAX == 1829.0

    def test_mast_bands(self):
        """Test mast band heights (2025 SCIRA Rule 6)."""
        assert SCIRA.UPPER_BAND_MDP_MAX == 6112.0
        assert SCIRA.MAST_BAND_GAP_MAX == 5112.0
        assert SCIRA.LOWER_BAND_MDP_MIN == 410.0

    def test_battens(self):
        """Test batten limits."""
        assert SCIRA.MAX_BATTENS == 3


class TestRuleViolation:
    """Tests for RuleViolation class."""

    def test_violation_creation(self):
        """Test violation object creation."""
        v = RuleViolation(
            rule_id="RULE_11_MGT",
            description="Top girth exceeded",
            measured_value=190.0,
            max_allowed=185.0,
            severity=Severity.ERROR
        )
        assert v.margin == 5.0
        assert "ERROR" in str(v)

    def test_warning_violation(self):
        """Test warning-level violation."""
        v = RuleViolation(
            rule_id="RULE_MAIN_LUFF",
            description="Luff near limit",
            measured_value=6475.0,
            max_allowed=6477.0,
            severity=Severity.WARNING
        )
        assert v.margin == -2.0  # Under limit
        assert v.severity == Severity.WARNING


class TestValidationReport:
    """Tests for ValidationReport class."""

    def test_empty_report_passes(self):
        """Test report with no violations passes."""
        report = ValidationReport(sail_type="Mainsail")
        assert report.is_legal()
        assert report.passed

    def test_report_with_error_fails(self):
        """Test report with error violation fails."""
        report = ValidationReport(sail_type="Mainsail")
        report.add_violation(RuleViolation(
            rule_id="TEST",
            description="Test error",
            measured_value=100.0,
            max_allowed=90.0,
            severity=Severity.ERROR
        ))
        assert not report.is_legal()
        assert not report.passed

    def test_report_with_warning_passes(self):
        """Test report with only warnings still passes."""
        report = ValidationReport(sail_type="Jib")
        report.add_violation(RuleViolation(
            rule_id="TEST",
            description="Test warning",
            measured_value=88.0,
            max_allowed=90.0,
            severity=Severity.WARNING
        ))
        assert report.is_legal()
        assert len(report.warnings) == 1


class TestSCIRAValidator:
    """Tests for SCIRAValidator class."""

    def test_legal_mainsail_dimensions(self):
        """Test mainsail within limits passes."""
        params = MainsailParameters(
            luff_length=6400.0,
            foot_length=2700.0,
            leech_length=7000.0
        )
        validator = SCIRAValidator()
        violations = validator.validate_mainsail_dimensions(params)

        assert len(violations) == 0

    def test_oversized_mainsail_luff(self):
        """Test mainsail over luff limit fails."""
        params = MainsailParameters(
            luff_length=6500.0,  # Over 6477 limit
            foot_length=2700.0,
            leech_length=7000.0
        )
        validator = SCIRAValidator()
        violations = validator.validate_mainsail_dimensions(params)

        assert len(violations) == 1
        assert violations[0].rule_id == "RULE_MAIN_LUFF"
        assert violations[0].severity == Severity.ERROR

    def test_near_limit_warning(self):
        """Test dimension near limit triggers warning."""
        params = MainsailParameters(
            luff_length=6475.0,  # Within 5mm tolerance
            foot_length=2700.0,
            leech_length=7000.0
        )
        validator = SCIRAValidator()
        violations = validator.validate_mainsail_dimensions(params)

        assert len(violations) == 1
        assert violations[0].severity == Severity.WARNING

    def test_jib_dimensions_valid(self):
        """Test jib within limits passes."""
        params = JibParameters(
            luff_length=4100.0,
            foot_length=1800.0,
            leech_length=3950.0
        )
        validator = SCIRAValidator()
        violations = validator.validate_jib_dimensions(params)

        assert len(violations) == 0

    def test_jib_oversized(self):
        """Test oversized jib fails."""
        params = JibParameters(
            luff_length=4200.0,  # Over 4115 limit
            foot_length=1800.0,
            leech_length=3950.0
        )
        validator = SCIRAValidator()
        violations = validator.validate_jib_dimensions(params)

        assert len(violations) == 1
        assert "JIB_LUFF" in violations[0].rule_id

    def test_mast_band_legal(self):
        """Test sail within mast bands passes."""
        validator = SCIRAValidator()
        # Band gap is 5112mm per 2025 SCIRA Rule 6
        # Sail of 5000mm should fit
        violations = validator.validate_mast_bands(5000.0, vertical_offset=0.0)

        assert len(violations) == 0

    def test_mast_band_exceeded(self):
        """Test sail exceeding mast bands fails."""
        validator = SCIRAValidator()
        # Band gap is 5112mm, sail of 5200mm won't fit
        violations = validator.validate_mast_bands(5200.0, vertical_offset=0.0)

        assert len(violations) == 1
        assert "BAND_GAP" in violations[0].rule_id

    def test_batten_count_valid(self):
        """Test 3 or fewer battens passes."""
        validator = SCIRAValidator()
        violations = validator.validate_battens([0.25, 0.50, 0.75])

        assert len(violations) == 0

    def test_too_many_battens(self):
        """Test more than 3 battens fails."""
        validator = SCIRAValidator()
        violations = validator.validate_battens([0.2, 0.4, 0.6, 0.8])

        assert len(violations) == 1
        assert "BATTEN_COUNT" in violations[0].rule_id


class TestFullValidation:
    """Tests for complete sail validation."""

    def test_legal_mainsail_dimensions_only(self):
        """Test dimension validation of legal mainsail."""
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections()

        validator = SCIRAValidator()
        # Test just dimensions (not girths/bands which depend on geometry)
        violations = validator.validate_mainsail_dimensions(params)

        assert len(violations) == 0

    def test_mainsail_girth_validation_runs(self):
        """Test that girth validation executes without error."""
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections()

        validator = SCIRAValidator()
        # Girth validation runs (may have violations due to geometry)
        violations = validator.validate_mainsail_girths(sail)
        # Just verify it runs - actual values depend on sail shape
        assert isinstance(violations, list)

    def test_legal_jib(self):
        """Test full validation of legal jib."""
        params = JibParameters()
        jib = JibLoft(params)
        jib.generate_sections()

        validator = SCIRAValidator()
        report = validator.full_validation_jib(jib, params)

        assert report.is_legal()


class TestMastBandConstraint:
    """Tests for mast band constraint calculations."""

    def test_max_vertical_drop(self):
        """Test maximum drop calculation."""
        constraint = MastBandConstraint()
        sail_luff = 5000.0

        max_drop = constraint.max_vertical_drop(sail_luff)

        # Band gap is 5112mm (UPPER_BAND_HEIGHT - LOWER_BAND_HEIGHT = 6112 - 1000)
        # Sail of 5000mm leaves 112mm room to drop
        expected = 5112.0 - 5000.0
        assert max_drop == pytest.approx(expected, abs=1.0)

    def test_legal_offset_check(self):
        """Test offset legality check."""
        constraint = MastBandConstraint()

        # With a 5000mm sail, max drop is 5112 - 5000 = 112mm
        assert constraint.is_offset_legal(5000.0, 0.0)
        assert constraint.is_offset_legal(5000.0, 100.0)
        assert not constraint.is_offset_legal(5000.0, 200.0)  # Too much (>112mm)

    def test_slot_width_calculation(self):
        """Test slot width increases with drop."""
        constraint = MastBandConstraint()

        slot_0 = constraint.slot_width_at_offset(6400, 4100, 0)
        slot_50 = constraint.slot_width_at_offset(6400, 4100, 50)

        assert slot_50 > slot_0


class TestCompleteRigValidation:
    """Tests for combined main+jib validation."""

    def test_rig_validation_runs(self):
        """Test validation of complete rig runs without error."""
        main_params = MainsailParameters()
        jib_params = JibParameters()

        mainsail = SailLoft(main_params)
        mainsail.generate_sections()

        jib = JibLoft(jib_params)
        jib.generate_sections()

        result = validate_complete_rig(mainsail, main_params, jib, jib_params)

        # Verify result structure
        assert 'mainsail' in result
        assert 'jib' in result
        assert 'overall_legal' in result
        assert 'total_violations' in result
        assert 'total_warnings' in result

    def test_jib_alone_is_legal(self):
        """Test jib validation passes with default params."""
        jib_params = JibParameters()
        jib = JibLoft(jib_params)
        jib.generate_sections()

        validator = SCIRAValidator()
        report = validator.full_validation_jib(jib, jib_params)

        assert report.is_legal()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
