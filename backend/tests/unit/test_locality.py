"""Unit tests for locality module — pure functions, no DB."""
import pytest

from app.services.optimizer.locality import (
    compute_egress_cost,
    compute_locality_penalty,
    is_region_compliant,
)

_RATES = {"eu-west-1": 0.08, "ap-northeast-1": 0.12}


def test_egress_cost_same_region_is_zero() -> None:
    cost = compute_egress_cost("us-east-1", "us-east-1", 100.0, _RATES)
    assert cost == pytest.approx(0.0)


def test_egress_cost_known_destination_uses_table_rate() -> None:
    cost = compute_egress_cost("us-east-1", "eu-west-1", 100.0, _RATES)
    assert cost == pytest.approx(100.0 * 0.08)


def test_egress_cost_unknown_destination_uses_default() -> None:
    cost = compute_egress_cost("us-east-1", "sa-east-1", 100.0, _RATES)
    assert cost == pytest.approx(100.0 * 0.09)


def test_egress_cost_zero_data_size() -> None:
    cost = compute_egress_cost("us-east-1", "eu-west-1", 0.0, _RATES)
    assert cost == pytest.approx(0.0)


def test_locality_penalty_same_region_is_zero() -> None:
    assert compute_locality_penalty("us-east-1", "us-east-1") == pytest.approx(0.0)


def test_locality_penalty_different_region_is_one() -> None:
    assert compute_locality_penalty("us-east-1", "eu-west-1") == pytest.approx(1.0)


def test_is_region_compliant_empty_list_allows_any() -> None:
    assert is_region_compliant("us-east-1", []) is True
    assert is_region_compliant("eu-west-1", []) is True


def test_is_region_compliant_in_list() -> None:
    assert is_region_compliant("us-east-1", ["us-east-1", "eu-west-1"]) is True


def test_is_region_compliant_not_in_list() -> None:
    assert is_region_compliant("ap-northeast-1", ["us-east-1", "eu-west-1"]) is False
