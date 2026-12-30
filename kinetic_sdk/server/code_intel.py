"""AST-based repository skeleton map and post-edit auto-diagnostics for Gow.

Zero external dependencies: uses stdlib ``ast`` for Python symbol extraction
and syntax checks, regex outlines for JS/TS/Go/Rust, and optional local CLI
linters/type-checkers (``ruff``, ``pyright``, ``node``) when present on ``PATH``.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from kinetic_sdk.server.workspace_ops import IGNORED_DIRS
from kinetic_sdk.workspace import LocalWorkspace, PathTraversalError

_MAX_INDEX_FILE_BYTES = 256 * 1024
_SUPPORTED_EXTS = frozenset({".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".go", ".rs"})

_JS_SYMBOL_RE = re.compile(
    r"^\s*(?:export\s+(?:default\s+)?)?"
    r"(?:(async\s+function|function|class)\s+([A-Za-z_$][A-Za-z0-9_$]*)|"
    r"const\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s*)?\()",
    re.MULTILINE,
)
_GO_SYMBOL_RE = re.compile(
    r"^\s*(?:func\s+(?:\([^)]*\)\s*)?([A-Za-z_][A-Za-z0-9_]*)|"
    r"type\s+([A-Za-z_][A-Za-z0-9_]*)\s+(?:struct|interface))",
    re.MULTILINE,
)
_RS_SYMBOL_RE = re.compile(
    r"^\s*(?:pub(?:\([^)]*\))?\s+)?"
    r"(?:(?:async\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)|"
    r"(?:struct|enum|trait)\s+([A-Za-z_][A-Za-z0-9_]*))",
    re.MULTILINE,
)


def _format_py_args(args: ast.arguments) -> str:
    names = [a.arg for a in args.posonlyargs + args.args if a.arg not in ("self", "cls")]
    if args.vararg:
        names.append(f"*{args.vararg.arg}")
    if args.kwonlyargs:
        names.extend(a.arg for a in args.kwonlyargs)
    if args.kwarg:
        names.append(f"**{args.kwarg.arg}")
    if len(names) > 5:
        return ", ".join(names[:5]) + ", ..."
    return ", ".join(names)


def _extract_python_file(path: Path) -> tuple[list[str], set[str]]:
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src, filename=str(path))
    except (OSError, SyntaxError, ValueError):
        return [], set()

    symbols: list[str] = []
    imported_stems: set[str] = set()

    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_stems.add(alias.name.split(".")[-1])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imported_stems.add(node.module.split(".")[-1])
            for alias in node.names:
                if alias.name != "*":
                    imported_stems.add(alias.name)
        elif isinstance(node, ast.ClassDef):
            methods = [
                n.name
                for n in node.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                and not n.name.startswith("__")
            ][:8]
            m_str = f" [{', '.join(methods)}]" if methods else ""
            symbols.append(f"class {node.name} (L{node.lineno}){m_str}")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
            sig = _format_py_args(node.args)
            symbols.append(f"{prefix} {node.name}({sig}) (L{node.lineno})")

    return symbols[:24], imported_stems


def _extract_regex_file(path: Path) -> list[str]:
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    ext = path.suffix.lower()
    symbols: list[str] = []
    seen: set[str] = set()
    if ext in (".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx"):
        for m in _JS_SYMBOL_RE.finditer(src):
            kind = (m.group(1) or "const").strip()
            name = m.group(2) or m.group(3)
            if name and name not in seen:
                seen.add(name)
                line = src.count("\n", 0, m.start()) + 1
                symbols.append(f"{kind} {name} (L{line})")
    elif ext == ".go":
        for m in _GO_SYMBOL_RE.finditer(src):
            name = m.group(1) or m.group(2)
            if name and name not in seen:
                seen.add(name)
                line = src.count("\n", 0, m.start()) + 1
                symbols.append(f"{name} (L{line})")
    elif ext == ".rs":
        for m in _RS_SYMBOL_RE.finditer(src):
            name = m.group(1) or m.group(2)
            if name and name not in seen:
                seen.add(name)
                line = src.count("\n", 0, m.start()) + 1
                symbols.append(f"{name} (L{line})")
    return symbols[:20]


def build_repo_map(
    root: Path,
    *,
    max_chars: int = 3500,
    max_files: int = 80,
) -> dict[str, Any]:
    """Build a ranked AST/outline repository map within a character budget."""
    ws_root = Path(root).expanduser().resolve()
    candidates: list[tuple[str, Path]] = []

    def _walk(directory: Path) -> None:
        if len(candidates) >= max_files * 4:
            return
        try:
            entries = sorted(directory.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError:
            return
        for entry in entries:
            if entry.is_dir():
                if entry.name in IGNORED_DIRS or entry.name.startswith("."):
                    continue
                _walk(entry)
            elif entry.is_file():
                if entry.suffix.lower() not in _SUPPORTED_EXTS:
                    continue
                try:
                    if entry.stat().st_size > _MAX_INDEX_FILE_BYTES:
                        continue
                except OSError:
                    continue
                rel = entry.relative_to(ws_root).as_posix()
                candidates.append((rel, entry))

    _walk(ws_root)

    raw_entries: list[dict[str, Any]] = []
    import_counts: dict[str, int] = {}

    for rel, path in candidates:
        if path.suffix.lower() == ".py":
            symbols, imports = _extract_python_file(path)
            for stem in imports:
                import_counts[stem] = import_counts.get(stem, 0) + 1
        else:
            symbols = _extract_regex_file(path)
        if not symbols:
            continue
        raw_entries.append(
            {
                "path": rel,
                "stem": path.stem,
                "symbols": symbols,
            }
        )

    for item in raw_entries:
        # Rank by import centrality, slightly favoring non-test source files
        score = import_counts.get(item["stem"], 0)
        if item["path"].startswith("tests/"):
            score -= 10
        item["rank"] = score

    raw_entries.sort(key=lambda e: (-int(e["rank"]), str(e["path"])))
    selected = raw_entries[:max_files]

    lines: list[str] = []
    used = 0
    truncated = len(raw_entries) > len(selected)
    total_symbols = 0
    included_entries: list[dict[str, Any]] = []

    for item in selected:
        block_lines = [f"{item['path']}:"] + [f"  - {sym}" for sym in item["symbols"]]
        block = "\n".join(block_lines) + "\n"
        if used + len(block) > max_chars and lines:
            truncated = True
            break
        lines.append(block.rstrip("\n"))
        used += len(block)
        total_symbols += len(item["symbols"])
        included_entries.append(
            {"path": item["path"], "rank": item["rank"], "symbols": item["symbols"]}
        )

    text = "\n".join(lines)
    if truncated and text:
        text += "\n... [repo map truncated to budget]"

    return {
        "root": str(ws_root),
        "filesIndexed": len(included_entries),
        "symbols": total_symbols,
        "truncated": truncated,
        "text": text,
        "entries": included_entries,
    }


def _ruff_diagnostics(path: Path, timeout: float) -> list[dict[str, Any]]:
    ruff_bin = shutil.which("ruff")
    if not ruff_bin:
        return []
    try:
        proc = subprocess.run(
            [ruff_bin, "check", "--output-format=json", "--no-fix", str(path)],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if not proc.stdout.strip():
        return []
    try:
        items = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return []
    if not isinstance(items, list):
        return []
    out: list[dict[str, Any]] = []
    for entry in items[:20]:
        if not isinstance(entry, dict):
            continue
        code = str(entry.get("code") or "ruff")
        loc = entry.get("location") or {}
        severity = (
            "error"
            if code.startswith(("E9", "F821", "F822", "F823", "invalid-syntax"))
            else "warning"
        )
        out.append(
            {
                "line": int(loc.get("row") or 1),
                "col": int(loc.get("column") or 1),
                "severity": severity,
                "code": code,
                "message": str(entry.get("message") or "").strip(),
                "source": "ruff",
            }
        )
    return out


def _pyright_diagnostics(path: Path, timeout: float) -> list[dict[str, Any]]:
    pyright_bin = shutil.which("pyright")
    if not pyright_bin:
        return []
    try:
        proc = subprocess.run(
            [pyright_bin, "--outputjson", str(path)],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if not proc.stdout.strip():
        return []
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return []
    diags = data.get("generalDiagnostics") if isinstance(data, dict) else None
    if not isinstance(diags, list):
        return []
    out: list[dict[str, Any]] = []
    for entry in diags[:15]:
        if not isinstance(entry, dict):
            continue
        rng = (entry.get("range") or {}).get("start") or {}
        sev = str(entry.get("severity") or "warning").lower()
        out.append(
            {
                "line": int(rng.get("line") or 0) + 1,
                "col": int(rng.get("character") or 0) + 1,
                "severity": "error" if sev == "error" else "warning",
                "code": str(entry.get("rule") or "pyright"),
                "message": str(entry.get("message") or "").strip(),
                "source": "pyright",
            }
        )
    return out


def run_file_diagnostics(
    root: Path,
    rel_path: str,
    *,
    timeout: float = 5.0,
) -> list[dict[str, Any]]:
    """Run fast syntax/lint/type diagnostics on a single workspace-relative file."""
    try:
        workspace = LocalWorkspace(root)
        resolved = Path(workspace.resolve(rel_path))
    except (PathTraversalError, ValueError):
        return []
    if not resolved.is_file():
        return []

    ext = resolved.suffix.lower()
    diagnostics: list[dict[str, Any]] = []

    if ext == ".py":
        try:
            src = resolved.read_text(encoding="utf-8", errors="replace")
            ast.parse(src, filename=str(resolved))
        except SyntaxError as exc:
            diagnostics.append(
                {
                    "line": int(exc.lineno or 1),
                    "col": int(exc.offset or 1),
                    "severity": "error",
                    "code": "SyntaxError",
                    "message": str(exc.msg or "invalid syntax"),
                    "source": "python-ast",
                }
            )
            return diagnostics
        except OSError:
            return []
        diagnostics.extend(_ruff_diagnostics(resolved, timeout=timeout))
        diagnostics.extend(_pyright_diagnostics(resolved, timeout=timeout))
        return diagnostics[:25]

    if ext in (".js", ".mjs", ".cjs"):
        node_bin = shutil.which("node")
        if node_bin:
            try:
                proc = subprocess.run(
                    [node_bin, "--check", str(resolved)],
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    check=False,
                )
                if proc.returncode != 0:
                    err_lines = [ln.strip() for ln in proc.stderr.splitlines() if ln.strip()]
                    line_num = 1
                    m_line = re.search(r":(\d+)\b", proc.stderr)
                    if m_line:
                        line_num = int(m_line.group(1))
                    msg = err_lines[-1] if err_lines else "JavaScript syntax error"
                    diagnostics.append(
                        {
                            "line": line_num,
                            "col": 1,
                            "severity": "error",
                            "code": "SyntaxError",
                            "message": msg[:300],
                            "source": "node",
                        }
                    )
            except (OSError, subprocess.SubprocessError):
                pass
        return diagnostics[:25]

    if ext == ".json":
        try:
            json.loads(resolved.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError as exc:
            diagnostics.append(
                {
                    "line": int(exc.lineno or 1),
                    "col": int(exc.colno or 1),
                    "severity": "error",
                    "code": "JSONDecodeError",
                    "message": str(exc.msg),
                    "source": "json",
                }
            )
        except OSError:
            pass
        return diagnostics[:25]

    return diagnostics


def format_diagnostics_for_agent(
    rel_path: str, diagnostics: list[dict[str, Any]]
) -> str:
    """Format diagnostics into a concise feedback block appended to a ToolResult."""
    if not diagnostics:
        return ""
    lines = [f"[Auto-Diagnostics for {rel_path}]"]
    for d in diagnostics[:15]:
        sev = str(d.get("severity") or "warning")
        line = int(d.get("line") or 1)
        col = int(d.get("col") or 1)
        code = str(d.get("code") or "")
        msg = str(d.get("message") or "")
        src = str(d.get("source") or "")
        tag = f"{code}/{src}" if src and src != code else (code or src)
        lines.append(f"- [{sev}] L{line}:{col} ({tag}): {msg}")
    return "\n".join(lines)


__all__ = [
    "build_repo_map",
    "format_diagnostics_for_agent",
    "run_file_diagnostics",
]
