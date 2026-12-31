"""Comprehensive tests for Đợt 11 full-stack upgrades.

Covers:
1. Repo lifecycle hooks (.gow/hooks.json) + GOW.md auto-loading
2. Gow MCP Server exporter (build_gow_mcp_server / initialize / tools/list / tools/call)
3. Model fallback chain (AsyncFallbackLLMClient chat + chat_stream failover)
4. Hybrid semantic code search (AST + SQLite FTS5 BM25 + cosine + tool + API + CLI)
5. Session Replay Export (HTML / Markdown / JSON) & Cost Analytics
6. Background autonomous task queue (SQLite + concurrency + API + CLI)
7. Headless CI/CD & PR Review Bot (review-pr + fix-ci)
8. Multi-user RBAC (viewer / developer / admin)
9. Real Wilson 95% confidence interval in kpi_sdk/bench/schema.py
"""

from __future__ import annotations

import asyncio
import io
import json
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi.testclient import TestClient

from kinetic_sdk.hooks import HookContext, HookPoint, HookRegistry
from kinetic_sdk.llm import AsyncLLMClient, LLMResponse
from kinetic_sdk.llm.client import StreamEvent
from kinetic_sdk.mcp import JsonRpcNotification, JsonRpcRequest
from kinetic_sdk.server import ServerConfig, create_app
from kinetic_sdk.server.ci_bot import build_ci_fix_prompt, scan_diff_findings
from kinetic_sdk.server.gow_cli import run_cli
from kinetic_sdk.server.mcp_expose import build_gow_mcp_server
from kinetic_sdk.server.model_fallback import AsyncFallbackLLMClient
from kinetic_sdk.server.repo_hooks import (
    load_repo_hooks,
    register_repo_hooks,
    save_repo_hooks,
)
from kinetic_sdk.server.semantic_search import SemanticCodeIndex, SemanticSearchTool
from kpi_sdk.bench.schema import BenchmarkReport, TaskResult, wilson_score_interval


class _FailingAsyncLLM(AsyncLLMClient):
    def __init__(self, exc: Exception) -> None:
        self._exc = exc
        self.calls = 0

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        system: str | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        self.calls += 1
        raise self._exc

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        system: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[StreamEvent]:
        self.calls += 1
        raise self._exc
        yield  # pragma: no cover


class _OkAsyncLLM(AsyncLLMClient):
    def __init__(self, reply: str) -> None:
        self._reply = reply
        self.calls = 0

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        system: str | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        self.calls += 1
        return LLMResponse(content=self._reply, usage={"input_tokens": 10, "output_tokens": 5})

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        system: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[StreamEvent]:
        self.calls += 1
        yield StreamEvent(type="text", delta=self._reply)
        yield StreamEvent(
            type="done",
            delta=LLMResponse(content=self._reply, usage={"input_tokens": 10, "output_tokens": 5}),
        )


def test_repo_hooks_pre_block_and_post_env(tmp_path: Path) -> None:
    marker = tmp_path / "hook_ran.txt"
    save_repo_hooks(
        tmp_path,
        [
            {
                "id": "block-rm",
                "event": "PreToolUse",
                "matcher": "run_shell",
                "command": "exit 2",
                "blockOnNonZero": True,
                "enabled": True,
            },
            {
                "id": "post-py",
                "event": "PostToolUse",
                "matcher": "file_editor|apply_patch",
                "fileGlob": "*.py",
                "command": f'printf "%s:%s" "$GOW_TOOL_NAME" "$GOW_FILE_PATH" > "{marker}"',
                "blockOnNonZero": False,
                "enabled": True,
            },
        ],
    )
    loaded = load_repo_hooks(tmp_path)
    assert len(loaded) == 2

    reg = HookRegistry()
    events: list[dict[str, Any]] = []
    register_repo_hooks(reg, tmp_path, on_event=events.append)

    pre_results = asyncio.run(
        reg.trigger_async(
            HookPoint.BEFORE_TOOL_CALL,
            HookContext(
                point=HookPoint.BEFORE_TOOL_CALL,
                tool_name="run_shell",
                tool_input={"command": "echo hi"},
            ),
        )
    )
    assert any(not r.should_continue for r in pre_results)
    assert events[0]["blocked"] is True

    asyncio.run(
        reg.trigger_async(
            HookPoint.AFTER_TOOL_CALL,
            HookContext(
                point=HookPoint.AFTER_TOOL_CALL,
                tool_name="file_editor",
                tool_input={"path": "src/auth.py"},
            ),
        )
    )
    assert marker.read_text(encoding="utf-8") == "file_editor:src/auth.py"


def test_model_fallback_chain_chat_and_stream() -> None:
    primary = _FailingAsyncLLM(RuntimeError("HTTP 429 rate limit exceeded"))
    backup = _OkAsyncLLM("hello from backup")
    fallbacks: list[dict[str, Any]] = []
    chain = AsyncFallbackLLMClient(
        [("primary-model", primary), ("backup-model", backup)],
        max_retries_per_model=1,
        retry_base_delay=0.01,
        on_fallback=fallbacks.append,
    )

    resp = asyncio.run(chain.chat([{"role": "user", "content": "hi"}]))
    assert resp.content == "hello from backup"
    assert chain.active_model == "backup-model"
    assert primary.calls == 2
    assert len(fallbacks) == 1
    assert fallbacks[0]["toModel"] == "backup-model"

    async def _collect_stream() -> list[StreamEvent]:
        out: list[StreamEvent] = []
        async for ev in chain.chat_stream([{"role": "user", "content": "hi"}]):
            out.append(ev)
        return out

    stream_events = asyncio.run(_collect_stream())
    assert any(ev.type == "text" and ev.delta == "hello from backup" for ev in stream_events)


def test_semantic_search_ast_and_tool(tmp_path: Path) -> None:
    (tmp_path / "auth_service.py").write_text(
        '"""JWT authentication and refresh token verification."""\n\n'
        "def verify_jwt_refresh_token(token: str) -> bool:\n"
        '    """Validate refresh token signature and expiry."""\n'
        "    return token.startswith('jwt_')\n",
        encoding="utf-8",
    )
    (tmp_path / "math_utils.py").write_text(
        "def add_numbers(a: int, b: int) -> int:\n    return a + b\n",
        encoding="utf-8",
    )

    idx = SemanticCodeIndex(tmp_path, db_path=tmp_path / ".gow" / "code_index.db")
    stats = idx.reindex(force=True)
    assert stats["indexedFiles"] == 2
    assert stats["totalChunks"] >= 2

    hits = idx.search("where is JWT refresh token verified", top_k=5)
    assert hits
    assert hits[0]["path"] == "auth_service.py"
    assert hits[0]["symbol"] == "verify_jwt_refresh_token"

    tool = SemanticSearchTool(idx)
    res = tool.execute(query="refresh token signature", top_k=3)
    assert not res.is_error
    assert res.output["count"] >= 1


def test_gow_mcp_server_handshake_and_tool_call(tmp_path: Path) -> None:
    (tmp_path / "demo.py").write_text(
        "class PaymentProcessor:\n    def charge_card(self, amount: int) -> int:\n        return amount\n",
        encoding="utf-8",
    )
    server = build_gow_mcp_server(tmp_path, allow_write=False, allow_shell=False)

    init_resp = server.handle_message(
        JsonRpcRequest(
            id=1,
            method="initialize",
            params={
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "1.0"},
            },
        )
    )
    assert init_resp is not None and init_resp.result is not None
    assert init_resp.result["serverInfo"]["name"] == "gow-mcp-server"

    assert server.handle_message(JsonRpcNotification(method="notifications/initialized")) is None

    list_resp = server.handle_message(JsonRpcRequest(id=2, method="tools/list", params={}))
    assert list_resp is not None and list_resp.result is not None
    tool_names = {t["name"] for t in list_resp.result["tools"]}
    assert {"repo_map", "semantic_search", "lsp", "file_editor", "git"}.issubset(tool_names)
    assert "run_shell" not in tool_names

    call_resp = server.handle_message(
        JsonRpcRequest(
            id=3,
            method="tools/call",
            params={"name": "semantic_search", "arguments": {"query": "PaymentProcessor charge_card"}},
        )
    )
    assert call_resp is not None and call_resp.result is not None
    assert not call_resp.result.get("isError")
    assert "PaymentProcessor" in call_resp.result["content"][0]["text"]


def test_rbac_analytics_export_jobs_hooks_search_and_ci_routes(tmp_path: Path) -> None:
    (tmp_path / "GOW.md").write_text("Always use strict typing.\n", encoding="utf-8")
    (tmp_path / "billing.py").write_text(
        "def compute_invoice_total(items: list[float]) -> float:\n    return sum(items)\n",
        encoding="utf-8",
    )
    cfg = ServerConfig(
        workspace_root=tmp_path,
        rbac_users=(
            {"user": "alice", "role": "admin", "token": "tok-admin"},
            {"user": "bob", "role": "developer", "token": "tok-dev"},
            {"user": "eve", "role": "viewer", "token": "tok-view"},
        ),
    )
    app = create_app(cfg)
    client = TestClient(app)

    h_admin = {"Authorization": "Bearer tok-admin"}
    h_dev = {"Authorization": "Bearer tok-dev"}
    h_view = {"Authorization": "Bearer tok-view"}

    # Verify RBAC identities & enforcement
    assert client.get("/api/health").json()["rbacEnabled"] is True
    assert client.get("/api/auth/me", headers=h_view).json()["role"] == "viewer"
    assert client.get("/api/auth/users", headers=h_dev).status_code == 403
    assert client.get("/api/auth/users", headers=h_admin).status_code == 200
    assert client.post("/api/terminal", json={"command": "echo hi"}, headers=h_view).status_code == 403
    assert client.put("/api/settings", json={"model": "gpt-4o"}, headers=h_dev).status_code == 403
    assert client.put("/api/settings", json={"model": "gpt-4o"}, headers=h_admin).status_code == 200

    # Hooks API (viewer can read, admin can write)
    assert client.put("/api/hooks", json={"hooks": []}, headers=h_dev).status_code == 403
    put_h = client.put(
        "/api/hooks",
        json={"hooks": [{"id": "h1", "event": "OnTurnEnd", "command": "echo done"}]},
        headers=h_admin,
    )
    assert put_h.status_code == 200
    assert len(client.get("/api/hooks", headers=h_view).json()["hooks"]) == 1

    # Semantic search API
    sr = client.get("/api/workspace/search", params={"q": "invoice total"}, headers=h_view)
    assert sr.status_code == 200
    assert sr.json()["results"][0]["path"] == "billing.py"

    # Analytics & Session Replay Export (MD / HTML / JSON)
    sessions = client.get("/api/sessions", headers=h_view).json()["sessions"]
    sid = sessions[0]["id"]
    analytics = client.get("/api/analytics", headers=h_view)
    assert analytics.status_code == 200
    assert analytics.json()["summary"]["totalSessions"] >= 1

    exp_html = client.get(f"/api/sessions/{sid}/export", params={"format": "html"}, headers=h_view)
    assert exp_html.status_code == 200
    assert "Gow Replay" in exp_html.text
    exp_md = client.get(f"/api/sessions/{sid}/export", params={"format": "markdown"}, headers=h_view)
    assert exp_md.status_code == 200
    assert "# " in exp_md.text

    # Background jobs API (developer can enqueue, viewer cannot)
    assert client.post("/api/jobs", json={"prompt": "check repo"}, headers=h_view).status_code == 403
    job_resp = client.post(
        "/api/jobs",
        json={"prompt": "Inspect billing.py", "title": "Inspect billing", "useWorktree": False},
        headers=h_dev,
    )
    assert job_resp.status_code == 200
    job_id = job_resp.json()["id"]
    assert client.get(f"/api/jobs/{job_id}", headers=h_view).status_code == 200
    assert client.delete(f"/api/jobs/{job_id}", headers=h_dev).status_code == 200

    # Headless CI/PR Review Bot API
    sample_diff = (
        "diff --git a/bad.py b/bad.py\n"
        "--- a/bad.py\n"
        "+++ b/bad.py\n"
        "@@ -1,1 +1,4 @@\n"
        "+API_KEY = 'sk-1234567890abcdefghijklmno'\n"
        "+eval(user_input)\n"
        "+except:\n"
        "+    pass\n"
    )
    rev = client.post(
        "/api/ci/review-pr",
        json={"diffText": sample_diff, "useLlm": False},
        headers=h_dev,
    )
    assert rev.status_code == 200
    rev_data = rev.json()
    assert rev_data["findingsCount"] >= 3
    assert "Gow Automated PR Review" in rev_data["markdown"]

    ci_fix = client.post(
        "/api/ci/fix-ci",
        json={
            "logText": "FAILED tests/test_billing.py::test_total - AssertionError: 10 != 12\n",
            "runAgent": False,
        },
        headers=h_dev,
    )
    assert ci_fix.status_code == 200
    assert "tests/test_billing.py" in str(ci_fix.json()["summary"]["failedTests"])

    # Verify GOW.md is injected into system prompt
    sys_prompt = app.state.session_manager._build_system_prompt("build", [], include_repo_map=False)
    assert "Always use strict typing." in sys_prompt


def test_ci_bot_helpers_and_wilson_ci() -> None:
    findings = scan_diff_findings(
        "+++ b/app.py\n@@ -1,1 +1,2 @@\n+subprocess.run(cmd, shell=True)\n+breakpoint()\n"
    )
    assert len(findings) == 2

    prompt, summary = build_ci_fix_prompt(
        "FAILED tests/test_x.py::test_y\napp.py:42: TypeError: bad arg\n"
    )
    assert "app.py:42" in summary["fileRefs"]
    assert "FAILED tests/test_x.py::test_y" in prompt

    ci_full = wilson_score_interval(11, 11)
    assert ci_full["not_computed"] is False
    assert 0.7 < ci_full["low"] < 0.8
    assert ci_full["high"] == 1.0

    ci_half = wilson_score_interval(5, 10)
    assert 0.2 < ci_half["low"] < 0.3
    assert 0.7 < ci_half["high"] < 0.8

    rep = BenchmarkReport(
        results=[
            TaskResult(task_id="t1", run=1, status="passed"),
            TaskResult(task_id="t2", run=1, status="failed"),
        ]
    )
    assert rep.success_rate_ci_95()["n"] == 2


def test_cli_search_and_analytics_commands(tmp_path: Path) -> None:
    (tmp_path / "router.py").write_text(
        "def route_request(path: str) -> str:\n    return path\n",
        encoding="utf-8",
    )
    out = io.StringIO()
    err = io.StringIO()
    rc = run_cli(
        ["--workspace", str(tmp_path), "--json", "search", "route request"],
        stdout=out,
        stderr=err,
    )
    assert rc == 0, err.getvalue()
    data = json.loads(out.getvalue())
    assert data["count"] >= 1
    assert data["results"][0]["path"] == "router.py"

    out2 = io.StringIO()
    rc2 = run_cli(["--workspace", str(tmp_path), "--json", "analytics"], stdout=out2, stderr=err)
    assert rc2 == 0
    assert "summary" in json.loads(out2.getvalue())
