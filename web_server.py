"""Thin launcher for the Gow FastAPI + SSE Web Server.

Chạy nhanh:
    pip install -e ".[server,llm]"
    python web_server.py --workspace . --port 8000
"""

from __future__ import annotations

from kinetic_sdk.server.cli import main

if __name__ == "__main__":
    main()
