"""Unit tests for the shared loop step generator (ADR-0010)."""

from __future__ import annotations

from types import SimpleNamespace

from kinetic_sdk.agent.loop_steps import (
    ACCEPT,
    FAIL,
    RETRY,
    FinalAnswerOutcome,
    accept_final_answer,
    drive,
)


class _Policy:
    def __init__(self, problems: list[str]) -> None:
        self._problems = problems

    def problems(self, plan, *, pending_executions, outstanding_approval) -> list[str]:
        return list(self._problems)


class _State:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def add_user_message(self, text: str) -> None:
        self.messages.append(text)


def _agent(*, policy=None, verifier=None, completion_retries=1) -> SimpleNamespace:
    return SimpleNamespace(
        completion_policy=policy,
        task_plan=SimpleNamespace(task_id="task-1") if policy is not None else None,
        _pending_remaining_calls=[],
        _pending_confirmation=None,
        _completion_retries_left=completion_retries,
        answer_verifier=verifier,
        state=_State(),
    )


class _Handlers(dict):
    """Answers every effect kind, recording what the step asked for."""

    def __init__(self) -> None:
        super().__init__()
        self.effects: list[tuple] = []

    def __getitem__(self, kind):
        def handle(effect):
            self.effects.append(effect)
            if kind == "verify":
                return (False, "missing proof")
            if kind == "escalate":
                return True
            return None

        return handle


def _collect(gen):
    """Drive *gen* to completion, returning (effects, outcome)."""
    handlers = _Handlers()
    return handlers.effects, drive(gen, handlers)


def test_no_policy_and_no_verifier_accepts_without_effects():
    effects, outcome = _collect(accept_final_answer(
        _agent(), "done", iteration=0, verification_retries_left=1, escalated=False
    ))
    assert effects == []
    assert outcome.action == ACCEPT
    assert outcome.rejected is None


def test_completion_policy_rejection_retries_and_injects_a_message():
    agent = _agent(policy=_Policy(["step b pending"]))
    effects, outcome = _collect(accept_final_answer(
        agent, "done", iteration=3, verification_retries_left=1, escalated=False
    ))
    assert outcome.action == RETRY
    assert [e[1] for e in effects] == ["task.completion_rejected"]
    assert "step b pending" in agent.state.messages[0]
    assert agent._completion_retries_left == 0


def test_completion_policy_failure_stops_the_run():
    agent = _agent(policy=_Policy(["missing"]), completion_retries=0)
    effects, outcome = _collect(accept_final_answer(
        agent, "done", iteration=1, verification_retries_left=1, escalated=False
    ))
    assert outcome.action == FAIL
    assert [e[1] for e in effects] == ["task.completion_failed", "agent.error"]


def test_verifier_rejection_consumes_a_retry_and_escalates():
    agent = _agent(verifier=object())
    effects, outcome = _collect(accept_final_answer(
        agent, "answer", iteration=2, verification_retries_left=2, escalated=False
    ))
    kinds = [e[0] for e in effects]
    assert kinds == ["verify", "verification_failed", "emit", "escalate"]
    assert outcome.action == RETRY
    assert outcome.rejected == ("answer", "missing proof")
    assert outcome.verification_retries_left == 1
    assert outcome.escalated is True


def test_verifier_rejection_without_retries_asks_the_driver_to_raise():
    agent = _agent(verifier=object())
    effects, _outcome = _collect(accept_final_answer(
        agent, "answer", iteration=0, verification_retries_left=0, escalated=False
    ))
    assert effects[-1][0] == "raise_not_verified"
    assert effects[-1][1:] == ("answer", "missing proof")


def test_drive_returns_the_generator_value():
    def gen():
        yield ("emit", "a", {})
        return FinalAnswerOutcome(ACCEPT)

    seen = []
    outcome = drive(gen(), {"emit": lambda e: seen.append(e[1])})
    assert seen == ["a"]
    assert outcome.action == ACCEPT
