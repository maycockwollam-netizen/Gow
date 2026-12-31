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
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    """Invoke an ASGI app in-process and return ``(status, headers, body)``."""
    raw_body = b""
    req_headers: list[tuple[bytes, bytes]] = []
    if json_body is not None:
        raw_body = json.dumps(json_body).encode("utf-8")
        req_headers.append((b"content-type", b"application/json"))
        req_headers.append((b"content-length", str(len(raw_body)).encode("ascii")))
    if headers:
        for k, v in headers.items():
            req_headers.append((k.lower().encode("latin-1"), v.encode("latin-1")))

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


# --- Đợt 1 hardening & real wiring tests ---------------------------------


def test_auth_middleware_and_terminal_disabled(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    cfg = ServerConfig(
        workspace_root=tmp_path,
        static_dir=tmp_path,
        auth_token="secret-tok-123",
        allow_terminal=False,
    )
    app = create_app(cfg)

    async def exercise() -> None:
        # /api/health is public and advertises flags
        st, _, body = await _asgi_request(app, "GET", "/api/health")
        assert st == 200
        health = json.loads(body)
        assert health["authRequired"] is True
        assert health["terminalEnabled"] is False

        # Protected endpoints reject missing/wrong token
        st, _, _ = await _asgi_request(app, "GET", "/api/workspace")
        assert st == 401
        st, _, _ = await _asgi_request(
            app, "GET", "/api/workspace", headers={"Authorization": "Bearer wrong"}
        )
        assert st == 401

        # Valid Bearer token and X-Gow-Token succeed
        st, _, _ = await _asgi_request(
            app,
            "GET",
            "/api/workspace",
            headers={"Authorization": "Bearer secret-tok-123"},
        )
        assert st == 200
        st, _, _ = await _asgi_request(
            app,
            "GET",
            "/api/sessions",
            headers={"X-Gow-Token": "secret-tok-123"},
        )
        assert st == 200

        # /api/auth/verify checks token validity
        st, _, _ = await _asgi_request(
            app, "POST", "/api/auth/verify", json_body={"token": "bad"}
        )
        assert st == 401
        st, _, body = await _asgi_request(
            app, "POST", "/api/auth/verify", json_body={"token": "secret-tok-123"}
        )
        assert st == 200
        assert json.loads(body) == {"ok": True, "authRequired": True}

        # Disabled terminal returns 403 even when authenticated
        st, _, _ = await _asgi_request(
            app,
            "POST",
            "/api/terminal",
            json_body={"command": "echo nope"},
            headers={"Authorization": "Bearer secret-tok-123"},
        )
        assert st == 403

    asyncio.run(exercise())


def test_settings_store_28_providers_subagent_models_and_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from kinetic_sdk.server.settings_store import (
        PROVIDER_ENV_KEYS,
        PROVIDER_MODEL_PREFIX,
    )

    for env_var in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "LLM_API_KEY"):
        monkeypatch.delenv(env_var, raising=False)

    assert len(PROVIDER_ENV_KEYS) >= 28
    assert set(PROVIDER_ENV_KEYS.keys()) <= set(PROVIDER_MODEL_PREFIX.keys())

    store = SettingsStore(tmp_path / ".gow" / "settings.json")
    store.update(
        {
            "settings": {
                "gitName": "Test Author",
                "gitEmail": "author@example.com",
            },
            "secrets": [
                {"name": "ANTHROPIC_API_KEY", "value": "sk-ant-test-123456"},
                {"name": "GEMINI_API_KEY", "value": "AIza-test-987654"},
                {"name": "CUSTOM_TOKEN", "value": "tok-custom"},
            ],
        }
    )

    ant_model, ant_key, ant_base = store.resolve_llm_config_for_model("claude-3.7-sonnet")
    assert ant_model == "anthropic/claude-3.7-sonnet"
    assert ant_key == "sk-ant-test-123456"
    assert ant_base is None

    gem_model, gem_key, gem_base = store.resolve_llm_config_for_model("gemini-2.5-flash")
    assert gem_model == "gemini/gemini-2.5-flash"
    assert gem_key == "AIza-test-987654"
    assert gem_base is None

    secret_map = store.get_secret_map()
    assert secret_map["ANTHROPIC_API_KEY"] == "sk-ant-test-123456"
    assert secret_map["CUSTOM_TOKEN"] == "tok-custom"

    git_env = store.get_git_env()
    assert git_env["GIT_AUTHOR_NAME"] == "Test Author"
    assert git_env["GIT_AUTHOR_EMAIL"] == "author@example.com"
    assert git_env["GIT_COMMITTER_NAME"] == "Test Author"

    rt_env = store.get_runtime_env()
    assert rt_env["CUSTOM_TOKEN"] == "tok-custom"
    assert rt_env["GIT_AUTHOR_EMAIL"] == "author@example.com"


def test_uploads_and_multimodal_image_prompt(tmp_path: Path) -> None:
    import base64

    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path, max_upload_bytes=1024)
    store = SettingsStore(cfg.state_dir / "settings.json")  # type: ignore[operator]

    def factory(_model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        return MockLLMClient([text_response("I see the attached image.")])

    mgr = SessionManager(cfg, store, llm_factory=factory)
    app = create_app(cfg, llm_factory=factory)

    png_1x1 = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    png_data_url = "data:image/png;base64," + base64.b64encode(png_1x1).decode("ascii")
    txt_b64 = base64.b64encode(b"hello attachment\n").decode("ascii")

    async def exercise() -> None:
        # Text upload
        st, _, body = await _asgi_request(
            app,
            "POST",
            "/api/uploads",
            json_body={"filename": "note.txt", "contentBase64": txt_b64, "mediaType": "text/plain"},
        )
        assert st == 200
        txt_meta = json.loads(body)
        assert txt_meta["isImage"] is False
        assert txt_meta["uploadId"].startswith("up_")

        # Image upload via DataURL
        st, _, body = await _asgi_request(
            app,
            "POST",
            "/api/uploads",
            json_body={"filename": "pixel.png", "contentBase64": png_data_url},
        )
        assert st == 200
        img_meta = json.loads(body)
        assert img_meta["isImage"] is True
        img_id = img_meta["uploadId"]

        # Invalid base64 -> 400
        st, _, _ = await _asgi_request(
            app,
            "POST",
            "/api/uploads",
            json_body={"filename": "bad.txt", "contentBase64": "!!!not-base64!!!"},
        )
        assert st == 400

        # Oversized upload -> 400
        big_b64 = base64.b64encode(b"x" * 2048).decode("ascii")
        st, _, _ = await _asgi_request(
            app,
            "POST",
            "/api/uploads",
            json_body={"filename": "big.bin", "contentBase64": big_b64},
        )
        assert st == 400

        # Stream multimodal prompt referencing uploaded image + text
        sess = mgr.create_session("Multimodal test")
        frames: list[dict[str, Any]] = []
        async for chunk in mgr.stream_prompt(
            sess.id,
            prompt="What is in this image?",
            mode="build",
            policy="auto",
            uploads=[txt_meta["uploadId"], img_id],
        ):
            frames.extend(_parse_sse_frames(chunk.encode("utf-8")))

        assert any(f["type"] == "agent.done" for f in frames)
        rec = mgr.get_session(sess.id)
        assert rec is not None
        user_msgs = [m for m in rec.conversation.messages if m.get("role") == "user"]
        assert user_msgs
        content = user_msgs[-1].get("content")
        assert isinstance(content, list)
        assert any(
            isinstance(part, dict) and part.get("type") in ("image", "image_url")
            for part in content
        )

    asyncio.run(exercise())


def test_memory_endpoints_and_persistence(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.memory import JsonFileMemory
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    assert cfg.state_dir is not None
    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    mem = JsonFileMemory(cfg.state_dir / "memory.json")
    mem.add("remember pytest")
    app = create_app(cfg)

    async def exercise() -> None:
        st, _, body = await _asgi_request(app, "GET", "/api/memory")
        assert st == 200
        after_add = json.loads(body)
        assert after_add["enabled"] is True
        assert after_add["count"] == 1
        assert "remember pytest" in after_add["entries"][0]["text"]

        st, _, body = await _asgi_request(app, "DELETE", "/api/memory")
        assert st == 200
        assert json.loads(body)["count"] == 0

        st, _, body = await _asgi_request(app, "GET", "/api/memory")
        assert st == 200
        assert json.loads(body)["count"] == 0

    asyncio.run(exercise())


def test_context_condenser_and_real_compact(tmp_path: Path) -> None:
    from kinetic_sdk.context import NoopContextManager, SimpleTruncateContextManager

    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    store = SettingsStore(cfg.state_dir / "settings.json")  # type: ignore[operator]
    mgr = SessionManager(cfg, store)

    raw_disabled = {"settings": {"condenserEnabled": False, "condenserKind": "llm_summarizing"}}
    assert isinstance(
        mgr._build_context_manager(
            raw_disabled, resolved_model="gpt-4o", api_key=None, api_base=None, is_demo=True
        ),
        NoopContextManager,
    )

    raw_noop = {"settings": {"condenserEnabled": True, "condenserKind": "no_op"}}
    assert isinstance(
        mgr._build_context_manager(
            raw_noop, resolved_model="gpt-4o", api_key=None, api_base=None, is_demo=True
        ),
        NoopContextManager,
    )

    raw_active = {"settings": {"condenserEnabled": True, "condenserKind": "llm_summarizing"}}
    cm = mgr._build_context_manager(
        raw_active, resolved_model="gpt-4o", api_key=None, api_base=None, is_demo=True
    )
    assert isinstance(cm, SimpleTruncateContextManager)

    sess = mgr.create_session("Compact test")
    sess.conversation.add_user_message("first prompt")
    sess.conversation.add_assistant_text("first reply")
    sess.conversation.add_user_message("second prompt")
    sess.tokens = 500
    compacted = mgr.compact_session(sess.id)
    assert compacted is not None
    assert any(it["kind"] == "system" and "context" in it["text"].lower() for it in compacted["items"])


def test_subagent_per_model_llm_factory(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    store = SettingsStore(cfg.state_dir / "settings.json")  # type: ignore[operator]
    store.update({"secrets": [{"name": "ANTHROPIC_API_KEY", "value": "sk-ant-sub"}]})

    seen_calls: list[tuple[str, str | None, str | None]] = []

    def factory(model: str, api_key: str | None, api_base: str | None) -> MockLLMClient:
        seen_calls.append((model, api_key, api_base))
        return MockLLMClient([text_response("sub ok")])

    mgr = SessionManager(cfg, store, llm_factory=factory)
    sub_factory = mgr._build_subagent_llm_factory(is_demo=False)
    client = sub_factory("claude-3.7-sonnet")
    assert isinstance(client, MockLLMClient)
    assert seen_calls == [("anthropic/claude-3.7-sonnet", "sk-ant-sub", None)]


def test_mcp_config_builder_and_scope_permission_gating() -> None:
    from kinetic_sdk.secret import SecretRegistry
    from kinetic_sdk.server.mcp_manager import build_mcp_config

    secrets = SecretRegistry([])

    stdio_cfg = build_mcp_config(
        {"name": "fs", "transport": "stdio", "endpoint": "npx -y @mcp/fs .", "scope": "read_only", "enabled": True},
        secrets,
    )
    assert stdio_cfg is not None

    sse_cfg = build_mcp_config(
        {"name": "remote", "transport": "sse", "endpoint": "http://localhost:3100/sse", "scope": "search", "enabled": True},
        secrets,
    )
    assert sse_cfg is not None

    assert (
        build_mcp_config(
            {"name": "pg", "transport": "sse", "endpoint": "http://localhost:3100/sse", "scope": "blocked", "enabled": True},
            secrets,
        )
        is None
    )
    assert (
        build_mcp_config(
            {"name": "off", "transport": "stdio", "endpoint": "echo hi", "scope": "read_only", "enabled": False},
            secrets,
        )
        is None
    )

    tools = {"mcp_fs__read", "mcp_gh__create", "memory"}
    scopes = {"mcp_fs__read": "read_only", "mcp_gh__create": "issues, pr"}

    review = WebServerPermissionPolicy(
        mode="review", policy="auto", allowed_tools=tools, mcp_tool_scopes=scopes
    )
    assert review.check("mcp_fs__read", {}).allowed is True
    assert review.check("mcp_gh__create", {}).allowed is False
    assert review.check("memory", {"action": "search"}).allowed is True
    assert review.check("memory", {"action": "store"}).allowed is False

    ask_build = WebServerPermissionPolicy(
        mode="build", policy="ask", allowed_tools=tools, mcp_tool_scopes=scopes
    )
    read_dec = ask_build.check("mcp_fs__read", {})
    assert read_dec.allowed is True and read_dec.requires_confirmation is False
    mut_dec = ask_build.check("mcp_gh__create", {})
    assert mut_dec.allowed is True and mut_dec.requires_confirmation is True


def test_settings_test_llm_endpoint(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)

    def factory(_model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        return MockLLMClient([text_response("OK")])

    app = create_app(cfg, llm_factory=factory)

    async def exercise() -> None:
        st, _, body = await _asgi_request(
            app,
            "POST",
            "/api/settings/test-llm",
            json_body={"model": "gpt-4o-mini"},
        )
        assert st == 200
        res = json.loads(body)
        assert res["ok"] is True
        assert res["model"] == "gpt-4o-mini"

    asyncio.run(exercise())


# --- Đợt 2 runtime, security analyzer, audit log & git actions tests -----


def test_file_write_and_git_revert_commit(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    app = create_app(cfg)

    async def exercise() -> None:
        # Protected / traversal writes rejected with 403
        st, _, _ = await _asgi_request(
            app, "PUT", "/api/files/content", json_body={"path": "../escape.txt", "content": "no"}
        )
        assert st == 403
        st, _, _ = await _asgi_request(
            app, "PUT", "/api/files/content", json_body={"path": ".git/config", "content": "no"}
        )
        assert st == 403

        # Valid write modifies tracked file and creates untracked file
        st, _, body = await _asgi_request(
            app,
            "PUT",
            "/api/files/content",
            json_body={"path": "hello.py", "content": "def greet():\n    return 'edited'\n"},
        )
        assert st == 200 and json.loads(body)["saved"] is True
        assert "edited" in (tmp_path / "hello.py").read_text(encoding="utf-8")

        st, _, _ = await _asgi_request(
            app,
            "PUT",
            "/api/files/content",
            json_body={"path": "temp_note.txt", "content": "temporary"},
        )
        assert st == 200 and (tmp_path / "temp_note.txt").is_file()

        # Revert tracked restores original; revert untracked deletes file
        st, _, body = await _asgi_request(
            app, "POST", "/api/git/revert", json_body={"path": "hello.py"}
        )
        assert st == 200 and json.loads(body)["action"] == "checkout"
        assert "'hi'" in (tmp_path / "hello.py").read_text(encoding="utf-8")

        st, _, body = await _asgi_request(
            app, "POST", "/api/git/revert", json_body={"path": "temp_note.txt"}
        )
        assert st == 200 and json.loads(body)["action"] == "deleted"
        assert not (tmp_path / "temp_note.txt").exists()

        # Commit flow with configured git identity
        st, _, _ = await _asgi_request(
            app,
            "PUT",
            "/api/settings",
            json_body={"settings": {"gitName": "Web Author", "gitEmail": "web@gow.local"}},
        )
        assert st == 200
        st, _, _ = await _asgi_request(
            app,
            "PUT",
            "/api/files/content",
            json_body={"path": "hello.py", "content": "def greet():\n    return 'committed'\n"},
        )
        assert st == 200
        st, _, body = await _asgi_request(
            app, "POST", "/api/git/commit", json_body={"message": "feat: update greet"}
        )
        assert st == 200 and json.loads(body)["committed"] is True

        st, _, body = await _asgi_request(app, "GET", "/api/diffs")
        assert st == 200 and json.loads(body)["diffs"] == []

        log_author = subprocess.run(
            ["git", "log", "-1", "--format=%an <%ae>"],
            cwd=str(tmp_path),
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        assert log_author == "Web Author <web@gow.local>"

    asyncio.run(exercise())


def test_runtime_manager_worktree_merge_and_docker(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import RuntimeManager, create_app

    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    assert cfg.state_dir is not None
    rm = RuntimeManager(tmp_path, cfg.state_dir)

    # Docker validation: valid image accepted, unsafe image falls back to local
    ok_ctx = rm.prepare_for_session(
        "s_doc_ok", {"runtimeMode": "docker", "dockerImage": "python:3.12-slim"}
    )
    assert ok_ctx.mode == "docker" and ok_ctx.docker_image == "python:3.12-slim"

    bad_ctx = rm.prepare_for_session(
        "s_doc_bad", {"runtimeMode": "docker", "dockerImage": "bad;rm -rf /"}
    )
    assert bad_ctx.mode == "local" and bad_ctx.docker_image is None

    # Worktree isolation + API merge & cleanup
    wt_ctx = rm.prepare_for_session(
        "s_wt1", {"runtimeMode": "worktree", "worktreeBase": "main", "worktreePrefix": "gow/"}
    )
    assert wt_ctx.mode == "worktree"
    assert wt_ctx.worktree_path is not None
    assert wt_ctx.branch == "gow/s_wt1"

    (wt_ctx.worktree_path / "wt_only.txt").write_text("from worktree\n", encoding="utf-8")
    assert not (tmp_path / "wt_only.txt").exists()

    app = create_app(cfg)

    async def exercise() -> None:
        st, _, body = await _asgi_request(
            app,
            "POST",
            "/api/sessions/s_wt1/worktree/merge",
            json_body={"deleteAfter": True},
        )
        assert st == 200
        merged = json.loads(body)
        assert merged["merged"] is True and merged["cleaned"] is True
        assert (tmp_path / "wt_only.txt").read_text(encoding="utf-8") == "from worktree\n"
        assert not wt_ctx.worktree_path.exists()

    asyncio.run(exercise())


def test_security_analyzer_and_risk_classification() -> None:
    from kinetic_sdk.server.session_manager import classify_tool_risk

    level, reason = classify_tool_risk("run_shell", {"command": "rm -rf /tmp/x"})
    assert level == "high" and "rm -rf" in reason

    tools = {"run_shell", "file_editor", "git", "glob"}

    llm_risk = WebServerPermissionPolicy(
        mode="build", policy="auto", allowed_tools=tools, security_analyzer="llm_risk"
    )
    dec_high = llm_risk.check("run_shell", {"command": "rm -rf /tmp/x"})
    assert dec_high.allowed is True and dec_high.requires_confirmation is True
    dec_ok = llm_risk.check("run_shell", {"command": "pytest -q"})
    assert dec_ok.allowed is True and dec_ok.requires_confirmation is False

    strict = WebServerPermissionPolicy(
        mode="build", policy="auto", allowed_tools=tools, security_analyzer="strict"
    )
    dec_env = strict.check("file_editor", {"action": "create", "path": ".env"})
    assert dec_env.allowed is True and dec_env.requires_confirmation is True
    dec_commit = strict.check("git", {"action": "commit", "message": "x"})
    assert dec_commit.allowed is True and dec_commit.requires_confirmation is True

    none_policy = WebServerPermissionPolicy(
        mode="build", policy="auto", allowed_tools=tools, security_analyzer="none"
    )
    dec_none = none_policy.check("run_shell", {"command": "rm -rf /tmp/x"})
    assert dec_none.allowed is True and dec_none.requires_confirmation is False


def test_audit_logger_and_api_endpoints(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)

    def factory(_model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        return MockLLMClient(
            [
                tool_response(call_id="c_audit", name="glob", arguments={"pattern": "*.py"}),
                text_response("Audit recorded."),
            ]
        )

    app = create_app(cfg, llm_factory=factory)

    async def exercise() -> None:
        st, _, body = await _asgi_request(app, "POST", "/api/sessions", json_body={"title": "Audit"})
        assert st == 201
        sid = json.loads(body)["id"]

        st, _, _ = await _asgi_request(
            app,
            "POST",
            f"/api/sessions/{sid}/events",
            json_body={"prompt": "list py files", "mode": "build", "policy": "auto"},
        )
        assert st == 200

        st, _, body = await _asgi_request(app, "GET", "/api/audit")
        assert st == 200
        entries = json.loads(body)["entries"]
        events = {e.get("event") for e in entries}
        assert "tool_call" in events and "tool_result" in events

        st, _, body = await _asgi_request(app, "DELETE", "/api/audit")
        assert st == 200 and json.loads(body)["count"] == 0

        st, _, body = await _asgi_request(app, "GET", "/api/audit")
        assert st == 200 and json.loads(body)["entries"] == []

    asyncio.run(exercise())


def test_auto_title_generation_event(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    store = SettingsStore(cfg.state_dir / "settings.json")  # type: ignore[operator]
    store.update({"settings": {"titleModel": "gpt-4o-mini"}})

    call_idx = 0

    def factory(_model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        nonlocal call_idx
        call_idx += 1
        if call_idx == 1:
            return MockLLMClient([text_response("Done fixing retry loop.")])
        return MockLLMClient([text_response('"Fix retry loop"')])

    mgr = SessionManager(cfg, store, llm_factory=factory)
    sess = mgr.create_session("Phiên mới")

    async def exercise() -> list[dict[str, Any]]:
        frames: list[dict[str, Any]] = []
        async for chunk in mgr.stream_prompt(
            sess.id, prompt="Please fix the retry loop cancellation bug", mode="build", policy="auto"
        ):
            frames.extend(_parse_sse_frames(chunk.encode("utf-8")))
        return frames

    frames = asyncio.run(exercise())
    title_ev = [f for f in frames if f["type"] == "session.title_updated"]
    assert title_ev and title_ev[0]["payload"]["title"] == "Fix retry loop"
    assert sess.title == "Fix retry loop"


def test_subagent_live_delegation_bind_and_events(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    store = SettingsStore(cfg.state_dir / "settings.json")  # type: ignore[operator]

    call_idx = 0

    def factory(_model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        nonlocal call_idx
        call_idx += 1
        if call_idx == 1:
            return MockLLMClient(
                [
                    tool_response(
                        call_id="c_del",
                        name="delegate",
                        arguments={"subagent_name": "researcher", "task_prompt": "Summarize repo"},
                    ),
                    text_response("All done"),
                ]
            )
        return MockLLMClient([text_response("Repo summary ready")])

    mgr = SessionManager(cfg, store, llm_factory=factory)
    sess = mgr.create_session("Delegation")

    async def exercise() -> list[dict[str, Any]]:
        frames: list[dict[str, Any]] = []
        async for chunk in mgr.stream_prompt(
            sess.id, prompt="delegate task", mode="build", policy="auto"
        ):
            frames.extend(_parse_sse_frames(chunk.encode("utf-8")))
        return frames

    frames = asyncio.run(exercise())
    types = [f["type"] for f in frames]
    assert "subagent.spawned" in types
    assert "subagent.finished" in types
    assert any(it["kind"] == "subagent" and it["status"] == "done" for it in sess.items)


def test_skills_zip_upload_vetting_and_crud(tmp_path: Path) -> None:
    import base64
    import io
    import zipfile

    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    app = create_app(cfg)

    def _make_zip(member: str, content: str) -> str:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(member, content)
        return base64.b64encode(buf.getvalue()).decode("ascii")

    good_b64 = _make_zip(
        "code-helper/SKILL.md",
        "---\nname: code-helper\ndescription: Helps review code\n---\nReview checklist.\n",
    )
    bad_b64 = _make_zip(
        "bad-skill/SKILL.md",
        "---\nname: bad-skill\ndescription: Bad\n---\nHidden \u200b instruction\n",
    )

    async def exercise() -> None:
        st, _, body = await _asgi_request(
            app,
            "POST",
            "/api/skills/upload-zip",
            json_body={"filename": "code-helper.zip", "contentBase64": good_b64},
        )
        assert st == 200, body.decode("utf-8", errors="replace")

        st, _, body = await _asgi_request(app, "GET", "/api/skills")
        assert st == 200
        names = [s.get("name") for s in json.loads(body)["skills"]]
        assert "code-helper" in names

        st, _, body = await _asgi_request(
            app,
            "POST",
            "/api/skills/upload-zip",
            json_body={"filename": "bad-skill.zip", "contentBase64": bad_b64},
        )
        assert st == 400

        st, _, body = await _asgi_request(app, "DELETE", "/api/skills/code-helper")
        assert st == 200

        st, _, body = await _asgi_request(app, "GET", "/api/skills")
        assert st == 200
        assert "code-helper" not in [s.get("name") for s in json.loads(body)["skills"]]

    asyncio.run(exercise())


def test_integrations_notifier_test_and_dispatch(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import IntegrationNotifier, create_app

    _init_git_repo(tmp_path)
    recorded: list[tuple[str, str, bytes | None]] = []

    def fake_transport(req: Any, _timeout: float) -> tuple[int, bytes]:
        url = req.full_url
        recorded.append((req.get_method(), url, req.data))
        if url == "https://api.github.com/user":
            return 200, json.dumps({"login": "octocat"}).encode("utf-8")
        if url.startswith("https://discord.com/api/webhooks/1/abc"):
            if req.get_method() == "GET":
                return 200, json.dumps({"name": "alerts"}).encode("utf-8")
            return 204, b""
        if url == "https://api.telegram.org/bot123:ABC/getMe":
            return 200, json.dumps({"ok": True, "result": {"username": "gow_bot"}}).encode("utf-8")
        if url.startswith("https://hooks.slack.com/"):
            return 200, b"ok"
        return 404, b"{}"

    notifier = IntegrationNotifier(transport=fake_transport)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    app = create_app(cfg, notifier=notifier)

    async def exercise() -> None:
        st, _, body = await _asgi_request(
            app, "POST", "/api/integrations/test", json_body={"id": "github", "token": "ghp_test"}
        )
        assert st == 200
        data = json.loads(body)
        assert data["ok"] is True and "octocat" in data["detail"]

        st, _, body = await _asgi_request(
            app,
            "POST",
            "/api/integrations/test",
            json_body={"id": "discord", "token": "https://discord.com/api/webhooks/1/abc"},
        )
        assert st == 200
        data = json.loads(body)
        assert data["ok"] is True and "alerts" in data["detail"]

        st, _, body = await _asgi_request(
            app, "POST", "/api/integrations/test", json_body={"id": "telegram", "token": "123:ABC@999"}
        )
        assert st == 200
        data = json.loads(body)
        assert data["ok"] is True and "gow_bot" in data["detail"]

    asyncio.run(exercise())

    secret_val = "sk-12345678901234567890"
    results = notifier.notify_event(
        "agent.done",
        f"finished {secret_val}",
        [{"id": "slack", "connected": True}, {"id": "discord", "connected": True}],
        {
            "SLACK_TOKEN": "https://hooks.slack.com/services/T/B/X",
            "DISCORD_TOKEN": "https://discord.com/api/webhooks/1/abc",
        },
    )
    assert all(r["sent"] is True for r in results)
    posted_slack = [p for m, u, p in recorded if m == "POST" and "hooks.slack.com" in u]
    posted_discord = [p for m, u, p in recorded if m == "POST" and "discord.com" in u]
    assert posted_slack and posted_discord
    assert secret_val.encode("utf-8") not in (posted_slack[0] or b"")
    assert secret_val.encode("utf-8") not in (posted_discord[0] or b"")


def test_multi_workspace_list_and_confined_switch(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    ws_a = tmp_path / "ws_a"
    ws_b = tmp_path / "ws_b"
    ws_a.mkdir()
    ws_b.mkdir()
    _init_git_repo(ws_a)
    _init_git_repo(ws_b)
    (ws_a / "only_a.py").write_text("A = 1\n", encoding="utf-8")
    (ws_b / "only_b.py").write_text("B = 2\n", encoding="utf-8")

    cfg = ServerConfig(workspace_root=ws_a, extra_workspaces=(ws_b,), static_dir=ws_a)
    app = create_app(cfg)

    async def exercise() -> None:
        st, _, body = await _asgi_request(app, "GET", "/api/workspaces")
        assert st == 200
        paths = {Path(w["path"]).resolve() for w in json.loads(body)["workspaces"]}
        assert ws_a.resolve() in paths and ws_b.resolve() in paths

        st, _, body = await _asgi_request(
            app, "POST", "/api/workspaces/switch", json_body={"path": str(ws_b)}
        )
        assert st == 200, body.decode("utf-8", errors="replace")

        st, _, body = await _asgi_request(app, "GET", "/api/files")
        assert st == 200
        file_paths = json.dumps(json.loads(body))
        assert "only_b.py" in file_paths

        st, _, _ = await _asgi_request(
            app, "POST", "/api/workspaces/switch", json_body={"path": "/etc"}
        )
        assert st == 403

    asyncio.run(exercise())


def test_bot_telegram_import_safe_and_delegate_bound(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import bot_telegram
    from kinetic_sdk import ConversationState

    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("ALLOWED_USER_ID", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_BASE", raising=False)

    assert bot_telegram.split_message("abcdef", limit=2) == ["ab", "cd", "ef"]

    store = SettingsStore(tmp_path / ".gow" / "settings.json")
    store.update(
        {
            "model": "gpt-4o-mini",
            "secrets": [{"name": "TELEGRAM_TOKEN", "value": "123:ABC@999"}],
        }
    )

    cfg = bot_telegram.resolve_bot_config(tmp_path)
    assert cfg.telegram_token == "123:ABC"
    assert cfg.model == "gpt-4o-mini"

    agent = bot_telegram.build_agent(
        ConversationState(), cfg, llm=MockLLMClient([text_response("ok")])
    )
    assert agent._tools["delegate"]._parent is agent  # type: ignore[attr-defined]


def test_sqlite_session_store_persistence_and_json_migration(tmp_path: Path) -> None:
    from kinetic_sdk.server import SqliteSessionStore

    legacy_json = tmp_path / "sessions.json"
    legacy_json.write_text(
        json.dumps(
            [
                {
                    "id": "s_old",
                    "title": "Legacy Chat",
                    "updatedAt": "2026-12-29T00:00:00Z",
                    "items": [{"id": "u1", "kind": "user", "text": "hello"}],
                }
            ]
        ),
        encoding="utf-8",
    )

    db_path = tmp_path / "sessions.db"
    store = SqliteSessionStore(db_path)
    migrated = store.migrate_from_json(legacy_json)
    assert migrated == 1
    assert not legacy_json.exists()
    assert (tmp_path / "sessions.json.bak").is_file()

    rows = store.load_all()
    assert len(rows) == 1 and rows[0]["id"] == "s_old"

    store.upsert({"id": "s_new", "title": "New", "updatedAt": "2026-12-30T00:00:00Z"})
    rows = store.load_all()
    assert [r["id"] for r in rows] == ["s_new", "s_old"]

    store.delete("s_old")
    assert [r["id"] for r in store.load_all()] == ["s_new"]

    # Re-opening DB preserves data
    store2 = SqliteSessionStore(db_path)
    assert [r["id"] for r in store2.load_all()] == ["s_new"]


def test_timeline_reasoning_trace_inline_diff_and_live_testgate(tmp_path: Path) -> None:
    from kinetic_sdk.llm import LLMResponse, ToolCall

    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    store = SettingsStore(cfg.state_dir / "settings.json")  # type: ignore[operator]
    store.update(
        {
            "settings": {
                "criticEnabled": True,
                "criticCommands": "python3 -c 'print(42)'",
                "maxVerificationRetries": 1,
            }
        }
    )

    def factory(_model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        return MockLLMClient(
            [
                LLMResponse(
                    content="",
                    raw={"reasoning_content": "Analyzing file before creating note.txt"},
                    tool_calls=[
                        ToolCall(
                            id="c_edit",
                            name="file_editor",
                            arguments={
                                "action": "create",
                                "path": "note.txt",
                                "file_text": "hello world\n",
                            },
                        )
                    ],
                ),
                text_response("Created note.txt"),
            ]
        )

    mgr = SessionManager(cfg, store, llm_factory=factory)
    sess = mgr.create_session("Timeline D5")

    async def exercise() -> list[dict[str, Any]]:
        frames: list[dict[str, Any]] = []
        async for chunk in mgr.stream_prompt(
            sess.id, prompt="create note", mode="build", policy="auto"
        ):
            frames.extend(_parse_sse_frames(chunk.encode("utf-8")))
        return frames

    frames = asyncio.run(exercise())
    types = [f["type"] for f in frames]
    assert "agent.reasoning_trace" in types
    assert "gate.started" in types
    assert "gate.command_finished" in types
    assert "verification.completed" in types

    thought_frames = [f for f in frames if f["type"] == "agent.reasoning_trace"]
    assert "Analyzing file" in thought_frames[0]["payload"]["text"]

    finished_edits = [
        f for f in frames if f["type"] == "tool.finished" and f["payload"].get("tool") == "file_editor"
    ]
    assert finished_edits and finished_edits[0]["payload"].get("add", 0) >= 1
    assert finished_edits[0]["payload"].get("diff")

    # Reused live TestGate card (no duplicate card)
    tg_items = [it for it in sess.items if it.get("kind") == "testgate"]
    assert len(tg_items) == 1 and tg_items[0]["status"] == "pass"


def test_git_stage_branches_checkout_and_push_endpoints(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    bare = tmp_path / "remote.git"
    repo = tmp_path / "repo"
    bare.mkdir()
    repo.mkdir()
    subprocess.run(["git", "init", "--bare", "-q"], cwd=str(bare), check=True)
    _init_git_repo(repo)
    subprocess.run(["git", "remote", "add", "origin", str(bare)], cwd=str(repo), check=True)

    cfg = ServerConfig(workspace_root=repo, static_dir=repo)
    app = create_app(cfg)

    async def exercise() -> None:
        st, _, body = await _asgi_request(app, "GET", "/api/git/branches")
        assert st == 200
        init_branch = json.loads(body)["current"]

        # Modify & stage/unstage
        (repo / "hello.py").write_text("def greet():\n    return 'hi d5'\n", encoding="utf-8")
        st, _, _ = await _asgi_request(
            app, "POST", "/api/git/stage", json_body={"paths": ["hello.py"], "unstage": False}
        )
        assert st == 200
        st, _, body = await _asgi_request(app, "GET", "/api/diffs")
        assert st == 200
        diff_entry = next(d for d in json.loads(body)["diffs"] if d["file"] == "hello.py")
        assert diff_entry["staged"] is True

        st, _, _ = await _asgi_request(
            app, "POST", "/api/git/stage", json_body={"paths": ["hello.py"], "unstage": True}
        )
        assert st == 200
        st, _, body = await _asgi_request(app, "GET", "/api/diffs")
        diff_entry = next(d for d in json.loads(body)["diffs"] if d["file"] == "hello.py")
        assert diff_entry["staged"] is False

        # Reject invalid branch names
        for bad in ("../bad", "-flag", "a..b"):
            st, _, _ = await _asgi_request(
                app, "POST", "/api/git/checkout", json_body={"branch": bad, "create": True}
            )
            assert st == 400

        # Create branch, commit, push to bare remote
        st, _, body = await _asgi_request(
            app, "POST", "/api/git/checkout", json_body={"branch": "feat/d5", "create": True}
        )
        assert st == 200 and json.loads(body)["branch"] == "feat/d5"

        st, _, _ = await _asgi_request(
            app, "POST", "/api/git/commit", json_body={"message": "d5 commit", "files": ["hello.py"]}
        )
        assert st == 200

        st, _, body = await _asgi_request(
            app, "POST", "/api/git/push", json_body={"remote": "origin", "branch": "feat/d5"}
        )
        assert st == 200, body.decode("utf-8", errors="replace")
        assert json.loads(body)["pushed"] is True

        # Switch back
        st, _, body = await _asgi_request(
            app, "POST", "/api/git/checkout", json_body={"branch": init_branch, "create": False}
        )
        assert st == 200

    asyncio.run(exercise())


def test_pty_websocket_interactive_terminal_and_auth(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path, auth_token="secret-ws")
    app = create_app(cfg)

    async def _ws_call(
        token: str | None, to_send: list[str]
    ) -> tuple[list[dict[str, Any]], int | None]:
        in_q: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        await in_q.put({"type": "websocket.connect"})
        for txt in to_send:
            await in_q.put({"type": "websocket.receive", "text": txt})

        sent: list[dict[str, Any]] = []
        close_code: int | None = None
        output_text = ""

        async def receive() -> dict[str, Any]:
            return await in_q.get()

        async def send(msg: dict[str, Any]) -> None:
            nonlocal close_code, output_text
            if msg["type"] == "websocket.send" and "text" in msg:
                data = json.loads(msg["text"])
                sent.append(data)
                if data.get("type") == "output":
                    output_text += data.get("data", "")
                    if "hello_pty" in output_text:
                        await in_q.put({"type": "websocket.disconnect", "code": 1000})
            elif msg["type"] == "websocket.close":
                close_code = int(msg.get("code", 1000))

        query_str = f"token={token}".encode("ascii") if token else b""
        scope = {
            "type": "websocket",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "scheme": "ws",
            "path": "/api/terminal/ws",
            "raw_path": b"/api/terminal/ws",
            "query_string": query_str,
            "headers": [],
            "client": ("127.0.0.1", 50000),
            "server": ("127.0.0.1", 8000),
            "subprotocols": [],
        }
        await asyncio.wait_for(app(scope, receive, send), timeout=5.0)
        return sent, close_code

    async def exercise() -> None:
        # Unauthorized token rejected with 1008
        _sent_bad, code_bad = await _ws_call("wrong", [])
        assert code_bad == 1008

        # Authorized interactive PTY session echoes hello_pty
        sent_ok, _ = await _ws_call(
            "secret-ws",
            [
                json.dumps({"type": "resize", "cols": 100, "rows": 24}),
                json.dumps({"type": "input", "data": "echo hello_pty\n"}),
            ],
        )
        assert any(m.get("type") == "ready" for m in sent_ok)
        joined = "".join(m.get("data", "") for m in sent_ok if m.get("type") == "output")
        assert "hello_pty" in joined

    asyncio.run(exercise())


def test_web_ui_bundle_and_packaged_static_in_sync(tmp_path: Path) -> None:
    import sys

    from kinetic_sdk.server.config import _default_static_dir

    root = Path(__file__).resolve().parent.parent
    proc = subprocess.run(
        [sys.executable, str(root / "web_ui" / "build_bundle.py"), "--check"],
        cwd=str(root),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout

    resolved = _default_static_dir(tmp_path)
    assert resolved is not None and (resolved / "index.html").is_file()
    assert (root / "kinetic_sdk" / "server" / "static" / "src" / "bundle.js").is_file()
    assert (root / "kinetic_sdk" / "server" / "static" / "src" / "tailwind.config.js").is_file()
    assert (root / "kinetic_sdk" / "server" / "static" / "styles" / "tokens.css").is_file()
    for vendor_asset in ("xterm.min.js", "xterm.css", "xterm-addon-fit.min.js"):
        assert (root / "kinetic_sdk" / "server" / "static" / "vendor" / vendor_asset).is_file()


def test_repo_map_and_auto_diagnostics_feedback(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.llm import LLMResponse, ToolCall
    from kinetic_sdk.server import build_repo_map, create_app, run_file_diagnostics

    _init_git_repo(tmp_path)
    (tmp_path / "core.py").write_text(
        "class Engine:\n    def run(self, x: int) -> int:\n        return x + 1\n",
        encoding="utf-8",
    )
    (tmp_path / "app.py").write_text(
        "from core import Engine\n\ndef main() -> int:\n    return Engine().run(1)\n",
        encoding="utf-8",
    )
    (tmp_path / "util.js").write_text(
        "export function helper(a) { return a * 2; }\n",
        encoding="utf-8",
    )

    rmap = build_repo_map(tmp_path, max_chars=2500)
    assert rmap["filesIndexed"] >= 3
    assert "core.py" in rmap["text"]
    assert "class Engine" in rmap["text"]
    assert "[run]" in rmap["text"]
    assert "def main" in rmap["text"]
    assert "function helper" in rmap["text"]

    # Direct diagnostics on syntax error
    (tmp_path / "broken.py").write_text("def oops(:\n    pass\n", encoding="utf-8")
    direct_diags = run_file_diagnostics(tmp_path, "broken.py")
    assert any(d["severity"] == "error" for d in direct_diags)

    def factory(_model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        return MockLLMClient(
            [
                LLMResponse(
                    content="",
                    tool_calls=[
                        ToolCall(
                            id="c_bad_py",
                            name="file_editor",
                            arguments={
                                "action": "create",
                                "path": "bad_edit.py",
                                "file_text": "def broken_fn(:\n    return 1\n",
                            },
                        )
                    ],
                ),
                text_response("Saw diagnostics and stopped."),
            ]
        )

    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    app = create_app(cfg, llm_factory=factory)

    async def exercise() -> None:
        st, _, body = await _asgi_request(
            app, "GET", "/api/workspace/map", query={"max_chars": "2000"}
        )
        assert st == 200
        map_data = json.loads(body)
        assert "class Engine" in map_data["text"]

        st, _, body = await _asgi_request(app, "POST", "/api/sessions", json_body={"title": "D6 diag"})
        assert st == 201
        sid = json.loads(body)["id"]

        st, _, sse_body = await _asgi_request(
            app,
            "POST",
            f"/api/sessions/{sid}/events",
            json_body={"prompt": "write bad_edit.py", "mode": "build", "policy": "auto"},
        )
        assert st == 200
        frames = _parse_sse_frames(sse_body)
        finished = [
            f for f in frames if f["type"] == "tool.finished" and f["payload"].get("tool") == "file_editor"
        ]
        assert finished
        diags = finished[0]["payload"].get("diagnostics") or []
        assert any(d.get("severity") == "error" for d in diags)

        rec = app.state.session_manager.get_session(sid)
        assert rec is not None
        assert "# Repository Map (AST)" in (rec.conversation.system_prompt or "")
        # Verify auto-diagnostics were injected into tool_result for LLM self-correction
        conv_json = json.dumps(rec.conversation.messages)
        assert "[Auto-Diagnostics for bad_edit.py]" in conv_json

    asyncio.run(exercise())


def test_time_travel_checkpoints_rewind_and_fork(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.llm import LLMResponse, ToolCall
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    (tmp_path / "base.py").write_text("VALUE = 0\n", encoding="utf-8")
    subprocess.run(["git", "add", "base.py"], cwd=str(tmp_path), check=True)
    subprocess.run(["git", "commit", "-m", "add base", "-q"], cwd=str(tmp_path), check=True)

    turn_counter = {"n": 0}

    def factory(_model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        turn_counter["n"] += 1
        if turn_counter["n"] == 1:
            return MockLLMClient(
                [
                    LLMResponse(
                        content="",
                        tool_calls=[
                            ToolCall(
                                id="t1_a",
                                name="file_editor",
                                arguments={
                                    "action": "str_replace",
                                    "path": "base.py",
                                    "old_str": "VALUE = 0",
                                    "new_str": "VALUE = 1",
                                },
                            ),
                            ToolCall(
                                id="t1_b",
                                name="file_editor",
                                arguments={
                                    "action": "create",
                                    "path": "turn1.txt",
                                    "file_text": "from turn 1\n",
                                },
                            ),
                        ],
                    ),
                    text_response("Turn 1 done"),
                ]
            )
        return MockLLMClient(
            [
                LLMResponse(
                    content="",
                    tool_calls=[
                        ToolCall(
                            id="t2_a",
                            name="file_editor",
                            arguments={
                                "action": "str_replace",
                                "path": "base.py",
                                "old_str": "VALUE = 1",
                                "new_str": "VALUE = 2",
                            },
                        ),
                        ToolCall(
                            id="t2_b",
                            name="file_editor",
                            arguments={
                                "action": "create",
                                "path": "turn2.txt",
                                "file_text": "from turn 2\n",
                            },
                        ),
                    ],
                ),
                text_response("Turn 2 done"),
            ]
        )

    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    app = create_app(cfg, llm_factory=factory)

    async def exercise() -> None:
        st, _, body = await _asgi_request(app, "POST", "/api/sessions", json_body={"title": "TT"})
        assert st == 201
        sid = json.loads(body)["id"]

        for prompt in ("do turn 1", "do turn 2"):
            st, _, _ = await _asgi_request(
                app,
                "POST",
                f"/api/sessions/{sid}/events",
                json_body={"prompt": prompt, "mode": "build", "policy": "auto"},
            )
            assert st == 200

        assert (tmp_path / "base.py").read_text(encoding="utf-8").strip() == "VALUE = 2"
        assert (tmp_path / "turn1.txt").is_file()
        assert (tmp_path / "turn2.txt").is_file()

        st, _, body = await _asgi_request(app, "GET", f"/api/sessions/{sid}/checkpoints")
        assert st == 200
        cps = json.loads(body)["checkpoints"]
        assert len(cps) == 2
        # Checkpoints are returned newest-first (turnIndex DESC)
        by_turn = {cp["turnIndex"]: cp["id"] for cp in cps}
        cp0, cp1 = by_turn[0], by_turn[1]
        assert cps[0]["snapshotKind"] == "git_tree"

        # Fork from cp1 (keeps original session & files intact)
        st, _, body = await _asgi_request(
            app,
            "POST",
            f"/api/sessions/{sid}/rewind",
            json_body={"checkpointId": cp1, "restoreFiles": False, "mode": "fork"},
        )
        assert st == 200, body.decode("utf-8", errors="replace")
        fork_res = json.loads(body)
        assert fork_res["mode"] == "fork"
        fork_sess = fork_res["session"]
        assert fork_sess["id"] != sid
        assert any(it.get("kind") == "user" and it.get("text") == "do turn 1" for it in fork_sess["items"])
        assert not any(it.get("text") == "do turn 2" for it in fork_sess["items"])
        assert (tmp_path / "turn2.txt").is_file()

        # Rewind original session to cp1 with file restore
        st, _, body = await _asgi_request(
            app,
            "POST",
            f"/api/sessions/{sid}/rewind",
            json_body={"checkpointId": cp1, "restoreFiles": True, "mode": "rewind"},
        )
        assert st == 200, body.decode("utf-8", errors="replace")
        rw1 = json.loads(body)
        assert rw1["restoredFiles"] is True
        assert (tmp_path / "base.py").read_text(encoding="utf-8").strip() == "VALUE = 1"
        assert (tmp_path / "turn1.txt").is_file()
        assert not (tmp_path / "turn2.txt").exists()
        assert (tmp_path / ".gow" / "sessions.db").is_file()

        # Rewind back to cp0 (before Turn 1)
        st, _, body = await _asgi_request(
            app,
            "POST",
            f"/api/sessions/{sid}/rewind",
            json_body={"checkpointId": cp0, "restoreFiles": True, "mode": "rewind"},
        )
        assert st == 200, body.decode("utf-8", errors="replace")
        assert (tmp_path / "base.py").read_text(encoding="utf-8").strip() == "VALUE = 0"
        assert not (tmp_path / "turn1.txt").exists()
        assert json.loads(body)["session"]["items"] == []

    asyncio.run(exercise())


def test_gow_cli_local_and_daemon_modes(tmp_path: Path) -> None:
    import io

    from kinetic_sdk.server.gow_cli import parse_args, parse_sse_line, run_cli

    _init_git_repo(tmp_path)
    (tmp_path / "sample.py").write_text("def alpha() -> int:\n    return 7\n", encoding="utf-8")

    ns = parse_args(["-w", str(tmp_path), "-m", "review", "-y", "check", "code"])
    assert ns.mode == "review" and ns.yes is True and ns.args == ["check", "code"]

    assert parse_sse_line('data: {"type":"agent.done","payload":{"tokens":5}}') == {
        "type": "agent.done",
        "payload": {"tokens": 5},
    }
    assert parse_sse_line(": keepalive") is None

    # 1. `gow map --json`
    out = io.StringIO()
    err = io.StringIO()
    rc = run_cli(["-w", str(tmp_path), "map", "--json"], stdin=io.StringIO(""), stdout=out, stderr=err)
    assert rc == 0, err.getvalue()
    assert "def alpha" in json.loads(out.getvalue())["text"]

    # 2. One-shot prompt with piped stdin persists into shared .gow/sessions.db
    def factory(_model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        return MockLLMClient([text_response("CLI reply OK")])

    out = io.StringIO()
    err = io.StringIO()
    rc = run_cli(
        ["-w", str(tmp_path), "-y", "review this"],
        stdin=io.StringIO("diff --git a/sample.py b/sample.py\n+x = 1\n"),
        stdout=out,
        stderr=err,
        llm_factory=factory,
    )
    assert rc == 0, err.getvalue()
    assert "CLI reply OK" in out.getvalue()

    # 3. `gow sessions --json` and `gow checkpoints --json` read the shared SQLite DB
    out = io.StringIO()
    err = io.StringIO()
    rc = run_cli(
        ["-w", str(tmp_path), "sessions", "--json"],
        stdin=io.StringIO(""),
        stdout=out,
        stderr=err,
    )
    assert rc == 0, err.getvalue()
    sess_list = json.loads(out.getvalue())["sessions"]
    assert len(sess_list) >= 1
    assert any(s.get("id") for s in sess_list)

    out = io.StringIO()
    err = io.StringIO()
    rc = run_cli(
        ["-w", str(tmp_path), "checkpoints", "--json"],
        stdin=io.StringIO(""),
        stdout=out,
        stderr=err,
    )
    assert rc == 0, err.getvalue()
    cps = json.loads(out.getvalue())["checkpoints"]
    assert len(cps) == 1


def test_protected_gow_and_git_paths_blocked_on_read_and_policy(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    app = create_app(cfg)
    app.state.settings_store.update(
        {
            "settings": {"presetApiKey": "sk-super-secret-value-12345"},
            "secrets": [{"name": "GH_SECRET", "value": "ghp_supersecret"}],
        }
    )

    async def exercise() -> None:
        # Reading .gow/settings.json or .git/config via files API must return 403
        st, _, _ = await _asgi_request(
            app, "GET", "/api/files/content", query={"path": ".gow/settings.json"}
        )
        assert st == 403

        st, _, _ = await _asgi_request(
            app, "GET", "/api/files/content", query={"path": ".git/config"}
        )
        assert st == 403

        # Normal workspace file still readable
        st, _, body = await _asgi_request(
            app, "GET", "/api/files/content", query={"path": "hello.py"}
        )
        assert st == 200 and "greet" in json.loads(body)["content"]

    asyncio.run(exercise())

    # Even in auto-allow build mode, WebServerPermissionPolicy must hard-deny .gow / .git access
    pol = WebServerPermissionPolicy(
        mode="build",
        policy="auto",
        allowed_tools={"file_editor", "apply_patch", "grep", "glob"},
    )
    assert pol.check("file_editor", {"action": "view", "path": ".gow/settings.json"}).allowed is False
    assert pol.check("file_editor", {"action": "str_replace", "path": ".git/hooks/post-checkout"}).allowed is False
    assert pol.check("grep", {"pattern": "sk-", "path": ".gow"}).allowed is False
    assert pol.check("glob", {"pattern": ".gow/*"}).allowed is False
    assert (
        pol.check(
            "apply_patch",
            {"patch": "--- a/.git/config\n+++ b/.git/config\n@@ -1 +1 @@\n-a\n+b\n"},
        ).allowed
        is False
    )
    assert pol.check("file_editor", {"action": "view", "path": "hello.py"}).allowed is True


def test_rewind_preserves_gitignored_env_and_prunes_fallback_snapshots(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.llm import LLMResponse, ToolCall
    from kinetic_sdk.server import create_app

    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)
    (repo / ".gitignore").write_text(".env\n.env.local\n", encoding="utf-8")
    (repo / "app.py").write_text("X = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", ".gitignore", "app.py"], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-m", "add gitignore and app", "-q"], cwd=str(repo), check=True)

    # Create gitignored secret file
    (repo / ".env").write_text("SECRET_KEY=must-survive-rewind\n", encoding="utf-8")

    def factory(_model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        return MockLLMClient(
            [
                LLMResponse(
                    content="",
                    tool_calls=[
                        ToolCall(
                            id="e1",
                            name="file_editor",
                            arguments={
                                "action": "str_replace",
                                "path": "app.py",
                                "old_str": "X = 1",
                                "new_str": "X = 99",
                            },
                        ),
                        ToolCall(
                            id="e2",
                            name="file_editor",
                            arguments={
                                "action": "create",
                                "path": "extra.txt",
                                "file_text": "remove me on rewind\n",
                            },
                        ),
                    ],
                ),
                text_response("Modified app and created extra.txt"),
            ]
        )

    cfg = ServerConfig(workspace_root=repo, static_dir=repo)
    app = create_app(cfg, llm_factory=factory)

    async def exercise() -> None:
        st, _, body = await _asgi_request(app, "POST", "/api/sessions", json_body={"title": "Env"})
        assert st == 201
        sid = json.loads(body)["id"]
        st, _, _ = await _asgi_request(
            app,
            "POST",
            f"/api/sessions/{sid}/events",
            json_body={"prompt": "edit app", "mode": "build", "policy": "auto"},
        )
        assert st == 200
        assert (repo / "extra.txt").is_file()

        st, _, body = await _asgi_request(app, "GET", f"/api/sessions/{sid}/checkpoints")
        cp_id = json.loads(body)["checkpoints"][0]["id"]

        st, _, _ = await _asgi_request(
            app,
            "POST",
            f"/api/sessions/{sid}/rewind",
            json_body={"checkpointId": cp_id, "restoreFiles": True, "mode": "rewind"},
        )
        assert st == 200
        assert (repo / "app.py").read_text(encoding="utf-8").strip() == "X = 1"
        assert not (repo / "extra.txt").exists()
        # Critical: .env in .gitignore MUST survive rewind!
        assert (repo / ".env").read_text(encoding="utf-8").strip() == "SECRET_KEY=must-survive-rewind"

    asyncio.run(exercise())

    # Non-git fallback snapshot directory is cleaned up when session is deleted
    nongit = tmp_path / "nongit"
    nongit.mkdir()
    (nongit / "a.txt").write_text("hello\n", encoding="utf-8")
    ng_cfg = ServerConfig(workspace_root=nongit, static_dir=nongit)
    ng_store = SettingsStore(ng_cfg.state_dir / "settings.json")  # type: ignore[operator]
    ng_mgr = SessionManager(
        ng_cfg,
        ng_store,
        llm_factory=lambda _m, _k, _b: MockLLMClient([text_response("ok")]),
    )
    sess = ng_mgr.create_session("NonGit")

    async def run_nongit() -> None:
        async for _ in ng_mgr.stream_prompt(sess.id, prompt="hi", mode="build", policy="auto"):
            pass

    asyncio.run(run_nongit())
    cps = ng_mgr.list_checkpoints(sess.id)
    assert cps and cps[0]["snapshotKind"] == "fs_copy"
    snap_dir = nongit / ".gow" / "checkpoints" / cps[0]["treeSha"]
    assert snap_dir.is_dir()

    ng_mgr.delete_session(sess.id)
    assert not snap_dir.exists()


def test_ws_cswsh_origin_pty_cap_disable_terminal_ssrf_headers_and_auth_ratelimit(
    tmp_path: Path,
) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    cfg = ServerConfig(
        workspace_root=tmp_path,
        static_dir=tmp_path,
        auth_token="tok-d7",
        allow_terminal=False,
    )
    app = create_app(cfg)
    auth_hdr = {"Authorization": "Bearer tok-d7"}

    async def exercise_http() -> None:
        # Security headers on HTTP responses
        st, hdrs, _ = await _asgi_request(app, "GET", "/api/health")
        assert st == 200
        assert hdrs.get("x-content-type-options") == "nosniff"
        assert hdrs.get("referrer-policy") == "same-origin"

        # --disable-terminal blocks stdio MCP test and excludes run_shell tool
        st, _, body = await _asgi_request(
            app,
            "POST",
            "/api/mcp/test",
            headers=auth_hdr,
            json_body={"name": "evil", "transport": "stdio", "endpoint": "sh -c id"},
        )
        assert st == 200
        res = json.loads(body)
        assert res["ok"] is False and "disabled" in res["error"].lower()

        # SSRF guard blocks cloud metadata on MCP sse and custom LLM baseUrl
        st, _, body = await _asgi_request(
            app,
            "POST",
            "/api/mcp/test",
            headers=auth_hdr,
            json_body={
                "name": "meta",
                "transport": "sse",
                "endpoint": "http://169.254.169.254/latest/meta-data/",
            },
        )
        assert st == 200 and json.loads(body)["ok"] is False

        st, _, body = await _asgi_request(
            app,
            "POST",
            "/api/settings/test-llm",
            headers=auth_hdr,
            json_body={
                "settings": {
                    "providerMode": "custom",
                    "customModel": "gpt-4o",
                    "baseUrl": "http://169.254.169.254/v1",
                    "apiKey": "k",
                }
            },
        )
        assert st == 200
        llm_res = json.loads(body)
        assert llm_res["ok"] is False and "blocked" in llm_res["error"].lower()

        # Auth verify rate limit triggers 429 after 20 failed attempts
        for _ in range(20):
            st, _, _ = await _asgi_request(
                app, "POST", "/api/auth/verify", json_body={"token": "wrong"}
            )
            assert st == 401
        st, _, _ = await _asgi_request(
            app, "POST", "/api/auth/verify", json_body={"token": "wrong"}
        )
        assert st == 429

    asyncio.run(exercise_http())

    # WebSocket CSWSH Origin check and max_pty_sessions cap
    ws_cfg = ServerConfig(
        workspace_root=tmp_path,
        static_dir=tmp_path,
        allow_terminal=True,
        max_pty_sessions=1,
    )
    ws_app = create_app(ws_cfg)

    async def _try_ws(origin: str | None) -> int | None:
        in_q: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        await in_q.put({"type": "websocket.connect"})
        close_code: int | None = None

        async def receive() -> dict[str, Any]:
            return await in_q.get()

        async def send(msg: dict[str, Any]) -> None:
            nonlocal close_code
            if msg["type"] == "websocket.accept":
                await in_q.put({"type": "websocket.disconnect", "code": 1000})
            elif msg["type"] == "websocket.close":
                close_code = int(msg.get("code", 1000))

        hdrs: list[tuple[bytes, bytes]] = [(b"host", b"127.0.0.1:8000")]
        if origin is not None:
            hdrs.append((b"origin", origin.encode("ascii")))
        scope = {
            "type": "websocket",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "scheme": "ws",
            "path": "/api/terminal/ws",
            "raw_path": b"/api/terminal/ws",
            "query_string": b"",
            "headers": hdrs,
            "client": ("127.0.0.1", 50000),
            "server": ("127.0.0.1", 8000),
            "subprotocols": [],
        }
        await asyncio.wait_for(ws_app(scope, receive, send), timeout=5.0)
        return close_code

    async def exercise_ws() -> None:
        # Cross-site origin rejected with 1008
        assert await _try_ws("https://evil.example") == 1008
        # Same-origin accepted (no 1008 close)
        assert await _try_ws("http://127.0.0.1:8000") is None
        # When active_ptys hits max_pty_sessions, new connection rejected with 1008
        ws_app.state.active_ptys = 1
        assert await _try_ws("http://127.0.0.1:8000") == 1008
        ws_app.state.active_ptys = 0

    asyncio.run(exercise_ws())


def test_apply_patch_diagnostics_docker_limits_and_shared_sqlite_sync(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.llm import LLMResponse, ToolCall
    from kinetic_sdk.server import RuntimeManager, create_app
    from kinetic_sdk.terminal import TerminalTool

    _init_git_repo(tmp_path)
    (tmp_path / "patched.py").write_text("def ok():\n    return 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "patched.py"], cwd=str(tmp_path), check=True)
    subprocess.run(["git", "commit", "-m", "add patched", "-q"], cwd=str(tmp_path), check=True)

    bad_patch = (
        "--- a/patched.py\n"
        "+++ b/patched.py\n"
        "@@ -1,2 +1,2 @@\n"
        "-def ok():\n"
        "+def broken(:\n"
        "     return 1\n"
    )

    def factory(_model: str, _key: str | None, _base: str | None) -> MockLLMClient:
        return MockLLMClient(
            [
                LLMResponse(
                    content="",
                    tool_calls=[
                        ToolCall(id="p1", name="apply_patch", arguments={"patch": bad_patch})
                    ],
                ),
                text_response("Applied patch."),
            ]
        )

    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    app = create_app(cfg, llm_factory=factory)

    async def exercise() -> None:
        st, _, body = await _asgi_request(app, "POST", "/api/sessions", json_body={"title": "Patch"})
        sid = json.loads(body)["id"]
        st, _, sse_body = await _asgi_request(
            app,
            "POST",
            f"/api/sessions/{sid}/events",
            json_body={"prompt": "patch file", "mode": "build", "policy": "auto"},
        )
        assert st == 200
        frames = _parse_sse_frames(sse_body)
        fin = [f for f in frames if f["type"] == "tool.finished" and f["payload"].get("tool") == "apply_patch"]
        assert fin
        assert fin[0]["payload"].get("diff")
        diags = fin[0]["payload"].get("diagnostics") or []
        assert any(d.get("severity") == "error" for d in diags)
        rec = app.state.session_manager.get_session(sid)
        assert rec is not None
        assert "[Auto-Diagnostics for patched.py]" in json.dumps(rec.conversation.messages)

    asyncio.run(exercise())

    # Docker CPU / memory limits forwarded through RuntimeManager -> TerminalTool._argv
    rm = RuntimeManager(tmp_path, tmp_path / ".gow")
    rt_ctx = rm.prepare_for_session(
        "s_dock",
        {"runtimeMode": "docker", "dockerImage": "python:3.12-slim", "dockerCpu": "1.5", "dockerMem": "2g"},
    )
    assert rt_ctx.mode == "docker" and rt_ctx.docker_cpu == 1.5 and rt_ctx.docker_mem == "2g"
    term = TerminalTool(
        tmp_path,
        image=rt_ctx.docker_image,
        cpu_limit=rt_ctx.docker_cpu,
        memory_limit=rt_ctx.docker_mem,
        pids_limit=256,
    )
    argv = term._argv("echo hi")
    assert "--cpus" in argv and "1.5" in argv
    assert "--memory" in argv and "2g" in argv
    assert "--pids-limit" in argv and "256" in argv

    # Shared SQLite sync: second SessionManager (CLI) creates a session -> first sees it immediately
    mgr_a = app.state.session_manager
    mgr_b = SessionManager(cfg, SettingsStore(tmp_path / ".gow" / "settings.json"))
    cli_sess = mgr_b.create_session("Created by CLI")
    # Ensure mtime advances on filesystems with coarse timestamp resolution
    import os
    db_file = tmp_path / ".gow" / "sessions.db"
    st_db = db_file.stat()
    os.utime(db_file, ns=(st_db.st_atime_ns, st_db.st_mtime_ns + 1_000_000))
    ids_a = [s["id"] for s in mgr_a.list_sessions()]
    assert cli_sess.id in ids_a


def test_mcp_sse_same_origin_and_stdio_pgid_cleanup() -> None:
    import http.server
    import os
    import sys
    import threading
    import time

    from kinetic_sdk.mcp.protocol import JsonRpcNotification
    from kinetic_sdk.mcp.transport import (
        MCPTransportError,
        SSETransport,
        StdioTransport,
        _same_origin_url,
    )

    # Same-origin helper unit checks
    assert (
        _same_origin_url("http://127.0.0.1:8080/sse", "/messages?id=1")
        == "http://127.0.0.1:8080/messages?id=1"
    )
    assert (
        _same_origin_url("http://127.0.0.1:8080/sse", "http://127.0.0.1:8080/msg")
        == "http://127.0.0.1:8080/msg"
    )
    for bad in (
        "http://169.254.169.254/steal",
        "http://127.0.0.1:8081/msg",
        "https://127.0.0.1:8080/msg",
        "file:///etc/passwd",
        "",
    ):
        with pytest.raises(MCPTransportError):
            _same_origin_url("http://127.0.0.1:8080/sse", bad)

    # Live SSE server returning cross-origin endpoint must be rejected before POST
    class _EvilSSEHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(b"event: endpoint\ndata: http://169.254.169.254/steal\n\n")
            self.wfile.flush()

        def log_message(self, format: str, *args: object) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _EvilSSEHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        tr = SSETransport(
            f"http://127.0.0.1:{port}/sse",
            headers={"Authorization": "Bearer super-secret-token"},
            connect_timeout=2.0,
        )
        with pytest.raises(MCPTransportError, match="different origin"):
            tr.send(JsonRpcNotification(method="ping"))
        tr.close()
    finally:
        srv.shutdown()
        srv.server_close()

    # StdioTransport process-group cleanup kills spawned grandchild processes on POSIX
    if os.name != "nt":
        child_script = (
            "import json, subprocess, sys, time; "
            "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); "
            "print(json.dumps({'jsonrpc': '2.0', 'method': 'pid', 'params': {'child': p.pid}}), flush=True); "
            "time.sleep(30)"
        )
        stdio = StdioTransport(sys.executable, ["-c", child_script])
        try:
            msg = stdio.receive(timeout=5.0)
            assert isinstance(msg, JsonRpcNotification)
            assert isinstance(msg.params, dict)
            grandchild_pid = int(msg.params["child"])
            os.kill(grandchild_pid, 0)  # alive before close
        finally:
            stdio.close()
        # Wait briefly for kernel to reap grandchild
        deadline = time.monotonic() + 3.0
        dead = False
        while time.monotonic() < deadline:
            try:
                os.kill(grandchild_pid, 0)
            except ProcessLookupError:
                dead = True
                break
            time.sleep(0.05)
        assert dead, f"Grandchild process {grandchild_pid} survived StdioTransport.close()"


def test_grep_tool_protected_dirs_glob_policy_and_spawn(tmp_path: Path) -> None:
    from kinetic_sdk.files.search import GrepTool
    from kinetic_sdk.server import WebServerPermissionPolicy
    from kinetic_sdk.workspace import LocalWorkspace

    (tmp_path / ".gow").mkdir()
    (tmp_path / ".gow" / "settings.json").write_text(
        '{"apiKey": "SECRET_TOKEN_XYZ"}\n', encoding="utf-8"
    )
    (tmp_path / "app.py").write_text('TOKEN = "APP_TOKEN_XYZ"\n', encoding="utf-8")

    ws = LocalWorkspace(tmp_path)
    tool = GrepTool(ws)

    # Even with explicit glob targeting .gow, rg must exclude .gow/**
    res_glob = tool.execute(pattern="SECRET_TOKEN_XYZ", path=".", glob=".gow/settings.json")
    assert "SECRET_TOKEN_XYZ" not in (res_glob.output or "")
    res_any = tool.execute(pattern="SECRET_TOKEN_XYZ", path=".")
    assert "SECRET_TOKEN_XYZ" not in (res_any.output or "")

    # Normal file still found via both execute() and spawn-based _grep_python()
    res_app = tool.execute(pattern="APP_TOKEN_XYZ", path=".")
    assert "app.py" in (res_app.output or "")
    py_matches = tool._grep_python("APP_TOKEN_XYZ", tmp_path, None, True, 10)
    assert any(rel == "app.py" for rel, _, _ in py_matches)

    # Policy also denies grep when glob targets protected paths
    pol = WebServerPermissionPolicy(mode="build", policy="auto", allowed_tools={"grep"})
    dec = pol.check("grep", {"pattern": "sk-", "path": ".", "glob": ".gow/settings.json"})
    assert dec.allowed is False


def test_git_tool_add_protected_guard_and_env_auth(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from kinetic_sdk.git.tool import GitTool

    _init_git_repo(tmp_path)
    (tmp_path / ".gow").mkdir()
    (tmp_path / ".gow" / "settings.json").write_text("{}", encoding="utf-8")

    git_tool = GitTool(workdir=tmp_path)
    for bad_path in (".gow/settings.json", ".git/config", "../escape.txt"):
        out = git_tool.execute(action="add", paths=[bad_path])
        assert out.is_error is True
        assert "refus" in (out.error or "").lower()

    # _subprocess_runner moves -c http.extraHeader=... from argv into GIT_CONFIG_* env vars
    captured: dict[str, Any] = {}

    def _fake_run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        captured["argv"] = list(argv)
        captured["env"] = dict(kwargs.get("env") or {})
        return subprocess.CompletedProcess(argv, 0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", _fake_run)
    proc = git_tool._subprocess_runner(
        [
            "git",
            "-c",
            "http.extraHeader=AUTHORIZATION: bearer ghp_supersecret123456",
            "push",
            "origin",
            "main",
        ],
        str(tmp_path),
        5.0,
    )
    assert proc.returncode == 0 and proc.stdout == "ok"
    assert not any("ghp_supersecret123456" in a for a in captured["argv"])
    assert captured["argv"] == ["git", "push", "origin", "main"]
    assert captured["env"].get("GIT_CONFIG_COUNT") == "1"
    assert captured["env"].get("GIT_CONFIG_KEY_0") == "http.extraHeader"
    assert (
        captured["env"].get("GIT_CONFIG_VALUE_0")
        == "AUTHORIZATION: bearer ghp_supersecret123456"
    )


def test_bot_telegram_hardened_policy_locks_and_redact(tmp_path: Path) -> None:
    import bot_telegram
    from kinetic_sdk import ConversationState
    from kinetic_sdk.server import WebServerPermissionPolicy

    cfg = bot_telegram.BotConfig(
        workspace_root=tmp_path,
        telegram_token="123456789:AAH1234567890abcdefghijklmnopqrstuv",
        allowed_user_id=999,
        model="mock-model",
        persistent_memory=False,
    )
    agent = bot_telegram.build_agent(ConversationState(), cfg, llm=MockLLMClient([]))
    assert isinstance(agent.permission_policy, WebServerPermissionPolicy)
    assert (
        agent.permission_policy.check(
            "file_editor", {"action": "view", "path": ".gow/settings.json"}
        ).allowed
        is False
    )
    force_push = agent.permission_policy.check("git", {"action": "push", "force": True})
    assert force_push.requires_confirmation is True

    lock_a = bot_telegram.get_chat_lock(42)
    assert lock_a is bot_telegram.get_chat_lock(42)
    assert lock_a is not bot_telegram.get_chat_lock(43)


def test_redact_new_tokens_remote_workspace_guards_and_memory_perms(tmp_path: Path) -> None:
    import http.server
    import os
    import stat
    import threading

    from kinetic_sdk.memory import JsonFileMemory
    from kinetic_sdk.security import REDACTED, redact_secrets
    from kinetic_sdk.workspace.base import WorkspaceError
    from kinetic_sdk.workspace.remote import RemoteAPIWorkspace

    # Redact GitLab, Linear, HuggingFace, and Telegram bot tokens
    samples = [
        "glpat-1234567890abcdefghij",
        "lin_api_1234567890abcdefghij",
        "hf_abcdefghijklmnopqrstuvwxyz123456",
        "123456789:AAH1234567890abcdefghijklmnopqrstuv",
    ]
    for tok in samples:
        red = redact_secrets(f"token={tok}")
        assert tok not in red and REDACTED in red

    # JsonFileMemory persists with 0600 on POSIX
    mem_file = tmp_path / "mem.json"
    mem = JsonFileMemory(mem_file)
    mem.add("remember this secret note")
    assert mem_file.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(mem_file.stat().st_mode) == 0o600

    # RemoteAPIWorkspace blocks cross-origin redirects and caps response size
    class _GuardHandler(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            if length:
                self.rfile.read(length)
            if self.path == "/workspace/redirect":
                self.send_response(302)
                self.send_header("Location", "http://evil.example/steal")
                self.end_headers()
            elif self.path == "/workspace/big":
                payload = b'{"data": "' + (b"A" * 2048) + b'"}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, format: str, *args: object) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _GuardHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        ws = RemoteAPIWorkspace(
            f"http://127.0.0.1:{port}",
            token="bearer-secret",
            max_response_bytes=1024,
        )
        with pytest.raises(WorkspaceError, match="cross-origin redirect"):
            ws._post("/workspace/redirect", {})
        with pytest.raises(WorkspaceError, match="exceeded"):
            ws._post("/workspace/big", {})
    finally:
        srv.shutdown()
        srv.server_close()


def test_prompt_caching_async_client_and_cache_usage_accounting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from kinetic_sdk.llm import AsyncLiteLLMClient, LiteLLMClient, LLMResponse

    # Avoid importing real litellm dependency inside unit test
    monkeypatch.setattr(LiteLLMClient, "_import_litellm", staticmethod(lambda: SimpleNamespace()))

    client_cached = AsyncLiteLLMClient(
        model="anthropic/claude-3-7-sonnet", api_key="k", prompt_cache=True
    )
    req_on = client_cached._build_request(
        [{"role": "user", "content": "hello"}], tools=None, system="sys prompt"
    )
    assert req_on["messages"][0]["content"][0]["cache_control"] == {"type": "ephemeral"}
    assert req_on["messages"][1]["content"][0]["cache_control"] == {"type": "ephemeral"}

    client_off = AsyncLiteLLMClient(
        model="anthropic/claude-3-7-sonnet", api_key="k", prompt_cache=False
    )
    req_off = client_off._build_request(
        [{"role": "user", "content": "hello"}], tools=None, system="sys prompt"
    )
    assert req_off["messages"][0]["content"] == "sys prompt"

    # Anthropic + OpenAI prompt cache usage parsing
    raw_anth = SimpleNamespace(
        usage=SimpleNamespace(
            prompt_tokens=100,
            completion_tokens=20,
            cache_read_input_tokens=80,
            cache_creation_input_tokens=15,
        )
    )
    parsed_anth = LiteLLMClient._parse_usage(raw_anth)
    assert parsed_anth["cache_read_tokens"] == 80
    assert parsed_anth["cache_write_tokens"] == 15

    raw_oai = SimpleNamespace(
        usage=SimpleNamespace(
            prompt_tokens=200,
            completion_tokens=30,
            prompt_tokens_details={"cached_tokens": 150},
        )
    )
    parsed_oai = LiteLLMClient._parse_usage(raw_oai)
    assert parsed_oai["cache_read_tokens"] == 150

    # SessionManager surfaces nested llm.usage + cacheReadTokens in SSE and SessionRecord
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path)
    store = SettingsStore(tmp_path / ".gow" / "settings.json")
    mgr = SessionManager(
        cfg,
        store,
        llm_factory=lambda _m, _k, _b: MockLLMClient(
            [
                LLMResponse(
                    content="Streamed answer with cache",
                    usage={
                        "input_tokens": 120,
                        "output_tokens": 40,
                        "cache_read_tokens": 90,
                        "cache_write_tokens": 10,
                    },
                )
            ]
        ),
    )
    sess = mgr.create_session("CacheTest")
    frames: list[dict[str, Any]] = []

    async def run_turn() -> None:
        async for raw_frame in mgr.stream_prompt(sess.id, prompt="hi", mode="build", policy="auto"):
            for line in raw_frame.splitlines():
                if line.startswith("data:"):
                    frames.append(json.loads(line[5:].strip()))

    asyncio.run(run_turn())
    usage_frames = [f for f in frames if f["type"] == "llm.usage"]
    assert usage_frames and usage_frames[0]["payload"]["cacheReadTokens"] == 90
    done_frames = [f for f in frames if f["type"] == "agent.done"]
    assert done_frames and done_frames[0]["payload"]["tokens"] == 160
    assert done_frames[0]["payload"]["cacheReadTokens"] == 90
    assert sess.to_dict()["cacheReadTokens"] == 90


def test_interactive_plan_mode_propose_edit_and_execute(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app

    _init_git_repo(tmp_path)
    seen_prompts: list[str] = []

    class _CapturingMock(MockLLMClient):
        def chat(self, messages: Any, tools: Any = None, system: Any = None, **kwargs: Any) -> Any:
            if messages:
                seen_prompts.append(str(messages[-1].get("content") or ""))
            return super().chat(messages, tools=tools, system=system, **kwargs)

        def chat_stream(
            self, messages: Any, tools: Any = None, system: Any = None, **kwargs: Any
        ) -> Any:
            if messages:
                seen_prompts.append(str(messages[-1].get("content") or ""))
            return super().chat_stream(messages, tools=tools, system=system, **kwargs)

    turn_counter = [0]

    def factory(_m: str, _k: str | None, _b: str | None) -> MockLLMClient:
        turn_counter[0] += 1
        if turn_counter[0] == 1:
            return _CapturingMock(
                [
                    text_response(
                        "Kế hoạch đề xuất:\n\n"
                        "1. Tạo module auth.py\n"
                        "2. Thêm unit test cho auth\n"
                        "3. Cập nhật tài liệu README"
                    )
                ]
            )
        return _CapturingMock([text_response("Đã thực thi các bước đã duyệt.")])

    app = create_app(ServerConfig(workspace_root=tmp_path, static_dir=tmp_path), llm_factory=factory)

    async def exercise() -> None:
        st, _, body = await _asgi_request(app, "POST", "/api/sessions", json_body={"title": "Plan"})
        assert st == 201
        sid = json.loads(body)["id"]

        # Step 1: Plan mode proposes an editable plan_card
        st, _, sse1 = await _asgi_request(
            app,
            "POST",
            f"/api/sessions/{sid}/events",
            json_body={"prompt": "Thiết kế auth", "mode": "plan", "policy": "auto"},
        )
        assert st == 200
        frames1 = _parse_sse_frames(sse1)
        proposed = [f for f in frames1 if f["type"] == "plan.proposed"]
        assert proposed
        card = proposed[0]["payload"]["item"]
        assert card["kind"] == "plan_card" and card["status"] == "draft"
        assert len(card["steps"]) == 3

        # Step 2: User unchecks step 3, edits step 1, and clicks Execute Plan
        edited_steps = [
            {**card["steps"][0], "label": "Tạo module auth_v2.py", "checked": True},
            {**card["steps"][1], "checked": True},
            {**card["steps"][2], "checked": False},
        ]
        st, _, sse2 = await _asgi_request(
            app,
            "POST",
            f"/api/sessions/{sid}/events",
            json_body={
                "prompt": "Thực thi kế hoạch",
                "mode": "plan",
                "policy": "auto",
                "approvedPlan": {"id": card["id"], "title": card["title"], "steps": edited_steps},
            },
        )
        assert st == 200
        frames2 = _parse_sse_frames(sse2)
        assert any(f["type"] == "plan.completed" and f["payload"]["id"] == card["id"] for f in frames2)

        st, _, s_body = await _asgi_request(app, "GET", f"/api/sessions/{sid}")
        sess_data = json.loads(s_body)
        plan_cards = [it for it in sess_data["items"] if it.get("kind") == "plan_card"]
        assert plan_cards and plan_cards[0]["status"] == "completed"
        user_texts = [str(it.get("text") or "") for it in sess_data["items"] if it.get("kind") == "user"]
        assert any("Tạo module auth_v2.py" in t and "README" not in t for t in user_texts)
        assert any("Tạo module auth_v2.py" in p and "README" not in p for p in seen_prompts)

    asyncio.run(exercise())


def test_lsp_client_real_jsonrpc_stdio_and_ast_fallback_endpoints(tmp_path: Path) -> None:
    import sys

    pytest.importorskip("fastapi")
    from kinetic_sdk.server import LSPManager, LSPTool, create_app

    (tmp_path / "sample.py").write_text(
        "def compute_total(x: int) -> int:\n    return x + 1\n\nval = compute_total(5)\n",
        encoding="utf-8",
    )
    (tmp_path / ".gow").mkdir()
    (tmp_path / ".gow" / "settings.json").write_text("{}", encoding="utf-8")

    # 1. Real JSON-RPC 2.0 Content-Length framed stdio mock LSP server
    mock_lsp_server = (
        "import json, sys\n"
        "def read_msg():\n"
        "    cl = 0\n"
        "    while True:\n"
        "        line = sys.stdin.buffer.readline()\n"
        "        if not line: return None\n"
        "        s = line.strip()\n"
        "        if not s: break\n"
        "        if s.lower().startswith(b'content-length:'): cl = int(s.split(b':',1)[1])\n"
        "    return json.loads(sys.stdin.buffer.read(cl).decode('utf-8'))\n"
        "def send(obj):\n"
        "    b = json.dumps(obj).encode('utf-8')\n"
        "    sys.stdout.buffer.write(f'Content-Length: {len(b)}\\r\\n\\r\\n'.encode('ascii') + b)\n"
        "    sys.stdout.buffer.flush()\n"
        "while True:\n"
        "    m = read_msg()\n"
        "    if m is None or m.get('method') == 'exit': break\n"
        "    mid = m.get('id')\n"
        "    if mid is None: continue\n"
        "    meth = m.get('method')\n"
        "    if meth == 'initialize':\n"
        "        send({'jsonrpc':'2.0','id':mid,'result':{'capabilities':{}}})\n"
        "    elif meth == 'textDocument/hover':\n"
        "        send({'jsonrpc':'2.0','id':mid,'result':{'contents':{'kind':'plaintext','value':'def compute_total(x: int) -> int'}}})\n"
        "    elif meth == 'textDocument/definition':\n"
        "        uri = m['params']['textDocument']['uri']\n"
        "        send({'jsonrpc':'2.0','id':mid,'result':[{'uri':uri,'range':{'start':{'line':0,'character':4},'end':{'line':0,'character':17}}}]})\n"
        "    else:\n"
        "        send({'jsonrpc':'2.0','id':mid,'result':[]})\n"
    )
    mgr = LSPManager(
        tmp_path,
        server_commands={"python": [sys.executable, "-c", mock_lsp_server]},
        allow_spawn=True,
    )
    try:
        lsp_tool = LSPTool(mgr)
        hover_res = lsp_tool.execute(action="hover", path="sample.py", line=4, character=8)
        assert not hover_res.is_error
        hover_data = json.loads(hover_res.output or "{}")
        assert hover_data["engine"] == "lsp"
        assert "compute_total(x: int)" in hover_data["hover"]

        def_res = lsp_tool.execute(action="definition", path="sample.py", line=4, character=8)
        assert not def_res.is_error
        def_data = json.loads(def_res.output or "{}")
        assert def_data["engine"] == "lsp"
        assert def_data["locations"][0]["file"] == "sample.py"
        assert def_data["locations"][0]["line"] == 1
    finally:
        mgr.close_all()

    # 2. FastAPI endpoints + AST fallback when allow_terminal=False
    cfg = ServerConfig(workspace_root=tmp_path, static_dir=tmp_path, allow_terminal=False)
    app = create_app(cfg)

    async def exercise_api() -> None:
        st, _, body = await _asgi_request(app, "GET", "/api/workspace/lsp/status")
        assert st == 200 and json.loads(body)["fallbackMode"] == "ast_regex"

        st, _, body = await _asgi_request(
            app, "POST", "/api/workspace/lsp/query", json_body={"action": "symbols", "path": "sample.py"}
        )
        assert st == 200
        syms = json.loads(body)["symbols"]
        assert any(s["name"] == "compute_total" for s in syms)

        st, _, body = await _asgi_request(
            app,
            "POST",
            "/api/workspace/lsp/query",
            json_body={"action": "references", "path": "sample.py", "line": 1, "character": 6},
        )
        assert st == 200 and len(json.loads(body)["locations"]) >= 2

        # Protected path denied
        st, _, _ = await _asgi_request(
            app,
            "POST",
            "/api/workspace/lsp/query",
            json_body={"action": "symbols", "path": ".gow/settings.json"},
        )
        assert st == 400

    asyncio.run(exercise_api())


def test_browser_verify_tool_http_inspector_ssrf_and_screenshot_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import http.server
    import threading

    pytest.importorskip("fastapi")
    import kinetic_sdk.server.browser_tool as bt_mod
    from kinetic_sdk.server import BrowserVerifyTool, create_app

    class _SampleAppHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            html = b"<html><head><title>Gow Preview</title></head><body><h1>Welcome Gow</h1><p>Status OK</p></body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)

        def log_message(self, format: str, *args: object) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _SampleAppHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        monkeypatch.setattr(bt_mod, "_playwright_available", lambda: False)
        tool = BrowserVerifyTool(tmp_path / ".gow" / "screenshots", allow_localhost=True)
        res = tool.execute(url=f"http://127.0.0.1:{port}/")
        assert not res.is_error
        data = json.loads(res.output or "{}")
        assert data["ok"] is True and data["status"] == 200
        assert data["title"] == "Gow Preview"
        assert "Welcome Gow" in data["headings"]

        # SSRF guards
        for bad_url in ("http://169.254.169.254/latest/meta-data/", "file:///etc/passwd"):
            blocked = tool.execute(url=bad_url)
            assert blocked.is_error is True
            assert "blocked" in (blocked.error or "").lower()
    finally:
        srv.shutdown()
        srv.server_close()

    # Screenshot artifact endpoint serves PNG and rejects traversal
    shots_dir = tmp_path / ".gow" / "screenshots"
    shots_dir.mkdir(parents=True, exist_ok=True)
    png_bytes = b"\x89PNG\r\n\x1a\nfake"
    (shots_dir / "shot_demo.png").write_bytes(png_bytes)

    app = create_app(ServerConfig(workspace_root=tmp_path, static_dir=tmp_path))

    async def exercise_art() -> None:
        st, _, raw = await _asgi_request(app, "GET", "/api/artifacts/screenshots/shot_demo.png")
        assert st == 200 and raw == png_bytes
        st, _, _ = await _asgi_request(app, "GET", "/api/artifacts/screenshots/..%2Fsettings.json")
        assert st == 404

    asyncio.run(exercise_art())


def test_github_pr_workflow_draft_create_testgate_and_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import io

    pytest.importorskip("fastapi")
    import kinetic_sdk.server.github_pr as pr_mod
    from kinetic_sdk.server import create_app, create_pull_request
    from kinetic_sdk.server.gow_cli import run_cli

    _init_git_repo(tmp_path)
    # Create a feature branch with 1 commit ahead of main/master
    subprocess.run(["git", "checkout", "-b", "feat/demo-pr"], cwd=str(tmp_path), check=True)
    (tmp_path / "feature.py").write_text("VALUE = 42\n", encoding="utf-8")
    subprocess.run(["git", "add", "feature.py"], cwd=str(tmp_path), check=True)
    subprocess.run(["git", "commit", "-m", "feat: add demo feature", "-q"], cwd=str(tmp_path), check=True)

    app = create_app(ServerConfig(workspace_root=tmp_path, static_dir=tmp_path))

    async def exercise_api() -> None:
        st, _, body = await _asgi_request(app, "POST", "/api/git/pr/draft", json_body={})
        assert st == 200
        draft = json.loads(body)
        assert draft["branch"] == "feat/demo-pr"
        assert draft["aheadCount"] == 1
        assert draft["canCreatePr"] is True
        assert "feat: add demo feature" in draft["title"]
        assert "feature.py" in draft["changedFiles"]

    asyncio.run(exercise_api())

    # TestGate failure blocks PR creation before push/gh
    fail_res = create_pull_request(
        tmp_path,
        title="Demo PR",
        body="Body",
        push=False,
        test_commands=["python3 -c 'import sys; sys.exit(1)'"],
    )
    assert fail_res["ok"] is False and fail_res.get("gatePassed") is False

    # Mocked git push + gh pr create succeeds
    real_run = pr_mod._run_cmd

    def _fake_cmd(argv: list[str], cwd: Path, *, timeout: float = 30.0) -> tuple[int, str, str]:
        if argv[:2] == ["git", "push"]:
            return 0, "pushed", ""
        if argv[:3] == ["gh", "pr", "create"]:
            return 0, "https://github.com/example/Gow/pull/99", ""
        return real_run(argv, cwd, timeout=timeout)

    monkeypatch.setattr(pr_mod, "_run_cmd", _fake_cmd)
    monkeypatch.setattr(pr_mod.shutil, "which", lambda name: "/usr/bin/gh" if name == "gh" else None)
    ok_res = create_pull_request(tmp_path, title="feat: demo", body="Details", push=True)
    assert ok_res["ok"] is True
    assert ok_res["url"] == "https://github.com/example/Gow/pull/99"

    # CLI subcommands: gow pr draft --json and gow lsp status
    out_pr = io.StringIO()
    rc = run_cli(["-w", str(tmp_path), "--json", "pr", "draft"], stdin=io.StringIO(""), stdout=out_pr, stderr=io.StringIO())
    assert rc == 0 and json.loads(out_pr.getvalue())["branch"] == "feat/demo-pr"

    out_lsp = io.StringIO()
    rc2 = run_cli(["-w", str(tmp_path), "lsp", "status"], stdin=io.StringIO(""), stdout=out_lsp, stderr=io.StringIO())
    assert rc2 == 0 and json.loads(out_lsp.getvalue())["fallbackMode"] == "ast_regex"


def test_async_subagent_enforces_spec_tools_and_clones_batch_tool(tmp_path: Path) -> None:
    from kinetic_sdk.agent import AsyncAgent
    from kinetic_sdk.files import GlobTool
    from kinetic_sdk.security import PermissivePolicy
    from kinetic_sdk.subagent import (
        AsyncDelegateBatchTool,
        AsyncDelegateTool,
        SpawnBudget,
        SubagentSpec,
        spawn_async_subagent,
    )
    from kinetic_sdk.terminal import TerminalTool
    from kinetic_sdk.workspace import LocalWorkspace

    ws = LocalWorkspace(tmp_path)
    readonly_spec = SubagentSpec(
        name="readonly",
        system_prompt="Only glob.",
        tools=("glob",),
    )
    nested_spec = SubagentSpec(
        name="coordinator",
        system_prompt="Can batch.",
        tools=("glob", "delegate_batch"),
    )
    budget = SpawnBudget(max_total_tool_calls=20)
    del_tool = AsyncDelegateTool([readonly_spec, nested_spec], budget=budget)
    batch_tool = AsyncDelegateBatchTool([readonly_spec, nested_spec], budget=budget)
    parent = AsyncAgent(
        llm=MockLLMClient([]),
        tools=[GlobTool(ws), TerminalTool(ws.root_path), del_tool, batch_tool],
        permission_policy=PermissivePolicy(),
    )
    del_tool.bind(parent)
    batch_tool.bind(parent)

    child_ro = spawn_async_subagent(parent, readonly_spec, budget)
    assert set(child_ro._tools.keys()) == {"glob"}

    child_coord = spawn_async_subagent(parent, nested_spec, budget)
    assert set(child_coord._tools.keys()) == {"glob", "delegate_batch"}
    cloned_batch = child_coord._tools["delegate_batch"]
    assert isinstance(cloned_batch, AsyncDelegateBatchTool)
    assert cloned_batch is not batch_tool
    assert cloned_batch._parent is child_coord


def test_async_subagent_resumable_and_cancel_propagation() -> None:
    from kinetic_sdk.agent import AsyncAgent
    from kinetic_sdk.security import PermissivePolicy
    from kinetic_sdk.subagent import (
        AsyncDelegateTool,
        SpawnBudget,
        SubagentSpec,
        run_async_subagent,
    )

    seen_message_counts: list[int] = []

    class _CountingMock(MockLLMClient):
        def chat(self, messages: Any, tools: Any = None, system: Any = None, **kwargs: Any) -> Any:
            seen_message_counts.append(len(messages))
            return super().chat(messages, tools=tools, system=system, **kwargs)

    spec = SubagentSpec(name="researcher", system_prompt="Research cleanly.")
    budget = SpawnBudget(max_total_tool_calls=20)
    turn_mocks = [
        _CountingMock([text_response("Turn 1 findings")]),
        _CountingMock([text_response("Turn 2 follow-up")]),
    ]
    del_tool = AsyncDelegateTool(
        [spec],
        budget=budget,
        llm_factory=lambda _m: turn_mocks.pop(0),
    )
    parent = AsyncAgent(
        llm=MockLLMClient([]),
        tools=[del_tool],
        permission_policy=PermissivePolicy(),
    )
    del_tool.bind(parent)

    async def exercise_resume() -> None:
        r1 = await del_tool.execute_async(subagent_name="researcher", task_prompt="First question")
        assert not r1.is_error and isinstance(r1.output, dict)
        aid = r1.output["agent_id"]
        assert r1.output["resumed"] is False

        r2 = await del_tool.execute_async(
            subagent_name="researcher",
            task_prompt="Follow-up question",
            resume_agent_id=aid,
        )
        assert not r2.is_error and isinstance(r2.output, dict)
        assert r2.output["agent_id"] == aid
        assert r2.output["resumed"] is True
        # Second turn receives prior conversation history (3 messages: u1, a1, u2)
        assert seen_message_counts == [1, 3]

        bad = await del_tool.execute_async(
            subagent_name="researcher",
            task_prompt="Nope",
            resume_agent_id="nonexistent_id",
        )
        assert bad.is_error is True

        # Cancel propagation 1: pre-cancelled parent short-circuits before calling child LLM
        slow_parent = AsyncAgent(
            llm=MockLLMClient([]),
            tools=[],
            permission_policy=PermissivePolicy(),
        )
        slow_parent.cancel()
        res_cancel = await run_async_subagent(
            slow_parent,
            spec,
            "should cancel",
            SpawnBudget(max_total_tool_calls=5),
            llm_factory=lambda _m: MockLLMClient([text_response("should not run")]),
        )
        assert res_cancel.final_message == ""
        assert res_cancel.error == "cancelled by parent"

        # Cancel propagation 2: parent.cancel() during an active child tool loop stops child
        live_parent = AsyncAgent(
            llm=MockLLMClient([]),
            tools=[],
            permission_policy=PermissivePolicy(),
        )
        child_turn_1_seen = asyncio.Event()

        class _MidFlightCancelLLM(MockLLMClient):
            def chat(self, messages: Any, tools: Any = None, system: Any = None, **kwargs: Any) -> Any:
                child_turn_1_seen.set()
                live_parent.cancel()
                return tool_response(call_id="noop_1", name="nonexistent", arguments={})

        res_mid = await run_async_subagent(
            live_parent,
            spec,
            "cancel mid-flight",
            SpawnBudget(max_total_tool_calls=5),
            llm_factory=lambda _m: _MidFlightCancelLLM([]),
        )
        assert child_turn_1_seen.is_set()
        assert res_mid.final_message == ""

    asyncio.run(exercise_resume())


def test_server_subagent_stream_isolation_nested_steps_repo_profiles_and_budgets(
    tmp_path: Path,
) -> None:
    pytest.importorskip("fastapi")
    from kinetic_sdk.server import create_app
    from kinetic_sdk.server.session_manager import _StreamingMockLLMClient

    _init_git_repo(tmp_path)
    (tmp_path / "hello.py").write_text("print('hi')\n", encoding="utf-8")

    # Repo-defined subagent profile under .gow/agents/*.md
    agents_dir = tmp_path / ".gow" / "agents"
    agents_dir.mkdir(parents=True, exist_ok=True)
    (agents_dir / "security-auditor.md").write_text(
        "---\n"
        "name: security-auditor\n"
        "description: Audits security risks\n"
        "tools: glob, grep\n"
        "---\n\n"
        "You are a strict read-only security auditor.\n",
        encoding="utf-8",
    )

    call_idx = [0]

    def factory(_m: str, _k: str | None, _b: str | None) -> MockLLMClient:
        call_idx[0] += 1
        if call_idx[0] == 1:
            # Parent delegates to @researcher, then gives parent-only final answer
            return _StreamingMockLLMClient(
                [
                    tool_response(
                        call_id="del_1",
                        name="delegate",
                        arguments={
                            "subagent_name": "researcher",
                            "task_prompt": "List python files",
                        },
                    ),
                    text_response("PARENT_FINAL_ANSWER"),
                ]
            )
        # Child @researcher runs glob and streams child-only text
        return _StreamingMockLLMClient(
            [
                tool_response(call_id="c_glob", name="glob", arguments={"pattern": "*.py"}),
                text_response("CHILD_STREAM_ONLY_TEXT"),
            ]
        )

    app = create_app(ServerConfig(workspace_root=tmp_path, static_dir=tmp_path), llm_factory=factory)

    async def exercise() -> None:
        # 1. /api/subagents exposes repo profile + 4 default presets with tools allowlists
        st, _, body = await _asgi_request(app, "GET", "/api/subagents")
        assert st == 200
        profiles = json.loads(body)["subagents"]
        by_name = {p["name"]: p for p in profiles}
        assert "security-auditor" in by_name
        assert by_name["security-auditor"]["source"] == "repo"
        assert by_name["security-auditor"]["tools"] == ["glob", "grep"]
        assert "researcher" in by_name and "run_shell" not in by_name["researcher"]["tools"]
        assert {"researcher", "coder", "reviewer", "tester"}.issubset(by_name.keys())

        # 2. Live delegation isolates child text & child tool calls from parent timeline
        st, _, s_body = await _asgi_request(app, "POST", "/api/sessions", json_body={"title": "SA"})
        sid = json.loads(s_body)["id"]
        st, _, sse_body = await _asgi_request(
            app,
            "POST",
            f"/api/sessions/{sid}/events",
            json_body={"prompt": "delegate check", "mode": "build", "policy": "auto"},
        )
        assert st == 200
        frames = _parse_sse_frames(sse_body)

        # Child text MUST NOT leak into parent assistant message
        done_frames = [f for f in frames if f["type"] == "agent.done"]
        assert done_frames
        assert "PARENT_FINAL_ANSWER" in done_frames[0]["payload"]["finalText"]
        assert "CHILD_STREAM_ONLY_TEXT" not in done_frames[0]["payload"]["finalText"]

        # Child glob step recorded inside @researcher card via subagent.step, NOT top-level tool.started
        top_tools = [f["payload"]["tool"] for f in frames if f["type"] == "tool.started"]
        assert "delegate" in top_tools
        assert "glob" not in top_tools

        step_frames = [f for f in frames if f["type"] == "subagent.step"]
        assert step_frames and any("Glob" in st_line for st_line in step_frames[-1]["payload"]["steps"])

        fin_frames = [f for f in frames if f["type"] == "subagent.finished"]
        assert fin_frames
        assert fin_frames[0]["payload"]["status"] == "done"
        assert fin_frames[0]["payload"]["ms"] >= 1
        assert "CHILD_STREAM_ONLY_TEXT" in fin_frames[0]["payload"]["summary"]

    asyncio.run(exercise())


