"""``AsyncDelegateTool``: delegation exposed to :class:`AsyncAgent`.

Mirrors :class:`~kinetic_sdk.subagent.tool.DelegateTool` — same spec
registry validation, same bind-after-construction pattern, same clone-for-
spawn budget sharing, same secret-redaction of the child's final message —
but :meth:`execute_async` awaits the sub-agent run (the sync ``execute``
raises, matching the async-only-tool convention).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Iterable, Mapping

from kinetic_sdk.security.redact import redact_secrets, redact_value
from kinetic_sdk.subagent.async_delegation import (
    AsyncLLMFactory,
    DelegationResult,
    run_async_subagent,
)
from kinetic_sdk.subagent.budget import (
    DEFAULT_MAX_CONSECUTIVE_REPEATS,
    SpawnBudget,
)
from kinetic_sdk.subagent.delegation import (
    SubagentFailurePolicy,
    classify_subagent_error,
)
from kinetic_sdk.subagent.exceptions import (
    BudgetExceededError,
    RepetitionLimitError,
)
from kinetic_sdk.subagent.manifest import SubagentSpec
from kinetic_sdk.tool.base import Tool, ToolResult

if TYPE_CHECKING:  # pragma: no cover - typing only
    from kinetic_sdk.agent.async_agent import AsyncAgent

logger = logging.getLogger(__name__)

#: Same tool name as the sync variant; a mixed sync/async agent owning both
#: would collide at construction — intentional (pick one per agent).
DELEGATE_TOOL_NAME = "delegate"


class AsyncDelegateTool(Tool):
    """Spawn a registered sub-agent to work on a self-contained task (async).

    Args mirror :class:`~kinetic_sdk.subagent.tool.DelegateTool`. The tool
    must be bound to its owning agent (:meth:`bind`) before use.
    """

    name = DELEGATE_TOOL_NAME

    def __init__(
        self,
        subagents: Mapping[str, SubagentSpec] | Iterable[SubagentSpec],
        budget: SpawnBudget | None = None,
        *,
        max_consecutive_repeats: int = DEFAULT_MAX_CONSECUTIVE_REPEATS,
        llm_factory: AsyncLLMFactory | None = None,
        charge_root_tool_calls: bool = False,
        failure_policy: SubagentFailurePolicy | None = None,
        timeout: float | None = None,
    ) -> None:
        if isinstance(subagents, Mapping):
            specs = dict(subagents)
        else:
            specs = {spec.name: spec for spec in subagents}
        for key, spec in specs.items():
            if not isinstance(spec, SubagentSpec):
                raise TypeError(
                    f"AsyncDelegateTool registry values must be SubagentSpec, got "
                    f"{type(spec).__name__} for {key!r}"
                )
            if key != spec.name:
                raise ValueError(
                    f"Registry key {key!r} does not match spec name {spec.name!r}"
                )
        self._specs = specs
        self.budget = budget if budget is not None else SpawnBudget()
        self._max_consecutive_repeats = max_consecutive_repeats
        self._llm_factory = llm_factory
        self._charge_root_tool_calls = charge_root_tool_calls
        self._failure_policy = failure_policy
        self._timeout = timeout
        self._parent: AsyncAgent | None = None
        self._sessions: dict[str, tuple[str, Any]] = {}

        catalogue = "\n".join(
            f"- {spec.name}: {spec.description or '(no description)'}"
            + (f" [tools: {', '.join(spec.tools)}]" if spec.tools else "")
            for spec in sorted(self._specs.values(), key=lambda s: s.name)
        )
        self.description = (
            "Delegate a self-contained task to a registered sub-agent. The "
            "sub-agent starts from a fresh context with its own system prompt "
            "(or resumes an earlier sub-agent turn when resume_agent_id is passed) "
            "and returns its final message plus its agent_id. "
            f"Available sub-agents:\n{catalogue}"
        )
        self.parameters = {
            "type": "object",
            "properties": {
                "subagent_name": {
                    "type": "string",
                    "description": "Name of the registered sub-agent to spawn.",
                    "enum": sorted(self._specs),
                },
                "task_prompt": {
                    "type": "string",
                    "description": (
                        "Complete, self-contained instructions for the "
                        "sub-agent (file paths, decisions, constraints — or "
                        "follow-up instructions when resuming via resume_agent_id)."
                    ),
                },
                "resume_agent_id": {
                    "type": "string",
                    "description": (
                        "Optional agent_id returned by a previous delegate call "
                        "for the same subagent_name to continue its conversation "
                        "without re-reading context from scratch."
                    ),
                },
            },
            "required": ["subagent_name", "task_prompt"],
        }

    @property
    def subagent_specs(self) -> dict[str, SubagentSpec]:
        """A copy of the registered specs (name -> spec)."""
        return dict(self._specs)

    @property
    def parent(self) -> "AsyncAgent | None":
        """The agent this tool is bound to (None until :meth:`bind`)."""
        return self._parent

    def bind(self, agent: "AsyncAgent") -> None:
        """Bind the tool and optionally guard root-requested tool calls."""
        self._parent = agent
        if self._charge_root_tool_calls:
            from kinetic_sdk.subagent.async_delegation import _GuardedAsyncLLMClient
            from kinetic_sdk.subagent.budget import RepetitionCircuitBreaker

            if not isinstance(agent.llm, _GuardedAsyncLLMClient):
                agent.llm = _GuardedAsyncLLMClient(
                    agent.llm,
                    budget=self.budget,
                    breaker=RepetitionCircuitBreaker(self._max_consecutive_repeats),
                    agent_id="root",
                )

    def _clone_for(self, budget: SpawnBudget) -> "AsyncDelegateTool":
        """Unbound clone sharing the spec registry but charging *budget*."""
        return AsyncDelegateTool(
            self._specs,
            budget=budget,
            max_consecutive_repeats=self._max_consecutive_repeats,
            llm_factory=self._llm_factory,
            failure_policy=self._failure_policy,
            timeout=self._timeout,
        )

    def execute(self, **_: object) -> ToolResult:
        # Async-only tool (same convention as AsyncMockTool): the async
        # agent loop always calls execute_async, so this should never fire.
        raise NotImplementedError(
            "AsyncDelegateTool is async-only; the AsyncAgent loop calls "
            "execute_async()"
        )

    async def execute_async(  # type: ignore[override]
        self,
        subagent_name: str,
        task_prompt: str,
        resume_agent_id: str | None = None,
    ) -> ToolResult:
        """Spawn (or resume) the named sub-agent and await its run on *task_prompt*."""
        if self._parent is None:
            return ToolResult(
                error=(
                    "AsyncDelegateTool is not bound to an agent; call "
                    "delegate_tool.bind(agent) after constructing the agent"
                )
            )
        spec = self._specs.get(subagent_name)
        if spec is None:
            available = ", ".join(sorted(self._specs)) or "(none)"
            return ToolResult(
                error=f"Unknown sub-agent {subagent_name!r}. Registered: {available}"
            )
        resume_state: Any = None
        clean_resume_id: str | None = None
        if resume_agent_id:
            cand_id = str(resume_agent_id).strip()
            saved = self._sessions.get(cand_id)
            if saved is None:
                return ToolResult(
                    error=f"Cannot resume unknown sub-agent id {cand_id!r}"
                )
            saved_spec_name, saved_state = saved
            if saved_spec_name != spec.name:
                return ToolResult(
                    error=(
                        f"Sub-agent id {cand_id!r} belongs to {saved_spec_name!r}, "
                        f"not {spec.name!r}"
                    )
                )
            resume_state = saved_state
            clean_resume_id = cand_id
        try:
            result: DelegationResult = await run_async_subagent(
                self._parent,
                spec,
                task_prompt,
                self.budget,
                max_consecutive_repeats=self._max_consecutive_repeats,
                llm_factory=self._llm_factory,
                timeout=self._timeout,
                resume_state=resume_state,
                resume_agent_id=clean_resume_id,
                session_sink=self._sessions,
            )
        except (BudgetExceededError, RepetitionLimitError) as exc:
            logger.warning("Delegation to %r blocked: %s", spec.name, exc)
            return self._failure_result(spec, exc)
        except Exception as exc:  # noqa: BLE001 - never sink the parent's loop
            logger.exception("Delegation to %r failed", spec.name)
            return self._failure_result(spec, exc)
        output: dict[str, Any] = {
            "subagent": spec.name,
            "agent_id": result.agent_id,
            "resumed": clean_resume_id is not None,
            "status": result.status.value,
            # Redacted before entering the parent's context: the sub-agent's
            # final message (and structured data) may quote secrets it handled.
            "final_message": redact_secrets(result.final_message),
        }
        if result.data is not None:
            output["data"] = redact_value(result.data)
        if result.error is not None:
            output["error"] = result.error
        return ToolResult(output=output)

    def _failure_result(self, spec: SubagentSpec, exc: Exception) -> ToolResult:
        """Classify a delegation failure and apply the failure policy."""
        status = classify_subagent_error(exc)
        message = f"{status.value}: {type(exc).__name__}: {exc}"
        if self._failure_policy is not None:
            try:
                guidance = self._failure_policy(spec, status, str(exc))
            except Exception:  # noqa: BLE001 - a bad policy must not break the loop
                logger.exception("AsyncDelegateTool failure_policy raised for %r", spec.name)
                guidance = None
            if guidance:
                message = f"{message} {guidance}"
        return ToolResult(
            error=message,
            metadata={"delegation_status": status.value, "spec": spec.name},
        )
