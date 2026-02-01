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

## Key SCIRA Constraints (in mm)

Mainsail: luff ≤ 6477, foot ≤ 2743, leech ≤ 7010
Mainsail girths: MGT ≤ 185, MGU ≤ 1035, MGM ≤ 1800, MGL ≤ 2400
Jib: luff ≤ 4115, foot ≤ 1829, leech ≤ 3962
Max 3 battens, each ≤ 762mm
Measurement tolerance: ±5mm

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
