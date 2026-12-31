"""FastAPI + SSE application factory for Gow (kinetic-agent-core)."""

from __future__ import annotations

import asyncio
import json
import time
from collections import defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from kinetic_sdk import __version__
from kinetic_sdk.server.auth import (
    AuthIdentity,
    RBACAuthenticator,
    UserTokenRecord,
    load_rbac_users,
)
from kinetic_sdk.server.code_intel import build_repo_map
from kinetic_sdk.server.config import ServerConfig
from kinetic_sdk.server.github_pr import (
    create_pull_request,
    generate_pr_draft,
    list_pull_requests,
)
from kinetic_sdk.server.integrations_notifier import IntegrationNotifier
from kinetic_sdk.server.mcp_manager import MCPManager
from kinetic_sdk.server.pty_terminal import PtySession
from kinetic_sdk.server.session_manager import (
    LLMFactory,
    SessionManager,
    _litellm_available,
)
from kinetic_sdk.server.settings_store import SettingsStore
from kinetic_sdk.server.workspace_ops import (
    PathTraversalError,
    checkout_git_branch,
    commit_workspace_changes,
    get_git_diffs,
    get_workspace_info,
    list_git_branches,
    list_workspace_files,
    push_workspace_changes,
    read_workspace_file,
    revert_workspace_file,
    run_terminal_command,
    stage_workspace_files,
    write_workspace_file,
)


class CreateSessionRequest(BaseModel):
    title: str = "Phiên mới"


class UpdateSessionRequest(BaseModel):
    title: str | None = None
    plan: list[dict[str, str]] | None = None


class PromptEventRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    mode: str = "build"
    model: str | None = None
    policy: str | None = None
    files: list[str] = Field(default_factory=list)
    uploads: list[str] = Field(default_factory=list)
    approvedPlan: dict[str, Any] | None = None


class ApprovalRequest(BaseModel):
    decision: str = Field(..., pattern="^(approved|denied)$")


class TerminalRequest(BaseModel):
    command: str = Field(..., min_length=1)
    cwd: str | None = None
    timeout_seconds: float | None = None


class AuthVerifyRequest(BaseModel):
    token: str = ""


class UploadRequest(BaseModel):
    filename: str = Field(..., min_length=1)
    contentBase64: str = Field(..., min_length=1)
    mediaType: str = ""


class WriteFileRequest(BaseModel):
    path: str = Field(..., min_length=1)
    content: str = ""


class GitRevertRequest(BaseModel):
    path: str = Field(..., min_length=1)


class GitCommitRequest(BaseModel):
    message: str = Field(..., min_length=1)
    files: list[str] | None = None


class GitStageRequest(BaseModel):
    paths: list[str] = Field(..., min_length=1)
    unstage: bool = False


class GitCheckoutRequest(BaseModel):
    branch: str = Field(..., min_length=1)
    create: bool = False


class GitPushRequest(BaseModel):
    remote: str = "origin"
    branch: str | None = None


class GitPrDraftRequest(BaseModel):
    base: str | None = None


class GitPrCreateRequest(BaseModel):
    title: str = Field(..., min_length=1)
    body: str = ""
    base: str | None = None
    draft: bool = False
    push: bool = True
    runTests: bool = False


class LspQueryRequest(BaseModel):
    action: str = Field(..., min_length=1)
    path: str = ""
    line: int | None = None
    character: int | None = None
    symbol: str = ""


class WorktreeMergeRequest(BaseModel):
    deleteAfter: bool = False


class SkillZipUploadRequest(BaseModel):
    filename: str = Field(..., min_length=1)
    contentBase64: str = Field(..., min_length=1)


class IntegrationTestRequest(BaseModel):
    id: str = Field(..., min_length=1)
    token: str = ""


class WorkspaceSwitchRequest(BaseModel):
    path: str = Field(..., min_length=1)


class RewindRequest(BaseModel):
    checkpointId: str = Field(..., min_length=1)
    restoreFiles: bool = True
    mode: str = Field("rewind", pattern="^(rewind|fork)$")


class HooksUpdateRequest(BaseModel):
    hooks: list[dict[str, Any]] = Field(default_factory=list)


class BackgroundJobRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    title: str = ""
    mode: str = "build"
    useWorktree: bool = True
    autoPr: bool = False


class CiReviewPrRequest(BaseModel):
    base: str = "HEAD~1"
    prNumber: int | None = None
    diffText: str | None = None
    postComment: bool = False
    useLlm: bool = True


class CiFixRequest(BaseModel):
    logText: str = Field(..., min_length=1)
    runAgent: bool = True


def _extract_request_token(request: Request) -> str:
    auth_header = request.headers.get("authorization") or ""
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    x_token = request.headers.get("x-gow-token")
    if x_token:
        return x_token.strip()
    return (request.cookies.get("gow_token") or "").strip()


def _is_ws_origin_allowed(ws: WebSocket, cors_origins: tuple[str, ...]) -> bool:
    """Validate WebSocket Origin header to prevent Cross-Site WebSocket Hijacking."""
    origin = (ws.headers.get("origin") or "").strip()
    if not origin:
        # Non-browser clients (CLI, tests) omit Origin
        return True
    if "*" in cors_origins:
        return True
    norm_origin = origin.rstrip("/")
    allowed_set = {o.rstrip("/") for o in cors_origins}
    if norm_origin in allowed_set:
        return True
    host_hdr = (ws.headers.get("host") or "").strip().lower()
    parsed = urlparse(norm_origin)
    if host_hdr and parsed.netloc.lower() == host_hdr:
        return True
    return False


_AUTH_FAIL_WINDOW_SECONDS = 60.0
_AUTH_MAX_FAILS_PER_WINDOW = 20


def create_app(
    config: ServerConfig | None = None,
    *,
    llm_factory: LLMFactory | None = None,
    notifier: IntegrationNotifier | None = None,
) -> FastAPI:
    """Create and configure the Gow FastAPI + SSE web application."""
    cfg = config or ServerConfig()
    state_dir = cfg.state_dir or (cfg.workspace_root / ".gow")
    settings_store = SettingsStore(state_dir / "settings.json")
    sessions = SessionManager(
        cfg,
        settings_store,
        llm_factory=llm_factory,
        notifier=notifier,
    )
    mcp_manager = MCPManager()

    rbac_records: list[UserTokenRecord] = load_rbac_users(users_file=cfg.users_file)
    for item in cfg.rbac_users:
        tok = str(item.get("token") or "").strip()
        if tok:
            rbac_records.append(
                UserTokenRecord(
                    user=str(item.get("user") or "user"),
                    role=str(item.get("role") or "developer"),
                    token=tok,
                )
            )
    authenticator = RBACAuthenticator(auth_token=cfg.auth_token, users=rbac_records)

    app = FastAPI(
        title="Gow — Kinetic Agent Web Server",
        version=__version__,
        description="FastAPI + SSE server powering Gow (kinetic-agent-core) and gow-web-ui.",
    )

    allow_creds = "*" not in cfg.cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins),
        allow_credentials=allow_creds,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next: Any) -> Any:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        return response

    # Expose internals on app.state for tests & embedding
    app.state.config = cfg
    app.state.settings_store = settings_store
    app.state.session_manager = sessions
    app.state.mcp_manager = mcp_manager
    app.state.authenticator = authenticator
    app.state.active_ptys = 0
    auth_failures: dict[str, list[float]] = defaultdict(list)

    def _resolve_identity(request: Request, min_role: str = "viewer") -> AuthIdentity:
        supplied = _extract_request_token(request)
        ident = authenticator.verify(supplied)
        if ident is None:
            raise HTTPException(status_code=401, detail="Authentication required")
        if not ident.has_role(min_role):
            raise HTTPException(
                status_code=403,
                detail=f"Role '{ident.role}' lacks required permission '{min_role}'",
            )
        return ident

    def require_auth(request: Request) -> AuthIdentity:
        return _resolve_identity(request, "viewer")

    def require_developer(request: Request) -> AuthIdentity:
        return _resolve_identity(request, "developer")

    def require_admin(request: Request) -> AuthIdentity:
        return _resolve_identity(request, "admin")

    auth_dep = [Depends(require_auth)]
    dev_dep = [Depends(require_developer)]
    admin_dep = [Depends(require_admin)]

    # --- Health & Auth -------------------------------------------------

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        ws_root = sessions.config.workspace_root
        return {
            "status": "ok",
            "version": __version__,
            "workspace": str(ws_root),
            "project": ws_root.name,
            "litellmInstalled": _litellm_available(),
            "llmConfigured": sessions.is_live_llm_configured(),
            "mode": "live" if sessions.is_live_llm_configured() else "demo",
            "authRequired": authenticator.enabled,
            "rbacEnabled": bool(rbac_records),
            "terminalEnabled": cfg.allow_terminal,
        }

    @app.post("/api/auth/verify")
    async def verify_auth(req: AuthVerifyRequest, request: Request) -> dict[str, Any]:
        if not authenticator.enabled:
            return {"ok": True, "authRequired": False}
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        recent = [
            ts for ts in auth_failures[client_ip] if now - ts < _AUTH_FAIL_WINDOW_SECONDS
        ]
        auth_failures[client_ip] = recent
        if len(recent) >= _AUTH_MAX_FAILS_PER_WINDOW:
            raise HTTPException(
                status_code=429,
                detail="Too many failed authentication attempts; try again later",
            )
        ident = authenticator.verify(req.token)
        if ident is None:
            auth_failures[client_ip].append(now)
            raise HTTPException(status_code=401, detail="Invalid token")
        auth_failures.pop(client_ip, None)
        resp: dict[str, Any] = {"ok": True, "authRequired": True}
        if rbac_records:
            resp["user"] = ident.user
            resp["role"] = ident.role
        return resp

    @app.get("/api/auth/me", dependencies=auth_dep)
    async def auth_me(ident: AuthIdentity = Depends(require_auth)) -> dict[str, Any]:
        return ident.to_public_dict()

    @app.get("/api/auth/users", dependencies=admin_dep)
    async def auth_users() -> dict[str, Any]:
        return {"users": authenticator.list_public_users()}

    # --- Workspace -----------------------------------------------------

    @app.get("/api/workspaces", dependencies=auth_dep)
    async def list_workspaces() -> dict[str, Any]:
        active = sessions.config.workspace_root
        allowed = sessions.config.list_allowed_workspaces()
        return {
            "active": str(active),
            "workspaces": [
                {"name": p.name, "path": str(p), "active": p == active}
                for p in allowed
            ],
        }

    @app.post("/api/workspaces/switch", dependencies=admin_dep)
    async def switch_workspace_route(req: WorkspaceSwitchRequest) -> dict[str, Any]:
        try:
            info = await asyncio.to_thread(sessions.switch_workspace, req.path)
            app.state.settings_store = sessions.settings_store
            return info
        except PathTraversalError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/workspace", dependencies=auth_dep)
    async def workspace_info() -> dict[str, Any]:
        return await asyncio.to_thread(get_workspace_info, sessions.config.workspace_root)

    @app.get("/api/workspace/map", dependencies=auth_dep)
    async def workspace_map(
        max_chars: int = Query(default=3500, ge=500, le=20000),
    ) -> dict[str, Any]:
        return await asyncio.to_thread(
            build_repo_map, sessions.config.workspace_root, max_chars=max_chars
        )

    @app.get("/api/files", dependencies=auth_dep)
    async def files_list(
        q: str = Query(default="", description="Optional substring filter"),
        limit: int = Query(default=300, ge=1, le=2000),
    ) -> dict[str, Any]:
        ws_root = sessions.config.workspace_root
        items = await asyncio.to_thread(
            list_workspace_files, ws_root, query=q, limit=limit
        )
        return {"root": ws_root.name, "files": items}

    @app.get("/api/files/content", dependencies=auth_dep)
    async def file_content(path: str = Query(..., min_length=1)) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(read_workspace_file, sessions.config.workspace_root, path)
        except PathTraversalError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except IsADirectoryError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.put("/api/files/content", dependencies=auth_dep)
    async def save_file(req: WriteFileRequest) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(
                write_workspace_file, sessions.config.workspace_root, req.path, req.content
            )
        except PathTraversalError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/diffs", dependencies=auth_dep)
    async def workspace_diffs() -> dict[str, Any]:
        diffs = await asyncio.to_thread(get_git_diffs, sessions.config.workspace_root)
        return {"diffs": diffs}

    @app.post("/api/git/revert", dependencies=auth_dep)
    async def git_revert(req: GitRevertRequest) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(
                revert_workspace_file, sessions.config.workspace_root, req.path
            )
        except PathTraversalError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/git/commit", dependencies=auth_dep)
    async def git_commit(req: GitCommitRequest) -> dict[str, Any]:
        git_env = sessions.settings_store.get_git_env()
        try:
            return await asyncio.to_thread(
                commit_workspace_changes,
                sessions.config.workspace_root,
                req.message,
                files=req.files,
                env=git_env or None,
            )
        except PathTraversalError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/git/stage", dependencies=auth_dep)
    async def git_stage(req: GitStageRequest) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(
                stage_workspace_files,
                sessions.config.workspace_root,
                req.paths,
                unstage=req.unstage,
            )
        except PathTraversalError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/git/branches", dependencies=auth_dep)
    async def git_branches() -> dict[str, Any]:
        return await asyncio.to_thread(list_git_branches, sessions.config.workspace_root)

    @app.post("/api/git/checkout", dependencies=auth_dep)
    async def git_checkout(req: GitCheckoutRequest) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(
                checkout_git_branch,
                sessions.config.workspace_root,
                req.branch,
                create=req.create,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/git/push", dependencies=auth_dep)
    async def git_push(req: GitPushRequest) -> dict[str, Any]:
        git_env = sessions.settings_store.get_git_env()
        try:
            return await asyncio.to_thread(
                push_workspace_changes,
                sessions.config.workspace_root,
                remote=req.remote,
                branch=req.branch,
                env=git_env or None,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/terminal", dependencies=dev_dep)
    async def terminal_exec(req: TerminalRequest) -> dict[str, Any]:
        if not cfg.allow_terminal:
            raise HTTPException(
                status_code=403,
                detail="Terminal endpoint is disabled by server configuration",
            )
        timeout = req.timeout_seconds or cfg.terminal_timeout_seconds
        runtime_env = sessions.settings_store.get_runtime_env()
        return await asyncio.to_thread(
            run_terminal_command,
            sessions.config.workspace_root,
            req.command,
            cwd=req.cwd,
            timeout_seconds=timeout,
            env=runtime_env or None,
        )

    @app.websocket("/api/terminal/ws")
    async def terminal_ws(ws: WebSocket) -> None:
        if not cfg.allow_terminal:
            await ws.close(code=1008, reason="Terminal disabled")
            return
        if not _is_ws_origin_allowed(ws, cfg.cors_origins):
            await ws.close(code=1008, reason="Origin not allowed")
            return
        if authenticator.enabled:
            supplied = (ws.query_params.get("token") or "").strip()
            if not supplied:
                auth_header = ws.headers.get("authorization") or ""
                if auth_header.lower().startswith("bearer "):
                    supplied = auth_header[7:].strip()
            if not supplied:
                supplied = (ws.headers.get("x-gow-token") or "").strip()
            if not supplied:
                supplied = (ws.cookies.get("gow_token") or "").strip()
            ident = authenticator.verify(supplied)
            if ident is None or not ident.has_role("developer"):
                await ws.close(code=1008, reason="Authentication required")
                return
        if app.state.active_ptys >= cfg.max_pty_sessions:
            await ws.close(code=1008, reason="Too many active terminal sessions")
            return

        await ws.accept()
        app.state.active_ptys += 1
        cwd = sessions.config.workspace_root
        runtime_env = sessions.settings_store.get_runtime_env() or None
        try:
            pty_sess = PtySession(cwd, env=runtime_env)
        except Exception as exc:  # noqa: BLE001
            app.state.active_ptys = max(0, app.state.active_ptys - 1)
            await ws.send_json({"type": "error", "error": f"Failed to start PTY: {exc}"})
            await ws.close(code=1011)
            return

        loop = asyncio.get_running_loop()
        out_q: asyncio.Queue[str | None] = asyncio.Queue()
        reader_active = False

        def _on_pty_readable() -> None:
            chunk = pty_sess.read_chunk()
            if chunk:
                out_q.put_nowait(chunk.decode("utf-8", errors="replace"))
            elif pty_sess.poll() is not None:
                out_q.put_nowait(None)

        async def _pump_output() -> None:
            try:
                while True:
                    item = await out_q.get()
                    if item is None:
                        await ws.send_json({"type": "exit", "code": pty_sess.poll() or 0})
                        return
                    await ws.send_json({"type": "output", "data": item})
            except Exception:  # noqa: BLE001 - socket closed
                return

        try:
            loop.add_reader(pty_sess.master_fd, _on_pty_readable)
            reader_active = True
        except (NotImplementedError, OSError):
            reader_active = False

        sender_task = asyncio.create_task(_pump_output())
        await ws.send_json({"type": "ready", "cwd": str(cwd)})
        idle_timeout = max(5.0, float(cfg.pty_idle_timeout_seconds))
        try:
            while True:
                try:
                    raw_msg = await asyncio.wait_for(ws.receive_text(), timeout=idle_timeout)
                except asyncio.TimeoutError:
                    await ws.send_json({"type": "exit", "code": 0, "reason": "idle timeout"})
                    break
                try:
                    msg = json.loads(raw_msg)
                except json.JSONDecodeError:
                    await asyncio.to_thread(pty_sess.write, raw_msg)
                    continue
                if not isinstance(msg, dict):
                    await asyncio.to_thread(pty_sess.write, raw_msg)
                    continue
                mtype = str(msg.get("type") or "")
                if mtype == "input":
                    await asyncio.to_thread(pty_sess.write, str(msg.get("data") or ""))
                elif mtype == "resize":
                    cols = int(msg.get("cols") or 100)
                    rows = int(msg.get("rows") or 28)
                    pty_sess.resize(cols, rows)
                elif mtype == "close":
                    break
        except WebSocketDisconnect:
            pass
        finally:
            if reader_active:
                try:
                    loop.remove_reader(pty_sess.master_fd)
                except Exception:  # noqa: BLE001
                    pass
            sender_task.cancel()
            try:
                await sender_task
            except BaseException:  # noqa: BLE001
                pass
            await asyncio.to_thread(pty_sess.close)
            app.state.active_ptys = max(0, app.state.active_ptys - 1)

    @app.post("/api/uploads", dependencies=auth_dep)
    async def upload_file(req: UploadRequest) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(
                sessions.save_upload,
                req.filename,
                req.contentBase64,
                req.mediaType,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # --- Settings, MCP, Skills, Integrations, Memory & Audit -----------

    @app.get("/api/settings", dependencies=auth_dep)
    async def get_settings() -> dict[str, Any]:
        return sessions.settings_store.get_public()

    @app.put("/api/settings", dependencies=admin_dep)
    async def put_settings(payload: dict[str, Any]) -> dict[str, Any]:
        updated = sessions.settings_store.update(payload)
        return {
            **updated,
            "llmConfigured": sessions.is_live_llm_configured(),
        }

    @app.post("/api/settings/test-llm", dependencies=auth_dep)
    async def test_llm(payload: dict[str, Any] | None = None) -> dict[str, Any]:
        return await sessions.test_llm_connection(payload or None)

    @app.post("/api/mcp/test", dependencies=auth_dep)
    async def test_mcp(payload: dict[str, Any]) -> dict[str, Any]:
        secret_map = sessions.settings_store.get_secret_map()
        return await asyncio.to_thread(
            mcp_manager.test_server,
            payload,
            secret_map,
            allow_stdio=cfg.allow_terminal,
            block_private_urls=cfg.block_private_urls,
        )

    @app.post("/api/integrations/test", dependencies=auth_dep)
    async def test_integration(req: IntegrationTestRequest) -> dict[str, Any]:
        tok = req.token.strip() or sessions.settings_store.get_secret_map().get(
            f"{req.id.strip().upper()}_TOKEN", ""
        )
        return await asyncio.to_thread(sessions._notifier.test_integration, req.id, tok)

    @app.get("/api/skills", dependencies=auth_dep)
    async def get_skills() -> dict[str, Any]:
        return {"skills": await asyncio.to_thread(sessions.list_skills)}

    @app.get("/api/subagents", dependencies=auth_dep)
    async def get_subagents() -> dict[str, Any]:
        return {"subagents": await asyncio.to_thread(sessions.list_subagent_profiles)}

    @app.post("/api/skills/upload-zip", dependencies=auth_dep)
    async def upload_skill_zip(req: SkillZipUploadRequest) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(
                sessions.install_skill_zip, req.filename, req.contentBase64
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/skills/{skill_name}", dependencies=auth_dep)
    async def remove_skill(skill_name: str) -> dict[str, Any]:
        deleted = await asyncio.to_thread(sessions.delete_skill, skill_name)
        if not deleted:
            raise HTTPException(status_code=404, detail="Skill not found or not removable")
        return {"deleted": True, "name": skill_name}

    @app.get("/api/memory", dependencies=auth_dep)
    async def get_memory() -> dict[str, Any]:
        return await asyncio.to_thread(sessions.get_memory_summary)

    @app.delete("/api/memory", dependencies=auth_dep)
    async def delete_memory() -> dict[str, Any]:
        return await asyncio.to_thread(sessions.clear_memory)

    @app.get("/api/audit", dependencies=auth_dep)
    async def get_audit(
        limit: int = Query(default=100, ge=1, le=500),
    ) -> dict[str, Any]:
        entries = await asyncio.to_thread(sessions.get_audit_log, limit)
        return {"entries": entries}

    @app.delete("/api/audit", dependencies=auth_dep)
    async def delete_audit() -> dict[str, Any]:
        return await asyncio.to_thread(sessions.clear_audit_log)

    # --- Sessions & Agent SSE ------------------------------------------

    @app.get("/api/sessions", dependencies=auth_dep)
    async def list_sessions() -> dict[str, Any]:
        return {"sessions": sessions.list_sessions()}

    @app.post("/api/sessions", status_code=201, dependencies=auth_dep)
    async def create_session(req: CreateSessionRequest) -> dict[str, Any]:
        rec = sessions.create_session(title=req.title)
        return rec.to_dict()

    @app.get("/api/sessions/{session_id}", dependencies=auth_dep)
    async def get_session(session_id: str) -> dict[str, Any]:
        rec = sessions.get_session(session_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return rec.to_dict()

    @app.patch("/api/sessions/{session_id}", dependencies=auth_dep)
    async def update_session(session_id: str, req: UpdateSessionRequest) -> dict[str, Any]:
        rec = sessions.update_session(session_id, title=req.title, plan=req.plan)
        if rec is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return rec.to_dict()

    @app.delete("/api/sessions/{session_id}", dependencies=auth_dep)
    async def delete_session(session_id: str) -> dict[str, Any]:
        deleted = sessions.delete_session(session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Session not found")
        return {"deleted": True, "id": session_id}

    @app.post("/api/sessions/{session_id}/events", dependencies=auth_dep)
    async def stream_session_events(session_id: str, req: PromptEventRequest) -> StreamingResponse:
        return StreamingResponse(
            sessions.stream_prompt(
                session_id,
                prompt=req.prompt,
                mode=req.mode,
                model=req.model,
                policy=req.policy,
                files=req.files,
                uploads=req.uploads,
                approved_plan=req.approvedPlan,
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.get("/api/workspace/lsp/status", dependencies=auth_dep)
    async def get_lsp_status() -> dict[str, Any]:
        return await asyncio.to_thread(sessions.lsp_status)

    @app.post("/api/workspace/lsp/query", dependencies=auth_dep)
    async def post_lsp_query(req: LspQueryRequest) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(
                sessions.lsp_query,
                req.action,
                req.path,
                line=req.line,
                character=req.character,
                symbol=req.symbol,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/artifacts/screenshots/{filename}", dependencies=auth_dep)
    async def get_screenshot_artifact(filename: str) -> FileResponse:
        path = sessions.get_screenshot_path(filename)
        if path is None:
            raise HTTPException(status_code=404, detail="Screenshot not found")
        return FileResponse(path, media_type="image/png")

    @app.get("/api/git/prs", dependencies=auth_dep)
    async def get_git_prs(
        state: str = Query(default="open"),
        limit: int = Query(default=15, ge=1, le=50),
    ) -> dict[str, Any]:
        return await asyncio.to_thread(
            list_pull_requests, cfg.workspace_root, state=state, limit=limit
        )

    @app.post("/api/git/pr/draft", dependencies=auth_dep)
    async def post_git_pr_draft(req: GitPrDraftRequest) -> dict[str, Any]:
        return await asyncio.to_thread(
            generate_pr_draft, cfg.workspace_root, base=req.base
        )

    @app.post("/api/git/pr/create", dependencies=auth_dep)
    async def post_git_pr_create(req: GitPrCreateRequest) -> dict[str, Any]:
        test_cmds: list[str] | None = None
        if req.runTests:
            if not cfg.allow_terminal:
                raise HTTPException(
                    status_code=403,
                    detail="TestGate execution is disabled by --disable-terminal",
                )
            raw_cmds = str(
                sessions.settings_store.get_raw().get("settings", {}).get("criticCommands") or ""
            )
            test_cmds = [
                part.strip()
                for line in raw_cmds.splitlines()
                for part in line.split("&&")
                if part.strip()
            ] or None
        return await asyncio.to_thread(
            create_pull_request,
            cfg.workspace_root,
            title=req.title,
            body=req.body,
            base=req.base,
            draft=req.draft,
            push=req.push,
            test_commands=test_cmds,
        )

    @app.post("/api/sessions/{session_id}/approvals/{approval_id}", dependencies=auth_dep)
    async def resolve_approval(
        session_id: str, approval_id: str, req: ApprovalRequest
    ) -> dict[str, Any]:
        ok = sessions.resolve_approval(session_id, approval_id, req.decision)
        if not ok:
            raise HTTPException(status_code=404, detail="Pending approval not found")
        return {"ok": True, "approvalId": approval_id, "decision": req.decision}

    @app.post("/api/sessions/{session_id}/cancel", dependencies=auth_dep)
    async def cancel_session(session_id: str) -> dict[str, Any]:
        cancelled = sessions.cancel_run(session_id)
        return {"cancelled": cancelled, "sessionId": session_id}

    @app.post("/api/sessions/{session_id}/compact", dependencies=auth_dep)
    async def compact_session(session_id: str) -> dict[str, Any]:
        updated = sessions.compact_session(session_id)
        if updated is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return updated

    @app.get("/api/sessions/{session_id}/checkpoints", dependencies=auth_dep)
    async def list_session_checkpoints(session_id: str) -> dict[str, Any]:
        if sessions.get_session(session_id) is None:
            raise HTTPException(status_code=404, detail="Session not found")
        cps = await asyncio.to_thread(sessions.list_checkpoints, session_id)
        return {"sessionId": session_id, "checkpoints": cps}

    @app.post("/api/sessions/{session_id}/rewind", dependencies=auth_dep)
    async def rewind_session_route(session_id: str, req: RewindRequest) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(
                sessions.rewind_session,
                session_id,
                req.checkpointId,
                restore_files=req.restoreFiles,
                mode=req.mode,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/sessions/{session_id}/worktree/merge", dependencies=auth_dep)
    async def merge_worktree(session_id: str, req: WorktreeMergeRequest) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(
                sessions.merge_session_worktree,
                session_id,
                delete_after=req.deleteAfter,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/sessions/{session_id}/worktree", dependencies=auth_dep)
    async def delete_worktree(session_id: str) -> dict[str, Any]:
        return await asyncio.to_thread(sessions.cleanup_session_worktree, session_id)

    # --- Semantic Code Search ------------------------------------------

    @app.get("/api/workspace/search", dependencies=auth_dep)
    async def workspace_semantic_search(
        q: str = Query(..., min_length=1),
        top_k: int = Query(default=8, ge=1, le=30),
        path_prefix: str = Query(default=""),
    ) -> dict[str, Any]:
        return await asyncio.to_thread(
            sessions.semantic_search, q, top_k=top_k, path_prefix=path_prefix
        )

    @app.post("/api/workspace/search/reindex", dependencies=dev_dep)
    async def workspace_semantic_reindex(force: bool = Query(default=False)) -> dict[str, Any]:
        return await asyncio.to_thread(sessions.reindex_semantic_search, force=force)

    # --- Repo Lifecycle Hooks (.gow/hooks.json) ------------------------

    @app.get("/api/hooks", dependencies=auth_dep)
    async def get_hooks() -> dict[str, Any]:
        return {"hooks": await asyncio.to_thread(sessions.get_repo_hooks)}

    @app.put("/api/hooks", dependencies=admin_dep)
    async def put_hooks(req: HooksUpdateRequest) -> dict[str, Any]:
        saved = await asyncio.to_thread(sessions.update_repo_hooks, req.hooks)
        return {"ok": True, "hooks": saved}

    # --- Analytics & Session Replay Export -----------------------------

    @app.get("/api/analytics", dependencies=auth_dep)
    async def get_analytics() -> dict[str, Any]:
        return await asyncio.to_thread(sessions.get_analytics)

    @app.get("/api/sessions/{session_id}/export", dependencies=auth_dep)
    async def export_session_route(
        session_id: str,
        format: str = Query(default="markdown", pattern="^(markdown|md|html|replay|json)$"),
    ) -> Response:
        try:
            content, media_type, filename = await asyncio.to_thread(
                sessions.export_session, session_id, fmt=format
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return Response(
            content=content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # --- Background Autonomous Jobs (Parallel Worktrees) ---------------

    @app.get("/api/jobs", dependencies=auth_dep)
    async def list_jobs() -> dict[str, Any]:
        return {"jobs": await asyncio.to_thread(sessions.list_background_jobs)}

    @app.post("/api/jobs", dependencies=dev_dep)
    async def create_job(req: BackgroundJobRequest) -> dict[str, Any]:
        try:
            job = sessions.enqueue_background_job(
                prompt=req.prompt,
                title=req.title,
                mode=req.mode,
                use_worktree=req.useWorktree,
                auto_pr=req.autoPr,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return job

    @app.get("/api/jobs/{job_id}", dependencies=auth_dep)
    async def get_job(job_id: str) -> dict[str, Any]:
        job = await asyncio.to_thread(sessions.get_background_job, job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return job

    @app.post("/api/jobs/{job_id}/cancel", dependencies=dev_dep)
    async def cancel_job(job_id: str) -> dict[str, Any]:
        job = sessions.cancel_background_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return job

    @app.delete("/api/jobs/{job_id}", dependencies=dev_dep)
    async def delete_job(job_id: str) -> dict[str, Any]:
        if not sessions.delete_background_job(job_id):
            raise HTTPException(status_code=404, detail="Job not found")
        return {"deleted": True, "id": job_id}

    # --- Headless CI / PR Review Bot -----------------------------------

    @app.post("/api/ci/review-pr", dependencies=dev_dep)
    async def ci_review_pr(req: CiReviewPrRequest) -> dict[str, Any]:
        return await sessions.review_pr(
            base=req.base,
            pr_number=req.prNumber,
            diff_text=req.diffText,
            post_comment=req.postComment,
            use_llm=req.useLlm,
        )

    @app.post("/api/ci/fix-ci", dependencies=dev_dep)
    async def ci_fix_failure(req: CiFixRequest) -> dict[str, Any]:
        return await sessions.fix_ci(log_text=req.logText, run_agent=req.runAgent)

    # --- Static Frontend (gow-web-ui) ----------------------------------

    static_dir: Path | None = cfg.static_dir
    if static_dir is not None and (static_dir / "index.html").is_file():
        index_html = static_dir / "index.html"

        @app.get("/", include_in_schema=False)
        async def serve_index() -> FileResponse:
            return FileResponse(index_html)

        for subdir in ("src", "styles", "vendor"):
            sub_path = static_dir / subdir
            if sub_path.is_dir():
                app.mount(f"/{subdir}", StaticFiles(directory=str(sub_path)), name=subdir)

    return app
