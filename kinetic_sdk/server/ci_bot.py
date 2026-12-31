"""Headless CI/CD & PR Review Bot helpers (``gow review-pr`` & ``gow fix-ci``).

Provides:
* :func:`review_pull_request` — analyzes a git diff (local ``base..HEAD`` or
  ``gh pr diff``) using deterministic static security/quality heuristics plus an
  optional LLM/agent review, returning structured severity-ranked findings and
  optionally posting a PR comment via ``gh``.
* :func:`analyze_ci_failure` — parses CI failure logs (pytest/ruff/mypy/build
  tracebacks) into structured failing files/errors and builds a focused repair
  prompt (or invokes a callback runner to fix and verify).
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any, Awaitable, Callable

from kinetic_sdk.security import redact_secrets

_STATIC_DIFF_CHECKS: list[tuple[str, str, re.Pattern[str], str]] = [
    (
        "high",
        "security",
        re.compile(r"(?:AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,})"),
        "Possible hardcoded credential/API key added in diff.",
    ),
    (
        "high",
        "security",
        re.compile(r"\b(?:eval|exec)\s*\("),
        "Dynamic code execution (`eval`/`exec`) introduced; validate inputs strictly.",
    ),
    (
        "high",
        "security",
        re.compile(r"subprocess\.(?:run|Popen|call)\([^)]*shell\s*=\s*True"),
        "Shell invocation with `shell=True` introduced; prefer argument list to avoid injection.",
    ),
    (
        "medium",
        "reliability",
        re.compile(r"^\+\s*except\s*:\s*$"),
        "Bare `except:` catches SystemExit/KeyboardInterrupt; catch a specific exception.",
    ),
    (
        "low",
        "hygiene",
        re.compile(r"\b(?:breakpoint\(\)|pdb\.set_trace\(\)|console\.log\()"),
        "Debug statement left in added code.",
    ),
]


def _run_cmd(cmd: list[str], cwd: Path, timeout: float = 30.0) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, "", str(exc)


def collect_pr_diff(
    workspace_root: Path,
    *,
    base: str = "HEAD~1",
    pr_number: int | None = None,
    diff_text: str | None = None,
) -> str:
    """Fetch unified diff from explicit text, ``gh pr diff``, or ``git diff``."""
    if diff_text is not None:
        return diff_text
    if pr_number is not None:
        rc, out, _ = _run_cmd(["gh", "pr", "diff", str(pr_number)], workspace_root)
        if rc == 0 and out.strip():
            return out
    rc, out, _ = _run_cmd(["git", "diff", f"{base}...HEAD"], workspace_root)
    if rc == 0 and out.strip():
        return out
    # Fallback to working tree diff (staged + unstaged)
    rc2, out2, _ = _run_cmd(["git", "diff", "HEAD"], workspace_root)
    if rc2 == 0 and out2.strip():
        return out2
    rc3, out3, _ = _run_cmd(["git", "diff"], workspace_root)
    return out3 if rc3 == 0 else ""


def scan_diff_findings(diff_text: str) -> list[dict[str, Any]]:
    """Run deterministic line-level security/reliability checks on added diff lines."""
    findings: list[dict[str, Any]] = []
    current_file = ""
    current_line = 0
    hunk_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")

    for raw_line in diff_text.splitlines():
        if raw_line.startswith("+++ b/"):
            current_file = raw_line[6:].strip()
            continue
        m_hunk = hunk_re.match(raw_line)
        if m_hunk:
            current_line = int(m_hunk.group(1)) - 1
            continue
        if raw_line.startswith("+") and not raw_line.startswith("+++"):
            current_line += 1
            added = raw_line[1:]
            for severity, category, pattern, message in _STATIC_DIFF_CHECKS:
                if pattern.search(raw_line) or pattern.search(added):
                    findings.append(
                        {
                            "file": current_file or "(diff)",
                            "line": current_line,
                            "severity": severity,
                            "category": category,
                            "message": message,
                            "snippet": redact_secrets(added.strip())[:160],
                        }
                    )
        elif not raw_line.startswith("-"):
            current_line += 1
    return findings


def format_review_markdown(
    findings: list[dict[str, Any]],
    *,
    llm_summary: str = "",
    diff_files: list[str] | None = None,
) -> str:
    """Format PR review findings & optional LLM commentary as Markdown."""
    lines = ["## Gow Automated PR Review", ""]
    if diff_files:
        lines.append(f"- **Files changed**: {len(diff_files)} ({', '.join(f'`{f}`' for f in diff_files[:12])})")
    lines.append(f"- **Automated findings**: {len(findings)}")
    lines.append("")
    if findings:
        lines.append("### Line-Level Findings")
        lines.append("")
        for f in findings:
            sev = str(f.get("severity", "info")).upper()
            lines.append(
                f"- **[{sev}]** `{f.get('file')}:{f.get('line')}` ({f.get('category')}): {f.get('message')}"
            )
        lines.append("")
    else:
        lines.append("No static security or hygiene issues detected in added lines.")
        lines.append("")
    if llm_summary.strip():
        lines.append("### AI Review Commentary")
        lines.append("")
        lines.append(llm_summary.strip())
        lines.append("")
    return "\n".join(lines)


async def review_pull_request(
    workspace_root: Path,
    *,
    base: str = "HEAD~1",
    pr_number: int | None = None,
    diff_text: str | None = None,
    post_comment: bool = False,
    llm_reviewer: Callable[[str], Awaitable[str]] | None = None,
) -> dict[str, Any]:
    """Review a PR or local branch diff and optionally post a GitHub comment."""
    diff = collect_pr_diff(
        workspace_root, base=base, pr_number=pr_number, diff_text=diff_text
    )
    diff_files = [
        line[6:].strip()
        for line in diff.splitlines()
        if line.startswith("+++ b/")
    ]
    findings = scan_diff_findings(diff)

    llm_summary = ""
    if llm_reviewer is not None and diff.strip():
        review_prompt = (
            "Review this git diff concisely for real bugs, edge cases, security "
            "issues, and missing tests. Cite exact file:line.\n\n"
            f"```diff\n{diff[:16000]}\n```"
        )
        llm_summary = await llm_reviewer(review_prompt)

    markdown = format_review_markdown(
        findings, llm_summary=llm_summary, diff_files=diff_files
    )
    posted = False
    post_error = ""
    if post_comment and pr_number is not None:
        rc, _, err = _run_cmd(
            ["gh", "pr", "comment", str(pr_number), "--body", markdown],
            workspace_root,
        )
        posted = rc == 0
        if not posted:
            post_error = err.strip()

    return {
        "filesChanged": diff_files,
        "findingsCount": len(findings),
        "findings": findings,
        "llmSummary": llm_summary,
        "markdown": markdown,
        "posted": posted,
        "postError": post_error,
    }


def extract_ci_failure_summary(log_text: str) -> dict[str, Any]:
    """Extract failing test IDs, file:line references, and key error lines from CI logs."""
    failed_tests: list[str] = []
    file_refs: list[str] = []
    error_lines: list[str] = []

    file_re = re.compile(r"([A-Za-z0-9_./-]+\.(?:py|js|ts|tsx|go|rs)):(\d+)")
    for line in log_text.splitlines():
        s = line.strip()
        if s.startswith("FAILED ") or s.startswith("ERROR "):
            failed_tests.append(s[:200])
        if any(
            tok in s
            for tok in (
                "AssertionError",
                "ImportError",
                "TypeError",
                "ValueError",
                "SyntaxError",
                "error:",
                "Error:",
            )
        ):
            error_lines.append(redact_secrets(s)[:240])
        for m in file_re.finditer(s):
            ref = f"{m.group(1)}:{m.group(2)}"
            if ref not in file_refs:
                file_refs.append(ref)

    return {
        "failedTests": list(dict.fromkeys(failed_tests))[:20],
        "fileRefs": file_refs[:25],
        "errorLines": list(dict.fromkeys(error_lines))[:25],
    }


def build_ci_fix_prompt(log_text: str) -> tuple[str, dict[str, Any]]:
    """Construct a targeted agent repair prompt from a CI failure log."""
    summary = extract_ci_failure_summary(log_text)
    trimmed_log = redact_secrets(log_text)[-12000:]
    prompt = (
        "CI failed. Diagnose the root cause from the failure log below, fix the "
        "code cleanly, and run the failing checks/tests to verify they pass.\n\n"
        f"Failed tests: {', '.join(summary['failedTests']) or 'see log'}\n"
        f"Referenced locations: {', '.join(summary['fileRefs']) or 'see log'}\n\n"
        f"```text\n{trimmed_log}\n```"
    )
    return prompt, summary
