from __future__ import annotations

from kinetic_sdk.agent import AgentSettings
from kinetic_sdk.agent.agent import Agent
from kinetic_sdk.agent.async_agent import AsyncAgent
from kinetic_sdk.agent.config import AgentConfig, config_kwargs, validate_agent_config
from kinetic_sdk.llm import LLMClient, LLMProfile, LLMRegistry, LLMResponse
from kinetic_sdk.security.policy import PermissivePolicy


class _Client(LLMClient):
    def __init__(self, model: str) -> None:
        self.model = model

    def chat(self, messages, tools=None, system=None, **kwargs):
        return LLMResponse(content="ok")


def test_settings_round_trip_and_recreate_agent(tmp_path):
    settings = AgentSettings(
        llm_profile="main", system_prompt="Be precise", max_iterations=8,
        metadata={"tenant": "acme"}, run_budget={"max_llm_calls": 4, "max_total_tokens": None},
    )
    path = tmp_path / "agent.json"
    settings.save(path)
    loaded = AgentSettings.load(path)
    registry = LLMRegistry(lambda profile: _Client(profile.model))
    registry.register(LLMProfile("main", "provider/model"))
    agent = loaded.create(registry)
    assert agent.llm.model == "main"
    assert agent.state.system_prompt == "Be precise"
    assert agent.state.metadata["tenant"] == "acme"
    assert agent.max_iterations == 8


# --- AgentConfig ------------------------------------------------------------


def test_agent_config_lists_every_constructor_knob():
    """The config must never drift from the constructor signature."""
    import inspect

    params = {
        name
        for name, p in inspect.signature(Agent.__init__).parameters.items()
        if name not in ("self", "llm") and p.kind is not inspect.Parameter.VAR_KEYWORD
    }
    assert set(config_kwargs(AgentConfig())) == params


def test_agent_from_config_builds_an_equivalent_agent():
    cfg = AgentConfig(permission_policy=PermissivePolicy(), max_iterations=7, tool_timeout=12.5)
    agent = Agent.from_config(_Client("provider/model"), cfg)
    assert agent.max_iterations == 7
    assert agent.tool_timeout == 12.5
    assert isinstance(agent.permission_policy, PermissivePolicy)


def test_from_config_overrides_win():
    cfg = AgentConfig(max_iterations=7)
    agent = Agent.from_config(_Client("provider/model"), cfg, max_iterations=3)
    assert agent.max_iterations == 3


def test_from_config_without_config_matches_plain_constructor():
    agent = Agent.from_config(_Client("provider/model"))
    assert agent.max_iterations == Agent(_Client("provider/model")).max_iterations


def test_async_agent_from_config():
    cfg = AgentConfig(max_iterations=4, max_tool_output_chars=1_000)
    agent = AsyncAgent.from_config(_Client("provider/model"), cfg)
    assert agent.max_iterations == 4
    assert agent.max_tool_output_chars == 1_000


def test_shared_validation_rejects_bad_values():
    import pytest

    cases = [
        {"tool_timeout": 0},
        {"max_tool_output_chars": -1},
        {"autonomy_timeout": 0},
        {"max_transient_retries": -1},
        {"transient_retry_backoff_seconds": -0.1},
        {"consecutive_tool_error_guidance": -1},
        {"autonomy_replan_limit": -1},
        {"execution_feedback_limit": 0},
        {"max_completion_retries": -1},
        {"max_verification_retries": -1},
    ]
    for kwargs in cases:
        with pytest.raises(ValueError):
            validate_agent_config(**kwargs)
        with pytest.raises(ValueError):
            Agent(_Client("provider/model"), **kwargs)
        with pytest.raises(ValueError):
            AsyncAgent(_Client("provider/model"), **kwargs)
