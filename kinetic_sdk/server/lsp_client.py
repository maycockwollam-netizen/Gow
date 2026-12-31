"""Zero-dependency LSP (Language Server Protocol) client and agent tool for Gow.

Speaks standard JSON-RPC 2.0 with ``Content-Length`` framing over stdio to
auto-detected language servers (``pyright-langserver``, ``pylsp``,
``typescript-language-server``, ``gopls``, ``rust-analyzer``), or custom
configured commands.

When no language server binary is installed for a file's language (or when
``allow_spawn=False``), :class:`LSPManager` seamlessly falls back to a fast,
workspace-confined Python AST + regex symbol/reference analyzer and
:func:`run_file_diagnostics`, so agents always get accurate code navigation.
"""

from __future__ import annotations

import ast
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any

from kinetic_sdk.server.code_intel import run_file_diagnostics
from kinetic_sdk.tool import Tool, ToolResult

_PROTECTED_DIRS = frozenset({".git", ".gow", ".kinetic", "node_modules", "__pycache__", ".venv", "venv"})

_EXT_TO_LANGUAGE: dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".ts": "typescript",
    ".tsx": "typescriptreact",
    ".js": "javascript",
    ".jsx": "javascriptreact",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".go": "go",
    ".rs": "rust",
}

_LANGUAGE_SERVERS: dict[str, list[list[str]]] = {
    "python": [["pyright-langserver", "--stdio"], ["pylsp"]],
    "typescript": [["typescript-language-server", "--stdio"]],
    "typescriptreact": [["typescript-language-server", "--stdio"]],
    "javascript": [["typescript-language-server", "--stdio"]],
    "javascriptreact": [["typescript-language-server", "--stdio"]],
    "go": [["gopls"]],
    "rust": [["rust-analyzer"]],
}


def _path_to_uri(path: Path) -> str:
    return path.resolve().as_uri()


def _uri_to_relpath(uri: str, root: Path) -> str:
    parsed = urllib.parse.urlparse(uri)
    if parsed.scheme == "file":
        raw_path = urllib.parse.unquote(parsed.path)
        try:
            return Path(raw_path).resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return raw_path
    return uri


def _detect_language(path: Path) -> str:
    return _EXT_TO_LANGUAGE.get(path.suffix.lower(), "plaintext")


def _resolve_workspace_path(root: Path, rel_path: str) -> Path:
    norm = (rel_path or "").strip().replace("\\", "/")
    if not norm:
        raise ValueError("path is required")
    parts = [p for p in Path(norm).parts if p not in ("", ".")]
    if ".." in parts:
        raise ValueError("path must not contain '..'")
    if any(p in (".git", ".gow", ".kinetic") for p in parts):
        raise ValueError(f"access to protected path {rel_path!r} is denied")
    resolved = (root / norm).resolve()
    root_resolved = root.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"path {rel_path!r} escapes workspace") from exc
    return resolved


class LSPClientError(RuntimeError):
    """Raised when an LSP JSON-RPC request fails or times out."""


class LSPClient:
    """Minimal JSON-RPC 2.0 ``Content-Length`` stdio client for a single LSP server."""

    def __init__(
        self,
        command: list[str],
        workspace_root: Path,
        *,
        timeout: float = 10.0,
    ) -> None:
        self.command = list(command)
        self.workspace_root = workspace_root.resolve()
        self.timeout = max(1.0, float(timeout))
        self._proc: subprocess.Popen[bytes] | None = None
        self._next_id = 1
        self._lock = threading.Lock()
        self._pending: dict[int, queue.Queue[dict[str, Any]]] = {}
        self._diagnostics: dict[str, list[dict[str, Any]]] = {}
        self._opened_docs: dict[str, int] = {}
        self._reader: threading.Thread | None = None
        self._closed = False
        self._initialized = False

    def start(self) -> None:
        if self._proc is not None:
            return
        kwargs: dict[str, Any] = {
            "cwd": str(self.workspace_root),
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.DEVNULL,
        }
        if os.name != "nt":
            kwargs["start_new_session"] = True
        self._proc = subprocess.Popen(self.command, **kwargs)
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

        init_params = {
            "processId": os.getpid(),
            "rootUri": _path_to_uri(self.workspace_root),
            "workspaceFolders": [
                {"uri": _path_to_uri(self.workspace_root), "name": self.workspace_root.name}
            ],
            "capabilities": {
                "textDocument": {
                    "definition": {"dynamicRegistration": False},
                    "references": {"dynamicRegistration": False},
                    "hover": {"contentFormat": ["markdown", "plaintext"]},
                    "documentSymbol": {"hierarchicalDocumentSymbolSupport": True},
                    "publishDiagnostics": {},
                }
            },
        }
        self.request("initialize", init_params)
        self.notify("initialized", {})
        self._initialized = True

    def _write_message(self, payload: dict[str, Any]) -> None:
        if self._proc is None or self._proc.stdin is None or self._closed:
            raise LSPClientError("LSP server process is not running")
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        self._proc.stdin.write(header + body)
        self._proc.stdin.flush()

    def _read_loop(self) -> None:
        assert self._proc is not None and self._proc.stdout is not None
        stream = self._proc.stdout
        try:
            while not self._closed:
                content_length = 0
                while True:
                    line = stream.readline()
                    if not line:
                        return
                    stripped = line.strip()
                    if not stripped:
                        break
                    if stripped.lower().startswith(b"content-length:"):
                        try:
                            content_length = int(stripped.split(b":", 1)[1].strip())
                        except ValueError:
                            content_length = 0
                if content_length <= 0 or content_length > 16 * 1024 * 1024:
                    continue
                raw = stream.read(content_length)
                if not raw:
                    return
                try:
                    msg = json.loads(raw.decode("utf-8", errors="replace"))
                except json.JSONDecodeError:
                    continue
                if not isinstance(msg, dict):
                    continue
                if "id" in msg and ("result" in msg or "error" in msg):
                    req_id = msg["id"]
                    with self._lock:
                        q = self._pending.pop(req_id, None)
                    if q is not None:
                        q.put(msg)
                elif msg.get("method") == "textDocument/publishDiagnostics":
                    params = msg.get("params") or {}
                    uri = str(params.get("uri") or "")
                    diags = params.get("diagnostics") or []
                    if uri and isinstance(diags, list):
                        with self._lock:
                            self._diagnostics[uri] = list(diags)
        except Exception:  # noqa: BLE001 - daemon reader terminates cleanly
            pass
        finally:
            with self._lock:
                for q in self._pending.values():
                    q.put({"error": {"code": -32000, "message": "LSP server closed"}})
                self._pending.clear()

    def notify(self, method: str, params: dict[str, Any]) -> None:
        with self._lock:
            self._write_message({"jsonrpc": "2.0", "method": method, "params": params})

    def request(self, method: str, params: dict[str, Any], *, timeout: float | None = None) -> Any:
        q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=1)
        with self._lock:
            req_id = self._next_id
            self._next_id += 1
            self._pending[req_id] = q
            self._write_message(
                {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}
            )
        try:
            resp = q.get(timeout=timeout or self.timeout)
        except queue.Empty as exc:
            with self._lock:
                self._pending.pop(req_id, None)
            raise LSPClientError(f"LSP request {method!r} timed out") from exc
        if "error" in resp and resp["error"] is not None:
            raise LSPClientError(f"LSP error in {method!r}: {resp['error']}")
        return resp.get("result")

    def sync_document(self, path: Path) -> str:
        uri = _path_to_uri(path)
        text = path.read_text(encoding="utf-8", errors="replace")
        lang = _detect_language(path)
        version = self._opened_docs.get(uri, 0) + 1
        if uri not in self._opened_docs:
            self.notify(
                "textDocument/didOpen",
                {
                    "textDocument": {
                        "uri": uri,
                        "languageId": lang,
                        "version": version,
                        "text": text,
                    }
                },
            )
        else:
            self.notify(
                "textDocument/didChange",
                {
                    "textDocument": {"uri": uri, "version": version},
                    "contentChanges": [{"text": text}],
                },
            )
        self._opened_docs[uri] = version
        return uri

    def get_diagnostics(self, uri: str) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._diagnostics.get(uri, []))

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        if self._initialized and proc.poll() is None:
            try:
                body = json.dumps({"jsonrpc": "2.0", "method": "exit"}).encode("utf-8")
                hdr = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
                if proc.stdin is not None:
                    proc.stdin.write(hdr + body)
                    proc.stdin.flush()
            except Exception:  # noqa: BLE001
                pass
        if proc.stdin is not None:
            try:
                proc.stdin.close()
            except Exception:  # noqa: BLE001
                pass
        if proc.poll() is None:
            pgid: int | None = None
            if os.name != "nt":
                try:
                    pgid = os.getpgid(proc.pid)
                except OSError:
                    pgid = None
            if pgid is not None and pgid != os.getpgrp():
                try:
                    os.killpg(pgid, signal.SIGTERM)
                except OSError:
                    proc.terminate()
            else:
                proc.terminate()
            try:
                proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                if pgid is not None and pgid != os.getpgrp():
                    try:
                        os.killpg(pgid, signal.SIGKILL)
                    except OSError:
                        proc.kill()
                else:
                    proc.kill()
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    pass


def _extract_word_at(text: str, line_1: int, col_1: int) -> str:
    lines = text.splitlines()
    if line_1 < 1 or line_1 > len(lines):
        return ""
    line = lines[line_1 - 1]
    idx = max(0, min(len(line), col_1 - 1))
    left = idx
    while left > 0 and (line[left - 1].isalnum() or line[left - 1] == "_"):
        left -= 1
    right = idx
    while right < len(line) and (line[right].isalnum() or line[right] == "_"):
        right += 1
    return line[left:right]


def _iter_workspace_code_files(root: Path, *, max_files: int = 250) -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in _PROTECTED_DIRS and not d.startswith("."))
        for fname in sorted(filenames):
            p = Path(dirpath) / fname
            if p.suffix.lower() in _EXT_TO_LANGUAGE:
                found.append(p)
                if len(found) >= max_files:
                    return found
    return found


def _fallback_symbols(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in (".py", ".pyi"):
        try:
            tree = ast.parse(text, filename=str(path))
        except SyntaxError:
            return []
        symbols: list[dict[str, Any]] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                symbols.append({"name": node.name, "kind": "class", "line": node.lineno})
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                symbols.append({"name": node.name, "kind": "function", "line": node.lineno})
        symbols.sort(key=lambda s: int(s["line"]))
        return symbols[:120]
    pat = re.compile(
        r"^\s*(?:export\s+)?(?:async\s+)?(?:class|function|def|func|struct|interface|type)\s+([A-Za-z_][A-Za-z0-9_]*)",
        re.MULTILINE,
    )
    out: list[dict[str, Any]] = []
    for m in pat.finditer(text):
        line_no = text.count("\n", 0, m.start()) + 1
        out.append({"name": m.group(1), "kind": "symbol", "line": line_no})
    return out[:120]


def _fallback_definition(root: Path, symbol: str) -> list[dict[str, Any]]:
    if not symbol:
        return []
    def_re = re.compile(
        rf"^\s*(?:export\s+)?(?:async\s+)?(?:def|class|function|func|struct|interface|type|const|let|var)\s+{re.escape(symbol)}\b",
        re.MULTILINE,
    )
    hits: list[dict[str, Any]] = []
    for p in _iter_workspace_code_files(root):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in def_re.finditer(text):
            line_no = text.count("\n", 0, m.start()) + 1
            rel = p.resolve().relative_to(root.resolve()).as_posix()
            snippet = text.splitlines()[line_no - 1].strip()[:140]
            hits.append({"file": rel, "line": line_no, "character": 1, "preview": snippet})
            if len(hits) >= 25:
                return hits
    return hits


def _fallback_references(root: Path, symbol: str) -> list[dict[str, Any]]:
    if not symbol:
        return []
    word_re = re.compile(rf"\b{re.escape(symbol)}\b")
    hits: list[dict[str, Any]] = []
    for p in _iter_workspace_code_files(root):
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        rel = p.resolve().relative_to(root.resolve()).as_posix()
        for idx, line in enumerate(lines, start=1):
            m = word_re.search(line)
            if m:
                hits.append(
                    {
                        "file": rel,
                        "line": idx,
                        "character": m.start() + 1,
                        "preview": line.strip()[:140],
                    }
                )
                if len(hits) >= 50:
                    return hits
    return hits


class LSPManager:
    """Manages per-language :class:`LSPClient` processes with AST/regex fallback."""

    def __init__(
        self,
        workspace_root: Path,
        *,
        server_commands: dict[str, list[str]] | None = None,
        allow_spawn: bool = True,
        timeout: float = 8.0,
    ) -> None:
        self.workspace_root = workspace_root.resolve()
        self._custom_commands = {
            k.lower(): list(v) for k, v in (server_commands or {}).items() if v
        }
        self._allow_spawn = allow_spawn
        self._timeout = timeout
        self._clients: dict[str, LSPClient] = {}
        self._lock = threading.Lock()

    def _resolve_server_command(self, language: str) -> list[str] | None:
        if language in self._custom_commands:
            return self._custom_commands[language]
        for candidate in _LANGUAGE_SERVERS.get(language, []):
            if shutil.which(candidate[0]):
                return candidate
        return None

    def status(self) -> dict[str, Any]:
        available: dict[str, list[str]] = {}
        for lang in ("python", "typescript", "javascript", "go", "rust"):
            cmd = self._resolve_server_command(lang)
            if cmd:
                available[lang] = cmd
        with self._lock:
            active = sorted(self._clients.keys())
        return {
            "workspace": str(self.workspace_root),
            "allowSpawn": self._allow_spawn,
            "availableServers": available,
            "activeServers": active,
            "fallbackMode": "ast_regex",
        }

    def _get_client(self, language: str) -> LSPClient | None:
        if not self._allow_spawn:
            return None
        cmd = self._resolve_server_command(language)
        if cmd is None:
            return None
        with self._lock:
            existing = self._clients.get(language)
            if existing is not None:
                return existing
            client = LSPClient(cmd, self.workspace_root, timeout=self._timeout)
            try:
                client.start()
            except Exception:  # noqa: BLE001 - fall back cleanly
                client.close()
                return None
            self._clients[language] = client
            return client

    def _format_locations(self, raw: Any) -> list[dict[str, Any]]:
        if not raw:
            return []
        items = raw if isinstance(raw, list) else [raw]
        out: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            uri = str(item.get("uri") or item.get("targetUri") or "")
            rng = item.get("range") or item.get("targetSelectionRange") or {}
            start = rng.get("start") if isinstance(rng, dict) else {}
            if not uri:
                continue
            out.append(
                {
                    "file": _uri_to_relpath(uri, self.workspace_root),
                    "line": int((start or {}).get("line", 0)) + 1,
                    "character": int((start or {}).get("character", 0)) + 1,
                }
            )
        return out

    def query(
        self,
        action: str,
        path: str = "",
        *,
        line: int | None = None,
        character: int | None = None,
        symbol: str = "",
    ) -> dict[str, Any]:
        act = (action or "").strip().lower()
        if act == "status":
            return {"ok": True, "engine": "lsp_manager", **self.status()}

        target = _resolve_workspace_path(self.workspace_root, path)
        if not target.is_file():
            raise FileNotFoundError(f"File not found: {path}")
        lang = _detect_language(target)
        client = self._get_client(lang)

        if client is not None:
            try:
                uri = client.sync_document(target)
                pos = {
                    "line": max(0, (line or 1) - 1),
                    "character": max(0, (character or 1) - 1),
                }
                if act == "definition":
                    res = client.request(
                        "textDocument/definition",
                        {"textDocument": {"uri": uri}, "position": pos},
                    )
                    return {
                        "ok": True,
                        "engine": "lsp",
                        "language": lang,
                        "locations": self._format_locations(res),
                    }
                if act == "references":
                    res = client.request(
                        "textDocument/references",
                        {
                            "textDocument": {"uri": uri},
                            "position": pos,
                            "context": {"includeDeclaration": True},
                        },
                    )
                    return {
                        "ok": True,
                        "engine": "lsp",
                        "language": lang,
                        "locations": self._format_locations(res),
                    }
                if act == "hover":
                    res = client.request(
                        "textDocument/hover",
                        {"textDocument": {"uri": uri}, "position": pos},
                    )
                    contents = res.get("contents") if isinstance(res, dict) else res
                    if isinstance(contents, dict):
                        text = str(contents.get("value") or "")
                    elif isinstance(contents, list):
                        text = "\n".join(
                            str(c.get("value") if isinstance(c, dict) else c) for c in contents
                        )
                    else:
                        text = str(contents or "")
                    return {"ok": True, "engine": "lsp", "language": lang, "hover": text}
                if act == "symbols":
                    res = client.request(
                        "textDocument/documentSymbol",
                        {"textDocument": {"uri": uri}},
                    )
                    syms: list[dict[str, Any]] = []
                    for s in res or []:
                        if isinstance(s, dict):
                            rng = s.get("selectionRange") or s.get("range") or {}
                            st = rng.get("start") if isinstance(rng, dict) else {}
                            syms.append(
                                {
                                    "name": str(s.get("name") or ""),
                                    "kind": s.get("kind"),
                                    "line": int((st or {}).get("line", 0)) + 1,
                                }
                            )
                    return {"ok": True, "engine": "lsp", "language": lang, "symbols": syms}
                if act == "diagnostics":
                    # Give server a brief moment to publish diagnostics
                    time.sleep(0.15)
                    diags = client.get_diagnostics(uri)
                    if diags:
                        return {
                            "ok": True,
                            "engine": "lsp",
                            "language": lang,
                            "diagnostics": diags,
                        }
            except LSPClientError:
                pass

        # Fallback: AST + regex workspace symbol & reference lookup + file diagnostics
        text = target.read_text(encoding="utf-8", errors="replace")
        sym_name = (symbol or "").strip() or (
            _extract_word_at(text, line or 1, character or 1) if line else ""
        )
        if act == "symbols":
            return {
                "ok": True,
                "engine": "fallback_ast",
                "language": lang,
                "symbols": _fallback_symbols(target),
            }
        if act == "definition":
            return {
                "ok": True,
                "engine": "fallback_ast",
                "language": lang,
                "symbol": sym_name,
                "locations": _fallback_definition(self.workspace_root, sym_name),
            }
        if act == "references":
            return {
                "ok": True,
                "engine": "fallback_ast",
                "language": lang,
                "symbol": sym_name,
                "locations": _fallback_references(self.workspace_root, sym_name),
            }
        if act == "hover":
            defs = _fallback_definition(self.workspace_root, sym_name)
            hover_txt = defs[0]["preview"] if defs else f"Symbol: {sym_name or '(none)'}"
            return {
                "ok": True,
                "engine": "fallback_ast",
                "language": lang,
                "symbol": sym_name,
                "hover": hover_txt,
            }
        if act == "diagnostics":
            rel = target.resolve().relative_to(self.workspace_root).as_posix()
            return {
                "ok": True,
                "engine": "fallback_diagnostics",
                "language": lang,
                "diagnostics": run_file_diagnostics(self.workspace_root, rel),
            }
        raise ValueError(
            f"Unsupported LSP action {action!r}; expected definition|references|hover|symbols|diagnostics|status"
        )

    def close_all(self) -> None:
        with self._lock:
            clients = list(self._clients.values())
            self._clients.clear()
        for client in clients:
            try:
                client.close()
            except Exception:  # noqa: BLE001
                pass


class LSPTool(Tool):
    """Read-only LSP code intelligence tool (definition, references, hover, symbols, diagnostics)."""

    name = "lsp"
    description = (
        "Query Language Server Protocol code intelligence (go-to-definition, find references, "
        "hover signature, document symbols, diagnostics) with automatic AST fallback."
    )
    idempotent = True
    thread_safe = True
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["definition", "references", "hover", "symbols", "diagnostics", "status"],
            },
            "path": {"type": "string", "description": "Workspace-relative file path."},
            "line": {"type": "integer", "description": "1-based line number."},
            "character": {"type": "integer", "description": "1-based column number."},
            "symbol": {
                "type": "string",
                "description": "Optional symbol name hint for fallback lookup.",
            },
        },
        "required": ["action"],
    }

    def __init__(self, manager: LSPManager) -> None:
        self._manager = manager

    def execute(self, **kwargs: Any) -> ToolResult:
        action = str(kwargs.get("action") or "").strip()
        path = str(kwargs.get("path") or "").strip()
        line = kwargs.get("line")
        character = kwargs.get("character")
        symbol = str(kwargs.get("symbol") or "").strip()
        try:
            res = self._manager.query(
                action,
                path,
                line=int(line) if line is not None else None,
                character=int(character) if character is not None else None,
                symbol=symbol,
            )
            return ToolResult(output=json.dumps(res, ensure_ascii=False, indent=2), metadata=res)
        except Exception as exc:  # noqa: BLE001
            return ToolResult(error=f"LSP query failed: {exc}")
