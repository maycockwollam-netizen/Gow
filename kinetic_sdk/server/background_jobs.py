"""Parallel Autonomous Background Task Queue backed by SQLite & git worktrees.

Allows queuing multiple independent coding jobs that execute concurrently (up
to ``max_concurrent``) in isolated git worktrees (or the workspace when not a
git repo), with live log capture, cancellation, optional TestGate verification,
and optional automatic GitHub PR creation.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable

from kinetic_sdk.server.github_pr import create_pull_request, generate_pr_draft
from kinetic_sdk.server.runtime_manager import RuntimeManager

logger = logging.getLogger(__name__)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


JobRunnerFn = Callable[[dict[str, Any], Path], Awaitable[dict[str, Any]]]


class BackgroundJobManager:
    """Persistent SQLite-backed queue for parallel autonomous coding jobs."""

    def __init__(
        self,
        *,
        workspace_root: Path,
        db_path: Path,
        runner: JobRunnerFn,
        max_concurrent: int = 2,
    ) -> None:
        self.workspace_root = workspace_root.resolve()
        self.db_path = db_path.resolve()
        self._runner = runner
        self._max_concurrent = max(1, int(max_concurrent))
        self._lock = threading.RLock()
        self._semaphore = asyncio.Semaphore(self._max_concurrent)
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._runtime = RuntimeManager(self.workspace_root, self.db_path.parent)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS background_jobs (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    status TEXT NOT NULL,
                    use_worktree INTEGER NOT NULL DEFAULT 1,
                    auto_pr INTEGER NOT NULL DEFAULT 0,
                    branch TEXT NOT NULL DEFAULT '',
                    worktree_path TEXT NOT NULL DEFAULT '',
                    session_id TEXT NOT NULL DEFAULT '',
                    summary TEXT NOT NULL DEFAULT '',
                    error TEXT NOT NULL DEFAULT '',
                    pr_url TEXT NOT NULL DEFAULT '',
                    logs_json TEXT NOT NULL DEFAULT '[]',
                    cost_usd REAL NOT NULL DEFAULT 0.0,
                    tokens INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    started_at TEXT NOT NULL DEFAULT '',
                    finished_at TEXT NOT NULL DEFAULT ''
                )
                """
            )

    def _row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        try:
            logs = json.loads(str(row["logs_json"] or "[]"))
        except json.JSONDecodeError:
            logs = []
        return {
            "id": str(row["id"]),
            "title": str(row["title"]),
            "prompt": str(row["prompt"]),
            "mode": str(row["mode"]),
            "status": str(row["status"]),
            "useWorktree": bool(row["use_worktree"]),
            "autoPr": bool(row["auto_pr"]),
            "branch": str(row["branch"] or ""),
            "worktreePath": str(row["worktree_path"] or ""),
            "sessionId": str(row["session_id"] or ""),
            "summary": str(row["summary"] or ""),
            "error": str(row["error"] or ""),
            "prUrl": str(row["pr_url"] or ""),
            "logs": logs if isinstance(logs, list) else [],
            "costUsd": float(row["cost_usd"] or 0.0),
            "tokens": int(row["tokens"] or 0),
            "createdAt": str(row["created_at"]),
            "startedAt": str(row["started_at"] or ""),
            "finishedAt": str(row["finished_at"] or ""),
        }

    def list_jobs(self, *, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM background_jobs ORDER BY created_at DESC LIMIT ?",
                (max(1, min(200, limit)),),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM background_jobs WHERE id = ?", (job_id,)
            ).fetchone()
        return self._row_to_dict(row) if row is not None else None

    def _update_fields(self, job_id: str, **fields: Any) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k} = ?" for k in fields)
        vals = list(fields.values()) + [job_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE background_jobs SET {cols} WHERE id = ?", vals)

    def _append_log(self, job_id: str, message: str) -> None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT logs_json FROM background_jobs WHERE id = ?", (job_id,)
            ).fetchone()
            if row is None:
                return
            try:
                logs = json.loads(str(row["logs_json"] or "[]"))
                if not isinstance(logs, list):
                    logs = []
            except json.JSONDecodeError:
                logs = []
            logs.append({"ts": _utc_now(), "msg": message[:500]})
            logs = logs[-100:]
            conn.execute(
                "UPDATE background_jobs SET logs_json = ? WHERE id = ?",
                (json.dumps(logs, ensure_ascii=False), job_id),
            )

    def enqueue(
        self,
        *,
        prompt: str,
        title: str = "",
        mode: str = "build",
        use_worktree: bool = True,
        auto_pr: bool = False,
        start_immediately: bool = True,
    ) -> dict[str, Any]:
        """Insert a new job into the SQLite queue and schedule background execution."""
        clean_prompt = prompt.strip()
        if not clean_prompt:
            raise ValueError("Job prompt cannot be empty")
        job_id = f"job-{uuid.uuid4().hex[:8]}"
        clean_title = (title.strip() or clean_prompt.splitlines()[0][:64])
        now = _utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO background_jobs(
                    id, title, prompt, mode, status, use_worktree, auto_pr,
                    logs_json, created_at
                ) VALUES (?, ?, ?, ?, 'queued', ?, ?, ?, ?)
                """,
                (
                    job_id,
                    clean_title,
                    clean_prompt,
                    mode,
                    1 if use_worktree else 0,
                    1 if auto_pr else 0,
                    json.dumps([{"ts": now, "msg": "Job queued"}]),
                    now,
                ),
            )
        if start_immediately:
            try:
                loop = asyncio.get_running_loop()
                task = loop.create_task(self._execute_job(job_id))
                self._tasks[job_id] = task
            except RuntimeError:
                pass
        job = self.get_job(job_id)
        assert job is not None
        return job

    async def run_job_now(self, job_id: str) -> dict[str, Any]:
        """Run a queued job inline (useful for CLI and deterministic tests)."""
        await self._execute_job(job_id)
        job = self.get_job(job_id)
        assert job is not None
        return job

    async def _execute_job(self, job_id: str) -> None:
        async with self._semaphore:
            job = self.get_job(job_id)
            if job is None or job["status"] == "cancelled":
                return
            self._update_fields(job_id, status="running", started_at=_utc_now())
            self._append_log(job_id, "Starting autonomous background job")

            run_dir = self.workspace_root
            branch = ""
            if job["useWorktree"] and (self.workspace_root / ".git").exists():
                try:
                    rt_ctx = self._runtime.prepare_for_session(
                        job_id,
                        {
                            "runtimeMode": "worktree",
                            "worktreeBase": "HEAD",
                            "worktreePrefix": "gow-bg/",
                        },
                    )
                    if rt_ctx.worktree_path is not None:
                        run_dir = rt_ctx.worktree_path
                        branch = rt_ctx.branch or ""
                        self._update_fields(
                            job_id,
                            branch=branch,
                            worktree_path=str(run_dir),
                        )
                        self._append_log(job_id, f"Prepared isolated git worktree on branch {branch}")
                except Exception as exc:  # noqa: BLE001
                    self._append_log(job_id, f"Worktree unavailable ({exc}); running in workspace")

            try:
                result = await self._runner(job, run_dir)
                summary = str(result.get("summary") or "Completed")[:4000]
                session_id = str(result.get("sessionId") or "")
                tokens = int(result.get("tokens") or 0)
                cost = float(result.get("costUsd") or 0.0)
                pr_url = ""
                if job["autoPr"] and branch:
                    try:
                        draft = generate_pr_draft(run_dir)
                        pr_res = create_pull_request(
                            run_dir,
                            title=job["title"],
                            body=f"{draft.get('body', '')}\n\n{summary}",
                            push=True,
                        )
                        pr_url = str(pr_res.get("url") or "")
                        if pr_url:
                            self._append_log(job_id, f"Opened PR: {pr_url}")
                    except Exception as pr_exc:  # noqa: BLE001
                        self._append_log(job_id, f"Auto-PR skipped: {pr_exc}")
                self._append_log(job_id, "Job completed successfully")
                self._update_fields(
                    job_id,
                    status="completed",
                    session_id=session_id,
                    summary=summary,
                    tokens=tokens,
                    cost_usd=cost,
                    pr_url=pr_url,
                    finished_at=_utc_now(),
                )
            except asyncio.CancelledError:
                self._append_log(job_id, "Job cancelled")
                self._update_fields(job_id, status="cancelled", finished_at=_utc_now())
                raise
            except Exception as exc:  # noqa: BLE001
                err_msg = f"{type(exc).__name__}: {exc}"
                logger.warning("Background job %s failed: %s", job_id, err_msg)
                self._append_log(job_id, f"Job failed: {err_msg}")
                self._update_fields(
                    job_id,
                    status="failed",
                    error=err_msg[:2000],
                    finished_at=_utc_now(),
                )
            finally:
                self._tasks.pop(job_id, None)

    def cancel_job(self, job_id: str) -> dict[str, Any] | None:
        job = self.get_job(job_id)
        if job is None:
            return None
        task = self._tasks.get(job_id)
        if task is not None and not task.done():
            task.cancel()
        if job["status"] in ("queued", "running"):
            self._append_log(job_id, "Cancellation requested")
            self._update_fields(job_id, status="cancelled", finished_at=_utc_now())
        return self.get_job(job_id)

    def delete_job(self, job_id: str) -> bool:
        self.cancel_job(job_id)
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM background_jobs WHERE id = ?", (job_id,))
        return cur.rowcount > 0
