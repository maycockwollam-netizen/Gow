"""Selection / sequencing / conflict rules of the Execution Excellence tier."""

from __future__ import annotations

import pytest

from kinetic_sdk.agent.execution_excellence.tool_orchestration import (
    CandidateTool,
    ToolOrchestrator,
    ToolSequencer,
    detect_conflicts,
    match_and_select,
)
from kinetic_sdk.agent.execution_idempotency import SideEffectClass
from kinetic_sdk.tool.base import ToolRiskLevel


def _tool(name, caps=(), *, side_effect=SideEffectClass.READ_ONLY, available=True):
    return CandidateTool(name=name, capabilities=tuple(caps), side_effect=side_effect,
                         available=available, risk=ToolRiskLevel.READ_ONLY)


def test_select_requires_candidates():
    with pytest.raises(ValueError, match="no tools available"):
        ToolOrchestrator().select([], ["read"])


def test_select_rejects_unavailable_and_capability_mismatch():
    tools = [
        _tool("down", ["read"], available=False),
        _tool("writer", ["write"]),
        _tool("reader", ["read"]),
    ]
    match = match_and_select(tools, ["read"])
    assert match.selected == "reader"
    rejections = {name: reason for name, reason, _ in match.rejected}
    assert rejections["down"] == "unavailable"
    assert rejections["writer"] == "no matching capability"


def test_select_prefers_idempotent_side_effects():
    tools = [
        _tool("risky", ["write"], side_effect=SideEffectClass.NON_IDEMPOTENT),
        _tool("safe", ["write"], side_effect=SideEffectClass.IDEMPOTENT_WRITE),
    ]
    assert match_and_select(tools, ["write"]).selected == "safe"


def test_select_ties_break_on_name_and_record_lower_scores():
    tools = [_tool("b", ["read"]), _tool("a", ["read"])]
    match = match_and_select(tools, ["read"])
    assert match.selected == "a"
    assert any(name == "b" and severity == "info" for name, _reason, severity in match.rejected)
    assert match.to_dict()["selected"] == "a"


def test_select_honours_exclusions_and_returns_no_match():
    tools = [_tool("a", ["read"]), _tool("b", ["read"])]
    match = match_and_select(tools, ["read"], exclude={"a"})
    assert match.selected == "b"
    empty = ToolOrchestrator().select([_tool("a", ["read"], available=False)], ["read"])
    assert empty.selected == "" and empty.score == 0.0


def test_sequence_orders_by_dependencies_then_name():
    order = ToolSequencer().sequence(["deploy", "build", "test"], {"deploy": ["test"], "test": ["build"]})
    assert order == ["build", "test", "deploy"]
    assert ToolSequencer().sequence(["b", "a"], {}) == ["a", "b"]


def test_unsafe_side_effects_conflict_but_read_only_tools_do_not():
    risky = _tool("risky", ["db"], side_effect=SideEffectClass.NON_IDEMPOTENT)
    safe = _tool("safe", ["db"])
    kinds = [c.kind for c in detect_conflicts(risky, safe)]
    assert kinds == ["unsafe_parallel"]
    assert detect_conflicts(safe, _tool("other", ["db"])) == []


def test_shared_resources_are_conservatively_treated_as_conflicts():
    a, b = _tool("a", ["db"]), _tool("b", ["db"])
    kinds = [c.kind for c in detect_conflicts(a, b, shared_resources={"db"})]
    assert kinds == ["shared_resource"]
    # Capabilities describe behaviour, not resources, so declaring a shared
    # resource is enough to refuse "parallel-safe" (never assume it).
    assert detect_conflicts(a, b, shared_resources={"cache"}) != []
    assert detect_conflicts(a, b) == []
