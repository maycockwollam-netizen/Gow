"""Async sub-agent spawning: the async twin of ``delegation.py``.

Same three locked design decisions as the sync path (full tool/policy
inheritance, no depth cap, budget + circuit breaker instead of depth),
same context-isolation rule (fresh conversation, one ``task_prompt`` in,
one final message out). Only the mechanics differ: the sub-agent is an
:class:`~kinetic_sdk.agent.async_agent.AsyncAgent`, its LLM client is
wrapped in :class:`_GuardedAsyncLLMClient`, and the run is awaited.

The guard charges every requested tool call to the SHARED tree budget and
the per-agent breaker inside ``chat()`` — the async loop re-raises out of
``_call_llm`` just like the sync one, so guardrails still fail fast, and
``AsyncDelegateTool`` one level up converts the failure into an error
``ToolResult``.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from kinetic_sdk.agent import async_agent_id_for, set_async_agent_id
from kinetic_sdk.agent.async_agent import AsyncAgent
from kinetic_sdk.conversation.state import ConversationState
from kinetic_sdk.event.bus import Event
from kinetic_sdk.llm.client import (
    AsyncLLMClient,
    LLMClient,
)
from kinetic_sdk.security import redact_secrets
from kinetic_sdk.subagent.budget import (
    DEFAULT_MAX_CONSECUTIVE_REPEATS,
    RepetitionCircuitBreaker,
    SpawnBudget,
)
from kinetic_sdk.subagent.delegation import (
    DelegationResult,
    SubagentStatus,
    _status_from_data,
)
from kinetic_sdk.subagent.exceptions import (
    BudgetExceededError,
    RepetitionLimitError,
    SubagentError,
    SubagentTimeoutError,
)
from kinetic_sdk.subagent.guard import (
    _GuardedAsyncLLMClient,
)
from kinetic_sdk.subagent.manifest import SubagentSpec

logger = logging.getLogger(__name__)

#: Factory building a client for ``SubagentSpec.model`` when it differs
#: from the parent's. The result may be either client flavour — AsyncAgent
#: wraps sync clients automatically.
AsyncLLMFactory = Callable[[str], AsyncLLMClient | LLMClient]


def spawn_async_subagent(
    parent_agent: AsyncAgent,
    spec: SubagentSpec,
    budget: SpawnBudget,
    *,
    max_consecutive_repeats: int = DEFAULT_MAX_CONSECUTIVE_REPEATS,
    llm_factory: AsyncLLMFactory | None = None,
    context: str | None = None,
    _base_llm_override: AsyncLLMClient | None = None,
    isolate_tools: bool = False,
    resume_state: ConversationState | None = None,
    resume_agent_id: str | None = None,
    task_preview: str | None = None,
) -> AsyncAgent:
    """Build the async sub-agent for *spec* (does NOT run it).

    Mirrors :func:`~kinetic_sdk.subagent.delegation.spawn_subagent`:
    inherits tools/policy/audit/bus/hooks/classifier/context from the
    parent, enforces ``spec.tools`` allowlist when set, clones both
    ``AsyncDelegateTool`` and ``AsyncDelegateBatchTool``, gets a fresh (or
    resumed) :class:`ConversationState` with the spec's own system prompt,
    is audit-logged as ``subagent_spawn``, and publishes ``subagent.spawned``
    on the shared bus.
    """
    base_llm = (
        _base_llm_override
        if _base_llm_override is not None
        else parent_agent.llm
    )
    if isinstance(base_llm, _GuardedAsyncLLMClient):
        base_llm = base_llm.inner
    requested_model = spec.model or getattr(base_llm, "model", None)
    if llm_factory is not None:
        if requested_model is None:
            raise SubagentError(
                f"Sub-agent {spec.name!r} cannot use llm_factory because the "
                "parent client has no model name"
            )
        built = llm_factory(requested_model)
        if not isinstance(built, AsyncLLMClient):
            from kinetic_sdk.llm.async_client import SyncToAsyncLLMClient

            built = SyncToAsyncLLMClient(built)
        base_llm = built
    elif spec.model is not None and spec.model != getattr(base_llm, "model", None):
        raise SubagentError(
            f"Sub-agent {spec.name!r} requests model {spec.model!r}, which "
            "differs from the parent's model; pass llm_factory to build a "
            "client for it (or leave spec.model=None to inherit)"
        )

    resumed = resume_state is not None
    agent_id = (resume_agent_id or "").strip() or uuid.uuid4().hex
    guarded_llm = _GuardedAsyncLLMClient(
        base_llm,
        budget=budget,
        breaker=RepetitionCircuitBreaker(max_consecutive_repeats),
        agent_id=agent_id,
    )

    # Imported lazily: async_tool.py / async_batch_tool.py import this module.
    from kinetic_sdk.files.tool import FileTool
    from kinetic_sdk.subagent.async_batch_tool import AsyncDelegateBatchTool
    from kinetic_sdk.subagent.async_tool import AsyncDelegateTool

    tools: list[Any] = []
    delegate_clones: list[AsyncDelegateTool | AsyncDelegateBatchTool] = []
    file_tool_clones: list[Any] = []

    for tool in parent_agent._tools.values():  # noqa: SLF001 - intra-SDK access
        if isinstance(tool, (AsyncDelegateTool, AsyncDelegateBatchTool)):
            clone = tool._clone_for(budget)  # noqa: SLF001
            delegate_clones.append(clone)
            tools.append(clone)
        elif isinstance(tool, FileTool):
            file_clone = tool._clone_for()  # noqa: SLF001
            file_tool_clones.append(file_clone)
            tools.append(file_clone)
        elif not isolate_tools or getattr(tool, "thread_safe", False):
            tools.append(tool)
        else:
            try:
                tools.append(tool.clone_for_subagent())
            except NotImplementedError as exc:
                raise SubagentError(
                    f"Tool {tool.name!r} cannot be shared across sub-agents: "
                    "it has no thread_safe=True declaration and does not "
                    f"implement clone_for_subagent(). {exc}"
                ) from exc

    if spec.tools:
        # Single authentication layer (parity with sync spawn_subagent):
        # keep ONLY the tools explicitly named in spec.tools.
        allowed = set(spec.tools)
        tools = [tool for tool in tools if getattr(tool, "name", "") in allowed]
        retained_ids = {id(t) for t in tools}
        delegate_clones = [c for c in delegate_clones if id(c) in retained_ids]
        file_tool_clones = [c for c in file_tool_clones if id(c) in retained_ids]

    if resume_state is not None:
        child_state = resume_state
        if not child_state.system_prompt:
            child_state.system_prompt = spec.system_prompt
    else:
        child_state = ConversationState(
            system_prompt=spec.system_prompt,
            messages=[{"role": "user", "content": context}] if context else [],
        )

    sub_agent = AsyncAgent(
        llm=guarded_llm,
        tools=tools,
        state=child_state,
        event_bus=parent_agent.event_bus,
        classifier=parent_agent.classifier,
        max_iterations=parent_agent._max_iterations_override,  # noqa: SLF001
        context_manager=parent_agent.context_manager,
        model_context_limit=parent_agent.model_context_limit,
        permission_policy=parent_agent.permission_policy,
        audit_logger=parent_agent.audit_logger,
        observability_logger=None,
        hooks=parent_agent.hooks,
    )
    for clone in delegate_clones:
        clone.bind(sub_agent)
    for file_clone in file_tool_clones:
        file_clone.bind(sub_agent, owner_id=agent_id)

    set_async_agent_id(sub_agent, agent_id)
    _audit_spawn_async(
        parent_agent,
        spec,
        agent_id=agent_id,
        model=guarded_llm.model,
        budget=budget,
    )
    sub_agent.event_bus.publish(
        Event(
            type="subagent.spawned",
            payload={
                "spec_name": spec.name,
                "agent_id": agent_id,
                "parent_agent_id": async_agent_id_for(parent_agent),
                "model": guarded_llm.model or "",
                "task_preview": (task_preview or "")[:160],
                "tools": [getattr(t, "name", "") for t in tools],
                "resumed": resumed,
            },
            source="subagent",
        )
    )
    return sub_agent


def _audit_spawn_async(
    parent_agent: AsyncAgent,
    spec: SubagentSpec,
    *,
    agent_id: str,
    model: str | None,
    budget: SpawnBudget,
) -> None:
    parent_agent.audit_logger.log_event(
        "subagent_spawn",
        spec.name,
        datetime.now(timezone.utc),
        parent_agent_id=async_agent_id_for(parent_agent),
        agent_id=agent_id,
        spec_name=spec.name,
        model=model,
        budget_used=budget.used,
        budget_max=budget.max_total_tool_calls,
    )


def _audit_finish_async(
    parent_agent: AsyncAgent,
    spec: SubagentSpec,
    agent_id: str,
    outcome: str,
    detail: str,
) -> None:
    parent_agent.audit_logger.log_event(
        "subagent_finished",
        spec.name,
        datetime.now(timezone.utc),
        agent_id=agent_id,
        spec_name=spec.name,
        outcome=outcome,
        detail=detail,
    )


def _emit_subagent_finished(
    parent_agent: AsyncAgent,
    sub_agent: AsyncAgent,
    spec: SubagentSpec,
    *,
    agent_id: str,
    status: str,
    started_at: float,
    summary: str = "",
    error: str | None = None,
) -> None:
    if parent_agent.event_bus is None:
        return
    duration_ms = max(1, int((time.perf_counter() - started_at) * 1000))
    usage_snap = sub_agent.usage.snapshot()
    tokens = int(usage_snap.input_tokens) + int(usage_snap.output_tokens)
    cost_usd = float(usage_snap.cost_usd)
    parent_agent.event_bus.publish(
        Event(
            type="subagent.finished",
            payload={
                "spec_name": spec.name,
                "agent_id": agent_id,
                "parent_agent_id": async_agent_id_for(parent_agent),
                "model": getattr(sub_agent.llm, "model", "") or "",
                "status": status,
                "duration_ms": duration_ms,
                "tokens": tokens,
                "cost_usd": round(cost_usd, 6),
                "summary": redact_secrets(summary)[:400] if summary else "",
                "error": redact_secrets(error)[:300] if error else None,
            },
            source="subagent",
        )
    )


async def run_async_subagent(
    parent_agent: AsyncAgent,
    spec: SubagentSpec,
    task_prompt: str,
    budget: SpawnBudget,
    *,
    max_consecutive_repeats: int = DEFAULT_MAX_CONSECUTIVE_REPEATS,
    llm_factory: AsyncLLMFactory | None = None,
    context: str | None = None,
    timeout: float | None = None,
    _base_llm_override: AsyncLLMClient | None = None,
    isolate_tools: bool = False,
    resume_state: ConversationState | None = None,
    resume_agent_id: str | None = None,
    session_sink: dict[str, tuple[str, ConversationState]] | None = None,
) -> DelegationResult:
    """Spawn the async sub-agent and await its run to completion."""
    started_at = time.perf_counter()
    sub_agent = spawn_async_subagent(
        parent_agent,
        spec,
        budget,
        max_consecutive_repeats=max_consecutive_repeats,
        llm_factory=llm_factory,
        context=context,
        _base_llm_override=_base_llm_override,
        isolate_tools=isolate_tools,
        resume_state=resume_state,
        resume_agent_id=resume_agent_id,
        task_preview=task_prompt[:160],
    )
    agent_id = async_agent_id_for(sub_agent)
    status = SubagentStatus.SUCCESS
    data: Any = None
    error: str | None = None

    active_children: set[AsyncAgent] | None = getattr(parent_agent, "_active_subagents", None)
    if active_children is None:
        active_children = set()
        setattr(parent_agent, "_active_subagents", active_children)
    if parent_agent._cancel_event.is_set():  # noqa: SLF001
        sub_agent.cancel()
        _audit_finish_async(parent_agent, spec, agent_id, "cancelled", "cancelled by parent")
        _emit_subagent_finished(
            parent_agent,
            sub_agent,
            spec,
            agent_id=agent_id,
            status="cancelled",
            started_at=started_at,
            error="cancelled by parent",
        )
        return DelegationResult(
            final_message="",
            agent_id=agent_id,
            status=SubagentStatus.ERROR,
            error="cancelled by parent",
        )
    active_children.add(sub_agent)

    async def _run_child() -> tuple[str, Any]:
        if spec.result_schema:
            final_message = await sub_agent.run(
                task_prompt, output_schema=spec.result_schema
            )
            return final_message, sub_agent.structured_output
        final_message = await sub_agent.run(task_prompt)
        return final_message, None

    try:
        final_message, data = await asyncio.wait_for(_run_child(), timeout)
    except asyncio.TimeoutError as exc:
        sub_agent.cancel()
        detail = f"did not finish within {timeout}s"
        _audit_finish_async(parent_agent, spec, agent_id, "timed_out", detail)
        _emit_subagent_finished(
            parent_agent,
            sub_agent,
            spec,
            agent_id=agent_id,
            status="timed_out",
            started_at=started_at,
            error=detail,
        )
        raise SubagentTimeoutError(
            f"Sub-agent {spec.name!r} did not finish within {timeout}s"
        ) from exc
    except asyncio.CancelledError:
        sub_agent.cancel()
        _audit_finish_async(parent_agent, spec, agent_id, "cancelled", "cancelled by parent")
        _emit_subagent_finished(
            parent_agent,
            sub_agent,
            spec,
            agent_id=agent_id,
            status="cancelled",
            started_at=started_at,
            error="cancelled by parent",
        )
        raise
    except BudgetExceededError as exc:
        _audit_finish_async(parent_agent, spec, agent_id, "budget_exceeded", str(exc))
        _emit_subagent_finished(
            parent_agent,
            sub_agent,
            spec,
            agent_id=agent_id,
            status="budget_exceeded",
            started_at=started_at,
            error=str(exc),
        )
        raise
    except RepetitionLimitError as exc:
        _audit_finish_async(parent_agent, spec, agent_id, "repetition_limit", str(exc))
        _emit_subagent_finished(
            parent_agent,
            sub_agent,
            spec,
            agent_id=agent_id,
            status="repetition_limit",
            started_at=started_at,
            error=str(exc),
        )
        raise
    except Exception as exc:  # noqa: BLE001 - audit before re-raising
        err_str = f"{type(exc).__name__}: {exc}"
        _audit_finish_async(parent_agent, spec, agent_id, "error", err_str)
        _emit_subagent_finished(
            parent_agent,
            sub_agent,
            spec,
            agent_id=agent_id,
            status="error",
            started_at=started_at,
            error=err_str,
        )
        raise
    finally:
        active_children.discard(sub_agent)
        if session_sink is not None:
            session_sink[agent_id] = (spec.name, sub_agent.state)
            while len(session_sink) > 24:
                oldest_key = next(iter(session_sink))
                session_sink.pop(oldest_key, None)

    if spec.result_schema:
        explicit = _status_from_data(data)
        if explicit is not None:
            status = explicit
        elif data is None:
            status = SubagentStatus.ERROR
            error = "sub-agent did not produce a result matching result_schema"

    _audit_finish_async(parent_agent, spec, agent_id, "completed", final_message)
    _emit_subagent_finished(
        parent_agent,
        sub_agent,
        spec,
        agent_id=agent_id,
        status=status.value if status != SubagentStatus.SUCCESS else "done",
        started_at=started_at,
        summary=final_message,
        error=error,
    )
    return DelegationResult(
        final_message=final_message,
        agent_id=agent_id,
        status=status,
        data=data,
        error=error,
    )
