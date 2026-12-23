"""Strategy selection + adaptation safety (Intelligence tier)."""

from __future__ import annotations

import pytest

from kinetic_sdk.agent.intelligence.strategy import (
    DecompositionLevel,
    ExecutionStrategy,
    StrategyCandidate,
    StrategyEvaluation,
    StrategyHistory,
    StrategySafety,
    StrategySelector,
    select_strategy,
)


def _candidate(sid: str, score: float, level=DecompositionLevel.NONE) -> StrategyCandidate:
    return StrategyCandidate(ExecutionStrategy(sid, decomposition_level=level), score)


def test_selection_requires_candidates():
    with pytest.raises(ValueError, match="candidates must be non-empty"):
        StrategySelector().select([], StrategyHistory())


def test_selection_picks_the_highest_score_and_serialises():
    cands = [_candidate("direct", 0.5), _candidate("decompose", 0.9), _candidate("iterate", 0.7)]
    selection, allowed = StrategySelector().select(cands, StrategyHistory())
    assert allowed is True
    assert selection.selected.strategy.id == "decompose"
    payload = selection.to_dict()
    assert payload["strategy"] == "decompose"
    assert payload["alternatives"] == ["decompose", "iterate", "direct"]


def test_history_keeps_the_tail_and_exposes_the_current_strategy():
    history = StrategyHistory(max_entries=3)
    for sid in ("a", "b", "c", "d"):
        history.record(sid)
    assert [e["strategy"] for e in history.entries] == ["b", "c", "d"]
    assert history.current_strategy == "d"
    assert history.last_evaluation is None


def test_history_round_trips_the_last_evaluation():
    history = StrategyHistory()
    history.record("a")
    history.record("b", evaluation=StrategyEvaluation(True, False, "worked"))
    evaluation = history.last_evaluation
    assert evaluation is not None
    assert (evaluation.successful, evaluation.repeated_failure, evaluation.reason) == (True, False, "worked")


def test_empty_history_has_no_current_strategy():
    history = StrategyHistory()
    assert history.current_strategy is None
    assert history.last_evaluation is None


def test_safety_blocks_reselecting_the_current_strategy():
    history = StrategyHistory()
    history.record("a")
    allowed, reason = StrategySafety().allow_switch(history, "a")
    assert allowed is False and "oscillation guard" in reason


def test_safety_blocks_aba_oscillation():
    history = StrategyHistory()
    history.record("a")
    history.record("b")
    allowed, reason = StrategySafety().allow_switch(history, "a")
    assert allowed is False and "A->B->A" in reason


def test_safety_exhausts_the_transition_budget():
    history = StrategyHistory()
    history.record("a", evaluation=StrategyEvaluation(False, True, "failed"))
    history.record("b", evaluation=StrategyEvaluation(False, True, "failed"))
    allowed, reason = StrategySafety(max_transitions=2).allow_switch(history, "c")
    assert allowed is False and "budget exhausted" in reason


def test_refused_switch_keeps_serving_a_known_strategy():
    cands = [_candidate("a", 0.9), _candidate("b", 0.5)]
    history = StrategyHistory()
    history.record("a")
    selection, allowed = StrategySelector().select(cands, history)
    assert allowed is False
    assert selection.selected.strategy.id == "a"


def test_switch_to_a_strategy_absent_from_the_candidates_keeps_the_best():
    cands = [_candidate("b", 0.9)]
    history = StrategyHistory()
    history.record("a")
    selection, allowed = StrategySelector().select(cands, history)
    # "a" is not offered any more, so the guard cannot keep it: best wins.
    assert allowed is True
    assert selection.selected.strategy.id == "b"


def test_select_strategy_defaults_by_task_length():
    short, allowed = select_strategy("fix the typo", StrategyHistory())
    assert allowed is True
    assert short.selected.strategy.id == "direct"
    longer, _ = select_strategy(" ".join(["word"] * 20), StrategyHistory())
    assert longer.selected.strategy.id in {"decompose", "iterate"}
