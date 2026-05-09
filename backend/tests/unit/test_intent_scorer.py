"""Unit tests for IntentScorer (Feature 2 — Intent-Aware Request Routing)."""
import pytest

from app.core.enums import WorkloadClass
from app.services.routing.intent_scorer import IntentScorer
from app.services.routing.tier_config import COMPLEXITY_THRESHOLDS


def _make_workload(
    workload_class: WorkloadClass,
    data_size_gb: float = 10.0,
    sla: dict | None = None,
) -> object:
    """Return a minimal Workload-like namespace for scoring."""
    import types

    w = types.SimpleNamespace()
    w.workload_class = workload_class
    w.data_size_gb = data_size_gb
    w.sla = sla or {}
    return w


# ---------------------------------------------------------------------------
# Score range
# ---------------------------------------------------------------------------


def test_score_is_between_0_and_1() -> None:
    scorer = IntentScorer()
    for cls in WorkloadClass:
        result = scorer.score(_make_workload(cls))  # type: ignore[arg-type]
        assert 0.0 <= result.value <= 1.0, f"score out of range for {cls}"


# ---------------------------------------------------------------------------
# Workload-class ordering
# ---------------------------------------------------------------------------


def test_eval_experiment_scores_lower_than_training() -> None:
    scorer = IntentScorer()
    eval_score = scorer.score(_make_workload(WorkloadClass.EVAL_EXPERIMENT)).value
    train_score = scorer.score(_make_workload(WorkloadClass.TRAINING)).value
    assert eval_score < train_score


def test_latency_critical_inference_is_complex() -> None:
    scorer = IntentScorer()
    result = scorer.score(_make_workload(WorkloadClass.LATENCY_CRITICAL_INFERENCE))
    assert result.value > COMPLEXITY_THRESHOLDS["moderate"], (
        "latency_critical_inference must be complex"
    )


def test_eval_experiment_is_simple() -> None:
    scorer = IntentScorer()
    result = scorer.score(_make_workload(WorkloadClass.EVAL_EXPERIMENT, data_size_gb=1.0))
    assert result.value < COMPLEXITY_THRESHOLDS["moderate"], (
        "eval_experiment with tiny data should be simple"
    )


# ---------------------------------------------------------------------------
# SLA tightness
# ---------------------------------------------------------------------------


def test_tight_sla_increases_score() -> None:
    scorer = IntentScorer()
    loose = scorer.score(
        _make_workload(
            WorkloadClass.BACKGROUND_INFERENCE,
            sla={"min_accuracy": 0.5, "max_latency_ms": 60_000},
        )
    ).value
    tight = scorer.score(
        _make_workload(
            WorkloadClass.BACKGROUND_INFERENCE,
            sla={"min_accuracy": 0.98, "max_latency_ms": 200},
        )
    ).value
    assert tight > loose


# ---------------------------------------------------------------------------
# Signals dict and method field
# ---------------------------------------------------------------------------


def test_score_returns_signals_dict() -> None:
    scorer = IntentScorer()
    result = scorer.score(_make_workload(WorkloadClass.TRAINING, data_size_gb=50.0))
    assert isinstance(result.signals, dict)
    assert "token_estimate_signal" in result.signals
    assert "workload_class_weight" in result.signals
    assert "sla_tightness" in result.signals


def test_score_method_field_is_string() -> None:
    scorer = IntentScorer()
    result = scorer.score(_make_workload(WorkloadClass.FINE_TUNING))
    assert isinstance(result.method, str)
    assert len(result.method) > 0


# ---------------------------------------------------------------------------
# Data-size effect
# ---------------------------------------------------------------------------


def test_larger_data_increases_score_for_same_class() -> None:
    scorer = IntentScorer()
    small = scorer.score(_make_workload(WorkloadClass.TRAINING, data_size_gb=1.0)).value
    large = scorer.score(_make_workload(WorkloadClass.TRAINING, data_size_gb=1000.0)).value
    assert large > small
