"""
Property-Based Tests for SCIRA CognitiveOptimizer

Uses Hypothesis library to generate 100 random sail configurations and verify
that the optimizer ALWAYS returns a legal sail.

Run with: pytest tests/test_cognitive_optimizer.py -v
"""

import sys
import os
import pytest

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st

from snipe_geometry import MainsailParameters, JibParameters, SailLoft, JibLoft
from scira_rules import SCIRAConstants, SCIRAValidator
from desktop.backend.api.services.optimization_service import (
    CognitiveOptimizer,
    OptimizationService,
    SafetyMargins,
    SAFE_MAINSAIL_PRESET,
    SAFE_JIB_PRESET,
)


# ========================================
# Test Fixtures
# ========================================

@pytest.fixture
def optimizer():
    """Create a fresh CognitiveOptimizer instance."""
    return CognitiveOptimizer()


@pytest.fixture
def validator():
    """Create a SCIRA validator."""
    return SCIRAValidator()


# ========================================
# Unit Tests for SafetyMargins
# ========================================

class TestSafetyMargins:
    """Tests for SafetyMargins calculations."""

    def test_apply_margin_reduces_dimension(self):
        """Safety margin should reduce target dimension."""
        safety = SafetyMargins()
        target = 5112.0  # SCIRA max luff
        result = safety.apply_to_dimension(target, target)

        # Should be reduced by stretch + measurement margin
        expected_reduction = target * safety.FABRIC_STRETCH_FACTOR + safety.MEASUREMENT_MARGIN_MM
        assert result < target
        assert abs((target - result) - expected_reduction) < 0.001

    def test_apply_margin_clamping(self):
        """Safety margin should clamp values above limit."""
        safety = SafetyMargins()
        # If target is over limit, should be clamped
        result = safety.apply_to_dimension(6000.0, 5112.0)
        assert result <= 5112.0


# ========================================
# Unit Tests for Safe Presets
# ========================================

class TestSafePresets:
    """Verify safe presets are indeed legal."""

    def test_safe_mainsail_preset_is_legal(self, validator):
        """SAFE_MAINSAIL_PRESET must pass full SCIRA validation."""
        loft = SailLoft(SAFE_MAINSAIL_PRESET)
        loft.generate_sections(20)

        report = validator.full_validation_mainsail(loft, SAFE_MAINSAIL_PRESET)

        assert report.is_legal(), f"Safe preset is illegal: {[str(v) for v in report.violations]}"

    def test_safe_jib_preset_is_legal(self, validator):
        """SAFE_JIB_PRESET must pass full SCIRA validation."""
        loft = JibLoft(SAFE_JIB_PRESET)
        loft.generate_sections(20)

        report = validator.full_validation_jib(loft, SAFE_JIB_PRESET)

        assert report.is_legal(), f"Safe preset is illegal: {[str(v) for v in report.violations]}"


# ========================================
# Unit Tests for CognitiveOptimizer
# ========================================

class TestCognitiveOptimizer:
    """Tests for the CognitiveOptimizer Trust-but-Verify loop."""

    def test_adaptive_step_large_distance(self, optimizer):
        """Large distances should use large steps."""
        assert optimizer._adaptive_step(100.0) == 10.0
        assert optimizer._adaptive_step(51.0) == 10.0

    def test_adaptive_step_medium_distance(self, optimizer):
        """Medium distances should use 1mm steps."""
        assert optimizer._adaptive_step(30.0) == 1.0
        assert optimizer._adaptive_step(11.0) == 1.0

    def test_adaptive_step_small_distance(self, optimizer):
        """Small distances should use 0.1mm steps."""
        assert optimizer._adaptive_step(5.0) == 0.1
        assert optimizer._adaptive_step(1.1) == 0.1

    def test_adaptive_step_tiny_distance(self, optimizer):
        """Tiny distances should use 0.01mm steps."""
        assert optimizer._adaptive_step(0.5) == 0.01
        assert optimizer._adaptive_step(0.01) == 0.01

    def test_optimizer_returns_result(self, optimizer):
        """Optimizer should return an OptimizationResult."""
        params = MainsailParameters(
            luff_length=5000,
            foot_length=2400,
            leech_length=5700,
            camber_foot=0.10,
            camber_head=0.06,
            draft_position=0.38,
            max_twist=15.0,
            section_draft=[0.10, 0.08, 0.06],
            section_draft_position=[0.38, 0.37, 0.35],
            section_heights=[0.0, 0.50, 1.0],
            roach=0.05,
            batten_positions=[0.25, 0.50, 0.75],
            mast_vertical_offset=0,
        )

        result = optimizer.maximize_mainsail_area(params)

        assert result is not None
        assert result.params is not None
        assert result.gains is not None
        assert isinstance(result.used_fallback, bool)
        assert result.iterations >= 1


# ========================================
# Property-Based Tests (Hypothesis)
# ========================================

class TestPropertyBasedOptimization:
    """Property-based tests using Hypothesis to stress-test the optimizer."""

    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,  # Disable deadline for slow geometry calculations
    )
    @given(
        luff=st.floats(min_value=4500, max_value=5112, allow_nan=False),
        foot=st.floats(min_value=2000, max_value=2559, allow_nan=False),
        leech=st.floats(min_value=5000, max_value=5900, allow_nan=False),
        roach=st.floats(min_value=0.0, max_value=0.15, allow_nan=False),
        camber=st.floats(min_value=0.04, max_value=0.18, allow_nan=False),
    )
    def test_100_random_mainsails_all_legal(self, luff, foot, leech, roach, camber):
        """
        CRITICAL TEST: Optimizer MUST always return a legal sail.

        This test generates 100 random mainsail configurations across the
        entire legal parameter space and verifies that optimization always
        produces a SCIRA-compliant result.
        """
        # Create random params
        params = MainsailParameters(
            luff_length=luff,
            foot_length=foot,
            leech_length=leech,
            camber_foot=camber,
            camber_head=camber * 0.6,  # Typical ratio
            draft_position=0.38,
            max_twist=15.0,
            section_draft=[camber, camber * 0.8, camber * 0.6],
            section_draft_position=[0.38, 0.37, 0.35],
            section_heights=[0.0, 0.50, 1.0],
            roach=roach,
            batten_positions=[0.25, 0.50, 0.75],
            mast_vertical_offset=0,
        )

        # Run optimizer
        optimizer = CognitiveOptimizer()
        result = optimizer.maximize_mainsail_area(params)

        # MUST be legal
        loft = SailLoft(result.params)
        loft.generate_sections(20)

        validator = SCIRAValidator()
        report = validator.full_validation_mainsail(loft, result.params)

        # This is the critical assertion
        assert report.is_legal(), (
            f"Optimizer returned illegal sail!\n"
            f"Input: luff={luff:.1f}, foot={foot:.1f}, roach={roach:.4f}\n"
            f"Output: luff={result.params.luff_length:.1f}, "
            f"foot={result.params.foot_length:.1f}, roach={result.params.roach:.4f}\n"
            f"Fallback used: {result.used_fallback}\n"
            f"Violations: {[str(v) for v in report.violations]}"
        )

    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    @given(
        luff=st.floats(min_value=3500, max_value=4115, allow_nan=False),
        foot=st.floats(min_value=1400, max_value=1829, allow_nan=False),
        leech=st.floats(min_value=3400, max_value=3962, allow_nan=False),
    )
    def test_50_random_jibs_all_legal(self, luff, foot, leech):
        """
        Jib optimization must also always return legal sails.
        """
        params = JibParameters(
            luff_length=luff,
            leech_length=leech,
            foot_length=foot,
            camber_foot=0.12,
            camber_head=0.08,
            draft_position=0.35,
            max_twist=8.0,
            section_draft=[0.12, 0.10, 0.08],
            section_draft_position=[0.35, 0.34, 0.33],
            section_heights=[0.0, 0.50, 1.0],
            leech_hollow=0.02,
        )

        # Run optimizer
        optimizer = CognitiveOptimizer()
        result_params, gains, used_fallback = optimizer.maximize_jib_area(params)

        # MUST be legal
        loft = JibLoft(result_params)
        loft.generate_sections(20)

        validator = SCIRAValidator()
        report = validator.full_validation_jib(loft, result_params)

        assert report.is_legal(), (
            f"Jib optimizer returned illegal sail!\n"
            f"Input: luff={luff:.1f}, foot={foot:.1f}, leech={leech:.1f}\n"
            f"Fallback used: {used_fallback}\n"
            f"Violations: {[str(v) for v in report.violations]}"
        )


# ========================================
# Edge Case Tests
# ========================================

class TestEdgeCases:
    """Test optimizer behavior at parameter boundaries."""

    def test_already_maxed_sail(self, optimizer, validator):
        """Optimizing an already-maxed sail should not break it."""
        # Start with near-max legal sail
        params = MainsailParameters(
            luff_length=5110,  # 2mm under max
            foot_length=2557,  # 2mm under max
            leech_length=5898, # 2mm under max
            camber_foot=0.10,
            camber_head=0.06,
            draft_position=0.38,
            max_twist=15.0,
            section_draft=[0.10, 0.08, 0.06],
            section_draft_position=[0.38, 0.37, 0.35],
            section_heights=[0.0, 0.50, 1.0],
            roach=0.03,  # Conservative
            batten_positions=[0.25, 0.50, 0.75],
            mast_vertical_offset=0,
        )

        result = optimizer.maximize_mainsail_area(params)

        # Validate result
        loft = SailLoft(result.params)
        loft.generate_sections(20)
        report = validator.full_validation_mainsail(loft, result.params)

        assert report.is_legal()

    def test_illegal_input_sail(self, optimizer, validator):
        """Optimizer should fix an illegal input sail."""
        # Start with illegal sail (over limits)
        params = MainsailParameters(
            luff_length=5200,  # OVER max
            foot_length=2600,  # OVER max
            leech_length=6000, # OVER max
            camber_foot=0.10,
            camber_head=0.06,
            draft_position=0.38,
            max_twist=15.0,
            section_draft=[0.10, 0.08, 0.06],
            section_draft_position=[0.38, 0.37, 0.35],
            section_heights=[0.0, 0.50, 1.0],
            roach=0.20,  # Probably illegal roach
            batten_positions=[0.25, 0.50, 0.75],
            mast_vertical_offset=0,
        )

        result = optimizer.maximize_mainsail_area(params)

        # Must return legal result
        loft = SailLoft(result.params)
        loft.generate_sections(20)
        report = validator.full_validation_mainsail(loft, result.params)

        assert report.is_legal(), f"Failed to fix illegal sail: {[str(v) for v in report.violations]}"

    def test_minimum_input_sail(self, optimizer, validator):
        """Optimizer should work with minimum legal dimensions."""
        params = MainsailParameters(
            luff_length=4500,  # Minimum test range
            foot_length=2000,
            leech_length=5000,
            camber_foot=0.10,
            camber_head=0.06,
            draft_position=0.38,
            max_twist=15.0,
            section_draft=[0.10, 0.08, 0.06],
            section_draft_position=[0.38, 0.37, 0.35],
            section_heights=[0.0, 0.50, 1.0],
            roach=0.01,  # Minimal roach
            batten_positions=[0.25, 0.50, 0.75],
            mast_vertical_offset=0,
        )

        result = optimizer.maximize_mainsail_area(params)

        # Should increase dimensions
        assert result.params.luff_length > params.luff_length
        assert result.params.foot_length > params.foot_length

        # Must still be legal
        loft = SailLoft(result.params)
        loft.generate_sections(20)
        report = validator.full_validation_mainsail(loft, result.params)

        assert report.is_legal()


# ========================================
# Integration Tests with OptimizationService
# ========================================

class TestOptimizationServiceIntegration:
    """Test the high-level OptimizationService API."""

    def test_service_static_api(self):
        """OptimizationService should work with static method calls."""
        params = MainsailParameters(
            luff_length=5000,
            foot_length=2400,
            leech_length=5700,
            camber_foot=0.10,
            camber_head=0.06,
            draft_position=0.38,
            max_twist=15.0,
            section_draft=[0.10, 0.08, 0.06],
            section_draft_position=[0.38, 0.37, 0.35],
            section_heights=[0.0, 0.50, 1.0],
            roach=0.05,
            batten_positions=[0.25, 0.50, 0.75],
            mast_vertical_offset=0,
        )

        optimized, gains = OptimizationService.maximize_mainsail_area(params)

        assert optimized is not None
        assert "used_fallback" in gains
        assert "iterations" in gains
        assert "final_violation_mm" in gains

    def test_service_full_result(self):
        """maximize_mainsail_area_full should return full OptimizationResult."""
        params = MainsailParameters(
            luff_length=5000,
            foot_length=2400,
            leech_length=5700,
            camber_foot=0.10,
            camber_head=0.06,
            draft_position=0.38,
            max_twist=15.0,
            section_draft=[0.10, 0.08, 0.06],
            section_draft_position=[0.38, 0.37, 0.35],
            section_heights=[0.0, 0.50, 1.0],
            roach=0.05,
            batten_positions=[0.25, 0.50, 0.75],
            mast_vertical_offset=0,
        )

        result = OptimizationService.maximize_mainsail_area_full(params)

        assert result.params is not None
        assert result.gains is not None
        assert result.validation_report is not None

    def test_safe_presets_accessible(self):
        """Safe presets should be accessible via service."""
        main_preset = OptimizationService.get_safe_mainsail_preset()
        jib_preset = OptimizationService.get_safe_jib_preset()

        assert main_preset is not None
        assert jib_preset is not None
        assert main_preset.luff_length == 5100
        assert jib_preset.luff_length == 4100


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
