"""
SCIRA Precision Optimization Service

Implements:
1. CognitiveOptimizer - Trust-but-Verify loop with adaptive precision
2. SafetyMargins - Compensates for fabric stretch and measurement uncertainty
3. Fail-Safe fallback to known-safe presets
"""

import math
from dataclasses import dataclass, replace, field
from typing import Tuple, Dict, List, Optional
import logging

from snipe_geometry import (
    MainsailParameters,
    JibParameters,
    SailLoft,
    JibLoft,
)
from scira_rules import SCIRAConstants, SCIRAValidator, ValidationReport

logger = logging.getLogger(__name__)


# ========================================
# Safety Margins for SCIRA Compliance
# ========================================

@dataclass
class SafetyMargins:
    """
    Safety margins to ensure sails remain legal after manufacturing.

    Real-world factors that can change sail dimensions:
    - Fabric stretch under load (0.3-0.5%)
    - Cutting tolerance (±2mm)
    - Measurement uncertainty (±2mm)
    """
    FABRIC_STRETCH_FACTOR: float = 0.005  # 0.5% stretch compensation
    MEASUREMENT_MARGIN_MM: float = 2.0     # Extra margin beyond SCIRA tolerance

    def apply_to_dimension(self, target: float, scira_max: float) -> float:
        """Apply safety margin to a target dimension."""
        # Account for potential stretch
        stretch_headroom = scira_max * self.FABRIC_STRETCH_FACTOR
        # Apply measurement margin
        safe_max = scira_max - stretch_headroom - self.MEASUREMENT_MARGIN_MM
        return min(target, safe_max)


# ========================================
# Safe Presets (Fail-Safe Fallbacks)
# ========================================

SAFE_MAINSAIL_PRESET = MainsailParameters(
    luff_length=5000,      # Well under max (5112) - safe for girths
    foot_length=2300,      # Conservative foot to keep MGL in check
    leech_length=5600,     # Shorter leech for legal girths
    camber_foot=0.10,
    camber_head=0.06,
    draft_position=0.38,
    max_twist=15.0,
    section_draft=[0.10, 0.08, 0.06],
    section_draft_position=[0.38, 0.37, 0.35],
    section_heights=[0.0, 0.50, 1.0],
    roach=0.02,            # Very conservative roach for girth compliance
    batten_positions=[0.25, 0.50, 0.75],
    mast_vertical_offset=0,
)

SAFE_JIB_PRESET = JibParameters(
    luff_length=4100,      # 15mm under max (4115)
    leech_length=3950,     # 12mm under max (3962)
    foot_length=1815,      # 14mm under max (1829)
    camber_foot=0.12,
    camber_head=0.08,
    draft_position=0.35,
    max_twist=8.0,
    section_draft=[0.12, 0.10, 0.08],
    section_draft_position=[0.35, 0.34, 0.33],
    section_heights=[0.0, 0.50, 1.0],
    leech_hollow=0.02,
)


# ========================================
# CognitiveOptimizer - Trust-but-Verify Loop
# ========================================

@dataclass
class OptimizationResult:
    """Result from CognitiveOptimizer."""
    params: MainsailParameters
    gains: Dict[str, float]
    used_fallback: bool
    iterations: int
    final_violation_mm: float
    validation_report: Optional[ValidationReport] = None


class CognitiveOptimizer:
    """
    Intelligent sail optimizer with Trust-but-Verify loop.

    Strategy:
    1. PROPOSE: Generate candidate sail at/near limits
    2. VALIDATE: Full SCIRA validation including girth checks
    3. RETRY: If violation > threshold, reduce with adaptive step
    4. FALLBACK: If max retries exceeded, use safe preset

    Adaptive stepping: 10mm → 1mm → 0.1mm → 0.01mm

    Note: The geometry model may produce girths that exceed SCIRA limits
    even with reasonable dimensions. The optimizer does its best to find
    legal configurations but may need to use fallback presets.
    """

    MAX_RETRIES: int = 5
    VIOLATION_THRESHOLD_MM: float = 1.0  # Accept up to 1mm violation (within measurement tolerance)

    def __init__(self):
        self.safety = SafetyMargins()
        self.validator = SCIRAValidator()

    def _adaptive_step(self, distance_mm: float) -> float:
        """
        Calculate adaptive step size based on distance from limit.

        Larger distances → larger steps (faster convergence)
        Smaller distances → smaller steps (precision)
        """
        if distance_mm > 50:
            return 10.0
        elif distance_mm > 10:
            return 1.0
        elif distance_mm > 1:
            return 0.1
        else:
            return 0.01

    def _validate_mainsail(self, params: MainsailParameters) -> Tuple[bool, ValidationReport, float]:
        """
        Full validation of mainsail parameters.

        Returns:
            (is_legal, report, max_violation_mm)
        """
        # Generate geometry for girth validation
        loft = SailLoft(params)
        loft.generate_sections(20)  # High resolution for accurate girth

        # Full validation
        report = self.validator.full_validation_mainsail(loft, params)

        # Find maximum violation
        max_violation = 0.0
        for v in report.violations:
            max_violation = max(max_violation, v.margin)

        return report.is_legal(), report, max_violation

    def _binary_search_roach(self, params: MainsailParameters,
                              low: float, high: float,
                              iterations: int = 15) -> Tuple[float, float]:
        """
        Binary search for maximum legal roach.

        Returns:
            (best_roach, max_violation_mm)
        """
        best_roach = low
        best_violation = 0.0

        for _ in range(iterations):
            mid = (low + high) / 2
            test_params = replace(params, roach=mid)

            # Generate geometry
            loft = SailLoft(test_params)
            loft.generate_sections(20)

            # Check girths with safety margin
            mgl = loft.get_girth_at_height(0.25)
            mgm = loft.get_girth_at_height(0.50)
            mgu = loft.get_girth_at_height(0.75)

            margin = self.safety.MEASUREMENT_MARGIN_MM
            mgl_ok = mgl <= SCIRAConstants.MGL_MAX - margin
            mgm_ok = mgm <= SCIRAConstants.MGM_MAX - margin
            mgu_ok = mgu <= SCIRAConstants.MGU_MAX - margin

            if mgl_ok and mgm_ok and mgu_ok:
                best_roach = mid
                # Calculate actual max violation for reporting
                best_violation = max(
                    mgl - (SCIRAConstants.MGL_MAX - margin),
                    mgm - (SCIRAConstants.MGM_MAX - margin),
                    mgu - (SCIRAConstants.MGU_MAX - margin)
                )
                low = mid  # Try larger roach
            else:
                high = mid  # Too large

        return best_roach, best_violation

    def maximize_mainsail_area(self,
                                current_params: MainsailParameters) -> OptimizationResult:
        """
        Find maximum legal mainsail area using Trust-but-Verify loop.

        Strategy:
        1. Start with maximum dimensions (with safety margin)
        2. Binary search for maximum roach
        3. Validate full sail
        4. Retry with reduced targets if violations
        5. Fallback to safe preset if max retries exceeded
        """
        logger.info("Starting mainsail optimization...")

        retry_count = 0
        used_fallback = False

        # Initial proposal: maximize dimensions with safety margin
        proposed = replace(current_params)
        proposed.luff_length = self.safety.apply_to_dimension(
            SCIRAConstants.MAIN_LUFF_MAX, SCIRAConstants.MAIN_LUFF_MAX
        )
        proposed.foot_length = self.safety.apply_to_dimension(
            SCIRAConstants.MAIN_FOOT_MAX, SCIRAConstants.MAIN_FOOT_MAX
        )
        proposed.leech_length = self.safety.apply_to_dimension(
            SCIRAConstants.MAIN_LEECH_MAX, SCIRAConstants.MAIN_LEECH_MAX
        )

        while retry_count < self.MAX_RETRIES:
            # Binary search for optimal roach
            best_roach, roach_violation = self._binary_search_roach(
                proposed, low=0.0, high=0.20
            )
            proposed.roach = best_roach

            # Full validation
            is_legal, report, max_violation = self._validate_mainsail(proposed)

            logger.info(f"Iteration {retry_count + 1}: legal={is_legal}, "
                       f"max_violation={max_violation:.2f}mm, roach={best_roach:.4f}")

            if is_legal and max_violation <= self.VIOLATION_THRESHOLD_MM:
                # Success! Calculate gains
                gains = self._calculate_gains(current_params, proposed)
                return OptimizationResult(
                    params=proposed,
                    gains=gains,
                    used_fallback=False,
                    iterations=retry_count + 1,
                    final_violation_mm=max_violation,
                    validation_report=report
                )

            # RETRY: Reduce targets based on violation magnitude
            step = self._adaptive_step(max_violation)

            # Reduce dimensions proportionally to violation
            if max_violation > 0:
                reduction_factor = 1.0 - (step / 1000.0)  # Small reduction
                proposed.luff_length *= reduction_factor
                proposed.foot_length *= reduction_factor
                # Roach will be re-searched

            retry_count += 1

        # FALLBACK: Max retries exceeded, use safe preset
        logger.warning("Max retries exceeded, using safe preset")
        used_fallback = True

        gains = self._calculate_gains(current_params, SAFE_MAINSAIL_PRESET)
        _, report, max_violation = self._validate_mainsail(SAFE_MAINSAIL_PRESET)

        return OptimizationResult(
            params=SAFE_MAINSAIL_PRESET,
            gains=gains,
            used_fallback=True,
            iterations=retry_count,
            final_violation_mm=max_violation,
            validation_report=report
        )

    def _estimate_sail_area(self, params: MainsailParameters) -> float:
        """
        Estimate sail area using simple triangle + roach approximation.

        Sail area ≈ (luff × foot / 2) + roach_area
        This is a rough estimate; actual area requires mesh integration.
        """
        # Base triangle area
        base_area = params.luff_length * params.foot_length / 2

        # Roach adds approximately: roach_percentage * leech * average_width
        # Simplified: roach adds ~30% of (roach * leech * foot/3)
        roach_area = params.roach * params.leech_length * (params.foot_length / 3) * 0.3

        return base_area + roach_area

    def _calculate_gains(self,
                         original: MainsailParameters,
                         optimized: MainsailParameters) -> Dict[str, float]:
        """Calculate gains from optimization."""
        # Estimate areas (full mesh calculation is expensive)
        original_area = self._estimate_sail_area(original)
        optimized_area = self._estimate_sail_area(optimized)

        return {
            "luff_gain_mm": optimized.luff_length - original.luff_length,
            "foot_gain_mm": optimized.foot_length - original.foot_length,
            "leech_gain_mm": optimized.leech_length - original.leech_length,
            "roach_gain": optimized.roach - original.roach,
            "area_original_sqmm": original_area,
            "area_optimized_sqmm": optimized_area,
            "area_gain_sqmm": optimized_area - original_area,
            "area_gain_percent": ((optimized_area / original_area) - 1) * 100 if original_area > 0 else 0,
        }

    def maximize_jib_area(self,
                          current_params: JibParameters) -> Tuple[JibParameters, Dict[str, float], bool]:
        """
        Maximize jib area with Trust-but-Verify.

        Returns:
            (optimized_params, gains, used_fallback)
        """
        # Jib optimization is simpler (no roach to optimize typically)
        proposed = replace(current_params)
        proposed.luff_length = self.safety.apply_to_dimension(
            SCIRAConstants.JIB_LUFF_MAX, SCIRAConstants.JIB_LUFF_MAX
        )
        proposed.foot_length = self.safety.apply_to_dimension(
            SCIRAConstants.JIB_FOOT_MAX, SCIRAConstants.JIB_FOOT_MAX
        )
        proposed.leech_length = self.safety.apply_to_dimension(
            SCIRAConstants.JIB_LEECH_MAX, SCIRAConstants.JIB_LEECH_MAX
        )

        # Minimize hollow for maximum area (0 = straight leech)
        proposed.leech_hollow = 0.0

        # Validate
        loft = JibLoft(proposed)
        loft.generate_sections(20)

        validator = SCIRAValidator()
        violations = validator.validate_jib_dimensions(proposed)
        violations.extend(validator.validate_jib_girths(loft))

        if any(v.severity.value == "ERROR" for v in violations):
            # Fallback to safe preset
            gains = {
                "luff_gain_mm": SAFE_JIB_PRESET.luff_length - current_params.luff_length,
                "foot_gain_mm": SAFE_JIB_PRESET.foot_length - current_params.foot_length,
            }
            return SAFE_JIB_PRESET, gains, True

        gains = {
            "luff_gain_mm": proposed.luff_length - current_params.luff_length,
            "foot_gain_mm": proposed.foot_length - current_params.foot_length,
            "leech_gain_mm": proposed.leech_length - current_params.leech_length,
        }

        return proposed, gains, False

class OptimizationService:
    """
    Mathematical engine for SCIRA optimization.

    This class provides a simple interface that delegates to CognitiveOptimizer
    for advanced Trust-but-Verify optimization.
    """

    _cognitive_optimizer: Optional[CognitiveOptimizer] = None

    @classmethod
    def _get_optimizer(cls) -> CognitiveOptimizer:
        """Lazy initialization of CognitiveOptimizer."""
        if cls._cognitive_optimizer is None:
            cls._cognitive_optimizer = CognitiveOptimizer()
        return cls._cognitive_optimizer

    @staticmethod
    def maximize_mainsail_area(current_params: MainsailParameters) -> Tuple[MainsailParameters, Dict[str, float]]:
        """
        Finds the maximum legal area for a mainsail using CognitiveOptimizer.

        Returns:
            (optimized_params, gains_dict)
        """
        optimizer = OptimizationService._get_optimizer()
        result = optimizer.maximize_mainsail_area(current_params)

        # Flatten gains for backward compatibility
        gains = result.gains.copy()
        gains["used_fallback"] = 1.0 if result.used_fallback else 0.0
        gains["iterations"] = float(result.iterations)
        gains["final_violation_mm"] = result.final_violation_mm

        return result.params, gains

    @staticmethod
    def maximize_mainsail_area_full(current_params: MainsailParameters) -> OptimizationResult:
        """
        Full optimization result with all metadata.

        Returns:
            OptimizationResult with params, gains, fallback flag, and validation report
        """
        optimizer = OptimizationService._get_optimizer()
        return optimizer.maximize_mainsail_area(current_params)

    @staticmethod
    def maximize_jib_area(current_params: JibParameters) -> Tuple[JibParameters, Dict[str, float]]:
        """
        Maximizes Jib area using CognitiveOptimizer.
        """
        optimizer = OptimizationService._get_optimizer()
        params, gains, used_fallback = optimizer.maximize_jib_area(current_params)

        gains["used_fallback"] = 1.0 if used_fallback else 0.0

        return params, gains

    @staticmethod
    def normalize_mainsail(params: MainsailParameters) -> MainsailParameters:
        """Clamps all values to legal constants with safety margins."""
        safety = SafetyMargins()
        clamped = replace(params)

        clamped.luff_length = safety.apply_to_dimension(
            clamped.luff_length, SCIRAConstants.MAIN_LUFF_MAX
        )
        clamped.foot_length = safety.apply_to_dimension(
            clamped.foot_length, SCIRAConstants.MAIN_FOOT_MAX
        )
        clamped.leech_length = safety.apply_to_dimension(
            clamped.leech_length, SCIRAConstants.MAIN_LEECH_MAX
        )

        # Girth check requires solving, simply reducing roach if needed
        if clamped.roach > 0.15:
            clamped.roach = 0.15

        return clamped

    @staticmethod
    def normalize_jib(params: JibParameters) -> JibParameters:
        """Clamps jib values to legal constants with safety margins."""
        safety = SafetyMargins()
        clamped = replace(params)

        clamped.luff_length = safety.apply_to_dimension(
            clamped.luff_length, SCIRAConstants.JIB_LUFF_MAX
        )
        clamped.foot_length = safety.apply_to_dimension(
            clamped.foot_length, SCIRAConstants.JIB_FOOT_MAX
        )
        clamped.leech_length = safety.apply_to_dimension(
            clamped.leech_length, SCIRAConstants.JIB_LEECH_MAX
        )

        return clamped

    @staticmethod
    def get_safe_mainsail_preset() -> MainsailParameters:
        """Returns a known-safe mainsail configuration."""
        return SAFE_MAINSAIL_PRESET

    @staticmethod
    def get_safe_jib_preset() -> JibParameters:
        """Returns a known-safe jib configuration."""
        return SAFE_JIB_PRESET
