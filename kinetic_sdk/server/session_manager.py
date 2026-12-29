"""Session management, AsyncAgent runner, approval gate, and SSE event streaming."""

from __future__ import annotations

import asyncio
import copy
import json
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Callable

from kinetic_sdk import ConversationState, Event, EventBus, Tool
from kinetic_sdk.agent import AsyncAgent, RunBudget, TestGateVerifier
from kinetic_sdk.files import ApplyPatchTool, FileTool, GlobTool, GrepTool
from kinetic_sdk.git import GitTool
from kinetic_sdk.hooks import HookContext, HookPoint, HookRegistry, HookResult
from kinetic_sdk.llm import AsyncLLMClient, LLMClient
from kinetic_sdk.security import PermissionDecision, PermissionPolicy, redact_secrets
from kinetic_sdk.server.config import ServerConfig
from kinetic_sdk.server.settings_store import SettingsStore
from kinetic_sdk.server.workspace_ops import get_git_diffs, read_workspace_file
from kinetic_sdk.subagent import AsyncDelegateTool, SubagentSpec
from kinetic_sdk.terminal import TerminalTool
from kinetic_sdk.testing import MockLLMClient, text_response, tool_response
from kinetic_sdk.workspace import LocalWorkspace

LLMFactory = Callable[[str, str | None, str | None], AsyncLLMClient | LLMClient]

READ_ONLY_TOOLS = frozenset({"file_editor", "glob", "grep", "git"})
MUTATING_GIT_ACTIONS = frozenset({"add", "commit", "push", "pull", "checkout", "branch"})


def _now_ts() -> str:
    return datetime.now(timezone.utc).strftime("%H:%M:%S")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


class WebServerPermissionPolicy(PermissionPolicy):
    """Policy aligning Gow web UI mode (build/plan/review) and policy (ask/auto)."""

    def __init__(
        self,
        *,
        mode: str = "build",
        policy: str = "ask",
        allowed_tools: set[str] | frozenset[str] | None = None,
    ) -> None:
        self.mode = mode
        self.policy = policy
        self.allowed_tools = frozenset(allowed_tools or ())

    def check(self, tool_name: str, tool_input: dict[str, Any]) -> PermissionDecision:
        if tool_name not in self.allowed_tools:
            return PermissionDecision(
                allowed=False,
                reason=f"tool {tool_name!r} is not enabled in {self.mode!r} mode",
            )

        if self.mode in ("plan", "review"):
            if tool_name == "file_editor" and tool_input.get("action") != "view":
                return PermissionDecision(
                    allowed=False,
                    reason=f"file edits are disabled in {self.mode!r} mode",
                )
            if tool_name == "git" and tool_input.get("action") in MUTATING_GIT_ACTIONS:
                return PermissionDecision(
                    allowed=False,
                    reason=f"mutating git action is disabled in {self.mode!r} mode",
                )

        if self.policy == "auto":
            return PermissionDecision(allowed=True, reason="auto-allow policy")

        # Safe ("ask") mode: ask confirmation before shell execution or mutating git ops
        if tool_name == "run_shell":
            return PermissionDecision(
                allowed=True,
                reason="shell execution requires user confirmation",
                requires_confirmation=True,
            )
        if tool_name == "git" and tool_input.get("action") in ("commit", "push", "checkout", "pull"):
            return PermissionDecision(
                allowed=True,
                reason=f"git {tool_input.get('action')} requires user confirmation",
                requires_confirmation=True,
            )
        return PermissionDecision(allowed=True, reason="allowed by workspace policy")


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
    """In-memory + JSON-persisted session state."""

    id: str
    title: str = "Phiên mới"
    updated_at: str = field(default_factory=_now_iso)
    tokens: int = 0
    cost: float = 0.0
    iterations: int = 0
    max_iterations: int = 20
    gate_status: str = "IDLE"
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
            "cost": round(self.cost, 6),
            "iterations": self.iterations,
            "maxIterations": self.max_iterations,
            "gateStatus": self.gate_status,
            "plan": copy.deepcopy(self.plan),
            "diffs": copy.deepcopy(self.diffs),
            "events": copy.deepcopy(self.events[-200:]),
            "items": copy.deepcopy(self.items[-300:]),
        }

    def to_persisted(self) -> dict[str, Any]:
        data = self.to_dict()
        data["messages"] = copy.deepcopy(self.conversation.messages[-100:])
        return data

    @classmethod
    def from_persisted(cls, raw: dict[str, Any]) -> SessionRecord:
        conv = ConversationState()
        if isinstance(raw.get("messages"), list):
            conv.messages = [m for m in raw["messages"] if isinstance(m, dict)]
        return cls(
            id=str(raw.get("id") or _uid("s")),
            title=str(raw.get("title") or "Phiên mới"),
            updated_at=str(raw.get("updatedAt") or _now_iso()),
            tokens=int(raw.get("tokens") or 0),
            cost=float(raw.get("cost") or 0.0),
            iterations=int(raw.get("iterations") or 0),
            max_iterations=int(raw.get("maxIterations") or 20),
            gate_status=str(raw.get("gateStatus") or "IDLE"),
            plan=list(raw.get("plan") or []),
            diffs=list(raw.get("diffs") or []),
            events=list(raw.get("events") or []),
            items=list(raw.get("items") or []),
            conversation=conv,
        )


def _tool_verb_and_target(tool_name: str, tool_input: dict[str, Any]) -> tuple[str, str]:
    if tool_name == "file_editor":
        action = str(tool_input.get("action") or "view")
        verb_map = {
            "view": "Read",
            "create": "Write",
            "str_replace": "Edit",
            "insert": "Insert",
            "undo_edit": "Undo",
        }
        return verb_map.get(action, "File"), str(tool_input.get("path") or ".")
    if tool_name == "apply_patch":
        return "Patch", "unified diff"
    if tool_name == "grep":
        return "Grep", str(tool_input.get("pattern") or "")
    if tool_name == "glob":
        return "Glob", str(tool_input.get("pattern") or "*")
    if tool_name == "run_shell":
        return "Shell", str(tool_input.get("command") or "")
    if tool_name == "git":
        return f"Git {tool_input.get('action', '')}".strip(), str(
            tool_input.get("branch") or tool_input.get("message") or "workspace"
        )
    if tool_name == "delegate":
        return "Delegate", f"@{tool_input.get('subagent_name', 'subagent')}"
    return tool_name, json.dumps(tool_input, ensure_ascii=False)[:80]


def _litellm_available() -> bool:
    try:
        import litellm  # noqa: F401
    except ImportError:
        return False
    return True


def _build_demo_mock_llm(prompt: str, mode: str, workspace_root: Path) -> MockLLMClient:
    """Build a realistic MockLLMClient that exercises real SDK tools + approval hooks."""
    lower = prompt.lower()
    if any(k in lower for k in ("pytest", "test", "fix", "shell", "run", "chạy")):
        return MockLLMClient(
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
    if any(k in lower for k in ("audit", "security", "bảo mật", "mcp")):
        return MockLLMClient(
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
    return MockLLMClient(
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
    ) -> None:
        self.config = config
        self.settings_store = settings_store
        self._llm_factory = llm_factory
        self._lock = threading.Lock()
        self._sessions_path = (config.state_dir or config.workspace_root / ".gow") / "sessions.json"
        self._sessions: dict[str, SessionRecord] = {}
        self._active_runs: dict[str, ActiveRun] = {}
        self._load_sessions()
        if not self._sessions:
            self.create_session(title="Phiên mới")

    # --- persistence ---------------------------------------------------

    def _load_sessions(self) -> None:
        if not self._sessions_path.is_file():
            return
        try:
            raw = json.loads(self._sessions_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(raw, list):
            return
        for item in raw:
            if isinstance(item, dict):
                rec = SessionRecord.from_persisted(item)
                self._sessions[rec.id] = rec

    def _persist_sessions(self) -> None:
        with self._lock:
            payload = [rec.to_persisted() for rec in self._sessions.values()]
        self._sessions_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._sessions_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._sessions_path)

    # --- session CRUD --------------------------------------------------

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._lock:
            records = list(self._sessions.values())
        records.sort(key=lambda s: s.updated_at, reverse=True)
        return [r.to_dict() for r in records]

    def get_session(self, session_id: str) -> SessionRecord | None:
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
        with self._lock:
            existed = session_id in self._sessions
            if existed:
                del self._sessions[session_id]
        if existed:
            self._persist_sessions()
        return existed

    def compact_session(self, session_id: str) -> dict[str, Any] | None:
        rec = self.get_session(session_id)
        if rec is None:
            return None
        before_msgs = len(rec.conversation.messages)
        before_tokens = rec.tokens
        if before_msgs > 4:
            rec.conversation.messages = rec.conversation.messages[-4:]
        rec.tokens = max(0, int(before_tokens * 0.35)) if before_tokens else 0
        rec.items.append(
            {
                "id": _uid("sys"),
                "kind": "system",
                "text": (
                    f"Đã nén context: {before_msgs} → {len(rec.conversation.messages)} tin nhắn "
                    f"({before_tokens:,} → {rec.tokens:,} tokens)."
                ),
            }
        )
        rec.events.append(
            {
                "ts": _now_ts(),
                "type": "context.compacted",
                "payload": {
                    "beforeMessages": before_msgs,
                    "afterMessages": len(rec.conversation.messages),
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

    # --- LLM + Agent factory -------------------------------------------

    def _build_llm(
        self, prompt: str, mode: str, model_override: str | None
    ) -> tuple[AsyncLLMClient | LLMClient, str, bool]:
        model, api_key, api_base = self.settings_store.resolve_llm_config(model_override)
        if self._llm_factory is not None:
            return self._llm_factory(model, api_key, api_base), model, False

        has_credentials = bool(api_key or model.startswith("ollama/") or api_base)
        if has_credentials and _litellm_available():
            from kinetic_sdk.llm import AsyncLiteLLMClient

            return (
                AsyncLiteLLMClient(model=model, api_key=api_key, api_base=api_base),
                model,
                False,
            )

        if self.config.allow_mock_fallback:
            return _build_demo_mock_llm(prompt, mode, self.config.workspace_root), model, True

        raise RuntimeError(
            "Chưa cấu hình API Key hoặc chưa cài litellm (pip install 'kinetic-agent-core[llm,server]')."
        )

    def _build_tools(
        self,
        *,
        mode: str,
        raw_bundle: dict[str, Any],
    ) -> tuple[list[Tool], set[str]]:
        ws = LocalWorkspace(self.config.workspace_root)
        tools: list[Tool] = [
            FileTool(ws),
            GlobTool(ws),
            GrepTool(ws),
            GitTool(workdir=ws.root_path),
        ]
        if mode == "build":
            tools.append(ApplyPatchTool(ws))
            tools.append(
                TerminalTool(
                    ws.root_path,
                    timeout_seconds=self.config.terminal_timeout_seconds,
                )
            )

        settings = raw_bundle["settings"]
        if settings.get("subagentsEnabled", True):
            specs = [
                SubagentSpec(
                    name=sa["name"],
                    description=sa.get("description") or f"Subagent {sa['name']}",
                    system_prompt=sa.get("prompt") or f"You are {sa['name']}.",
                )
                for sa in raw_bundle.get("subagents", [])
                if sa.get("enabled", True) and sa.get("name")
            ]
            if specs:
                tools.append(AsyncDelegateTool(subagents=specs))

        return tools, {t.name for t in tools}

    def _build_system_prompt(self, mode: str, files: list[str]) -> str:
        base = (
            f"You are Gow (Kinetic Agent SDK), an expert software engineering assistant "
            f"operating inside workspace '{self.config.workspace_root.name}'. "
            "Be concise, accurate, and inspect real files before making changes."
        )
        if mode == "plan":
            base += "\nCurrent mode: PLAN. Do not modify files; analyze and propose a clear step-by-step plan."
        elif mode == "review":
            base += "\nCurrent mode: REVIEW. Inspect code and report bugs, risks, and concrete suggestions without editing."
        if files:
            base += "\nAttached workspace files for context: " + ", ".join(files)
        return base

    def _build_prompt_with_files(self, prompt: str, files: list[str]) -> str:
        snippets: list[str] = []
        for rel in files[:6]:
            # Skip local upload tags like "file.png (12KB)" that aren't workspace paths
            if " (" in rel and rel.endswith("KB)"):
                continue
            try:
                info = read_workspace_file(self.config.workspace_root, rel)
                if not info["binary"]:
                    body = str(info["content"])[:6000]
                    snippets.append(f"--- @{rel} ---\n{body}")
            except Exception:
                continue
        if not snippets:
            return prompt
        return prompt + "\n\nAttached file context:\n" + "\n\n".join(snippets)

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

        if not rec.items:
            rec.title = prompt[:36] + ("…" if len(prompt) > 36 else "")
        rec.updated_at = _now_iso()
        rec.max_iterations = int(settings.get("maxIterations") or 20)

        user_item = {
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
            llm, resolved_model, is_demo = self._build_llm(prompt, effective_mode, model)
        except Exception as exc:
            push("agent.error", {"error": str(exc)})
            self._persist_sessions()
            while not queue.empty():
                item = queue.get_nowait()
                if item is not None:
                    yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
            return

        tools, allowed_names = self._build_tools(mode=effective_mode, raw_bundle=raw_bundle)
        perm_policy = WebServerPermissionPolicy(
            mode=effective_mode,
            policy=effective_policy,
            allowed_tools=allowed_names,
        )

        # Configure optional TestGateVerifier for build mode with live LLM
        verifier: TestGateVerifier | None = None
        if (
            not is_demo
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
                verifier = TestGateVerifier(cmds, root=str(self.config.workspace_root))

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

        rec.conversation.system_prompt = self._build_system_prompt(effective_mode, attached)

        event_bus = EventBus()
        hooks = HookRegistry()
        tool_items_by_name: dict[str, list[dict[str, Any]]] = {}
        assistant_item: dict[str, Any] = {
            "id": _uid("a"),
            "kind": "assistant",
            "text": "",
            "streaming": True,
        }
        assistant_added = False
        run_holder: dict[str, ActiveRun] = {}

        def before_tool_hook(context: HookContext) -> HookResult:
            tname = context.tool_name or "tool"
            tinput = dict(context.tool_input or {})
            verb, target = _tool_verb_and_target(tname, tinput)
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
            stack = tool_items_by_name.get(tname) or []
            item = stack.pop(0) if stack else None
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
            if item is not None:
                if not ms and "startedAt" in item:
                    ms = max(1, int((time.perf_counter() - float(item["startedAt"])) * 1000))
                item.pop("startedAt", None)
                item["status"] = "denied" if is_err else "done"
                item["ms"] = ms
                item["output"] = output_text
                push(
                    "tool.finished",
                    {
                        "id": item["id"],
                        "tool": tname,
                        "status": item["status"],
                        "ms": ms,
                        "isError": is_err,
                        "output": output_text,
                    },
                )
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
            }
            rec.items.append(approval_item)
            push(
                "permission.requested",
                {
                    "approvalId": approval_id,
                    "tool": tname,
                    "command": cmd,
                    "input": tinput,
                },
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

        def on_bus_event(ev: Event) -> None:
            nonlocal assistant_added
            if ev.type == "agent.turn_started":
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
                delta = str(ev.payload.get("delta") or "")
                if delta:
                    if not assistant_added:
                        rec.items.append(assistant_item)
                        assistant_added = True
                    assistant_item["text"] += delta
                    push("agent.text_delta", {"id": assistant_item["id"], "delta": delta})
            elif ev.type == "llm.usage":
                inp = int(ev.payload.get("input_tokens") or 0)
                out = int(ev.payload.get("output_tokens") or 0)
                cost = float(ev.payload.get("cost_usd") or 0.0)
                rec.tokens += inp + out
                rec.cost += cost
                push(
                    "llm.usage",
                    {
                        "tokens": rec.tokens,
                        "cost": round(rec.cost, 6),
                        "inputTokens": inp,
                        "outputTokens": out,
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
                push(ev.type, dict(ev.payload))

        event_bus.subscribe("*", on_bus_event)

        agent = AsyncAgent(
            llm=llm,
            tools=tools,
            state=rec.conversation,
            event_bus=event_bus,
            hooks=hooks,
            permission_policy=perm_policy,
            max_iterations=rec.max_iterations,
            run_budget=run_budget,
            answer_verifier=verifier,
            max_verification_retries=int(settings.get("maxVerificationRetries") or 2),
            session_id=session_id,
        )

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
                "userItem": user_item,
                "title": rec.title,
            },
        )

        full_prompt = self._build_prompt_with_files(prompt, attached)

        async def _drive_agent() -> None:
            nonlocal assistant_added
            try:
                final_text = await agent.run(full_prompt, stream=True)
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

                if verifier is not None and verifier.last_outcomes:
                    all_ok = all(o.passed for o in verifier.last_outcomes)
                    rec.gate_status = "PASS" if all_ok else "FAIL"
                    tg_item = {
                        "id": _uid("tg"),
                        "kind": "testgate",
                        "attempt": "1/1",
                        "status": "pass" if all_ok else "fail",
                        "open": not all_ok,
                        "commands": [
                            {
                                "cmd": o.command,
                                "exit": o.exit_code,
                                "tail": o.output_tail,
                            }
                            for o in verifier.last_outcomes
                        ],
                    }
                    rec.items.append(tg_item)
                    push("verification.completed", {"gateStatus": rec.gate_status, "item": tg_item})

                rec.diffs = get_git_diffs(self.config.workspace_root)
                rec.updated_at = _now_iso()
                push(
                    "agent.done",
                    {
                        "sessionId": session_id,
                        "finalText": assistant_item["text"],
                        "tokens": rec.tokens,
                        "cost": round(rec.cost, 6),
                        "iterations": rec.iterations,
                        "gateStatus": rec.gate_status,
                        "diffs": rec.diffs,
                        "demo": is_demo,
                    },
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
            finally:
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
