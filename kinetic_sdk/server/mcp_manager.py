"""MCP server integration for the Gow web server.

Converts MCP server entries saved in ``SettingsStore`` into real
:class:`MCPServerConfig` instances, loads their tools through
:class:`MCPServerRegistry` (fail-soft so one broken server never blocks a run),
and tracks per-tool scope metadata so :class:`WebServerPermissionPolicy` can
enforce read-only / confirmation rules.
"""

from __future__ import annotations

import ipaddress
import logging
import shlex
from typing import Any
from urllib.parse import urlparse

from kinetic_sdk.mcp import MCPServerConfig, MCPServerRegistry
from kinetic_sdk.secret import (
    DictSecretProvider,
    EnvSecretProvider,
    SecretProvider,
    SecretRegistry,
)
from kinetic_sdk.tool import Tool

logger = logging.getLogger(__name__)

_BLOCKED_METADATA_HOSTS = frozenset(
    {
        "metadata.google.internal",
        "metadata.goog",
        "metadata",
        "instance-data",
        "169.254.169.254",
        "100.100.100.200",
        "fd00:ec2::254",
    }
)


def validate_remote_http_url(
    url: str,
    *,
    block_private_ips: bool = False,
) -> str | None:
    """Return an error reason if *url* is an unsafe SSRF target, else ``None``."""
    raw = (url or "").strip()
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https"):
        return f"Unsupported URL scheme: {parsed.scheme or 'none'}"
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        return "URL is missing a hostname"
    if host in _BLOCKED_METADATA_HOSTS:
        return f"Blocked cloud metadata host: {host}"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None:
        if ip.is_link_local or ip.is_unspecified or ip.is_multicast:
            return f"Blocked link-local or unspecified IP address: {host}"
        if block_private_ips and (ip.is_private or ip.is_loopback or ip.is_reserved):
            return f"Blocked private/loopback IP address: {host}"
    elif block_private_ips and host in ("localhost", "localhost.localdomain"):
        return f"Blocked loopback host: {host}"
    return None


def _build_secret_registry(secret_map: dict[str, str] | None = None) -> SecretRegistry:
    providers: list[SecretProvider] = []
    if secret_map:
        providers.append(DictSecretProvider(secret_map))
    providers.append(EnvSecretProvider())
    return SecretRegistry(providers)


def build_mcp_config(
    entry: dict[str, Any],
    secrets: SecretRegistry,
    *,
    allow_stdio: bool = True,
    block_private_urls: bool = False,
) -> MCPServerConfig | None:
    """Convert one UI MCP server dict into an :class:`MCPServerConfig`.

    Returns ``None`` when the server is disabled, blocked, disallowed by
    ``allow_stdio`` / SSRF checks, or missing an endpoint command/URL.
    """
    if not isinstance(entry, dict):
        return None
    if not entry.get("enabled", True):
        return None
    scope = str(entry.get("scope") or "read_only").strip().lower()
    if scope == "blocked":
        return None
    endpoint = str(entry.get("endpoint") or "").strip()
    if not endpoint or endpoint.startswith("("):
        return None
    transport = str(entry.get("transport") or "stdio").strip().lower()

    if transport == "stdio":
        if not allow_stdio:
            return None
        try:
            parts = shlex.split(endpoint)
        except ValueError:
            return None
        if not parts:
            return None
        env_map: dict[str, Any] = {}
        raw_env = entry.get("env")
        if isinstance(raw_env, dict):
            for k, v in raw_env.items():
                if isinstance(k, str) and k.strip():
                    env_map[k.strip()] = str(v)
        # Forward secrets referenced by name if configured in entry["secretKeys"]
        secret_keys = entry.get("secretKeys")
        if isinstance(secret_keys, list):
            for key in secret_keys:
                if isinstance(key, str) and key.strip():
                    resolved = secrets.resolve(key.strip())
                    if resolved is not None:
                        env_map[key.strip()] = resolved
        return MCPServerConfig.stdio(
            command=parts[0],
            args=parts[1:],
            env=env_map or None,
            init_timeout=5.0,
            request_timeout=20.0,
        )

    if transport in ("sse", "http"):
        if validate_remote_http_url(endpoint, block_private_ips=block_private_urls) is not None:
            return None
        return MCPServerConfig.sse(
            url=endpoint,
            init_timeout=5.0,
            request_timeout=20.0,
        )

    return None


class MCPManager:
    """Connects configured MCP servers per run or for connectivity tests."""

    def load_tools_for_run(
        self,
        mcp_entries: list[dict[str, Any]],
        secret_map: dict[str, str] | None = None,
        *,
        allow_stdio: bool = True,
        block_private_urls: bool = False,
    ) -> tuple[MCPServerRegistry, list[Tool], dict[str, str], list[dict[str, Any]]]:
        """Connect all enabled MCP servers and return wrapped Kinetic tools.

        Returns ``(registry, tools, tool_scopes, status_reports)``. Callers
        must call ``registry.close_all()`` in a ``finally`` block.
        """
        secrets = _build_secret_registry(secret_map)
        registry = MCPServerRegistry(secrets=secrets)
        loaded_tools: list[Tool] = []
        tool_scopes: dict[str, str] = {}
        reports: list[dict[str, Any]] = []

        for entry in mcp_entries:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name") or "").strip()
            if not name:
                continue
            if not entry.get("enabled", True):
                continue
            scope = str(entry.get("scope") or "read_only").strip().lower()
            cfg = build_mcp_config(
                entry,
                secrets,
                allow_stdio=allow_stdio,
                block_private_urls=block_private_urls,
            )
            if cfg is None:
                reports.append(
                    {
                        "name": name,
                        "ok": False,
                        "skipped": True,
                        "error": "blocked, disallowed by server policy, or invalid endpoint",
                        "tools": [],
                    }
                )
                continue
            try:
                registry.register(name, cfg)
                server_tools = registry.get_tools_as_kinetic_tools(name)
                loaded_tools.extend(server_tools)
                for tool in server_tools:
                    tool_scopes[tool.name] = scope
                reports.append(
                    {
                        "name": name,
                        "ok": True,
                        "tools": [t.name for t in server_tools],
                        "count": len(server_tools),
                    }
                )
            except Exception as exc:  # noqa: BLE001 - fail-soft per MCP server
                logger.warning("Failed to connect MCP server %r: %s", name, exc)
                registry.close(name)
                reports.append(
                    {
                        "name": name,
                        "ok": False,
                        "error": f"{type(exc).__name__}: {exc}",
                        "tools": [],
                    }
                )

        return registry, loaded_tools, tool_scopes, reports

    def test_server(
        self,
        entry: dict[str, Any],
        secret_map: dict[str, str] | None = None,
        *,
        allow_stdio: bool = True,
        block_private_urls: bool = False,
    ) -> dict[str, Any]:
        """Attempt handshake + ``tools/list`` for one MCP server entry."""
        name = str(entry.get("name") or "mcp").strip() or "mcp"
        transport = str(entry.get("transport") or "stdio").strip().lower()
        if transport == "stdio" and not allow_stdio:
            return {
                "ok": False,
                "name": name,
                "error": "stdio MCP servers are disabled when --disable-terminal is active.",
                "tools": [],
                "count": 0,
            }
        if transport in ("sse", "http"):
            url_err = validate_remote_http_url(
                str(entry.get("endpoint") or ""),
                block_private_ips=block_private_urls,
            )
            if url_err is not None:
                return {
                    "ok": False,
                    "name": name,
                    "error": url_err,
                    "tools": [],
                    "count": 0,
                }
        # Force enabled=True during an explicit connectivity test
        test_entry = {**entry, "enabled": True}
        secrets = _build_secret_registry(secret_map)
        cfg = build_mcp_config(
            test_entry,
            secrets,
            allow_stdio=allow_stdio,
            block_private_urls=block_private_urls,
        )
        if cfg is None:
            return {
                "ok": False,
                "name": name,
                "error": "Cấu hình không hợp lệ, thiếu lệnh/URL hoặc đang bị chặn (blocked).",
                "tools": [],
                "count": 0,
            }
        registry = MCPServerRegistry(secrets=secrets)
        try:
            registry.register(name, cfg)
            tools = registry.get_tools_as_kinetic_tools(name)
            tool_names = [t.name for t in tools]
            return {
                "ok": True,
                "name": name,
                "tools": tool_names,
                "count": len(tool_names),
            }
        except Exception as exc:  # noqa: BLE001 - surfaced as test error JSON
            return {
                "ok": False,
                "name": name,
                "error": f"{type(exc).__name__}: {exc}",
                "tools": [],
                "count": 0,
            }
        finally:
            registry.close_all()


__all__ = ["MCPManager", "build_mcp_config", "validate_remote_http_url"]
