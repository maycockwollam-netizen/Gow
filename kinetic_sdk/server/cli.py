"""Command-line entry point for the Gow FastAPI + SSE web server."""

from __future__ import annotations

import argparse
from pathlib import Path

from kinetic_sdk.server import ServerConfig, run_server


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="gow-server",
        description="Run the Gow (kinetic-agent-core) FastAPI + SSE web server.",
    )
    parser.add_argument(
        "--workspace",
        "-w",
        default=".",
        help="Workspace root directory exposed to the agent (default: current directory).",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind host address (default: 127.0.0.1; use 0.0.0.0 for LAN).",
    )
    parser.add_argument(
        "--port",
        "-p",
        type=int,
        default=8000,
        help="TCP port to listen on (default: 8000).",
    )
    parser.add_argument(
        "--static-dir",
        default=None,
        help="Path to gow-web-ui directory (auto-detected from ./web_ui by default).",
    )
    parser.add_argument(
        "--state-dir",
        default=None,
        help="Directory for persisted settings & sessions (default: <workspace>/.gow).",
    )
    parser.add_argument(
        "--no-mock-fallback",
        action="store_true",
        help="Return an error instead of falling back to Demo Mode when no API key is configured.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    config = ServerConfig(
        workspace_root=Path(args.workspace),
        host=args.host,
        port=args.port,
        static_dir=Path(args.static_dir) if args.static_dir else None,
        state_dir=Path(args.state_dir) if args.state_dir else None,
        allow_mock_fallback=not args.no_mock_fallback,
    )
    print(f"Gow Web Server starting at http://{config.host}:{config.port}")
    print(f"Workspace : {config.workspace_root}")
    print(f"Web UI    : {config.static_dir or '(API-only mode)'}")
    run_server(config)
