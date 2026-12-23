"""Starter Telegram bot wrapping Kinetic Agent + Subagent (DelegateTool).

Cài đặt:
    pip install -e ".[all]"

Biến môi trường cần đặt:
    TELEGRAM_BOT_TOKEN=...     # token từ @BotFather
    ALLOWED_USER_ID=123456789  # Telegram user ID của bạn (chỉ user này được dùng bot)
    LLM_MODEL=gpt-4o-mini      # hoặc gemini/gemini-2.5-flash, deepseek/deepseek-chat...
    LLM_API_KEY=...            # API key tương ứng
    LLM_API_BASE=              # tùy chọn nếu dùng OpenAI-compatible endpoint riêng
"""

from __future__ import annotations

import asyncio
import os
from typing import Dict

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from kinetic_sdk.agent.agent import Agent
from kinetic_sdk.conversation.state import ConversationState
from kinetic_sdk.llm.client import LiteLLMClient
from kinetic_sdk.security.policy import AllowListPolicy
from kinetic_sdk.subagent import DELEGATE_TOOL_NAME, DelegateTool, SubagentSpec

TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
ALLOWED_USER_ID = int(os.environ["ALLOWED_USER_ID"])
LLM_MODEL = os.environ.get("LLM_MODEL", "gpt-4o-mini")
LLM_API_KEY = os.environ["LLM_API_KEY"]
LLM_API_BASE = os.environ.get("LLM_API_BASE") or None

MAX_TG_LEN = 4096

# Khai báo các subagent (thêm/sửa thoải mái ở đây)
SUBAGENTS = [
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

# Lưu lịch sử hội thoại riêng theo từng chat_id
CHAT_STATES: Dict[int, ConversationState] = {}


def build_agent(state: ConversationState) -> Agent:
    llm = LiteLLMClient(
        model=LLM_MODEL,
        api_key=LLM_API_KEY,
        api_base=LLM_API_BASE,
    )
    delegate_tool = DelegateTool(subagents=SUBAGENTS)
    return Agent(
        llm=llm,
        tools=[delegate_tool],
        state=state,
        permission_policy=AllowListPolicy(always_allow=[DELEGATE_TOOL_NAME]),
    )


def get_state(chat_id: int) -> ConversationState:
    if chat_id not in CHAT_STATES:
        CHAT_STATES[chat_id] = ConversationState()
    return CHAT_STATES[chat_id]


def split_message(text: str, limit: int = MAX_TG_LEN) -> list[str]:
    text = text or "(trống)"
    return [text[i : i + limit] for i in range(0, len(text), limit)]


def is_allowed(update: Update) -> bool:
    return bool(update.effective_user and update.effective_user.id == ALLOWED_USER_ID)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return
    await update.message.reply_text("Bot Kinetic Agent + Subagent sẵn sàng. Gõ /reset để xóa phiên chat.")


async def cmd_reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return
    chat_id = update.effective_chat.id
    CHAT_STATES[chat_id] = ConversationState()
    await update.message.reply_text("Đã reset phiên chat.")


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update) or not update.message or not update.message.text:
        return

    chat_id = update.effective_chat.id
    user_text = update.message.text
    status_msg = await update.message.reply_text("Đang xử lý...")

    try:
        agent = build_agent(get_state(chat_id))
        result = await asyncio.to_thread(agent.run, user_text)
        output = getattr(result, "final_message", None) or str(result)
    except Exception as exc:
        output = f"Lỗi khi chạy agent: {exc}"

    chunks = split_message(output)
    await status_msg.edit_text(chunks[0])
    for chunk in chunks[1:]:
        await update.message.reply_text(chunk)


def main() -> None:
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("reset", cmd_reset))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
    app.run_polling()


if __name__ == "__main__":
    main()
