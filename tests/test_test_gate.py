"""Test-gated completion: the agent ships only after its own commands pass."""

from __future__ import annotations

import pytest

from kinetic_sdk.agent.agent import Agent
from kinetic_sdk.agent.test_gate import GateCommand, TestGateVerifier
from kinetic_sdk.security.policy import AllowListPolicy, PermissivePolicy
from kinetic_sdk.testing import MockLLMClient, text_response
from kinetic_sdk.tool.base import ToolResult


def _ok(output: str = "all good") -> ToolResult:
    return ToolResult(output=output, metadata={"exit_code": 0, "timed_out": False})


def _fail(exit_code: int = 1, output: str = "boom") -> ToolResult:
    return ToolResult(
        error=f"command exited with code {exit_code}",
        output=output,
        metadata={"exit_code": exit_code, "timed_out": False},
    )


def test_gate_requires_at_least_one_command(tmp_path):
    with pytest.raises(ValueError, match="at least one gate command"):
        TestGateVerifier([], root=str(tmp_path))


def test_gate_accepts_when_every_command_passes(tmp_path):
    verifier = TestGateVerifier(["true", "true"], root=str(tmp_path))
    result = verifier.verify("task", "answer")
    assert result.accepted is True
    assert "exit 0" in result.feedback
    assert [o.passed for o in verifier.last_outcomes] == [True, True]


def test_gate_rejects_with_the_failing_output(tmp_path):
    verifier = TestGateVerifier(["true", "false"], root=str(tmp_path))
    result = verifier.verify("task", "answer")
    assert result.accepted is False
    assert "`false`" in result.feedback
    assert "exited with code 1" in result.feedback
    assert verifier.last_outcomes[-1].passed is False
    # The gate stops at the first failure.
    assert len(verifier.last_outcomes) == 2


def test_gate_honours_a_custom_cwd(tmp_path):
    (tmp_path / "pkg").mkdir()
    verifier = TestGateVerifier([GateCommand("pwd", cwd="pkg")], root=str(tmp_path))
    assert verifier.verify("t", "a").accepted is True
    assert str(tmp_path / "pkg") in verifier.last_outcomes[0].output_tail


def test_gate_reports_timeouts_distinctly(tmp_path):
    verifier = TestGateVerifier(["true"], root=str(tmp_path))
    verifier._runner = lambda gate: ToolResult(
        error="command timed out after 1s", output="partial", metadata={"exit_code": -1, "timed_out": True}
    )
    result = verifier.verify("t", "a")
    assert result.accepted is False
    assert "timed out" in result.feedback
    assert "partial" in result.feedback


def test_gate_trims_the_feedback_output(tmp_path):
    verifier = TestGateVerifier(["true"], root=str(tmp_path), max_feedback_chars=50)
    verifier._runner = lambda gate: _fail(output="X" * 500 + "TAIL")
    feedback = verifier.verify("t", "a").feedback
    assert "earlier output omitted" in feedback
    assert "TAIL" in feedback  # the tail survives, the 500 X's do not
    assert len(feedback) < 400


def test_agent_retries_until_the_gate_passes(tmp_path):
    """A red gate turns into one correction round, then the answer ships."""
    verifier = TestGateVerifier(["true"], root=str(tmp_path))
    calls = {"n": 0}

    def runner(gate: GateCommand) -> ToolResult:
        calls["n"] += 1
        return _fail() if calls["n"] == 1 else _ok()

    verifier._runner = runner
    llm = MockLLMClient([text_response("first answer"), text_response("second answer")])
    agent = Agent(
        llm=llm,
        tools=[],
        permission_policy=PermissivePolicy(),
        answer_verifier=verifier,
        max_verification_retries=1,
    )
    assert agent.run("fix the bug") == "second answer"
    assert calls["n"] == 2
    # The rejection is visible to the model as a correction instruction.
    user_messages = [m for m in agent.state.messages if m.get("role") == "user"]
    assert any("not verified" in str(m.get("content")) for m in user_messages)


def test_agent_raises_when_the_gate_never_passes(tmp_path):
    from kinetic_sdk.agent.agent import AnswerNotVerifiedError

    verifier = TestGateVerifier(["true"], root=str(tmp_path))
    verifier._runner = lambda gate: _fail()
    llm = MockLLMClient([text_response("a"), text_response("b"), text_response("c")])
    agent = Agent(
        llm=llm,
        tools=[],
        permission_policy=PermissivePolicy(),
        answer_verifier=verifier,
        max_verification_retries=1,
    )
    with pytest.raises(AnswerNotVerifiedError):
        agent.run("fix the bug")


def test_run_shell_is_denied_by_default_and_allowed_when_allowlisted(tmp_path):
    """The shell tool obeys the deny-by-default policy like any other tool."""
    from kinetic_sdk.terminal import TerminalTool

    llm = MockLLMClient([text_response("done")])
    strict = Agent(llm=llm, tools=[TerminalTool(tmp_path)])
    # The tool is registered (the model can see it) but the default policy —
    # an empty allow-list — refuses to run it.
    assert "run_shell" in strict._tools
    assert isinstance(strict.permission_policy, AllowListPolicy)
    assert strict.permission_policy.check("run_shell", {}).allowed is False

    allowed_agent = Agent(
        llm=MockLLMClient([text_response("done")]),
        tools=[TerminalTool(tmp_path)],
        permission_policy=AllowListPolicy(["run_shell"]),
    )
    assert allowed_agent.permission_policy.check("run_shell", {}).allowed is True
    assert strict.permission_policy.check("run_shell", {}).allowed is False
