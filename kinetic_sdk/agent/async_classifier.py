"""Async task classifier for FLASH/MAX routing in the async agent loop.

This mirrors :mod:`kinetic_sdk.agent.classifier` with awaitable
``classify`` methods so :class:`~kinetic_sdk.agent.async_agent.AsyncAgent`
never blocks the event loop on the classification call. The same rules
hold: the classifier uses a cheap, separate model; the real provider/model
name never leaks — only the alias ``kinetic-classifier-v1`` surfaces; any
failure falls back to COMPLEX (route to MAX, the safe side).
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any

from kinetic_sdk.agent.classifier import (
    DEFAULT_MAX_TOKENS,
    Classification,
    LiteLLMClassifier,
    TaskComplexity,
    resolve_config,
)
from kinetic_sdk.agent.modes import AgentMode
from kinetic_sdk.secret.registry import SecretRegistry
from kinetic_sdk.secret.value import SecretValue

logger = logging.getLogger(__name__)


class AsyncTaskClassifier(ABC):
    """Async interface for task-complexity classifiers.

    Same contract as :class:`~kinetic_sdk.agent.classifier.TaskClassifier`:
    implementations MUST use a model distinct from the main task LLM and
    MUST NOT expose the real provider/model name publicly.
    """

    #: Internal, provider-agnostic alias for the classifier model.
    alias: str = "kinetic-classifier-v1"

    @abstractmethod
    async def classify(self, task: str) -> Classification:
        """Classify *task* into a recommended :class:`AgentMode`.

        Implementations should favour MAX when unsure — running a complex
        task in FLASH mode is the worse failure mode.
        """


class AsyncDefaultClassifier(AsyncTaskClassifier):
    """Deterministic async placeholder: always routes to MAX.

    Conservative on purpose, same as the sync
    :class:`~kinetic_sdk.agent.classifier.DefaultClassifier`; used as the
    offline fallback and in tests that don't care about real routing.
    """

    async def classify(self, task: str) -> Classification:
        return Classification(
            complexity=TaskComplexity.COMPLEX,
            mode=AgentMode.MAX,
            confidence=1.0,
            rationale="default",
        )


class AsyncLiteLLMClassifier(AsyncTaskClassifier):
    """Async model-backed classifier using a cheap LiteLLM-reachable model.

    The async twin of
    :class:`~kinetic_sdk.agent.classifier.LiteLLMClassifier`: same resolved
    provider config (never logged, never in events or rationale), same
    one-word SIMPLE/COMPLEX prompt, same COMPLEX fallback on any failure.
    The only difference is that the underlying client is an
    :class:`~kinetic_sdk.llm.client.AsyncLLMClient` whose ``chat`` is
    awaited instead of called.
    """

    def __init__(
        self,
        client: Any | None = None,
        api_key: str | SecretValue | None = None,
        summary: str | None = None,
        secrets: SecretRegistry | None = None,
        *,
        model: str | None = None,
        api_base: str | None = None,
        api_key_env: str | None = None,
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ) -> None:
        """Create the async classifier.

        Args:
            client: Optional pre-built
                :class:`~kinetic_sdk.llm.client.AsyncLLMClient` (used by
                tests to inject a mock). When omitted a real
                :class:`~kinetic_sdk.llm.async_client.AsyncLiteLLMClient` is
                built from the resolved config - but only if that config is
                complete.
            api_key: API key as a plain string (wrapped automatically) or a
                :class:`SecretValue`. ``None`` resolves it from ``secrets``
                using ``api_key_env``.
            summary: Optional short summary of the conversation history
                forwarded to the classifier for context.
            secrets: Optional :class:`SecretRegistry` for key resolution.
            model: LiteLLM model string. Falls back to the
                ``KINETIC_CLASSIFIER_MODEL`` environment variable.
            api_base: OpenAI-compatible base URL. Falls back to
                ``KINETIC_CLASSIFIER_API_BASE``.
            api_key_env: Environment variable name for the key. Defaults to
                ``KINETIC_CLASSIFIER_API_KEY``.
            max_tokens: Token budget for the classification call.

        When neither a ``client`` nor a complete config is available the
        classifier makes no network call and always routes to MAX.
        """
        self._summary = summary
        self._max_tokens = max_tokens
        self._config = resolve_config(
            model=model,
            api_base=api_base,
            api_key=api_key,
            api_key_env=api_key_env,
            secrets=secrets,
        )
        if client is not None:
            self._client = client
        elif self._config.model is not None and self._config.api_key is not None:
            # Lazy import so importing this module never forces litellm.
            from kinetic_sdk.llm.async_client import AsyncLiteLLMClient

            self._client = AsyncLiteLLMClient(
                model=self._config.model,
                api_key=self._config.api_key,
                api_base=self._config.api_base,
                max_tokens=self._max_tokens,
            )
        else:
            self._client = None
            logger.warning(
                "%s is not configured: set KINETIC_CLASSIFIER_MODEL and "
                "KINETIC_CLASSIFIER_API_KEY (or pass model/api_base/api_key). "
                "Every task will be routed to MAX.",
                self.alias,
            )

    @property
    def model(self) -> str:
        """Public model name. Always the alias, never the real provider name."""
        return self.alias

    async def classify(self, task: str) -> Classification:
        """Classify *task*, falling back to COMPLEX on any failure."""
        if self._client is None:
            return self._fallback(reason="classifier_not_configured")
        prompt = self._build_prompt(task)
        try:
            response = await self._client.chat(
                messages=prompt, max_tokens=self._max_tokens
            )
            answer = (response.content or "").strip().upper()
        except Exception as exc:  # noqa: BLE001 - safe-side fallback
            logger.warning(
                "%s classification call failed (falling back to COMPLEX): %s",
                self.alias,
                type(exc).__name__,
            )
            return self._fallback(reason="classifier_error")

        complexity = LiteLLMClassifier._parse(answer)
        if complexity is TaskComplexity.SIMPLE:
            return Classification(
                complexity=complexity,
                mode=complexity.to_mode(),
                confidence=0.8,
                rationale="model:SIMPLE",
            )
        return Classification(
            complexity=complexity,
            mode=complexity.to_mode(),
            confidence=0.9,
            rationale="model:COMPLEX",
        )

    def _build_prompt(self, task: str) -> list[dict[str, Any]]:
        """Build the one-shot user/system messages sent to the classifier.

        Same prompt as the sync classifier's (kept in sync deliberately —
        the wording is part of the routing behaviour).
        """
        instructions = (
            "You are a task-complexity classifier. Read the user's task and "
            "decide if it is SIMPLE or COMPLEX. Reply with exactly ONE word, "
            "either SIMPLE or COMPLEX, and nothing else. "
            "SIMPLE = a single trivial step (e.g. a short factual answer or one "
            "small edit). COMPLEX = multi-step reasoning, multiple tools, "
            "debugging, refactoring, or planning. When unsure, reply COMPLEX."
        )
        user_body = f"Task:\n{task}"
        if self._summary:
            user_body += f"\n\nConversation so far (summary):\n{self._summary}"
        return [
            {"role": "system", "content": instructions},
            {"role": "user", "content": user_body},
        ]

    def _fallback(self, reason: str) -> Classification:
        return Classification(
            complexity=TaskComplexity.COMPLEX,
            mode=AgentMode.MAX,
            confidence=0.0,
            rationale=reason,
        )
