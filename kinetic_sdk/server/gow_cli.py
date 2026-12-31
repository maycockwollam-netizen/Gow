"""Terminal CLI for Gow (Claude Code / OpenCode style) sharing Web UI state.

Supports two seamless backends:
1. **Daemon mode** (``--server http://127.0.0.1:8000`` or ``GOW_SERVER_URL``):
   Connects to a running ``gow-server`` over HTTP + SSE.
2. **Local mode** (default):
   Instantiates :class:`SessionManager` directly against
   ``<workspace>/.gow/sessions.db`` and ``<workspace>/.gow/settings.json``,
   sharing the exact same SQLite sessions, checkpoints, and settings with the Web UI.

Usage examples:
    gow                                      # interactive REPL
    gow "explain the architecture"           # one-shot prompt
    git diff | gow -m review "review diff"   # stdin pipe + prompt
    gow sessions                             # list shared sessions
    gow map                                  # print AST repo-map
    gow checkpoints -s <sid>                 # list time-travel checkpoints
    gow rewind <cp_id> -s <sid>              # rewind chat + workspace files
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Iterator, TextIO

from kinetic_sdk.server.code_intel import build_repo_map
from kinetic_sdk.server.config import ServerConfig
from kinetic_sdk.server.session_manager import LLMFactory, SessionManager
from kinetic_sdk.server.settings_store import SettingsStore

# ANSI helpers (disabled automatically when stdout is not a TTY or NO_COLOR is set)
_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[90m"
_RED = "\033[31m"
_GREEN = "\033[32m"
_YELLOW = "\033[33m"
_CYAN = "\033[36m"


def _use_color(stream: TextIO) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    try:
        return bool(stream.isatty())
    except Exception:  # noqa: BLE001
        return False


def _c(text: str, code: str, color: bool) -> str:
    return f"{code}{text}{_RESET}" if color else text


def parse_sse_line(line: str) -> dict[str, Any] | None:
    """Parse a single ``data: {...}`` SSE line into a JSON dict, or ``None``."""
    stripped = line.strip()
    if not stripped.startswith("data:"):
        return None
    raw = stripped[5:].strip()
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


class GowDaemonClient:
    """Zero-dependency HTTP + SSE client for a running ``gow-server`` daemon."""

    def __init__(self, base_url: str, *, token: str = "", timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        if not self.base_url.endswith("/api"):
            self.api_base = f"{self.base_url}/api"
        else:
            self.api_base = self.base_url
        self.token = token.strip()
        self.timeout = timeout

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if extra:
            headers.update(extra)
        return headers

    def _request_json(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.api_base}{path}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data, headers=self._headers(), method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                parsed = json.loads(raw) if raw.strip() else {}
                return parsed if isinstance(parsed, dict) else {"data": parsed}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            detail = body
            try:
                err_obj = json.loads(body)
                if isinstance(err_obj, dict) and err_obj.get("detail"):
                    detail = str(err_obj["detail"])
            except json.JSONDecodeError:
                pass
            raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Cannot reach Gow server at {self.base_url}: {exc.reason}") from exc

    def health(self) -> dict[str, Any]:
        return self._request_json("GET", "/health")

    def list_sessions(self) -> list[dict[str, Any]]:
        res = self._request_json("GET", "/sessions")
        sessions = res.get("sessions")
        return sessions if isinstance(sessions, list) else []

    def create_session(self, title: str = "CLI session") -> dict[str, Any]:
        return self._request_json("POST", "/sessions", {"title": title})

    def get_repo_map(self, max_chars: int = 3500) -> dict[str, Any]:
        return self._request_json("GET", f"/workspace/map?max_chars={int(max_chars)}")

    def list_checkpoints(self, session_id: str) -> list[dict[str, Any]]:
        q_sid = urllib.parse.quote(session_id, safe="")
        res = self._request_json("GET", f"/sessions/{q_sid}/checkpoints")
        cps = res.get("checkpoints")
        return cps if isinstance(cps, list) else []

    def rewind_session(
        self,
        session_id: str,
        checkpoint_id: str,
        *,
        restore_files: bool = True,
        mode: str = "rewind",
    ) -> dict[str, Any]:
        q_sid = urllib.parse.quote(session_id, safe="")
        return self._request_json(
            "POST",
            f"/sessions/{q_sid}/rewind",
            {"checkpointId": checkpoint_id, "restoreFiles": restore_files, "mode": mode},
        )

    def resolve_approval(self, session_id: str, approval_id: str, decision: str) -> dict[str, Any]:
        q_sid = urllib.parse.quote(session_id, safe="")
        q_aid = urllib.parse.quote(approval_id, safe="")
        return self._request_json(
            "POST",
            f"/sessions/{q_sid}/approvals/{q_aid}",
            {"decision": decision},
        )

    def stream_prompt(
        self,
        session_id: str,
        *,
        prompt: str,
        mode: str = "build",
        model: str | None = None,
        policy: str | None = None,
        files: list[str] | None = None,
    ) -> Iterator[dict[str, Any]]:
        q_sid = urllib.parse.quote(session_id, safe="")
        url = f"{self.api_base}/sessions/{q_sid}/events"
        body: dict[str, Any] = {
            "prompt": prompt,
            "mode": mode,
            "files": list(files or []),
        }
        if model:
            body["model"] = model
        if policy:
            body["policy"] = policy
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=self._headers({"Accept": "text/event-stream"}),
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=None) as resp:
                for raw_line in resp:
                    text_line = raw_line.decode("utf-8", errors="replace")
                    ev = parse_sse_line(text_line)
                    if ev is not None:
                        yield ev
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {exc.code}: {err_body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Stream interrupted ({self.base_url}): {exc.reason}") from exc


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="gow",
        description="Gow CLI — terminal AI coding agent sharing sessions.db with Gow Web UI.",
    )
    parser.add_argument(
        "args",
        nargs="*",
        help="Prompt text, or subcommand: sessions | map | checkpoints | rewind <cp_id> | fork <cp_id>",
    )
    parser.add_argument(
        "-w",
        "--workspace",
        default=".",
        help="Workspace directory for local mode (default: current directory).",
    )
    parser.add_argument(
        "--server",
        default=os.environ.get("GOW_SERVER_URL", ""),
        help="Connect to a running Gow server (e.g. http://127.0.0.1:8000).",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("GOW_AUTH_TOKEN", ""),
        help="Bearer auth token when connecting to a protected Gow server.",
    )
    parser.add_argument(
        "-s",
        "--session",
        default="",
        help="Session ID to resume or inspect.",
    )
    parser.add_argument(
        "-m",
        "--mode",
        choices=("build", "plan", "review"),
        default="build",
        help="Agent mode (default: build).",
    )
    parser.add_argument(
        "--model",
        default="",
        help="Override LLM model for this run.",
    )
    parser.add_argument(
        "--policy",
        choices=("ask", "auto"),
        default="",
        help="Tool confirmation policy (ask | auto).",
    )
    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Auto-approve shell/mutating tool requests (same as --policy auto).",
    )
    parser.add_argument(
        "-f",
        "--file",
        action="append",
        default=[],
        help="Attach workspace file to context (repeatable).",
    )
    parser.add_argument(
        "--no-files",
        action="store_true",
        help="For `gow rewind`: only rewind conversation without restoring workspace files.",
    )
    parser.add_argument(
        "--max-chars",
        type=int,
        default=3500,
        help="Character budget for `gow map` (default: 3500).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON for inspection subcommands.",
    )
    return parser.parse_args(argv)


class _EventPrinter:
    """Render Gow SSE events cleanly to a terminal stream."""

    def __init__(
        self,
        out: TextIO,
        err: TextIO,
        *,
        auto_approve: bool,
        on_approval: Callable[[str, str, str, str], str],
    ) -> None:
        self.out = out
        self.err = err
        self.color = _use_color(out)
        self.auto_approve = auto_approve
        self.on_approval = on_approval
        self._in_text = False
        self.session_id: str = ""
        self.last_error: str = ""

    def _end_text_line(self) -> None:
        if self._in_text:
            self.out.write("\n")
            self.out.flush()
            self._in_text = False

    def handle(self, ev: dict[str, Any]) -> None:
        ev_type = str(ev.get("type") or "")
        p = ev.get("payload")
        payload: dict[str, Any] = p if isinstance(p, dict) else {}

        if ev_type == "agent.start":
            self.session_id = str(payload.get("sessionId") or self.session_id)
            model = str(payload.get("model") or "")
            mode = str(payload.get("mode") or "")
            demo_tag = " [demo]" if payload.get("demo") else ""
            cp_id = ""
            uitem = payload.get("userItem")
            if isinstance(uitem, dict) and uitem.get("checkpointId"):
                cp_id = f" · cp:{uitem['checkpointId']}"
            self.err.write(
                _c(f"▸ gow ({mode} · {model}{demo_tag}{cp_id})\n", _DIM, self.color)
            )
            self.err.flush()

        elif ev_type == "agent.reasoning_trace":
            self._end_text_line()
            snippet = str(payload.get("text") or "").strip().replace("\n", " ")[:140]
            if snippet:
                self.err.write(_c(f"  thought: {snippet}\n", _DIM, self.color))
                self.err.flush()

        elif ev_type == "tool.started":
            self._end_text_line()
            verb = str(payload.get("verb") or payload.get("tool") or "tool")
            target = str(payload.get("target") or "")
            self.err.write(_c(f"  ● {verb} {target}\n", _CYAN, self.color))
            self.err.flush()

        elif ev_type == "tool.finished":
            ms = payload.get("ms", 0)
            status = str(payload.get("status") or "done")
            add = payload.get("add")
            dele = payload.get("del")
            diff_str = f" (+{add}/-{dele})" if (add or dele) else ""
            diags = payload.get("diagnostics") or []
            diag_str = ""
            if isinstance(diags, list) and diags:
                diag_str = _c(f" [{len(diags)} diagnostics]", _YELLOW, self.color)
            color_code = _RED if status == "denied" else _DIM
            self.err.write(
                _c(f"    ↳ {status} ({ms}ms){diff_str}", color_code, self.color)
                + diag_str
                + "\n"
            )
            if isinstance(diags, list):
                for d in diags[:5]:
                    if isinstance(d, dict):
                        loc = f"L{d.get('line')}" if d.get("line") else ""
                        msg = str(d.get("message") or "")
                        self.err.write(
                            _c(
                                f"      ! [{d.get('source', 'lint')}] {loc} {msg}\n",
                                _YELLOW,
                                self.color,
                            )
                        )
            self.err.flush()

        elif ev_type == "gate.command_finished":
            self._end_text_line()
            cmd = str(payload.get("cmd") or "")
            status = str(payload.get("status") or "")
            ok = status == "pass"
            self.err.write(
                _c(
                    f"  ✓ TestGate `{cmd}`: {status}\n"
                    if ok
                    else f"  ✗ TestGate `{cmd}`: {status}\n",
                    _GREEN if ok else _RED,
                    self.color,
                )
            )
            self.err.flush()

        elif ev_type == "permission.requested":
            self._end_text_line()
            aid = str(payload.get("approvalId") or "")
            tool = str(payload.get("tool") or "tool")
            cmd = str(payload.get("command") or "")
            risk = str(payload.get("riskLevel") or "medium").upper()
            self.err.write(
                _c(f"  ? Approval [{risk}] {tool}: {cmd}\n", _YELLOW, self.color)
            )
            self.err.flush()
            decision = self.on_approval(aid, tool, cmd, risk)
            self.err.write(_c(f"    → {decision}\n", _DIM, self.color))
            self.err.flush()

        elif ev_type == "agent.text_delta":
            delta = str(payload.get("delta") or "")
            if delta:
                self.out.write(delta)
                self.out.flush()
                self._in_text = True

        elif ev_type == "agent.error":
            self._end_text_line()
            self.last_error = str(payload.get("error") or "Unknown error")
            self.err.write(_c(f"Error: {self.last_error}\n", _RED, self.color))
            self.err.flush()

        elif ev_type == "agent.done":
            self._end_text_line()
            tokens = payload.get("tokens", 0)
            cost = float(payload.get("cost") or 0.0)
            gate = str(payload.get("gateStatus") or "IDLE")
            self.err.write(
                _c(
                    f"✓ done · {tokens} tok · ${cost:.4f} · gate:{gate} · session:{self.session_id}\n",
                    _DIM,
                    self.color,
                )
            )
            self.err.flush()


def _prompt_user_approval(
    tool: str,
    cmd: str,
    risk: str,
    *,
    auto_approve: bool,
    stdin: TextIO,
    err: TextIO,
) -> str:
    if auto_approve:
        return "approved"
    try:
        is_tty = bool(stdin.isatty())
    except Exception:  # noqa: BLE001
        is_tty = False
    if not is_tty:
        err.write("Non-interactive stdin without --yes: denying tool request.\n")
        return "denied"
    err.write(f"Allow {tool} ({risk})? [y/N] ")
    err.flush()
    ans = stdin.readline().strip().lower()
    return "approved" if ans in ("y", "yes") else "denied"


def _create_local_manager(
    workspace: Path,
    *,
    llm_factory: LLMFactory | None = None,
) -> SessionManager:
    ws = workspace.resolve()
    cfg = ServerConfig(workspace_root=ws)
    state_dir = cfg.state_dir or (ws / ".gow")
    settings_store = SettingsStore(state_dir / "settings.json")
    return SessionManager(cfg, settings_store, llm_factory=llm_factory)


def _print_sessions_table(sessions: list[dict[str, Any]], out: TextIO, color: bool) -> None:
    if not sessions:
        out.write("No sessions found.\n")
        return
    for s in sessions:
        sid = str(s.get("id") or "")
        title = str(s.get("title") or "")
        toks = int(s.get("tokens") or 0)
        upd = str(s.get("updatedAt") or "")
        out.write(
            f"{_c(sid, _CYAN, color)}  {title}  "
            f"{_c(f'({toks} tok · {upd})', _DIM, color)}\n"
        )


def _print_checkpoints_table(cps: list[dict[str, Any]], out: TextIO, color: bool) -> None:
    if not cps:
        out.write("No checkpoints recorded for this session.\n")
        return
    for cp in cps:
        cid = str(cp.get("id") or "")
        turn = cp.get("turnIndex", 0)
        kind = str(cp.get("snapshotKind") or "")
        preview = str(cp.get("promptPreview") or "")
        out.write(
            f"{_c(cid, _YELLOW, color)}  turn {turn} [{kind}]  {preview}\n"
        )


async def _run_local_turn(
    mgr: SessionManager,
    session_id: str,
    *,
    prompt: str,
    mode: str,
    model: str | None,
    policy: str | None,
    files: list[str],
    auto_approve: bool,
    stdin: TextIO,
    out: TextIO,
    err: TextIO,
) -> int:
    def _on_approval(aid: str, tool: str, cmd: str, risk: str) -> str:
        dec = _prompt_user_approval(
            tool, cmd, risk, auto_approve=auto_approve, stdin=stdin, err=err
        )
        mgr.resolve_approval(session_id, aid, dec)
        return dec

    printer = _EventPrinter(out, err, auto_approve=auto_approve, on_approval=_on_approval)
    printer.session_id = session_id

    # Drain stream while allowing interactive approval resolution without blocking loop
    async for raw_chunk in mgr.stream_prompt(
        session_id,
        prompt=prompt,
        mode=mode,
        model=model or None,
        policy=policy or None,
        files=files,
    ):
        for line in raw_chunk.splitlines():
            ev = parse_sse_line(line)
            if ev is not None:
                printer.handle(ev)
    return 1 if printer.last_error else 0


def _run_daemon_turn(
    client: GowDaemonClient,
    session_id: str,
    *,
    prompt: str,
    mode: str,
    model: str | None,
    policy: str | None,
    files: list[str],
    auto_approve: bool,
    stdin: TextIO,
    out: TextIO,
    err: TextIO,
) -> int:
    def _on_approval(aid: str, tool: str, cmd: str, risk: str) -> str:
        dec = _prompt_user_approval(
            tool, cmd, risk, auto_approve=auto_approve, stdin=stdin, err=err
        )
        try:
            client.resolve_approval(session_id, aid, dec)
        except Exception as exc:  # noqa: BLE001
            err.write(f"Failed to send approval: {exc}\n")
        return dec

    printer = _EventPrinter(out, err, auto_approve=auto_approve, on_approval=_on_approval)
    printer.session_id = session_id
    for ev in client.stream_prompt(
        session_id,
        prompt=prompt,
        mode=mode,
        model=model or None,
        policy=policy or None,
        files=files,
    ):
        printer.handle(ev)
    return 1 if printer.last_error else 0


def _pick_or_create_session_local(mgr: SessionManager, requested_id: str, title: str) -> str:
    if requested_id:
        existing = mgr.get_session(requested_id)
        if existing is not None:
            return existing.id
    rec = mgr.create_session(title=title[:36] or "CLI session")
    return rec.id


def _pick_or_create_session_daemon(
    client: GowDaemonClient, requested_id: str, title: str
) -> str:
    if requested_id:
        return requested_id
    created = client.create_session(title=title[:36] or "CLI session")
    return str(created.get("id") or "")


def _run_repl(
    ns: argparse.Namespace,
    *,
    client: GowDaemonClient | None,
    mgr: SessionManager | None,
    stdin: TextIO,
    out: TextIO,
    err: TextIO,
) -> int:
    color = _use_color(out)
    mode = str(ns.mode)
    policy = "auto" if ns.yes else (str(ns.policy) or "ask")
    model = str(ns.model or "")
    files = list(ns.file or [])

    if client is not None:
        h = client.health()
        sid = _pick_or_create_session_daemon(client, ns.session, "CLI REPL")
        banner = f"gow CLI (daemon: {client.base_url} · {h.get('project', '')} · {h.get('mode', '')})"
    else:
        assert mgr is not None
        sid = _pick_or_create_session_local(mgr, ns.session, "CLI REPL")
        live = "live" if mgr.is_live_llm_configured() else "demo"
        banner = f"gow CLI (local: {mgr.config.workspace_root.name} · {live} · shared sessions.db)"

    out.write(_c(f"{banner}\n", _BOLD, color))
    out.write(
        _c(
            f"Session: {sid}  |  /help · /sessions · /checkpoints · /rewind <cp> · /fork <cp> · /map · /quit\n",
            _DIM,
            color,
        )
    )
    out.flush()

    while True:
        try:
            out.write(_c(f"\ngow[{mode}]> ", _GREEN, color))
            out.flush()
            line = stdin.readline()
            if not line:
                break
        except KeyboardInterrupt:
            out.write("\n")
            break
        text = line.strip()
        if not text:
            continue
        if text in ("/quit", "/exit", "exit", "quit"):
            break
        if text == "/help":
            out.write(
                "Commands:\n"
                "  /sessions          List sessions\n"
                "  /new [title]       Start a new session\n"
                "  /use <sid>         Switch active session\n"
                "  /checkpoints       List checkpoints in active session\n"
                "  /rewind <cp_id>    Rewind chat + workspace files to checkpoint\n"
                "  /fork <cp_id>      Fork a new session from checkpoint\n"
                "  /map               Show AST repository map\n"
                "  /mode <m>          Switch mode (build|plan|review)\n"
                "  /policy <p>        Switch policy (ask|auto)\n"
                "  /quit              Exit CLI\n"
            )
            continue
        if text == "/sessions":
            items = client.list_sessions() if client else mgr.list_sessions()  # type: ignore[union-attr]
            _print_sessions_table(items, out, color)
            continue
        if text.startswith("/new"):
            title = text[4:].strip() or "CLI session"
            sid = (
                _pick_or_create_session_daemon(client, "", title)
                if client
                else _pick_or_create_session_local(mgr, "", title)  # type: ignore[arg-type]
            )
            out.write(f"Switched to new session: {sid}\n")
            continue
        if text.startswith("/use "):
            sid = text[5:].strip()
            out.write(f"Active session: {sid}\n")
            continue
        if text == "/checkpoints":
            cps = client.list_checkpoints(sid) if client else mgr.list_checkpoints(sid)  # type: ignore[union-attr]
            _print_checkpoints_table(cps, out, color)
            continue
        if text.startswith("/rewind ") or text.startswith("/fork "):
            is_fork = text.startswith("/fork ")
            cp_id = text.split(None, 1)[1].strip()
            try:
                res = (
                    client.rewind_session(
                        sid, cp_id, restore_files=not is_fork, mode="fork" if is_fork else "rewind"
                    )
                    if client
                    else mgr.rewind_session(  # type: ignore[union-attr]
                        sid, cp_id, restore_files=not is_fork, mode="fork" if is_fork else "rewind"
                    )
                )
                new_sess = res.get("session") or {}
                if is_fork and new_sess.get("id"):
                    sid = str(new_sess["id"])
                    out.write(f"Forked into new session: {sid}\n")
                else:
                    out.write(f"Rewound session {sid} to checkpoint {cp_id}\n")
            except Exception as exc:  # noqa: BLE001
                err.write(_c(f"Rewind error: {exc}\n", _RED, color))
            continue
        if text == "/map":
            rmap = (
                client.get_repo_map(ns.max_chars)
                if client
                else build_repo_map(mgr.config.workspace_root, max_chars=ns.max_chars)  # type: ignore[union-attr]
            )
            out.write(str(rmap.get("text") or "(empty repo map)") + "\n")
            continue
        if text.startswith("/mode "):
            cand = text[6:].strip()
            if cand in ("build", "plan", "review"):
                mode = cand
                out.write(f"Mode set to: {mode}\n")
            else:
                err.write("Valid modes: build, plan, review\n")
            continue
        if text.startswith("/policy "):
            cand = text[8:].strip()
            if cand in ("ask", "auto"):
                policy = cand
                out.write(f"Policy set to: {policy}\n")
            else:
                err.write("Valid policies: ask, auto\n")
            continue

        if client is not None:
            _run_daemon_turn(
                client,
                sid,
                prompt=text,
                mode=mode,
                model=model or None,
                policy=policy,
                files=files,
                auto_approve=(policy == "auto"),
                stdin=stdin,
                out=out,
                err=err,
            )
        else:
            assert mgr is not None
            asyncio.run(
                _run_local_turn(
                    mgr,
                    sid,
                    prompt=text,
                    mode=mode,
                    model=model or None,
                    policy=policy,
                    files=files,
                    auto_approve=(policy == "auto"),
                    stdin=stdin,
                    out=out,
                    err=err,
                )
            )
    return 0


def run_cli(
    argv: list[str] | None = None,
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    llm_factory: LLMFactory | None = None,
) -> int:
    """Execute the Gow CLI with injectable I/O streams and optional mock LLM factory."""
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout
    err_stream = stderr if stderr is not None else sys.stderr
    color = _use_color(out_stream)

    ns = parse_args(argv)
    server_url = str(ns.server or "").strip()
    client = GowDaemonClient(server_url, token=str(ns.token or "")) if server_url else None
    ws_path = Path(ns.workspace).resolve()
    mgr: SessionManager | None = None

    def _get_mgr() -> SessionManager:
        nonlocal mgr
        if mgr is None:
            mgr = _create_local_manager(ws_path, llm_factory=llm_factory)
        return mgr

    pos = list(ns.args or [])
    cmd = pos[0] if pos else ""

    try:
        # Subcommands: sessions | map | checkpoints | rewind | fork
        if cmd == "sessions" and len(pos) == 1:
            items = client.list_sessions() if client else _get_mgr().list_sessions()
            if ns.json:
                out_stream.write(json.dumps({"sessions": items}, ensure_ascii=False, indent=2) + "\n")
            else:
                _print_sessions_table(items, out_stream, color)
            return 0

        if cmd == "map" and len(pos) == 1:
            rmap = (
                client.get_repo_map(ns.max_chars)
                if client
                else build_repo_map(ws_path, max_chars=ns.max_chars)
            )
            if ns.json:
                out_stream.write(json.dumps(rmap, ensure_ascii=False, indent=2) + "\n")
            else:
                out_stream.write(str(rmap.get("text") or "(empty repo map)") + "\n")
            return 0

        if cmd == "checkpoints" and len(pos) == 1:
            sid = str(ns.session or "")
            if not sid:
                items = client.list_sessions() if client else _get_mgr().list_sessions()
                if not items:
                    err_stream.write("No sessions found.\n")
                    return 1
                sid = str(items[0].get("id") or "")
            cps = client.list_checkpoints(sid) if client else _get_mgr().list_checkpoints(sid)
            if ns.json:
                out_stream.write(
                    json.dumps({"sessionId": sid, "checkpoints": cps}, ensure_ascii=False, indent=2)
                    + "\n"
                )
            else:
                _print_checkpoints_table(cps, out_stream, color)
            return 0

        if cmd in ("rewind", "fork") and len(pos) == 2:
            cp_id = pos[1]
            sid = str(ns.session or "")
            if not sid:
                items = client.list_sessions() if client else _get_mgr().list_sessions()
                if not items:
                    err_stream.write("No sessions found.\n")
                    return 1
                sid = str(items[0].get("id") or "")
            restore_files = (not ns.no_files) and (cmd == "rewind")
            res = (
                client.rewind_session(sid, cp_id, restore_files=restore_files, mode=cmd)
                if client
                else _get_mgr().rewind_session(sid, cp_id, restore_files=restore_files, mode=cmd)
            )
            if ns.json:
                out_stream.write(json.dumps(res, ensure_ascii=False, indent=2) + "\n")
            else:
                sess = res.get("session") or {}
                out_stream.write(
                    f"{cmd.title()} complete -> session {sess.get('id', sid)} "
                    f"(files restored: {res.get('restoredFiles')})\n"
                )
            return 0

        if cmd == "pr":
            from kinetic_sdk.server.github_pr import (
                create_pull_request,
                generate_pr_draft,
                list_pull_requests,
            )

            sub = pos[1] if len(pos) > 1 else "draft"
            if sub == "list":
                pr_res = (
                    client._request_json("GET", "/git/prs")
                    if client
                    else list_pull_requests(ws_path)
                )
            elif sub == "create":
                draft_data = (
                    client._request_json("POST", "/git/pr/draft", {})
                    if client
                    else generate_pr_draft(ws_path)
                )
                title = " ".join(pos[2:]).strip() or str(draft_data.get("title") or "")
                body = str(draft_data.get("body") or "")
                pr_res = (
                    client._request_json(
                        "POST",
                        "/git/pr/create",
                        {"title": title, "body": body, "draft": False, "push": True},
                    )
                    if client
                    else create_pull_request(ws_path, title=title, body=body)
                )
            else:
                pr_res = (
                    client._request_json("POST", "/git/pr/draft", {})
                    if client
                    else generate_pr_draft(ws_path)
                )
            if ns.json:
                out_stream.write(json.dumps(pr_res, ensure_ascii=False, indent=2) + "\n")
            else:
                if sub == "list":
                    prs = pr_res.get("prs") or []
                    if not prs:
                        out_stream.write(pr_res.get("error") or "(no pull requests)\n")
                    else:
                        for pr in prs:
                            out_stream.write(
                                f"#{pr.get('number')} [{pr.get('state')}] {pr.get('title')} "
                                f"({pr.get('headRefName')} -> {pr.get('baseRefName')})\n"
                            )
                elif sub == "create":
                    if pr_res.get("ok"):
                        out_stream.write(f"PR created: {pr_res.get('url') or pr_res.get('output')}\n")
                    else:
                        err_stream.write(f"PR creation failed: {pr_res.get('error')}\n")
                        return 1
                else:
                    out_stream.write(
                        f"Branch: {pr_res.get('branch')} -> {pr_res.get('baseBranch')} "
                        f"(ahead: {pr_res.get('aheadCount')}, dirty: {pr_res.get('dirtyCount')})\n"
                        f"Title: {pr_res.get('title')}\n\n{pr_res.get('body')}\n"
                    )
            return 0

        if cmd == "lsp":
            action = pos[1] if len(pos) > 1 else "status"
            target_file = pos[2] if len(pos) > 2 else ""
            sym = pos[3] if len(pos) > 3 else ""
            if client is not None:
                lsp_res = (
                    client._request_json("GET", "/workspace/lsp/status")
                    if action == "status"
                    else client._request_json(
                        "POST",
                        "/workspace/lsp/query",
                        {"action": action, "path": target_file, "symbol": sym},
                    )
                )
            else:
                lsp_res = (
                    _get_mgr().lsp_status()
                    if action == "status"
                    else _get_mgr().lsp_query(action, target_file, symbol=sym)
                )
            out_stream.write(json.dumps(lsp_res, ensure_ascii=False, indent=2) + "\n")
            return 0

        if cmd == "mcp-serve":
            from kinetic_sdk.server.mcp_expose import serve_gow_mcp_stdio

            allow_write = "--allow-write" in pos[1:]
            allow_shell = "--allow-shell" in pos[1:]
            serve_gow_mcp_stdio(
                ws_path,
                allow_write=allow_write,
                allow_shell=allow_shell,
            )
            return 0

        if cmd == "search":
            query = " ".join(pos[1:]).strip()
            if not query:
                err_stream.write("Usage: gow search <query>\n")
                return 1
            search_res = (
                client._request_json(
                    "GET", f"/workspace/search?q={urllib.parse.quote(query)}&top_k=8"
                )
                if client is not None
                else _get_mgr().semantic_search(query, top_k=8)
            )
            if ns.json:
                out_stream.write(json.dumps(search_res, ensure_ascii=False, indent=2) + "\n")
            else:
                hits = search_res.get("results") or []
                if not hits:
                    out_stream.write("No semantic matches found.\n")
                for h in hits:
                    out_stream.write(
                        f"[{h.get('score')}] {h.get('path')}:{h.get('startLine')}-{h.get('endLine')} "
                        f"({h.get('kind')} {h.get('symbol')})\n"
                    )
            return 0

        if cmd == "analytics":
            data = (
                client._request_json("GET", "/analytics")
                if client is not None
                else _get_mgr().get_analytics()
            )
            if ns.json:
                out_stream.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
            else:
                s = data.get("summary") or {}
                out_stream.write(
                    f"Sessions: {s.get('totalSessions', 0)} | "
                    f"Tokens: {s.get('totalTokens', 0):,} (cached {s.get('totalCachedTokens', 0):,}) | "
                    f"Cost: ${float(s.get('totalCostUsd', 0.0)):.4f} | "
                    f"Tools: {s.get('totalToolCalls', 0)} | "
                    f"Subagents: {s.get('totalSubagentRuns', 0)}\n"
                )
            return 0

        if cmd == "jobs":
            jobs_data = (
                client._request_json("GET", "/jobs")
                if client is not None
                else {"jobs": _get_mgr().list_background_jobs()}
            )
            if ns.json:
                out_stream.write(json.dumps(jobs_data, ensure_ascii=False, indent=2) + "\n")
            else:
                jobs = jobs_data.get("jobs") or []
                if not jobs:
                    out_stream.write("(no background jobs)\n")
                for j in jobs:
                    branch_str = f"({j['branch']})" if j.get("branch") else ""
                    out_stream.write(
                        f"{j.get('id')} [{j.get('status')}] {j.get('title')} {branch_str}\n"
                    )
            return 0

        if cmd == "bg":
            job_prompt = " ".join(pos[1:]).strip()
            if not job_prompt:
                err_stream.write("Usage: gow bg <prompt>\n")
                return 1
            if client is not None:
                job_res = client._request_json(
                    "POST",
                    "/jobs",
                    {"prompt": job_prompt, "mode": ns.mode or "build", "useWorktree": True},
                )
            else:
                local_mgr = _get_mgr()
                created = local_mgr.enqueue_background_job(
                    prompt=job_prompt,
                    mode=ns.mode or "build",
                    use_worktree=True,
                    start_immediately=False,
                )
                job_res = asyncio.run(local_mgr._background_jobs.run_job_now(str(created["id"])))
            if ns.json:
                out_stream.write(json.dumps(job_res, ensure_ascii=False, indent=2) + "\n")
            else:
                out_stream.write(
                    f"Job {job_res.get('id')} [{job_res.get('status')}]: {job_res.get('summary') or job_res.get('title')}\n"
                )
            return 0

        if cmd == "review-pr":
            base_ref = "HEAD~1"
            pr_num: int | None = None
            post_flag = False
            use_llm = True
            i = 1
            while i < len(pos):
                tok = pos[i]
                if tok == "--base" and i + 1 < len(pos):
                    base_ref = pos[i + 1]
                    i += 2
                elif tok == "--pr" and i + 1 < len(pos):
                    pr_num = int(pos[i + 1])
                    i += 2
                elif tok == "--post":
                    post_flag = True
                    i += 1
                elif tok == "--no-llm":
                    use_llm = False
                    i += 1
                else:
                    i += 1
            rev = (
                client._request_json(
                    "POST",
                    "/ci/review-pr",
                    {
                        "base": base_ref,
                        "prNumber": pr_num,
                        "postComment": post_flag,
                        "useLlm": use_llm,
                    },
                )
                if client is not None
                else asyncio.run(
                    _get_mgr().review_pr(
                        base=base_ref,
                        pr_number=pr_num,
                        post_comment=post_flag,
                        use_llm=use_llm,
                    )
                )
            )
            if ns.json:
                out_stream.write(json.dumps(rev, ensure_ascii=False, indent=2) + "\n")
            else:
                out_stream.write(str(rev.get("markdown") or "") + "\n")
            return 0

        if cmd == "fix-ci":
            log_text = ""
            if len(pos) > 1 and Path(pos[1]).is_file():
                log_text = Path(pos[1]).read_text(encoding="utf-8", errors="replace")
            elif not in_stream.isatty():
                log_text = in_stream.read()
            if not log_text.strip():
                err_stream.write("Usage: gow fix-ci <log_file> (or pipe CI log via stdin)\n")
                return 1
            fix_res = (
                client._request_json("POST", "/ci/fix-ci", {"logText": log_text, "runAgent": True})
                if client is not None
                else asyncio.run(_get_mgr().fix_ci(log_text=log_text, run_agent=True))
            )
            if ns.json:
                out_stream.write(json.dumps(fix_res, ensure_ascii=False, indent=2) + "\n")
            else:
                out_stream.write(str(fix_res.get("result") or fix_res.get("summary") or "") + "\n")
            return 0

        # Check piped stdin for one-shot headless execution
        piped_text = ""
        try:
            if not in_stream.isatty():
                piped_text = in_stream.read().strip()
        except Exception:  # noqa: BLE001
            piped_text = ""

        prompt_parts: list[str] = []
        if pos:
            prompt_parts.append(" ".join(pos))
        if piped_text:
            prompt_parts.append(f"--- stdin ---\n{piped_text}")
        combined_prompt = "\n\n".join(prompt_parts).strip()

        if combined_prompt:
            effective_policy = "auto" if ns.yes else (str(ns.policy) or None)
            auto_approve = bool(ns.yes or effective_policy == "auto")
            if client is not None:
                sid = _pick_or_create_session_daemon(client, ns.session, combined_prompt)
                return _run_daemon_turn(
                    client,
                    sid,
                    prompt=combined_prompt,
                    mode=str(ns.mode),
                    model=str(ns.model or "") or None,
                    policy=effective_policy,
                    files=list(ns.file or []),
                    auto_approve=auto_approve,
                    stdin=in_stream,
                    out=out_stream,
                    err=err_stream,
                )
            local_mgr = _get_mgr()
            sid = _pick_or_create_session_local(local_mgr, ns.session, combined_prompt)
            return asyncio.run(
                _run_local_turn(
                    local_mgr,
                    sid,
                    prompt=combined_prompt,
                    mode=str(ns.mode),
                    model=str(ns.model or "") or None,
                    policy=effective_policy,
                    files=list(ns.file or []),
                    auto_approve=auto_approve,
                    stdin=in_stream,
                    out=out_stream,
                    err=err_stream,
                )
            )

        # Interactive REPL
        return _run_repl(
            ns,
            client=client,
            mgr=None if client else _get_mgr(),
            stdin=in_stream,
            out=out_stream,
            err=err_stream,
        )
    except Exception as exc:  # noqa: BLE001
        err_stream.write(_c(f"gow error: {exc}\n", _RED, color))
        return 1


def main(argv: list[str] | None = None) -> None:
    raise SystemExit(run_cli(argv))


if __name__ == "__main__":
    main()
