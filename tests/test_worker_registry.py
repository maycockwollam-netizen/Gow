"""Worker registry, fencing and lifecycle rules (Multi-Agent Phase 2)."""

from __future__ import annotations

import pytest

from kinetic_sdk.agent.multi_agent.distributed import (
    Assignment,
    FenceToken,
    SqliteWorkerRegistry,
    WorkerLifecycle,
    WorkerRegistry,
    fence_current,
    make_fence_token,
)


def test_registry_rejects_a_non_positive_capacity():
    with pytest.raises(ValueError, match="max_workers must be positive"):
        WorkerRegistry(max_workers=0)


def test_register_transitions_and_state_lookup():
    registry = WorkerRegistry()
    assert registry.register("w1", "token") is True
    assert registry.state("w1") is WorkerLifecycle.READY
    assert registry.states() == {"w1": "ready"}
    assert registry.workers() == ["w1"]
    assert registry.state("missing") is None


def test_registry_capacity_is_bounded_and_counted():
    registry = WorkerRegistry(max_workers=1)
    assert registry.register("w1", "t") is True
    assert registry.register("w2", "t") is False
    assert registry.dropped == 1


def test_registry_prunes_terminal_workers_to_make_room():
    registry = WorkerRegistry(max_workers=1)
    registry.register("w1", "t")
    assert registry.transition("w1", WorkerLifecycle.OFFLINE) is True
    assert registry.register("w2", "t") is True
    assert registry.state("w1") is None  # pruned
    assert registry.dropped == 0


def test_invalid_lifecycle_transitions_are_refused():
    registry = WorkerRegistry()
    registry.register("w1", "t")
    assert registry.transition("w1", WorkerLifecycle.REGISTERING) is False
    assert registry.transition("w1", WorkerLifecycle.BUSY) is True
    assert registry.transition("w1", WorkerLifecycle.TERMINATED) is False
    assert registry.transition("ghost", WorkerLifecycle.READY) is False


def test_heartbeat_and_adopt():
    registry = WorkerRegistry()
    registry.register("w1", "t")
    registry.register("w2", "t")
    assert registry.heartbeat("w1") is True
    assert registry.heartbeat("ghost") is False
    assert registry.adopt() == "w1"
    registry.transition("w1", WorkerLifecycle.BUSY)
    assert registry.adopt() == "w2"
    registry.transition("w2", WorkerLifecycle.OFFLINE)
    assert registry.adopt() == ""


def test_sqlite_registry_persists_rows_across_instances(tmp_path):
    path = tmp_path / "workers.sqlite"
    first = SqliteWorkerRegistry(path)
    first.register("w1", "t")
    first.transition("w1", WorkerLifecycle.BUSY)
    first.close()

    second = SqliteWorkerRegistry(path)
    try:
        assert "w1" in second._rows
    finally:
        second.close()


def test_fencing_tokens_reject_stale_holders():
    token = make_fence_token("w1")
    assert token.startswith("w1:")
    assert fence_current(token, token) is True
    assert fence_current(token, make_fence_token("w2")) is False
    assert FenceToken(version=3, holder="w1").valid_for("w1") is True
    assert FenceToken(version=3, holder="w1").to_dict() == {"version": 3, "holder": "w1"}


def test_assignment_serialises_without_the_signature():
    assignment = Assignment(
        execution_id="e1", worker_id="w1", worker_version="0.2.0",
        capability="run_shell", args_signature="abc",
    )
    payload = assignment.to_dict()
    assert payload == {
        "execution_id": "e1",
        "worker_id": "w1",
        "worker_version": "0.2.0",
        "capability": "run_shell",
    }
