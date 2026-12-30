"""Runtime manager for Gow web server (local, git worktree, and Docker sandbox)."""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kinetic_sdk.docker import SandboxWrapperError, docker_run_wrapper
from kinetic_sdk.server.workspace_ops import get_git_branch

logger = logging.getLogger(__name__)

_SAFE_SLUG_RE = re.compile(r"[^A-Za-z0-9_-]+")
_SAFE_PREFIX_RE = re.compile(r"[^A-Za-z0-9/_-]+")
DEFAULT_DOCKER_IMAGE = "python:3.12-slim"


def _run_git_cmd(
    root: Path,
    args: list[str],
    *,
    timeout: float = 15.0,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    import os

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


@dataclass
class RuntimeContext:
    """Resolved execution runtime for a single session turn."""

    mode: str
    workspace_root: Path
    branch: str | None = None
    worktree_path: Path | None = None
    docker_image: str | None = None
    docker_cpu: float | None = None
    docker_mem: str | None = None
    note: str = ""


class RuntimeManager:
    """Provisions and cleans up isolated execution runtimes per session."""

    def __init__(self, workspace_root: Path, state_dir: Path) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.state_dir = Path(state_dir).resolve()
        self.worktrees_dir = self.state_dir / "worktrees"

    @staticmethod
    def _safe_session_slug(session_id: str) -> str:
        slug = _SAFE_SLUG_RE.sub("-", (session_id or "session").strip()).strip("-_")
        return slug[:48] or "session"

    def _worktree_path(self, session_id: str) -> Path:
        return self.worktrees_dir / self._safe_session_slug(session_id)

    def prepare_for_session(self, session_id: str, settings: dict[str, Any]) -> RuntimeContext:
        """Prepare the execution context matching ``settings['runtimeMode']``."""
        mode = str(settings.get("runtimeMode") or "local").strip().lower()

        if mode == "worktree":
            return self._prepare_worktree(session_id, settings)

        if mode == "docker":
            image = str(settings.get("dockerImage") or DEFAULT_DOCKER_IMAGE).strip()
            if not image:
                image = DEFAULT_DOCKER_IMAGE
            raw_cpu = str(settings.get("dockerCpu") or "").strip()
            cpu_limit: float | None = None
            if raw_cpu:
                try:
                    parsed_cpu = float(raw_cpu)
                    if parsed_cpu > 0:
                        cpu_limit = parsed_cpu
                except ValueError:
                    cpu_limit = None
            raw_mem = str(settings.get("dockerMem") or "").strip()
            memory_limit: str | None = raw_mem or None
            try:
                docker_run_wrapper(
                    image,
                    workdir="/workspace",
                    cpu_limit=cpu_limit,
                    memory_limit=memory_limit,
                    pids_limit=256,
                )
            except SandboxWrapperError as exc:
                logger.warning("Invalid docker config %r: %s; falling back to local", image, exc)
                return RuntimeContext(
                    mode="local",
                    workspace_root=self.workspace_root,
                    note=f"Invalid Docker config ({exc}); falling back to local",
                )
            limits_note = ""
            if cpu_limit or memory_limit:
                limits_note = f" (cpu={cpu_limit or 'default'}, mem={memory_limit or 'default'})"
            return RuntimeContext(
                mode="docker",
                workspace_root=self.workspace_root,
                docker_image=image,
                docker_cpu=cpu_limit,
                docker_mem=memory_limit,
                note=f"Docker sandbox image: {image}{limits_note}",
            )

        return RuntimeContext(mode="local", workspace_root=self.workspace_root)

    def _prepare_worktree(self, session_id: str, settings: dict[str, Any]) -> RuntimeContext:
        slug = self._safe_session_slug(session_id)
        wt_path = self.worktrees_dir / slug
        if wt_path.exists() and (wt_path / ".git").exists():
            branch = get_git_branch(wt_path)
            return RuntimeContext(
                mode="worktree",
                workspace_root=wt_path,
                branch=branch,
                worktree_path=wt_path,
            )

        raw_prefix = str(settings.get("worktreePrefix") or "gow/").strip() or "gow/"
        prefix = _SAFE_PREFIX_RE.sub("-", raw_prefix).lstrip("/")
        if not prefix:
            prefix = "gow/"
        branch = f"{prefix}{slug}"

        base = str(settings.get("worktreeBase") or "main").strip() or "main"
        base_check = _run_git_cmd(self.workspace_root, ["rev-parse", "--verify", base])
        start_ref = base if base_check.returncode == 0 else "HEAD"

        head_check = _run_git_cmd(self.workspace_root, ["rev-parse", "--verify", "HEAD"])
        if head_check.returncode != 0:
            return RuntimeContext(
                mode="local",
                workspace_root=self.workspace_root,
                note="Worktree unavailable (repository has no commits); falling back to local",
            )

        try:
            self.worktrees_dir.mkdir(parents=True, exist_ok=True)
            proc = _run_git_cmd(
                self.workspace_root,
                ["worktree", "add", "-b", branch, str(wt_path), start_ref],
            )
            if proc.returncode != 0:
                # Branch may already exist from an earlier session run
                retry = _run_git_cmd(
                    self.workspace_root,
                    ["worktree", "add", str(wt_path), branch],
                )
                if retry.returncode != 0:
                    err = (retry.stderr or proc.stderr or "git worktree failed").strip()
                    return RuntimeContext(
                        mode="local",
                        workspace_root=self.workspace_root,
                        note=f"Worktree unavailable ({err}); falling back to local",
                    )
            return RuntimeContext(
                mode="worktree",
                workspace_root=wt_path,
                branch=branch,
                worktree_path=wt_path,
                note=f"Isolated git worktree on branch {branch}",
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return RuntimeContext(
                mode="local",
                workspace_root=self.workspace_root,
                note=f"Worktree unavailable ({exc}); falling back to local",
            )

    def merge_worktree(
        self,
        session_id: str,
        *,
        delete_after: bool = False,
        env: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Auto-snapshot changes in the session worktree and merge into the main repo."""
        wt_path = self._worktree_path(session_id)
        if not wt_path.exists() or not (wt_path / ".git").exists():
            raise FileNotFoundError(f"No active worktree for session {session_id!r}")

        wt_branch = get_git_branch(wt_path)
        status = _run_git_cmd(wt_path, ["status", "--porcelain"], env=env)
        if status.returncode == 0 and status.stdout.strip():
            _run_git_cmd(wt_path, ["add", "-A"], env=env)
            snap = _run_git_cmd(
                wt_path,
                ["commit", "-m", f"chore(gow): snapshot worktree {wt_branch}"],
                env=env,
            )
            if snap.returncode != 0:
                raise ValueError(
                    (snap.stderr or snap.stdout or "Failed to snapshot worktree changes").strip()
                )

        merge_proc = _run_git_cmd(
            self.workspace_root,
            ["merge", "--no-edit", wt_branch],
            env=env,
        )
        if merge_proc.returncode != 0:
            raise ValueError(
                (merge_proc.stderr or merge_proc.stdout or f"Failed to merge {wt_branch}").strip()
            )

        target_branch = get_git_branch(self.workspace_root)
        if delete_after:
            self.cleanup_worktree(session_id)

        return {
            "merged": True,
            "branch": wt_branch,
            "targetBranch": target_branch,
            "cleaned": delete_after,
            "output": (merge_proc.stdout or merge_proc.stderr).strip(),
        }

    def cleanup_worktree(self, session_id: str) -> dict[str, Any]:
        """Remove a session's git worktree and best-effort delete its branch."""
        wt_path = self._worktree_path(session_id)
        if not wt_path.exists():
            return {"removed": False}

        wt_branch = get_git_branch(wt_path)
        _run_git_cmd(self.workspace_root, ["worktree", "remove", "--force", str(wt_path)])
        if wt_path.exists():
            shutil.rmtree(wt_path, ignore_errors=True)
        _run_git_cmd(self.workspace_root, ["worktree", "prune"])

        if wt_branch and wt_branch not in ("HEAD", "local", "main", "master"):
            _run_git_cmd(self.workspace_root, ["branch", "-D", wt_branch])

        return {"removed": True, "branch": wt_branch}


__all__ = ["DEFAULT_DOCKER_IMAGE", "RuntimeContext", "RuntimeManager"]
