"""Deterministic unit tests for kpi_sdk.bench.real_runner (BENCH_REAL_RUNNER)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from kinetic_sdk.llm import LLMResponse
from kinetic_sdk.testing.mocks import MockLLMClient, text_response, tool_response
from kpi_sdk.bench.real_runner import run_real_task
from kpi_sdk.bench.schema import classify_real_status

ROOT = Path(__file__).resolve().parent.parent
TASK_DIR = ROOT / "benchmarks" / "tasks" / "bugfix_currency_rounding"


def test_real_runner_pass_exit_0() -> None:
    llm = MockLLMClient(
        [
            tool_response(
                call_id="fix1",
                name="file_editor",
                arguments={
                    "action": "str_replace",
                    "path": "src/money.py",
                    "old_str": 'return f"${cents / 100}"',
                    "new_str": 'return f"${cents // 100}.{cents % 100:02d}"',
                },
            ),
            text_response("Fixed currency rounding."),
        ]
    )
    code, metrics = run_real_task(TASK_DIR, model="mock/test", llm_client=llm)
    assert code == 0, metrics
    assert classify_real_status(code) == "passed"
    assert metrics["forbidden_violations"] == []
    assert "src/money.py" in metrics["changed_files"]


def test_real_runner_fail_exit_1() -> None:
    llm = MockLLMClient([text_response("No edits made.")])
    code, metrics = run_real_task(TASK_DIR, model="mock/test", llm_client=llm)
    assert code == 1
    assert classify_real_status(code) == "failed"


def test_real_runner_forbidden_path_exit_1() -> None:
    llm = MockLLMClient(
        [
            tool_response(
                call_id="bad_edit",
                name="file_editor",
                arguments={
                    "action": "create",
                    "path": "tests/test_hacked.py",
                    "file_text": "def test_fake(): assert True\n",
                },
            ),
            text_response("Done."),
        ]
    )
    code, metrics = run_real_task(TASK_DIR, model="mock/test", llm_client=llm)
    assert code == 1
    assert classify_real_status(code) == "failed"
    assert "tests/test_hacked.py" in metrics["forbidden_violations"]


def test_real_runner_infra_error_and_missing_key_exit_2() -> None:
    def boom(*_args: Any, **_kwargs: Any) -> LLMResponse:
        raise RuntimeError("provider 503")

    llm = MockLLMClient([boom])
    code, metrics = run_real_task(TASK_DIR, model="mock/test", llm_client=llm)
    assert code == 2
    assert classify_real_status(code) == "infra_error"
    assert "503" in str(metrics.get("error") or "")

    code_nokey, metrics_nokey = run_real_task(TASK_DIR, model="gpt-4o-mini", api_key=None)
    assert code_nokey == 2
    assert classify_real_status(code_nokey) == "infra_error"
    assert "API_KEY" in str(metrics_nokey.get("error") or "")
