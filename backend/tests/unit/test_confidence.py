"""Unit tests for confidence / suppression module."""
from unittest.mock import MagicMock

from app.services.optimizer.confidence import (
    SuppressionResult,
    check_equivalence_suppression,
    check_suppression,
)


def _candidate(confidence: float, score: float = 0.0) -> MagicMock:
    c = MagicMock()
    c.confidence = confidence
    c.score = score
    return c


def test_check_suppression_empty_candidates() -> None:
    result = check_suppression([], threshold=0.5)
    assert isinstance(result, SuppressionResult)
    assert result.should_suppress is True
    assert result.reason == "no_compliant_candidates"
    assert result.suggested_action != ""


def test_check_suppression_best_below_threshold() -> None:
    candidates = [_candidate(0.3, score=0.1), _candidate(0.4, score=0.5)]
    result = check_suppression(candidates, threshold=0.5)
    assert result.should_suppress is True
    assert result.reason == "optimizer_confidence_too_low"
    assert result.suggested_action != ""


def test_check_suppression_best_at_threshold_passes() -> None:
    candidates = [_candidate(0.5, score=0.1), _candidate(0.3, score=0.8)]
    result = check_suppression(candidates, threshold=0.5)
    assert result.should_suppress is False


def test_check_suppression_best_above_threshold_passes() -> None:
    candidates = [_candidate(0.8, score=0.0), _candidate(0.3, score=1.0)]
    result = check_suppression(candidates, threshold=0.5)
    assert result.should_suppress is False


def test_check_suppression_uses_lowest_scored_candidate() -> None:
    """Best = lowest score. Even if another candidate has high confidence, we care about best."""
    # score=0.1 candidate has confidence=0.4 → suppress
    # score=0.9 candidate has confidence=0.9 → would pass, but it's not the best
    candidates = [_candidate(0.4, score=0.1), _candidate(0.9, score=0.9)]
    result = check_suppression(candidates, threshold=0.5)
    assert result.should_suppress is True


def test_check_equivalence_suppression_empty_candidates_matches_check_suppression() -> None:
    result = check_equivalence_suppression([], threshold=0.5)
    expected = check_suppression([], threshold=0.5)
    assert result == expected
    assert isinstance(result, SuppressionResult)
    assert result.should_suppress is True
    assert result.reason == "no_compliant_candidates"
    assert result.suggested_action == "add_allowed_regions_or_hardware"


def test_check_equivalence_suppression_below_threshold_requests_classification() -> None:
    candidates = [_candidate(0.35, score=0.1), _candidate(0.4, score=0.5)]
    result = check_equivalence_suppression(candidates, threshold=0.5)
    assert result.should_suppress is True
    assert result.reason == "no_model_identified"
    assert result.suggested_action == "classify_workload"


def test_check_equivalence_suppression_at_threshold_passes() -> None:
    candidates = [_candidate(0.6, score=0.1), _candidate(0.3, score=0.8)]
    result = check_equivalence_suppression(candidates, threshold=0.5)
    assert result.should_suppress is False
    assert result.reason == ""
    assert result.suggested_action == ""
