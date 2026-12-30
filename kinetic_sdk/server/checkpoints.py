"""Lightweight time-travel workspace checkpoints for Rewind & Fork.

For Git repositories, snapshots are stored as hidden git tree objects created
via a temporary ``GIT_INDEX_FILE`` so the user's real git index, branch, and
commit history are never modified. For non-Git directories, files are copied
into a fallback checkpoint folder under ``.gow/checkpoints/``.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from kinetic_sdk.server.workspace_ops import IGNORED_DIRS

_PROTECTED_TOP = frozenset(set(IGNORED_DIRS) | {".git", ".gow", ".kinetic"})
_TREE_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_SAFE_CP_ID_RE = re.compile(r"^[A-Za-z0-9_-]{3,64}$")


def _run_git_with_index(
    root: Path,
    args: list[str],
    index_path: Path,
    *,
    timeout: float = 20.0,
) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "GIT_INDEX_FILE": str(index_path)}
    return subprocess.run(
        ["git", *args],
        cwd=str(root),
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
        check=False,
    )


def _is_protected_rel(rel_posix: str) -> bool:
    parts = Path(rel_posix).parts
    if not parts:
        return True
    return parts[0] in _PROTECTED_TOP


def _list_workspace_non_protected(root: Path) -> set[str]:
    found: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames if d not in _PROTECTED_TOP and not (Path(dirpath) == root and d in _PROTECTED_TOP)
        ]
        cur = Path(dirpath)
        for fname in filenames:
            full = cur / fname
            if full.is_symlink():
                continue
            rel = full.relative_to(root).as_posix()
            if not _is_protected_rel(rel):
                found.add(rel)
    return found


def capture_workspace_tree(
    root: Path,
    fallback_dir: Path,
    checkpoint_id: str,
) -> tuple[str, str]:
    """Capture a lightweight snapshot of *root* and return ``(ref, kind)``."""
    ws_root = Path(root).expanduser().resolve()
    if (ws_root / ".git").exists():
        try:
            with tempfile.TemporaryDirectory(prefix="gow_cp_idx_") as tmp:
                idx = Path(tmp) / "index"
                add_args = [
                    "add",
                    "-A",
                    "--",
                    ".",
                    ":!.gow",
                    ":!.kinetic",
                ]
                add_proc = _run_git_with_index(ws_root, add_args, idx)
                if add_proc.returncode == 0:
                    tree_proc = _run_git_with_index(ws_root, ["write-tree"], idx)
                    sha = tree_proc.stdout.strip()
                    if tree_proc.returncode == 0 and _TREE_SHA_RE.match(sha):
                        return sha, "git_tree"
        except (OSError, subprocess.SubprocessError):
            pass

    # Fallback filesystem copy for non-git workspaces
    clean_id = checkpoint_id if _SAFE_CP_ID_RE.match(checkpoint_id) else "cp_snap"
    dest = Path(fallback_dir) / clean_id
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True, exist_ok=True)
    for rel in _list_workspace_non_protected(ws_root):
        src = ws_root / rel
        if not src.is_file():
            continue
        try:
            if src.stat().st_size > 5 * 1024 * 1024:
                continue
        except OSError:
            continue
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
    return clean_id, "fs_copy"


def _list_git_non_ignored_files(root: Path) -> set[str] | None:
    """List tracked + untracked non-ignored files in a git repo (never matches .gitignore)."""
    proc = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=str(root),
        capture_output=True,
        timeout=15.0,
        check=False,
    )
    if proc.returncode != 0:
        return None
    found: set[str] = set()
    for raw_entry in proc.stdout.split(b"\x00"):
        if not raw_entry:
            continue
        rel = raw_entry.decode("utf-8", errors="surrogateescape")
        if not _is_protected_rel(rel):
            found.add(rel)
    return found


def cleanup_checkpoint_fallback(
    fallback_dir: Path,
    tree_sha: str,
    snapshot_kind: str,
) -> bool:
    """Remove an ``fs_copy`` checkpoint directory on disk if present."""
    if snapshot_kind != "fs_copy" or not _SAFE_CP_ID_RE.match(tree_sha):
        return False
    base = Path(fallback_dir).resolve()
    target = (base / tree_sha).resolve()
    if base not in target.parents or not target.is_dir():
        return False
    shutil.rmtree(target, ignore_errors=True)
    return True


def restore_workspace_tree(
    root: Path,
    tree_sha: str,
    snapshot_kind: str,
    fallback_dir: Path,
) -> dict[str, Any]:
    """Restore *root* to a captured checkpoint without touching user git history or .gitignore files."""
    ws_root = Path(root).expanduser().resolve()
    removed = 0

    if snapshot_kind == "git_tree":
        if not _TREE_SHA_RE.match(tree_sha):
            raise ValueError(f"Invalid git tree SHA: {tree_sha!r}")
        if not (ws_root / ".git").exists():
            raise ValueError("Cannot restore git_tree checkpoint outside a git repository")

        ls_proc = subprocess.run(
            ["git", "ls-tree", "-r", "-z", "--name-only", tree_sha],
            cwd=str(ws_root),
            capture_output=True,
            timeout=15.0,
            check=False,
        )
        if ls_proc.returncode != 0:
            err_msg = (
                ls_proc.stderr.decode("utf-8", errors="replace")
                or ls_proc.stdout.decode("utf-8", errors="replace")
                or "git ls-tree failed"
            ).strip()
            raise ValueError(err_msg)
        expected_files = {
            raw.decode("utf-8", errors="surrogateescape")
            for raw in ls_proc.stdout.split(b"\x00")
            if raw
        }

        # Remove only tracked/non-ignored files created after the checkpoint so
        # gitignored files (e.g. .env, local credentials, caches) are preserved.
        current_files = _list_git_non_ignored_files(ws_root)
        if current_files is None:
            current_files = _list_workspace_non_protected(ws_root)
        for rel in sorted(current_files - expected_files, reverse=True):
            victim = ws_root / rel
            if victim.is_file() or victim.is_symlink():
                try:
                    victim.unlink()
                    removed += 1
                except OSError:
                    pass

        with tempfile.TemporaryDirectory(prefix="gow_cp_restore_") as tmp:
            idx = Path(tmp) / "index"
            read_proc = _run_git_with_index(ws_root, ["read-tree", tree_sha], idx)
            if read_proc.returncode != 0:
                raise ValueError(
                    (read_proc.stderr or read_proc.stdout or "git read-tree failed").strip()
                )
            co_proc = _run_git_with_index(
                ws_root, ["checkout-index", "-a", "-f"], idx
            )
            if co_proc.returncode != 0:
                raise ValueError(
                    (co_proc.stderr or co_proc.stdout or "git checkout-index failed").strip()
                )

        return {
            "restored": True,
            "kind": "git_tree",
            "ref": tree_sha,
            "removedFiles": removed,
        }

    if snapshot_kind == "fs_copy":
        if not _SAFE_CP_ID_RE.match(tree_sha):
            raise ValueError(f"Invalid snapshot id: {tree_sha!r}")
        src_dir = Path(fallback_dir) / tree_sha
        if not src_dir.is_dir():
            raise FileNotFoundError(f"Checkpoint snapshot folder missing: {tree_sha}")
        expected_files = _list_workspace_non_protected(src_dir)
        current_files = _list_workspace_non_protected(ws_root)
        for rel in sorted(current_files - expected_files, reverse=True):
            victim = ws_root / rel
            if victim.is_file():
                try:
                    victim.unlink()
                    removed += 1
                except OSError:
                    pass
        for rel in sorted(expected_files):
            dst = ws_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_dir / rel, dst)
        return {
            "restored": True,
            "kind": "fs_copy",
            "ref": tree_sha,
            "removedFiles": removed,
        }

    raise ValueError(f"Unsupported snapshot kind: {snapshot_kind!r}")


__all__ = [
    "capture_workspace_tree",
    "cleanup_checkpoint_fallback",
    "restore_workspace_tree",
]
