"""Persistent JSON settings store for the Gow web server.

Stores UI preferences, LLM provider settings, subagent definitions, MCP server
records, integrations, and masked secret metadata under ``<state_dir>/settings.json``.
Sensitive values (API keys, secret values) are redacted on read so GET responses
never expose plaintext credentials, while preserving existing keys across saves.
"""

from __future__ import annotations

import copy
import json
import os
import threading
from pathlib import Path
from typing import Any

MASK_PREFIX = "••••••••"

DEFAULT_SETTINGS_BUNDLE: dict[str, Any] = {
    "model": "gpt-4o",
    "policy": "ask",
    "settings": {
        "theme": "neutral",
        "language": "vi",
        "sound": False,
        "gitName": "gow-dev",
        "gitEmail": "dev@gow.local",
        "titleModel": "auto",
        "providerMode": "preset",
        "presetProvider": "openai",
        "presetApiKey": "",
        "customName": "",
        "customModel": "",
        "baseUrl": "",
        "apiKey": "",
        "subagentsEnabled": True,
        "persistentMemory": True,
        "condenserEnabled": True,
        "condenserKind": "llm_summarizing",
        "condenserMaxSize": 240,
        "keepFirstEvents": 2,
        "securityAnalyzer": "llm_risk",
        "criticEnabled": False,
        "criticCommands": "pytest -q && ruff check .",
        "maxVerificationRetries": 2,
        "maxIterations": 20,
        "maxBudgetUsd": "2.00",
        "runtimeMode": "local",
        "worktreeBase": "main",
        "worktreePrefix": "gow/",
        "dockerCpu": "2",
        "dockerMem": "4g",
    },
    "subagents": [
        {
            "name": "researcher",
            "model": "gemini-2.5-flash",
            "description": "Phân tích, tổng hợp thông tin chi tiết và lập kế hoạch.",
            "prompt": (
                "Bạn là subagent chuyên phân tích và tổng hợp. "
                "Trả lời ngắn gọn, có cấu trúc."
            ),
            "enabled": True,
        },
        {
            "name": "coder",
            "model": "claude-3.7-sonnet",
            "description": "Viết code, sửa lỗi và giải thích kỹ thuật.",
            "prompt": (
                "Bạn là subagent chuyên lập trình. "
                "Đưa ra code sạch và chạy được."
            ),
            "enabled": True,
        },
    ],
    "secrets": [],
    "integrations": [
        {
            "id": "github",
            "name": "GitHub",
            "desc": "Repo, PR, Issues và tự động push commit.",
            "placeholder": "ghp_... (Personal Access Token)",
            "connected": False,
            "detail": "",
        },
        {
            "id": "gitlab",
            "name": "GitLab",
            "desc": "Đồng bộ merge request & pipeline CI/CD.",
            "placeholder": "glpat-...",
            "connected": False,
            "detail": "",
        },
        {
            "id": "telegram",
            "name": "Telegram Bot",
            "desc": "Điều khiển Gow qua bot_telegram.py.",
            "placeholder": "123456:ABC-DEF... (Bot Token)",
            "connected": False,
            "detail": "",
        },
        {
            "id": "slack",
            "name": "Slack",
            "desc": "Gửi cảnh báo & xác nhận tool từ channel.",
            "placeholder": "xoxb-... hoặc Webhook URL",
            "connected": False,
            "detail": "",
        },
        {
            "id": "discord",
            "name": "Discord",
            "desc": "Nhận thông báo session & TestGate.",
            "placeholder": "https://discord.com/api/webhooks/...",
            "connected": False,
            "detail": "",
        },
        {
            "id": "linear",
            "name": "Linear",
            "desc": "Đọc ticket, cập nhật trạng thái issue.",
            "placeholder": "lin_api_...",
            "connected": False,
            "detail": "",
        },
    ],
    "mcpServers": [
        {
            "name": "filesystem-local",
            "transport": "stdio",
            "endpoint": "npx @modelcontextprotocol/server-filesystem .",
            "scope": "read_only",
            "enabled": True,
        },
    ],
}

PROVIDER_ENV_KEYS: dict[str, tuple[str, ...]] = {
    "openai": ("OPENAI_API_KEY", "LLM_API_KEY"),
    "anthropic": ("ANTHROPIC_API_KEY", "LLM_API_KEY"),
    "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY", "LLM_API_KEY"),
    "deepseek": ("DEEPSEEK_API_KEY", "LLM_API_KEY"),
    "openrouter": ("OPENROUTER_API_KEY", "LLM_API_KEY"),
    "groq": ("GROQ_API_KEY", "LLM_API_KEY"),
    "mistral": ("MISTRAL_API_KEY", "LLM_API_KEY"),
    "perplexity": ("PERPLEXITYAI_API_KEY", "LLM_API_KEY"),
    "deepinfra": ("DEEPINFRA_API_KEY", "LLM_API_KEY"),
    "fireworks_ai": ("FIREWORKS_AI_API_KEY", "LLM_API_KEY"),
    "moonshot": ("MOONSHOT_API_KEY", "LLM_API_KEY"),
}

PROVIDER_MODEL_PREFIX: dict[str, str] = {
    "openai": "",
    "anthropic": "anthropic/",
    "gemini": "gemini/",
    "deepseek": "deepseek/",
    "openrouter": "openrouter/",
    "ollama": "ollama/",
    "groq": "groq/",
    "mistral": "mistral/",
}


def _mask_secret(value: str) -> str:
    if not value:
        return ""
    if value.startswith(MASK_PREFIX) or "••••" in value:
        return value
    if len(value) <= 6:
        return MASK_PREFIX
    return f"{value[:4]}{MASK_PREFIX}"


def _is_masked(value: str) -> bool:
    return bool(value) and ("••••" in value or value.startswith(MASK_PREFIX))


class SettingsStore:
    """Thread-safe JSON-backed store for server and UI settings."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self._data: dict[str, Any] = self._load()

    def _load(self) -> dict[str, Any]:
        base = copy.deepcopy(DEFAULT_SETTINGS_BUNDLE)
        if not self.path.is_file():
            # Pick up LLM_MODEL from environment if set on first run.
            env_model = os.environ.get("LLM_MODEL")
            if env_model:
                base["model"] = env_model
            return base
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return base
        if not isinstance(raw, dict):
            return base
        merged = copy.deepcopy(base)
        for key in ("model", "policy"):
            if isinstance(raw.get(key), str) and raw[key]:
                merged[key] = raw[key]
        if isinstance(raw.get("settings"), dict):
            merged["settings"].update(raw["settings"])
        for list_key in ("subagents", "secrets", "integrations", "mcpServers"):
            if isinstance(raw.get(list_key), list):
                merged[list_key] = copy.deepcopy(raw[list_key])
        return merged

    def _persist(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        tmp.replace(self.path)

    def get_raw(self) -> dict[str, Any]:
        """Return full unredacted settings copy for internal server use."""
        with self._lock:
            return copy.deepcopy(self._data)

    def get_public(self) -> dict[str, Any]:
        """Return settings safe to send to browsers (secrets redacted)."""
        with self._lock:
            data = copy.deepcopy(self._data)
        s = data["settings"]
        s["presetApiKey"] = _mask_secret(str(s.get("presetApiKey") or ""))
        s["apiKey"] = _mask_secret(str(s.get("apiKey") or ""))
        redacted_secrets = []
        for sec in data.get("secrets", []):
            if isinstance(sec, dict) and sec.get("name"):
                redacted_secrets.append(
                    {
                        "name": str(sec["name"]),
                        "value": _mask_secret(str(sec.get("value") or "")),
                    }
                )
        data["secrets"] = redacted_secrets
        return data

    def update(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Merge *payload* into the store, preserving masked credentials."""
        with self._lock:
            if isinstance(payload.get("model"), str) and payload["model"].strip():
                self._data["model"] = payload["model"].strip()
            if payload.get("policy") in ("ask", "auto"):
                self._data["policy"] = payload["policy"]

            incoming_settings = payload.get("settings")
            if isinstance(incoming_settings, dict):
                target = self._data["settings"]
                for k, v in incoming_settings.items():
                    if k in ("presetApiKey", "apiKey"):
                        s_val = str(v or "")
                        if _is_masked(s_val):
                            continue
                        target[k] = s_val
                    else:
                        target[k] = v

            if isinstance(payload.get("subagents"), list):
                cleaned_sa = []
                for sa in payload["subagents"]:
                    if not isinstance(sa, dict):
                        continue
                    name = str(sa.get("name") or "").strip().lstrip("@")
                    if not name:
                        continue
                    cleaned_sa.append(
                        {
                            "name": name,
                            "model": str(sa.get("model") or self._data["model"]).strip(),
                            "description": str(sa.get("description") or "").strip(),
                            "prompt": str(sa.get("prompt") or "").strip(),
                            "enabled": bool(sa.get("enabled", True)),
                        }
                    )
                self._data["subagents"] = cleaned_sa

            if isinstance(payload.get("secrets"), list):
                existing_by_name = {
                    str(item.get("name")): str(item.get("value") or "")
                    for item in self._data.get("secrets", [])
                    if isinstance(item, dict) and item.get("name")
                }
                cleaned_sec = []
                for sec in payload["secrets"]:
                    if not isinstance(sec, dict):
                        continue
                    name = str(sec.get("name") or "").strip()
                    if not name:
                        continue
                    val = str(sec.get("value") or "")
                    if _is_masked(val) and name in existing_by_name:
                        val = existing_by_name[name]
                    cleaned_sec.append({"name": name, "value": val})
                self._data["secrets"] = cleaned_sec

            if isinstance(payload.get("integrations"), list):
                cleaned_int = []
                for item in payload["integrations"]:
                    if not isinstance(item, dict) or not item.get("id"):
                        continue
                    cleaned_int.append(
                        {
                            "id": str(item["id"]),
                            "name": str(item.get("name") or item["id"]),
                            "desc": str(item.get("desc") or ""),
                            "placeholder": str(item.get("placeholder") or ""),
                            "connected": bool(item.get("connected", False)),
                            "detail": str(item.get("detail") or ""),
                        }
                    )
                self._data["integrations"] = cleaned_int

            if isinstance(payload.get("mcpServers"), list):
                cleaned_mcp = []
                for item in payload["mcpServers"]:
                    if not isinstance(item, dict) or not item.get("name"):
                        continue
                    cleaned_mcp.append(
                        {
                            "name": str(item["name"]).strip(),
                            "transport": str(item.get("transport") or "stdio").strip(),
                            "endpoint": str(item.get("endpoint") or "").strip(),
                            "scope": str(item.get("scope") or "read_only").strip(),
                            "enabled": bool(item.get("enabled", True)),
                        }
                    )
                self._data["mcpServers"] = cleaned_mcp

            self._persist()
        return self.get_public()

    def resolve_llm_config(
        self, model_override: str | None = None
    ) -> tuple[str, str | None, str | None]:
        """Resolve ``(litellm_model, api_key, api_base)`` from settings & env."""
        raw = self.get_raw()
        s = raw["settings"]
        secret_map = {
            str(sec["name"]): str(sec["value"])
            for sec in raw.get("secrets", [])
            if isinstance(sec, dict) and sec.get("name") and sec.get("value")
        }

        if s.get("providerMode") == "custom":
            model = (
                (model_override or "").strip()
                or str(s.get("customModel") or "").strip()
                or raw["model"]
            )
            api_base = str(s.get("baseUrl") or "").strip() or os.environ.get("LLM_API_BASE") or None
            api_key = (
                str(s.get("apiKey") or "").strip()
                or os.environ.get("LLM_API_KEY")
                or secret_map.get("LLM_API_KEY")
                or None
            )
            if api_base and "/" not in model:
                model = f"openai/{model}"
            return model, api_key, api_base

        provider = str(s.get("presetProvider") or "openai").strip()
        model = (model_override or "").strip() or raw["model"] or "gpt-4o"
        prefix = PROVIDER_MODEL_PREFIX.get(provider, "")
        if prefix and not model.startswith(prefix) and "/" not in model:
            model = f"{prefix}{model}"

        api_key = str(s.get("presetApiKey") or "").strip() or None
        if not api_key:
            for env_name in PROVIDER_ENV_KEYS.get(provider, ("LLM_API_KEY",)):
                candidate = os.environ.get(env_name) or secret_map.get(env_name)
                if candidate:
                    api_key = candidate
                    break
        api_base = os.environ.get("LLM_API_BASE") or None
        return model, api_key, api_base
