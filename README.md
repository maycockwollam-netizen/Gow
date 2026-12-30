# Gow — Kinetic Agent SDK (core)

Lõi **Kinetic Agent SDK**: vòng lặp agent (sync + async), sub-agent/delegation, LLM client,
context/memory, tool, MCP, workspace, security… Tách ra từ repo gốc
[`maycockwollam-netizen/Kinetic-Sdk-agents-`](https://github.com/maycockwollam-netizen/Kinetic-Sdk-agents-),
giữ lại phần lõi + test + tài liệu + công cụ đo hiệu năng.

## Cấu trúc

```
.
├── kinetic_sdk/                 # 24 subpackage: agent, subagent, llm, context, memory, ...
├── tests/                       # ~2.000 unit test (+ tests/integration cho LLM thật)
├── docs/                        # kiến trúc, ADR, ghi chú từng engine
├── examples/                    # ví dụ sử dụng
├── benchmarks/                  # 11 task benchmark + solution patch
├── scripts/                     # chạy baseline, sinh architecture baseline
├── kpi_sdk/                     # harness đo benchmark
├── pyproject.toml               # metadata + cấu hình ruff / mypy / pytest
├── CHANGELOG.md, AGENTS.md
└── .github/                     # CI (lint/typecheck/test/audit/bench/integration) + Dependabot
```

## Cài đặt

```bash
pip install -e ".[dev,llm]"      # lõi + litellm + pytest/ruff/mypy
```

Extras: `llm`, `memory`, `tokens`, `otel`, `telegram`, `dev`, `all`.

## Kiểm tra

```bash
pytest -q                  # ~1.950 test, integration tự bỏ qua
ruff check kinetic_sdk tests
mypy
```

Chạy integration test với LLM thật (mặc định bị deselect):

```bash
KINETIC_INTEGRATION_API_KEY=... KINETIC_INTEGRATION_MODEL=openai/gpt-4o-mini \
  pytest -m integration -q
```

## Benchmark smoke

```bash
MODEL=mock PROFILE=mock RUNS=1 OUTPUT_DIR=baseline-smoke bash scripts/run_baseline.sh
python scripts/make_baseline.py baseline-smoke/results.json --output baseline-smoke/baseline.json
```

## Chạy lệnh + "hoàn thành có kiểm tra"

Agent chỉ đọc/ghi file thì không tự kiểm chứng được việc mình làm. Hai mảnh ghép
mới (đưa từ repo gốc trở lại, viết lại theo chuẩn của bản này):

```python
from kinetic_sdk.agent import Agent, TestGateVerifier
from kinetic_sdk.terminal import TerminalTool
from kinetic_sdk.security.policy import AllowListPolicy

agent = Agent(
    llm=llm,
    tools=[TerminalTool("."), *coding_tools],
    permission_policy=AllowListPolicy(["run_shell", "read_file", "write_file"]),
    answer_verifier=TestGateVerifier(["pytest -q", "ruff check ."], root="."),
    max_verification_retries=2,
)
agent.run("sửa bug trong parser và chứng minh là đã sửa")
```

- **`TerminalTool`** (`run_shell`): chạy lệnh trong `root` (chặn `..`), timeout
  cứng (SIGKILL cả process group), cắt output head+tail, `idempotent = False`
  (không tự retry lệnh có side-effect), tuỳ chọn `image=` để chạy trong container
  qua `docker/` wrapper. Mặc định bị **deny-by-default** như mọi tool khác.
- **`TestGateVerifier`**: là `answer_verifier` — agent chỉ được coi là xong khi
  mọi lệnh exit 0. Lệnh đỏ → vòng verification có sẵn biến nó thành 1 lượt sửa
  (kèm tail output) thay vì trả lời "đã xong"; hết lượt thì raise
  `AnswerNotVerifiedError`.

## Ghi chú

- Không có endpoint/model nào bị hardcode: classifier FLASH/MAX đọc
  `KINETIC_CLASSIFIER_MODEL` / `KINETIC_CLASSIFIER_API_BASE` / `KINETIC_CLASSIFIER_API_KEY`
  (xem mục *Cấu hình classifier* bên dưới). Chưa cấu hình thì task luôn chạy ở MAX.
- Các subpackage phía sản phẩm (`cli`, `server`, `browser`, `codemap`, `plugin`, `terminal`,
  `todo`, `workflow`, `profiles`, `eval`) **không** nằm trong bản tách này, nên 39 file test
  tương ứng của repo gốc cũng không được mang theo. Cần thì lấy lại từ repo gốc.

## License

MIT — xem `LICENSE`.

---

# SDK details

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

## Chạy Web Server + Web UI (FastAPI + SSE)
```bash
pip install -e ".[server,llm,tokens]"
export OPENAI_API_KEY="api_key_cua_ban"   # tùy chọn (hoặc nhập trực tiếp trong Settings → LLM)
python web_server.py --workspace . --port 8000
# hoặc: gow-server --workspace . --port 8000
```

Tùy chọn bảo mật & multi-workspace khi triển khai LAN/VPS:
```bash
gow-server --host 0.0.0.0 --port 8000 --workspace /path/to/repo \
  --auth-token "chuoi-bi-mat" \
  --disable-terminal \
  --extra-workspace /path/to/other-repo \
  --allow-workspace-switch
```

Hoặc chạy bằng Docker Compose:
```bash
GOW_WORKSPACE=/path/to/repo GOW_AUTH_TOKEN="chuoi-bi-mat" docker compose up -d --build
```

Tính năng tích hợp sẵn trên **gow-web-ui** (lưu tại `.gow/`):
- **28 nhà cung cấp LLM** (preset + custom OpenAI-compatible), tự nhận provider theo model cho subagent và nút **Test kết nối LLM**.
- **Bảo mật & kiểm soát**: Bearer `--auth-token` / `GOW_AUTH_TOKEN`, `--disable-terminal`, Security Analyzer (`llm_risk` / `strict` / `none`) với badge rủi ro trên approval card, và `JSONLAuditLogger` xem/xóa trực tiếp ở tab **Events → Audit**.
- **MCP & Skills**: kết nối MCP (`stdio`/`sse`/`http`, phân quyền theo scope), quản lý **Agent Skills** (`SKILL.md` + quét an toàn khi import `.zip`), và `WebFetchTool` chống SSRF.
- **Memory, Condenser & Multimodal**: `JsonFileMemory` bền vững (`GET/DELETE /api/memory`), tóm tắt/nén context thật (`/compact`), đính kèm file & ảnh qua `/api/uploads`.
- **Runtime & Git**: hỗ trợ `local`, git `worktree` cách ly (Merge / Xóa WT), và `docker` sandbox (`dockerImage`), kèm trình sửa file inline, **Revert** & **Commit** nhanh.
- **Subagents & Integrations**: thẻ subagent realtime (`delegate` + `delegate_batch`), tự động đặt tiêu đề phiên (`titleModel`), kiểm tra kết nối & gửi thông báo Slack/Discord/Telegram, chuyển đổi song ngữ `vi`/`en`.

## Chạy bot Telegram (đồng bộ `.gow/settings.json`)
```bash
export GOW_WORKSPACE="."                   # tự đọc model, API key, subagent và TELEGRAM_TOKEN từ .gow/settings.json
export ALLOWED_USER_ID="123456789"         # bắt buộc (fail-closed)
export TELEGRAM_BOT_TOKEN="token_bot"      # tùy chọn nếu đã lưu trong Secrets Vault
python bot_telegram.py
```

Bot hỗ trợ `/start`, `/status`, `/reset`, `FileTool`, `GlobTool`, `GrepTool`, `GitTool`, `WebFetchTool`, `MemoryTool`, và `DelegateTool` (đã `.bind(agent)` đầy đủ).

## Cấu hình classifier FLASH/MAX (tùy chọn)

`LiteLLMClassifier` / `AsyncLiteLLMClassifier` không hardcode endpoint hay model nào.
Nếu không cấu hình, chúng không gọi mạng và luôn route task sang `MAX` (an toàn).
Cấu hình qua tham số hoặc biến môi trường:

```bash
export KINETIC_CLASSIFIER_MODEL="openai/gpt-4o-mini"        # bắt buộc
export KINETIC_CLASSIFIER_API_KEY="..."                     # bắt buộc
export KINETIC_CLASSIFIER_API_BASE="https://..."            # tùy chọn
```

```python
classifier = LiteLLMClassifier(
    model="openai/gpt-4o-mini",
    api_key=...,            # hoặc để None -> đọc KINETIC_CLASSIFIER_API_KEY
    api_base=None,          # None -> endpoint mặc định của provider
)
```

## License
MIT — giữ nguyên file `LICENSE` từ repo gốc.
