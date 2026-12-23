"""Declarative configuration for :class:`Agent` / :class:`AsyncAgent`.

``AgentConfig`` lists every constructor knob in ONE place so callers can build
a configuration object instead of threading 50+ keyword arguments through
their own code, and so the numeric rules are validated by a single shared
function rather than duplicated in both agent implementations.

Build a config and hand it to :meth:`Agent.from_config`::

    from kinetic_sdk.agent.config import AgentConfig

    cfg = AgentConfig(permission_policy=AllowListPolicy(["read_file"]),
                      tool_timeout=30.0,
                      max_tool_output_chars=20_000)
    agent = Agent.from_config(llm, cfg)

Explicit ``from_config`` overrides win over the config's values. The plain
``Agent(llm, ...)`` constructor keeps working unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from typing import TYPE_CHECKING, Any, Iterable, Mapping

if TYPE_CHECKING:  # pragma: no cover - typing only
    from kinetic_sdk.agent.budget import RunBudget
    from kinetic_sdk.agent.checkpoint_store import CheckpointStore
    from kinetic_sdk.agent.classifier import TaskClassifier
    from kinetic_sdk.agent.effort import EffortPolicy
    from kinetic_sdk.agent.execution_idempotency import ToolExecutionRegistry
    from kinetic_sdk.agent.intelligence import IntelligenceOrchestrator
    from kinetic_sdk.agent.journal import ExecutionJournal
    from kinetic_sdk.agent.planning import AnswerVerifier, PlanStrategy
    from kinetic_sdk.agent.stuck_detector import StuckDetector
    from kinetic_sdk.agent.task import CompletionPolicy, ReplanningPolicy, TaskPlanner
    from kinetic_sdk.context.injection import InjectionGuard
    from kinetic_sdk.context.manager import ContextManager
    from kinetic_sdk.conversation.state import ConversationState
    from kinetic_sdk.conversation.store import ConversationStore
    from kinetic_sdk.event.bus import EventBus
    from kinetic_sdk.hooks.registry import HookRegistry
    from kinetic_sdk.memory.consolidation import MemoryConsolidator
    from kinetic_sdk.memory.provider import MemoryProvider
    from kinetic_sdk.observability.logger import ObservabilityLogger
    from kinetic_sdk.replay.checkpoint import CheckpointManager
    from kinetic_sdk.replay.recorder import ReplayRecorder
    from kinetic_sdk.security.audit import AuditLogger
    from kinetic_sdk.security.policy import PermissionPolicy
    from kinetic_sdk.tool.base import Tool


@dataclass(frozen=True)
class AgentConfig:
    """Every ``Agent``/``AsyncAgent`` knob, with the constructor's defaults.

    Field names match the constructor keyword names exactly, so
    :func:`config_kwargs` can splat a config straight into the constructor.
    """

    tools: Iterable[Tool] | None = None
    state: ConversationState | None = None
    event_bus: EventBus | None = None
    classifier: TaskClassifier | None = None
    max_iterations: int | None = None
    context_manager: ContextManager | None = None
    model_context_limit: int | None = None
    permission_policy: PermissionPolicy | None = None
    audit_logger: AuditLogger | None = None
    observability_logger: ObservabilityLogger | None = None
    hooks: HookRegistry | None = None
    tool_timeout: float | None = None
    max_tool_output_chars: int | None = None
    state_store: ConversationStore | None = None
    replay_recorder: ReplayRecorder | None = None
    checkpoint_manager: CheckpointManager | None = None
    validate_tool_inputs: bool = True
    validate_context: bool = True
    parallel_tool_execution: bool = False
    memory: MemoryProvider | None = None
    memory_recall_limit: int = 3
    memory_consolidator: MemoryConsolidator | None = None
    reflection_on_error: bool = True
    run_budget: RunBudget | None = None
    stuck_detector: StuckDetector | None = None
    planner: PlanStrategy | None = None
    answer_verifier: AnswerVerifier | None = None
    max_verification_retries: int = 1
    verifier_fail_closed: bool = True
    max_transient_retries: int = 2
    transient_retry_backoff_seconds: float = 0.25
    injection_guard: InjectionGuard | bool | None = None
    verification_required: bool = False
    consecutive_tool_error_guidance: int = 3
    effort_policy: EffortPolicy | None = None
    journal: ExecutionJournal | None = None
    task_planner: TaskPlanner | None = None
    completion_policy: CompletionPolicy | None = None
    max_completion_retries: int = 1
    replanning_policy: ReplanningPolicy | None = None
    checkpoint_store: CheckpointStore | None = None
    session_id: str = ''
    tool_execution_registry: ToolExecutionRegistry | None = None
    intelligence: IntelligenceOrchestrator | None = None
    execution_excellence: Any | None = None
    autonomy: Any | None = None
    multi_agent: Any | None = None
    security: Any | None = None
    security_context: Any | None = None
    security_require_tenant: bool = False
    security_require_known_resource: bool = False
    security_require_known_principal: bool = False
    agent_principal: Any | None = None
    agent_id: str = ''
    execution_feedback_limit: int = 200
    multi_agent_participants: Iterable[Any] | None = None
    autonomy_replan_limit: int = 3
    autonomy_timeout: float | None = 30.0


def config_kwargs(config: AgentConfig | None = None) -> dict[str, Any]:
    """Expand *config* into constructor keyword arguments.

    ``None`` yields an empty dict, so ``Agent.from_config(llm)`` is the same as
    ``Agent(llm)``.
    """
    if config is None:
        return {}
    return {f.name: getattr(config, f.name) for f in fields(config)}


def config_from_locals(scope: Mapping[str, Any]) -> AgentConfig:
    """Build an :class:`AgentConfig` from a constructor's ``locals()``.

    Every config field must be a constructor parameter of the same name, so a
    missing key is a programming error and fails loudly instead of silently
    defaulting.
    """
    missing = [f.name for f in fields(AgentConfig) if f.name not in scope]
    if missing:  # pragma: no cover - guarded by the signature-drift test
        raise RuntimeError(
            "AgentConfig field(s) missing from the constructor: " + ", ".join(missing)
        )
    return AgentConfig(**{f.name: scope[f.name] for f in fields(AgentConfig)})


def validate_agent_config(
    *,
    tool_timeout: float | None = None,
    max_tool_output_chars: int | None = None,
    autonomy_timeout: float | None = None,
    max_transient_retries: int = 2,
    transient_retry_backoff_seconds: float = 0.25,
    consecutive_tool_error_guidance: int = 3,
    autonomy_replan_limit: int = 3,
    execution_feedback_limit: int = 200,
    max_completion_retries: int = 1,
    max_verification_retries: int = 1,
) -> None:
    """Validate the numeric knobs, identically for the sync and async agent.

    Raises:
        ValueError: on the first out-of-range value, naming the parameter.
    """
    if tool_timeout is not None and tool_timeout <= 0:
        raise ValueError("tool_timeout must be positive")
    if max_tool_output_chars is not None and max_tool_output_chars < 0:
        raise ValueError("max_tool_output_chars must be >= 0 (0 disables the cap)")
    if autonomy_timeout is not None and autonomy_timeout <= 0:
        raise ValueError("autonomy_timeout must be positive when set")
    if max_transient_retries < 0:
        raise ValueError("max_transient_retries must be non-negative")
    if transient_retry_backoff_seconds < 0:
        raise ValueError("transient_retry_backoff_seconds must be non-negative")
    if consecutive_tool_error_guidance < 0:
        raise ValueError("consecutive_tool_error_guidance must be non-negative")
    if autonomy_replan_limit < 0:
        raise ValueError("autonomy_replan_limit must be >= 0")
    if execution_feedback_limit <= 0:
        raise ValueError("execution_feedback_limit must be positive")
    if max_completion_retries < 0:
        raise ValueError("max_completion_retries must be non-negative")
    if max_verification_retries < 0:
        raise ValueError("max_verification_retries must be non-negative")


__all__ = [
    "AgentConfig",
    "config_from_locals",
    "config_kwargs",
    "validate_agent_config",
]
