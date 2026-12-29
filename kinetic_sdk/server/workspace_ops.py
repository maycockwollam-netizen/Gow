"""Workspace inspection and confined execution helpers for the Gow web server.

All filesystem and command operations go through :class:`LocalWorkspace` and
:class:`TerminalTool` so path traversal and runaway processes are blocked by the
same primitives the agent loop relies on.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

from kinetic_sdk.terminal import TerminalTool
from kinetic_sdk.workspace import LocalWorkspace, PathTraversalError

IGNORED_DIRS = frozenset(
    {
        ".git",
        ".gow",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".venv",
        "venv",
        "__pycache__",
        "node_modules",
        "dist",
        "build",
        ".eggs",
    }
)

MAX_PREVIEW_BYTES = 256 * 1024


def _run_git(
    root: Path,
    args: list[str],
    timeout: float = 10.0,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    merged_env = {**os.environ, **env} if env else None
    return subprocess.run(
        ["git", *args],
        cwd=str(root),
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
        env=merged_env,
        check=False,
    )


def get_git_branch(root: Path) -> str:
    """Return current git branch name, or ``detached`` / ``local`` if unavailable."""
    try:
        proc = _run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"])
        if proc.returncode == 0:
            branch = proc.stdout.strip()
            return branch or "main"
    except (OSError, subprocess.SubprocessError):
        pass
    return "local"


def parse_unified_diff(diff_text: str) -> list[dict[str, Any]]:
    """Parse ``git diff`` output into per-file diff objects for the Diff tab."""
    files: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for raw_line in diff_text.splitlines():
        if raw_line.startswith("diff --git "):
            if current is not None:
                files.append(current)
            parts = raw_line.split(" ")
            path = parts[-1][2:] if len(parts) >= 4 and parts[-1].startswith("b/") else parts[-1]
            current = {"file": path, "add": 0, "del": 0, "lines": []}
            continue
        if current is None:
            continue
        if raw_line.startswith("+++ b/"):
            current["file"] = raw_line[6:]
            continue
        if raw_line.startswith(("--- ", "index ", "new file", "deleted file", "old mode", "new mode")):
            continue
        if raw_line.startswith("@@"):
            current["lines"].append(raw_line)
        elif raw_line.startswith("+"):
            current["add"] += 1
            current["lines"].append(raw_line)
        elif raw_line.startswith("-"):
            current["del"] += 1
            current["lines"].append(raw_line)
        elif raw_line.startswith(" "):
            current["lines"].append(raw_line)

    if current is not None:
        files.append(current)
    return files


def get_git_diffs(root: Path) -> list[dict[str, Any]]:
    """Return working-tree diffs (staged + unstaged) plus untracked files."""
    diffs: list[dict[str, Any]] = []
    try:
        head_check = _run_git(root, ["rev-parse", "--verify", "HEAD"])
        if head_check.returncode == 0:
            proc = _run_git(root, ["diff", "HEAD"])
        else:
            proc = _run_git(root, ["diff"])
        if proc.returncode == 0 and proc.stdout.strip():
            diffs.extend(parse_unified_diff(proc.stdout))

        status = _run_git(root, ["status", "--porcelain"])
        seen = {d["file"] for d in diffs}
        if status.returncode == 0:
            for line in status.stdout.splitlines():
                if not line.startswith("?? "):
                    continue
                rel = line[3:].strip().strip('"')
                if not rel or rel in seen:
                    continue
                full = root / rel
                if not full.is_file():
                    continue
                try:
                    raw = full.read_bytes()
                    if b"\x00" in raw[:1024]:
                        continue
                    text_lines = raw[:32_768].decode("utf-8", errors="replace").splitlines()
                except OSError:
                    continue
                diff_lines = [f"@@ -0,0 +1,{len(text_lines)} @@ (untracked)"] + [
                    f"+{ln}" for ln in text_lines[:120]
                ]
                diffs.append(
                    {
                        "file": rel,
                        "add": len(text_lines),
                        "del": 0,
                        "lines": diff_lines,
                    }
                )
    except (OSError, subprocess.SubprocessError):
        return []
    return diffs


def get_workspace_info(root: Path) -> dict[str, Any]:
    """Return workspace summary for the left rail header."""
    diffs = get_git_diffs(root)
    return {
        "project": root.name,
        "root": str(root),
        "branch": get_git_branch(root),
        "diffFiles": len(diffs),
        "add": sum(int(d.get("add", 0)) for d in diffs),
        "del": sum(int(d.get("del", 0)) for d in diffs),
    }


def list_workspace_files(
    root: Path, *, query: str = "", limit: int = 300
) -> list[dict[str, Any]]:
    """List text/source files inside *root*, excluding ignored directories."""
    q = query.strip().lower()
    results: list[dict[str, Any]] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(
            d for d in dirnames if d not in IGNORED_DIRS and not d.endswith(".egg-info")
        )
        for fname in sorted(filenames):
            if fname.startswith(".coverage"):
                continue
            full = Path(dirpath) / fname
            try:
                rel = full.relative_to(root).as_posix()
                size = full.stat().st_size
            except OSError:
                continue
            if q and q not in rel.lower():
                continue
            results.append({"path": rel, "size": size})
            if len(results) >= limit:
                return results
    return results


def read_workspace_file(root: Path, rel_path: str) -> dict[str, Any]:
    """Safely read a workspace-relative file via :class:`LocalWorkspace`."""
    workspace = LocalWorkspace(root)
    resolved = Path(workspace.resolve(rel_path))
    if not resolved.exists():
        raise FileNotFoundError(f"File not found: {rel_path}")
    if not resolved.is_file():
        raise IsADirectoryError(f"Path is a directory: {rel_path}")
    raw = resolved.read_bytes()
    size = len(raw)
    if b"\x00" in raw[:1024]:
        return {
            "path": rel_path,
            "size": size,
            "binary": True,
            "truncated": False,
            "content": f"[Binary file: {size} bytes]",
        }
    truncated = size > MAX_PREVIEW_BYTES
    content = raw[:MAX_PREVIEW_BYTES].decode("utf-8", errors="replace")
    if truncated:
        content += f"\n\n... [truncated at {MAX_PREVIEW_BYTES} bytes of {size}] ..."
    return {
        "path": rel_path,
        "size": size,
        "binary": False,
        "truncated": truncated,
        "content": content,
    }


def run_terminal_command(
    root: Path,
    command: str,
    *,
    cwd: str | None = None,
    timeout_seconds: float = 120.0,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Execute one shell command inside *root* using :class:`TerminalTool`."""
    tool = TerminalTool(root, timeout_seconds=timeout_seconds, env=env)
    result = tool.execute(command=command, cwd=cwd)
    metadata = result.metadata or {}
    output = result.output if isinstance(result.output, str) else str(result.output or "")
    if result.error and result.error not in output:
        output = f"{output}\n{result.error}".strip()
    return {
        "command": command,
        "output": output,
        "exitCode": int(metadata.get("exit_code", 1 if result.is_error else 0)),
        "timedOut": bool(metadata.get("timed_out", False)),
        "durationSeconds": round(float(metadata.get("duration_seconds", 0.0)), 3),
        "isError": result.is_error,
    }


def _ensure_not_protected(root: Path, resolved: Path) -> None:
    rel_parts = resolved.relative_to(root.resolve()).parts
    if rel_parts and rel_parts[0] in (".git", ".gow"):
        raise PathTraversalError(f"Cannot modify protected directory: {rel_parts[0]}")


def write_workspace_file(
    root: Path,
    rel_path: str,
    content: str,
    *,
    max_bytes: int = 2 * 1024 * 1024,
) -> dict[str, Any]:
    """Safely write UTF-8 text to a workspace-relative path."""
    workspace = LocalWorkspace(root)
    resolved = Path(workspace.resolve(rel_path))
    _ensure_not_protected(root, resolved)
    raw = content.encode("utf-8")
    if len(raw) > max_bytes:
        raise ValueError(f"File exceeds write limit ({len(raw)} > {max_bytes} bytes)")
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_bytes(raw)
    return {"path": rel_path, "size": len(raw), "saved": True}


def revert_workspace_file(root: Path, rel_path: str) -> dict[str, Any]:
    """Restore a tracked modified file or delete an untracked file."""
    workspace = LocalWorkspace(root)
    resolved = Path(workspace.resolve(rel_path))
    _ensure_not_protected(root, resolved)
    tracked = _run_git(root, ["ls-files", "--error-unmatch", "--", rel_path])
    if tracked.returncode == 0:
        head_check = _run_git(root, ["rev-parse", "--verify", "HEAD"])
        args = (
            ["checkout", "HEAD", "--", rel_path]
            if head_check.returncode == 0
            else ["checkout", "--", rel_path]
        )
        proc = _run_git(root, args)
        if proc.returncode != 0:
            raise ValueError((proc.stderr or proc.stdout or "git checkout failed").strip())
        return {"reverted": True, "path": rel_path, "action": "checkout"}
    if resolved.exists() and resolved.is_file():
        resolved.unlink()
        return {"reverted": True, "path": rel_path, "action": "deleted"}
    raise FileNotFoundError(f"File not found: {rel_path}")


def commit_workspace_changes(
    root: Path,
    message: str,
    *,
    files: list[str] | None = None,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Stage and commit workspace changes using optional Git author env vars."""
    clean_msg = (message or "").strip()
    if not clean_msg:
        raise ValueError("Commit message is required")
    if files:
        workspace = LocalWorkspace(root)
        for rel in files:
            resolved = Path(workspace.resolve(rel))
            _ensure_not_protected(root, resolved)
        add_proc = _run_git(root, ["add", "--", *files], env=env)
    else:
        add_proc = _run_git(root, ["add", "-A"], env=env)
    if add_proc.returncode != 0:
        raise ValueError((add_proc.stderr or add_proc.stdout or "git add failed").strip())
    commit_proc = _run_git(root, ["commit", "-m", clean_msg], env=env)
    if commit_proc.returncode != 0:
        raise ValueError((commit_proc.stderr or commit_proc.stdout or "git commit failed").strip())
    return {
        "committed": True,
        "message": clean_msg,
        "output": (commit_proc.stdout or commit_proc.stderr).strip(),
        "branch": get_git_branch(root),
    }


__all__ = [
    "PathTraversalError",
    "commit_workspace_changes",
    "get_git_branch",
    "get_git_diffs",
    "get_workspace_info",
    "list_workspace_files",
    "parse_unified_diff",
    "read_workspace_file",
    "revert_workspace_file",
    "run_terminal_command",
    "write_workspace_file",
]
