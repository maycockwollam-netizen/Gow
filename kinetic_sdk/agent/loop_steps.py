"""Loop steps of the agent run, written ONCE for both runtimes (ADR-0010).

The loop body is otherwise duplicated: the sync agent blocks, the async one
awaits, so each step that touches the outside world differs. This module
expresses such a step as a *generator of effects*: the step yields a tuple
describing what it needs (``("emit", event, payload)``), the driver performs
it with its own runtime and sends the result back with ``gen.send(value)``.
The decisions themselves (which retry, which message, which event) therefore
exist in exactly one place.

First step ported: final-answer acceptance (completion-policy retry, verifier
retry/fail). Keep this module free of ``asyncio``/``threading`` imports — the
drivers own those.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Generator

__all__ = [
    "ACCEPT",
    "FAIL",
    "RETRY",
    "FinalAnswerOutcome",
    "accept_final_answer",
    "drive",
]

ACCEPT = "accept"
RETRY = "retry"
FAIL = "fail"

#: One step effect: ("emit", event, payload) | ("verify", answer) |
#: ("verification_failed",) | ("escalate", iteration).
Effect = tuple[Any, ...]


@dataclass(frozen=True)
class FinalAnswerOutcome:
    """What the loop should do with the final answer the model produced."""

    action: str
    feedback: str = ""
    rejected: tuple[str, str] | None = None
    verification_retries_left: int = 0
    escalated: bool = False


def drive(
    gen: Generator[Effect, Any, FinalAnswerOutcome],
    handlers: dict[str, Callable[[Effect], Any]],
) -> FinalAnswerOutcome:
    """Run *gen*, performing each effect with *handlers* (sync driver).

    The async driver implements the same three lines with ``await``.
    """
    value: Any = None
    while True:
        try:
            effect = gen.send(value)
        except StopIteration as stop:
            return stop.value
        value = handlers[effect[0]](effect)


def accept_final_answer(
    agent: Any,
    answer: str,
    *,
    iteration: int,
    verification_retries_left: int,
    escalated: bool,
) -> Generator[Effect, Any, FinalAnswerOutcome]:
    """Decide whether *answer* is the final answer; yields effects.

    Mirrors the previous inline logic exactly:
    completion policy -> retry / fail, then the verifier -> retry / raise.
    """
    if agent.completion_policy is not None and agent.task_plan is not None:
        problems = agent.completion_policy.problems(
            agent.task_plan,
            pending_executions=len(agent._pending_remaining_calls),
            outstanding_approval=agent._pending_confirmation is not None,
        )
        if problems:
            if agent._completion_retries_left > 0:
                agent._completion_retries_left -= 1
                yield (
                    "emit",
                    "task.completion_rejected",
                    {
                        "task_id": agent.task_plan.task_id,
                        "problems": problems,
                        "retries_left": agent._completion_retries_left,
                    },
                )
                agent.state.add_user_message(
                    "The task is not complete yet. Problems: "
                    + "; ".join(problems)
                    + ". Continue working and finish the remaining steps, "
                    "then reply with your final answer again."
                )
                return FinalAnswerOutcome(
                    RETRY,
                    verification_retries_left=verification_retries_left,
                    escalated=escalated,
                )
            yield (
                "emit",
                "task.completion_failed",
                {"task_id": agent.task_plan.task_id, "problems": problems},
            )
            yield ("emit", "agent.error", {"reason": "completion_policy", "problems": problems})
            return FinalAnswerOutcome(
                FAIL, verification_retries_left=verification_retries_left, escalated=escalated
            )

    if agent.answer_verifier is not None:
        accepted, feedback = yield ("verify", answer)
        if not accepted:
            yield ("verification_failed",)
            if verification_retries_left <= 0:
                # The driver raises: an unverified answer must never ship.
                yield ("raise_not_verified", answer, feedback)
                return FinalAnswerOutcome(
                    FAIL, feedback=feedback, verification_retries_left=verification_retries_left
                )
            verification_retries_left -= 1
            agent.state.add_user_message(
                "The proposed final answer was not verified. Correct it using "
                f"the available evidence. Verifier feedback: {feedback or 'No details provided.'}"
            )
            yield (
                "emit",
                "agent.verification_retry",
                {"feedback": feedback, "retries_left": verification_retries_left},
            )
            escalated = yield ("escalate", iteration)
            return FinalAnswerOutcome(
                RETRY,
                feedback=feedback,
                rejected=(answer, feedback),
                verification_retries_left=verification_retries_left,
                escalated=bool(escalated),
            )
    return FinalAnswerOutcome(
        ACCEPT, verification_retries_left=verification_retries_left, escalated=escalated
    )
