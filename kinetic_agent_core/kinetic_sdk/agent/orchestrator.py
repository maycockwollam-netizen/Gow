"""Runtime-agnostic orchestration helpers shared by Agent and AsyncAgent.

The sync and async agent loops are separate by design: sync uses threads and
blocking calls, async uses ``await``. Their orchestration *decisions*,
however, are identical — they merely live in two monoliths. This module is the
single source of truth for those shared, pure helpers (ADR-0001).

Rules for adding to this module:

* NO runtime coupling: nothing here may import ``asyncio``, ``threading``,
  or touch global mutable state. Sync/async-specific execution stays in the
  agent classes.
* Functions are pure and deterministic so they can be unit-tested directly
  and so a behaviour change is a change in ONE place, not two.
"""

from __future__ import annotations

import hashlib
import inspect
import json
from typing import Any

from kinetic_sdk.agent.budget import RunBudget, RunBudgetExceeded
from kinetic_sdk.agent.planning import Plan
from kinetic_sdk.context.injection import InjectionGuard
from kinetic_sdk.conversation.state import ConversationState
from kinetic_sdk.hooks.base import HookResult
from kinetic_sdk.llm.capabilities import model_capabilities
from kinetic_sdk.llm.client import LLMResponse, ToolCall
from kinetic_sdk.tool.base import Tool, ToolResult, ToolRiskLevel
from kinetic_sdk.verify import VerificationEvidence


def assistant_content(response: LLMResponse) -> Any:
    """Build the assistant message ``content`` to store in history.

    Reproduces Anthropic's content-block shape so the history can be
    replayed to the model verbatim: text blocks + tool_use blocks.
    """
    blocks: list[dict[str, Any]] = []
    if response.content:
        blocks.append({"type": "text", "text": response.content})
    for call in response.tool_calls:
        blocks.append(
            {
                "type": "tool_use",
                "id": call.id,
                "name": call.name,
                "input": call.arguments,
            }
        )
    return blocks if blocks else response.content


def format_tool_output(result: ToolResult) -> str:
    """Serialise a ToolResult to a string the model can read back."""
    if result.is_error:
        return json.dumps({"error": result.error})
    payload = result.output
    try:
        return json.dumps(payload) if not isinstance(payload, str) else payload
    except (TypeError, ValueError):
        return str(payload)


#: Context window assumed when the bound model is not recognised. Deliberately
#: smaller than the historical 128k guess: compacting a little early is cheap,
#: while overflowing a small window fails the whole call.
UNKNOWN_MODEL_CONTEXT_LIMIT = 32_768

#: Default wall-clock budget for one autonomy stage. Autonomy is advisory, so
#: it must never be able to stall the loop: an engine that exceeds this is
#: abandoned and the run continues without a proposal.
DEFAULT_AUTONOMY_TIMEOUT = 30.0

#: Default ceiling on how much of a single tool result enters the history.
#: ~50k chars is roughly 12k tokens: large enough for a real file read or test
#: log, small enough that one runaway tool cannot blow the context window.
MAX_TOOL_OUTPUT_CHARS = 50_000


def infer_context_limit(model: str | None) -> int:
    """Best-effort context window for *model* (``UNKNOWN_MODEL_CONTEXT_LIMIT``).

    Uses the capability table's family heuristics; an unrecognised model gets
    the conservative default instead of silently assuming a huge window.
    """
    if model:
        window = model_capabilities(model).context_window
        if window:
            return window
    return UNKNOWN_MODEL_CONTEXT_LIMIT


def truncate_tool_output(output: str, max_chars: int | None) -> str:
    """Keep the head and tail of *output*, eliding the middle.

    A tool that dumps a 5 MB log must not be able to overflow the model's
    window: the history keeps the beginning (what the command printed first)
    and the end (errors/summaries) plus an explicit marker the model can act
    on. ``None`` or a non-positive *max_chars* disables truncation.
    """
    if max_chars is None or max_chars <= 0 or len(output) <= max_chars:
        return output
    head = max_chars // 2
    tail = max_chars - head
    omitted = len(output) - max_chars
    return (
        output[:head]
        + f"\n... [truncated: {omitted} of {len(output)} chars omitted] ...\n"
        + output[-tail:]
    )


def tool_output_for_state(
    call: ToolCall,
    result: ToolResult,
    injection_guard: InjectionGuard | None,
    max_chars: int | None = MAX_TOOL_OUTPUT_CHARS,
) -> str:
    """Format, size-cap and structurally fence tool output before storage."""
    output = truncate_tool_output(format_tool_output(result), max_chars)
    if injection_guard is not None:
        return injection_guard.wrap(output, f"tool:{call.name}")
    return output


def preview(value: Any, limit: int = 200) -> str:
    """Truncate a value to a short string for event payloads/logs."""
    s = str(value)
    return s if len(s) <= limit else s[:limit] + "..."


def system_prompt_append(results: list[HookResult], plan: Plan | None) -> str | None:
    """Collect request-local system-prompt additions from LLM hooks + plan."""
    additions = [
        result.modified_context["system_prompt"]
        for result in results
        if isinstance(result, HookResult)
        and result.modified_context
        and isinstance(result.modified_context.get("system_prompt"), str)
        and result.modified_context["system_prompt"].strip()
    ]
    if plan is not None:
        additions.insert(0, plan.to_prompt())
    return "\n\n".join(additions) or None


def accepts_idempotency_key(tool: Tool) -> bool:
    """True when the tool's ``execute`` declares an ``idempotency_key``."""
    return "idempotency_key" in inspect.signature(tool.execute).parameters


def needs_idempotency_key(tool: Tool) -> bool:
    """Write/destructive tools should receive an idempotency key."""
    return tool.risk_level in {ToolRiskLevel.WRITE, ToolRiskLevel.DESTRUCTIVE}


def idempotency_key(tool: Tool, arguments: dict[str, Any], run_id: str | None) -> str:
    """Deterministic per-(tool, arguments, run) key for retry dedup."""
    payload = json.dumps(
        {
            "tool": tool.name,
            "arguments": arguments,
            "run_id": run_id,
        },
        sort_keys=True,
        default=str,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def first_user_message(state: ConversationState) -> str | None:
    """Return the most recent user text message, if any (for re-runs)."""
    for msg in reversed(state.messages):
        if msg.get("role") == "user" and isinstance(msg.get("content"), str):
            return msg["content"]
    return None


def budget_check(run_budget: RunBudget | None) -> tuple[dict[str, Any] | None, str | None]:
    """Check the run budget before an LLM call.

    Returns ``(details, stop_text)`` when the budget is exhausted (the caller
    emits ``agent.budget_exceeded`` with *details* and stops with *stop_text*),
    or ``(None, None)`` when the next call may proceed. The exception raised
    by :meth:`RunBudget.check` never escapes the loop.
    """
    if run_budget is None:
        return None, None
    try:
        run_budget.check()
        return None, None
    except RunBudgetExceeded as exc:
        return run_budget.details(), f"Run stopped: budget exceeded ({exc})."


def verification_problems(evidence: VerificationEvidence | None) -> list[str]:
    """Return which parts of the verification evidence are missing/weak.

    Mirrors :func:`kinetic_sdk.verify.models.VerificationEvidence.is_verified`.
    """
    if evidence is None:
        return ["missing verification evidence"]
    problems: list[str] = []
    if not evidence.changed_files:
        problems.append("changed_files is empty")
    if not evidence.commands_run:
        problems.append("commands_run is empty")
    passing = {"passed", "pass", "ok", "success", "green"}
    if not any(str(v).lower() in passing for v in evidence.test_results.values()):
        problems.append("no successful test result")
    return problems