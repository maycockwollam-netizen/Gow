"""Session management, AsyncAgent runner, approval gate, and SSE event streaming."""

from __future__ import annotations

import asyncio
import base64
import copy
import json
import logging
import re
import shutil
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Callable

from kinetic_sdk import ConversationState, Event, EventBus, Tool
from kinetic_sdk.agent import AsyncAgent, RunBudget, TestGateVerifier
from kinetic_sdk.context import (
    ContextManager,
    NoopContextManager,
    SimpleTruncateContextManager,
    SummarizingContextManager,
)
from kinetic_sdk.files import ApplyPatchTool, FileTool, GlobTool, GrepTool
from kinetic_sdk.git import GitTool
from kinetic_sdk.hooks import HookContext, HookPoint, HookRegistry, HookResult
from kinetic_sdk.llm import AsyncLLMClient, LLMClient
from kinetic_sdk.memory import JsonFileMemory, MemoryError, MemoryTool
from kinetic_sdk.secret import DictSecretProvider, EnvSecretProvider, SecretRegistry
from kinetic_sdk.security import (
    JSONLAuditLogger,
    redact_secrets,
)
from kinetic_sdk.server.analytics import (
    compute_workspace_analytics,
    export_session_html_replay,
    export_session_markdown,
)
from kinetic_sdk.server.background_jobs import BackgroundJobManager
from kinetic_sdk.server.browser_tool import BrowserVerifyTool
from kinetic_sdk.server.checkpoints import (
    capture_workspace_tree,
    cleanup_checkpoint_fallback,
    restore_workspace_tree,
)
from kinetic_sdk.server.ci_bot import build_ci_fix_prompt, review_pull_request
from kinetic_sdk.server.code_intel import (
    build_repo_map,
    format_diagnostics_for_agent,
    run_file_diagnostics,
)
from kinetic_sdk.server.config import ServerConfig
from kinetic_sdk.server.integrations_notifier import IntegrationNotifier
from kinetic_sdk.server.lsp_client import LSPManager, LSPTool
from kinetic_sdk.server.mcp_manager import MCPManager, validate_remote_http_url
from kinetic_sdk.server.model_fallback import AsyncFallbackLLMClient
from kinetic_sdk.server.policy import (
    MUTATING_GIT_ACTIONS,
    READ_ONLY_TOOLS,
    WebServerPermissionPolicy,
    _extract_patch_paths,
    _is_protected_workspace_path,
    _tool_verb_and_target,
    _touches_protected_path,
    classify_tool_risk,
    extract_plan_steps,
)
from kinetic_sdk.server.repo_hooks import (
    load_repo_hooks,
    register_repo_hooks,
    save_repo_hooks,
)
from kinetic_sdk.server.runtime_manager import RuntimeManager
from kinetic_sdk.server.semantic_search import SemanticCodeIndex, SemanticSearchTool
from kinetic_sdk.server.session_store import SqliteSessionStore
from kinetic_sdk.server.settings_store import SettingsStore
from kinetic_sdk.server.subagent_profiles import (
    load_merged_subagent_specs,
    parse_tools_allowlist,
    serialize_subagent_profiles,
)
from kinetic_sdk.server.workspace_ops import (
    PathTraversalError,
    get_file_diff,
    get_git_diffs,
    get_workspace_info,
    read_workspace_file,
)
from kinetic_sdk.skills import (
    FileSystemSkillLoader,
    SkillActivationHook,
    SkillParseError,
    SkillRegistry,
    SkillVetError,
    ZipSkillError,
    add_skill_from_zip,
)
from kinetic_sdk.subagent import (
    AsyncDelegateBatchTool,
    AsyncDelegateTool,
    SpawnBudget,
    SubagentSpec,
    async_agent_id_for,
)
from kinetic_sdk.terminal import TerminalTool
from kinetic_sdk.testing import MockLLMClient, text_response, tool_response
from kinetic_sdk.web import WebFetchTool
from kinetic_sdk.workspace import LocalWorkspace

logger = logging.getLogger(__name__)

LLMFactory = Callable[[str, str | None, str | None], AsyncLLMClient | LLMClient]

IMAGE_MEDIA_TYPES = frozenset({"image/png", "image/jpeg", "image/webp", "image/gif"})
_UPLOAD_ID_RE = re.compile(r"^up_[0-9a-f]{8,32}$")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_SCREENSHOT_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+\.png$")

# Re-export policy symbols for backwards compatibility
__all__ = [
    "LLMFactory",
    "MUTATING_GIT_ACTIONS",
    "READ_ONLY_TOOLS",
    "SessionManager",
    "SessionRecord",
    "WebServerPermissionPolicy",
    "_extract_patch_paths",
    "_is_protected_workspace_path",
    "_touches_protected_path",
    "classify_tool_risk",
    "extract_plan_steps",
]


def _now_ts() -> str:
    return datetime.now(timezone.utc).strftime("%H:%M:%S")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


@dataclass
class PendingApproval:
    """In-flight confirmation waiting for Allow/Deny from the web UI."""

    approval_id: str
    tool: str
    command: str
    tool_input: dict[str, Any]
    future: asyncio.Future[bool]


@dataclass
class ActiveRun:
    """Tracks an active agent run for cancellation and approval resolution."""

    agent: AsyncAgent
    task: asyncio.Task[Any] | None = None
    approvals: dict[str, PendingApproval] = field(default_factory=dict)


@dataclass
class SessionRecord:
    """In-memory + SQLite-persisted session state."""

    id: str
    title: str = "Phiên mới"
    updated_at: str = field(default_factory=_now_iso)
    tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    cost: float = 0.0
    iterations: int = 0
    max_iterations: int = 20
    gate_status: str = "IDLE"
    runtime_mode: str = "local"
    worktree_branch: str | None = None
    worktree_path: str | None = None
    plan: list[dict[str, str]] = field(default_factory=list)
    diffs: list[dict[str, Any]] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    items: list[dict[str, Any]] = field(default_factory=list)
    conversation: ConversationState = field(default_factory=ConversationState)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "updatedAt": self.updated_at,
            "tokens": self.tokens,
            "cacheReadTokens": self.cache_read_tokens,
            "cacheWriteTokens": self.cache_write_tokens,
            "cost": round(self.cost, 6),
            "iterations": self.iterations,
            "maxIterations": self.max_iterations,
            "gateStatus": self.gate_status,
            "runtimeMode": self.runtime_mode,
            "worktreeBranch": self.worktree_branch,
            "plan": copy.deepcopy(self.plan),
            "diffs": copy.deepcopy(self.diffs),
            "events": copy.deepcopy(self.events[-200:]),
            "items": copy.deepcopy(self.items[-300:]),
        }

    def to_persisted(self) -> dict[str, Any]:
        data = self.to_dict()
        data["worktreePath"] = self.worktree_path
        data["messages"] = copy.deepcopy(self.conversation.messages[-100:])
        return data

    @classmethod
    def from_persisted(cls, raw: dict[str, Any]) -> SessionRecord:
        conv = ConversationState()
        if isinstance(raw.get("messages"), list):
            conv.messages = [m for m in raw["messages"] if isinstance(m, dict)]
        wt_branch = raw.get("worktreeBranch")
        wt_path = raw.get("worktreePath")
        return cls(
            id=str(raw.get("id") or _uid("s")),
            title=str(raw.get("title") or "Phiên mới"),
            updated_at=str(raw.get("updatedAt") or _now_iso()),
            tokens=int(raw.get("tokens") or 0),
            cache_read_tokens=int(raw.get("cacheReadTokens") or 0),
            cache_write_tokens=int(raw.get("cacheWriteTokens") or 0),
            cost=float(raw.get("cost") or 0.0),
            iterations=int(raw.get("iterations") or 0),
            max_iterations=int(raw.get("maxIterations") or 20),
            gate_status=str(raw.get("gateStatus") or "IDLE"),
            runtime_mode=str(raw.get("runtimeMode") or "local"),
            worktree_branch=str(wt_branch) if wt_branch else None,
            worktree_path=str(wt_path) if wt_path else None,
            plan=list(raw.get("plan") or []),
            diffs=list(raw.get("diffs") or []),
            events=list(raw.get("events") or []),
            items=list(raw.get("items") or []),
            conversation=conv,
        )


def _litellm_available() -> bool:
    try:
        import litellm  # noqa: F401
    except ImportError:
        return False
    return True


class _StreamingMockLLMClient(MockLLMClient):
    """MockLLMClient subclass that streams text responses incrementally."""

    def chat_stream(
        self,
        messages: Any,
        tools: Any = None,
        system: Any = None,
        **kwargs: Any,
    ) -> Any:
        from types import SimpleNamespace

        resp = self.chat(messages, tools=tools, system=system, **kwargs)
        if resp.content and not resp.tool_calls:
            text = resp.content
            step = 18
            for idx in range(0, len(text), step):
                yield SimpleNamespace(type="text", delta=text[idx : idx + step])
        yield SimpleNamespace(type="done", delta=resp)


def _build_demo_mock_llm(prompt: str, mode: str, workspace_root: Path) -> MockLLMClient:
    """Build a realistic streaming MockLLMClient exercising real SDK tools + plan/approval hooks."""
    lower = prompt.lower()
    if mode == "plan":
        return _StreamingMockLLMClient(
            [
                tool_response(
                    call_id="demo_plan_glob",
                    name="glob",
                    arguments={"pattern": "*"},
                ),
                text_response(
                    "**[Demo Plan Mode]** Kế hoạch đề xuất cho yêu cầu của bạn:\n\n"
                    f"1. Khảo sát cấu trúc workspace `{workspace_root.name}` và xác định file liên quan\n"
                    "2. Chỉnh sửa code theo phạm vi đã chọn và kiểm tra auto-diagnostics\n"
                    "3. Chạy kiểm thử (`pytest` / `ruff`) để xác nhận không có lỗi hồi quy\n"
                    "4. Rà soát diff và chuẩn bị commit / Pull Request"
                ),
            ]
        )
    if any(k in lower for k in ("pytest", "test", "fix", "shell", "run", "chạy")):
        return _StreamingMockLLMClient(
            [
                tool_response(
                    call_id="demo_glob_1",
                    name="glob",
                    arguments={"pattern": "*.py"},
                ),
                tool_response(
                    call_id="demo_shell_1",
                    name="run_shell",
                    arguments={"command": "git status -s"},
                ),
                text_response(
                    "**[Demo Mode — chưa cấu hình LLM API Key]**\n\n"
                    f"Mình vừa chạy thử vòng lặp `AsyncAgent` thật trên workspace `{workspace_root.name}` "
                    "(bao gồm `glob`, `run_shell` và luồng xác nhận **Allow/Deny**).\n\n"
                    "Để dùng LLM thật (OpenAI, Anthropic, Gemini, DeepSeek, Ollama...), "
                    "hãy mở **Settings & MCP → LLM** và nhập API Key, hoặc đặt biến môi trường "
                    "`OPENAI_API_KEY` / `LLM_API_KEY` rồi gửi lại yêu cầu."
                ),
            ]
        )
    if any(k in lower for k in ("delegate", "subagent", "ủy quyền")):
        return _StreamingMockLLMClient(
            [
                tool_response(
                    call_id="demo_del_1",
                    name="delegate",
                    arguments={"subagent_name": "researcher", "task_prompt": prompt[:200]},
                ),
                text_response(
                    "**[Demo Mode — Subagent Delegation]**\n\n"
                    "Đã ủy quyền thật qua `AsyncDelegateTool` cho `@researcher` và tổng hợp kết quả."
                ),
            ]
        )
    if any(k in lower for k in ("audit", "security", "bảo mật", "mcp")):
        return _StreamingMockLLMClient(
            [
                tool_response(
                    call_id="demo_grep_1",
                    name="grep",
                    arguments={"pattern": "PermissionPolicy"},
                ),
                text_response(
                    "**[Demo Mode — chưa cấu hình LLM API Key]**\n\n"
                    f"Đã chạy `GrepTool` thật trên `{workspace_root.name}` (mode `{mode}`). "
                    "Thêm API Key trong **Settings & MCP → LLM** để agent phân tích sâu bằng LLM thật."
                ),
            ]
        )
    return _StreamingMockLLMClient(
        [
            tool_response(
                call_id="demo_glob_0",
                name="glob",
                arguments={"pattern": "*"},
            ),
            text_response(
                "**[Demo Mode — chưa cấu hình LLM API Key]**\n\n"
                f"Server **Gow (`kinetic-agent-core`)** đang chạy và kết nối thật với workspace `{workspace_root.name}` "
                f"(mode: `{mode}`).\n\n"
                "Mở **Settings & MCP → LLM** ở góc dưới bên trái để nhập API Key (hoặc cấu hình Custom Base URL / Ollama), "
                "sau đó gửi lại câu hỏi để chạy `AsyncAgent` với model thật."
            ),
        ]
    )


class SessionManager:
    """Owns sessions, agent construction, SSE streaming, and interactive approvals."""

    def __init__(
        self,
        config: ServerConfig,
        settings_store: SettingsStore,
        *,
        llm_factory: LLMFactory | None = None,
        notifier: IntegrationNotifier | None = None,
    ) -> None:
        self.config = config
        self.settings_store = settings_store
        self._llm_factory = llm_factory
        self._notifier = notifier or IntegrationNotifier()
        self._lock = threading.Lock()
        self._state_dir = config.state_dir or (config.workspace_root / ".gow")
        self._sessions_path = self._state_dir / "sessions.json"
        self._session_store = SqliteSessionStore(self._state_dir / "sessions.db")
        self._uploads_dir = self._state_dir / "uploads"
        self._screenshots_dir = self._state_dir / "screenshots"
        self._memory_path = self._state_dir / "memory.json"
        self._audit_path = self._state_dir / "audit.jsonl"
        self._skills_dir = self._state_dir / "skills"
        self._runtime_manager = RuntimeManager(self.config.workspace_root, self._state_dir)
        self._lsp_manager = LSPManager(
            self.config.workspace_root,
            allow_spawn=self.config.allow_terminal,
        )
        self._semantic_index = SemanticCodeIndex(
            self.config.workspace_root,
            db_path=self._state_dir / "code_index.db",
        )
        self._background_jobs = BackgroundJobManager(
            workspace_root=self.config.workspace_root,
            db_path=self._state_dir / "jobs.db",
            runner=self._execute_background_job,
            max_concurrent=self.config.max_background_jobs,
        )
        self._mcp_manager = MCPManager()
        self._memory: JsonFileMemory | None = None
        self._sessions: dict[str, SessionRecord] = {}
        self._active_runs: dict[str, ActiveRun] = {}
        self._db_mtime_ns: int = 0
        self._load_sessions()
        if not self._sessions:
            self.create_session(title="Phiên mới")

    # --- persistence ---------------------------------------------------

    def _load_sessions(self) -> None:
        self._session_store.migrate_from_json(self._sessions_path)
        for item in self._session_store.load_all():
            rec = SessionRecord.from_persisted(item)
            self._sessions[rec.id] = rec
        self._db_mtime_ns = self._session_store.db_mtime_ns()

    def _sync_external_db_changes(self) -> None:
        """Reload sessions modified externally (e.g. by ``gow`` CLI sharing ``sessions.db``)."""
        cur_mtime = self._session_store.db_mtime_ns()
        if cur_mtime == 0 or cur_mtime == self._db_mtime_ns:
            return
        rows = self._session_store.load_all()
        with self._lock:
            seen_ids: set[str] = set()
            for item in rows:
                sid = str(item.get("id") or "")
                if not sid:
                    continue
                seen_ids.add(sid)
                if sid in self._active_runs:
                    continue
                existing = self._sessions.get(sid)
                incoming_upd = str(item.get("updatedAt") or "")
                if existing is None or incoming_upd > existing.updated_at:
                    self._sessions[sid] = SessionRecord.from_persisted(item)
            for sid in list(self._sessions.keys()):
                if sid not in seen_ids and sid not in self._active_runs:
                    del self._sessions[sid]
            self._db_mtime_ns = cur_mtime

    def _persist_session(self, rec: SessionRecord) -> None:
        self._session_store.upsert(rec.to_persisted())
        self._db_mtime_ns = self._session_store.db_mtime_ns()

    def _persist_sessions(self) -> None:
        with self._lock:
            payload = [rec.to_persisted() for rec in self._sessions.values()]
        self._session_store.upsert_many(payload)
        self._db_mtime_ns = self._session_store.db_mtime_ns()

    def _cleanup_checkpoint_refs(self, refs: list[tuple[str, str]]) -> None:
        cp_fallback = self._state_dir / "checkpoints"
        for tree_sha, snap_kind in refs:
            cleanup_checkpoint_fallback(cp_fallback, tree_sha, snap_kind)

    # --- persistent memory ---------------------------------------------

    def _get_memory_provider(self) -> JsonFileMemory | None:
        settings = self.settings_store.get_raw()["settings"]
        if not settings.get("persistentMemory", True):
            return None
        with self._lock:
            if self._memory is None:
                self._memory_path.parent.mkdir(parents=True, exist_ok=True)
                try:
                    self._memory = JsonFileMemory(self._memory_path)
                except MemoryError as exc:
                    logger.warning("Resetting unreadable memory file %s: %s", self._memory_path, exc)
                    try:
                        self._memory_path.unlink(missing_ok=True)
                    except OSError:
                        pass
                    self._memory = JsonFileMemory(self._memory_path)
            return self._memory

    def get_memory_summary(self) -> dict[str, Any]:
        settings = self.settings_store.get_raw()["settings"]
        enabled = bool(settings.get("persistentMemory", True))
        mem = self._get_memory_provider()
        if mem is None:
            return {"enabled": enabled, "count": 0, "entries": []}
        entries = mem.all()
        return {
            "enabled": enabled,
            "count": len(entries),
            "entries": [
                {
                    "id": e.id,
                    "text": e.text[:300],
                    "metadata": dict(e.metadata or {}),
                }
                for e in entries[-50:]
            ],
        }

    def clear_memory(self) -> dict[str, Any]:
        mem = self._get_memory_provider()
        if mem is not None:
            mem.clear()
        return {"ok": True, "count": 0}

    # --- uploads -------------------------------------------------------

    def save_upload(
        self,
        filename: str,
        content_b64: str,
        media_type: str = "",
    ) -> dict[str, Any]:
        """Decode and persist an uploaded file or image under ``<state_dir>/uploads``."""
        raw_b64 = (content_b64 or "").strip()
        detected_media = (media_type or "").strip().lower()
        if raw_b64.startswith("data:") and ";base64," in raw_b64:
            header, raw_b64 = raw_b64.split(";base64,", 1)
            if not detected_media:
                detected_media = header[5:].split(";", 1)[0].strip().lower()
        try:
            data = base64.b64decode(raw_b64, validate=True)
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"Invalid base64 upload payload: {exc}") from exc
        if not data:
            raise ValueError("Uploaded file is empty")
        if len(data) > self.config.max_upload_bytes:
            raise ValueError(
                f"Upload exceeds limit ({len(data)} > {self.config.max_upload_bytes} bytes)"
            )
        safe_name = _SAFE_FILENAME_RE.sub("_", Path(filename or "upload.bin").name).strip("._") or "upload.bin"
        upload_id = _uid("up")
        is_image = detected_media in IMAGE_MEDIA_TYPES
        if not detected_media:
            ext = Path(safe_name).suffix.lower()
            ext_map = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
                ".gif": "image/gif",
                ".txt": "text/plain",
                ".md": "text/markdown",
                ".py": "text/x-python",
                ".js": "text/javascript",
                ".json": "application/json",
            }
            detected_media = ext_map.get(ext, "application/octet-stream")
            is_image = detected_media in IMAGE_MEDIA_TYPES

        meta = {
            "uploadId": upload_id,
            "filename": safe_name,
            "mediaType": detected_media,
            "size": len(data),
            "isImage": is_image,
        }
        self._uploads_dir.mkdir(parents=True, exist_ok=True)
        (self._uploads_dir / f"{upload_id}.bin").write_bytes(data)
        (self._uploads_dir / f"{upload_id}.json").write_text(
            json.dumps(meta, ensure_ascii=False), encoding="utf-8"
        )
        return meta

    def get_upload(self, upload_id: str) -> tuple[dict[str, Any], bytes] | None:
        if not _UPLOAD_ID_RE.match(upload_id or ""):
            return None
        meta_path = self._uploads_dir / f"{upload_id}.json"
        bin_path = self._uploads_dir / f"{upload_id}.bin"
        if not meta_path.is_file() or not bin_path.is_file():
            return None
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            data = bin_path.read_bytes()
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(meta, dict):
            return None
        return meta, data

    # --- session CRUD --------------------------------------------------

    def list_sessions(self) -> list[dict[str, Any]]:
        self._sync_external_db_changes()
        with self._lock:
            records = list(self._sessions.values())
        records.sort(key=lambda s: s.updated_at, reverse=True)
        return [r.to_dict() for r in records]

    def get_session(self, session_id: str) -> SessionRecord | None:
        self._sync_external_db_changes()
        with self._lock:
            return self._sessions.get(session_id)

    def create_session(self, title: str = "Phiên mới") -> SessionRecord:
        raw_settings = self.settings_store.get_raw()["settings"]
        max_iters = int(raw_settings.get("maxIterations") or 20)
        rec = SessionRecord(
            id=_uid("s"),
            title=title.strip() or "Phiên mới",
            max_iterations=max_iters,
            diffs=get_git_diffs(self.config.workspace_root),
        )
        with self._lock:
            self._sessions[rec.id] = rec
        self._persist_sessions()
        return rec

    def update_session(
        self,
        session_id: str,
        *,
        title: str | None = None,
        plan: list[dict[str, str]] | None = None,
    ) -> SessionRecord | None:
        rec = self.get_session(session_id)
        if rec is None:
            return None
        if title is not None and title.strip():
            rec.title = title.strip()
        if plan is not None:
            rec.plan = [
                {
                    "label": str(step.get("label") or "").strip(),
                    "status": str(step.get("status") or "todo"),
                }
                for step in plan
                if isinstance(step, dict) and str(step.get("label") or "").strip()
            ]
        rec.updated_at = _now_iso()
        self._persist_sessions()
        return rec

    def delete_session(self, session_id: str) -> bool:
        self.cancel_run(session_id)
        try:
            self._runtime_manager.cleanup_worktree(session_id)
        except Exception:  # noqa: BLE001 - best-effort cleanup
            pass
        with self._lock:
            existed = session_id in self._sessions
            if existed:
                del self._sessions[session_id]
        if existed:
            self._session_store.delete(session_id)
            deleted_refs = self._session_store.delete_session_checkpoints(session_id)
            self._cleanup_checkpoint_refs(deleted_refs)
            self._db_mtime_ns = self._session_store.db_mtime_ns()
        return existed

    # --- time-travel checkpoints (rewind / fork) -----------------------

    def list_checkpoints(self, session_id: str) -> list[dict[str, Any]]:
        """Return pre-turn checkpoints recorded for *session_id*."""
        return self._session_store.list_checkpoints(session_id)

    def rewind_session(
        self,
        session_id: str,
        checkpoint_id: str,
        *,
        restore_files: bool = True,
        mode: str = "rewind",
    ) -> dict[str, Any]:
        """Rewind a session in-place or fork a new session from *checkpoint_id*."""
        if session_id in self._active_runs:
            raise ValueError("Cannot rewind while an agent run is active")
        orig = self.get_session(session_id)
        if orig is None:
            raise KeyError(f"Session not found: {session_id}")
        cp = self._session_store.get_checkpoint(session_id, checkpoint_id)
        if cp is None:
            raise KeyError(f"Checkpoint not found: {checkpoint_id}")

        conv_raw = cp.get("conversation") or {}
        restored_conv = ConversationState(
            system_prompt=str(conv_raw.get("system_prompt") or "")
            if isinstance(conv_raw, dict)
            else ""
        )
        if isinstance(conv_raw, dict) and isinstance(conv_raw.get("messages"), list):
            restored_conv.messages = copy.deepcopy(
                [m for m in conv_raw["messages"] if isinstance(m, dict)]
            )
        restored_items = copy.deepcopy(cp["items"])
        active_root = (
            Path(orig.worktree_path)
            if orig.worktree_path and Path(orig.worktree_path).is_dir()
            else self.config.workspace_root
        )
        cp_fallback = self._state_dir / "checkpoints"
        restore_info: dict[str, Any] | None = None
        if restore_files and cp.get("treeSha"):
            restore_info = restore_workspace_tree(
                active_root,
                str(cp["treeSha"]),
                str(cp.get("snapshotKind") or "git_tree"),
                cp_fallback,
            )

        if mode == "fork":
            new_rec = SessionRecord(
                id=_uid("s"),
                title=f"{orig.title} (fork)",
                updated_at=_now_iso(),
                max_iterations=orig.max_iterations,
                items=restored_items,
                plan=copy.deepcopy(orig.plan),
                diffs=get_git_diffs(active_root),
                conversation=restored_conv,
            )
            with self._lock:
                self._sessions[new_rec.id] = new_rec
            self._persist_session(new_rec)
            return {
                "mode": "fork",
                "checkpointId": checkpoint_id,
                "session": new_rec.to_dict(),
                "restoredFiles": bool(restore_info),
                "filesRestored": restore_info,
            }

        orig.items = restored_items
        orig.conversation = restored_conv
        orig.diffs = get_git_diffs(active_root)
        orig.gate_status = "IDLE"
        orig.updated_at = _now_iso()
        deleted_refs = self._session_store.delete_checkpoints_after(
            session_id, int(cp["turnIndex"])
        )
        self._cleanup_checkpoint_refs(deleted_refs)
        self._persist_session(orig)
        return {
            "mode": "rewind",
            "checkpointId": checkpoint_id,
            "session": orig.to_dict(),
            "restoredFiles": bool(restore_info),
            "filesRestored": restore_info,
        }

    # --- audit log -----------------------------------------------------

    def get_audit_log(self, limit: int = 100) -> list[dict[str, Any]]:
        """Return up to *limit* newest JSONL audit records."""
        if not self._audit_path.is_file():
            return []
        entries: list[dict[str, Any]] = []
        try:
            lines = self._audit_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return []
        for raw in reversed(lines):
            raw = raw.strip()
            if not raw:
                continue
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                entries.append(obj)
                if len(entries) >= limit:
                    break
        return entries

    def clear_audit_log(self) -> dict[str, Any]:
        """Clear the persisted JSONL audit log."""
        try:
            self._audit_path.unlink(missing_ok=True)
        except OSError:
            pass
        return {"ok": True, "count": 0}

    # --- skills (SKILL.md + zip vetting) -------------------------------

    def _load_skill_registry(self, workspace_root: Path | None = None) -> SkillRegistry:
        reg = SkillRegistry()
        ws_skills = (workspace_root or self.config.workspace_root) / "skills"
        if ws_skills.is_dir():
            try:
                reg.load_from(FileSystemSkillLoader(ws_skills))
            except Exception as exc:  # noqa: BLE001 - fail-soft on bad local skill dir
                logger.warning("Failed to scan workspace skills %s: %s", ws_skills, exc)
        if self._skills_dir.is_dir():
            try:
                reg.load_from(FileSystemSkillLoader(self._skills_dir))
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed to scan persisted skills %s: %s", self._skills_dir, exc)
        return reg

    def list_skills(self) -> list[dict[str, Any]]:
        reg = self._load_skill_registry()
        items = [
            {
                "name": s.name,
                "description": s.description,
                "source": s.source,
                "type": s.type,
                "removable": (self._skills_dir / s.name).is_dir(),
            }
            for s in reg.list_skills()
        ]
        items.sort(key=lambda x: str(x["name"]))
        return items

    def install_skill_zip(self, filename: str, content_b64: str) -> dict[str, Any]:
        raw_b64 = (content_b64 or "").strip()
        if raw_b64.startswith("data:") and ";base64," in raw_b64:
            _, raw_b64 = raw_b64.split(";base64,", 1)
        try:
            data = base64.b64decode(raw_b64, validate=True)
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"Invalid base64 zip payload: {exc}") from exc
        if not data:
            raise ValueError("Uploaded skill zip is empty")
        if len(data) > self.config.max_upload_bytes:
            raise ValueError(
                f"Skill zip exceeds limit ({len(data)} > {self.config.max_upload_bytes} bytes)"
            )
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tf:
                tf.write(data)
                tmp_path = Path(tf.name)
            self._skills_dir.mkdir(parents=True, exist_ok=True)
            reg = self._load_skill_registry()
            accepted = add_skill_from_zip(
                reg,
                tmp_path,
                persist_dir=self._skills_dir,
                raise_on_critical=True,
            )
            if not accepted:
                raise ValueError("No valid SKILL.md found in zip archive")
            return {
                "installed": [s.name for s in accepted],
                "skills": self.list_skills(),
            }
        except (SkillVetError, ZipSkillError, SkillParseError, OSError) as exc:
            raise ValueError(f"Skill vetting/import failed: {exc}") from exc
        finally:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def delete_skill(self, name: str) -> bool:
        clean = (name or "").strip()
        if not _SKILL_NAME_RE.match(clean):
            return False
        base = self._skills_dir.resolve()
        target = (self._skills_dir / clean).resolve()
        if base not in target.parents or not target.is_dir():
            return False
        shutil.rmtree(target)
        return True

    # --- workspace switching -------------------------------------------

    def switch_workspace(self, target_path: str) -> dict[str, Any]:
        if self._active_runs:
            raise ValueError("Cannot switch workspace while an agent run is active")
        candidate = Path(target_path).expanduser().resolve()
        allowed = self.config.list_allowed_workspaces()
        if candidate not in allowed:
            raise PathTraversalError(f"Workspace {target_path!r} is not in allowed workspaces")
        self.config.workspace_root = candidate
        if not getattr(self.config, "_explicit_state_dir", False):
            new_state = candidate / ".gow"
            self.config.state_dir = new_state
            self._state_dir = new_state
            self._sessions_path = new_state / "sessions.json"
            self._session_store = SqliteSessionStore(new_state / "sessions.db")
            self._uploads_dir = new_state / "uploads"
            self._screenshots_dir = new_state / "screenshots"
            self._memory_path = new_state / "memory.json"
            self._audit_path = new_state / "audit.jsonl"
            self._skills_dir = new_state / "skills"
            self._memory = None
            self.settings_store = SettingsStore(new_state / "settings.json")
            self._runtime_manager = RuntimeManager(candidate, new_state)
            self._lsp_manager.close_all()
            self._lsp_manager = LSPManager(
                candidate, allow_spawn=self.config.allow_terminal
            )
            self._semantic_index = SemanticCodeIndex(
                candidate, db_path=new_state / "code_index.db"
            )
            self._background_jobs = BackgroundJobManager(
                workspace_root=candidate,
                db_path=new_state / "jobs.db",
                runner=self._execute_background_job,
                max_concurrent=self.config.max_background_jobs,
            )
            with self._lock:
                self._sessions.clear()
            self._load_sessions()
            if not self._sessions:
                self.create_session(title="Phiên mới")
        else:
            self._runtime_manager = RuntimeManager(candidate, self._state_dir)
            self._lsp_manager.close_all()
            self._lsp_manager = LSPManager(
                candidate, allow_spawn=self.config.allow_terminal
            )
            self._semantic_index = SemanticCodeIndex(
                candidate, db_path=self._state_dir / "code_index.db"
            )
            self._background_jobs = BackgroundJobManager(
                workspace_root=candidate,
                db_path=self._state_dir / "jobs.db",
                runner=self._execute_background_job,
                max_concurrent=self.config.max_background_jobs,
            )
        return get_workspace_info(candidate)

    # --- LSP, semantic search, hooks, analytics & jobs -----------------

    def semantic_search(
        self, query: str, *, top_k: int = 8, path_prefix: str = ""
    ) -> dict[str, Any]:
        hits = self._semantic_index.search(
            query, top_k=top_k, path_prefix=path_prefix
        )
        return {"query": query, "count": len(hits), "results": hits}

    def reindex_semantic_search(self, *, force: bool = False) -> dict[str, Any]:
        stats = self._semantic_index.reindex(force=force)
        return {"ok": True, **stats}

    def get_repo_hooks(self) -> list[dict[str, Any]]:
        return [h.to_dict() for h in load_repo_hooks(self.config.workspace_root)]

    def update_repo_hooks(self, hooks_payload: list[dict[str, Any]]) -> list[dict[str, Any]]:
        saved = save_repo_hooks(self.config.workspace_root, hooks_payload)
        return [h.to_dict() for h in saved]

    def get_analytics(self) -> dict[str, Any]:
        self._sync_external_db_changes()
        with self._lock:
            sessions_full = [rec.to_dict() for rec in self._sessions.values()]
        return compute_workspace_analytics(sessions_full)

    def export_session(self, session_id: str, *, fmt: str = "markdown") -> tuple[str, str, str]:
        """Return ``(content, media_type, filename)`` for markdown/html/json export."""
        rec = self.get_session(session_id)
        if rec is None:
            raise KeyError(f"Session {session_id!r} not found")
        detail = rec.to_dict()
        safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", session_id)[:40] or "session"
        norm = (fmt or "markdown").strip().lower()
        if norm in ("html", "replay"):
            return (
                export_session_html_replay(detail),
                "text/html; charset=utf-8",
                f"gow-replay-{safe_id}.html",
            )
        if norm == "json":
            return (
                json.dumps(detail, ensure_ascii=False, indent=2) + "\n",
                "application/json; charset=utf-8",
                f"gow-session-{safe_id}.json",
            )
        return (
            export_session_markdown(detail),
            "text/markdown; charset=utf-8",
            f"gow-session-{safe_id}.md",
        )

    async def _execute_background_job(
        self, job: dict[str, Any], run_dir: Path
    ) -> dict[str, Any]:
        """Autonomous runner invoked by :class:`BackgroundJobManager`."""
        sess = self.create_session(title=f"[BG] {job['title'][:48]}")
        sid = sess.id
        final_chunks: list[str] = []
        async for chunk in self.stream_prompt(
            sid,
            prompt=str(job["prompt"]),
            mode=str(job.get("mode") or "build"),
            policy="auto",
        ):
            if chunk.startswith("data: "):
                try:
                    ev = json.loads(chunk[6:])
                    if ev.get("type") == "agent.completed":
                        final_chunks.append(str(ev.get("payload", {}).get("text") or ""))
                except json.JSONDecodeError:
                    pass
        rec = self.get_session(sid)
        summary = final_chunks[-1] if final_chunks else "Background job finished."
        return {
            "sessionId": sid,
            "summary": summary,
            "tokens": int(rec.tokens if rec is not None else 0),
            "costUsd": float(rec.cost if rec is not None else 0.0),
            "runDir": str(run_dir),
        }

    def list_background_jobs(self) -> list[dict[str, Any]]:
        return self._background_jobs.list_jobs()

    def get_background_job(self, job_id: str) -> dict[str, Any] | None:
        return self._background_jobs.get_job(job_id)

    def enqueue_background_job(
        self,
        *,
        prompt: str,
        title: str = "",
        mode: str = "build",
        use_worktree: bool = True,
        auto_pr: bool = False,
        start_immediately: bool = True,
    ) -> dict[str, Any]:
        return self._background_jobs.enqueue(
            prompt=prompt,
            title=title,
            mode=mode,
            use_worktree=use_worktree,
            auto_pr=auto_pr,
            start_immediately=start_immediately,
        )

    def cancel_background_job(self, job_id: str) -> dict[str, Any] | None:
        return self._background_jobs.cancel_job(job_id)

    def delete_background_job(self, job_id: str) -> bool:
        return self._background_jobs.delete_job(job_id)

    async def review_pr(
        self,
        *,
        base: str = "HEAD~1",
        pr_number: int | None = None,
        diff_text: str | None = None,
        post_comment: bool = False,
        use_llm: bool = True,
    ) -> dict[str, Any]:
        async def _llm_review(review_prompt: str) -> str:
            llm, _model, _demo, _k, _b = self._build_llm(review_prompt, "review", None)
            if isinstance(llm, AsyncLLMClient):
                resp = await llm.chat([{"role": "user", "content": review_prompt}])
            else:
                resp = await asyncio.to_thread(
                    llm.chat, [{"role": "user", "content": review_prompt}]
                )
            return str(resp.content or "")

        return await review_pull_request(
            self.config.workspace_root,
            base=base,
            pr_number=pr_number,
            diff_text=diff_text,
            post_comment=post_comment,
            llm_reviewer=_llm_review if use_llm else None,
        )

    async def fix_ci(
        self,
        *,
        log_text: str,
        run_agent: bool = True,
    ) -> dict[str, Any]:
        prompt, summary = build_ci_fix_prompt(log_text)
        if not run_agent:
            return {"summary": summary, "prompt": prompt, "ran": False}
        sess = self.create_session(title="[CI] Auto-Fix")
        sid = sess.id
        final_text = ""
        async for chunk in self.stream_prompt(
            sid, prompt=prompt, mode="build", policy="auto"
        ):
            if chunk.startswith("data: "):
                try:
                    ev = json.loads(chunk[6:])
                    if ev.get("type") == "agent.completed":
                        final_text = str(ev.get("payload", {}).get("text") or "")
                except json.JSONDecodeError:
                    pass
        return {
            "sessionId": sid,
            "summary": summary,
            "result": final_text,
            "ran": True,
        }

    def lsp_status(self) -> dict[str, Any]:
        return self._lsp_manager.status()

    def lsp_query(
        self,
        action: str,
        path: str = "",
        *,
        line: int | None = None,
        character: int | None = None,
        symbol: str = "",
    ) -> dict[str, Any]:
        return self._lsp_manager.query(
            action,
            path,
            line=line,
            character=character,
            symbol=symbol,
        )

    def get_screenshot_path(self, filename: str) -> Path | None:
        if not _SCREENSHOT_NAME_RE.match(filename or ""):
            return None
        candidate = (self._screenshots_dir / filename).resolve()
        try:
            candidate.relative_to(self._screenshots_dir.resolve())
        except ValueError:
            return None
        return candidate if candidate.is_file() else None

    # --- worktree actions ----------------------------------------------

    def merge_session_worktree(
        self, session_id: str, *, delete_after: bool = False
    ) -> dict[str, Any]:
        git_env = self.settings_store.get_git_env()
        result = self._runtime_manager.merge_worktree(
            session_id,
            delete_after=delete_after,
            env=git_env or None,
        )
        rec = self.get_session(session_id)
        if rec is not None:
            if delete_after:
                rec.worktree_branch = None
                rec.worktree_path = None
                rec.runtime_mode = "local"
            rec.diffs = get_git_diffs(self.config.workspace_root)
            rec.updated_at = _now_iso()
            self._persist_sessions()
        return result

    def cleanup_session_worktree(self, session_id: str) -> dict[str, Any]:
        result = self._runtime_manager.cleanup_worktree(session_id)
        rec = self.get_session(session_id)
        if rec is not None:
            rec.worktree_branch = None
            rec.worktree_path = None
            rec.runtime_mode = "local"
            rec.updated_at = _now_iso()
            self._persist_sessions()
        return result

    # --- auto title generation -----------------------------------------

    async def _maybe_generate_title(
        self,
        rec: SessionRecord,
        prompt: str,
        settings: dict[str, Any],
        *,
        is_demo: bool,
    ) -> str | None:
        if is_demo:
            return None
        user_count = sum(1 for it in rec.items if it.get("kind") == "user")
        if user_count != 1:
            return None
        tm = str(settings.get("titleModel") or "auto").strip()
        if not tm or tm == "auto":
            t_model, t_key, t_base = self.settings_store.resolve_llm_config()
        else:
            t_model, t_key, t_base = self.settings_store.resolve_llm_config_for_model(tm)

        client: AsyncLLMClient | LLMClient
        if self._llm_factory is not None:
            client = self._llm_factory(t_model, t_key, t_base)
        else:
            has_credentials = bool(t_key or t_model.startswith("ollama/") or t_base)
            if not (has_credentials and _litellm_available()):
                return None
            from kinetic_sdk.llm import AsyncLiteLLMClient

            client = AsyncLiteLLMClient(
                model=t_model, api_key=t_key, api_base=t_base, timeout=10.0
            )

        title_prompt = (
            "Generate a short 3-6 word title (no quotes, same language as user) "
            "for this request:\n"
            + prompt[:400]
        )
        try:
            if isinstance(client, AsyncLLMClient):
                resp = await asyncio.wait_for(
                    client.chat([{"role": "user", "content": title_prompt}], max_tokens=24),
                    timeout=8.0,
                )
            else:
                resp = await asyncio.wait_for(
                    asyncio.to_thread(
                        client.chat,
                        [{"role": "user", "content": title_prompt}],
                        None,
                        None,
                        max_tokens=24,
                    ),
                    timeout=8.0,
                )
            raw_title = (resp.content or "").strip()
            first_line = raw_title.splitlines()[0].strip() if raw_title else ""
            cleaned = first_line.strip(" \"'`.,:;!?")
            if not cleaned:
                return None
            if len(cleaned) > 60:
                cleaned = cleaned[:57].rstrip() + "…"
            rec.title = cleaned
            return cleaned
        except Exception:  # noqa: BLE001 - title generation must never fail a run
            return None

    def _build_context_manager(
        self,
        raw_bundle: dict[str, Any],
        *,
        resolved_model: str,
        api_key: str | None,
        api_base: str | None,
        is_demo: bool,
        event_bus: EventBus | None = None,
    ) -> ContextManager:
        settings = raw_bundle["settings"]
        if not settings.get("condenserEnabled", True):
            return NoopContextManager()
        kind = str(settings.get("condenserKind") or "llm_summarizing").strip()
        if kind == "no_op":
            return NoopContextManager()
        try:
            keep_last = max(1, int(settings.get("keepFirstEvents") or 2))
        except (TypeError, ValueError):
            keep_last = 2
        has_credentials = bool(api_key or resolved_model.startswith("ollama/") or api_base)
        if kind == "llm_summarizing" and not is_demo and has_credentials and _litellm_available():
            from kinetic_sdk.llm import LiteLLMClient

            sync_client = LiteLLMClient(
                model=resolved_model,
                api_key=api_key,
                api_base=api_base,
            )
            return SummarizingContextManager(
                keep_last_tool_results=keep_last,
                summarizer_client=sync_client,
                event_bus=event_bus,
            )
        return SimpleTruncateContextManager(keep_last_tool_results=keep_last)

    def compact_session(self, session_id: str) -> dict[str, Any] | None:
        rec = self.get_session(session_id)
        if rec is None:
            return None
        raw_bundle = self.settings_store.get_raw()
        resolved_model, api_key, api_base = self.settings_store.resolve_llm_config()
        is_demo = not self.is_live_llm_configured()
        ctx_mgr = self._build_context_manager(
            raw_bundle,
            resolved_model=resolved_model,
            api_key=api_key,
            api_base=api_base,
            is_demo=is_demo,
        )
        before_msgs = len(rec.conversation.messages)
        before_tokens = rec.tokens
        if isinstance(ctx_mgr, NoopContextManager):
            ctx_mgr = SimpleTruncateContextManager(keep_last_tool_results=2)
        rec.conversation = ctx_mgr.compact(rec.conversation)
        after_msgs = len(rec.conversation.messages)
        if before_msgs > 0 and after_msgs < before_msgs:
            rec.tokens = max(0, int(before_tokens * (after_msgs / before_msgs)))
        elif before_tokens:
            rec.tokens = before_tokens
        compaction_kind = type(ctx_mgr).__name__
        rec.items.append(
            {
                "id": _uid("sys"),
                "kind": "system",
                "text": (
                    f"Đã nén context ({compaction_kind}): {before_msgs} → {after_msgs} tin nhắn "
                    f"({before_tokens:,} → {rec.tokens:,} tokens)."
                ),
            }
        )
        rec.events.append(
            {
                "ts": _now_ts(),
                "type": "context.compacted",
                "payload": {
                    "manager": compaction_kind,
                    "beforeMessages": before_msgs,
                    "afterMessages": after_msgs,
                    "beforeTokens": before_tokens,
                    "afterTokens": rec.tokens,
                },
            }
        )
        rec.updated_at = _now_iso()
        self._persist_sessions()
        return rec.to_dict()

    # --- run control ---------------------------------------------------

    def resolve_approval(self, session_id: str, approval_id: str, decision: str) -> bool:
        run = self._active_runs.get(session_id)
        if run is None:
            return False
        pending = run.approvals.get(approval_id)
        if pending is None or pending.future.done():
            return False
        pending.future.set_result(decision == "approved")
        return True

    def cancel_run(self, session_id: str) -> bool:
        run = self._active_runs.get(session_id)
        if run is None:
            return False
        run.agent.cancel()
        for pending in list(run.approvals.values()):
            if not pending.future.done():
                pending.future.set_result(False)
        if run.task is not None and not run.task.done():
            run.task.cancel()
        return True

    def is_live_llm_configured(self) -> bool:
        if self._llm_factory is not None:
            return True
        model, api_key, api_base = self.settings_store.resolve_llm_config()
        if not _litellm_available():
            return False
        return bool(api_key or model.startswith("ollama/") or api_base)

    async def test_llm_connection(self, override: dict[str, Any] | None = None) -> dict[str, Any]:
        """Probe LLM connectivity using saved settings (optionally overlaid with UI draft)."""
        draft_settings = override.get("settings") if isinstance(override, dict) and isinstance(override.get("settings"), dict) else override
        model_override = override.get("model") if isinstance(override, dict) and isinstance(override.get("model"), str) else None
        model, api_key, api_base = self.settings_store.resolve_llm_config(
            model_override,
            settings_override=draft_settings if isinstance(draft_settings, dict) else None,
        )
        if api_base:
            url_err = validate_remote_http_url(
                api_base, block_private_ips=self.config.block_private_urls
            )
            if url_err is not None:
                return {"ok": False, "model": model, "error": f"Blocked baseUrl: {url_err}"}
        started = time.perf_counter()
        if self._llm_factory is not None:
            client = self._llm_factory(model, api_key, api_base)
        else:
            if not _litellm_available():
                return {
                    "ok": False,
                    "model": model,
                    "error": "Chưa cài litellm (pip install 'kinetic-agent-core[llm,server]').",
                }
            if not (api_key or model.startswith("ollama/") or api_base):
                return {
                    "ok": False,
                    "model": model,
                    "error": "Chưa có API Key hoặc Base URL cho provider này.",
                }
            from kinetic_sdk.llm import AsyncLiteLLMClient

            client = AsyncLiteLLMClient(model=model, api_key=api_key, api_base=api_base, timeout=15.0)
        try:
            if isinstance(client, AsyncLLMClient):
                resp = await asyncio.wait_for(
                    client.chat([{"role": "user", "content": "Reply with OK."}], max_tokens=8),
                    timeout=15.0,
                )
            else:
                resp = await asyncio.wait_for(
                    asyncio.to_thread(
                        client.chat,
                        [{"role": "user", "content": "Reply with OK."}],
                        None,
                        None,
                        max_tokens=8,
                    ),
                    timeout=15.0,
                )
            latency_ms = max(1, int((time.perf_counter() - started) * 1000))
            return {
                "ok": True,
                "model": model,
                "reply": (resp.content or "OK")[:80],
                "latencyMs": latency_ms,
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "ok": False,
                "model": model,
                "error": redact_secrets(f"{type(exc).__name__}: {exc}"),
            }

    # --- LLM + Agent factory -------------------------------------------

    def _build_llm(
        self,
        prompt: str,
        mode: str,
        model_override: str | None,
        *,
        on_fallback: Callable[[dict[str, Any]], None] | None = None,
    ) -> tuple[AsyncLLMClient | LLMClient, str, bool, str | None, str | None]:
        model, api_key, api_base = self.settings_store.resolve_llm_config(model_override)
        if api_base:
            url_err = validate_remote_http_url(
                api_base, block_private_ips=self.config.block_private_urls
            )
            if url_err is not None:
                raise ValueError(f"Blocked LLM baseUrl: {url_err}")

        settings = self.settings_store.get_raw().get("settings", {})
        enable_fb = bool(settings.get("enableFallbackChain", True))
        raw_fb = str(settings.get("fallbackModels") or "").strip()
        fb_models = [m.strip() for m in raw_fb.split(",") if m.strip() and m.strip() != model]
        try:
            max_retries = max(0, min(5, int(settings.get("retryMaxAttempts", 1))))
        except (TypeError, ValueError):
            max_retries = 1

        if self._llm_factory is not None:
            primary = self._llm_factory(model, api_key, api_base)
            if enable_fb and fb_models and isinstance(primary, AsyncLLMClient):
                chain: list[tuple[str, AsyncLLMClient]] = [(model, primary)]
                for fb_m in fb_models[:4]:
                    fm, fk, fb = self.settings_store.resolve_llm_config_for_model(fb_m)
                    cand = self._llm_factory(fm, fk, fb)
                    if isinstance(cand, AsyncLLMClient):
                        chain.append((fm, cand))
                if len(chain) > 1:
                    return (
                        AsyncFallbackLLMClient(
                            chain,
                            max_retries_per_model=max_retries,
                            on_fallback=on_fallback,
                        ),
                        model,
                        False,
                        api_key,
                        api_base,
                    )
            return primary, model, False, api_key, api_base

        has_credentials = bool(api_key or model.startswith("ollama/") or api_base)
        if has_credentials and _litellm_available():
            from kinetic_sdk.llm import AsyncLiteLLMClient

            prompt_cache = bool(settings.get("promptCaching", True))
            primary_client: AsyncLLMClient = AsyncLiteLLMClient(
                model=model,
                api_key=api_key,
                api_base=api_base,
                prompt_cache=prompt_cache,
            )
            if enable_fb and fb_models:
                chain = [(model, primary_client)]
                for fb_m in fb_models[:4]:
                    fm, fk, fb = self.settings_store.resolve_llm_config_for_model(fb_m)
                    if fk or fm.startswith("ollama/") or fb:
                        chain.append(
                            (
                                fm,
                                AsyncLiteLLMClient(
                                    model=fm,
                                    api_key=fk,
                                    api_base=fb,
                                    prompt_cache=prompt_cache,
                                ),
                            )
                        )
                if len(chain) > 1:
                    primary_client = AsyncFallbackLLMClient(
                        chain,
                        max_retries_per_model=max_retries,
                        on_fallback=on_fallback,
                    )
            return (
                primary_client,
                model,
                False,
                api_key,
                api_base,
            )

        if self.config.allow_mock_fallback:
            return (
                _build_demo_mock_llm(prompt, mode, self.config.workspace_root),
                model,
                True,
                api_key,
                api_base,
            )

        raise RuntimeError(
            "Chưa cấu hình API Key hoặc chưa cài litellm (pip install 'kinetic-agent-core[llm,server]')."
        )

    def _build_subagent_llm_factory(
        self, *, is_demo: bool
    ) -> Callable[[str], AsyncLLMClient | LLMClient]:
        def _factory(sub_model: str) -> AsyncLLMClient | LLMClient:
            m, k, b = self.settings_store.resolve_llm_config_for_model(sub_model)
            if self._llm_factory is not None:
                return self._llm_factory(m, k, b)
            has_credentials = bool(k or m.startswith("ollama/") or b)
            if not is_demo and has_credentials and _litellm_available():
                from kinetic_sdk.llm import AsyncLiteLLMClient

                prompt_cache = bool(
                    self.settings_store.get_raw().get("settings", {}).get("promptCaching", True)
                )
                return AsyncLiteLLMClient(
                    model=m, api_key=k, api_base=b, prompt_cache=prompt_cache
                )
            return MockLLMClient(
                [text_response(f"[Demo Subagent `{sub_model}`] Đã hoàn tất tác vụ ủy quyền.")]
            )

        return _factory

    def _build_tools(
        self,
        *,
        mode: str,
        raw_bundle: dict[str, Any],
        is_demo: bool = False,
        memory_provider: JsonFileMemory | None = None,
        extra_tools: list[Tool] | None = None,
        workspace_root: Path | None = None,
        docker_image: str | None = None,
        docker_cpu: float | None = None,
        docker_mem: str | None = None,
    ) -> tuple[list[Tool], set[str]]:
        ws = LocalWorkspace(workspace_root or self.config.workspace_root)
        secret_map = self.settings_store.get_secret_map()
        secret_registry = SecretRegistry(
            ([DictSecretProvider(secret_map)] if secret_map else []) + [EnvSecretProvider()]
        )
        runtime_env = self.settings_store.get_runtime_env()

        ws_root_path = Path(ws.root_path).resolve()
        lsp_mgr = (
            self._lsp_manager
            if ws_root_path == self.config.workspace_root.resolve()
            else LSPManager(ws_root_path, allow_spawn=self.config.allow_terminal)
        )
        tools: list[Tool] = [
            FileTool(ws),
            GlobTool(ws),
            GrepTool(ws),
            LSPTool(lsp_mgr),
            GitTool(workdir=ws.root_path, secrets=secret_registry),
        ]
        if bool(raw_bundle.get("settings", {}).get("semanticSearchEnabled", True)):
            sem_idx = (
                self._semantic_index
                if ws_root_path == self.config.workspace_root.resolve()
                else SemanticCodeIndex(ws_root_path, db_path=ws_root_path / ".gow" / "code_index.db")
            )
            tools.append(SemanticSearchTool(sem_idx))
        if memory_provider is not None:
            tools.append(MemoryTool(memory_provider))
        if mode == "build":
            tools.append(ApplyPatchTool(ws))
            if self.config.allow_terminal:
                tools.append(
                    TerminalTool(
                        ws.root_path,
                        image=docker_image,
                        timeout_seconds=self.config.terminal_timeout_seconds,
                        env=runtime_env or None,
                        cpu_limit=docker_cpu if docker_image else None,
                        memory_limit=docker_mem if docker_image else None,
                        pids_limit=256 if docker_image else None,
                    )
                )

        tools.append(WebFetchTool())
        tools.append(
            BrowserVerifyTool(
                self._screenshots_dir,
                allow_localhost=True,
                block_private_ips=self.config.block_private_urls,
            )
        )

        settings = raw_bundle["settings"]
        if settings.get("subagentsEnabled", True):
            specs = self._load_subagent_specs(raw_bundle, ws_root_path)
            if specs:
                max_calls = max(5, int(settings.get("subagentMaxToolCalls") or 60))
                max_cost: float | None = None
                raw_sa_cost = str(settings.get("subagentMaxCostUsd") or "").strip()
                if raw_sa_cost:
                    try:
                        parsed_cost = float(raw_sa_cost)
                        if parsed_cost > 0:
                            max_cost = parsed_cost
                    except ValueError:
                        pass
                sa_timeout: float | None = None
                raw_sa_timeout = settings.get("subagentTimeoutSeconds")
                if raw_sa_timeout is not None and str(raw_sa_timeout).strip():
                    try:
                        parsed_to = float(raw_sa_timeout)
                        if parsed_to > 0:
                            sa_timeout = parsed_to
                    except (TypeError, ValueError):
                        pass
                spawn_budget = SpawnBudget(
                    max_total_tool_calls=max_calls,
                    max_total_cost_usd=max_cost,
                )
                sub_factory = self._build_subagent_llm_factory(is_demo=is_demo)
                tools.append(
                    AsyncDelegateTool(
                        subagents=specs,
                        budget=spawn_budget,
                        llm_factory=sub_factory,
                        timeout=sa_timeout,
                    )
                )
                tools.append(
                    AsyncDelegateBatchTool(
                        subagents=specs,
                        budget=spawn_budget,
                        llm_factory=sub_factory,
                        timeout=sa_timeout,
                    )
                )

        if extra_tools:
            tools.extend(extra_tools)

        return tools, {t.name for t in tools}

    @staticmethod
    def _parse_tools_allowlist(raw_tools: Any) -> tuple[str, ...]:
        return parse_tools_allowlist(raw_tools)

    def _load_subagent_specs(
        self, raw_bundle: dict[str, Any], workspace_root: Path
    ) -> list[SubagentSpec]:
        """Merge Settings subagents with ``.gow/agents/*.md`` repo profiles."""
        return load_merged_subagent_specs(raw_bundle, workspace_root)

    def list_subagent_profiles(self) -> list[dict[str, Any]]:
        """Return merged subagent profiles (settings + ``.gow/agents/*.md``) for UI/API."""
        return serialize_subagent_profiles(
            self.settings_store.get_raw(), self.config.workspace_root
        )

    def _build_system_prompt(
        self,
        mode: str,
        files: list[str],
        *,
        workspace_root: Path | None = None,
        include_repo_map: bool = True,
    ) -> str:
        ws_root = workspace_root or self.config.workspace_root
        base = (
            f"You are Gow (Kinetic Agent SDK), an expert software engineering assistant "
            f"operating inside workspace '{ws_root.name}'. "
            "Be concise, accurate, and inspect real files before making changes."
        )
        if mode == "plan":
            base += (
                "\nCurrent mode: PLAN. Do not modify files; analyze the codebase and propose a "
                "clear, actionable numbered Markdown checklist (`1. ...`, `2. ...`) so the user "
                "can edit and approve the steps before execution."
            )
        elif mode == "review":
            base += "\nCurrent mode: REVIEW. Inspect code and report bugs, risks, and concrete suggestions without editing."
        if files:
            base += "\nAttached workspace files for context: " + ", ".join(files)
        for doc_name in ("GOW.md", "AGENTS.md", "CLAUDE.md"):
            doc_path = ws_root / doc_name
            if doc_path.is_file():
                try:
                    excerpt = doc_path.read_text(encoding="utf-8", errors="replace")[:3000].strip()
                    if excerpt:
                        base += f"\n\nRepository instructions ({doc_name} excerpt):\n{excerpt}"
                except OSError:
                    pass
                break
        if include_repo_map:
            try:
                repo_map = build_repo_map(ws_root, max_chars=2400)
                map_text = str(repo_map.get("text") or "").strip()
                if map_text:
                    base += f"\n\n# Repository Map (AST)\n{map_text}"
            except Exception:  # noqa: BLE001 - best effort context
                pass
        return base

    def _build_prompt_with_attachments(
        self,
        prompt: str,
        files: list[str],
        uploads: list[str],
    ) -> tuple[str, list[tuple[str, str]]]:
        """Return ``(composed_text, image_attachments[(media_type, base64)])``."""
        snippets: list[str] = []
        images: list[tuple[str, str]] = []

        for rel in files[:6]:
            if " (" in rel and rel.endswith("KB)"):
                continue
            try:
                info = read_workspace_file(self.config.workspace_root, rel)
                if not info["binary"]:
                    body = str(info["content"])[:6000]
                    snippets.append(f"--- @{rel} ---\n{body}")
            except Exception:
                continue

        for upload_id in uploads[:6]:
            loaded = self.get_upload(upload_id)
            if loaded is None:
                continue
            meta, raw_bytes = loaded
            fname = str(meta.get("filename") or upload_id)
            media = str(meta.get("mediaType") or "application/octet-stream")
            if meta.get("isImage") and media in IMAGE_MEDIA_TYPES:
                images.append((media, base64.b64encode(raw_bytes).decode("ascii")))
            else:
                try:
                    decoded = raw_bytes[:12_000].decode("utf-8", errors="replace")
                    snippets.append(f"--- uploaded: {fname} ---\n{decoded}")
                except Exception:
                    continue

        full_text = prompt
        if snippets:
            full_text = prompt + "\n\nAttached file context:\n" + "\n\n".join(snippets)
        return full_text, images

    # --- SSE execution stream ------------------------------------------

    async def stream_prompt(
        self,
        session_id: str,
        *,
        prompt: str,
        mode: str = "build",
        model: str | None = None,
        policy: str | None = None,
        files: list[str] | None = None,
        uploads: list[str] | None = None,
        approved_plan: dict[str, Any] | None = None,
    ) -> AsyncIterator[str]:
        """Run one agent turn and yield Server-Sent Events (``data: {...}\\n\\n``)."""
        rec = self.get_session(session_id)
        if rec is None:
            rec = self.create_session(title=prompt[:36] or "Phiên mới")
            session_id = rec.id

        if session_id in self._active_runs:
            err_frame = {"type": "agent.error", "payload": {"error": "Session is already running"}}
            yield f"data: {json.dumps(err_frame, ensure_ascii=False)}\n\n"
            return

        attached = list(files or [])
        raw_bundle = self.settings_store.get_raw()
        settings = raw_bundle["settings"]
        effective_policy = policy if policy in ("ask", "auto") else raw_bundle.get("policy", "ask")
        effective_mode = mode if mode in ("build", "plan", "review") else "build"
        streaming_enabled = bool(settings.get("streamingEnabled", True))

        active_plan_card: dict[str, Any] | None = None
        if isinstance(approved_plan, dict):
            raw_steps = approved_plan.get("steps") or []
            chosen = [
                str(st.get("label") or "").strip()
                for st in raw_steps
                if isinstance(st, dict) and st.get("checked", True) and str(st.get("label") or "").strip()
            ]
            if chosen:
                effective_mode = "build"
                rec.plan = [{"label": lbl, "status": "active" if i == 0 else "todo"} for i, lbl in enumerate(chosen)]
                plan_id = str(approved_plan.get("id") or "")
                for it in rec.items:
                    if it.get("kind") == "plan_card" and it.get("id") == plan_id:
                        it["status"] = "executing"
                        it["steps"] = [
                            {
                                "id": str(st.get("id") or _uid("st")),
                                "label": str(st.get("label") or "").strip(),
                                "checked": bool(st.get("checked", True)),
                                "status": "active" if st.get("checked", True) else "skipped",
                            }
                            for st in raw_steps
                            if isinstance(st, dict) and str(st.get("label") or "").strip()
                        ]
                        active_plan_card = it
                        break
                numbered = "\n".join(f"{i}. {lbl}" for i, lbl in enumerate(chosen, start=1))
                prompt = (
                    f"{prompt.strip()}\n\nExecute the following user-approved plan step by step:\n{numbered}"
                    if prompt.strip()
                    else f"Execute the following user-approved plan step by step:\n{numbered}"
                )

        pre_items = copy.deepcopy(rec.items)
        pre_conv = {
            "system_prompt": rec.conversation.system_prompt,
            "messages": copy.deepcopy(rec.conversation.messages),
        }
        turn_index = sum(1 for it in rec.items if it.get("kind") == "user")

        if not rec.items:
            rec.title = prompt[:36] + ("…" if len(prompt) > 36 else "")
        rec.updated_at = _now_iso()
        rec.max_iterations = int(settings.get("maxIterations") or 20)

        user_item: dict[str, Any] = {
            "id": _uid("u"),
            "kind": "user",
            "mode": effective_mode,
            "files": attached,
            "text": prompt,
        }
        rec.items.append(user_item)

        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

        def push(ev_type: str, payload: dict[str, Any]) -> None:
            frame = {"ts": _now_ts(), "type": ev_type, "payload": payload}
            rec.events.append(frame)
            queue.put_nowait(frame)

        try:
            llm, resolved_model, is_demo, resolved_key, resolved_base = self._build_llm(
                prompt,
                effective_mode,
                model,
                on_fallback=lambda info: push("agent.model_fallback", info),
            )
        except Exception as exc:
            push("agent.error", {"error": str(exc)})
            self._persist_sessions()
            while not queue.empty():
                item = queue.get_nowait()
                if item is not None:
                    yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
            return

        rt_ctx = await asyncio.to_thread(
            self._runtime_manager.prepare_for_session, session_id, settings
        )
        rec.runtime_mode = rt_ctx.mode
        rec.worktree_branch = rt_ctx.branch
        rec.worktree_path = str(rt_ctx.worktree_path) if rt_ctx.worktree_path else None
        active_ws_root = rt_ctx.workspace_root
        if rt_ctx.note:
            push(
                "runtime.ready",
                {
                    "mode": rt_ctx.mode,
                    "branch": rt_ctx.branch,
                    "note": rt_ctx.note,
                },
            )

        cp_id = _uid("cp")
        try:
            tree_sha, snap_kind = await asyncio.to_thread(
                capture_workspace_tree,
                active_ws_root,
                self._state_dir / "checkpoints",
                cp_id,
            )
            self._session_store.save_checkpoint(
                {
                    "id": cp_id,
                    "sessionId": session_id,
                    "turnIndex": turn_index,
                    "promptPreview": prompt[:120],
                    "createdAt": _now_iso(),
                    "treeSha": tree_sha,
                    "snapshotKind": snap_kind,
                    "workspacePath": str(active_ws_root),
                    "items": pre_items,
                    "conversation": pre_conv,
                }
            )
            pruned_refs = self._session_store.prune_session_checkpoints(
                session_id, keep_latest=40
            )
            if pruned_refs:
                self._cleanup_checkpoint_refs(pruned_refs)
            user_item["checkpointId"] = cp_id
        except Exception as exc:  # noqa: BLE001 - checkpoint is best-effort
            logger.warning("Failed to capture pre-turn checkpoint for %s: %s", session_id, exc)

        memory_provider = self._get_memory_provider()
        mcp_entries = raw_bundle.get("mcpServers", [])
        secret_map = self.settings_store.get_secret_map()
        mcp_registry, mcp_tools, mcp_scopes, mcp_reports = await asyncio.to_thread(
            self._mcp_manager.load_tools_for_run,
            mcp_entries if isinstance(mcp_entries, list) else [],
            secret_map,
            allow_stdio=self.config.allow_terminal,
            block_private_urls=self.config.block_private_urls,
        )
        if mcp_reports:
            push("mcp.loaded", {"servers": mcp_reports})

        tools, allowed_names = self._build_tools(
            mode=effective_mode,
            raw_bundle=raw_bundle,
            is_demo=is_demo,
            memory_provider=memory_provider,
            extra_tools=mcp_tools,
            workspace_root=active_ws_root,
            docker_image=rt_ctx.docker_image,
            docker_cpu=rt_ctx.docker_cpu,
            docker_mem=rt_ctx.docker_mem,
        )
        security_analyzer = str(settings.get("securityAnalyzer") or "llm_risk").strip().lower()
        perm_policy = WebServerPermissionPolicy(
            mode=effective_mode,
            policy=effective_policy,
            allowed_tools=allowed_names,
            mcp_tool_scopes=mcp_scopes,
            security_analyzer=security_analyzer,
        )

        # Configure optional TestGateVerifier for build mode with live LLM (requires allow_terminal)
        main_loop = asyncio.get_running_loop()
        live_gate_holder: dict[str, Any] = {"item": None, "attempt": 0}
        verifier: TestGateVerifier | None = None
        if (
            self.config.allow_terminal
            and not is_demo
            and effective_mode == "build"
            and settings.get("criticEnabled")
            and str(settings.get("criticCommands") or "").strip()
        ):
            raw_cmds = str(settings["criticCommands"])
            cmds = [
                part.strip()
                for line in raw_cmds.splitlines()
                for part in line.split("&&")
                if part.strip()
            ]
            if cmds:
                max_gate_retries = int(settings.get("maxVerificationRetries") or 2)
                max_attempts = max(1, max_gate_retries + 1)

                def _gate_cmd_start(idx: int, total: int, gate_cmd: Any) -> None:
                    def _apply() -> None:
                        if idx == 1 or live_gate_holder["item"] is None:
                            live_gate_holder["attempt"] += 1
                            tg_live: dict[str, Any] = {
                                "id": _uid("tg"),
                                "kind": "testgate",
                                "attempt": f"{live_gate_holder['attempt']}/{max_attempts}",
                                "status": "running",
                                "open": True,
                                "commands": [
                                    {
                                        "cmd": c,
                                        "status": "running" if i == 0 else "pending",
                                        "exit": None,
                                        "tail": "",
                                    }
                                    for i, c in enumerate(cmds)
                                ],
                            }
                            live_gate_holder["item"] = tg_live
                            rec.items.append(tg_live)
                            rec.gate_status = "RUNNING"
                            push("gate.started", {"item": tg_live})
                        else:
                            tg_live = live_gate_holder["item"]
                            if 0 <= idx - 1 < len(tg_live["commands"]):
                                tg_live["commands"][idx - 1]["status"] = "running"
                            push(
                                "gate.command_started",
                                {
                                    "id": tg_live["id"],
                                    "index": idx - 1,
                                    "cmd": gate_cmd.command,
                                },
                            )

                    main_loop.call_soon_threadsafe(_apply)

                def _gate_cmd_finish(idx: int, total: int, gate_cmd: Any, outcome: Any) -> None:
                    def _apply() -> None:
                        tg_live = live_gate_holder.get("item")
                        if tg_live is None:
                            return
                        cmd_status = "pass" if outcome.passed else "fail"
                        if 0 <= idx - 1 < len(tg_live["commands"]):
                            tg_live["commands"][idx - 1].update(
                                {
                                    "status": cmd_status,
                                    "exit": outcome.exit_code,
                                    "tail": outcome.output_tail,
                                }
                            )
                        done_all = (not outcome.passed) or idx == total
                        if done_all:
                            tg_live["status"] = "pass" if outcome.passed else "fail"
                            tg_live["open"] = not outcome.passed
                            rec.gate_status = "PASS" if outcome.passed else "FAIL"
                        push(
                            "gate.command_finished",
                            {
                                "id": tg_live["id"],
                                "index": idx - 1,
                                "cmd": gate_cmd.command,
                                "status": cmd_status,
                                "exit": outcome.exit_code,
                                "tail": outcome.output_tail,
                                "gateStatus": rec.gate_status if done_all else "RUNNING",
                                "done": done_all,
                            },
                        )

                    main_loop.call_soon_threadsafe(_apply)

                verifier = TestGateVerifier(
                    cmds,
                    root=str(active_ws_root),
                    on_command_start=_gate_cmd_start,
                    on_command_finish=_gate_cmd_finish,
                )

        # Optional RunBudget
        run_budget: RunBudget | None = None
        budget_str = str(settings.get("maxBudgetUsd") or "").strip()
        if budget_str:
            try:
                val = float(budget_str)
                if val > 0:
                    run_budget = RunBudget(max_total_cost_usd=val)
            except ValueError:
                pass

        rec.conversation.system_prompt = self._build_system_prompt(
            effective_mode,
            attached,
            workspace_root=active_ws_root,
            include_repo_map=bool(settings.get("repoMapEnabled", True)),
        )

        skill_registry = self._load_skill_registry(active_ws_root)
        loaded_skills = skill_registry.list_skills()

        event_bus = EventBus()
        hooks = HookRegistry()
        if loaded_skills:
            hooks.register(
                HookPoint.BEFORE_LLM_CALL,
                SkillActivationHook(loaded_skills, include_description=True),  # type: ignore[arg-type]
            )
        tool_items_by_name: dict[str, list[dict[str, Any]]] = {}
        last_delegate_task: list[str] = [""]
        root_agent_id_holder: list[str] = [""]
        run_id_to_agent_id: dict[str, str] = {}
        subagent_items_by_id: dict[str, dict[str, Any]] = {}
        child_tool_started: dict[tuple[str, str], float] = {}
        bg_notify_tasks: list[asyncio.Task[Any]] = []
        assistant_item: dict[str, Any] = {
            "id": _uid("a"),
            "kind": "assistant",
            "text": "",
            "streaming": True,
        }
        assistant_added = False
        run_holder: dict[str, ActiveRun] = {}

        def _fire_notification(ev_name: str, summary: str) -> None:
            integrations = raw_bundle.get("integrations", [])
            if not any(isinstance(it, dict) and it.get("connected") for it in integrations):
                return
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                return

            async def _send() -> None:
                try:
                    await asyncio.to_thread(
                        self._notifier.notify_event,
                        ev_name,
                        summary,
                        integrations,
                        secret_map,
                    )
                except Exception:  # noqa: BLE001
                    pass

            bg_notify_tasks.append(loop.create_task(_send()))

        def _child_agent_id_for_hook(context: HookContext) -> str | None:
            rid = context.run_id or ""
            aid = run_id_to_agent_id.get(rid)
            if aid and root_agent_id_holder[0] and aid != root_agent_id_holder[0]:
                return aid
            return None

        def before_tool_hook(context: HookContext) -> HookResult:
            tname = context.tool_name or "tool"
            tinput = dict(context.tool_input or {})
            verb, target = _tool_verb_and_target(tname, tinput)

            child_aid = _child_agent_id_for_hook(context)
            if child_aid is not None and child_aid in subagent_items_by_id:
                sa_item = subagent_items_by_id[child_aid]
                step_line = f"{verb} {target}".strip()[:140]
                sa_item["steps"].append(f"⋯ {step_line}")
                if len(sa_item["steps"]) > 40:
                    sa_item["steps"] = sa_item["steps"][-40:]
                child_tool_started[(child_aid, tname)] = time.perf_counter()
                push(
                    "subagent.step",
                    {
                        "id": sa_item["id"],
                        "agentId": child_aid,
                        "steps": list(sa_item["steps"]),
                    },
                )
                return HookResult(should_continue=True)

            if tname == "delegate":
                last_delegate_task[0] = str(tinput.get("task_prompt") or "")[:120]
            elif tname == "delegate_batch":
                tasks_val = tinput.get("tasks") or []
                last_delegate_task[0] = f"{len(tasks_val)} parallel tasks"
            item = {
                "id": _uid("t"),
                "kind": "tool",
                "toolName": tname,
                "verb": verb,
                "target": target,
                "status": "running",
                "startedAt": time.perf_counter(),
                "ms": 0,
                "input": tinput,
                "output": "",
                "open": False,
            }
            rec.items.append(item)
            tool_items_by_name.setdefault(tname, []).append(item)
            push(
                "tool.started",
                {
                    "id": item["id"],
                    "tool": tname,
                    "verb": verb,
                    "target": target,
                    "input": tinput,
                },
            )
            return HookResult(should_continue=True)

        def after_tool_hook(context: HookContext) -> HookResult:
            tname = context.tool_name or "tool"
            res = context.tool_result
            output_text = ""
            is_err = False
            ms = 0
            if res is not None:
                raw_out = res.output if isinstance(res.output, str) else str(res.output or "")
                if res.error and res.error not in raw_out:
                    raw_out = f"{raw_out}\n{res.error}".strip()
                output_text = redact_secrets(raw_out)[:4000]
                is_err = res.is_error
                if res.duration_seconds is not None:
                    ms = max(1, int(res.duration_seconds * 1000))

            child_aid = _child_agent_id_for_hook(context)
            if child_aid is not None and child_aid in subagent_items_by_id:
                sa_item = subagent_items_by_id[child_aid]
                t0 = child_tool_started.pop((child_aid, tname), None)
                if not ms and t0 is not None:
                    ms = max(1, int((time.perf_counter() - t0) * 1000))
                mark = "✗" if is_err else "✓"
                if sa_item["steps"] and sa_item["steps"][-1].startswith("⋯ "):
                    sa_item["steps"][-1] = f"{mark} {sa_item['steps'][-1][2:]} ({ms}ms)"
                else:
                    sa_item["steps"].append(f"{mark} {tname} ({ms}ms)")
                push(
                    "subagent.step",
                    {
                        "id": sa_item["id"],
                        "agentId": child_aid,
                        "steps": list(sa_item["steps"]),
                    },
                )
                return HookResult(should_continue=True)

            stack = tool_items_by_name.get(tname) or []
            item = stack.pop(0) if stack else None
            if item is not None:
                if not ms and "startedAt" in item:
                    ms = max(1, int((time.perf_counter() - float(item["startedAt"])) * 1000))
                item.pop("startedAt", None)
                item["status"] = "denied" if is_err else "done"
                item["ms"] = ms
                item["output"] = output_text
                diff_payload: dict[str, Any] | None = None
                diagnostics_list: list[dict[str, Any]] = []
                if not is_err and tname in ("file_editor", "apply_patch", "write_file"):
                    tinput = item.get("input") or {}
                    target_paths: list[str] = []
                    if tname == "apply_patch":
                        target_paths = _extract_patch_paths(str(tinput.get("patch") or ""))[:8]
                    else:
                        single_path = str(
                            tinput.get("path")
                            or tinput.get("file_path")
                            or tinput.get("target_file")
                            or ""
                        ).strip()
                        if single_path:
                            target_paths = [single_path]

                    agg_lines: list[str] = []
                    agg_add = 0
                    agg_del = 0
                    diag_blocks: list[str] = []
                    for tp in target_paths:
                        fp_diff = get_file_diff(active_ws_root, tp)
                        if fp_diff is not None:
                            if len(target_paths) > 1:
                                agg_lines.append(f"--- {tp} ---")
                            agg_lines.extend(fp_diff["lines"])
                            agg_add += int(fp_diff["add"])
                            agg_del += int(fp_diff["del"])
                        if bool(settings.get("autoDiagnostics", True)):
                            try:
                                file_diags = run_file_diagnostics(active_ws_root, tp)
                            except Exception:  # noqa: BLE001 - diagnostics best-effort
                                file_diags = []
                            if file_diags:
                                for d in file_diags:
                                    diagnostics_list.append({"file": tp, **d})
                                msg = format_diagnostics_for_agent(tp, file_diags)
                                if msg:
                                    diag_blocks.append(msg)

                    if agg_lines:
                        diff_payload = {
                            "lines": agg_lines[:160],
                            "add": agg_add,
                            "del": agg_del,
                        }
                        item["diff"] = diff_payload["lines"]
                        item["add"] = diff_payload["add"]
                        item["del"] = diff_payload["del"]
                    if diagnostics_list:
                        item["diagnostics"] = diagnostics_list
                        if diag_blocks and res is not None:
                            combined_diag = "\n\n".join(diag_blocks)
                            base_out = (
                                res.output
                                if isinstance(res.output, str)
                                else str(res.output or "")
                            )
                            res.output = (
                                f"{base_out}\n\n{combined_diag}".strip()
                                if base_out
                                else combined_diag
                            )
                ev_payload: dict[str, Any] = {
                    "id": item["id"],
                    "tool": tname,
                    "status": item["status"],
                    "ms": ms,
                    "isError": is_err,
                    "output": output_text,
                }
                if diff_payload is not None:
                    ev_payload["diff"] = diff_payload["lines"]
                    ev_payload["add"] = diff_payload["add"]
                    ev_payload["del"] = diff_payload["del"]
                if diagnostics_list:
                    ev_payload["diagnostics"] = diagnostics_list
                push("tool.finished", ev_payload)
            return HookResult(should_continue=True)

        async def permission_hook(ctx: HookContext) -> HookResult:
            if (
                ctx.permission_decision is None
                or not ctx.permission_decision.requires_confirmation
            ):
                return HookResult(should_continue=True)
            active = run_holder.get("run")
            tname = ctx.tool_name or "run_shell"
            tinput = dict(ctx.tool_input or {})
            cmd = str(tinput.get("command") or tinput.get("action") or json.dumps(tinput))
            risk_level, risk_reason = classify_tool_risk(tname, tinput)
            approval_id = _uid("ap")
            loop = asyncio.get_running_loop()
            fut: asyncio.Future[bool] = loop.create_future()
            pending = PendingApproval(
                approval_id=approval_id,
                tool=tname,
                command=cmd,
                tool_input=tinput,
                future=fut,
            )
            if active is not None:
                active.approvals[approval_id] = pending

            approval_item = {
                "id": approval_id,
                "kind": "approval",
                "tool": tname,
                "command": cmd,
                "decision": None,
                "riskLevel": risk_level,
                "riskReason": risk_reason,
            }
            rec.items.append(approval_item)
            push(
                "permission.requested",
                {
                    "approvalId": approval_id,
                    "tool": tname,
                    "command": cmd,
                    "input": tinput,
                    "riskLevel": risk_level,
                    "riskReason": risk_reason,
                },
            )
            _fire_notification(
                "permission.requested",
                f"Approval needed ({risk_level}): {tname} — {cmd[:200]}",
            )
            try:
                approved = await asyncio.wait_for(
                    fut, timeout=self.config.approval_timeout_seconds
                )
            except (asyncio.TimeoutError, asyncio.CancelledError):
                approved = False
            finally:
                if active is not None:
                    active.approvals.pop(approval_id, None)

            approval_item["decision"] = "approved" if approved else "denied"
            if not approved:
                stack = tool_items_by_name.get(tname) or []
                if stack:
                    denied_item = stack.pop(0)
                    denied_item.pop("startedAt", None)
                    denied_item["status"] = "denied"
                    denied_item["output"] = "User denied permission."
                    push(
                        "tool.finished",
                        {
                            "id": denied_item["id"],
                            "tool": tname,
                            "status": "denied",
                            "ms": 0,
                            "isError": True,
                            "output": "User denied permission.",
                        },
                    )
            push(
                "permission.resolved",
                {
                    "approvalId": approval_id,
                    "tool": tname,
                    "decision": approval_item["decision"],
                },
            )
            return HookResult(should_continue=approved)

        hooks.register(HookPoint.BEFORE_TOOL_CALL, before_tool_hook)
        hooks.register(HookPoint.AFTER_TOOL_CALL, after_tool_hook)
        hooks.register(HookPoint.ON_PERMISSION_CHECK, permission_hook)  # type: ignore[arg-type]
        if bool(settings.get("hooksEnabled", True)):
            register_repo_hooks(
                hooks,
                active_ws_root,
                extra_env=self.settings_store.get_runtime_env(),
                on_event=lambda info: push("hook.executed", info),
            )

        def on_bus_event(ev: Event) -> None:
            nonlocal assistant_added
            ev_run_id = str(ev.payload.get("run_id") or "")
            ev_agent_id = str(ev.payload.get("agent_id") or "")
            if ev_run_id and ev_agent_id:
                run_id_to_agent_id[ev_run_id] = ev_agent_id
            is_child_event = bool(
                ev_agent_id and root_agent_id_holder[0] and ev_agent_id != root_agent_id_holder[0]
            )

            if ev.type == "agent.turn_started":
                if not is_child_event:
                    rec.iterations += 1
                    push(
                        "agent.turn_started",
                        {
                            "iteration": rec.iterations,
                            "maxIterations": rec.max_iterations,
                            "mode": ev.payload.get("mode", effective_mode),
                        },
                    )
            elif ev.type == "agent.text_delta":
                if is_child_event:
                    return
                delta = str(ev.payload.get("delta") or "")
                if delta:
                    if not assistant_added:
                        rec.items.append(assistant_item)
                        assistant_added = True
                    assistant_item["text"] += delta
                    push("agent.text_delta", {"id": assistant_item["id"], "delta": delta})
            elif ev.type == "agent.reasoning_trace":
                if is_child_event:
                    return
                text = str(ev.payload.get("text") or "").strip()
                if text:
                    thought_item: dict[str, Any] = {
                        "id": _uid("th"),
                        "kind": "thought",
                        "duration": f"iter {int(ev.payload.get('iteration') or 0) + 1}",
                        "text": redact_secrets(text)[:4000],
                        "open": False,
                    }
                    rec.items.append(thought_item)
                    push("agent.reasoning_trace", thought_item)
            elif ev.type == "llm.usage":
                raw_usage = ev.payload.get("usage")
                usage_obj: dict[str, Any] = (
                    raw_usage if isinstance(raw_usage, dict) else ev.payload
                )
                inp = int(usage_obj.get("input_tokens") or 0)
                out = int(usage_obj.get("output_tokens") or 0)
                c_read = int(usage_obj.get("cache_read_tokens") or 0)
                c_write = int(usage_obj.get("cache_write_tokens") or 0)
                cost = float(usage_obj.get("cost_usd") or ev.payload.get("cost_usd") or 0.0)
                rec.tokens += inp + out
                rec.cache_read_tokens += c_read
                rec.cache_write_tokens += c_write
                rec.cost += cost
                push(
                    "llm.usage",
                    {
                        "tokens": rec.tokens,
                        "cacheReadTokens": rec.cache_read_tokens,
                        "cacheWriteTokens": rec.cache_write_tokens,
                        "cost": round(rec.cost, 6),
                        "inputTokens": inp,
                        "outputTokens": out,
                    },
                )
            elif ev.type == "subagent.spawned":
                spec_name = str(ev.payload.get("spec_name") or "subagent")
                agent_id = str(ev.payload.get("agent_id") or _uid("sa"))
                sa_model = str(ev.payload.get("model") or "")
                sa_task = str(ev.payload.get("task_preview") or last_delegate_task[0] or prompt[:80])
                sa_tools = list(ev.payload.get("tools") or [])
                sa_resumed = bool(ev.payload.get("resumed", False))
                existing = subagent_items_by_id.get(agent_id)
                if existing is not None:
                    existing["status"] = "running"
                    existing["resumed"] = True
                    existing["task"] = sa_task
                    existing["steps"].append(f"Resumed @{spec_name}: {sa_task[:90]}")
                    sa_item = existing
                else:
                    sa_item = {
                        "id": f"sa_{agent_id[:10]}",
                        "agentId": agent_id,
                        "kind": "subagent",
                        "name": spec_name,
                        "model": sa_model,
                        "task": sa_task,
                        "tools": sa_tools,
                        "resumed": sa_resumed,
                        "status": "running",
                        "ms": 0,
                        "tokens": 0,
                        "cost": 0.0,
                        "summary": "",
                        "open": True,
                        "steps": [
                            f"{'Resumed' if sa_resumed else 'Spawned'} @{spec_name} ({agent_id[:8]})"
                        ],
                    }
                    rec.items.append(sa_item)
                    subagent_items_by_id[agent_id] = sa_item
                push("subagent.spawned", sa_item)
            elif ev.type == "subagent.finished":
                agent_id = str(ev.payload.get("agent_id") or "")
                fin_item = subagent_items_by_id.get(agent_id)
                if fin_item is not None:
                    sa_status = str(ev.payload.get("status") or "done")
                    fin_item["status"] = sa_status
                    fin_item["ms"] = int(ev.payload.get("duration_ms") or 0)
                    fin_item["tokens"] = int(ev.payload.get("tokens") or 0)
                    fin_item["cost"] = float(ev.payload.get("cost_usd") or 0.0)
                    sa_summary = str(ev.payload.get("summary") or "")
                    sa_err = ev.payload.get("error")
                    if sa_summary:
                        fin_item["summary"] = sa_summary
                    if sa_err:
                        fin_item["steps"].append(f"✗ {str(sa_err)[:140]}")
                    elif sa_summary:
                        first_line = sa_summary.splitlines()[0][:140]
                        fin_item["steps"].append(f"✓ {first_line}")
                    push(
                        "subagent.finished",
                        {
                            "id": fin_item["id"],
                            "agentId": agent_id,
                            "status": fin_item["status"],
                            "ms": fin_item["ms"],
                            "tokens": fin_item["tokens"],
                            "cost": fin_item["cost"],
                            "summary": fin_item["summary"],
                            "steps": list(fin_item["steps"]),
                        },
                    )
            elif ev.type == "agent.plan_created":
                steps = [
                    {"label": str(st), "status": "todo"}
                    for st in (ev.payload.get("steps") or [])
                ]
                if steps:
                    rec.plan = steps
                    push("agent.plan_created", {"plan": steps})
            elif ev.type in ("agent.cancelled", "agent.budget_exceeded", "agent.error"):
                if not is_child_event:
                    push(ev.type, dict(ev.payload))

        event_bus.subscribe("*", on_bus_event)

        ctx_mgr = self._build_context_manager(
            raw_bundle,
            resolved_model=resolved_model,
            api_key=resolved_key,
            api_base=resolved_base,
            is_demo=is_demo,
            event_bus=event_bus,
        )

        self._audit_path.parent.mkdir(parents=True, exist_ok=True)
        audit_logger = JSONLAuditLogger(self._audit_path)

        agent = AsyncAgent(
            llm=llm,
            tools=tools,
            state=rec.conversation,
            event_bus=event_bus,
            hooks=hooks,
            context_manager=ctx_mgr,
            memory=memory_provider,
            permission_policy=perm_policy,
            audit_logger=audit_logger,
            max_iterations=rec.max_iterations,
            run_budget=run_budget,
            answer_verifier=verifier,
            max_verification_retries=int(settings.get("maxVerificationRetries") or 2),
            session_id=session_id,
        )
        root_agent_id_holder[0] = async_agent_id_for(agent)
        for tool in tools:
            if isinstance(tool, (AsyncDelegateTool, AsyncDelegateBatchTool)):
                tool.bind(agent)

        active_run = ActiveRun(agent=agent)
        run_holder["run"] = active_run
        self._active_runs[session_id] = active_run

        push(
            "agent.start",
            {
                "sessionId": session_id,
                "mode": effective_mode,
                "model": resolved_model,
                "policy": effective_policy,
                "demo": is_demo,
                "runtimeMode": rt_ctx.mode,
                "worktreeBranch": rt_ctx.branch,
                "userItem": user_item,
                "title": rec.title,
            },
        )

        full_prompt, image_attachments = self._build_prompt_with_attachments(
            prompt, attached, list(uploads or [])
        )

        async def _drive_agent() -> None:
            nonlocal assistant_added
            try:
                if image_attachments:
                    first_media, first_b64 = image_attachments[0]
                    extra_imgs = [
                        {
                            "type": "image",
                            "source": {"type": "base64", "media_type": media, "data": b64},
                        }
                        for media, b64 in image_attachments[1:]
                    ]
                    rec.conversation.add_user_message_with_image(
                        full_prompt,
                        first_b64,
                        media_type=first_media,
                        extra_images=extra_imgs or None,
                    )
                    final_text = await agent.run(None, stream=streaming_enabled)
                else:
                    final_text = await agent.run(full_prompt, stream=streaming_enabled)
                if not assistant_added:
                    rec.items.append(assistant_item)
                    assistant_added = True
                if not assistant_item["text"] and final_text:
                    assistant_item["text"] = final_text
                    push(
                        "agent.text_delta",
                        {"id": assistant_item["id"], "delta": final_text},
                    )
                assistant_item["streaming"] = False

                if effective_mode == "plan" and assistant_item["text"]:
                    parsed_steps = extract_plan_steps(assistant_item["text"])
                    if parsed_steps:
                        plan_card: dict[str, Any] = {
                            "id": _uid("pl"),
                            "kind": "plan_card",
                            "title": prompt[:90] or "Kế hoạch thực thi",
                            "status": "draft",
                            "steps": parsed_steps,
                        }
                        rec.items.append(plan_card)
                        rec.plan = [
                            {"label": str(st["label"]), "status": "todo"}
                            for st in parsed_steps
                        ]
                        push("plan.proposed", {"item": plan_card, "plan": rec.plan})
                elif active_plan_card is not None:
                    active_plan_card["status"] = "completed"
                    for st in active_plan_card.get("steps") or []:
                        if isinstance(st, dict) and st.get("checked", True):
                            st["status"] = "done"
                    rec.plan = [{"label": p["label"], "status": "done"} for p in rec.plan]
                    push(
                        "plan.completed",
                        {"id": active_plan_card["id"], "plan": rec.plan},
                    )

                if verifier is not None and verifier.last_outcomes:
                    all_ok = all(o.passed for o in verifier.last_outcomes)
                    rec.gate_status = "PASS" if all_ok else "FAIL"
                    live_tg = live_gate_holder.get("item")
                    if live_tg is not None:
                        live_tg["status"] = "pass" if all_ok else "fail"
                        live_tg["open"] = not all_ok
                        for i, o in enumerate(verifier.last_outcomes):
                            if i < len(live_tg["commands"]):
                                live_tg["commands"][i].update(
                                    {
                                        "cmd": o.command,
                                        "status": "pass" if o.passed else "fail",
                                        "exit": o.exit_code,
                                        "tail": o.output_tail,
                                    }
                                )
                        tg_item = live_tg
                    else:
                        tg_item = {
                            "id": _uid("tg"),
                            "kind": "testgate",
                            "attempt": "1/1",
                            "status": "pass" if all_ok else "fail",
                            "open": not all_ok,
                            "commands": [
                                {
                                    "cmd": o.command,
                                    "status": "pass" if o.passed else "fail",
                                    "exit": o.exit_code,
                                    "tail": o.output_tail,
                                }
                                for o in verifier.last_outcomes
                            ],
                        }
                        rec.items.append(tg_item)
                    push("verification.completed", {"gateStatus": rec.gate_status, "item": tg_item})
                    if not all_ok:
                        _fire_notification(
                            "verification.failed",
                            f"TestGate FAILED in session '{rec.title}'",
                        )

                new_title = await self._maybe_generate_title(rec, prompt, settings, is_demo=is_demo)
                if new_title:
                    push("session.title_updated", {"sessionId": session_id, "title": new_title})

                rec.diffs = get_git_diffs(active_ws_root)
                rec.updated_at = _now_iso()
                push(
                    "agent.done",
                    {
                        "sessionId": session_id,
                        "title": rec.title,
                        "finalText": assistant_item["text"],
                        "tokens": rec.tokens,
                        "cacheReadTokens": rec.cache_read_tokens,
                        "cacheWriteTokens": rec.cache_write_tokens,
                        "cost": round(rec.cost, 6),
                        "iterations": rec.iterations,
                        "gateStatus": rec.gate_status,
                        "runtimeMode": rt_ctx.mode,
                        "worktreeBranch": rt_ctx.branch,
                        "diffs": rec.diffs,
                        "demo": is_demo,
                    },
                )
                _fire_notification(
                    "agent.done",
                    f"Completed '{rec.title}' ({rec.iterations} iters, {rec.tokens} tok)",
                )
            except asyncio.CancelledError:
                assistant_item["streaming"] = False
                sys_item = {"id": _uid("sys"), "kind": "system", "text": "Đã dừng lượt chạy."}
                rec.items.append(sys_item)
                push("agent.cancelled", {"reason": "user"})
            except Exception as exc:
                assistant_item["streaming"] = False
                err_msg = redact_secrets(f"{type(exc).__name__}: {exc}")
                err_item = {"id": _uid("sys"), "kind": "system", "text": f"Lỗi: {err_msg}"}
                rec.items.append(err_item)
                push("agent.error", {"error": err_msg})
                _fire_notification("agent.error", f"Error in '{rec.title}': {err_msg[:200]}")
            finally:
                try:
                    await asyncio.to_thread(mcp_registry.close_all)
                except Exception:  # noqa: BLE001
                    pass
                self._active_runs.pop(session_id, None)
                self._persist_sessions()
                queue.put_nowait(None)

        task = asyncio.create_task(_drive_agent())
        active_run.task = task

        sse_pad = ":" + (" " * 2048) + "\n\n"
        try:
            yield sse_pad
            while True:
                try:
                    frame = await asyncio.wait_for(queue.get(), timeout=10.0)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                if frame is None:
                    break
                payload_str = f"data: {json.dumps(frame, ensure_ascii=False)}\n\n"
                if frame.get("type") in ("permission.requested", "agent.start"):
                    yield payload_str + sse_pad
                else:
                    yield payload_str
        except asyncio.CancelledError:
            self.cancel_run(session_id)
            raise
        finally:
            if not task.done():
                self.cancel_run(session_id)
                try:
                    await task
                except asyncio.CancelledError:
                    pass
