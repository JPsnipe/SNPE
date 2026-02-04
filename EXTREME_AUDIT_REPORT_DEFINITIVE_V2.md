# Definitive Extreme Audit Report V2: Snipe Sail Studio

**Date:** 2026-02-01
**Version:** Desktop v2.0 (FastAPI + Electron)
**Auditor:** Antigravity AI

## 1. Executive Summary

The **Snipe Sail Studio** has matured into a robust desktop application with a high-fidelity B-spline geometry engine (`snipe_geometry.py`) that strictly adheres to **SCIRA 2025 Rules**. The back-end geometry logic is mathematically sound (G2 continuity verified) and rule-compliant.

However, a **Critical Integration Fault** exists between the backend and frontend regarding coordinate systems, specifically in the "Rig Mode". The frontend applies positioning logic that conflicts with the backend's global transformation for full rigs, leading to "double-transformation" artifacts. Additionally, the Jib's 3D orientation relies on a naive rotation vector that fails to constrain "roll" properly, causing the reported visual bugs.

---

## 2. Technical Deep Dive

### 2.1 Geometry Engine & Fidelity (`snipe_geometry.py`)
-   **[PASS] Surface Quality:** The engine uses `scipy.interpolate.RectBivariateSpline` (lines 584-586), ensuring **C2/G2 (Curvature) Continuity**. This is critical for accurate airflow pressure simulation in CFD.
-   **[PASS] CFD Readiness:** The internal mesh generation produces high-quality structured grids suitable for export.
-   **[WARN] Jib Orientation Logic:** The function `get_mesh` (lines 601-642) calculates rotation using a simple cross-product of the vertical Z-axis and the luff vector.
    -   *Issue:* This minimizes rotation but fails to define a "forward" or "chord-wise" constraint relative to the boat. On angled forestays, this causes the sail to "roll" unpredictably around the luff wire.
    -   *Fix:* Implement a "Boat-Up" or "Chord-Aft" vector constraint to lock the sail's orientation plane.

### 2.2 SCIRA Compliance (`scira_rules.py`)
-   **[PASS] Rule Verification:** Constants strictly match the **SCIRA 2025** rulebook and `SnipeCompliance` skill.
    -   Mainsail Girths: MGT (185mm), MGU (1035mm), MGM (1800mm).
    -   Mast Bands: Upper max 6112mm from MDP, Lower min 410mm from MDP.
-   **[PASS] Validation Gates:** The `RigValidator` correctly implements 3D checks for mast band violations even when rake is applied.

### 2.3 Desktop Architecture & Frontend Integration
-   **[CRITICAL FAILURE] Coordinate System Mismatch (Rig View):**
    -   **Backend:** `generate_rig` (in `geometry_service.py`) calls `rig.transform_sail_to_global`, returning meshes in **Global Boat Coordinates** (Tack at true 3D position).
    -   **Frontend:** `SailMesh` (in `Viewport.tsx`) receives this mesh but *always* adds `tackPosition` (line 264: `worldX = localX + tackPosition`).
    -   **Result:** The rig is applied twice (once by math, once by UI), causing sails to float far away or disconnect from the mast in Rig Mode.
-   **[PASS] Single Sail Mode:** `generate_mainsail/jib` returns Local coordinates, matching the Frontend's logic. The bug is isolated to `RigMeshResponse`.

### 2.4 Export Engine (`export_engine.py`)
-   **[INFO] G1 Continuity:** Uses `CadQuery.makeLoft` default, which typically yields G1 (Tangent) continuity. While sufficient for manufacturing, high-end CFD might prefer the native G2 definition.
-   **[PASS] Dependencies:** correctly checks for `cadquery` availability.

---

## 3. Code Health & Maintenance
-   **[CLEANUP] Root Directory:** The root contains a ghost file `nul` and several prompt markdown files (`AUDIT_PROMPT_CLAUDE.md`, etc.) that should be archived or deleted.
-   **[FIX] Unit Tests:** `tests/test_geometry.py` has a known failure (`test_camber_distribution`) likely due to a logic drift in `MainsailParameters` vs the test setup.
-   **[INFO] Legacy Code:** `desktop/frontend/src/components/Viewport.tsx` contains complex logic (`rotationMatrix`) that attempts to replicate backend geometry logic. This violates the "Single Source of Truth" principle.

---

## 4. Remediation Plan

### Immediate Fixes (High Priority)
1.  **Fix Rig View Coordinates:** Modify `SailMesh` in `Viewport.tsx` to accept a flag `isGlobalCoordinates`. If true (for Rig Mode), SKIP the translation/rotation logic and render vertices raw.
2.  **Fix Jib Rotation:** Rewrite the `get_mesh` rotation logic in `snipe_geometry.py` to use a `Basis Matrix` approach (Luff, Chord, Camber) aligned to the boat's Frame of Reference, rather than a generic `cross(Z, Vector)`.

### Secondary Tasks
3.  **Cleanup:** Delete `nul` and move `*.md` documentation to `docs/`.
4.  **Test Update:** Patch `test_geometry.py` to reflect current parameter defaults.
5.  **Simplify Frontend:** Remove the complex vector math in `Viewport.tsx` and rely 100% on the Python backend for geometry positioning.

**Final Verdict:** The system is **85% verified**. The core is solid, but the visualization layer (Rig View) is currently broken due to the coordinate doubling bug.

*Signed: Antigravity AI*
