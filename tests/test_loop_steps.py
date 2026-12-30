"""Unit tests for the shared loop step generators (ADR-0010)."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import pytest

from kinetic_sdk.agent.budget import RunBudget
from kinetic_sdk.agent.effort import Effort
from kinetic_sdk.agent.loop_steps import (
    ACCEPT,
    FAIL,
    RETRY,
    STREAM_NOT_SUPPORTED,
    FinalAnswerOutcome,
    PendingConfirmationSignal,
    accept_final_answer,
    call_llm_step,
    check_budget_step,
    compact_context_step,
    drain_inbox_step,
    drive,
    drive_async,
    execute_tool_calls_parallel_step,
    execute_tool_calls_step,
    run_loop_step,
    tool_error_guidance_step,
)
from kinetic_sdk.agent.modes import AgentMode
from kinetic_sdk.conversation import ConversationState
from kinetic_sdk.llm import LLMResponse, ToolCall
from kinetic_sdk.tool import Tool, ToolResult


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


def test_drive_async_handles_sync_and_async_handlers():
    seen: list[str] = []

    def gen():
        yield ("sync_eff", "a")
        val = yield ("async_eff", "b")
        return val

    async def async_handler(effect):
        await asyncio.sleep(0)
        seen.append(effect[1])
        return "done"

    def sync_handler(effect):
        seen.append(effect[1])
        return None

    result = asyncio.run(
        drive_async(gen(), {"sync_eff": sync_handler, "async_eff": async_handler})
    )
    assert seen == ["a", "b"]
    assert result == "done"


def test_drain_inbox_step_drains_until_empty():
    state = ConversationState()
    agent = SimpleNamespace(state=state)
    inbox = iter([(True, "hi"), (True, "there"), (False, None)])
    events: list[tuple[str, dict[str, Any]]] = []
    drive(
        drain_inbox_step(agent),
        {
            "inbox_get_nowait": lambda _e: next(inbox),
            "emit": lambda e: events.append((e[1], e[2])),
        },
    )
    assert [m["content"] for m in state.messages] == ["hi", "there"]
    assert events == [
        ("agent.message_injected", {"message": "hi"}),
        ("agent.message_injected", {"message": "there"}),
    ]


def test_check_budget_step_under_and_over_budget():
    budget = RunBudget(max_llm_calls=1)
    events: list[tuple[str, dict[str, Any]]] = []
    handlers = {"emit": lambda e: events.append((e[1], e[2]))}

    assert drive(check_budget_step(SimpleNamespace(run_budget=budget)), handlers) is None
    assert events == []

    budget.record({"input_tokens": 1, "output_tokens": 1})
    stop = drive(check_budget_step(SimpleNamespace(run_budget=budget)), handlers)
    assert stop is not None and "budget exceeded" in stop
    assert len(events) == 1 and events[0][0] == "agent.budget_exceeded"


def test_compact_context_step_emits_compacted_event():
    class _FakeManager:
        _last_truncated_count = 2

        def should_compact(self, state, limit):
            return True

        def estimate_state_tokens(self, state):
            return len(state.messages) * 10

        def compact(self, state):
            new_state = ConversationState()
            new_state.add_user_message("summary")
            return new_state

    state = ConversationState()
    state.add_user_message("m1")
    state.add_user_message("m2")
    agent = SimpleNamespace(context_manager=_FakeManager(), state=state, model_context_limit=10)
    events: list[tuple[str, dict[str, Any]]] = []
    drive(
        compact_context_step(agent),
        {
            "run_blocking": lambda e: e[1](*e[2:]),
            "emit": lambda e: events.append((e[1], e[2])),
        },
    )
    assert len(agent.state.messages) == 1
    assert events[0][0] == "context.compacted"
    payload = events[0][1]
    assert payload["messages_before"] == 2
    assert payload["messages_after"] == 1
    assert payload["messages_removed"] == 1
    assert payload["tool_results_truncated"] == 2


def test_call_llm_step_stream_fallback_and_reasoning_effort():
    state = ConversationState(system_prompt="sys")
    state.add_user_message("[Recalled memories]\nremembered")
    state.add_user_message("go")
    agent = SimpleNamespace(
        validate_context=False,
        state=state,
        tool_schemas=lambda: [],
        _supports_effort=lambda: True,
        llm=SimpleNamespace(model="gpt-4o"),
    )
    seen_calls: list[tuple[str, dict[str, Any]]] = []
    events: list[tuple[str, dict[str, Any]]] = []
    recorded: list[LLMResponse] = []

    def _chat(e):
        seen_calls.append(("chat", e[4]))
        return LLMResponse(content="fallback ok", stop_reason="end_turn")

    def _stream(e):
        seen_calls.append(("stream", e[4]))
        return STREAM_NOT_SUPPORTED

    resp = drive(
        call_llm_step(agent, stream=True, effort=Effort.HIGH),
        {
            "emit": lambda e: events.append((e[1], e[2])),
            "llm_chat": _chat,
            "llm_chat_stream": _stream,
            "record_usage": lambda e: recorded.append(e[1]),
        },
    )
    assert resp.content == "fallback ok"
    assert seen_calls == [
        ("stream", {"reasoning_effort": "high"}),
        ("chat", {"reasoning_effort": "high"}),
    ]
    assert events[0][0] == "context.assembled"
    assert recorded == [resp]


def test_tool_error_guidance_step_triggers_and_resets():
    state = ConversationState()
    agent = SimpleNamespace(
        consecutive_tool_error_guidance=2,
        _consecutive_tool_errors=0,
        state=state,
    )
    events: list[tuple[str, dict[str, Any]]] = []
    handlers = {"emit": lambda e: events.append((e[1], e[2]))}

    drive(tool_error_guidance_step(agent, True), handlers)
    assert agent._consecutive_tool_errors == 1
    assert events == []

    drive(tool_error_guidance_step(agent, True), handlers)
    assert agent._consecutive_tool_errors == 0
    assert len(events) == 1 and events[0][0] == "agent.tool_error_guidance"
    assert "2 consecutive tool errors" in state.messages[-1]["content"]


def test_execute_tool_calls_step_cancel_and_pending_confirmation():
    class _CancelFlag:
        def __init__(self, initial: bool = False) -> None:
            self.value = initial

        def is_set(self) -> bool:
            return self.value

    state = ConversationState()
    agent = SimpleNamespace(
        parallel_tool_execution=False,
        _cancel_event=_CancelFlag(True),
        state=state,
        _tool_output_for_state=lambda _c, r: r.error or r.output,
        _pending_remaining_calls=[],
    )
    calls = [ToolCall("c1", "t", {})]
    any_err = drive(execute_tool_calls_step(agent, calls), {})
    assert any_err is True
    assert state.messages[-1]["content"][0]["is_error"] is True

    # Pending confirmation preserves full remaining suffix calls[index:] and checkpoints.
    state2 = ConversationState()
    agent2 = SimpleNamespace(
        parallel_tool_execution=False,
        _cancel_event=_CancelFlag(False),
        state=state2,
        _tool_output_for_state=lambda _c, r: r.error or r.output,
        _pending_remaining_calls=[],
    )
    calls2 = [ToolCall("c1", "safe", {}), ToolCall("c2", "risky", {}), ToolCall("c3", "tail", {})]
    marker = RuntimeError("confirm")
    checkpoints = 0

    def _exec_one(e):
        if e[1].id == "c2":
            return PendingConfirmationSignal(marker)
        return ToolResult(output="ok")

    def _save_cp(_e):
        nonlocal checkpoints
        checkpoints += 1

    def _reraise(e):
        raise e[1]

    with pytest.raises(RuntimeError, match="confirm"):
        drive(
            execute_tool_calls_step(agent2, calls2),
            {
                "emit": lambda _e: None,
                "execute_one": _exec_one,
                "emit_tool_call_finished": lambda _e: None,
                "save_pending_confirmation_checkpoint": _save_cp,
                "reraise": _reraise,
            },
        )
    assert checkpoints == 1
    assert [c.id for c in agent2._pending_remaining_calls] == ["c2", "c3"]


def test_execute_tool_calls_parallel_step_flushes_prefix_before_pending():
    class _DummyTool(Tool):
        name = "safe"
        description = "safe"
        thread_safe = True
        input_schema: dict[str, Any] = {"type": "object", "properties": {}}

        def execute(self, **kwargs: Any) -> ToolResult:
            return ToolResult(output="done")

    tool = _DummyTool()
    state = ConversationState()
    agent = SimpleNamespace(
        parallel_tool_execution=True,
        _cancel_event=SimpleNamespace(is_set=lambda: False),
        state=state,
        _tools={"safe": tool},
        _tool_output_for_state=lambda _c, r: r.error or r.output,
        _pending_remaining_calls=[],
    )
    calls = [ToolCall("c1", "safe", {}), ToolCall("c2", "risky", {}), ToolCall("c3", "safe", {})]
    marker = RuntimeError("confirm-parallel")
    order: list[str] = []

    def _prepare(e):
        if e[1].id == "c2":
            return PendingConfirmationSignal(marker)
        return (tool, {}, None)

    def _dispatch(e):
        order.append("dispatch")
        return ({0: ToolResult(output="prefix ok")}, {0: {}})

    def _save_cp(_e):
        order.append("checkpoint")

    def _reraise(e):
        order.append("reraise")
        raise e[1]

    with pytest.raises(RuntimeError, match="confirm-parallel"):
        drive(
            execute_tool_calls_parallel_step(agent, calls),
            {
                "emit": lambda _e: None,
                "prepare_call": _prepare,
                "dispatch_parallel": _dispatch,
                "retry_transient_tool": lambda e: e[4],
                "finalize_call": lambda _e: None,
                "emit_tool_call_finished": lambda _e: None,
                "save_pending_confirmation_checkpoint": _save_cp,
                "reraise": _reraise,
            },
        )
    assert order == ["dispatch", "checkpoint", "reraise"]
    assert [c.id for c in agent._pending_remaining_calls] == ["c2", "c3"]
    assert state.messages[-1]["content"][0]["tool_use_id"] == "c1"


def test_run_loop_step_tool_then_answer_and_max_iterations():
    state = ConversationState()
    agent = SimpleNamespace(
        max_iterations=3,
        max_verification_retries=0,
        _cancel_event=SimpleNamespace(is_set=lambda: False),
        mode=AgentMode.MAX,
        context_manager=None,
        model_context_limit=1000,
        _run_id="r1",
        _first_user_message=lambda: "hi",
        run_budget=None,
        reflection_on_error=False,
        _pending_reflection=False,
        _system_prompt_append=lambda _h: None,
        effort_policy=None,
        validate_context=False,
        state=state,
        tool_schemas=lambda: [],
        _supports_effort=lambda: False,
        _assistant_content=lambda r: r.content or [{"type": "tool_use", "id": "c1", "name": "t", "input": {}}],
        parallel_tool_execution=False,
        _tool_output_for_state=lambda _c, r: r.output,
        consecutive_tool_error_guidance=0,
        _consecutive_tool_errors=0,
        _stop_reason=None,
    )
    responses = iter(
        [
            LLMResponse(tool_calls=[ToolCall("c1", "t", {})], stop_reason="tool_use"),
            LLMResponse(content="final!", stop_reason="end_turn"),
        ]
    )
    events: list[str] = []
    handlers = {
        "wait_pause": lambda _e: None,
        "maybe_replan": lambda _e: None,
        "emit": lambda e: events.append(e[1]),
        "trigger_hooks": lambda _e: [],
        "llm_chat": lambda _e: next(responses),
        "record_usage": lambda _e: None,
        "accept_final_answer": lambda _e: FinalAnswerOutcome(ACCEPT),
        "persist_state": lambda _e: None,
        "execute_one": lambda _e: ToolResult(output="ok"),
        "emit_tool_call_finished": lambda _e: None,
        "run_autonomy_round": lambda _e: None,
        "inbox_get_nowait": lambda _e: (False, None),
        "maybe_escalate": lambda e: e[3],
    }
    assert drive(run_loop_step(agent), handlers) == "final!"
    assert "agent.tool_call_started" in events

    # Hit max_iterations
    agent.max_iterations = 1
    agent._stop_reason = None
    handlers["llm_chat"] = lambda _e: LLMResponse(
        tool_calls=[ToolCall("c2", "t", {})], stop_reason="tool_use"
    )
    events.clear()
    drive(run_loop_step(agent), handlers)
    assert agent._stop_reason == "max_iterations"
    assert events[-1] == "agent.error"
