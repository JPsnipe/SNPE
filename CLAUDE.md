# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Snipe Sail Studio is a parametric sail generator for Snipe class racing sailboats. It generates CFD-ready 3D geometry while enforcing SCIRA (Snipe Class International Racing Association) compliance in real-time. The tool produces STEP/STL exports for CFD workflows (OpenFOAM, Star-CCM+).

## Commands

### Run the Application (Desktop)
```bash
# Backend (Terminal 1)
cd desktop/backend
pip install -r requirements.txt  # First time only
python run_server.py

# Frontend (Terminal 2)
cd desktop/frontend
npm install  # First time only
npm run dev
```

### Run Tests
```bash
pytest tests/ -v
pytest tests/test_geometry.py -v      # geometry tests only
pytest tests/test_compliance.py -v    # SCIRA validation tests only
pytest tests/test_export.py -v        # export engine tests only
```

### Install Dependencies
```bash
pip install -r requirements.txt
```
Note: CadQuery is required for STEP/STL export but optional for visualization.

## Architecture

### Core Modules

- **snipe_geometry.py**: B-spline based sail surface generation. Key classes:
  - `SailSection` - single horizontal cross-section with NACA-style camber curve
  - `SailLoft` - mainsail lofting engine, generates sections and interpolates into 3D mesh
  - `JibLoft` - jib-specific lofting with more aggressive triangular taper
  - `MainsailParameters` / `JibParameters` - dataclasses holding sail dimensions and shape parameters

- **scira_rules.py**: SCIRA compliance validation engine
  - `SCIRAConstants` / `SCIRA` - all measurement maximums from official rules
  - `SCIRAValidator` - validates girths, dimensions, mast bands, battens
  - `ValidationReport` - collects violations (ERROR) and warnings (within 5mm tolerance)

- **export_engine.py**: CAD export via CadQuery
  - `SailExporter` - STEP, STL, IGES export for single sail
  - `RigExporter` - assembly export with both sails positioned

### Desktop Application (desktop/)

- **desktop/backend/**: FastAPI server with WebSocket real-time communication
  - `run_server.py` - Server launcher (port 8765)
  - `api/routes/` - REST endpoints for geometry, validation, export
  - `api/services/` - Business logic connecting to core modules

- **desktop/frontend/**: Electron + React + Three.js application
  - `electron/main.js` - Electron main process
  - `src/App.tsx` - Main React application
  - `src/components/` - UI components (Viewport, ParameterPanel, CompliancePanel)

### Data Flow
```
React UI (sliders) ←WebSocket→ FastAPI Backend → Core Modules
                                    ↓
                    snipe_geometry.py → get_mesh() → Three.js 3D
                    scira_rules.py → ValidationReport → CompliancePanel
```

## Key SCIRA Constraints (in mm) - VERIFIED Feb 2026

**Mainsail** (limited by mast/boom bands, not direct measurement):
- Luff ≤ 5112 (equals band gap) - VERIFIED
- Foot ≤ 2559 (boom band position) - VERIFIED
- Leech ≤ ~5900 (derived geometrically)

**Mainsail Girths** (VERIFIED):
- MGT ≤ 185, MGU ≤ 1035, MGM ≤ 1800, MGL ≤ 2400

**Jib**:
- Luff ≤ 4115, Foot ≤ 1829, Leech ≤ 3962
- JGM (mid girth) ≤ 1025 - VERIFIED

**Mast Bands** (VERIFIED):
- Upper band: 6109mm from MDP (pre-2001) / 6499mm from heel (post-2001)
- Band gap: 5112mm max

**Battens** (VERIFIED 2013+ rules):
- Max 3 battens, pocket length ≤ 800mm
- Full-top batten permitted since 2013

Measurement tolerance: ±5mm (for warning zone, NOT to exceed limits)

## Design Guidelines

- Use cubic B-splines for horizontal sections (smooth curvature transitions)
- Twist distributions: 'linear', 'helical', or 'quadratic' from foot to head
- Camber position: 35% for upwind, 45% for reaching
- All surfaces must be manifold/watertight for CFD import (G2 curvature continuity)
- Coordinate system: X = chord direction, Y = camber depth, Z = height from foot

## Example Configurations

JSON presets in `examples/` directory define sail parameters for different conditions:
- `racing_main.json` - medium conditions (10-15kt)
- `light_air_main.json` - light air optimization
- `heavy_air_main.json` - heavy air/depowered
- `racing_jib.json` - standard racing jib

## Recurring Errors & Anti-Patterns (CRITICAL - READ THIS)

### 1. Coordinate System "Double Transformation"
- **The Solution (Implemented Feb 2026)**: Unified Coordinate Logic.
    - Backend sends `is_global_coords=True` for properly positioned geometry.
    - Frontend (`SailMesh`) handles pivoting automatically:
        - If Global: Subtract Tack to center → Rotate → Add Tack.
        - If Local: Rotate → Add Tack.
    - **Rule**: Always pass `isGlobalCoordinates` from the backend response. Do not guess.

### 2. Jib & Main Rotation Instability
- **The Issue**: Rotation around wrong axes (e.g., Main around Vertical vs. Raked Mast).
- **The Fix**:
    - **Mainsail**: Rotate around `Head - Tack` vector (Handles Rake).
    - **Jib**: Rotate around `Forestay` vector.
    - **Rule**: Never assume vertical rotation (0,1,0). Always use anchor points to derive the rotation axis.

### 3. Export vs. Visualization Mismatches
- **The Solution**: Both now use the exact same Backend math (Global coords) and the exact same Axis Logic for rotation.
- **Rule**: If you change `snipe_geometry.py` rotation logic, you MUST update `Viewport.tsx` axis calculation.

### 4. SCIRA Precision & Compliance
- **The Issue**: Treating rules as "guidelines" or allowing "close enough" (e.g., 5mm over).
- **The Fix**:
    - Limits are hard ceilings (e.g., Leech cannot be 3962.01mm).
    - Tolerances (±5mm) are for *user feedback warnings* only. The generator should aim for exact targets or strictly under maximums.
    - **Single Source of Truth**: `scira_rules.py` is the absolute authority. Do not hardcode dimensions in other files.
