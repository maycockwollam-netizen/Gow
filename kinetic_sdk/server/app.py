"""FastAPI + SSE application factory for Gow (kinetic-agent-core)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from kinetic_sdk import __version__
from kinetic_sdk.server.config import ServerConfig
from kinetic_sdk.server.session_manager import (
    LLMFactory,
    SessionManager,
    _litellm_available,
)
from kinetic_sdk.server.settings_store import SettingsStore
from kinetic_sdk.server.workspace_ops import (
    PathTraversalError,
    get_git_diffs,
    get_workspace_info,
    list_workspace_files,
    read_workspace_file,
    run_terminal_command,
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


class ApprovalRequest(BaseModel):
    decision: str = Field(..., pattern="^(approved|denied)$")


class TerminalRequest(BaseModel):
    command: str = Field(..., min_length=1)
    cwd: str | None = None
    timeout_seconds: float | None = None


def create_app(
    config: ServerConfig | None = None,
    *,
    llm_factory: LLMFactory | None = None,
) -> FastAPI:
    """Create and configure the Gow FastAPI + SSE web application."""
    cfg = config or ServerConfig()
    state_dir = cfg.state_dir or (cfg.workspace_root / ".gow")
    settings_store = SettingsStore(state_dir / "settings.json")
    sessions = SessionManager(cfg, settings_store, llm_factory=llm_factory)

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

    # Expose internals on app.state for tests & embedding
    app.state.config = cfg
    app.state.settings_store = settings_store
    app.state.session_manager = sessions

    # --- Health & Workspace --------------------------------------------

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": __version__,
            "workspace": str(cfg.workspace_root),
            "project": cfg.workspace_root.name,
            "litellmInstalled": _litellm_available(),
            "llmConfigured": sessions.is_live_llm_configured(),
            "mode": "live" if sessions.is_live_llm_configured() else "demo",
        }

    @app.get("/api/workspace")
    async def workspace_info() -> dict[str, Any]:
        return await asyncio.to_thread(get_workspace_info, cfg.workspace_root)

    @app.get("/api/files")
    async def files_list(
        q: str = Query(default="", description="Optional substring filter"),
        limit: int = Query(default=300, ge=1, le=2000),
    ) -> dict[str, Any]:
        items = await asyncio.to_thread(
            list_workspace_files, cfg.workspace_root, query=q, limit=limit
        )
        return {"root": cfg.workspace_root.name, "files": items}

    @app.get("/api/files/content")
    async def file_content(path: str = Query(..., min_length=1)) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(read_workspace_file, cfg.workspace_root, path)
        except PathTraversalError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except IsADirectoryError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/diffs")
    async def workspace_diffs() -> dict[str, Any]:
        diffs = await asyncio.to_thread(get_git_diffs, cfg.workspace_root)
        return {"diffs": diffs}

    @app.post("/api/terminal")
    async def terminal_exec(req: TerminalRequest) -> dict[str, Any]:
        timeout = req.timeout_seconds or cfg.terminal_timeout_seconds
        return await asyncio.to_thread(
            run_terminal_command,
            cfg.workspace_root,
            req.command,
            cwd=req.cwd,
            timeout_seconds=timeout,
        )

    # --- Settings ------------------------------------------------------

    @app.get("/api/settings")
    async def get_settings() -> dict[str, Any]:
        return settings_store.get_public()

    @app.put("/api/settings")
    async def put_settings(payload: dict[str, Any]) -> dict[str, Any]:
        updated = settings_store.update(payload)
        return {
            **updated,
            "llmConfigured": sessions.is_live_llm_configured(),
        }

    # --- Sessions & Agent SSE ------------------------------------------

    @app.get("/api/sessions")
    async def list_sessions() -> dict[str, Any]:
        return {"sessions": sessions.list_sessions()}

    @app.post("/api/sessions", status_code=201)
    async def create_session(req: CreateSessionRequest) -> dict[str, Any]:
        rec = sessions.create_session(title=req.title)
        return rec.to_dict()

    @app.get("/api/sessions/{session_id}")
    async def get_session(session_id: str) -> dict[str, Any]:
        rec = sessions.get_session(session_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return rec.to_dict()

    @app.patch("/api/sessions/{session_id}")
    async def update_session(session_id: str, req: UpdateSessionRequest) -> dict[str, Any]:
        rec = sessions.update_session(session_id, title=req.title, plan=req.plan)
        if rec is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return rec.to_dict()

    @app.delete("/api/sessions/{session_id}")
    async def delete_session(session_id: str) -> dict[str, Any]:
        deleted = sessions.delete_session(session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Session not found")
        return {"deleted": True, "id": session_id}

    @app.post("/api/sessions/{session_id}/events")
    async def stream_session_events(session_id: str, req: PromptEventRequest) -> StreamingResponse:
        return StreamingResponse(
            sessions.stream_prompt(
                session_id,
                prompt=req.prompt,
                mode=req.mode,
                model=req.model,
                policy=req.policy,
                files=req.files,
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.post("/api/sessions/{session_id}/approvals/{approval_id}")
    async def resolve_approval(
        session_id: str, approval_id: str, req: ApprovalRequest
    ) -> dict[str, Any]:
        ok = sessions.resolve_approval(session_id, approval_id, req.decision)
        if not ok:
            raise HTTPException(status_code=404, detail="Pending approval not found")
        return {"ok": True, "approvalId": approval_id, "decision": req.decision}

    @app.post("/api/sessions/{session_id}/cancel")
    async def cancel_session(session_id: str) -> dict[str, Any]:
        cancelled = sessions.cancel_run(session_id)
        return {"cancelled": cancelled, "sessionId": session_id}

    @app.post("/api/sessions/{session_id}/compact")
    async def compact_session(session_id: str) -> dict[str, Any]:
        updated = sessions.compact_session(session_id)
        if updated is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return updated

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
