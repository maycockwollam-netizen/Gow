"""Configuration for the Gow FastAPI + SSE web server."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _default_static_dir(workspace_root: Path) -> Path | None:
    """Locate bundled ``web_ui`` assets if present next to the repo or package."""
    candidates = [
        workspace_root / "web_ui",
        Path(__file__).resolve().parents[2] / "web_ui",
        Path(__file__).resolve().parent / "static",
    ]
    for path in candidates:
        if (path / "index.html").is_file():
            return path
    return None


@dataclass
class ServerConfig:
    """Runtime configuration for :func:`kinetic_sdk.server.create_app`.

    Attributes:
        workspace_root: Directory that tools (files, git, terminal) are
            confined to. Defaults to the current working directory.
        state_dir: Directory where persistent settings and sessions are stored.
            Defaults to ``<workspace_root>/.gow``.
        static_dir: Optional directory containing ``gow-web-ui`` static assets
            (``index.html``, ``src/``, ``styles/``). When present, mounted at
            ``/`` so UI and API share the same origin.
        host: Bind address for ``uvicorn``.
        port: TCP port for ``uvicorn``.
        cors_origins: Allowed CORS origins (defaults to localhost dev origins).
        auth_token: Optional bearer token protecting all ``/api/*`` endpoints
            except ``/api/health`` and ``/api/auth/verify``.
        allow_terminal: Whether ``POST /api/terminal`` is enabled.
        max_upload_bytes: Maximum size allowed per uploaded file/image.
        allow_mock_fallback: When ``True`` (default) and no LLM API key is
            configured, runs a realistic local demo ``AsyncAgent`` backed by
            ``MockLLMClient`` so every UI feature (SSE, tools, approvals,
            files, diffs) works out of the box.
        terminal_timeout_seconds: Hard wall-clock limit for terminal commands.
        approval_timeout_seconds: Maximum time to wait for a user Allow/Deny
            response before denying the tool call fail-closed.
    """

    workspace_root: Path = field(default_factory=lambda: Path(os.getcwd()).resolve())
    state_dir: Path | None = None
    static_dir: Path | None = None
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: tuple[str, ...] = (
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    )
    auth_token: str | None = None
    users_file: Path | None = None
    rbac_users: tuple[dict[str, str], ...] = ()
    allow_terminal: bool = True
    extra_workspaces: tuple[Path, ...] = ()
    allow_workspace_switch: bool = False
    max_upload_bytes: int = 10 * 1024 * 1024
    allow_mock_fallback: bool = True
    terminal_timeout_seconds: float = 120.0
    approval_timeout_seconds: float = 300.0
    max_pty_sessions: int = 8
    pty_idle_timeout_seconds: float = 1800.0
    max_background_jobs: int = 2
    block_private_urls: bool = False
    _explicit_state_dir: bool = field(default=False, init=False, repr=False)
    _initial_workspace_root: Path = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.workspace_root = Path(self.workspace_root).expanduser().resolve()
        if not self.workspace_root.is_dir():
            raise ValueError(
                f"workspace_root is not an existing directory: {self.workspace_root}"
            )
        self._initial_workspace_root = self.workspace_root
        resolved_extra: list[Path] = []
        for raw in self.extra_workspaces:
            cand = Path(raw).expanduser().resolve()
            if not cand.is_dir():
                raise ValueError(
                    f"extra_workspace is not an existing directory: {cand}"
                )
            if cand not in resolved_extra:
                resolved_extra.append(cand)
        self.extra_workspaces = tuple(resolved_extra)

        self._explicit_state_dir = self.state_dir is not None
        if self.state_dir is None:
            self.state_dir = self.workspace_root / ".gow"
        else:
            self.state_dir = Path(self.state_dir).expanduser().resolve()
        if self.static_dir is None:
            self.static_dir = _default_static_dir(self.workspace_root)
        else:
            self.static_dir = Path(self.static_dir).expanduser().resolve()

    def list_allowed_workspaces(self) -> list[Path]:
        """Return deduplicated list of allowed workspace directories."""
        allowed: list[Path] = [self.workspace_root]
        if self._initial_workspace_root not in allowed:
            allowed.append(self._initial_workspace_root)
        for extra in self.extra_workspaces:
            if extra not in allowed:
                allowed.append(extra)
        if self.allow_workspace_switch:
            parent = self._initial_workspace_root.parent
            if parent.is_dir():
                scanned = 0
                try:
                    for entry in sorted(parent.iterdir()):
                        if scanned >= 25:
                            break
                        if not entry.is_dir() or entry.name.startswith("."):
                            continue
                        if (
                            (entry / ".git").exists()
                            or (entry / "pyproject.toml").is_file()
                            or (entry / "package.json").is_file()
                        ):
                            resolved = entry.resolve()
                            if resolved not in allowed:
                                allowed.append(resolved)
                            scanned += 1
                except OSError:
                    pass
        return allowed
