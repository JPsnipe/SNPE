#!/usr/bin/env python3
"""
SCIRA Geometry Audit Script
Verifies that all sail and rig geometry complies with SCIRA rules.

Run this script to validate the implementation before deployment.
"""

import sys
import numpy as np

# Import project modules
from snipe_geometry import (
    MainsailParameters,
    JibParameters,
    RigParameters,
    SailLoft,
    JibLoft,
    Rig,
)
from scira_rules import SCIRAConstants, SCIRA


def audit_print(status: str, message: str):
    """Print audit result with status indicator."""
    icons = {
        'PASS': '\033[92m[PASS]\033[0m',
        'FAIL': '\033[91m[FAIL]\033[0m',
        'WARN': '\033[93m[WARN]\033[0m',
        'INFO': '\033[94m[INFO]\033[0m',
    }
    print(f"{icons.get(status, '[????]')} {message}")


def audit_rig_parameters():
    """Audit 1: Verify RigParameters defaults match SCIRA."""
    print("\n" + "="*60)
    print("AUDIT 1: RigParameters Default Values")
    print("="*60)

    rig_p = RigParameters()

    # Check MDP position (should be at deck level, not mast step)
    if rig_p.mast_deck_pivot == (0.0, 0.0, 0.0):
        audit_print('PASS', f"MDP at deck level: {rig_p.mast_deck_pivot}")
    else:
        audit_print('FAIL', f"MDP should be (0,0,0), got: {rig_p.mast_deck_pivot}")

    # Check forestay deck point
    expected_forestay = (-1850.0, 0.0, 450.0)
    if rig_p.forestay_deck_point == expected_forestay:
        audit_print('PASS', f"Forestay deck point: {rig_p.forestay_deck_point}")
    else:
        audit_print('FAIL', f"Forestay should be {expected_forestay}, got: {rig_p.forestay_deck_point}")

    # Check black bands
    if rig_p.upper_band_height == 6112.0:
        audit_print('PASS', f"Upper band at 6112mm: {rig_p.upper_band_height}")
    else:
        audit_print('WARN', f"Upper band should be 6112mm, got: {rig_p.upper_band_height}")

    if rig_p.lower_band_height >= 410.0:
        audit_print('PASS', f"Lower band >= 410mm: {rig_p.lower_band_height}")
    else:
        audit_print('FAIL', f"Lower band must be >= 410mm, got: {rig_p.lower_band_height}")

    # Check band gap
    band_gap = rig_p.upper_band_height - rig_p.lower_band_height
    if band_gap <= SCIRA.MAST_BAND_GAP_MAX:
        audit_print('PASS', f"Band gap {band_gap}mm <= {SCIRA.MAST_BAND_GAP_MAX}mm")
    else:
        audit_print('FAIL', f"Band gap {band_gap}mm exceeds max {SCIRA.MAST_BAND_GAP_MAX}mm")


def audit_forestay_geometry():
    """Audit 2: Verify forestay line calculation."""
    print("\n" + "="*60)
    print("AUDIT 2: Forestay Geometry")
    print("="*60)

    rig_p = RigParameters()
    rig = Rig(rig_p)

    forestay = rig.get_forestay_line()
    deck_pt = forestay[0]
    hound_pt = forestay[1]

    audit_print('INFO', f"Forestay deck point: {deck_pt}")
    audit_print('INFO', f"Forestay hound point: {hound_pt}")

    # Check forestay vector
    forestay_vec = hound_pt - deck_pt
    forestay_length = np.linalg.norm(forestay_vec)
    forestay_unit = rig.get_forestay_unit_vector()

    audit_print('INFO', f"Forestay length: {forestay_length:.1f}mm")
    audit_print('INFO', f"Forestay unit vector: [{forestay_unit[0]:.4f}, {forestay_unit[1]:.4f}, {forestay_unit[2]:.4f}]")

    # Verify unit vector is normalized
    unit_length = np.linalg.norm(forestay_unit)
    if abs(unit_length - 1.0) < 0.0001:
        audit_print('PASS', f"Forestay unit vector normalized: |u| = {unit_length:.6f}")
    else:
        audit_print('FAIL', f"Forestay unit vector not normalized: |u| = {unit_length:.6f}")


def audit_jib_forestay_collinearity():
    """Audit 3: Verify jib luff lies exactly on forestay."""
    print("\n" + "="*60)
    print("AUDIT 3: Jib-Forestay Collinearity (Relingado)")
    print("="*60)

    rig_p = RigParameters()
    jib_p = JibParameters()
    jib = JibLoft(jib_p)
    jib.generate_sections()

    rig = Rig(rig_p, jib=jib)

    # Get jib mesh
    X, Y, Z = rig.transform_sail_to_global(jib, is_jib=True, sheet_angle=0)

    # Get forestay line
    forestay = rig.get_forestay_line()
    tack_pos = forestay[0]
    forestay_unit = rig.get_forestay_unit_vector()

    # Check each luff point (column 0)
    num_sections = X.shape[0]
    max_deviation = 0.0

    for i in range(num_sections):
        luff_point = np.array([X[i, 0], Y[i, 0], Z[i, 0]])

        # Project luff point onto forestay line
        vec_to_point = luff_point - tack_pos
        projection_length = np.dot(vec_to_point, forestay_unit)
        projected_point = tack_pos + projection_length * forestay_unit

        # Calculate deviation (distance from forestay line)
        deviation = np.linalg.norm(luff_point - projected_point)
        max_deviation = max(max_deviation, deviation)

    if max_deviation < 0.001:  # Less than 0.001mm
        audit_print('PASS', f"Jib luff collinear with forestay (max deviation: {max_deviation:.6f}mm)")
    else:
        audit_print('FAIL', f"Jib luff deviates from forestay by {max_deviation:.3f}mm")

    # Check tack position
    jib_tack = np.array([X[0, 0], Y[0, 0], Z[0, 0]])
    tack_deviation = np.linalg.norm(jib_tack - tack_pos)

    if tack_deviation < 0.001:
        audit_print('PASS', f"Jib tack at forestay deck point (deviation: {tack_deviation:.6f}mm)")
    else:
        audit_print('FAIL', f"Jib tack deviation: {tack_deviation:.3f}mm")


def audit_jib_dimensions():
    """Audit 4: Verify jib dimensions against SCIRA limits."""
    print("\n" + "="*60)
    print("AUDIT 4: Jib Dimensions (SCIRA Rule 12)")
    print("="*60)

    jib_p = JibParameters()
    jib = JibLoft(jib_p)
    jib.generate_sections()

    # Luff length
    if jib_p.luff_length <= SCIRA.JIB_LUFF_MAX:
        margin = SCIRA.JIB_LUFF_MAX - jib_p.luff_length
        audit_print('PASS', f"Jib luff: {jib_p.luff_length}mm <= {SCIRA.JIB_LUFF_MAX}mm (margin: {margin}mm)")
    else:
        audit_print('FAIL', f"Jib luff: {jib_p.luff_length}mm exceeds {SCIRA.JIB_LUFF_MAX}mm")

    # Foot length
    if jib_p.foot_length <= SCIRA.JIB_FOOT_MAX:
        margin = SCIRA.JIB_FOOT_MAX - jib_p.foot_length
        audit_print('PASS', f"Jib foot: {jib_p.foot_length}mm <= {SCIRA.JIB_FOOT_MAX}mm (margin: {margin}mm)")
    else:
        audit_print('FAIL', f"Jib foot: {jib_p.foot_length}mm exceeds {SCIRA.JIB_FOOT_MAX}mm")

    # Leech length
    if jib_p.leech_length <= SCIRA.JIB_LEECH_MAX:
        margin = SCIRA.JIB_LEECH_MAX - jib_p.leech_length
        audit_print('PASS', f"Jib leech: {jib_p.leech_length}mm <= {SCIRA.JIB_LEECH_MAX}mm (margin: {margin}mm)")
    else:
        audit_print('FAIL', f"Jib leech: {jib_p.leech_length}mm exceeds {SCIRA.JIB_LEECH_MAX}mm")


def audit_mainsail_dimensions():
    """Audit 5: Verify mainsail dimensions against SCIRA limits."""
    print("\n" + "="*60)
    print("AUDIT 5: Mainsail Dimensions (SCIRA Rule 11)")
    print("="*60)

    main_p = MainsailParameters()
    main = SailLoft(main_p)
    main.generate_sections()

    # Luff length
    if main_p.luff_length <= SCIRA.MAIN_LUFF_MAX:
        margin = SCIRA.MAIN_LUFF_MAX - main_p.luff_length
        audit_print('PASS', f"Main luff: {main_p.luff_length}mm <= {SCIRA.MAIN_LUFF_MAX}mm (margin: {margin}mm)")
    else:
        audit_print('FAIL', f"Main luff: {main_p.luff_length}mm exceeds {SCIRA.MAIN_LUFF_MAX}mm")

    # Foot length
    if main_p.foot_length <= SCIRA.MAIN_FOOT_MAX:
        margin = SCIRA.MAIN_FOOT_MAX - main_p.foot_length
        audit_print('PASS', f"Main foot: {main_p.foot_length}mm <= {SCIRA.MAIN_FOOT_MAX}mm (margin: {margin}mm)")
    else:
        audit_print('FAIL', f"Main foot: {main_p.foot_length}mm exceeds {SCIRA.MAIN_FOOT_MAX}mm")

    # Leech length
    if main_p.leech_length <= SCIRA.MAIN_LEECH_MAX:
        margin = SCIRA.MAIN_LEECH_MAX - main_p.leech_length
        audit_print('PASS', f"Main leech: {main_p.leech_length}mm <= {SCIRA.MAIN_LEECH_MAX}mm (margin: {margin}mm)")
    else:
        audit_print('FAIL', f"Main leech: {main_p.leech_length}mm exceeds {SCIRA.MAIN_LEECH_MAX}mm")

    # Check luff fits within band gap
    rig_p = RigParameters()
    band_gap = rig_p.upper_band_height - rig_p.lower_band_height
    if main_p.luff_length <= band_gap:
        audit_print('PASS', f"Main luff {main_p.luff_length}mm fits in band gap {band_gap}mm")
    else:
        audit_print('FAIL', f"Main luff {main_p.luff_length}mm exceeds band gap {band_gap}mm")


def audit_mainsail_mast_collinearity():
    """Audit 6: Verify mainsail luff follows mast."""
    print("\n" + "="*60)
    print("AUDIT 6: Mainsail-Mast Collinearity")
    print("="*60)

    rig_p = RigParameters()
    main_p = MainsailParameters()
    main = SailLoft(main_p)
    main.generate_sections()

    rig = Rig(rig_p, mainsail=main)

    # Get mainsail mesh
    X, Y, Z = rig.transform_sail_to_global(main, is_jib=False, sheet_angle=0)

    # Check luff points are at X=0, Y=0 (on mast centerline)
    num_sections = X.shape[0]
    max_x_deviation = 0.0
    max_y_deviation = 0.0

    for i in range(num_sections):
        x_dev = abs(X[i, 0])  # Should be ~0 (on mast)
        y_dev = abs(Y[i, 0])  # Should be ~0 (on centerline)
        max_x_deviation = max(max_x_deviation, x_dev)
        max_y_deviation = max(max_y_deviation, y_dev)

    if max_x_deviation < 1.0 and max_y_deviation < 1.0:
        audit_print('PASS', f"Mainsail luff on mast (X dev: {max_x_deviation:.3f}mm, Y dev: {max_y_deviation:.3f}mm)")
    else:
        audit_print('WARN', f"Mainsail luff deviation (X: {max_x_deviation:.3f}mm, Y: {max_y_deviation:.3f}mm)")

    # Check tack and head positions
    tack_pos = rig.get_tack_position_3d()
    head_pos = rig.get_head_position_3d()

    audit_print('INFO', f"Mainsail tack: Z = {tack_pos[2]:.1f}mm")
    audit_print('INFO', f"Mainsail head: Z = {head_pos[2]:.1f}mm")

    # Verify within black bands
    if tack_pos[2] >= rig_p.lower_band_height - SCIRA.MEASUREMENT_TOLERANCE:
        audit_print('PASS', f"Tack at/above lower band ({rig_p.lower_band_height}mm)")
    else:
        audit_print('FAIL', f"Tack below lower band: {tack_pos[2]}mm < {rig_p.lower_band_height}mm")

    if head_pos[2] <= rig_p.upper_band_height + SCIRA.MEASUREMENT_TOLERANCE:
        audit_print('PASS', f"Head at/below upper band ({rig_p.upper_band_height}mm)")
    else:
        audit_print('FAIL', f"Head above upper band: {head_pos[2]}mm > {rig_p.upper_band_height}mm")


def audit_marker_positions():
    """Audit 7: Verify marker positions are consistent."""
    print("\n" + "="*60)
    print("AUDIT 7: Marker Positions (Backend Data)")
    print("="*60)

    rig_p = RigParameters()
    main_p = MainsailParameters()
    jib_p = JibParameters()

    main = SailLoft(main_p)
    main.generate_sections()
    jib = JibLoft(jib_p)
    jib.generate_sections()

    rig = Rig(rig_p, mainsail=main, jib=jib)
    markers = rig.get_marker_positions()

    print("\nMarker positions (boat coords: X=fore/aft, Y=transverse, Z=height):")
    for name, pos in markers.items():
        if isinstance(pos, list) and len(pos) == 3:
            print(f"  {name:20s}: X={pos[0]:8.1f}, Y={pos[1]:8.1f}, Z={pos[2]:8.1f}")

    # Verify forestay_unit is normalized
    if 'forestay_unit' in markers:
        fu = np.array(markers['forestay_unit'])
        fu_len = np.linalg.norm(fu)
        if abs(fu_len - 1.0) < 0.0001:
            audit_print('PASS', f"forestay_unit is normalized: |u| = {fu_len:.6f}")
        else:
            audit_print('FAIL', f"forestay_unit not normalized: |u| = {fu_len:.6f}")


def run_all_audits():
    """Run all SCIRA geometry audits."""
    print("\n" + "#"*60)
    print("# SCIRA GEOMETRY AUDIT - Snipe Sail Studio")
    print("# Verifying rigid alignment and SCIRA compliance")
    print("#"*60)

    audit_rig_parameters()
    audit_forestay_geometry()
    audit_jib_forestay_collinearity()
    audit_jib_dimensions()
    audit_mainsail_dimensions()
    audit_mainsail_mast_collinearity()
    audit_marker_positions()

    print("\n" + "="*60)
    print("AUDIT COMPLETE")
    print("="*60)
    print("\nReview any [FAIL] or [WARN] items above.")
    print("All [PASS] items indicate SCIRA compliance.")


if __name__ == '__main__':
    run_all_audits()
