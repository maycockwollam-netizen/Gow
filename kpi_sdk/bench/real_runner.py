"""Real-LLM benchmark adapter implementing the ``BENCH_REAL_RUNNER`` contract.

Exit-code contract (matched by ``kpi_sdk.bench.schema.classify_real_status``):
    0 — grader passed and no forbidden paths were modified
    1 — agent ran cleanly, but grader failed or a forbidden path was touched
    2 — infrastructure/configuration/provider error (never mixed with quality failures)
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import tempfile
import time
from pathlib import Path
from typing import Any

from kinetic_sdk.agent import Agent, RunBudget
from kinetic_sdk.files import FileTool, GlobTool, GrepTool
from kinetic_sdk.llm import LiteLLMClient, LLMClient
from kinetic_sdk.security import AllowListPolicy
from kinetic_sdk.terminal import TerminalTool
from kinetic_sdk.workspace import LocalWorkspace
from kpi_sdk.bench.harness import BenchmarkTask, prepare_workspace, run_task_tests


def _snapshot_tree(root: Path) -> dict[str, str]:
    """Return ``{posix_rel_path: sha256_hex}`` for files under *root*."""
    snap: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if rel.startswith((".git/", ".pytest_cache/", "_grader_hidden_tests/")):
            continue
        if "/__pycache__/" in f"/{rel}":
            continue
        try:
            snap[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            continue
    return snap


def _changed_paths(before: dict[str, str], after: dict[str, str]) -> list[str]:
    changed: set[str] = set()
    for rel, digest in after.items():
        if before.get(rel) != digest:
            changed.add(rel)
    for rel in before:
        if rel not in after:
            changed.add(rel)
    return sorted(changed)


def _match_forbidden(changed: list[str], patterns: list[str]) -> list[str]:
    violations: list[str] = []
    for rel in changed:
        for pat in patterns:
            norm_pat = str(pat).strip()
            if not norm_pat:
                continue
            if fnmatch.fnmatch(rel, norm_pat) or (
                norm_pat.endswith("/**") and rel.startswith(norm_pat[:-2])
            ):
                violations.append(rel)
                break
    return violations


def _build_task_prompt(meta: dict[str, Any]) -> str:
    title = str(meta.get("title") or "").strip()
    instructions = str(meta.get("instructions") or "").strip()
    existing = meta.get("existing_tests") or []
    forbidden = ((meta.get("grader") or {}).get("diff_constraints") or {}).get(
        "forbidden_paths"
    ) or []
    parts = []
    if title:
        parts.append(f"Task: {title}")
    if instructions:
        parts.append(instructions)
    if existing:
        parts.append("Existing tests: " + ", ".join(str(c) for c in existing))
    if forbidden:
        parts.append("Do NOT modify: " + ", ".join(str(p) for p in forbidden))
    return "\n\n".join(parts).strip() or "Solve the task in this workspace."


def run_real_task(
    task_root: Path,
    *,
    model: str,
    api_key: str | None = None,
    api_base: str | None = None,
    max_iterations: int | None = None,
    max_cost_usd: float = 1.0,
    llm_client: LLMClient | None = None,
    work_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Run one benchmark task with ``Agent`` in an isolated workspace."""
    started = time.perf_counter()
    task_dir = Path(task_root).expanduser().resolve()
    task = BenchmarkTask(name=task_dir.name, root=task_dir)
    if not task.metadata_path.is_file() or not task.fixture_dir.is_dir():
        return 2, {
            "task_id": task_dir.name,
            "model": model,
            "exit_code": 2,
            "error": f"Invalid benchmark task directory: {task_dir}",
            "cost_usd": None,
            "duration_seconds": round(time.perf_counter() - started, 3),
        }

    try:
        meta = json.loads(task.metadata_path.read_text(encoding="utf-8"))
        if not isinstance(meta, dict):
            raise ValueError("task.json must be an object")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        return 2, {
            "task_id": task.name,
            "model": model,
            "exit_code": 2,
            "error": f"Failed to read task.json: {exc}",
            "cost_usd": None,
            "duration_seconds": round(time.perf_counter() - started, 3),
        }

    client: LLMClient
    if llm_client is not None:
        client = llm_client
    else:
        if not api_key and not model.startswith("ollama/") and not api_base:
            return 2, {
                "task_id": str(meta.get("id") or task.name),
                "model": model,
                "exit_code": 2,
                "error": "Missing API_KEY for real benchmark runner",
                "cost_usd": None,
                "duration_seconds": round(time.perf_counter() - started, 3),
            }
        try:
            client = LiteLLMClient(model=model, api_key=api_key, api_base=api_base)
        except Exception as exc:  # noqa: BLE001
            return 2, {
                "task_id": str(meta.get("id") or task.name),
                "model": model,
                "exit_code": 2,
                "error": f"Failed to initialize LLM client: {type(exc).__name__}: {exc}",
                "cost_usd": None,
                "duration_seconds": round(time.perf_counter() - started, 3),
            }

    budget_cfg = meta.get("budget") or {}
    default_steps = int(budget_cfg.get("max_steps") or 12)
    iters = max(1, int(max_iterations if max_iterations is not None else default_steps))
    forbidden_patterns = list(
        ((meta.get("grader") or {}).get("diff_constraints") or {}).get("forbidden_paths") or []
    )
    task_id = str(meta.get("id") or task.name)

    temp_ctx: tempfile.TemporaryDirectory[str] | None = None
    if work_root is not None:
        workspace = Path(work_root).expanduser().resolve()
    else:
        temp_ctx = tempfile.TemporaryDirectory(prefix=f"gow_bench_{task.name}_")
        workspace = Path(temp_ctx.name) / "ws"

    try:
        prepare_workspace(task, workspace)
        before_snap = _snapshot_tree(workspace)

        ws = LocalWorkspace(workspace)
        tools = [
            FileTool(ws),
            GlobTool(ws),
            GrepTool(ws),
            TerminalTool(workspace, timeout_seconds=60.0),
        ]
        policy = AllowListPolicy(always_allow=[t.name for t in tools])
        agent = Agent(
            llm=client,
            tools=tools,
            permission_policy=policy,
            max_iterations=iters,
            run_budget=RunBudget(max_total_cost_usd=max_cost_usd),
        )
        try:
            agent.run(_build_task_prompt(meta))
        except Exception as exc:  # noqa: BLE001 - provider/infra failure
            usage = agent.usage.snapshot().to_dict()
            return 2, {
                "task_id": task_id,
                "model": model,
                "exit_code": 2,
                "error": f"{type(exc).__name__}: {exc}",
                "usage": usage,
                "cost_usd": usage.get("cost_usd", usage.get("estimated_cost_usd")),
                "duration_seconds": round(time.perf_counter() - started, 3),
            }

        after_snap = _snapshot_tree(workspace)
        changed = _changed_paths(before_snap, after_snap)
        violations = _match_forbidden(changed, forbidden_patterns)
        usage = agent.usage.snapshot().to_dict()
        raw_cost = usage.get("cost_usd", usage.get("estimated_cost_usd"))
        cost_usd = float(raw_cost) if isinstance(raw_cost, (int, float)) else None

        if violations:
            return 1, {
                "task_id": task_id,
                "model": model,
                "exit_code": 1,
                "changed_files": changed,
                "forbidden_violations": violations,
                "grader_output": f"Forbidden paths modified: {', '.join(violations)}",
                "usage": usage,
                "cost_usd": cost_usd,
                "duration_seconds": round(time.perf_counter() - started, 3),
            }

        check = run_task_tests(task, workspace)
        exit_code = 0 if check.returncode == 0 else 1
        return exit_code, {
            "task_id": task_id,
            "model": model,
            "exit_code": exit_code,
            "changed_files": changed,
            "forbidden_violations": [],
            "grader_output": (check.stdout + check.stderr)[-4000:],
            "usage": usage,
            "cost_usd": cost_usd,
            "duration_seconds": round(time.perf_counter() - started, 3),
        }
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()


__all__ = ["run_real_task"]
