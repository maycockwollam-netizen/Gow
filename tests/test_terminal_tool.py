"""TerminalTool: bounded shell execution (timeout, cwd confinement, caps)."""

from __future__ import annotations

import time

import pytest

from kinetic_sdk.terminal import DEFAULT_MAX_OUTPUT_CHARS, TerminalTool
from kinetic_sdk.tool.base import ToolFailureCategory, ToolRiskLevel


def test_tool_declares_a_destructive_policy_and_no_retries():
    tool = TerminalTool(".")
    assert tool.name == "run_shell"
    assert tool.risk_level is ToolRiskLevel.DESTRUCTIVE
    assert tool.thread_safe is True
    assert tool.idempotent is False
    assert tool.execution_policy is not None
    assert tool.execution_policy.circuit_breaker_threshold == 3


def test_successful_command_returns_output_and_exit_code(tmp_path):
    tool = TerminalTool(tmp_path)
    result = tool.execute(command="echo hello")
    assert result.is_error is False
    assert result.output.strip() == "hello"
    assert result.metadata["exit_code"] == 0
    assert result.metadata["timed_out"] is False
    assert result.metadata["cwd"] == str(tmp_path)


def test_stderr_is_merged_into_the_output(tmp_path):
    tool = TerminalTool(tmp_path)
    result = tool.execute(command="echo oops >&2; exit 1")
    assert result.is_error is True
    assert "oops" in result.output
    assert result.error == "command exited with code 1"
    assert result.failure_category is ToolFailureCategory.RECOVERABLE_INPUT


def test_commands_run_inside_the_requested_cwd(tmp_path):
    (tmp_path / "sub").mkdir()
    tool = TerminalTool(tmp_path)
    result = tool.execute(command="pwd", cwd="sub")
    assert result.metadata["cwd"] == str(tmp_path / "sub")
    assert str(tmp_path / "sub") in result.output


def test_cwd_cannot_escape_the_root(tmp_path):
    tool = TerminalTool(tmp_path)
    result = tool.execute(command="ls", cwd="..")
    assert result.is_error is True
    assert "escapes the workspace root" in (result.error or "")
    assert result.failure_category is ToolFailureCategory.RECOVERABLE_INPUT


def test_missing_cwd_is_an_input_error(tmp_path):
    tool = TerminalTool(tmp_path)
    result = tool.execute(command="ls", cwd="nope")
    assert result.is_error is True
    assert "not a directory" in (result.error or "")


def test_rejects_empty_and_oversized_commands(tmp_path):
    tool = TerminalTool(tmp_path)
    assert tool.execute(command="   ").is_error is True
    assert "non-empty" in (tool.execute(command="").error or "")
    huge = "echo " + "a" * 9_000
    assert "too long" in (tool.execute(command=huge).error or "")


def test_invalid_timeout_is_rejected(tmp_path):
    tool = TerminalTool(tmp_path)
    for bad in (0, -5, 10_000):
        result = tool.execute(command="true", timeout_seconds=bad)
        assert result.is_error is True
        assert "timeout_seconds" in (result.error or "")


def test_timeout_kills_the_process_group_and_reports_partial_output(tmp_path):
    tool = TerminalTool(tmp_path)
    started = time.perf_counter()
    result = tool.execute(command="echo before; sleep 30; echo after", timeout_seconds=0.4)
    elapsed = time.perf_counter() - started
    assert elapsed < 10, f"timeout did not kill the process ({elapsed:.1f}s)"
    assert result.is_error is True
    assert result.metadata["timed_out"] is True
    assert "timed out" in (result.error or "")
    assert "before" in result.output
    assert result.failure_category is ToolFailureCategory.TRANSIENT


def test_output_is_capped_to_head_and_tail(tmp_path):
    tool = TerminalTool(tmp_path, max_output_chars=200)
    result = tool.execute(command="printf 'A%.0s' $(seq 1 5000); echo; echo END")
    output = result.output
    assert len(output) < 500
    assert "truncated:" in output
    assert output.rstrip().endswith("END")


def test_output_cap_can_be_disabled(tmp_path):
    tool = TerminalTool(tmp_path, max_output_chars=0)
    result = tool.execute(command="printf 'A%.0s' $(seq 1 3000)")
    assert len(result.output) >= 3000
    assert "truncated:" not in result.output
    assert DEFAULT_MAX_OUTPUT_CHARS > 0


def test_extra_environment_is_forwarded(tmp_path):
    tool = TerminalTool(tmp_path, env={"KINETIC_TEST_VAR": "42"})
    result = tool.execute(command="echo $KINETIC_TEST_VAR")
    assert result.output.strip() == "42"


def test_container_mode_prefixes_the_docker_wrapper(tmp_path):
    tool = TerminalTool(tmp_path, image="alpine:3.20")
    argv = tool._argv("echo hi")
    assert argv[:3] == ["docker", "run", "--rm"]
    assert argv[-3:] == ["/bin/sh", "-lc", "echo hi"]
    assert f"{tmp_path}:/workspace" in argv


def test_constructor_validates_bounds(tmp_path):
    with pytest.raises(ValueError, match="timeout_seconds"):
        TerminalTool(tmp_path, timeout_seconds=0)
    with pytest.raises(ValueError, match="max_output_chars"):
        TerminalTool(tmp_path, max_output_chars=-1)
