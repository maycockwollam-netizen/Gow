"""Repo-defined lifecycle hooks (``.gow/hooks.json``) for Gow Server & CLI.

Lets any repository declare Claude-Code-style lifecycle shell hooks in
``<workspace>/.gow/hooks.json`` without modifying Python code::

    {
      "hooks": [
        {
          "id": "format-py",
          "event": "PostToolUse",
          "matcher": "file_editor|apply_patch",
          "fileGlob": "*.py",
          "command": "ruff format \"$GOW_FILE_PATH\"",
          "timeoutSeconds": 15,
          "blockOnNonZero": false,
          "enabled": true
        }
      ]
    }

Supported events:
* ``PreToolUse`` -> :attr:`HookPoint.BEFORE_TOOL_CALL` (exit code != 0 blocks the tool call when ``blockOnNonZero`` is true)
* ``PostToolUse`` -> :attr:`HookPoint.AFTER_TOOL_CALL`
* ``OnTurnEnd`` -> :attr:`HookPoint.AFTER_RUN`
"""

from __future__ import annotations

import asyncio
import fnmatch
import json
import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from kinetic_sdk.hooks import HookContext, HookPoint, HookRegistry, HookResult
from kinetic_sdk.security import redact_secrets

logger = logging.getLogger(__name__)

VALID_HOOK_EVENTS = ("PreToolUse", "PostToolUse", "OnTurnEnd")

_EVENT_TO_POINT: dict[str, HookPoint] = {
    "PreToolUse": HookPoint.BEFORE_TOOL_CALL,
    "PostToolUse": HookPoint.AFTER_TOOL_CALL,
    "OnTurnEnd": HookPoint.AFTER_RUN,
}


@dataclass(frozen=True)
class RepoHookSpec:
    """One declarative shell hook loaded from ``.gow/hooks.json``."""

    id: str
    event: str
    command: str
    matcher: str = "*"
    file_glob: str = ""
    timeout_seconds: float = 20.0
    block_on_non_zero: bool = True
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "event": self.event,
            "matcher": self.matcher,
            "fileGlob": self.file_glob,
            "command": self.command,
            "timeoutSeconds": self.timeout_seconds,
            "blockOnNonZero": self.block_on_non_zero,
            "enabled": self.enabled,
        }


def hooks_file_path(workspace_root: Path) -> Path:
    """Return canonical ``.gow/hooks.json`` path for *workspace_root*."""
    return workspace_root / ".gow" / "hooks.json"


def load_repo_hooks(workspace_root: Path) -> list[RepoHookSpec]:
    """Load and validate hooks from ``<workspace>/.gow/hooks.json`` (fail-soft)."""
    path = hooks_file_path(workspace_root)
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Failed to parse %s: %s", path, exc)
        return []

    entries: list[Any]
    if isinstance(raw, list):
        entries = raw
    elif isinstance(raw, dict):
        entries = raw.get("hooks", [])
        if not isinstance(entries, list):
            return []
    else:
        return []

    specs: list[RepoHookSpec] = []
    for idx, item in enumerate(entries):
        if not isinstance(item, dict):
            continue
        event = str(item.get("event") or "").strip()
        command = str(item.get("command") or "").strip()
        if event not in _EVENT_TO_POINT or not command:
            continue
        hook_id = str(item.get("id") or f"hook-{idx + 1}").strip()[:64]
        matcher = str(item.get("matcher") or "*").strip() or "*"
        file_glob = str(item.get("fileGlob") or item.get("file_glob") or "").strip()
        try:
            timeout_s = max(1.0, min(120.0, float(item.get("timeoutSeconds", 20.0))))
        except (TypeError, ValueError):
            timeout_s = 20.0
        block_raw = item.get("blockOnNonZero", event == "PreToolUse")
        block = bool(block_raw)
        enabled = bool(item.get("enabled", True))
        specs.append(
            RepoHookSpec(
                id=hook_id,
                event=event,
                command=command,
                matcher=matcher,
                file_glob=file_glob,
                timeout_seconds=timeout_s,
                block_on_non_zero=block,
                enabled=enabled,
            )
        )
    return specs


def save_repo_hooks(workspace_root: Path, hooks_payload: list[dict[str, Any]]) -> list[RepoHookSpec]:
    """Validate and persist ``.gow/hooks.json`` atomically."""
    cleaned: list[dict[str, Any]] = []
    for idx, item in enumerate(hooks_payload):
        if not isinstance(item, dict):
            continue
        event = str(item.get("event") or "").strip()
        command = str(item.get("command") or "").strip()
        if event not in _EVENT_TO_POINT or not command:
            continue
        try:
            timeout_s = max(1.0, min(120.0, float(item.get("timeoutSeconds", 20.0))))
        except (TypeError, ValueError):
            timeout_s = 20.0
        cleaned.append(
            {
                "id": str(item.get("id") or f"hook-{idx + 1}").strip()[:64],
                "event": event,
                "matcher": str(item.get("matcher") or "*").strip() or "*",
                "fileGlob": str(item.get("fileGlob") or item.get("file_glob") or "").strip(),
                "command": command,
                "timeoutSeconds": timeout_s,
                "blockOnNonZero": bool(item.get("blockOnNonZero", event == "PreToolUse")),
                "enabled": bool(item.get("enabled", True)),
            }
        )
    path = hooks_file_path(workspace_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps({"hooks": cleaned}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, path)
    return load_repo_hooks(workspace_root)


def _extract_file_path(tool_input: dict[str, Any] | None) -> str:
    if not isinstance(tool_input, dict):
        return ""
    for key in ("path", "file_path", "target", "filename"):
        val = tool_input.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _matches_tool(matcher: str, tool_name: str) -> bool:
    if not matcher or matcher == "*":
        return True
    if not tool_name:
        return False
    # Support pipe-delimited names or globs/regexes (e.g. "file_editor|apply_patch")
    parts = [p.strip() for p in matcher.split("|") if p.strip()]
    for part in parts:
        if fnmatch.fnmatch(tool_name, part):
            return True
    try:
        return re.fullmatch(matcher, tool_name) is not None
    except re.error:
        return False


def _matches_file_glob(file_glob: str, file_path: str) -> bool:
    if not file_glob:
        return True
    if not file_path:
        return False
    norm = file_path.replace("\\", "/")
    base = norm.rsplit("/", 1)[-1]
    for pat in (p.strip() for p in file_glob.split(",") if p.strip()):
        if fnmatch.fnmatch(norm, pat) or fnmatch.fnmatch(base, pat):
            return True
    return False


async def _run_shell_hook(
    spec: RepoHookSpec,
    *,
    workspace_root: Path,
    env_extra: dict[str, str],
) -> tuple[int, str, str]:
    env = dict(os.environ)
    env.update(env_extra)
    proc = await asyncio.create_subprocess_shell(
        spec.command,
        cwd=str(workspace_root),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
    )
    try:
        stdout_b, stderr_b = await asyncio.wait_for(
            proc.communicate(), timeout=spec.timeout_seconds
        )
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        return 124, "", f"Hook '{spec.id}' timed out after {spec.timeout_seconds:.0f}s"
    rc = proc.returncode if proc.returncode is not None else 1
    out = redact_secrets(stdout_b.decode("utf-8", errors="replace").strip())[:2000]
    err = redact_secrets(stderr_b.decode("utf-8", errors="replace").strip())[:2000]
    return rc, out, err


def register_repo_hooks(
    registry: HookRegistry,
    workspace_root: Path,
    *,
    extra_env: dict[str, str] | None = None,
    on_event: Callable[[dict[str, Any]], None] | None = None,
) -> list[RepoHookSpec]:
    """Load enabled ``.gow/hooks.json`` hooks and attach them to *registry*."""
    specs = [s for s in load_repo_hooks(workspace_root) if s.enabled]
    if not specs:
        return []

    base_env = dict(extra_env or {})

    for spec in specs:
        point = _EVENT_TO_POINT[spec.event]

        def _make_handler(hook_spec: RepoHookSpec) -> Any:
            async def _handler(ctx: HookContext) -> HookResult | None:
                tool_name = str(ctx.tool_name or "")
                file_path = _extract_file_path(ctx.tool_input)
                if hook_spec.event in ("PreToolUse", "PostToolUse"):
                    if not _matches_tool(hook_spec.matcher, tool_name):
                        return None
                    if not _matches_file_glob(hook_spec.file_glob, file_path):
                        return None

                env_extra = {
                    **base_env,
                    "GOW_HOOK_ID": hook_spec.id,
                    "GOW_HOOK_EVENT": hook_spec.event,
                    "GOW_WORKSPACE": str(workspace_root),
                    "GOW_TOOL_NAME": tool_name,
                    "GOW_FILE_PATH": file_path,
                    "GOW_RUN_ID": str(ctx.run_id or ""),
                }
                if ctx.tool_input is not None:
                    try:
                        env_extra["GOW_TOOL_INPUT_JSON"] = json.dumps(
                            ctx.tool_input, ensure_ascii=False, default=str
                        )[:4000]
                    except TypeError:
                        pass

                rc, out, err = await _run_shell_hook(
                    hook_spec,
                    workspace_root=workspace_root,
                    env_extra=env_extra,
                )
                blocked = (
                    hook_spec.event == "PreToolUse"
                    and hook_spec.block_on_non_zero
                    and rc != 0
                )
                if on_event is not None:
                    try:
                        on_event(
                            {
                                "hookId": hook_spec.id,
                                "event": hook_spec.event,
                                "toolName": tool_name,
                                "filePath": file_path,
                                "returncode": rc,
                                "stdout": out,
                                "stderr": err,
                                "blocked": blocked,
                            }
                        )
                    except Exception:
                        pass
                if blocked:
                    return HookResult(should_continue=False)
                return HookResult(should_continue=True)

            return _handler

        registry.register(point, _make_handler(spec))

    return specs
