"""
Snipe Sail Studio - FastAPI Backend

Main application entry point with WebSocket support for real-time updates.
"""

import asyncio
import json
from typing import Dict, Set
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .routes import geometry_router, validation_router, export_router
from .schemas.geometry import (
    MainsailParametersSchema,
    JibParametersSchema,
    RigParametersSchema,
    TwistDistribution,
)
from .services.geometry_service import generate_mainsail, generate_jib, generate_rig
from .services.validation_service import validate_mainsail, validate_jib, get_scira_constants


# ============================================================================
# WebSocket Manager for Real-time Updates
# ============================================================================

class ConnectionManager:
    """Manages WebSocket connections for real-time sail updates."""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        async with self._lock:
            self.active_connections.add(websocket)

    async def disconnect(self, websocket: WebSocket):
        async with self._lock:
            self.active_connections.discard(websocket)

    async def broadcast(self, message: dict):
        """Send message to all connected clients."""
        async with self._lock:
            for connection in self.active_connections.copy():
                try:
                    await connection.send_json(message)
                except Exception:
                    self.active_connections.discard(connection)


manager = ConnectionManager()


# ============================================================================
# Application Lifecycle
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown."""
    # Startup
    print("Snipe Sail Studio Backend starting...")
    print("WebSocket endpoint: ws://localhost:8765/ws")
    yield
    # Shutdown
    print("Snipe Sail Studio Backend shutting down...")


# ============================================================================
# FastAPI Application
# ============================================================================

app = FastAPI(
    title="Snipe Sail Studio API",
    description="""
    Parametric sail generator for Snipe class racing sailboats.

    ## Features
    - B-spline based sail surface generation
    - Real-time SCIRA compliance validation
    - CFD-ready STEP/STL export
    - WebSocket support for live parameter updates

    ## WebSocket Protocol
    Connect to `/ws` for real-time updates. Send JSON messages with:
    - `type`: "update_mainsail", "update_jib", or "update_rig"
    - `params`: Parameter object matching the respective schema
    """,
    version="2.0.0",
    lifespan=lifespan,
)

# CORS for Electron frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Electron app
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(geometry_router, prefix="/api")
app.include_router(validation_router, prefix="/api")
app.include_router(export_router, prefix="/api")


# ============================================================================
# WebSocket Endpoint
# ============================================================================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time sail updates.

    Protocol:
    - Client sends: {"type": "update_mainsail", "params": {...}}
    - Server responds: {"type": "mesh_update", "sail": "mainsail", "data": {...}}
    - Server broadcasts validation: {"type": "validation", "data": {...}}
    """
    await manager.connect(websocket)
    try:
        while True:
            # Receive message
            data = await websocket.receive_json()
            msg_type = data.get("type")

            if msg_type == "update_mainsail":
                await handle_mainsail_update(websocket, data.get("params", {}))

            elif msg_type == "update_jib":
                await handle_jib_update(websocket, data.get("params", {}))

            elif msg_type == "update_rig":
                await handle_rig_update(websocket, data.get("params", {}))

            elif msg_type == "get_constants":
                constants = get_scira_constants()
                await websocket.send_json({
                    "type": "constants",
                    "data": constants.model_dump(),
                })

            elif msg_type == "ping":
                await websocket.send_json({"type": "pong"})

            else:
                await websocket.send_json({
                    "type": "error",
                    "message": f"Unknown message type: {msg_type}",
                })

    except WebSocketDisconnect:
        await manager.disconnect(websocket)
    except Exception as e:
        await websocket.send_json({
            "type": "error",
            "message": str(e),
        })
        await manager.disconnect(websocket)


async def handle_mainsail_update(websocket: WebSocket, params: dict):
    """Handle mainsail parameter update."""
    try:
        # Debug: log received section params
        print(f"[Mainsail] Received section_draft: {params.get('section_draft')}")
        print(f"[Mainsail] Received section_draft_position: {params.get('section_draft_position')}")
        print(f"[Mainsail] Received section_heights: {params.get('section_heights')}")

        # Parse and validate parameters
        main_params = MainsailParametersSchema(**params)
        twist = TwistDistribution(params.get("twist_distribution", "linear"))

        # Debug: log parsed values
        print(f"[Mainsail] Parsed section_draft: {main_params.section_draft}")
        print(f"[Mainsail] Parsed section_heights: {main_params.section_heights}")

        # Generate mesh with sheet angle for export consistency
        sheet_angle = params.get("sheet_angle", 0.0)
        print(f"[Mainsail] sheet_angle received: {sheet_angle}")
        result = generate_mainsail(
            params=main_params,
            num_sections=params.get("num_sections", 20),
            twist_distribution=twist,
            sheet_angle=sheet_angle,
        )

        # Send mesh update
        await websocket.send_json({
            "type": "mesh_update",
            "sail": "mainsail",
            "data": result.model_dump(),
        })

        # Validate and send compliance
        validation = validate_mainsail(result.sail_id)
        if validation:
            await websocket.send_json({
                "type": "validation",
                "sail": "mainsail",
                "data": validation.model_dump(),
            })

    except Exception as e:
        await websocket.send_json({
            "type": "error",
            "message": f"Mainsail update failed: {str(e)}",
        })


async def handle_jib_update(websocket: WebSocket, params: dict):
    """Handle jib parameter update."""
    try:
        # Debug: log received section params
        print(f"[Jib] Received section_draft: {params.get('section_draft')}")
        print(f"[Jib] Received section_draft_position: {params.get('section_draft_position')}")
        print(f"[Jib] Received section_heights: {params.get('section_heights')}")

        # Parse and validate parameters
        jib_params = JibParametersSchema(**params)
        twist = TwistDistribution(params.get("twist_distribution", "linear"))

        # Debug: log parsed values
        print(f"[Jib] Parsed section_draft: {jib_params.section_draft}")
        print(f"[Jib] Parsed section_heights: {jib_params.section_heights}")

        # Generate mesh with sheet angle for export consistency
        sheet_angle = params.get("sheet_angle", 0.0)
        print(f"[Jib] sheet_angle received: {sheet_angle}")
        result = generate_jib(
            params=jib_params,
            num_sections=params.get("num_sections", 15),
            twist_distribution=twist,
            sheet_angle=sheet_angle,
        )

        # Send mesh update
        await websocket.send_json({
            "type": "mesh_update",
            "sail": "jib",
            "data": result.model_dump(),
        })

        # Validate and send compliance
        validation = validate_jib(result.sail_id)
        if validation:
            await websocket.send_json({
                "type": "validation",
                "sail": "jib",
                "data": validation.model_dump(),
            })

    except Exception as e:
        await websocket.send_json({
            "type": "error",
            "message": f"Jib update failed: {str(e)}",
        })


async def handle_rig_update(websocket: WebSocket, params: dict):
    """Handle full rig update."""
    try:
        # Parse parameters
        main_params = MainsailParametersSchema(**params.get("mainsail", {}))
        jib_params = JibParametersSchema(**params.get("jib", {}))
        rig_params = RigParametersSchema(**params.get("rig", {}))
        twist = TwistDistribution(params.get("twist_distribution", "linear"))

        # Generate rig
        result = generate_rig(
            main_params=main_params,
            jib_params=jib_params,
            rig_params=rig_params,
            main_sections=params.get("main_sections", 20),
            jib_sections=params.get("jib_sections", 15),
            twist_distribution=twist,
        )

        # Send complete rig update
        await websocket.send_json({
            "type": "rig_update",
            "data": result.model_dump(),
        })

        # Send combined validation
        main_validation = validate_mainsail(result.mainsail.sail_id)
        jib_validation = validate_jib(result.jib.sail_id)

        await websocket.send_json({
            "type": "validation_combined",
            "data": {
                "mainsail": main_validation.model_dump() if main_validation else None,
                "jib": jib_validation.model_dump() if jib_validation else None,
                "overall_legal": (
                    (main_validation.passed if main_validation else True) and
                    (jib_validation.passed if jib_validation else True)
                ),
            },
        })

    except Exception as e:
        await websocket.send_json({
            "type": "error",
            "message": f"Rig update failed: {str(e)}",
        })


# ============================================================================
# Health Check
# ============================================================================

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "Snipe Sail Studio API",
        "version": "2.0.0",
        "websocket": "/ws",
    }


@app.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "name": "Snipe Sail Studio API",
        "version": "2.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
        "websocket": "/ws",
        "endpoints": {
            "geometry": "/api/geometry",
            "validation": "/api/validation",
            "export": "/api/export",
        },
    }


# ============================================================================
# Run with Uvicorn
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8765,
        reload=True,
        log_level="info",
    )
