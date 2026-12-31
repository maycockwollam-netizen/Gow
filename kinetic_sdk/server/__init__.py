"""Web server package for Gow (FastAPI + SSE + gow-web-ui).

FastAPI and Uvicorn are optional dependencies (install via
``pip install -e ".[server]"``). Importing ``ServerConfig``, ``SettingsStore``,
or ``SessionManager`` stays lightweight; :func:`create_app` imports FastAPI
lazily so core SDK imports never break when the ``server`` extra is absent.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from kinetic_sdk.server.browser_tool import BrowserVerifyTool
from kinetic_sdk.server.checkpoints import (
    capture_workspace_tree,
    restore_workspace_tree,
)
from kinetic_sdk.server.code_intel import (
    build_repo_map,
    run_file_diagnostics,
)
from kinetic_sdk.server.config import ServerConfig
from kinetic_sdk.server.github_pr import (
    create_pull_request,
    generate_pr_draft,
    inspect_pr_readiness,
    list_pull_requests,
)
from kinetic_sdk.server.integrations_notifier import IntegrationNotifier
from kinetic_sdk.server.lsp_client import LSPClient, LSPManager, LSPTool
from kinetic_sdk.server.mcp_manager import MCPManager
from kinetic_sdk.server.policy import extract_plan_steps
from kinetic_sdk.server.pty_terminal import PtySession
from kinetic_sdk.server.runtime_manager import RuntimeManager
from kinetic_sdk.server.session_manager import (
    LLMFactory,
    SessionManager,
    SessionRecord,
    WebServerPermissionPolicy,
)
from kinetic_sdk.server.session_store import SqliteSessionStore
from kinetic_sdk.server.settings_store import SettingsStore

if TYPE_CHECKING:  # pragma: no cover
    from fastapi import FastAPI


def create_app(
    config: ServerConfig | None = None,
    *,
    llm_factory: LLMFactory | None = None,
    notifier: IntegrationNotifier | None = None,
) -> "FastAPI":
    """Build the FastAPI + SSE application (requires the ``server`` extra)."""
    try:
        from kinetic_sdk.server.app import create_app as _create_app
    except ImportError as exc:  # pragma: no cover - optional dependency guard
        raise ImportError(
            "FastAPI is required for kinetic_sdk.server.create_app(). "
            "Install it with: pip install -e '.[server]'"
        ) from exc
    return _create_app(config, llm_factory=llm_factory, notifier=notifier)


def run_server(config: ServerConfig | None = None, **uvicorn_kwargs: Any) -> None:
    """Start the Gow web server using Uvicorn."""
    try:
        import uvicorn
    except ImportError as exc:  # pragma: no cover - optional dependency guard
        raise ImportError(
            "Uvicorn is required to run the Gow web server. "
            "Install it with: pip install -e '.[server]'"
        ) from exc
    cfg = config or ServerConfig()
    app = create_app(cfg)
    uvicorn.run(app, host=cfg.host, port=cfg.port, **uvicorn_kwargs)


__all__ = [
    "BrowserVerifyTool",
    "IntegrationNotifier",
    "LLMFactory",
    "LSPClient",
    "LSPManager",
    "LSPTool",
    "MCPManager",
    "PtySession",
    "RuntimeManager",
    "ServerConfig",
    "SessionManager",
    "SessionRecord",
    "SettingsStore",
    "SqliteSessionStore",
    "WebServerPermissionPolicy",
    "build_repo_map",
    "capture_workspace_tree",
    "create_app",
    "create_pull_request",
    "extract_plan_steps",
    "generate_pr_draft",
    "inspect_pr_readiness",
    "list_pull_requests",
    "restore_workspace_tree",
    "run_file_diagnostics",
    "run_server",
]
