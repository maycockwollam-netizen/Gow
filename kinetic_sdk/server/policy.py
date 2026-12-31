"""Permission policy, risk classification, protected-path guards, and plan parsing for Gow server."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any

from kinetic_sdk.security import PermissionDecision, PermissionPolicy

READ_ONLY_TOOLS = frozenset({"file_editor", "glob", "grep", "git", "lsp", "semantic_search"})
MUTATING_GIT_ACTIONS = frozenset({"add", "commit", "push", "pull", "checkout", "branch"})

_HIGH_RISK_SHELL_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f\b", re.IGNORECASE), "Recursive forced delete (rm -rf)"),
    (re.compile(r"\bsudo\b", re.IGNORECASE), "Privilege escalation (sudo)"),
    (re.compile(r"\bcurl\b[^|]*\|\s*(sh|bash)\b", re.IGNORECASE), "Piped remote script execution"),
    (re.compile(r"\bwget\b[^|]*\|\s*(sh|bash)\b", re.IGNORECASE), "Piped remote script execution"),
    (re.compile(r"\bchmod\s+777\b", re.IGNORECASE), "World-writable permission change"),
    (re.compile(r"\bmkfs\b", re.IGNORECASE), "Filesystem format command"),
    (re.compile(r"\bdd\s+if=", re.IGNORECASE), "Raw block device write"),
    (re.compile(r"\bgit\s+push\b.*(--force|-f)\b", re.IGNORECASE), "Force push to git remote"),
    (re.compile(r"\bgit\s+reset\s+--hard\b", re.IGNORECASE), "Destructive git reset --hard"),
    (re.compile(r">\s*/etc/", re.IGNORECASE), "Write to /etc/"),
    (re.compile(r":\(\)\s*\{"), "Potential fork bomb"),
)
_SENSITIVE_PATH_TOKENS = (
    ".env",
    ".gow/",
    ".gow",
    ".git/",
    ".kinetic/",
    ".ssh/",
    "id_rsa",
    "authorized_keys",
    "/etc/",
)
_PROTECTED_TOP_DIRS = frozenset({".gow", ".git", ".kinetic"})

_PLAN_STEP_RE = re.compile(
    r"^\s*(?:[-*+]\s+\[(?P<chk>[ xX])\]\s+|(?:\d+[\.\)]|[-*+])\s+)(?P<text>.+?)\s*$"
)


def _extract_patch_paths(patch_text: str) -> list[str]:
    """Extract unique target file paths referenced in a unified diff patch."""
    paths: list[str] = []
    seen: set[str] = set()
    for raw_line in (patch_text or "").splitlines():
        cand = ""
        if raw_line.startswith("+++ "):
            cand = raw_line[4:].split("\t", 1)[0].strip()
        elif raw_line.startswith("--- "):
            cand = raw_line[4:].split("\t", 1)[0].strip()
        if not cand or cand == "/dev/null":
            continue
        if cand.startswith(("a/", "b/")):
            cand = cand[2:]
        cand = cand.strip().strip('"')
        if cand and cand not in seen:
            seen.add(cand)
            paths.append(cand)
    return paths


def _is_protected_workspace_path(raw_path: str) -> bool:
    norm = (raw_path or "").strip().replace("\\", "/")
    if not norm:
        return False
    parts = [p for p in Path(norm).parts if p not in ("", ".")]
    if not parts:
        return False
    return parts[0] in _PROTECTED_TOP_DIRS or any(p in _PROTECTED_TOP_DIRS for p in parts)


def _touches_protected_path(tool_name: str, tool_input: dict[str, Any]) -> str | None:
    """Return offending path if an agent tool targets ``.gow``, ``.git``, or ``.kinetic``."""
    if tool_name in ("file_editor", "write_file", "glob", "grep", "lsp"):
        for key in ("path", "file_path", "target_file", "directory", "pattern", "glob"):
            val = str(tool_input.get(key) or "").strip()
            if val and _is_protected_workspace_path(val):
                return val
    if tool_name == "apply_patch":
        for p in _extract_patch_paths(str(tool_input.get("patch") or "")):
            if _is_protected_workspace_path(p):
                return p
    return None


def classify_tool_risk(tool_name: str, tool_input: dict[str, Any]) -> tuple[str, str]:
    """Classify a tool invocation into ``(level, reason)`` where level is low/medium/high."""
    if tool_name == "run_shell":
        cmd = str(tool_input.get("command") or "")
        for pat, desc in _HIGH_RISK_SHELL_PATTERNS:
            if pat.search(cmd):
                return "high", desc
        return "medium", "Shell command execution"

    if tool_name == "file_editor":
        action = str(tool_input.get("action") or "view").lower()
        path = str(tool_input.get("path") or "").lower()
        if action == "view":
            return "low", "Read-only file view"
        if any(tok in path for tok in _SENSITIVE_PATH_TOKENS):
            return "high", f"Editing sensitive file ({path})"
        return "medium", "Workspace file modification"

    if tool_name == "apply_patch":
        patch = str(tool_input.get("patch") or "").lower()
        if any(tok in patch for tok in _SENSITIVE_PATH_TOKENS):
            return "high", "Patch touches sensitive file"
        return "medium", "Unified diff patch application"

    if tool_name == "git":
        action = str(tool_input.get("action") or "").lower()
        if action in ("push", "reset") or tool_input.get("force"):
            return "high", f"Git {action or 'operation'} affects shared or committed history"
        if action in ("commit", "checkout", "pull", "add", "branch"):
            return "medium", f"Git {action} operation"
        return "low", "Read-only git query"

    if tool_name in ("glob", "grep", "lsp"):
        return "low", "Read-only code search / intelligence"

    if tool_name == "web_fetch":
        return "low", "Read-only SSRF-guarded URL fetch"

    if tool_name == "browser_verify":
        action = str(tool_input.get("action") or "inspect").lower()
        if action in ("click", "fill"):
            return "medium", f"Browser interaction ({action})"
        return "low", "Headless browser visual inspection"

    if tool_name in ("delegate", "delegate_batch"):
        return "low", "Subagent delegation"

    if tool_name == "memory":
        action = str(tool_input.get("action") or "search").lower()
        if action in ("store", "clear"):
            return "medium", f"Memory {action} operation"
        return "low", "Read-only memory lookup"

    return "low", "Standard tool call"


def _tool_verb_and_target(tool_name: str, tool_input: dict[str, Any]) -> tuple[str, str]:
    if tool_name == "file_editor":
        action = str(tool_input.get("action") or "view")
        verb_map = {
            "view": "Read",
            "create": "Write",
            "str_replace": "Edit",
            "insert": "Insert",
            "undo_edit": "Undo",
        }
        return verb_map.get(action, "File"), str(tool_input.get("path") or ".")
    if tool_name == "apply_patch":
        return "Patch", "unified diff"
    if tool_name == "grep":
        return "Grep", str(tool_input.get("pattern") or "")
    if tool_name == "glob":
        return "Glob", str(tool_input.get("pattern") or "*")
    if tool_name == "lsp":
        act = str(tool_input.get("action") or "query")
        tgt = str(tool_input.get("path") or tool_input.get("symbol") or "workspace")
        return f"LSP {act}", tgt
    if tool_name == "browser_verify":
        act = str(tool_input.get("action") or "inspect")
        return f"Browser {act}", str(tool_input.get("url") or "")
    if tool_name == "run_shell":
        return "Shell", str(tool_input.get("command") or "")
    if tool_name == "git":
        return f"Git {tool_input.get('action', '')}".strip(), str(
            tool_input.get("branch") or tool_input.get("message") or "workspace"
        )
    if tool_name == "delegate":
        return "Delegate", f"@{tool_input.get('subagent_name', 'subagent')}"
    if tool_name == "delegate_batch":
        tasks_val = tool_input.get("tasks") or []
        return "Delegate Batch", f"{len(tasks_val)} tasks"
    if tool_name == "web_fetch":
        return "Fetch", str(tool_input.get("url") or "")
    if tool_name == "memory":
        action = str(tool_input.get("action") or "search")
        return f"Memory {action}", str(tool_input.get("query") or tool_input.get("text") or "")[:60]
    return tool_name, json.dumps(tool_input, ensure_ascii=False)[:80]


def extract_plan_steps(markdown_text: str, *, max_steps: int = 20) -> list[dict[str, Any]]:
    """Parse numbered or checklist steps from a Plan-mode markdown response."""
    steps: list[dict[str, Any]] = []
    in_fence = False
    for raw_line in (markdown_text or "").splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = _PLAN_STEP_RE.match(raw_line)
        if not m:
            continue
        label = m.group("text").strip()
        if len(label) < 3:
            continue
        chk = m.group("chk")
        is_checked = True if chk is None else (chk.lower() != "x")
        steps.append(
            {
                "id": f"st_{uuid.uuid4().hex[:8]}",
                "label": label[:240],
                "checked": is_checked,
                "status": "todo",
            }
        )
        if len(steps) >= max_steps:
            break
    return steps


class WebServerPermissionPolicy(PermissionPolicy):
    """Policy aligning Gow web UI mode, MCP scopes, security analyzer, and ask/auto policy."""

    def __init__(
        self,
        *,
        mode: str = "build",
        policy: str = "ask",
        allowed_tools: set[str] | frozenset[str] | None = None,
        mcp_tool_scopes: dict[str, str] | None = None,
        security_analyzer: str = "llm_risk",
    ) -> None:
        self.mode = mode
        self.policy = policy
        self.allowed_tools = frozenset(allowed_tools or ())
        self.mcp_tool_scopes: dict[str, str] = dict(mcp_tool_scopes or {})
        self.security_analyzer = (security_analyzer or "llm_risk").strip().lower()

    def check(self, tool_name: str, tool_input: dict[str, Any]) -> PermissionDecision:
        if tool_name not in self.allowed_tools:
            return PermissionDecision(
                allowed=False,
                reason=f"tool {tool_name!r} is not enabled in {self.mode!r} mode",
            )

        protected_hit = _touches_protected_path(tool_name, tool_input)
        if protected_hit is not None:
            return PermissionDecision(
                allowed=False,
                reason=f"access to protected path {protected_hit!r} (.gow/.git/.kinetic) is denied",
            )

        mcp_scope = self.mcp_tool_scopes.get(tool_name)
        if mcp_scope is not None:
            is_read_only = mcp_scope.lower() == "read_only"
            if self.mode in ("plan", "review") and not is_read_only:
                return PermissionDecision(
                    allowed=False,
                    reason=f"MCP tool {tool_name!r} (scope={mcp_scope!r}) is disabled in {self.mode!r} mode",
                )
            if self.policy == "auto" or is_read_only:
                if self.security_analyzer == "strict" and not is_read_only:
                    return PermissionDecision(
                        allowed=True,
                        reason=f"Strict security analyzer requires confirmation for MCP {tool_name!r}",
                        requires_confirmation=True,
                    )
                return PermissionDecision(allowed=True, reason=f"MCP tool allowed (scope={mcp_scope})")
            return PermissionDecision(
                allowed=True,
                reason=f"MCP tool {tool_name!r} (scope={mcp_scope}) requires user confirmation",
                requires_confirmation=True,
            )

        if self.mode in ("plan", "review"):
            if tool_name == "file_editor" and tool_input.get("action") != "view":
                return PermissionDecision(
                    allowed=False,
                    reason=f"file edits are disabled in {self.mode!r} mode",
                )
            if tool_name == "git" and tool_input.get("action") in MUTATING_GIT_ACTIONS:
                return PermissionDecision(
                    allowed=False,
                    reason=f"mutating git action is disabled in {self.mode!r} mode",
                )
            if tool_name == "memory" and tool_input.get("action") in ("store", "clear"):
                return PermissionDecision(
                    allowed=False,
                    reason=f"memory writes are disabled in {self.mode!r} mode",
                )
            if tool_name == "browser_verify" and str(tool_input.get("action") or "inspect").lower() != "inspect":
                return PermissionDecision(
                    allowed=False,
                    reason=f"mutating browser action is disabled in {self.mode!r} mode",
                )

        risk_level, risk_reason = classify_tool_risk(tool_name, tool_input)
        if self.security_analyzer in ("llm_risk", "strict") and risk_level == "high":
            return PermissionDecision(
                allowed=True,
                reason=f"High risk operation requires confirmation: {risk_reason}",
                requires_confirmation=True,
            )
        if self.security_analyzer == "strict":
            if (
                tool_name == "file_editor"
                and str(tool_input.get("action") or "view").lower() != "view"
                and any(
                    tok in str(tool_input.get("path") or "").lower()
                    for tok in _SENSITIVE_PATH_TOKENS
                )
            ):
                return PermissionDecision(
                    allowed=True,
                    reason=f"Strict security analyzer requires confirmation: {risk_reason}",
                    requires_confirmation=True,
                )
            if tool_name == "git" and str(tool_input.get("action") or "").lower() in (
                "commit",
                "push",
                "checkout",
            ):
                return PermissionDecision(
                    allowed=True,
                    reason=f"Strict security analyzer requires confirmation: {risk_reason}",
                    requires_confirmation=True,
                )

        if self.policy == "auto":
            return PermissionDecision(allowed=True, reason="auto-allow policy")

        # Safe ("ask") mode: ask confirmation before shell execution or mutating git ops
        if tool_name == "run_shell":
            return PermissionDecision(
                allowed=True,
                reason="shell execution requires user confirmation",
                requires_confirmation=True,
            )
        if tool_name == "git" and tool_input.get("action") in ("commit", "push", "checkout", "pull"):
            return PermissionDecision(
                allowed=True,
                reason=f"git {tool_input.get('action')} requires user confirmation",
                requires_confirmation=True,
            )
        return PermissionDecision(allowed=True, reason="allowed by workspace policy")
