
import math
from dataclasses import replace
from typing import Tuple, Dict

from snipe_geometry import (
    MainsailParameters,
    JibParameters,
    SailLoft,
    JibLoft,
)
from scira_rules import SCIRAConstants

class OptimizationService:
    """
    Mathematical engine for SCIRA optimization.
    Uses iterative geometric solving to find maxima.
    """

    @staticmethod
    def maximize_mainsail_area(current_params: MainsailParameters) -> Tuple[MainsailParameters, Dict[str, float]]:
        """
        Finds the maximum legal area for a mainsail.
        Strategy:
        1. Maximize Luff, Foot, Leech to SCIRA limits.
        2. Binary search for max Roach that keeps Girths (MGL, MGM, MGU) <= Limits.
        """
        
        # 1. Hard maximize dimensions
        optimized = replace(current_params)
        optimized.luff_length = SCIRAConstants.MAIN_LUFF_MAX  # 5112
        optimized.foot_length = SCIRAConstants.MAIN_FOOT_MAX  # 2559 (boom band)
        optimized.leech_length = SCIRAConstants.MAIN_LEECH_MAX  # 5900 (derived max)

        # 2. Binary search for Roach
        # Range: 0.0 (no roach) to 0.15 (huge roach)
        low, high = 0.0, 0.20
        best_roach = 0.0
        
        # Iterations for precision < 1mm
        for _ in range(15):
            mid = (low + high) / 2
            optimized.roach = mid
            
            # Generate geometry
            loft = SailLoft(optimized)
            loft.generate_sections(20) # High res for check
            
            # Check Girths
            mgl = loft.get_girth_at_height(0.25)
            mgm = loft.get_girth_at_height(0.50)
            mgu = loft.get_girth_at_height(0.75)
            
            # Check against limits with -1mm safety margin
            margin = 1.0 # mm
            if (mgl <= SCIRAConstants.MGL_MAX - margin and 
                mgm <= SCIRAConstants.MGM_MAX - margin and 
                mgu <= SCIRAConstants.MGU_MAX - margin):
                best_roach = mid
                low = mid # Try bigger
            else:
                high = mid # Too big
        
        optimized.roach = best_roach
        
        # Final stats
        final_loft = SailLoft(optimized)
        final_loft.generate_sections(20)
        
        gains = {
            "luff_gain": optimized.luff_length - current_params.luff_length,
            "foot_gain": optimized.foot_length - current_params.foot_length,
            "area_final": final_loft.calculate_area()
        }
        
        return optimized, gains

    @staticmethod
    def maximize_jib_area(current_params: JibParameters) -> Tuple[JibParameters, Dict[str, float]]:
        """
        Maximizes Jib area.
        Strategy: Max dimensions, then optimize leech hollow/convexity.
        """
        optimized = replace(current_params)
        optimized.luff_length = SCIRAConstants.JIB_LUFF_MAX
        optimized.foot_length = SCIRAConstants.JIB_FOOT_MAX
        optimized.leech_length = SCIRAConstants.JIB_LEECH_MAX
        
        # Jib doesn't usually have positive roach in Snipe (often hollow),
        # but 2025 rules might allow some positive or less hollow.
        # We optimize for 'leech_hollow' (negative roach) -> closer to 0 is better if allowed.
        # Or if geometry supports positive roach, we maximize it.
        
        # Assuming we just minimize hollow to 0 (straight line) if possible, 
        # or max roach if class allows positive. 
        # SCIRA rules typically require jibs to not be convex.
        # Let's assume best case is straight leech (hollow = 0).
        
        optimized.leech_hollow = 0.0 
        
        # Generate geometry to check if triangulation fits
        # (Jibs are simple triangles usually)
        
        gains = {
            "luff_gain": optimized.luff_length - current_params.luff_length,
            "foot_gain": optimized.foot_length - current_params.foot_length
        }
        
        return optimized, gains

    @staticmethod
    def normalize_mainsail(params: MainsailParameters) -> MainsailParameters:
        """Clamps all values to legal constants."""
        clamped = replace(params)
        clamped.luff_length = min(clamped.luff_length, SCIRAConstants.MAIN_LUFF_MAX)
        clamped.foot_length = min(clamped.foot_length, SCIRAConstants.MAIN_FOOT_MAX)
        clamped.leech_length = min(clamped.leech_length, SCIRAConstants.MAIN_LEECH_MAX)
        
        # Girth check requires solving, simply reducing roach if needed
        # Simple heuristic: if roach is huge, reduce it
        if clamped.roach > 0.15: clamped.roach = 0.15
        
        return clamped

    @staticmethod
    def normalize_jib(params: JibParameters) -> JibParameters:
        clamped = replace(params)
        clamped.luff_length = min(clamped.luff_length, SCIRAConstants.JIB_LUFF_MAX)
        clamped.foot_length = min(clamped.foot_length, SCIRAConstants.JIB_FOOT_MAX)
        clamped.leech_length = min(clamped.leech_length, SCIRAConstants.JIB_LEECH_MAX)
        return clamped
