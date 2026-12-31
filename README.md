# Gow — AI Coding Agent & Kinetic Agent SDK

**Gow** là nền tảng AI Coding Agent hoàn chỉnh (Web UI + CLI + FastAPI/SSE Server + Telegram Bot) xây trên lõi **Kinetic Agent SDK** (sync + async loop, sub-agent delegation, MCP client/server, AST Repo-Map, LSP, Auto-Diagnostics, Time-Travel Checkpoints, TestGateVerifier, và lớp bảo mật chuyên sâu).

## Tính năng nổi bật

- **Lõi Kinetic Agent SDK (`kinetic_sdk/`)**: Vòng lặp sync (`Agent`) & async (`AsyncAgent`) dùng chung lõi hiệu ứng (`loop_steps.py`, ADR-0010), hỗ trợ subagent song song (`AsyncDelegateBatchTool`), bộ nhớ dài hạn (`JsonFileMemory`, `VectorMemory`), tóm tắt ngữ cảnh (`SummarizingContextManager`), `RunBudget`, `TestGateVerifier`, `Replay`, OpenTelemetry, và `SecretValue` / `redact_secrets`.
- **Web Workbench (`gow-server` + `web_ui/`)**:
  - **Token Streaming (SSE) & Prompt Caching**: Stream từng chữ mượt mà (cập nhật DOM tại chỗ), chèn cache breakpoint cho Anthropic/OpenAI/Gemini và hiển thị số token tiết kiệm (`cached`) ngay trên header.
  - **Interactive Plan Mode**: Chế độ `Plan` tự động trích xuất checklist có thể sửa, bật/tắt, thêm/xóa bước trực tiếp trên timeline rồi bấm **Execute Plan →** để chuyển sang `Build`.
  - **AST Repo-Map & Post-Edit Auto-Diagnostics**: Tự lập bản đồ cấu trúc mã nguồn (Python/TS/JS/Go/Rust) và tự chạy chẩn đoán sau mỗi lần sửa file (`file_editor` / `apply_patch`) để báo lỗi ngay lại cho LLM.
  - **Time-Travel Checkpoints (Rewind & Fork)**: Chụp snapshot workspace trước mỗi lượt chat (hỗ trợ Git tree SHA & non-Git fallback, bảo toàn `.gitignore`/`.env`) để quay ngược cả hội thoại lẫn mã nguồn hoặc rẽ nhánh session.
  - **Interactive PTY Terminal**: Terminal tương tác qua WebSocket + `xterm.js` đóng gói sẵn 100% offline.
  - **LSP Code Intelligence & Headless Browser Verifier**: `LSPTool` (`definition`, `references`, `hover`, `symbols`, `diagnostics` với AST fallback) và `BrowserVerifyTool` (Playwright + HTTP/HTML fallback có SSRF guard).
  - **Git & GitHub PR Workflow**: Xem diff, Stage/Unstage, Revert, tạo nhánh, Commit, Push, và tạo Pull Request kèm tùy chọn chạy `TestGateVerifier` ngay trên UI hoặc CLI.
  - **28 LLM Providers + Runtime Isolation**: Hỗ trợ OpenAI, Anthropic, Gemini, DeepSeek, OpenRouter, Ollama, Custom Base URL; chạy tool ở chế độ `local`, `git worktree`, hoặc `Docker` (giới hạn `--cpus`, `--memory`, `--pids-limit`).
- **Terminal CLI (`gow`)**: Dùng chung SQLite `sessions.db` & `.gow/settings.json` với Web UI — hỗ trợ REPL tương tác, one-shot prompt, pipe stdin, `gow sessions`, `gow map`, `gow checkpoints`, `gow rewind`, `gow fork`, `gow pr`, `gow lsp`.
- **Bảo mật mặc định an toàn**: `--auth-token` (Bearer/Cookie + rate limit 429), CSWSH Origin check cho WebSocket PTY, `--disable-terminal`, SSRF guard cho MCP/LLM/Browser, MCP SSE same-origin, chặn truy cập `.gow`/`.git`/`.kinetic`, và ẩn token `GitTool` khỏi `argv`.

## Cấu trúc thư mục

```text
.
├── kinetic_sdk/                 # Lõi SDK + Web Server (server/, agent/, subagent/, llm/, mcp/, files/, git/, security/, ...)
├── web_ui/                      # Giao diện dark monochrome offline-first + vendored xterm.js
├── tests/                       # 2.130+ unit & security tests (+ tests/integration cho LLM thật)
├── benchmarks/ & kpi_sdk/       # Benchmark harness + 10 task mẫu + BENCH_REAL_RUNNER
├── docs/                        # Kiến trúc, ADR-0010, hướng dẫn baseline
├── examples/                    # Ví dụ SDK & server
├── gow.py / web_server.py       # Entrypoint CLI & Web Server
├── bot_telegram.py              # Telegram bot đồng bộ .gow/settings.json
├── Dockerfile & docker-compose.yml
└── pyproject.toml
```

## Cài đặt nhanh

```bash
# Cài đầy đủ (SDK + Web Server + LiteLLM + dev tools)
pip install -e ".[server,llm,tokens,dev]"

# Hoặc cài tất cả extras
pip install -e ".[all]"
```

Extras khả dụng: `llm`, `server`, `memory`, `tokens`, `otel`, `telegram`, `dev`, `all`.

## Khởi chạy Web Server & Web UI

```bash
export OPENAI_API_KEY="sk-..."          # tùy chọn — có thể cấu hình trực tiếp trong Settings → LLM
gow-server --workspace . --port 8000    # hoặc: python web_server.py --workspace . --port 8000
```

Triển khai bảo mật trên LAN / VPS:

```bash
gow-server --host 0.0.0.0 --port 8000 --workspace /path/to/repo \
  --auth-token "your-strong-secret" \
  --cors-origin "https://gow.example.com"
```

Chạy bằng Docker Compose:

```bash
GOW_AUTH_TOKEN="your-strong-secret" docker compose up --build
```

## Sử dụng Terminal CLI (`gow`)

```bash
gow                                      # REPL tương tác (chia sẻ sessions.db với Web UI)
gow "giải thích kiến trúc auth"          # One-shot prompt
git diff | gow -m review "review diff"   # Pipe stdin + Review mode
gow -m plan "thiết kế tính năng cache"   # Plan mode
gow --server http://127.0.0.1:8000       # Kết nối vào daemon gow-server đang chạy
gow sessions                             # Liệt kê các phiên chia sẻ
gow map                                  # In AST Repo-Map của workspace
gow checkpoints                          # Xem danh sách checkpoint
gow rewind <cp_id>                       # Quay lại chat & file trước checkpoint
gow pr draft                             # Tạo bản nháp Pull Request từ nhánh hiện tại
gow pr create "feat: ..."                # Push nhánh và mở Pull Request qua gh CLI
gow lsp status                           # Kiểm tra trạng thái Language Server / AST fallback
```

## Chạy Telegram Bot

```bash
export TELEGRAM_BOT_TOKEN="..."
export ALLOWED_USER_ID="123456789"       # fail-closed: bắt buộc chỉ định user ID
python bot_telegram.py
```

## Kiểm tra & Chất lượng mã nguồn

```bash
python3 web_ui/build_bundle.py --check
ruff check kinetic_sdk kpi_sdk scripts tests examples web_server.py gow.py bot_telegram.py
mypy
pytest -q                                # 2.130+ test (integration tự bỏ qua)
```

Chạy integration test với LLM thật:

```bash
KINETIC_INTEGRATION_API_KEY=... KINETIC_INTEGRATION_MODEL=openai/gpt-4o-mini \
  pytest -m integration -q
```

Chạy benchmark (mock hoặc model thật qua `BENCH_REAL_RUNNER`):

```bash
# Mock smoke
MODEL=mock PROFILE=mock RUNS=1 OUTPUT_DIR=baseline-smoke bash scripts/run_baseline.sh

# Model thật
OPENAI_API_KEY=... BENCH_REAL_RUNNER=1 MODEL=openai/gpt-4o-mini RUNS=1 \
  OUTPUT_DIR=baseline-real bash scripts/run_baseline.sh
```

## License

MIT — xem [LICENSE](LICENSE).
