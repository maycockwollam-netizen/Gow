"""Unit and ASGI integration tests for kinetic_sdk.server (FastAPI + SSE + web_ui)."""

from __future__ import annotations

import asyncio
import json
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pytest

from kinetic_sdk.server.cli import parse_args
from kinetic_sdk.server.config import ServerConfig
from kinetic_sdk.server.session_manager import SessionManager, WebServerPermissionPolicy
from kinetic_sdk.server.settings_store import SettingsStore
from kinetic_sdk.server.workspace_ops import (
    PathTraversalError,
    get_git_diffs,
    get_workspace_info,
    list_workspace_files,
    parse_unified_diff,
    read_workspace_file,
    run_terminal_command,
)
from kinetic_sdk.testing.mocks import MockLLMClient, text_response, tool_response

# --- Lightweight pure-ASGI caller (no httpx required) ---------------------


async def _asgi_request(
    app: Any,
    method: str,
    path: str,
    *,
    query: dict[str, str] | None = None,
    json_body: Any = None,
) -> tuple[int, dict[str, str], bytes]:
    """Invoke an ASGI app in-process and return ``(status, headers, body)``."""
    raw_body = b""
    req_headers: list[tuple[bytes, bytes]] = []
    if json_body is not None:
        raw_body = json.dumps(json_body).encode("utf-8")
        req_headers.append((b"content-type", b"application/json"))
        req_headers.append((b"content-length", str(len(raw_body)).encode("ascii")))

    query_bytes = urlencode(query or {}).encode("ascii")
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("utf-8"),
        "query_string": query_bytes,
        "headers": req_headers,
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8000),
    }

    body_sent = False
    response_done = asyncio.Event()

    async def receive() -> dict[str, Any]:
        nonlocal body_sent
        if not body_sent:
            body_sent = True
            return {"type": "http.request", "body": raw_body, "more_body": False}
        await response_done.wait()
        return {"type": "http.disconnect"}

    status_code = 500
    resp_headers: dict[str, str] = {}
    chunks: list[bytes] = []

    async def send(message: dict[str, Any]) -> None:
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = int(message["status"])
            for k, v in message.get("headers", []):
                resp_headers[k.decode("latin-1").lower()] = v.decode("latin-1")
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))
            if not message.get("more_body", False):
                response_done.set()

    await app(scope, receive, send)
    return status_code, resp_headers, b"".join(chunks)


def _parse_sse_frames(raw_bytes: bytes) -> list[dict[str, Any]]:
    frames: list[dict[str, Any]] = []
    for chunk in raw_bytes.decode("utf-8").split("\n\n"):
        for line in chunk.splitlines():
            if line.startswith("data:"):
                frames.append(json.loads(line[5:].strip()))
    return frames


def _init_git_repo(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.email", "dev@gow.local"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.name", "gow-dev"], cwd=str(root), check=True)
    (root / "hello.py").write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
    (root / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(root), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(root), check=True)


# --- ServerConfig & CLI tests --------------------------------------------


def test_server_config_and_cli_parse(tmp_path: Path) -> None:
    cfg = ServerConfig(workspace_root=tmp_path)
    assert cfg.workspace_root == tmp_path.resolve()
    assert cfg.state_dir == tmp_path.resolve() / ".gow"

    with pytest.raises(ValueError, match="not an existing directory"):
        ServerConfig(workspace_root=tmp_path / "does-not-exist")

    args = parse_args(["--workspace", str(tmp_path), "--port", "9090", "--no-mock-fallback"])
    assert args.workspace == str(tmp_path)
    assert args.port == 9090
    assert args.no_mock_fallback is True


# --- SettingsStore tests -------------------------------------------------


def test_settings_store_persistence_and_masking(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_BASE", raising=False)

    store_path = tmp_path / ".gow" / "settings.json"
    store = SettingsStore(store_path)

    updated = store.update(
        {
            "model": "gpt-4o-mini",
            "policy": "auto",
            "settings": {
                "presetProvider": "openai",
                "presetApiKey": "sk-secret-1234567890",
                "maxIterations": 15,
            },
            "subagents": [
                {"name": "@tester", "model": "gpt-4o-mini", "description": "Tests", "prompt": "Test", "enabled": True}
            ],
            "secrets": [{"name": "GITHUB_TOKEN", "value": "ghp_abcdef123456"}],
            "mcpServers": [{"name": "local-fs", "transport": "stdio", "endpoint": "npx fs", "scope": "read_only", "enabled": True}],
        }
    )

    assert updated["model"] == "gpt-4o-mini"
    assert updated["policy"] == "auto"
    assert "1234567890" not in updated["settings"]["presetApiKey"]
    assert "••••" in updated["settings"]["presetApiKey"]
    assert updated["subagents"][0]["name"] == "tester"
    assert "abcdef" not in updated["secrets"][0]["value"]

    # Saving again with the masked value must preserve the real key on disk
    store.update(
        {
            "settings": {
                "presetApiKey": updated["settings"]["presetApiKey"],
                "theme": "deepsea",
            },
            "secrets": updated["secrets"],
        }
    )
    reloaded = SettingsStore(store_path)
    model, api_key, api_base = reloaded.resolve_llm_config()
    assert model == "gpt-4o-mini"
    assert api_key == "sk-secret-1234567890"
    assert api_base is None
    assert reloaded.get_raw()["secrets"][0]["value"] == "ghp_abcdef123456"

    # Custom provider mode adds openai/ prefix for OpenAI-compatible base URLs
    reloaded.update(
        {
            "settings": {
                "providerMode": "custom",
                "customModel": "qwen2.5-coder",
                "baseUrl": "http://localhost:11434/v1",
                "apiKey": "local-key",
            }
        }
    )
    c_model, c_key, c_base = reloaded.resolve_llm_config()
    assert c_model == "openai/qwen2.5-coder"
    assert c_key == "local-key"
    assert c_base == "http://localhost:11434/v1"


# --- workspace_ops tests -------------------------------------------------


def test_workspace_ops_files_diffs_and_terminal(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    (tmp_path / "hello.py").write_text("def greet():\n    return 'hello world'\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("new untracked note\n", encoding="utf-8")
    (tmp_path / "bin.dat").write_bytes(b"\x00\x01\x02\x03")

    info = get_workspace_info(tmp_path)
    assert info["project"] == tmp_path.name
    assert info["diffFiles"] == 2
    assert info["add"] >= 2

    files = list_workspace_files(tmp_path, query="hello")
    assert [f["path"] for f in files] == ["hello.py"]

    text_file = read_workspace_file(tmp_path, "hello.py")
    assert not text_file["binary"]
    assert "hello world" in text_file["content"]

    bin_file = read_workspace_file(tmp_path, "bin.dat")
    assert bin_file["binary"] is True

    with pytest.raises(PathTraversalError):
        read_workspace_file(tmp_path, "../../etc/passwd")

    diffs = get_git_diffs(tmp_path)
    diff_files = {d["file"] for d in diffs}
    assert {"hello.py", "notes.txt"} <= diff_files

    parsed = parse_unified_diff(
        "diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-old\n+new\n"
    )
    assert parsed == [{"file": "a.py", "add": 1, "del": 1, "lines": ["@@ -1 +1 @@", "-old", "+new"]}]

    term_ok = run_terminal_command(tmp_path, "echo gow-ok")
    assert term_ok["exitCode"] == 0
    assert "gow-ok" in term_ok["output"]

    term_fail = run_terminal_command(tmp_path, "exit 3")
    assert term_fail["exitCode"] == 3
    assert term_fail["isError"] is True


# --- WebServerPermissionPolicy tests -------------------------------------


def test_web_server_permission_policy_modes() -> None:
    tools = {"file_editor", "glob", "grep", "git", "run_shell"}

    ask_build = WebServerPermissionPolicy(mode="build", policy="ask", allowed_tools=tools)
    assert ask_build.check("glob", {"pattern": "*.py"}).allowed is True
    assert ask_build.check("glob", {"pattern": "*.py"}).requires_confirmation is False
    shell_dec = ask_build.check("run_shell", {"command": "pytest -q"})
    assert shell_dec.allowed is True and shell_dec.requires_confirmation is True
    git_push = ask_build.check("git", {"action": "push"})
    assert git_push.allowed is True and git_push.requires_confirmation is True
    assert ask_build.check("unknown_tool", {}).allowed is False

    auto_build = WebServerPermissionPolicy(mode="build", policy="auto", allowed_tools=tools)
    assert auto_build.check("run_shell", {"command": "pytest -q"}).requires_confirmation is False

    review = WebServerPermissionPolicy(mode="review", policy="auto", allowed_tools=tools)
    assert review.check("file_editor", {"action": "view", "path": "a.py"}).allowed is True
    assert review.check("file_editor", {"action": "create", "path": "a.py"}).allowed is False
    assert review.check("git", {"action": "status"}).allowed is True
    assert review.check("git", {"action": "commit"}).allowed is False


# --- SessionManager approval & streaming tests ---------------------------


def test_session_manager_interactive_approval_allow_and_deny(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    store = SettingsStore(cfg.state_dir / "settings.json")  # type: ignore[operator]

    def factory(_model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        return MockLLMClient(
            [
                tool_response(call_id="c1", name="run_shell", arguments={"command": "echo approved-run"}),
                text_response("Done after shell."),
            ]
        )

    mgr = SessionManager(cfg, store, llm_factory=factory)
    sess = mgr.create_session("Approval test")

    async def run_with_decision(decision: str) -> list[dict[str, Any]]:
        collected: list[dict[str, Any]] = []

        async def consume() -> None:
            async for chunk in mgr.stream_prompt(
                sess.id, prompt="run shell", mode="build", policy="ask"
            ):
                for frame in _parse_sse_frames(chunk.encode("utf-8")):
                    collected.append(frame)
                    if frame["type"] == "permission.requested":
                        aid = frame["payload"]["approvalId"]
                        assert mgr.resolve_approval(sess.id, aid, decision) is True

        await consume()
        return collected

    approved_events = asyncio.run(run_with_decision("approved"))
    ev_types = [e["type"] for e in approved_events]
    assert "permission.requested" in ev_types
    assert "permission.resolved" in ev_types
    assert "tool.finished" in ev_types
    assert "agent.done" in ev_types
    tool_done = next(e for e in approved_events if e["type"] == "tool.finished")
    assert "approved-run" in tool_done["payload"]["output"]

    denied_events = asyncio.run(run_with_decision("denied"))
    resolved = next(e for e in denied_events if e["type"] == "permission.resolved")
    assert resolved["payload"]["decision"] == "denied"
    denied_tool = next(e for e in denied_events if e["type"] == "tool.finished")
    assert denied_tool["payload"]["status"] == "denied"


# --- FastAPI ASGI endpoint tests -----------------------------------------


def test_fastapi_endpoints_and_static_ui(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    ui_dir = tmp_path / "web_ui"
    (ui_dir / "src").mkdir(parents=True)
    (ui_dir / "index.html").write_text("<!doctype html><title>gow</title>", encoding="utf-8")
    (ui_dir / "src" / "main.js").write_text("console.log('gow');", encoding="utf-8")

    cfg = ServerConfig(workspace_root=tmp_path, static_dir=ui_dir)
    app = create_app(cfg)

    async def exercise() -> None:
        # Static UI
        st, _, body = await _asgi_request(app, "GET", "/")
        assert st == 200 and b"<title>gow</title>" in body
        st, _, body = await _asgi_request(app, "GET", "/src/main.js")
        assert st == 200 and b"console.log" in body

        # Health & workspace
        st, _, body = await _asgi_request(app, "GET", "/api/health")
        assert st == 200
        health = json.loads(body)
        assert health["status"] == "ok" and health["project"] == tmp_path.name

        st, _, body = await _asgi_request(app, "GET", "/api/workspace")
        assert st == 200
        assert json.loads(body)["project"] == tmp_path.name

        # Files + traversal guard
        st, _, body = await _asgi_request(app, "GET", "/api/files")
        assert st == 200
        assert any(f["path"] == "hello.py" for f in json.loads(body)["files"])

        st, _, body = await _asgi_request(app, "GET", "/api/files/content", query={"path": "hello.py"})
        assert st == 200 and "def greet" in json.loads(body)["content"]

        st, _, _ = await _asgi_request(app, "GET", "/api/files/content", query={"path": "../../etc/passwd"})
        assert st == 403

        st, _, _ = await _asgi_request(app, "GET", "/api/files/content", query={"path": "missing.py"})
        assert st == 404

        # Diffs & Terminal
        st, _, body = await _asgi_request(app, "GET", "/api/diffs")
        assert st == 200 and "diffs" in json.loads(body)

        st, _, body = await _asgi_request(app, "POST", "/api/terminal", json_body={"command": "echo hi-api"})
        assert st == 200
        term = json.loads(body)
        assert term["exitCode"] == 0 and "hi-api" in term["output"]

        # Settings GET / PUT
        st, _, body = await _asgi_request(app, "GET", "/api/settings")
        assert st == 200 and "settings" in json.loads(body)

        st, _, body = await _asgi_request(
            app,
            "PUT",
            "/api/settings",
            json_body={"model": "gpt-4o", "policy": "auto", "settings": {"theme": "deepsea"}},
        )
        assert st == 200 and json.loads(body)["settings"]["theme"] == "deepsea"

        # Sessions CRUD + SSE Demo stream + compact + delete
        st, _, body = await _asgi_request(app, "POST", "/api/sessions", json_body={"title": "API Test"})
        assert st == 201
        sid = json.loads(body)["id"]

        st, _, body = await _asgi_request(
            app,
            "PATCH",
            f"/api/sessions/{sid}",
            json_body={"plan": [{"label": "Step 1", "status": "active"}]},
        )
        assert st == 200 and len(json.loads(body)["plan"]) == 1

        st, hdrs, body = await _asgi_request(
            app,
            "POST",
            f"/api/sessions/{sid}/events",
            json_body={"prompt": "Chào Gow", "mode": "build", "policy": "auto"},
        )
        assert st == 200
        assert "text/event-stream" in hdrs.get("content-type", "")
        frames = _parse_sse_frames(body)
        types = [f["type"] for f in frames]
        assert "agent.start" in types
        assert "tool.started" in types
        assert "agent.done" in types

        st, _, body = await _asgi_request(app, "POST", f"/api/sessions/{sid}/compact")
        assert st == 200

        st, _, body = await _asgi_request(app, "GET", f"/api/sessions/{sid}")
        assert st == 200 and len(json.loads(body)["items"]) >= 2

        st, _, body = await _asgi_request(app, "DELETE", f"/api/sessions/{sid}")
        assert st == 200 and json.loads(body)["deleted"] is True

        st, _, _ = await _asgi_request(app, "GET", f"/api/sessions/{sid}")
        assert st == 404

    asyncio.run(exercise())
