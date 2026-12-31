"""Command-line entry point for the Gow FastAPI + SSE web server."""

from __future__ import annotations

import argparse
import os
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
        "--auth-token",
        default=os.environ.get("GOW_AUTH_TOKEN") or None,
        help="Optional Bearer token protecting /api/* routes (or set GOW_AUTH_TOKEN).",
    )
    parser.add_argument(
        "--users-file",
        default=os.environ.get("GOW_USERS_FILE") or None,
        help="Optional JSON file mapping bearer tokens to user/role (admin|developer|viewer).",
    )
    parser.add_argument(
        "--disable-terminal",
        action="store_true",
        help="Disable POST /api/terminal endpoint.",
    )
    parser.add_argument(
        "--cors-origin",
        action="append",
        dest="cors_origins",
        default=None,
        help="Allowed CORS origin (repeatable). Overrides default localhost origins.",
    )
    parser.add_argument(
        "--extra-workspace",
        action="append",
        dest="extra_workspaces",
        default=[],
        help="Additional allowed workspace directory for switching (repeatable).",
    )
    parser.add_argument(
        "--allow-workspace-switch",
        action="store_true",
        help="Allow switching among sibling project directories beside workspace root.",
    )
    parser.add_argument(
        "--no-mock-fallback",
        action="store_true",
        help="Return an error instead of falling back to Demo Mode when no API key is configured.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    kwargs: dict[str, object] = {}
    if args.cors_origins:
        kwargs["cors_origins"] = tuple(args.cors_origins)
    config = ServerConfig(
        workspace_root=Path(args.workspace),
        host=args.host,
        port=args.port,
        static_dir=Path(args.static_dir) if args.static_dir else None,
        state_dir=Path(args.state_dir) if args.state_dir else None,
        auth_token=args.auth_token,
        users_file=Path(args.users_file) if args.users_file else None,
        allow_terminal=not args.disable_terminal,
        extra_workspaces=tuple(Path(p) for p in args.extra_workspaces),
        allow_workspace_switch=bool(args.allow_workspace_switch),
        allow_mock_fallback=not args.no_mock_fallback,
        **kwargs,  # type: ignore[arg-type]
    )
    print(f"Gow Web Server starting at http://{config.host}:{config.port}")
    print(f"Workspace : {config.workspace_root}")
    print(f"Web UI    : {config.static_dir or '(API-only mode)'}")
    auth_mode = (
        "RBAC + token"
        if (config.users_file or os.environ.get("GOW_USERS_JSON"))
        else ("enabled" if config.auth_token else "disabled (local)")
    )
    print(f"Auth      : {auth_mode}")
    print(f"Terminal  : {'enabled' if config.allow_terminal else 'disabled'}")
    if config.host not in ("127.0.0.1", "localhost", "::1") and not (
        config.auth_token or config.users_file or os.environ.get("GOW_USERS_JSON")
    ):
        import sys

        print(
            "WARNING: Gow is binding to a non-loopback address without --auth-token / GOW_AUTH_TOKEN. "
            "Set GOW_AUTH_TOKEN before exposing this server on LAN or the internet!",
            file=sys.stderr,
        )
    run_server(config)
