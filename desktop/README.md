# Snipe Sail Studio - Desktop Edition

Professional parametric sail generator for Snipe class racing sailboats.
Electron + React + Three.js frontend with Python FastAPI backend.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Electron Shell                              │
│  ┌─────────────┐  ┌──────────────────────┐  ┌───────────────┐  │
│  │ Project     │  │     Three.js         │  │  Parameter    │  │
│  │ Tree        │  │     Viewport         │  │  Panel        │  │
│  │             │  │                      │  │               │  │
│  │ - Rig       │  │  [3D Sail Surface]   │  │  - Sliders    │  │
│  │ - Mainsail  │  │                      │  │  - Inputs     │  │
│  │ - Jib       │  │                      │  │  - Presets    │  │
│  └─────────────┘  └──────────────────────┘  └───────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              Compliance Dashboard                         │  │
│  │  [SCIRA Status] [Girth Gauges] [Violations]              │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ WebSocket (JSON)
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Python Backend (FastAPI)                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ Geometry     │  │ Validation   │  │ Export               │  │
│  │ Engine       │  │ Engine       │  │ Engine               │  │
│  │              │  │              │  │                      │  │
│  │ B-spline     │  │ SCIRA Rules  │  │ STEP/STL/IGES       │  │
│  │ SailLoft     │  │ Girths       │  │ CadQuery            │  │
│  │ JibLoft      │  │ Mast Bands   │  │                      │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## Quick Start

### 1. Start the Backend

```bash
cd desktop/backend
pip install -r requirements.txt
python run_server.py
```

The backend runs at `http://127.0.0.1:8765`.

### 2. Start the Frontend (Development)

```bash
cd desktop/frontend
npm install
npm run dev
```

The frontend runs at `http://localhost:5173`.

### 3. Run Electron (Development)

```bash
npm run electron:dev
```

## Building for Distribution

### Windows Installer (.exe)

```bash
cd desktop/frontend
npm run electron:build
```

Output: `dist-electron/Snipe Sail Studio Setup.exe`

### Portable Version

The build also creates `dist-electron/SnipeSailStudio-Portable.exe`.

## API Endpoints

### REST API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/geometry/mainsail` | POST | Generate mainsail mesh |
| `/api/geometry/jib` | POST | Generate jib mesh |
| `/api/geometry/rig` | POST | Generate complete rig |
| `/api/geometry/presets` | GET | List presets |
| `/api/validation/mainsail/{id}` | GET | Validate mainsail |
| `/api/validation/jib/{id}` | GET | Validate jib |
| `/api/validation/constants` | GET | Get SCIRA limits |
| `/api/export/threejs/{main_id}/{jib_id}` | GET | Three.js mesh data |
| `/api/export/sail/step/{id}` | POST | Export to STEP |

### WebSocket Protocol

Connect to `ws://127.0.0.1:8765/ws`

**Client → Server:**
```json
{"type": "update_mainsail", "params": {"luff_length": 6400, ...}}
{"type": "update_jib", "params": {"luff_length": 4100, ...}}
{"type": "update_rig", "params": {"mainsail": {...}, "jib": {...}, "rig": {...}}}
{"type": "get_constants"}
```

**Server → Client:**
```json
{"type": "mesh_update", "sail": "mainsail", "data": {...}}
{"type": "validation", "sail": "mainsail", "data": {...}}
{"type": "constants", "data": {...}}
{"type": "error", "message": "..."}
```

## Project Structure

```
desktop/
├── backend/
│   ├── api/
│   │   ├── main.py           # FastAPI app + WebSocket
│   │   ├── routes/
│   │   │   ├── geometry.py   # Sail generation endpoints
│   │   │   ├── validation.py # SCIRA compliance endpoints
│   │   │   └── export.py     # CAD export endpoints
│   │   ├── schemas/          # Pydantic models
│   │   └── services/         # Business logic
│   ├── requirements.txt
│   └── run_server.py
│
├── frontend/
│   ├── electron/
│   │   ├── main.js           # Electron main process
│   │   └── preload.js        # Context bridge
│   ├── src/
│   │   ├── components/
│   │   │   ├── Viewport.tsx      # Three.js 3D canvas
│   │   │   ├── ParameterPanel.tsx
│   │   │   ├── CompliancePanel.tsx
│   │   │   └── ProjectTree.tsx
│   │   ├── hooks/
│   │   │   └── useWebSocket.ts   # WebSocket connection
│   │   ├── stores/
│   │   │   └── sailStore.ts      # Zustand state
│   │   └── types/
│   │       └── index.ts
│   ├── package.json
│   └── vite.config.ts
│
└── README.md
```

## Technology Stack

**Frontend:**
- Electron 28 (Desktop shell)
- React 18 (UI framework)
- Three.js / React Three Fiber (3D rendering)
- Zustand (State management)
- TailwindCSS (Styling)
- TypeScript

**Backend:**
- FastAPI (REST + WebSocket)
- Pydantic v2 (Validation)
- NumPy / SciPy (Geometry)
- CadQuery (CAD export, optional)

## Features

- **Real-time 3D Preview**: Parametric sail updates with <100ms latency
- **SCIRA Compliance**: Live validation against class rules
- **Professional UI**: Ansys/SolidWorks-style dark engineering interface
- **CAD Export**: STEP/STL/IGES for CFD workflows
- **Preset System**: Quick configurations for different wind conditions
- **Hybrid Input**: Sliders for feel, numeric fields for precision
