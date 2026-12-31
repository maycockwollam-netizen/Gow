"""GitHub Pull Request workflow helpers for Gow server and CLI (``gow pr``).

Wraps ``git`` and ``gh`` CLI using safe ``argv`` arrays (never ``shell=True``),
secret redaction, and optional pre-PR ``TestGateVerifier`` checks.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from kinetic_sdk.agent import TestGateVerifier
from kinetic_sdk.security import redact_secrets


def _run_cmd(
    argv: list[str],
    cwd: Path,
    *,
    timeout: float = 30.0,
) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            argv,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except FileNotFoundError:
        return 127, "", f"Command not found: {argv[0]}"
    except subprocess.TimeoutExpired:
        return 124, "", f"Command timed out after {timeout:.0f}s"


def _detect_base_branch(workspace_root: Path) -> str:
    rc, out, _ = _run_cmd(
        ["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"], workspace_root
    )
    if rc == 0 and out:
        return out.split("/", 1)[-1]
    for candidate in ("main", "master"):
        rc_c, _, _ = _run_cmd(
            ["git", "show-ref", "--verify", "--quiet", f"refs/heads/{candidate}"],
            workspace_root,
        )
        if rc_c == 0:
            return candidate
    return "main"


def inspect_pr_readiness(workspace_root: Path, base: str | None = None) -> dict[str, Any]:
    """Return branch state, ahead commits, changed files, and ``gh`` CLI status."""
    ws = workspace_root.resolve()
    rc_b, branch, _ = _run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"], ws)
    if rc_b != 0 or not branch:
        branch = "HEAD"
    base_branch = (base or "").strip() or _detect_base_branch(ws)

    _, status_out, _ = _run_cmd(["git", "status", "--porcelain"], ws)
    dirty_lines = [ln for ln in status_out.splitlines() if ln.strip()]

    rc_log, log_out, _ = _run_cmd(
        ["git", "log", f"{base_branch}..HEAD", "--pretty=format:%h %s", "-n", "30"], ws
    )
    commits = [ln for ln in log_out.splitlines() if ln.strip()] if rc_log == 0 else []

    rc_files, files_out, _ = _run_cmd(
        ["git", "diff", "--name-only", f"{base_branch}...HEAD"], ws
    )
    changed_files = [ln for ln in files_out.splitlines() if ln.strip()] if rc_files == 0 else []

    gh_path = shutil.which("gh")
    gh_authed = False
    if gh_path:
        rc_auth, _, _ = _run_cmd(["gh", "auth", "status"], ws, timeout=10.0)
        gh_authed = rc_auth == 0

    return {
        "branch": branch,
        "baseBranch": base_branch,
        "aheadCount": len(commits),
        "dirtyCount": len(dirty_lines),
        "commits": commits,
        "changedFiles": changed_files,
        "ghAvailable": bool(gh_path),
        "ghAuthenticated": gh_authed,
        "canCreatePr": branch not in (base_branch, "HEAD") and len(commits) > 0,
    }


def generate_pr_draft(workspace_root: Path, base: str | None = None) -> dict[str, Any]:
    """Generate a structured PR title and markdown description from branch commits & diff."""
    ws = workspace_root.resolve()
    info = inspect_pr_readiness(ws, base=base)
    branch = info["branch"]
    base_branch = info["baseBranch"]
    commits: list[str] = info["commits"]
    changed_files: list[str] = info["changedFiles"]

    if commits:
        first_msg = commits[0].split(" ", 1)[1] if " " in commits[0] else commits[0]
        title = first_msg[:72]
    else:
        title = f"Update from {branch}"

    _, stat_out, _ = _run_cmd(["git", "diff", "--stat", f"{base_branch}...HEAD"], ws)
    body_lines = [
        "## Summary",
        *(f"- {c}" for c in (commits[:15] or [f"Changes on `{branch}`"])),
        "",
        "## Changed Files",
        *(f"- `{f}`" for f in (changed_files[:25] or ["(no committed diff vs base)"])),
    ]
    if stat_out:
        body_lines.extend(["", "## Diff Stat", "```text", stat_out[:1200], "```"])

    return {
        **info,
        "title": title,
        "body": "\n".join(body_lines),
        "diffStat": stat_out,
    }


def create_pull_request(
    workspace_root: Path,
    *,
    title: str,
    body: str,
    base: str | None = None,
    draft: bool = False,
    push: bool = True,
    test_commands: list[str] | None = None,
) -> dict[str, Any]:
    """Optionally run TestGate, push the active branch, and create a GitHub PR via ``gh``."""
    ws = workspace_root.resolve()
    title_clean = (title or "").strip()
    if not title_clean:
        return {"ok": False, "error": "PR title is required"}
    info = inspect_pr_readiness(ws, base=base)
    branch = info["branch"]
    base_branch = info["baseBranch"]
    if branch in (base_branch, "HEAD"):
        return {
            "ok": False,
            "error": f"Cannot create PR directly from {branch!r}; switch to a feature branch first.",
        }

    gate_outcomes: list[dict[str, Any]] = []
    if test_commands:
        verifier = TestGateVerifier(test_commands, root=str(ws))
        ver = verifier.verify("pre-pr check", "")
        gate_outcomes = [
            {
                "cmd": o.command,
                "passed": o.passed,
                "exit": o.exit_code,
                "tail": o.output_tail[:400],
            }
            for o in verifier.last_outcomes
        ]
        if not ver.accepted:
            return {
                "ok": False,
                "error": "TestGate failed before PR creation",
                "gatePassed": False,
                "gateOutcomes": gate_outcomes,
            }

    if push:
        rc_p, out_p, err_p = _run_cmd(["git", "push", "-u", "origin", branch], ws, timeout=45.0)
        if rc_p != 0:
            return {
                "ok": False,
                "error": redact_secrets(err_p or out_p or "git push failed"),
                "branch": branch,
                "baseBranch": base_branch,
                "gateOutcomes": gate_outcomes,
            }

    if not shutil.which("gh"):
        return {
            "ok": False,
            "error": "gh CLI is not installed on PATH",
            "branch": branch,
            "baseBranch": base_branch,
            "gateOutcomes": gate_outcomes,
        }

    argv = [
        "gh",
        "pr",
        "create",
        "--title",
        title_clean,
        "--body",
        body or "",
        "--base",
        base_branch,
        "--head",
        branch,
    ]
    if draft:
        argv.append("--draft")
    rc, out, err = _run_cmd(argv, ws, timeout=45.0)
    if rc != 0:
        return {
            "ok": False,
            "error": redact_secrets(err or out or f"gh pr create failed (exit {rc})"),
            "branch": branch,
            "baseBranch": base_branch,
            "gateOutcomes": gate_outcomes,
        }
    pr_url = next((ln.strip() for ln in out.splitlines() if ln.strip().startswith("http")), "")
    return {
        "ok": True,
        "url": pr_url,
        "output": redact_secrets(out),
        "branch": branch,
        "baseBranch": base_branch,
        "gatePassed": True if test_commands else None,
        "gateOutcomes": gate_outcomes,
    }


def list_pull_requests(
    workspace_root: Path,
    *,
    state: str = "open",
    limit: int = 15,
) -> dict[str, Any]:
    """List GitHub pull requests using ``gh pr list --json``."""
    ws = workspace_root.resolve()
    if not shutil.which("gh"):
        return {"ok": False, "prs": [], "error": "gh CLI not installed"}
    st = state if state in ("open", "closed", "merged", "all") else "open"
    rc, out, err = _run_cmd(
        [
            "gh",
            "pr",
            "list",
            "--state",
            st,
            "--limit",
            str(max(1, min(50, int(limit)))),
            "--json",
            "number,title,state,headRefName,baseRefName,url,isDraft,updatedAt",
        ],
        ws,
        timeout=20.0,
    )
    if rc != 0:
        return {"ok": False, "prs": [], "error": redact_secrets(err or out or "gh pr list failed")}
    try:
        prs = json.loads(out) if out else []
    except json.JSONDecodeError:
        prs = []
    return {"ok": True, "prs": prs if isinstance(prs, list) else []}
