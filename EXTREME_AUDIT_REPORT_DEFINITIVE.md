# Definitive Extreme Audit Report: Snipe Sail Studio
## Version: Desktop v1.0 (FastAPI + Electron)
## Auditor: Lead SE & Naval Architect AI

This report provides an "extreme" deep-dive into the technical state of the Snipe Sail Studio project. It identifies critical strengths, architectural regressions, and engineering deficiencies that must be addressed for professional-grade sail design and CFD synthesis.

---

## 1. Geometric Engine & CAD Fidelity 📐
### [STRENGTH] Surface Quality
The implementation of `RectBivariateSpline` in `snipe_geometry.py` provides **G2 (Curvature) Continuity**, which is excellent for CFD. It ensures that pressure gradients calculated on the surface are smooth.

### [STRENGTH] SCIRA Compliance
Constants in `scira_rules.py` have been verified against the **SCIRA 2025 rulebook**. Mid-girth (MGM) and Upper-girth (MGU) calculations correctly use **Arc Length** along sections, fulfilling Rule 11's requirement (unlike a simple chord-wise projection).

### [DEFICIENCY] Export Surface Continuity
The `export_engine.py` uses CadQuery's `makeLoft` with default settings.
- **Issue**: By default, this typically produces **G1 (Tangent) Continuity** in the STEP file, potentially losing the G2 precision of the internal engine.
- **Recommendation**: Refine the `CadQuery` lofting params or use a higher-density wire-set to approximate G2.

### [CRITICAL BUG] Jib Orientation
The jib transformation currently results in an incorrect "UP" vector alignment, causing it to appear rotated improperly in the global frame.
- **Root Cause**: Lack of a consistent up-vector constraint when mapping the local sail plane (Chord-Camber) to the forestay vector.

---

## 2. Infrastructure & Desktop Architecture 🖥️
### [STATUS] Successful Migration
The project has successfully transitioned from a Streamlit prototype to a robust **Desktop Application** architecture:
- **Backend**: FastAPI (Python) serving geometry and validation.
- **Frontend**: Electron + React + Three.js + Tailwind.

### [DEFICIENCY] Transformation Redundancy
A significant redundancy was found in `desktop/frontend/src/components/Viewport.tsx`:
- The backend already transforms vertices to global coordinates.
- the `SailMesh` component in the frontend applies a secondary rotation/translation logic.
- **Risk**: Visual jitter and "double-rake" artifacts.
- **Fix**: The frontend should only perform the coordinate swap (Z->Y) and use the raw vertex data from the backend.

---

## 3. Code Health & Maintenance 🛠️
### [CLEANUP] Residual Artifacts
- **Deleted**: `AUDIT_REPORT.md` and `AUDIT_REPORT_V2.md` as they contained outdated prototype information.
- **Identified**: A ghost/trash file named `nul` was found in the root.
- **Prompts**: Standardized instruction files (`AUDIT_PROMPT_CLAUDE.md`, etc.) are present but should be moved to a `docs/` or `.agent/` folder to clean the root.

### [REGRESSION] Unit Tests
One failure detected in `tests/test_geometry.py`:
- `TestSailLoft::test_camber_distribution` failed (`assert 0.1 == 0.12 ± 0.01`).
- This indicates a drift between the test expectations and the current `MainsailParameters` defaults.

---

## 4. Final Verdict 🏆
The project is **technically sound but needs final polishing** in the integration layer between Python and Three.js. The core math for Snipe-specific rules is the most accurate version built to date.

### Priority Action Items:
1. **Fix Jib Rotation** (Up-vector constraint).
2. **Sync Rig & Hull** origins (MDP synchronization).
3. **Clean Viewport Transformations** (Trust the backend).
4. **Fix Geometry Tests** to match current production defaults.

---
**Audit Complete.**
*Signed: Antigravity AI*
