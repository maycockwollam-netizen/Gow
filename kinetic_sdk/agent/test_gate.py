"""Verification gate: a final answer is accepted only if commands pass.

The shipped :class:`~kinetic_sdk.agent.verifier.LLMAnswerVerifier` asks a judge
model *whether* the answer looks right. That is useful but subjective, and it
cannot catch "the tests are red". :class:`TestGateVerifier` is the objective
counterpart: wire it as the agent's ``answer_verifier`` and the agent's
existing verification loop turns a failing command into an in-context
correction round (bounded by ``max_verification_retries``) instead of shipping
the answer.

    from kinetic_sdk.agent import Agent
    from kinetic_sdk.agent.test_gate import TestGateVerifier
    from kinetic_sdk.terminal import TerminalTool

    agent = Agent(
        llm=llm,
        tools=[TerminalTool("."), *coding_tools],
        permission_policy=AllowListPolicy(["run_shell", "read_file", "write_file"]),
        answer_verifier=TestGateVerifier(["pytest -q", "ruff check ."], root="."),
        max_verification_retries=2,
        verification_required=True,
    )

Commands run through :class:`~kinetic_sdk.terminal.TerminalTool`, so they inherit
the same bounds (confined cwd, hard timeout, output cap, no silent retries).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, Sequence

from kinetic_sdk.agent.verifier import VerificationResult
from kinetic_sdk.terminal import TerminalTool
from kinetic_sdk.tool.base import ToolResult

__all__ = ["GateCommand", "GateOutcome", "TestGateVerifier"]


@dataclass(frozen=True)
class GateCommand:
    """One command the gate must see exit 0."""

    command: str
    cwd: str | None = None


@dataclass(frozen=True)
class GateOutcome:
    """What one gate command produced (kept for callers and tests)."""

    command: str
    exit_code: int
    timed_out: bool
    passed: bool
    output_tail: str


class TestGateVerifier:
    """Accept the final answer only when every gate command exits 0.

    Named "Test..." because it gates on tests:

    Args:
        commands: Shell commands (or :class:`GateCommand` for a custom cwd).
        root: Workspace root the commands run inside.
        tool: Optional pre-built :class:`TerminalTool` (tests inject one).
        timeout_seconds: Override the tool's per-command timeout.
        max_feedback_chars: How much of a failing command's output is echoed
            back to the model in the rejection feedback.
    """

    #: Not a test suite: keeps pytest from collecting this AnswerVerifier.
    __test__ = False

    def __init__(
        self,
        commands: Iterable[str | GateCommand],
        *,
        root: str = ".",
        tool: TerminalTool | None = None,
        timeout_seconds: float | None = None,
        max_feedback_chars: int = 2_000,
        on_command_start: Callable[[int, int, GateCommand], None] | None = None,
        on_command_finish: Callable[[int, int, GateCommand, GateOutcome], None] | None = None,
    ) -> None:
        normalised = tuple(
            cmd if isinstance(cmd, GateCommand) else GateCommand(cmd) for cmd in commands
        )
        if not normalised:
            raise ValueError("at least one gate command is required")
        self.commands = normalised
        self.root = root
        self.tool = tool or TerminalTool(root, timeout_seconds=timeout_seconds or 300.0)
        self.max_feedback_chars = max_feedback_chars
        self._on_command_start = on_command_start
        self._on_command_finish = on_command_finish
        #: Outcome of the most recent :meth:`verify` call (None before the first).
        self.last_outcomes: tuple[GateOutcome, ...] = ()
        self._runner: Callable[[GateCommand], ToolResult] = self._run_with_tool

    # --- AnswerVerifier protocol ---------------------------------------

    def verify(self, task: str, answer: str, plan: object | None = None) -> VerificationResult:
        """Run every gate command; reject with the first failure's output."""
        outcomes: list[GateOutcome] = []
        total = len(self.commands)
        for idx, gate in enumerate(self.commands, start=1):
            if self._on_command_start is not None:
                try:
                    self._on_command_start(idx, total, gate)
                except Exception:  # noqa: BLE001 - observer callback must never break gate
                    pass
            result = self._runner(gate)
            outcome = self._outcome(gate, result)
            outcomes.append(outcome)
            if self._on_command_finish is not None:
                try:
                    self._on_command_finish(idx, total, gate, outcome)
                except Exception:  # noqa: BLE001 - observer callback must never break gate
                    pass
            if not outcome.passed:
                self.last_outcomes = tuple(outcomes)
                return VerificationResult(False, self._feedback(outcome))
        self.last_outcomes = tuple(outcomes)
        summary = ", ".join(f"{o.command} -> exit {o.exit_code}" for o in outcomes)
        return VerificationResult(True, f"gate passed: {summary}")

    # --- internals ------------------------------------------------------

    def _run_with_tool(self, gate: GateCommand) -> ToolResult:
        return self.tool.execute(command=gate.command, cwd=gate.cwd)

    def _outcome(self, gate: GateCommand, result: ToolResult) -> GateOutcome:
        metadata = result.metadata or {}
        exit_code = int(metadata.get("exit_code", 1 if result.is_error else 0))
        timed_out = bool(metadata.get("timed_out", False))
        output = result.output if isinstance(result.output, str) else str(result.output or "")
        if result.error and result.error not in output:
            output = f"{output}\n{result.error}".strip()
        return GateOutcome(
            command=gate.command,
            exit_code=exit_code,
            timed_out=timed_out,
            passed=not result.is_error and exit_code == 0,
            output_tail=self._tail(output),
        )

    def _tail(self, output: str) -> str:
        if self.max_feedback_chars <= 0 or len(output) <= self.max_feedback_chars:
            return output
        return "... [earlier output omitted] ...\n" + output[-self.max_feedback_chars :]

    def _feedback(self, outcome: GateOutcome) -> str:
        verdict = "timed out" if outcome.timed_out else f"exited with code {outcome.exit_code}"
        output = outcome.output_tail.strip() or "(no output)"
        return (
            f"Verification command `{outcome.command}` {verdict}. "
            "Fix the underlying problem and run it again before answering.\n"
            f"Output (tail):\n{output}"
        )


def _sequence_text(commands: Sequence[GateCommand]) -> str:  # pragma: no cover - debug aid
    return " && ".join(c.command for c in commands)
