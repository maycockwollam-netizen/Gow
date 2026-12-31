# Roadmap progress

## 2026-10-02 — Benchmark 10 task và baseline workflow

- Đã xây harness deterministic tại `kpi_sdk/bench/harness.py`, 10 task tại `benchmarks/tasks/`, cùng test oracle/hidden-test isolation trong `tests/test_benchmark_harness.py`.
- Đã thêm `scripts/run_baseline.sh`, `scripts/run_baseline.py`, `scripts/make_baseline.py`; mẫu summary ở `benchmarks/baselines/baseline.json`; hướng dẫn người dùng ở `docs/baseline_howto.md`.
- Lệnh đã chạy: `python -m pytest -q tests/test_benchmark_harness.py tests/test_baseline_scripts.py`, `ruff check kpi_sdk scripts tests/test_benchmark_harness.py tests/test_baseline_scripts.py`, và mock baseline 5 lần.
- Vấn đề còn mở: chưa chạy model thật (cần `API_KEY` người dùng cung cấp) và trường Wilson CI đang đánh dấu `not_computed` thay vì bịa số liệu. Đã bổ sung adapter `kpi_sdk/bench/real_runner.py` + `scripts/bench_real_runner.py` để chạy `BENCH_REAL_RUNNER` và ghi `cost_usd` qua `BENCH_METRICS`.

## 2026-12-31 — Đợt 9: Token Streaming, Prompt Caching, Interactive Plan, LSP, Browser Verifier & PR Workflow

- **Token Streaming & Prompt Caching**: Bổ sung `prompt_cache=True` và đọc `cache_read_tokens`/`cache_write_tokens` cho cả `LiteLLMClient` và `AsyncLiteLLMClient` (bao gồm chunk usage-only cuối stream OpenAI), cập nhật DOM tại chỗ khi nhận `agent.text_delta` trên Web UI và hiển thị số token tiết kiệm trên header.
- **Interactive Plan Mode**: Tự động trích xuất checklist từ chế độ `Plan` thành card tương tác (`plan_card`) cho phép sửa/bật-tắt/thêm-xóa bước rồi bấm **Execute Plan →** để thực thi ở chế độ `Build`.
- **LSP Client & Tool (`kinetic_sdk/server/lsp_client.py`)**: Client JSON-RPC 2.0 `Content-Length` stdio kèm `LSPManager` (tự nhận diện `pyright-langserver`/`pylsp`/`typescript-language-server`/`gopls`/`rust-analyzer` + fallback AST/regex), `LSPTool`, endpoint `/api/workspace/lsp/*`, và lệnh `gow lsp`.
- **Browser / Visual Verifier (`kinetic_sdk/server/browser_tool.py`)**: `BrowserVerifyTool` hỗ trợ Playwright headless + screenshot artifact (`/api/artifacts/screenshots/*`) và fallback HTTP/HTML inspector kèm lớp bảo vệ SSRF.
- **GitHub PR Workflow (`kinetic_sdk/server/github_pr.py`)**: Tạo bản nháp, chạy `TestGateVerifier` tùy chọn, push nhánh và mở PR qua `gh` CLI (hỗ trợ API `/api/git/pr/*`, nút **Create PR** trên Web UI và lệnh `gow pr`).
- **Dọn nợ kỹ thuật & Tài liệu**: Tách `kinetic_sdk/server/policy.py` khỏi `session_manager.py`, hoàn thiện thêm ADR-0010 Slice 3 (`record_usage_step`, `write_task_checkpoint` trong `loop_steps.py`), và cập nhật toàn diện `README.md`.

## 2026-12-31 — Đợt 10: Subagent Overhaul

- Siết `SubagentSpec.tools` allowlist cho async, clone `AsyncDelegateBatchTool`, lan truyền `AsyncAgent.cancel()` xuống subagent con, cô lập EventBus/hook giữa cha và con (`subagent.step` & `subagent.finished`), hỗ trợ **Resumable Subagents** (`resume_agent_id`), tự động nạp `.gow/agents/*.md`, 4 preset chuyên gia (`@researcher`, `@coder`, `@reviewer`, `@tester`), và Live Nested Subagent Card trên Web UI.

## 2026-12-31 — Đợt 11: Hooks, MCP Server, Model Fallback, Semantic Search, Background Worktree Queue, CI Bot, Analytics/Replay, RBAC & Wilson CI

- **Repo Lifecycle Hooks (`.gow/hooks.json`) & `GOW.md`**: `kinetic_sdk/server/repo_hooks.py` hỗ trợ `PreToolUse` (block trên exit code khác 0), `PostToolUse`, `OnTurnEnd` với matcher tool/glob, kèm API `/api/hooks` và trình sửa trên Web UI.
- **Gow làm MCP Server (`gow mcp-serve`)**: `kinetic_sdk/server/mcp_expose.py` xuất bộ tool Gow (`repo_map`, `semantic_search`, `lsp`, `glob`, `grep`, `file_editor`, `git`, `browser_verify`) qua `MCPServer` stdio có `AllowListPolicy` + audit log.
- **Model Fallback Chain (`AsyncFallbackLLMClient`)**: tự retry + failover sang danh sách `fallbackModels` khi gặp `429`/`5xx`/timeout và bắn SSE `agent.model_fallback`.
- **Hybrid Semantic Code Search**: `kinetic_sdk/server/semantic_search.py` kết hợp AST chunking + SQLite FTS5 BM25 + TF-IDF cosine (`SemanticSearchTool`, `/api/workspace/search`, `gow search`).
- **Background Autonomous Task Queue**: `kinetic_sdk/server/background_jobs.py` chạy song song nhiều job trên git worktree độc lập, lưu SQLite (`.gow/jobs.db`), API `/api/jobs`, lệnh `gow jobs` / `gow bg`.
- **Headless CI/CD & PR Review Bot**: `kinetic_sdk/server/ci_bot.py` (`gow review-pr`, `gow fix-ci`, `/api/ci/*`).
- **Session Replay Export & Cost Analytics**: `kinetic_sdk/server/analytics.py` (`/api/analytics`, `/api/sessions/{id}/export?format=html|markdown|json`, `gow analytics`).
- **Multi-User RBAC (`admin`/`developer`/`viewer`)**: `kinetic_sdk/server/auth.py` (`--users-file` / `GOW_USERS_JSON`, `/api/auth/me`, `/api/auth/users`).
- **Web UI Pro & Kiến trúc**: Command Palette (`Ctrl/Cmd+K`) trong `web_ui/src/palette.js`, Side-by-Side Split Diff + inline review comment trong `web_ui/src/workspace.js`, tính thật **Wilson 95% CI** trong `kpi_sdk/bench/schema.py` & `scripts/make_baseline.py`, tách `subagent_profiles.py`, và ADR-0010 Slice 4 (`journal_approval_paused`, `finalize_task_outcome`).


