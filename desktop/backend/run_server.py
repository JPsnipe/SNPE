#!/usr/bin/env python
"""
Snipe Sail Studio - Backend Server Launcher

Run this script to start the FastAPI backend server.
The Electron frontend will communicate with this server.
"""

import sys
import os

# Add parent directory to path for geometry/rules imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

import uvicorn


def main():
    """Start the Snipe Sail Studio backend server."""
    print("=" * 60)
    print("  Snipe Sail Studio - Backend Server")
    print("=" * 60)
    print()
    print("  REST API:    http://127.0.0.1:8765")
    print("  WebSocket:   ws://127.0.0.1:8765/ws")
    print("  API Docs:    http://127.0.0.1:8765/docs")
    print()
    print("  Press Ctrl+C to stop the server")
    print("=" * 60)
    print()

    # Run uvicorn server with auto-reload
    # Watch both the backend and the root directory where snipe_geometry.py lives
    root_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    uvicorn.run(
        "api.main:app",
        host="127.0.0.1",
        port=8765,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
