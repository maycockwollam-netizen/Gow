# Kinetic Agent + Subagent Core (đã tách gọn)

Bản tách từ repo `maycockwollam-netizen/Kinetic-Sdk-agents-`, chỉ giữ lại `agent`, `subagent` và đúng 21 subpackage phụ thuộc bắc cầu cần thiết (23/38 subpackage, 261 file Python, ~2 MB chưa nén). Đã bỏ `cli`, `server`, `browser`, `codemap`, `eval`, `testing`, `benchmarks`, `docs`, `tests`, `kpi_sdk`, `rust/`.

## 23 subpackage giữ lại
`agent`, `context`, `conversation`, `docker`, `event`, `files`, `git`, `hooks`, `llm`, `mcp`, `memory`, `observability`, `provider`, `replay`, `routing`, `secret`, `security`, `skills`, `subagent`, `tool`, `verify`, `web`, `workspace`.

## Cài đặt (Python thuần, không cần Rust/maturin)
```bash
pip install -e ".[all]"
```

Chỉ cần chạy lõi không dùng Telegram:
```bash
pip install -e ".[llm]"
```

## Chạy thử bot Telegram mẫu
```bash
export TELEGRAM_BOT_TOKEN="token_tu_botfather"
export ALLOWED_USER_ID="123456789"
export LLM_MODEL="gpt-4o-mini"
export LLM_API_KEY="api_key_cua_ban"
python bot_telegram.py
```

Muốn thêm/sửa subagent thì chỉnh list `SUBAGENTS` trong `bot_telegram.py` (mỗi con là một `SubagentSpec`).

## License
MIT — giữ nguyên file `LICENSE` từ repo gốc.
