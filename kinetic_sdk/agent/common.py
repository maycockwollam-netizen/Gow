"""Loop helpers shared byte-for-byte by :class:`Agent` and :class:`AsyncAgent`.

These methods never emit events and never ``await``, so the same source is
valid in both loops. Keeping them here means a fix lands once instead of
twice (the two copies had already drifted elsewhere - see ADR-0001).

Anything that emits (``self._emit``) or awaits stays in the concrete agent,
because those two are runtime-specific.
"""

from __future__ import annotations

from typing import Any

from kinetic_sdk.agent.bootstrap import SharedAgentAttributes
from kinetic_sdk.agent.execution import (
    circuit_is_open,
    record_circuit_result,
    resolve_max_transient_retries,
    resolve_tool_timeout,
)
from kinetic_sdk.agent.ids import attempt_id
from kinetic_sdk.agent.modes import AgentMode
from kinetic_sdk.agent.orchestrator import (
    accepts_idempotency_key,
    assistant_content,
    first_user_message,
    format_tool_output,
    idempotency_key,
    needs_idempotency_key,
    preview,
    verification_problems,
)
from kinetic_sdk.agent.structured import output_schema_tool_schema
from kinetic_sdk.llm.client import LLMResponse, ToolCall
from kinetic_sdk.tool.base import Tool, ToolResult


class AgentLoopCommon(SharedAgentAttributes):
    """Runtime-agnostic slice of the agent loop (no emits, no awaits).

    Declares the two runtime-specific members these helpers rely on: the
    per-mode iteration caps (class constant, provided by each agent) and the
    cancellation primitive (``threading.Event`` vs ``asyncio.Event``).
    """

    MODE_MAX_ITERATIONS: dict[AgentMode, int]
    _cancel_event: Any

    def tool_schemas(self) -> list[dict[str, Any]]:
        """Return the tool definitions to send to the model.

        When a structured ``output_schema`` run is active the ``respond``
        pseudo-tool is appended so the model can submit its final answer as a
        tool call (arguments ARE the answer).
        """
        schemas = [t.to_schema() for t in self._tools.values()]
        active = getattr(self, "_active_output_schema", None)
        if active is not None:
            schemas.append(output_schema_tool_schema(active))
        return schemas

    def _journal_tool_requested(self, call: ToolCall) -> None:
        """Append a tool.requested marker right before actual execution."""
        if self._journal_recorder is None:
            return
        attempt = self._tool_attempts.get(call.id, 0)
        self._journal_recorder.tool_requested(
            call.name,
            attempt_id=attempt_id(call.id, attempt) if attempt else None,
            tool_execution_id=call.id,
        )

    def _apply_mode(self, mode: AgentMode, rationale: str = "") -> None:
        """Set :attr:`mode` and derive the iteration cap + reasoning flag."""
        self.mode = mode
        self.enable_extended_reasoning = mode is AgentMode.MAX
        if self._max_iterations_override is not None:
            self.max_iterations = self._max_iterations_override
        else:
            self.max_iterations = self.MODE_MAX_ITERATIONS[mode]

    def _assistant_content(self, response: LLMResponse) -> Any:
        """Build the assistant message ``content`` to store in history.

        Delegates to the shared :func:`kinetic_sdk.agent.orchestrator`.
        """
        return assistant_content(response)

    def _record_circuit_result(self, name: str, tool: Tool, result: ToolResult) -> None:
        record_circuit_result(
            tool.execution_policy, self._circuit_breakers, name, result
        )

    def _circuit_is_open(self, tool: Tool) -> bool:
        return circuit_is_open(
            tool.execution_policy, self._circuit_breakers, tool.name
        )

    def _first_user_message(self) -> str | None:
        """Return the most recent user text message, if any (for re-runs)."""
        return first_user_message(self.state)

    def _verification_problems(self) -> list[str]:
        return verification_problems(self.verification_evidence)

    def _tool_timeout(self, tool: Tool) -> float | None:
        return resolve_tool_timeout(tool.execution_policy, self.tool_timeout)

    def _max_transient_retries(self, tool: Tool) -> int:
        return resolve_max_transient_retries(tool.execution_policy, self.max_transient_retries)

    def _idempotency_key(self, tool: Tool, arguments: dict[str, Any]) -> str:
        return idempotency_key(tool, arguments, self._run_id)

    @staticmethod
    def _needs_idempotency_key(tool: Tool) -> bool:
        return needs_idempotency_key(tool)

    @staticmethod
    def _accepts_idempotency_key(tool: Tool) -> bool:
        return accepts_idempotency_key(tool)

    @property
    def run_id(self) -> str | None:
        """UUID of the current/last :meth:`run`, or ``None`` before any run."""
        return self._run_id

    @property
    def cancelled(self) -> bool:
        """True after :meth:`cancel` until the next :meth:`run` starts."""
        return self._cancel_event.is_set()

    @staticmethod
    def _preview(value: Any, limit: int = 200) -> str:
        """Truncate a value to a short string for event payloads/logs."""
        return preview(value, limit)

    @staticmethod
    def _format_tool_output(result: ToolResult) -> str:
        """Serialise a ToolResult to a string the model can read back."""
        return format_tool_output(result)
