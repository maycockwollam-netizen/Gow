"""Telegram bot wrapping Kinetic Agent + DelegateTool, synced with .gow/settings.json.

Install:
    pip install -e ".[all]"

Environment variables (optional when already configured in .gow/settings.json):
    GOW_WORKSPACE=.            # workspace path shared with gow-server
    TELEGRAM_BOT_TOKEN=...     # token from @BotFather (or TELEGRAM_TOKEN secret)
    ALLOWED_USER_ID=123456789  # Telegram user ID permitted to use the bot
    LLM_MODEL=gpt-4o-mini      # overrides .gow/settings.json model
    LLM_API_KEY=...            # overrides .gow/settings.json API key
    LLM_API_BASE=...           # optional OpenAI-compatible base URL
"""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict

from kinetic_sdk import ConversationState
from kinetic_sdk.agent import Agent
from kinetic_sdk.files import FileTool, GlobTool, GrepTool
from kinetic_sdk.git import GitTool
from kinetic_sdk.llm import LiteLLMClient, LLMClient
from kinetic_sdk.memory import JsonFileMemory, MemoryTool
from kinetic_sdk.security import redact_secrets
from kinetic_sdk.server import SettingsStore, WebServerPermissionPolicy
from kinetic_sdk.subagent import DelegateTool, SubagentSpec
from kinetic_sdk.web import WebFetchTool
from kinetic_sdk.workspace import LocalWorkspace

MAX_TG_LEN = 4096

DEFAULT_SUBAGENTS: list[SubagentSpec] = [
    SubagentSpec(
        name="researcher",
        description="Phân tích, tổng hợp thông tin chi tiết và lập kế hoạch.",
        system_prompt=(
            "Bạn là subagent chuyên phân tích và tổng hợp. "
            "Hãy trả lời ngắn gọn, có cấu trúc, rõ ràng bằng tiếng Việt."
        ),
    ),
    SubagentSpec(
        name="coder",
        description="Viết code, sửa lỗi và giải thích kỹ thuật.",
        system_prompt=(
            "Bạn là subagent chuyên lập trình. "
            "Đưa ra code sạch, chạy được và giải thích ngắn gọn phần quan trọng."
        ),
    ),
]

# Conversation history and per-chat execution locks keyed by Telegram chat_id
CHAT_STATES: Dict[int, ConversationState] = {}
CHAT_LOCKS: Dict[int, asyncio.Lock] = {}


@dataclass
class BotConfig:
    """Resolved runtime configuration for the Telegram bot."""

    workspace_root: Path
    telegram_token: str
    allowed_user_id: int | None
    model: str
    api_key: str | None = None
    api_base: str | None = None
    subagents: list[SubagentSpec] = field(default_factory=lambda: list(DEFAULT_SUBAGENTS))
    persistent_memory: bool = True


def _strip_embedded_chat_id(raw_token: str) -> str:
    tok = (raw_token or "").strip()
    if "@" in tok:
        return tok.split("@", 1)[0].strip()
    return tok


def resolve_bot_config(workspace_root: Path | str | None = None) -> BotConfig:
    """Load Telegram bot config from env vars overlaid on ``.gow/settings.json``."""
    ws = Path(workspace_root or os.environ.get("GOW_WORKSPACE") or ".").expanduser().resolve()
    store = SettingsStore(ws / ".gow" / "settings.json")
    raw = store.get_raw()
    settings = raw.get("settings") or {}
    secrets = store.get_secret_map()

    tg_token = _strip_embedded_chat_id(
        os.environ.get("TELEGRAM_BOT_TOKEN") or secrets.get("TELEGRAM_TOKEN") or ""
    )

    allowed_raw = (os.environ.get("ALLOWED_USER_ID") or "").strip()
    allowed_uid: int | None = None
    if allowed_raw:
        try:
            allowed_uid = int(allowed_raw)
        except ValueError:
            allowed_uid = None

    resolved_model, resolved_key, resolved_base = store.resolve_llm_config()
    model = (os.environ.get("LLM_MODEL") or resolved_model or "gpt-4o-mini").strip()
    api_key = os.environ.get("LLM_API_KEY") or resolved_key
    api_base = os.environ.get("LLM_API_BASE") or resolved_base or None

    specs: list[SubagentSpec] = []
    for sa in raw.get("subagents") or []:
        if isinstance(sa, dict) and sa.get("enabled", True) and sa.get("name"):
            specs.append(
                SubagentSpec(
                    name=str(sa["name"]),
                    description=str(sa.get("description") or f"Subagent {sa['name']}"),
                    system_prompt=str(sa.get("prompt") or f"You are {sa['name']}."),
                    model=str(sa.get("model") or "").strip() or None,
                )
            )
    if not specs:
        specs = list(DEFAULT_SUBAGENTS)

    return BotConfig(
        workspace_root=ws,
        telegram_token=tg_token,
        allowed_user_id=allowed_uid,
        model=model,
        api_key=api_key,
        api_base=api_base,
        subagents=specs,
        persistent_memory=bool(settings.get("persistentMemory", True)),
    )


def build_agent(
    state: ConversationState,
    config: BotConfig | None = None,
    *,
    llm: LLMClient | None = None,
) -> Agent:
    """Construct a workspace-aware sync Agent with DelegateTool bound."""
    cfg = config or resolve_bot_config()
    client: LLMClient = (
        llm
        if llm is not None
        else LiteLLMClient(
            model=cfg.model,
            api_key=cfg.api_key,
            api_base=cfg.api_base,
        )
    )
    ws = LocalWorkspace(cfg.workspace_root)
    tools: list[Any] = [
        FileTool(ws),
        GlobTool(ws),
        GrepTool(ws),
        GitTool(workdir=ws.root_path),
        WebFetchTool(),
    ]
    if cfg.persistent_memory:
        mem_path = cfg.workspace_root / ".gow" / "memory.json"
        mem_path.parent.mkdir(parents=True, exist_ok=True)
        tools.append(MemoryTool(JsonFileMemory(mem_path)))

    delegate_tool = DelegateTool(subagents=cfg.subagents)
    tools.append(delegate_tool)

    agent = Agent(
        llm=client,
        tools=tools,
        state=state,
        permission_policy=WebServerPermissionPolicy(
            mode="build",
            policy="auto",
            allowed_tools={t.name for t in tools},
            security_analyzer="llm_risk",
        ),
    )
    delegate_tool.bind(agent)
    return agent


def get_state(chat_id: int) -> ConversationState:
    if chat_id not in CHAT_STATES:
        CHAT_STATES[chat_id] = ConversationState()
    return CHAT_STATES[chat_id]


def get_chat_lock(chat_id: int) -> asyncio.Lock:
    lock = CHAT_LOCKS.get(chat_id)
    if lock is None:
        lock = asyncio.Lock()
        CHAT_LOCKS[chat_id] = lock
    return lock


def split_message(text: str, limit: int = MAX_TG_LEN) -> list[str]:
    text = text or "(trống)"
    return [text[i : i + limit] for i in range(0, len(text), limit)]


def main() -> None:
    from telegram import Update
    from telegram.ext import (
        Application,
        CommandHandler,
        ContextTypes,
        MessageHandler,
        filters,
    )

    cfg = resolve_bot_config()
    if not cfg.telegram_token:
        raise SystemExit(
            "Missing TELEGRAM_BOT_TOKEN (set env var or save TELEGRAM_TOKEN in .gow/settings.json)"
        )
    if cfg.allowed_user_id is None:
        raise SystemExit("Missing ALLOWED_USER_ID env var (fail-closed)")

    allowed_uid = cfg.allowed_user_id

    def is_allowed(update: Update) -> bool:
        return bool(update.effective_user and update.effective_user.id == allowed_uid)

    async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_allowed(update) or not update.message:
            return
        await update.message.reply_text(
            f"Gow Bot sẵn sàng (workspace: {cfg.workspace_root.name}, model: {cfg.model}).\n"
            "Lệnh: /status, /reset"
        )

    async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_allowed(update) or not update.message:
            return
        sub_names = ", ".join(s.name for s in cfg.subagents) or "(none)"
        await update.message.reply_text(
            f"Workspace: {cfg.workspace_root}\n"
            f"Model: {cfg.model}\n"
            f"Subagents: {sub_names}\n"
            f"Memory: {'enabled' if cfg.persistent_memory else 'disabled'}"
        )

    async def cmd_reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_allowed(update) or not update.effective_chat or not update.message:
            return
        async with get_chat_lock(update.effective_chat.id):
            CHAT_STATES[update.effective_chat.id] = ConversationState()
        await update.message.reply_text("Đã reset phiên chat.")

    async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_allowed(update) or not update.message or not update.message.text or not update.effective_chat:
            return
        chat_id = update.effective_chat.id
        user_text = update.message.text
        status_msg = await update.message.reply_text("Đang xử lý...")

        async with get_chat_lock(chat_id):
            try:
                agent = build_agent(get_state(chat_id), cfg)
                result = await asyncio.to_thread(agent.run, user_text)
                output = getattr(result, "final_message", None) or str(result)
            except Exception as exc:  # noqa: BLE001
                output = f"Lỗi khi chạy agent: {exc}"

        output = redact_secrets(output)
        chunks = split_message(output)
        await status_msg.edit_text(chunks[0])
        for chunk in chunks[1:]:
            await update.message.reply_text(chunk)

    app = Application.builder().token(cfg.telegram_token).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("reset", cmd_reset))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
    app.run_polling()


if __name__ == "__main__":
    main()
