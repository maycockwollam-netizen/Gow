"""Workspace inspection and confined execution helpers for the Gow web server.

All filesystem and command operations go through :class:`LocalWorkspace` and
:class:`TerminalTool` so path traversal and runaway processes are blocked by the
same primitives the agent loop relies on.
"""

from __future__ import annotations

import os
import re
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


def get_git_status_map(root: Path) -> dict[str, dict[str, bool]]:
    """Parse ``git status --porcelain`` into ``{rel_path: {staged, unstaged, untracked}}``."""
    out: dict[str, dict[str, bool]] = {}
    try:
        proc = _run_git(root, ["status", "--porcelain"])
        if proc.returncode != 0:
            return out
        for line in proc.stdout.splitlines():
            if len(line) < 4:
                continue
            x, y = line[0], line[1]
            rel = line[3:].strip()
            if " -> " in rel:
                rel = rel.split(" -> ", 1)[1].strip()
            rel = rel.strip('"')
            if not rel:
                continue
            out[rel] = {
                "staged": x not in (" ", "?"),
                "unstaged": y not in (" ",),
                "untracked": x == "?" and y == "?",
            }
    except (OSError, subprocess.SubprocessError):
        return out
    return out


def get_git_diffs(root: Path) -> list[dict[str, Any]]:
    """Return working-tree diffs (staged + unstaged) plus untracked files."""
    diffs: list[dict[str, Any]] = []
    try:
        status_map = get_git_status_map(root)
        head_check = _run_git(root, ["rev-parse", "--verify", "HEAD"])
        if head_check.returncode == 0:
            proc = _run_git(root, ["diff", "HEAD"])
        else:
            proc = _run_git(root, ["diff"])
        if proc.returncode == 0 and proc.stdout.strip():
            for entry in parse_unified_diff(proc.stdout):
                top = Path(entry["file"]).parts[0] if Path(entry["file"]).parts else ""
                if top in (".git", ".gow", ".kinetic"):
                    continue
                st = status_map.get(entry["file"]) or {}
                entry["staged"] = bool(st.get("staged", False))
                diffs.append(entry)

        seen = {d["file"] for d in diffs}
        for rel, st in status_map.items():
            top = Path(rel).parts[0] if Path(rel).parts else ""
            if top in (".git", ".gow", ".kinetic"):
                continue
            if not st.get("untracked") or rel in seen:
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
                    "staged": False,
                    "lines": diff_lines,
                }
            )
    except (OSError, subprocess.SubprocessError):
        return []
    return diffs


def get_file_diff(
    root: Path, rel_path: str, *, max_lines: int = 80
) -> dict[str, Any] | None:
    """Return a single-file unified diff for inline tool cards, or ``None``."""
    try:
        workspace = LocalWorkspace(root)
        resolved = Path(workspace.resolve(rel_path))
        _ensure_not_protected(root, resolved)
        norm_rel = resolved.relative_to(root.resolve()).as_posix()
    except (PathTraversalError, ValueError):
        return None
    try:
        head_check = _run_git(root, ["rev-parse", "--verify", "HEAD"])
        args = (
            ["diff", "HEAD", "--", norm_rel]
            if head_check.returncode == 0
            else ["diff", "--", norm_rel]
        )
        proc = _run_git(root, args)
        if proc.returncode == 0 and proc.stdout.strip():
            parsed = parse_unified_diff(proc.stdout)
            if parsed:
                entry = parsed[0]
                return {
                    "file": entry["file"],
                    "add": int(entry["add"]),
                    "del": int(entry["del"]),
                    "lines": list(entry["lines"])[:max_lines],
                }
        # Untracked file fallback
        tracked = _run_git(root, ["ls-files", "--error-unmatch", "--", norm_rel])
        if tracked.returncode != 0 and resolved.is_file():
            raw = resolved.read_bytes()
            if b"\x00" in raw[:1024]:
                return None
            text_lines = raw[:32_768].decode("utf-8", errors="replace").splitlines()
            lines = [f"@@ -0,0 +1,{len(text_lines)} @@ (new file)"] + [
                f"+{ln}" for ln in text_lines[: max(1, max_lines - 1)]
            ]
            return {
                "file": norm_rel,
                "add": len(text_lines),
                "del": 0,
                "lines": lines,
            }
    except (OSError, subprocess.SubprocessError):
        return None
    return None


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
    _ensure_not_protected(root, resolved)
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
    if rel_parts and rel_parts[0] in (".git", ".gow", ".kinetic"):
        raise PathTraversalError(f"Access to protected directory is denied: {rel_parts[0]}")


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


_SAFE_GIT_REF_RE = re.compile(r"^[A-Za-z0-9._/-]{1,120}$")


def _validate_git_ref(name: str, *, label: str = "branch") -> str:
    clean = (name or "").strip()
    if (
        not clean
        or clean.startswith("-")
        or clean.startswith("/")
        or clean.endswith("/")
        or ".." in clean
        or "@{" in clean
        or "//" in clean
        or not _SAFE_GIT_REF_RE.match(clean)
    ):
        raise ValueError(f"Invalid {label} name: {name!r}")
    return clean


def stage_workspace_files(
    root: Path, paths: list[str], *, unstage: bool = False
) -> dict[str, Any]:
    """Stage or unstage validated workspace-relative file paths."""
    if not paths:
        raise ValueError("At least one path is required")
    workspace = LocalWorkspace(root)
    clean_paths: list[str] = []
    for rel in paths:
        resolved = Path(workspace.resolve(rel))
        _ensure_not_protected(root, resolved)
        clean_paths.append(resolved.relative_to(root.resolve()).as_posix())
    if unstage:
        head_check = _run_git(root, ["rev-parse", "--verify", "HEAD"])
        args = (
            ["reset", "HEAD", "--", *clean_paths]
            if head_check.returncode == 0
            else ["rm", "--cached", "--", *clean_paths]
        )
        proc = _run_git(root, args)
        if proc.returncode != 0:
            raise ValueError((proc.stderr or proc.stdout or "git unstage failed").strip())
    else:
        proc = _run_git(root, ["add", "--", *clean_paths])
        if proc.returncode != 0:
            raise ValueError((proc.stderr or proc.stdout or "git add failed").strip())
    return {"ok": True, "unstage": unstage, "paths": clean_paths}


def list_git_branches(root: Path) -> dict[str, Any]:
    """List local git branches and the currently checked-out branch."""
    current = get_git_branch(root)
    branches: list[str] = []
    try:
        proc = _run_git(root, ["branch", "--format=%(refname:short)"])
        if proc.returncode == 0:
            branches = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    except (OSError, subprocess.SubprocessError):
        pass
    if current and current not in ("local", "detached") and current not in branches:
        branches.insert(0, current)
    return {"current": current, "branches": branches}


def checkout_git_branch(
    root: Path, branch: str, *, create: bool = False
) -> dict[str, Any]:
    """Switch to an existing branch or create and switch to a new branch."""
    target = _validate_git_ref(branch, label="branch")
    args = ["checkout", "-b", target] if create else ["checkout", target]
    proc = _run_git(root, args)
    if proc.returncode != 0:
        raise ValueError((proc.stderr or proc.stdout or "git checkout failed").strip())
    return {"branch": get_git_branch(root), "created": create}


def push_workspace_changes(
    root: Path,
    *,
    remote: str = "origin",
    branch: str | None = None,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Push current (or specified) branch to *remote* using optional Git env."""
    clean_remote = _validate_git_ref(remote, label="remote")
    target_branch = _validate_git_ref(branch or get_git_branch(root), label="branch")
    proc = _run_git(root, ["push", clean_remote, target_branch], timeout=60.0, env=env)
    if proc.returncode != 0:
        raise ValueError((proc.stderr or proc.stdout or "git push failed").strip())
    return {
        "pushed": True,
        "remote": clean_remote,
        "branch": target_branch,
        "output": (proc.stdout or proc.stderr).strip(),
    }


__all__ = [
    "PathTraversalError",
    "checkout_git_branch",
    "commit_workspace_changes",
    "get_file_diff",
    "get_git_branch",
    "get_git_diffs",
    "get_git_status_map",
    "get_workspace_info",
    "list_git_branches",
    "list_workspace_files",
    "parse_unified_diff",
    "push_workspace_changes",
    "read_workspace_file",
    "revert_workspace_file",
    "run_terminal_command",
    "stage_workspace_files",
    "write_workspace_file",
]
