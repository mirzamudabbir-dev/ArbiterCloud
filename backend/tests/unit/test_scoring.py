"""Unit tests for scoring module — pure math, no DB."""
import pytest

from app.services.optimizer.scoring import ObjectiveWeights, normalize_metric, score_candidates


def test_normalize_single_value_returns_zero() -> None:
    assert normalize_metric([5.0]) == [0.0]


def test_normalize_all_same_returns_zeros() -> None:
    assert normalize_metric([3.0, 3.0, 3.0]) == [0.0, 0.0, 0.0]


def test_normalize_two_values_returns_zero_and_one() -> None:
    result = normalize_metric([1.0, 3.0])
    assert result == pytest.approx([0.0, 1.0])


def test_normalize_three_values() -> None:
    result = normalize_metric([0.0, 5.0, 10.0])
    assert result == pytest.approx([0.0, 0.5, 1.0])


def test_score_candidates_default_weights_lower_is_better() -> None:
    weights = ObjectiveWeights()
    # Candidate A: best on all metrics
    # Candidate B: worst on all metrics
    scores = score_candidates(
        costs=[1.0, 10.0],
        co2es=[0.1, 1.0],
        egress_costs=[0.5, 5.0],
        locality_penalties=[0.0, 1.0],
        weights=weights,
    )
    assert scores[0] < scores[1]


def test_score_candidates_single_candidate_scores_zero() -> None:
    weights = ObjectiveWeights()
    scores = score_candidates(
        costs=[5.0],
        co2es=[1.0],
        egress_costs=[0.0],
        locality_penalties=[0.0],
        weights=weights,
    )
    # All metrics normalize to 0.0 for a single candidate; locality_penalty is 0.0
    assert scores == pytest.approx([0.0])


def test_score_candidates_respects_locality_weight() -> None:
    """Two candidates same cost/carbon/egress; differ only on locality_penalty."""
    weights = ObjectiveWeights(cost=0.0, carbon=0.0, egress=0.0, locality=1.0)
    scores = score_candidates(
        costs=[1.0, 1.0],
        co2es=[1.0, 1.0],
        egress_costs=[1.0, 1.0],
        locality_penalties=[0.0, 1.0],
        weights=weights,
    )
    assert scores[0] == pytest.approx(0.0)
    assert scores[1] == pytest.approx(1.0)


def test_objective_weights_defaults() -> None:
    w = ObjectiveWeights()
    assert w.cost == pytest.approx(0.4)
    assert w.carbon == pytest.approx(0.3)
    assert w.egress == pytest.approx(0.2)
    assert w.locality == pytest.approx(0.1)
