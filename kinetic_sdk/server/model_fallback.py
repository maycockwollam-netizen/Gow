"""Resilient multi-model fallback chain for ``AsyncLLMClient``.

Wraps a primary :class:`AsyncLLMClient` plus zero or more backup clients.
When the primary fails with a transient or provider-level error (429 rate
limit, 5xx, timeout, connection error, quota exhaustion), the wrapper retries
with exponential backoff and then fails over seamlessly to the next model in
the configured fallback chain, invoking ``on_fallback`` so the UI/SSE stream
can show a live failover badge.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, AsyncIterator, Callable

from kinetic_sdk.llm import AsyncLLMClient, LLMResponse
from kinetic_sdk.security import redact_secrets

logger = logging.getLogger(__name__)

_FAILOVER_MARKERS = (
    "429",
    "rate limit",
    "ratelimit",
    "too many requests",
    "quota",
    "500",
    "502",
    "503",
    "504",
    "overloaded",
    "service unavailable",
    "timeout",
    "timed out",
    "connection",
    "temporarily unavailable",
    "model_not_found",
    "does not exist",
    "bad gateway",
)


def is_failover_error(exc: BaseException) -> bool:
    """Return ``True`` if *exc* looks like a provider/rate-limit/transient outage."""
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError, ConnectionError, OSError)):
        return True
    name = type(exc).__name__.lower()
    if any(tok in name for tok in ("ratelimit", "timeout", "serviceunavailable", "apiconnection", "internalserver", "badgateway")):
        return True
    msg = str(exc).lower()
    return any(marker in msg for marker in _FAILOVER_MARKERS)


class AsyncFallbackLLMClient(AsyncLLMClient):
    """Failover wrapper chaining multiple ``(model_label, AsyncLLMClient)`` entries."""

    def __init__(
        self,
        clients: list[tuple[str, AsyncLLMClient]],
        *,
        max_retries_per_model: int = 1,
        retry_base_delay: float = 0.25,
        on_fallback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        if not clients:
            raise ValueError("AsyncFallbackLLMClient requires at least one client")
        self._clients = list(clients)
        self._max_retries = max(0, int(max_retries_per_model))
        self._retry_base_delay = max(0.01, float(retry_base_delay))
        self._on_fallback = on_fallback
        self.active_model: str = self._clients[0][0]
        self.model: str = self.active_model
        self.fallback_events: list[dict[str, Any]] = []

    def _notify_fallback(
        self, *, from_model: str, to_model: str, reason: str, attempt: int
    ) -> None:
        payload = {
            "fromModel": from_model,
            "toModel": to_model,
            "reason": redact_secrets(reason)[:300],
            "attempt": attempt,
        }
        self.fallback_events.append(payload)
        if self._on_fallback is not None:
            try:
                self._on_fallback(payload)
            except Exception:
                pass

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        system: str | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        last_exc: Exception | None = None
        for idx, (label, client) in enumerate(self._clients):
            for attempt in range(self._max_retries + 1):
                try:
                    resp = await client.chat(messages, tools=tools, system=system, **kwargs)
                    self.active_model = label
                    self.model = label
                    return resp
                except Exception as exc:  # noqa: BLE001
                    last_exc = exc
                    if not is_failover_error(exc):
                        raise
                    if attempt < self._max_retries:
                        await asyncio.sleep(self._retry_base_delay * (2**attempt))
                        continue
                    if idx + 1 < len(self._clients):
                        next_label = self._clients[idx + 1][0]
                        logger.warning(
                            "Model '%s' failed (%s); failing over to '%s'",
                            label,
                            type(exc).__name__,
                            next_label,
                        )
                        self._notify_fallback(
                            from_model=label,
                            to_model=next_label,
                            reason=f"{type(exc).__name__}: {exc}",
                            attempt=idx + 1,
                        )
                        break
        assert last_exc is not None
        raise last_exc

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        system: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[Any]:
        last_exc: Exception | None = None
        for idx, (label, client) in enumerate(self._clients):
            for attempt in range(self._max_retries + 1):
                yielded_any = False
                try:
                    stream = client.chat_stream(
                        messages, tools=tools, system=system, **kwargs
                    )
                    async for event in stream:
                        yielded_any = True
                        self.active_model = label
                        self.model = label
                        yield event
                    return
                except NotImplementedError:
                    raise
                except Exception as exc:  # noqa: BLE001
                    last_exc = exc
                    if yielded_any or not is_failover_error(exc):
                        raise
                    if attempt < self._max_retries:
                        await asyncio.sleep(self._retry_base_delay * (2**attempt))
                        continue
                    if idx + 1 < len(self._clients):
                        next_label = self._clients[idx + 1][0]
                        logger.warning(
                            "Stream model '%s' failed (%s); failing over to '%s'",
                            label,
                            type(exc).__name__,
                            next_label,
                        )
                        self._notify_fallback(
                            from_model=label,
                            to_model=next_label,
                            reason=f"{type(exc).__name__}: {exc}",
                            attempt=idx + 1,
                        )
                        break
        assert last_exc is not None
        raise last_exc
