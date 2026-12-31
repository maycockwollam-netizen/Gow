"""Loop steps of the agent run, written ONCE for both runtimes (ADR-0010).

The loop body is otherwise duplicated: the sync agent blocks, the async one
awaits, so each step that touches the outside world differs. This module
expresses each step as a *generator of effects*: the step yields a tuple
describing what it needs (``("emit", event, payload)``), the driver performs
it with its own runtime and sends the result back with ``gen.send(value)``.
The decisions themselves (which retry, which message, which event, batch
ordering, pending-confirmation suffixes) therefore exist in exactly one place.

Keep this module free of ``asyncio``/``threading`` imports and free of
cross-engine internal submodule imports — the drivers own runtime mechanics.
"""

from __future__ import annotations

import inspect
import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Callable, Generator, Mapping, TypeVar

from kinetic_sdk.agent.checkpoint import checkpoint_runtime_state
from kinetic_sdk.agent.checkpoint_store import CheckpointRecord
from kinetic_sdk.agent.effort import Effort, EffortContext
from kinetic_sdk.agent.engine_integration import record_execution_feedback
from kinetic_sdk.agent.execution import enforce_parallel_thread_safety
from kinetic_sdk.agent.orchestrator import budget_check
from kinetic_sdk.agent.structured import DEFAULT_STRUCTURED_RETRIES, OUTPUT_SCHEMA_TOOL
from kinetic_sdk.agent.task import (
    StepStatus,
    TaskStatus,
    TaskTransitionError,
    transition_task,
)
from kinetic_sdk.context import assemble_request, validate_state
from kinetic_sdk.hooks import HookContext, HookPoint
from kinetic_sdk.llm import LLMResponse, ToolCall
from kinetic_sdk.security import redact_secrets
from kinetic_sdk.tool import Tool, ToolResult

logger = logging.getLogger(__name__)

_T = TypeVar("_T")

__all__ = [
    "ACCEPT",
    "FAIL",
    "RETRY",
    "STREAM_NOT_SUPPORTED",
    "Effect",
    "FinalAnswerOutcome",
    "PendingConfirmationSignal",
    "accept_final_answer",
    "call_llm_step",
    "check_budget_step",
    "check_context_integrity_step",
    "compact_context_step",
    "drain_inbox_step",
    "drive",
    "drive_async",
    "execute_tool_calls_parallel_step",
    "execute_tool_calls_step",
    "finalize_task_outcome",
    "journal_approval_paused",
    "record_usage_step",
    "run_loop_step",
    "tool_error_guidance_step",
    "write_task_checkpoint",
]

ACCEPT = "accept"
RETRY = "retry"
FAIL = "fail"

#: Sentinel returned by a driver's ``llm_chat_stream`` handler when the bound
#: LLM client raises ``NotImplementedError`` for streaming.
STREAM_NOT_SUPPORTED = object()

#: Prompt suffix appended (request-local, NOT into history) to the LLM call
#: right after a turn whose tool batch failed. It nudges the model to
#: diagnose before retrying instead of repeating the same failing call.
_REFLECTION_INSTRUCTION = (
    "REFLECTION — your previous tool call(s) failed. Before acting again:\n"
    "1. State the likely cause (missing precondition, bad arguments, capacity).\n"
    "2. State what you will change.\n"
    "Do not repeat the exact failing call with the same arguments."
)

#: One step effect tuple, e.g. ("emit", event, payload) | ("verify", answer).
Effect = tuple[Any, ...]


@dataclass(frozen=True)
class PendingConfirmationSignal:
    """Wrapper telling a loop step that a driver caught ``PendingConfirmationError``.

    Keeps ``loop_steps`` free of ``kinetic_sdk.replay`` imports while letting
    the shared sequential/parallel batch logic own suffix bookkeeping and
    checkpoint ordering.
    """

    exc: BaseException


@dataclass(frozen=True)
class FinalAnswerOutcome:
    """What the loop should do with the final answer the model produced."""

    action: str
    feedback: str = ""
    rejected: tuple[str, str] | None = None
    verification_retries_left: int = 0
    escalated: bool = False


def drive(
    gen: Generator[Effect, Any, _T],
    handlers: Mapping[str, Callable[[Effect], Any]],
) -> _T:
    """Run *gen*, performing each effect with synchronous *handlers*."""
    value: Any = None
    while True:
        try:
            effect = gen.send(value)
        except StopIteration as stop:
            return stop.value
        value = handlers[effect[0]](effect)


async def drive_async(
    gen: Generator[Effect, Any, _T],
    handlers: Mapping[str, Callable[[Effect], Any]],
) -> _T:
    """Run *gen*, awaiting awaitable *handlers* without importing ``asyncio``."""
    value: Any = None
    while True:
        try:
            effect = gen.send(value)
        except StopIteration as stop:
            return stop.value
        result = handlers[effect[0]](effect)
        value = await result if inspect.isawaitable(result) else result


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


def drain_inbox_step(agent: Any) -> Generator[Effect, Any, None]:
    """Append queued user messages at a replay-valid boundary."""
    while True:
        has_message, message = yield ("inbox_get_nowait",)
        if not has_message:
            return
        agent.state.add_user_message(message)
        yield ("emit", "agent.message_injected", {"message": message})


def check_budget_step(agent: Any) -> Generator[Effect, Any, str | None]:
    """Check the run budget before an LLM call, emitting on exhaustion."""
    details, stop_text = budget_check(agent.run_budget)
    if stop_text is not None:
        logger.warning("Run budget exceeded: %s", stop_text)
        yield ("emit", "agent.budget_exceeded", details or {})
        return stop_text
    return None


def compact_context_step(agent: Any) -> Generator[Effect, Any, None]:
    """Compact conversation history before an LLM call when over threshold."""
    manager = agent.context_manager
    if manager is None:
        return
    should = yield ("run_blocking", manager.should_compact, agent.state, agent.model_context_limit)
    if not should:
        return
    before = len(agent.state.messages)
    tokens_before = yield ("run_blocking", manager.estimate_state_tokens, agent.state)
    started = time.perf_counter()
    agent.state = yield ("run_blocking", manager.compact, agent.state)
    duration_ms = (time.perf_counter() - started) * 1000.0
    after = len(agent.state.messages)
    tokens_after = yield ("run_blocking", manager.estimate_state_tokens, agent.state)
    logger.info("Context compacted: %d -> %d messages", before, after)
    yield (
        "emit",
        "context.compacted",
        {
            "manager": type(manager).__name__,
            "messages_before": before,
            "messages_after": after,
            "messages_removed": before - after,
            "estimated_tokens_before": tokens_before,
            "estimated_tokens_after": tokens_after,
            "duration_ms": duration_ms,
            "tool_results_truncated": getattr(manager, "_last_truncated_count", 0),
        },
    )


def check_context_integrity_step(agent: Any) -> Generator[Effect, Any, list[str]]:
    """Validate conversation-history integrity without mutating state."""
    problems = validate_state(agent.state)
    if problems:
        agent._context_integrity_failures += 1
        redacted = [redact_secrets(problem) for problem in problems]
        yield (
            "emit",
            "context.integrity_failed",
            {
                "problems": redacted,
                "count": len(redacted),
                "total_failures": agent._context_integrity_failures,
            },
        )
        logger.warning("Context integrity check failed: %s", "; ".join(redacted))
    return problems


def call_llm_step(
    agent: Any,
    *,
    stream: bool = False,
    system_append: str | None = None,
    effort: Effort | None = None,
) -> Generator[Effect, Any, LLMResponse]:
    """Assemble context, invoke LLM (with optional streaming), and record usage."""
    if agent.validate_context:
        yield from check_context_integrity_step(agent)
    system, messages, assembly_stats = assemble_request(agent.state, task_append=system_append)
    if assembly_stats["summary"] or assembly_stats["memory"]:
        yield ("emit", "context.assembled", assembly_stats)
    tools = agent.tool_schemas() or None
    extra_kwargs: dict[str, Any] = {}
    if effort is not None and agent._supports_effort():
        extra_kwargs["reasoning_effort"] = effort.value
    if not stream:
        response = yield ("llm_chat", messages, tools, system, extra_kwargs)
        yield ("record_usage", response)
        return response
    final = yield ("llm_chat_stream", messages, tools, system, extra_kwargs)
    if final is STREAM_NOT_SUPPORTED:
        logger.warning(
            "%s does not support streaming; falling back to chat()",
            type(agent.llm).__name__,
        )
        response = yield ("llm_chat", messages, tools, system, extra_kwargs)
        yield ("record_usage", response)
        return response
    if final is None:
        final = LLMResponse(content="", stop_reason="end_turn")
    yield ("record_usage", final)
    return final


def tool_error_guidance_step(agent: Any, any_error: bool) -> Generator[Effect, Any, None]:
    """Nudge the model to change strategy after repeated consecutive tool errors."""
    if agent.consecutive_tool_error_guidance <= 0:
        agent._consecutive_tool_errors = 0
        return
    if not any_error:
        agent._consecutive_tool_errors = 0
        return
    agent._consecutive_tool_errors += 1
    if agent._consecutive_tool_errors < agent.consecutive_tool_error_guidance:
        return
    agent.state.add_user_message(
        f"You have encountered {agent._consecutive_tool_errors} consecutive tool errors. "
        "Stop repeating the same failing approach. Inspect the latest tool error and "
        "check preconditions (file contents, paths, permissions, availability), then "
        "change strategy: try a different tool, different arguments, or a smaller step."
    )
    yield (
        "emit",
        "agent.tool_error_guidance",
        {"consecutive_errors": agent._consecutive_tool_errors},
    )
    agent._consecutive_tool_errors = 0


def _record_parallel_batch_step(
    agent: Any,
    calls: list[ToolCall],
    pending: list[tuple[int, ToolCall, Tool, dict[str, Any]]],
    early_or_skip: dict[int, ToolResult],
    skipped: set[int],
) -> Generator[Effect, Any, bool]:
    """Dispatch gated parallel calls via driver and record results in call order."""
    any_error = False
    executed: dict[int, ToolResult] = {}
    executed_args: dict[int, dict[str, Any]] = {}
    if pending:
        executed, executed_args = yield ("dispatch_parallel", pending)

    for i, call in enumerate(calls):
        if i in early_or_skip:
            result = early_or_skip[i]
            any_error = any_error or result.is_error
            if i not in skipped:
                yield ("emit_tool_call_finished", call, result)
            agent.state.add_tool_result(
                call.id, agent._tool_output_for_state(call, result), is_error=result.is_error
            )
            continue
        result = yield (
            "retry_transient_tool",
            call,
            agent._tools[call.name],
            executed_args[i],
            executed[i],
        )
        any_error = any_error or result.is_error
        yield ("finalize_call", call, executed_args[i], result)
        yield ("emit_tool_call_finished", call, result)
        agent.state.add_tool_result(
            call.id, agent._tool_output_for_state(call, result), is_error=result.is_error
        )
    return any_error


def execute_tool_calls_parallel_step(
    agent: Any, calls: list[ToolCall]
) -> Generator[Effect, Any, bool]:
    """Gate calls in order, enforce thread safety, then dispatch concurrently."""
    early_or_skip: dict[int, ToolResult] = {}
    skipped: set[int] = set()
    pending: list[tuple[int, ToolCall, Tool, dict[str, Any]]] = []

    for i, call in enumerate(calls):
        if agent._cancel_event.is_set():
            early_or_skip[i] = ToolResult(error="skipped: run cancelled")
            skipped.add(i)
            continue
        yield ("emit", "agent.tool_call_started", {"name": call.name, "id": call.id})
        prepared = yield ("prepare_call", call)
        if isinstance(prepared, PendingConfirmationSignal):
            yield from _record_parallel_batch_step(agent, calls[:i], pending, early_or_skip, skipped)
            agent._pending_remaining_calls = calls[i:]
            yield ("save_pending_confirmation_checkpoint",)
            yield ("reraise", prepared.exc)
            return True
        tool, arguments, early = prepared
        if early is not None:
            early_or_skip[i] = early
        else:
            if tool is None:  # pragma: no cover - _prepare_call guarantees it
                raise RuntimeError("internal invariant: prepared call without a tool")
            pending.append((i, call, tool, arguments))

    if agent.parallel_tool_execution:
        enforce_parallel_thread_safety(tool for _, _, tool, _ in pending)

    return (yield from _record_parallel_batch_step(agent, calls, pending, early_or_skip, skipped))


def execute_tool_calls_step(
    agent: Any, calls: list[ToolCall]
) -> Generator[Effect, Any, bool]:
    """Execute a tool batch sequentially or concurrently in call order."""
    if agent.parallel_tool_execution and len(calls) > 1:
        return (yield from execute_tool_calls_parallel_step(agent, calls))
    any_error = False
    for index, call in enumerate(calls):
        if agent._cancel_event.is_set():
            result = ToolResult(error="skipped: run cancelled")
            agent.state.add_tool_result(
                call.id, agent._tool_output_for_state(call, result), is_error=True
            )
            any_error = True
            continue
        yield ("emit", "agent.tool_call_started", {"name": call.name, "id": call.id})
        outcome = yield ("execute_one", call)
        if isinstance(outcome, PendingConfirmationSignal):
            agent._pending_remaining_calls = calls[index:]
            yield ("save_pending_confirmation_checkpoint",)
            yield ("reraise", outcome.exc)
            return True
        result = outcome
        any_error = any_error or result.is_error
        yield ("emit_tool_call_finished", call, result)
        agent.state.add_tool_result(
            call.id, agent._tool_output_for_state(call, result), is_error=result.is_error
        )
    return any_error


def run_loop_step(
    agent: Any,
    *,
    stream: bool = False,
    output_schema: dict[str, Any] | None = None,
    structured_retries: int | None = None,
) -> Generator[Effect, Any, str]:
    """Core tool-calling loop shared by ``Agent`` and ``AsyncAgent`` (ADR-0010)."""
    final_text = ""
    iteration = 0
    escalated = False
    last_had_tool_calls = False
    retries_left = (
        DEFAULT_STRUCTURED_RETRIES if structured_retries is None else structured_retries
    )
    verification_retries_left = agent.max_verification_retries
    rejected_answer: tuple[str, str] | None = None
    while iteration < agent.max_iterations:
        yield ("wait_pause",)
        if agent._cancel_event.is_set():
            logger.info("Agent run cancelled at iteration %d", iteration)
            yield ("emit", "agent.cancelled", {"iteration": iteration})
            return final_text
        yield ("maybe_replan",)
        yield ("emit", "agent.turn_started", {"iteration": iteration, "mode": agent.mode.value})
        yield from compact_context_step(agent)
        hook_results = yield (
            "trigger_hooks",
            HookPoint.BEFORE_LLM_CALL,
            HookContext(
                point=HookPoint.BEFORE_LLM_CALL,
                run_id=agent._run_id,
                iteration=iteration,
                user_message=agent._first_user_message(),
            ),
        )
        if agent._cancel_event.is_set():
            logger.info("Agent run cancelled at iteration %d", iteration)
            yield ("emit", "agent.cancelled", {"iteration": iteration})
            return final_text
        budget_stop = yield from check_budget_step(agent)
        if budget_stop is not None:
            return budget_stop
        reflect_this_turn = agent.reflection_on_error and agent._pending_reflection
        agent._pending_reflection = False
        system_append = agent._system_prompt_append(hook_results)
        if reflect_this_turn:
            system_append = (
                f"{system_append}\n\n{_REFLECTION_INSTRUCTION}"
                if system_append
                else _REFLECTION_INSTRUCTION
            )
            yield ("emit", "agent.reflection_prompted", {})
        effort: Effort | None = None
        if agent.effort_policy is not None:
            effort = agent.effort_policy.effort_for(
                EffortContext(
                    iteration=iteration,
                    previous_had_tool_calls=last_had_tool_calls,
                )
            )
        response = yield from call_llm_step(
            agent, stream=stream, system_append=system_append, effort=effort
        )
        yield (
            "trigger_hooks",
            HookPoint.AFTER_LLM_CALL,
            HookContext(
                point=HookPoint.AFTER_LLM_CALL,
                run_id=agent._run_id,
                iteration=iteration,
                llm_response=response,
            ),
        )
        agent.state.add_assistant(agent._assistant_content(response))
        if response.reasoning_text:
            yield (
                "emit",
                "agent.reasoning_trace",
                {"text": response.reasoning_text, "iteration": iteration},
            )
        yield (
            "emit",
            "agent.llm_response",
            {"tool_calls": len(response.tool_calls), "stop_reason": response.stop_reason},
        )

        structured_call = next(
            (call for call in response.tool_calls if call.name == OUTPUT_SCHEMA_TOOL),
            None,
        )
        final_answer: str | None = None
        if structured_call is not None:
            if output_schema is None:  # pragma: no cover - respond implies a schema
                raise RuntimeError(
                    "internal invariant: respond tool emitted without an output_schema"
                )
            final_answer = json.dumps(structured_call.arguments)
            agent.state.add_tool_result(structured_call.id, "answer recorded", is_error=False)
            for call in response.tool_calls:
                if call.id != structured_call.id:
                    agent.state.add_tool_result(
                        call.id, "skipped: answer submitted via respond", is_error=True
                    )
            decision = yield ("check_structured", output_schema, final_answer, retries_left)
            if decision == "retry":
                retries_left -= 1
                iteration += 1
                continue
        elif not response.tool_calls:
            final_answer = response.content
            if output_schema is not None:
                decision = yield ("check_structured", output_schema, final_answer, retries_left)
                if decision == "retry":
                    retries_left -= 1
                    iteration += 1
                    continue

        if final_answer is not None:
            final_text = final_answer
            outcome = yield (
                "accept_final_answer",
                final_answer,
                iteration,
                verification_retries_left,
                escalated,
            )
            verification_retries_left = outcome.verification_retries_left
            escalated = outcome.escalated
            if outcome.action == FAIL:
                return final_text
            if outcome.action == RETRY:
                rejected_answer = outcome.rejected
                iteration += 1
                continue
            rejected_answer = None
            yield ("persist_state",)
            break

        any_error = yield from execute_tool_calls_step(agent, response.tool_calls)
        last_had_tool_calls = bool(response.tool_calls)
        agent._pending_reflection = any_error
        autonomy_action = yield (
            "run_autonomy_round",
            agent._first_user_message() or "Continue the current task",
            "round",
        )
        if autonomy_action is not None and autonomy_action.action == "stop":
            yield ("emit", "agent.autonomy_stop", {"stage": "round", "iteration": iteration})
            return final_text
        yield from tool_error_guidance_step(agent, any_error)
        yield ("persist_state",)

        if agent._stop_reason is not None:
            yield (
                "emit",
                "agent.error",
                {"reason": agent._stop_reason, "iteration": iteration},
            )
            return final_text

        yield from drain_inbox_step(agent)
        yield ("wait_pause",)
        if agent._cancel_event.is_set():
            logger.info("Agent run cancelled after tool calls at iteration %d", iteration)
            yield ("emit", "agent.cancelled", {"iteration": iteration})
            return final_text

        escalated = yield ("maybe_escalate", iteration, any_error, escalated)
        iteration += 1
    else:
        if rejected_answer is not None:
            yield ("raise_not_verified", rejected_answer[0], rejected_answer[1])
        logger.warning("Agent hit max_iterations=%d", agent.max_iterations)
        agent._stop_reason = "max_iterations"
        yield (
            "emit",
            "agent.error",
            {"reason": "max_iterations", "iterations": agent.max_iterations},
        )
    return final_text


def record_usage_step(
    agent: Any, response: LLMResponse
) -> Generator[Effect, Any, None]:
    """Fold one LLM turn's usage into budget + agent accumulator and emit a delta."""
    if agent.run_budget is not None:
        # Count the call even when the provider reports no usage, so a
        # call-limited budget cannot be bypassed by a usage-silent client.
        agent.run_budget.record(response.usage)
    if not response.usage:
        return
    agent.usage.record(response.usage)
    yield ("emit", "llm.usage", {"usage": dict(response.usage)})


def write_task_checkpoint(agent: Any) -> tuple[str, dict[str, Any]] | None:
    """Persist a durable checkpoint of the active task plan (fail-soft).

    Returns an optional ``(event_name, payload)`` failure notification for callers
    that emit telemetry on checkpoint write errors.
    """
    if agent.checkpoint_store is None or agent.task_plan is None:
        return None
    try:
        completed = [
            step.step_id
            for step in agent.task_plan.steps
            if step.status is StepStatus.COMPLETED
        ]
        pending = [
            step.step_id
            for step in agent.task_plan.steps
            if step.status is not StepStatus.COMPLETED
        ]
        journal_seq = 0
        if agent.journal is not None:
            entries = agent.journal.entries()
            journal_seq = entries[-1].sequence if entries else 0
        record = CheckpointRecord.from_plan(
            task_id=agent.task_plan.task_id,
            plan=agent.task_plan.to_dict(),
            plan_revision=agent.task_plan.revision,
            completed_steps=completed,
            pending_steps=pending,
            runtime_state=checkpoint_runtime_state(agent),
            session_id=agent.session_id,
            journal_sequence=journal_seq,
        )
        saved_id = agent.checkpoint_store.save(record)
        if agent._journal_recorder is not None:
            agent._journal_recorder.checkpoint_created(saved_id, journal_seq)
        return None
    except Exception as exc:  # noqa: BLE001 - durability is best-effort
        logger.warning("Failed to write task checkpoint: %s", exc)
        return (
            "agent.checkpoint_failed",
            {"error": redact_secrets(f"{type(exc).__name__}: {exc}")},
        )


def journal_approval_paused(agent: Any) -> None:
    """Record the durable confirmation pause before raising to the caller."""
    if agent._journal_recorder is None or agent._pending_confirmation is None:
        return
    call, _arguments, decision = agent._pending_confirmation
    agent._journal_recorder.approval_requested(
        call.name,
        reason=decision.reason or "requires confirmation",
    )


def finalize_task_outcome(
    agent: Any, outcome: str, final_text: str | None = None
) -> None:
    """Transition the active task plan, journal, and execution feedback on run end."""
    if agent.task_plan is not None:
        if outcome == "completed":
            try:
                agent.task_plan = transition_task(
                    agent.task_plan, TaskStatus.COMPLETED, reason="run completed"
                )
            except TaskTransitionError:
                agent.task_plan = transition_task(
                    agent.task_plan,
                    TaskStatus.FAILED,
                    reason="steps incomplete at run end",
                )
                outcome = "failed"
        else:
            target = (
                TaskStatus.CANCELLED if outcome == "cancelled" else TaskStatus.FAILED
            )
            agent.task_plan = transition_task(agent.task_plan, target, reason=outcome)
    if agent._journal_recorder is not None:
        if outcome == "completed":
            agent._journal_recorder.task_completed(final_text)
        elif outcome == "cancelled":
            agent._journal_recorder.task_cancelled()
        else:
            agent._journal_recorder.task_failed(outcome)
    kind = {
        "completed": "task_completed",
        "cancelled": "task_cancelled",
    }.get(outcome, "task_failed")
    try:
        agent.exec_result = record_execution_feedback(agent, kind=kind)
    except Exception:  # noqa: BLE001 - feedback is advisory
        logger.exception("Execution feedback failed")


