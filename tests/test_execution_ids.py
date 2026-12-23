"""Tests for the identity primitives in ``kinetic_sdk.agent.ids``.

These functions back durable execution (journal/audit correlation and tool
idempotency keys), so their determinism and validation rules are pinned here.
"""

from __future__ import annotations

import pytest

from kinetic_sdk.agent.ids import (
    ExecutionIds,
    attempt_id,
    new_request_id,
    new_task_id,
    new_tool_execution_id,
    step_id,
    tool_execution_identity,
)


def test_request_and_task_ids_are_prefixed_and_unique():
    a, b = new_request_id(), new_request_id()
    assert a.startswith("kin-req-") and b.startswith("kin-req-")
    assert a != b
    assert new_task_id().startswith("kin-task-")


def test_step_id_is_deterministic_and_position_scoped():
    task = "kin-task-abc"
    first = step_id(task, 0)
    assert first == step_id(task, 0)
    assert first != step_id(task, 1)
    assert first.startswith(f"{task}-step-0-")


def test_step_id_rejects_negative_position():
    with pytest.raises(ValueError, match="non-negative"):
        step_id("kin-task-abc", -1)


def test_attempt_id_scopes_to_the_identifier():
    assert attempt_id("step-1", 2) == "step-1-attempt-2"
    with pytest.raises(ValueError, match="non-negative"):
        attempt_id("step-1", -1)


def test_tool_execution_id_defaults_correlators():
    generated = new_tool_execution_id(None, None, "read_file")
    assert generated.startswith("kin-tool-root-loop-")
    explicit = new_tool_execution_id("kin-task-1", "s-0", "read_file")
    assert explicit.startswith("kin-tool-kin-task-1-s-0-")


def test_identity_key_is_deterministic_for_the_same_call():
    args = {"path": "a.py", "start": 1}
    first = tool_execution_identity("read_file", args, "req-1")
    second = tool_execution_identity("read_file", dict(args), "req-1")
    assert first.idempotency_key == second.idempotency_key
    assert first.execution_id != second.execution_id  # fresh per invocation


def test_identity_key_changes_with_request_arguments_or_tool():
    base = tool_execution_identity("read_file", {"path": "a.py"}, "req-1")
    assert base.idempotency_key != tool_execution_identity("read_file", {"path": "a.py"}, "req-2").idempotency_key
    assert base.idempotency_key != tool_execution_identity("read_file", {"path": "b.py"}, "req-1").idempotency_key
    assert base.idempotency_key != tool_execution_identity("write_file", {"path": "a.py"}, "req-1").idempotency_key


def test_identity_key_ignores_task_and_step_bookkeeping():
    args = {"path": "a.py"}
    a = tool_execution_identity("read_file", args, "req-1", task_id="t1", step_id_="s1")
    b = tool_execution_identity("read_file", args, "req-1", task_id="t2", step_id_="s9")
    assert a.idempotency_key == b.idempotency_key
    assert a.as_dict()["task_id"] == "t1"
    assert b.as_dict()["step_id"] == "s9"


def test_identity_serialises_non_json_arguments_stably():
    from pathlib import Path

    identity = tool_execution_identity("read_file", {"path": Path("a.py")}, "req-1")
    assert len(identity.idempotency_key) == 64


def test_execution_ids_bundle_generates_a_request_id():
    bundle = ExecutionIds()
    assert bundle.request_id.startswith("kin-req-")
    assert bundle.task_id is None
