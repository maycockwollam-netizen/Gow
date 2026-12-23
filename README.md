# Gow — Kinetic Agent SDK (core)

Lõi **Kinetic Agent SDK**: vòng lặp agent (sync + async), sub-agent/delegation, LLM client,
context/memory, tool, MCP, workspace, security… Tách ra từ repo gốc
[`maycockwollam-netizen/Kinetic-Sdk-agents-`](https://github.com/maycockwollam-netizen/Kinetic-Sdk-agents-),
giữ lại phần lõi + test + tài liệu + công cụ đo hiệu năng.

## Cấu trúc

```
.
├── kinetic_agent_core/          # package chính
│   ├── kinetic_sdk/             # 23 subpackage: agent, subagent, llm, context, memory, ...
│   ├── tests/                   # ~1.950 unit test (+ tests/integration cho LLM thật)
│   ├── docs/                    # kiến trúc, ADR, ghi chú từng engine
│   ├── examples/                # ví dụ sử dụng
│   ├── benchmarks/              # 11 task benchmark + solution patch
│   ├── scripts/                 # chạy baseline, sinh architecture baseline
│   ├── kpi_sdk/                 # harness đo benchmark
│   ├── pyproject.toml           # metadata + cấu hình ruff / mypy / pytest
│   ├── CHANGELOG.md, AGENTS.md
│   └── README.md                # hướng dẫn chi tiết (cài đặt, bot Telegram, classifier)
└── .github/workflows/test.yml   # CI: lint, typecheck, test 3.10–3.12, benchmark smoke
```

## Cài đặt

```bash
cd kinetic_agent_core
pip install -e ".[dev,llm]"      # lõi + litellm + pytest/ruff/mypy
```

Extras: `llm`, `memory`, `tokens`, `otel`, `telegram`, `dev`, `all`.

## Kiểm tra

```bash
cd kinetic_agent_core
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
cd kinetic_agent_core
MODEL=mock PROFILE=mock RUNS=1 OUTPUT_DIR=baseline-smoke bash scripts/run_baseline.sh
python scripts/make_baseline.py baseline-smoke/results.json --output baseline-smoke/baseline.json
```

## Ghi chú

- Không có endpoint/model nào bị hardcode: classifier FLASH/MAX đọc
  `KINETIC_CLASSIFIER_MODEL` / `KINETIC_CLASSIFIER_API_BASE` / `KINETIC_CLASSIFIER_API_KEY`
  (xem `kinetic_agent_core/README.md`). Chưa cấu hình thì task luôn chạy ở MAX.
- Các subpackage phía sản phẩm (`cli`, `server`, `browser`, `codemap`, `plugin`, `terminal`,
  `todo`, `workflow`, `profiles`, `eval`) **không** nằm trong bản tách này, nên 39 file test
  tương ứng của repo gốc cũng không được mang theo. Cần thì lấy lại từ repo gốc.

## License

MIT — xem `kinetic_agent_core/LICENSE`.
