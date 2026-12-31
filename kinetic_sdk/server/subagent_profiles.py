"""Subagent profile loading and tool-allowlist parsing for Gow Server.

Extracted from ``session_manager.py`` to keep workspace profile discovery
(``.gow/agents/*.md`` merged with user Settings presets) cleanly decoupled.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from kinetic_sdk.subagent import SubagentSpec, load_subagent_specs

logger = logging.getLogger(__name__)


def parse_tools_allowlist(raw_tools: Any) -> tuple[str, ...]:
    """Normalize a comma-separated string or sequence of tool names into a tuple."""
    if isinstance(raw_tools, str):
        return tuple(t.strip() for t in raw_tools.split(",") if t.strip())
    if isinstance(raw_tools, (list, tuple, set)):
        return tuple(str(t).strip() for t in raw_tools if str(t).strip())
    return ()


def load_merged_subagent_specs(
    raw_bundle: dict[str, Any], workspace_root: Path
) -> list[SubagentSpec]:
    """Merge Settings subagents with repo-defined ``.gow/agents/*.md`` profiles."""
    by_name: dict[str, SubagentSpec] = {}
    agents_dir = workspace_root / ".gow" / "agents"
    if agents_dir.is_dir():
        try:
            for name, spec in load_subagent_specs(agents_dir).items():
                by_name[name] = spec
        except Exception as exc:  # noqa: BLE001 - best-effort repo agent load
            logger.warning("Failed to load .gow/agents profiles: %s", exc)
    for sa in raw_bundle.get("subagents", []):
        if not isinstance(sa, dict) or not sa.get("name"):
            continue
        name = str(sa["name"]).strip()
        if not sa.get("enabled", True):
            by_name.pop(name, None)
            continue
        try:
            by_name[name] = SubagentSpec(
                name=name,
                description=str(sa.get("description") or f"Subagent {name}"),
                system_prompt=str(sa.get("prompt") or f"You are {name}."),
                model=str(sa.get("model") or "").strip() or None,
                tools=parse_tools_allowlist(sa.get("tools")),
            )
        except Exception as exc:  # noqa: BLE001 - skip malformed user entry
            logger.warning("Skipping invalid subagent %r: %s", name, exc)
    return list(by_name.values())


def serialize_subagent_profiles(
    raw_bundle: dict[str, Any], workspace_root: Path
) -> list[dict[str, Any]]:
    """Return UI/API-friendly merged subagent profiles with source attribution."""
    repo_names: set[str] = set()
    agents_dir = workspace_root / ".gow" / "agents"
    if agents_dir.is_dir():
        try:
            repo_names = set(load_subagent_specs(agents_dir).keys())
        except Exception:  # noqa: BLE001
            repo_names = set()
    settings_names = {
        str(sa.get("name") or "").strip()
        for sa in raw_bundle.get("subagents", [])
        if isinstance(sa, dict)
    }
    specs = load_merged_subagent_specs(raw_bundle, workspace_root)
    return [
        {
            "name": sp.name,
            "model": sp.model or "",
            "description": sp.description,
            "prompt": sp.system_prompt,
            "tools": list(sp.tools),
            "source": (
                "repo"
                if sp.name in repo_names and sp.name not in settings_names
                else "settings"
            ),
            "enabled": True,
        }
        for sp in specs
    ]
