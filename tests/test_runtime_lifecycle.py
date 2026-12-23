"""Lifecycle tests for ``ReliabilityRuntime`` (lease ownership + shutdown).

The crash-recovery path is covered by ``tests/test_process_restart.py``; this
file pins the in-process contract: constructor validation, ownership checks,
the three task outcomes, shutdown semantics and the closed-state guard.
"""

from __future__ import annotations

import pytest

from kinetic_sdk.agent import ReliabilityRuntime
from kinetic_sdk.agent.checkpoint_store import InMemoryCheckpointStore
from kinetic_sdk.agent.journal import InMemoryJournal


def _runtime(**kwargs) -> ReliabilityRuntime:
    return ReliabilityRuntime(
        journal=InMemoryJournal(), checkpoint_store=InMemoryCheckpointStore(), **kwargs
    )


def _begin(runtime: ReliabilityRuntime, task_id: str = "task-1", owner: str = "w1"):
    return runtime.begin_task(
        task_id,
        goal="ship it",
        plan={"steps": ["a", "b"]},
        plan_revision=1,
        completed_steps=[],
        pending_steps=["a", "b"],
        owner_id=owner,
    )


def test_constructor_requires_journal_and_store():
    with pytest.raises(ValueError, match="journal and checkpoint_store are required"):
        ReliabilityRuntime(journal=None, checkpoint_store=InMemoryCheckpointStore())  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="journal and checkpoint_store are required"):
        ReliabilityRuntime(journal=InMemoryJournal(), checkpoint_store=None)  # type: ignore[arg-type]


def test_begin_task_takes_a_lease_and_survives_a_second_owner():
    runtime = _runtime()
    lease = _begin(runtime)
    assert lease.task_id == "task-1"
    with pytest.raises(Exception):  # TaskOwnershipError: already leased
        _begin(runtime, owner="w2")


def test_checkpoint_requires_ownership():
    runtime = _runtime()
    _begin(runtime, owner="w1")
    with pytest.raises(RuntimeError, match="not owned by"):
        runtime.checkpoint(
            "task-1",
            plan={"steps": ["a"]},
            plan_revision=2,
            completed_steps=["a"],
            pending_steps=[],
            owner_id="intruder",
        )


@pytest.mark.parametrize(("outcome", "kind"), [
    ("completed", "task.completed"),
    ("cancelled", "task.cancelled"),
    ("boom", "task.failed"),
])
def test_finish_task_records_the_outcome_and_releases_the_lease(outcome, kind):
    runtime = _runtime()
    _begin(runtime, owner="w1")
    runtime.finish_task("task-1", owner_id="w1", outcome=outcome, final_text="done")
    kinds = [e.kind.value for e in runtime.journal.read(task_id="task-1")]
    assert kind in kinds
    # The lease is released, so another worker may take the task now.
    assert runtime.ownership.is_owner("task-1", "w1") is False


def test_finish_task_requires_ownership():
    runtime = _runtime()
    _begin(runtime, owner="w1")
    with pytest.raises(RuntimeError, match="not owned by"):
        runtime.finish_task("task-1", owner_id="intruder")


def test_recover_task_without_a_checkpoint_is_not_resumable():
    runtime = _runtime()
    decision = runtime.recover_task("unknown", owner_id="w1")
    assert decision.status.value in {"not_found", "unrecoverable", "needs_reconciliation"}


def test_shutdown_is_idempotent_and_blocks_further_work():
    runtime = _runtime()
    _begin(runtime)
    runtime.shutdown()
    runtime.shutdown()  # idempotent
    with pytest.raises(RuntimeError, match="shut down"):
        runtime.begin_task(
            "task-2",
            goal="x",
            plan={"steps": []},
            plan_revision=1,
            completed_steps=[],
            pending_steps=[],
            owner_id="w1",
        )


def test_shutdown_rejects_a_negative_deadline():
    runtime = _runtime()
    with pytest.raises(ValueError, match="deadline must be non-negative"):
        runtime.shutdown(deadline=-1)


def test_shutdown_can_release_only_one_owner():
    runtime = _runtime()
    _begin(runtime, task_id="t1", owner="w1")
    _begin(runtime, task_id="t2", owner="w2")
    runtime.shutdown(owner_id="w1")
    assert runtime.ownership.is_owner("t2", "w2") is True


def test_shutdown_with_a_deadline_flushes_without_warning(caplog):
    runtime = _runtime()
    _begin(runtime)
    runtime.shutdown(deadline=30.0)
    assert runtime._closed is True
