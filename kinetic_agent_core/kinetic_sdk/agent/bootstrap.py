"""Construction-time bootstrap shared by :class:`Agent` and :class:`AsyncAgent`.

Both agents accept the same ~58 knobs and derive the same ~60 attributes from
them; only the concurrency primitives, the LLM/classifier coercion and the
delegate adoption differ. This module is the single place that turns an
:class:`~kinetic_sdk.agent.config.AgentConfig` into agent attributes, so a new
knob is wired once instead of twice (ADR-0001: shared orchestration helpers).

Runtime-agnostic by design: nothing here imports ``asyncio`` or ``threading``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable

from kinetic_sdk.agent.engine_integration import (
    build_security_context,
    feedback_store_for,
)
from kinetic_sdk.agent.modes import AgentMode
from kinetic_sdk.agent.orchestrator import MAX_TOOL_OUTPUT_CHARS, infer_context_limit
from kinetic_sdk.agent.planning import Plan
from kinetic_sdk.agent.result import AgentResult
from kinetic_sdk.agent.task import TaskPlan
from kinetic_sdk.context.injection import InjectionGuard
from kinetic_sdk.context.manager import (
    ContextManager,
    SimpleTruncateContextManager,
    SummarizingContextManager,
)
from kinetic_sdk.conversation.state import ConversationState
from kinetic_sdk.event.bus import EventBus
from kinetic_sdk.llm.client import ToolCall
from kinetic_sdk.llm.usage import UsageAccumulator
from kinetic_sdk.security.audit import AuditLogger, InMemoryAuditLogger
from kinetic_sdk.security.policy import (
    AllowListPolicy,
    PermissionDecision,
    PermissionPolicy,
)
from kinetic_sdk.verify import VerificationEvidence

if TYPE_CHECKING:  # pragma: no cover - typing only
    from kinetic_sdk.agent.budget import RunBudget
    from kinetic_sdk.agent.checkpoint_store import CheckpointStore
    from kinetic_sdk.agent.config import AgentConfig
    from kinetic_sdk.agent.effort import EffortPolicy
    from kinetic_sdk.agent.execution_idempotency import ToolExecutionRegistry
    from kinetic_sdk.agent.intelligence import IntelligenceOrchestrator
    from kinetic_sdk.agent.journal import ExecutionJournal, JournalRecorder
    from kinetic_sdk.agent.planning import AnswerVerifier, PlanStrategy
    from kinetic_sdk.agent.stuck_detector import StuckDetector
    from kinetic_sdk.agent.task import (
        CompletionPolicy,
        ReplanningPolicy,
        TaskPlanner,
    )
    from kinetic_sdk.conversation.store import ConversationStore
    from kinetic_sdk.hooks.registry import HookRegistry
    from kinetic_sdk.memory.consolidation import MemoryConsolidator
    from kinetic_sdk.memory.provider import MemoryProvider
    from kinetic_sdk.observability.logger import ObservabilityLogger
    from kinetic_sdk.replay.checkpoint import CheckpointManager
    from kinetic_sdk.replay.recorder import ReplayRecorder
    from kinetic_sdk.tool.base import Tool


class SharedAgentAttributes:
    """Attributes assigned by :func:`apply_shared_config`.

    Declared (annotations only, no runtime cost) so ``Agent`` and
    ``AsyncAgent`` stay statically typed even though the assignments live in
    this module rather than in their ``__init__``.
    """

    _tools: dict[str, Tool]
    _active_output_schema: dict[str, Any] | None
    _circuit_breakers: dict[str, tuple[int, float | None]]
    _completion_retries_left: int
    _consecutive_tool_errors: Any
    _context_integrity_failures: Any
    _execution_feedback_store: Any
    _intelligence_brief: Any
    _journal_recorder: JournalRecorder | None
    _max_iterations_override: int | None
    _pending_confirmation: tuple[ToolCall, dict[str, Any], PermissionDecision] | None
    _pending_reflection: Any
    _pending_remaining_calls: list[ToolCall]
    _replan_pending: Any
    _replan_used: Any
    _restored_plan: TaskPlan | None
    _resuming_checkpoint: bool
    _run_id: str | None
    _run_started: float | None
    _sticky_max: bool
    _stop_reason: str | None
    _tool_attempts: dict[str, int]
    agent_id: str
    answer_verifier: AnswerVerifier | None
    audit_logger: AuditLogger
    autonomy: Any | None
    autonomy_action: Any | None
    autonomy_replan_limit: int
    autonomy_result: Any | None
    autonomy_timeout: float | None
    checkpoint_manager: CheckpointManager | None
    checkpoint_store: CheckpointStore | None
    completion_policy: CompletionPolicy | None
    consecutive_tool_error_guidance: int
    context_manager: ContextManager
    effort_policy: EffortPolicy | None
    enable_extended_reasoning: bool
    event_bus: Any
    exec_result: Any | None
    execution_excellence: Any | None
    execution_feedback_limit: int
    hooks: HookRegistry | None
    injection_guard: InjectionGuard | None
    intelligence: IntelligenceOrchestrator | None
    intelligence_result: Any | None
    journal: ExecutionJournal | None
    last_result: AgentResult | None
    max_completion_retries: int
    max_iterations: int
    max_tool_output_chars: int
    max_transient_retries: int
    max_verification_retries: int
    memory: MemoryProvider | None
    memory_consolidator: MemoryConsolidator | None
    memory_recall_limit: int
    mode: AgentMode
    model_context_limit: int
    multi_agent: Any | None
    multi_agent_participants: list[Any] | None
    multi_agent_result: Any | None
    observability_logger: ObservabilityLogger | None
    parallel_tool_execution: bool
    permission_policy: PermissionPolicy
    plan: Plan | None
    planner: PlanStrategy | None
    reflection_on_error: bool
    replanning_policy: ReplanningPolicy | None
    replay_recorder: ReplayRecorder | None
    run_budget: RunBudget | None
    security: Any | None
    security_context: Any | None
    security_require_known_principal: bool
    security_require_known_resource: bool
    security_require_tenant: bool
    session_id: str
    state: ConversationState
    state_store: ConversationStore | None
    structured_output: Any
    stuck_detector: StuckDetector | None
    task_plan: TaskPlan | None
    task_planner: TaskPlanner | None
    tool_execution_registry: ToolExecutionRegistry | None
    tool_timeout: float | None
    transient_retry_backoff_seconds: float
    usage: Any
    validate_context: bool
    validate_tool_inputs: bool
    verification_evidence: VerificationEvidence | None
    verification_required: bool
    verifier_fail_closed: bool

def apply_shared_config(agent: Any, cfg: "AgentConfig") -> None:
    """Assign every attribute both agents derive identically from *cfg*.

    Call after ``agent.llm`` is set (the context window is inferred from it)
    and after :func:`validate_agent_config` has accepted the numeric knobs.
    """

    #: Optional persistence backend. When set (and no explicit ``state``
    #: was passed) the saved conversation is resumed at construction, and
    #: the state is persisted after every turn — a crash mid-run loses at
    #: most the in-flight turn. Store failures are logged, never fatal.

    agent.state_store = cfg.state_store
    # NOTE: use ``is not None`` rather than truthiness because
    # ConversationState defines __len__ (an empty state is falsy but is
    # still a perfectly valid state object the caller passed in).
    if cfg.state is not None:
        agent.state = cfg.state
    elif cfg.state_store is not None:
        resumed = cfg.state_store.load()
        agent.state = resumed if resumed is not None else ConversationState()
    else:
        agent.state = ConversationState()
    agent.event_bus = cfg.event_bus if cfg.event_bus is not None else EventBus()
    #: Optional durable event recorder for offline replay debugging.
    agent.replay_recorder = cfg.replay_recorder
    if cfg.replay_recorder is not None:
        cfg.replay_recorder.attach(agent.event_bus)
    #: Optional replay-backed recovery point for asynchronous human
    #: confirmation. Without it the historical synchronous denial stays
    #: exactly intact.
    agent.checkpoint_manager = cfg.checkpoint_manager
    agent.context_manager = (
        cfg.context_manager if cfg.context_manager is not None else SimpleTruncateContextManager()
    )
    if isinstance(agent.context_manager, SummarizingContextManager) and (
        agent.context_manager.event_bus is None
    ):
        # Route summarization-failure events through the agent's bus so
        # they land in the same observability stream as context.compacted.
        agent.context_manager.event_bus = agent.event_bus
    if cfg.model_context_limit is not None:
        agent.model_context_limit = cfg.model_context_limit
    else:
        # Derive from the bound model instead of assuming one fixed window:
        # a 128k guess never triggers compaction on an 8k/32k model.
        agent.model_context_limit = infer_context_limit(
            getattr(agent.llm, "model", None)
        )
    #: When True, the agent validates conversation-history integrity just
    #: before each LLM call and emits ``context.integrity_failed`` (never
    #: silently mutates) if a corrupted tool call/result pairing is found.
    agent.validate_context = cfg.validate_context
    #: Cumulative count of integrity-validation failures (observability).
    agent._context_integrity_failures = 0
    agent.permission_policy = (
        cfg.permission_policy if cfg.permission_policy is not None else AllowListPolicy()
    )
    agent.audit_logger = (
        cfg.audit_logger if cfg.audit_logger is not None else InMemoryAuditLogger()
    )
    agent.observability_logger = cfg.observability_logger
    if cfg.observability_logger is not None:
        # Attach at construction (not in run()) so run_started is caught.
        cfg.observability_logger.attach(agent.event_bus)
    agent.hooks = cfg.hooks
    if cfg.hooks is not None and cfg.hooks.event_bus is None:
        # Route hooks.error events through the agent's bus.
        cfg.hooks.event_bus = agent.event_bus
    #: Per-call wall-clock limit for ``tool.execute``. ``None`` disables
    #: the guard (historical behaviour). On expiry the loop receives an
    #: error ToolResult and continues. Python cannot safely kill a running
    #: thread, so timed-out calls retain one of the bounded execution
    #: slots until they finish; this prevents unbounded queued work.
    agent.tool_timeout = cfg.tool_timeout
    #: Ceiling on how many characters of one tool result enter the history.
    #: ``0`` disables the cap (the model then sees output verbatim).
    agent.max_tool_output_chars = (
        MAX_TOOL_OUTPUT_CHARS
        if cfg.max_tool_output_chars is None
        else cfg.max_tool_output_chars
    )
    #: When True, a batch of tool calls in one model turn is fanned out to
    #: a thread pool instead of running strictly in order. Gating (hooks,
    #: policy, confirmation, validation) still runs sequentially on the
    #: main thread BEFORE anything executes; results are finalized
    #: (audit, AFTER hooks, state, events) in the model's original order.
    #: OPT-IN because tools must be thread-safe for it to be sound:
    #: built-in tools are (each call is an independent subprocess or file
    #: op), but a custom tool sharing mutable state is not.
    agent.parallel_tool_execution = cfg.parallel_tool_execution
    #: Validate model-supplied arguments against each tool's declared
    #: JSON schema before executing (see ``tool/validation.py``). Invalid
    #: input becomes an error ToolResult with an actionable message
    #: instead of a confusing TypeError inside the tool.
    agent.validate_tool_inputs = cfg.validate_tool_inputs
    #: Cooperative cancellation flag, set via :meth:`cancel` from any
    #: thread. Checked between iterations and between tool calls.
    #: Re-entrancy guard: one ``run()`` at a time per instance. A second
    #: concurrent ``run()`` (e.g. from another thread) is refused rather
    #: than letting two calls race on shared state (run_id, mode, state).
    #: Cooperative pause gate. Set means the loop may continue; clearing it
    #: pauses only at safe boundaries between completed tool-call rounds.
    #: Cross-thread user messages to add at the next replay-valid boundary.
    #: UUID of the in-flight (or most recent) :meth:`run`; ``None`` before
    #: the first run. Every event emitted during a run carries it.
    agent._run_id = None
    agent._resuming_checkpoint = False
    agent._pending_confirmation = None
    agent._pending_remaining_calls = []
    # User override of the iteration cap. ``None`` => let routing pick per
    # mode. Stored separately so an escalation can re-derive the MAX cap.
    agent._max_iterations_override = cfg.max_iterations
    agent.max_iterations = cfg.max_iterations if cfg.max_iterations is not None else agent.MODE_MAX_ITERATIONS[AgentMode.MAX]
    agent.mode = AgentMode.MAX
    agent.enable_extended_reasoning = True
    #: Once any run of this conversation classified MAX (or escalated to
    #: it), later runs never route back to FLASH. Set on successful MAX
    #: classification and on escalation - NOT on the exception fallback,
    #: so a transient classifier outage does not pin MAX forever.
    agent._sticky_max = False
    #: Running LLM usage totals across all runs of this agent (per-run
    #: data is in the ``llm.usage`` events; see ``llm/usage.py``).
    agent.usage = UsageAccumulator()
    #: Rich outcome of the most recent :meth:`run` (see
    #: :class:`~kinetic_sdk.agent.result.AgentResult`); ``None`` before the
    #: first run finishes.
    agent.last_result = None
    agent._run_started = None
    #: Parsed final answer of the last ``run(output_schema=...)`` call
    #: (None when no schema was requested or validation ultimately failed).
    agent.structured_output = None
    #: Parsed verification evidence from the last run when the agent
    #: was required to prove it completed its work.
    agent.verification_evidence = None
    #: Optional long-term memory. When set, a run recalls relevant
    #: entries BEFORE the user turn (emits ``agent.memory_recalled``) and
    #: stores the Q/A pair AFTER it (emits ``agent.memory_stored``).
    agent.memory = cfg.memory
    agent.memory_recall_limit = cfg.memory_recall_limit
    #: Optional episodic->persistent summariser (see ``memory/``). When a
    #: consolidator is given and the provider amasses enough episodic
    #: entries, a run folds them into one persistent summary after it
    #: stores the Q/A pair (emits ``agent.memory_consolidated``).
    agent.memory_consolidator = cfg.memory_consolidator
    #: When True (default), the LLM call immediately following a turn
    #: whose tool batch failed gets a request-local reflection nudge in
    #: its system prompt (never written into history) asking the model to
    #: diagnose before retrying.
    agent.reflection_on_error = cfg.reflection_on_error
    agent._pending_reflection = False
    #: Request-local output schema active during a structured-output run
    #: (set per-run, cleared on exit). Declared here so the type is stable.
    agent._active_output_schema = None
    #: Optional root-run cost guardrail (see ``agent/budget.py``). Checked
    #: before every LLM call; on exhaustion the run stops gracefully with
    #: an explanatory final text and an ``agent.budget_exceeded`` event —
    #: no exception escapes the loop. ``None`` (default) = unlimited.
    agent.run_budget = cfg.run_budget
    #: Optional sliding-window repeated-tool-call guard. Disabled by default.
    agent.stuck_detector = cfg.stuck_detector
    #: Inject a strategy-change message after this many consecutive tool
    #: errors (0 disables the guidance).
    agent.consecutive_tool_error_guidance = cfg.consecutive_tool_error_guidance
    agent._consecutive_tool_errors = 0
    #: Optional per-turn reasoning-effort policy (see :mod:`effort`).
    agent.effort_policy = cfg.effort_policy
    #: Optional durable execution journal (see :mod:`journal`). When set,
    #: tool requests/completions and (opt-in) task lifecycle markers are
    #: appended at every execution boundary; the journal is append-only,
    #: redacted and schema-versioned.
    agent.journal = cfg.journal
    agent._journal_recorder = None
    #: Persistent crash-recovery checkpoint store (M2). When set, a
    #: :class:`CheckpointRecord` is written at the same replay-valid
    #: boundaries as the conversation store, capturing the active task plan
    #: (revision + completed/pending steps) for safe resume.
    agent.checkpoint_store = cfg.checkpoint_store
    #: Session correlation carried into checkpoints (may be ``""``).
    agent.session_id = cfg.session_id
    #: Optional durable tool-execution outcome registry (M4). When set,
    #: write/destructive tool dispatches are gated so a known-duplicate or
    #: UNKNOWN-outcome execution is never re-run.
    agent.tool_execution_registry = cfg.tool_execution_registry
    #: Optional intelligence engine (PR #191). When set, the unified goal
    #: understanding / strategy pipeline runs on each fresh task and seeds
    #: a goal brief into the conversation; the result is attached to
    #: :attr:`intelligence_result`.
    agent.intelligence = cfg.intelligence
    agent.intelligence_result = None
    agent._intelligence_brief = ""
    #: Optional Execution Excellence orchestrator (PR #193). Advisory: it
    #: produces adaptive decisions / verification / tool selection that the
    #: caller routes through Agent Core; it never executes or grants.
    agent.execution_excellence = cfg.execution_excellence
    agent.exec_result = None
    #: Optional Phase-1 autonomy orchestrator (PR #194-#201), advisory.
    agent.autonomy = cfg.autonomy
    agent.autonomy_result = None
    #: The validated consumption of the most recent autonomy proposal.
    agent.autonomy_action = None
    #: Bound on how many times Autonomy REPLAN proposals are honoured in one
    #: run — a replan loop can never spin forever against the run budget.
    agent.autonomy_replan_limit = cfg.autonomy_replan_limit
    agent.autonomy_timeout = cfg.autonomy_timeout
    agent._replan_used = 0
    agent._replan_pending = False
    #: Optional Multi-Agent orchestrator (Phase 2, PR #202-#206), advisory.
    agent.multi_agent = cfg.multi_agent
    agent.multi_agent_result = None
    agent.multi_agent_participants = (
        list(cfg.multi_agent_participants) if cfg.multi_agent_participants is not None else None
    )
    #: Unified enterprise security gate (P0). When set, every tool call is
    #: authorized at the tool boundary BEFORE execution (the legacy
    #: ``permission_policy`` gate must also pass — deny-by-default on
    #: either). ``None`` preserves the historical behaviour exactly.
    agent.security = cfg.security
    agent.security_require_tenant = cfg.security_require_tenant
    agent.security_require_known_resource = cfg.security_require_known_resource
    agent.security_require_known_principal = cfg.security_require_known_principal
    agent.agent_id = cfg.agent_id
    #: Propagated security context for this agent's tool calls. When no
    #: context and no principal are supplied while a security gate is
    #: active, the agent FAILS CLOSED (every tool call is denied).
    agent.security_context = cfg.security_context
    if cfg.agent_principal is not None and cfg.security_context is None:
        agent.security_context = build_security_context(
            cfg.agent_principal, correlation_id=agent.agent_id or cfg.session_id
        )
    if cfg.security is not None and agent.security_context is None:
        agent.security_context = None  # no identity => deny-all (safe default)
    #: Bounded, structured execution-feedback store (auto-populated when
    #: ``execution_excellence`` is configured). Ring buffer — old entries
    #: drop off, memory stays bounded.
    agent.execution_feedback_limit = cfg.execution_feedback_limit
    agent._execution_feedback_store = None
    feedback_store_for(agent, cfg.execution_feedback_limit)
    #: A task plan restored from a checkpoint before run() (crash resume);
    #: ``_setup_task_execution`` reuses it instead of planning afresh.
    agent._restored_plan = None
    #: Per-run tool-call attempt counters (retries) for journal correlation.
    agent._tool_attempts = {}
    #: Optional explicit task planner (see :mod:`task`). When set, a
    #: :class:`TaskPlan` is created before the loop starts; step status and
    #: completion validation become observable and drive ``task.*`` events.
    agent.task_planner = cfg.task_planner
    agent.task_plan = None
    agent.replanning_policy = cfg.replanning_policy
    #: Declarative completion rule consulted at final-answer time when a
    #: task plan is active (opt-in; ``None`` keeps the historical rule).
    agent.completion_policy = cfg.completion_policy
    agent.max_completion_retries = cfg.max_completion_retries
    agent._completion_retries_left = cfg.max_completion_retries
    #: Retries for tools explicitly declaring a transient failure.
    agent.max_transient_retries = cfg.max_transient_retries
    agent.transient_retry_backoff_seconds = cfg.transient_retry_backoff_seconds
    #: Per-tool consecutive-failure counts and open-circuit deadlines.
    #: This state intentionally lives only for this Agent instance.
    agent._circuit_breakers = {}
    agent._stop_reason = None
    #: Optional explicit plan created before execution. Planning failures
    #: fail open: the ordinary tool loop remains available and observable.
    agent.planner = cfg.planner
    agent.answer_verifier = cfg.answer_verifier
    agent.max_verification_retries = cfg.max_verification_retries
    #: When True (default), a verifier that raises is treated as a
    #: rejection so it cannot silently approve unverified answers. Set to
    #: False to fail open (accept on verifier error).
    agent.verifier_fail_closed = cfg.verifier_fail_closed
    agent.plan = None
    #: Tool output is untrusted by default.  ``False`` is the explicit
    #: opt-out for controlled, purely internal tools.
    agent.verification_required = cfg.verification_required
    agent.injection_guard = (
        None if cfg.injection_guard is False else cfg.injection_guard if isinstance(cfg.injection_guard, InjectionGuard) else InjectionGuard()
    )


def register_tools(
    agent: Any,
    tools: Any,
    *,
    adopt: "Callable[[Tool], Tool] | None" = None,
) -> None:
    """Populate ``agent._tools`` (duplicate names rejected) and security catalog."""
    agent._tools = {}
    for tool in list(tools or []):
        if adopt is not None:
            tool = adopt(tool)
        if tool.name in agent._tools:
            raise ValueError(f"Duplicate tool name: {tool.name!r}")
        agent._tools[tool.name] = tool
    # Every registered tool becomes a known resource for the enterprise
    # security gate (so an unknown tool name is denied by default).
    if agent.security is not None and agent.security_require_known_resource:
        for name in agent._tools:
            agent.security.register_resource(name)
