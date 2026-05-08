"""Tests for the GitHub Action entrypoint carbon gate logic."""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "sdk" / "python"))
sys.path.insert(0, str(Path(__file__).parent.parent))

from carbon_sdk.models import DataRequestResponse, RecommendationResponse, WorkloadResponse
from entrypoint import GateResult, run_carbon_gate

FIXTURE_YAML = Path(__file__).parent / "fixtures" / "fixture-workload.yaml"

_SUBMITTED = WorkloadResponse(
    id="wl-test-001",
    name="gpt2-eval-fixture",
    workload_class="eval_experiment",
    status="pending",
    tenant_id="t-001",
    created_at="2026-05-08T00:00:00Z",
    updated_at="2026-05-08T00:00:00Z",
)

_RECOMMENDATION = RecommendationResponse(
    type="recommendation",
    id="rec-001",
    rank=1,
    config={"hardware_id": "nvidia-a100-40gb", "region": "us-east-1"},
    predicted_co2e_kg=0.5,
    predicted_cost_usd=3.20,
    predicted_egress_cost_usd=0.10,
    predicted_latency_ms=None,
    confidence=0.82,
    explanation="Recommended A100 in us-east-1 for lowest carbon.",
    naive_default_baseline={
        "hardware_id": "nvidia-v100",
        "region": "us-east-1",
        "estimated_co2e_kg": 0.9,
        "estimated_cost_usd": 5.0,
        "estimated_latency_ms": None,
    },
)

_DATA_REQUEST = DataRequestResponse(
    type="data_request",
    id="dr-001",
    reason="No catalog entry for this model/hardware combination.",
    suggested_action="Run a calibration job to measure actual power draw.",
    blocking_recommendation=True,
)


def _mock_client(recommendation: RecommendationResponse | DataRequestResponse) -> MagicMock:
    client = MagicMock()
    client.__enter__ = lambda s: s
    client.__exit__ = MagicMock(return_value=False)
    client.submit_workload.return_value = _SUBMITTED
    client.get_recommendation.return_value = recommendation
    return client


@patch("entrypoint.CarbonClient")
def test_passes_when_under_threshold(mock_cls: MagicMock) -> None:
    mock_cls.return_value = _mock_client(_RECOMMENDATION)
    # 0.5 kg = 500 gCO2e, threshold 1000
    result = run_carbon_gate(str(FIXTURE_YAML), 1000.0, "key", "http://localhost")
    assert result.passed is True
    assert result.predicted_gco2e == pytest.approx(500.0)
    assert "passed" in result.message


@patch("entrypoint.CarbonClient")
def test_fails_when_over_threshold(mock_cls: MagicMock) -> None:
    mock_cls.return_value = _mock_client(_RECOMMENDATION)
    # 0.5 kg = 500 gCO2e, threshold 100
    result = run_carbon_gate(str(FIXTURE_YAML), 100.0, "key", "http://localhost")
    assert result.passed is False
    assert result.predicted_gco2e == pytest.approx(500.0)
    assert "exceeded" in result.message


@patch("entrypoint.CarbonClient")
def test_data_request_always_passes(mock_cls: MagicMock) -> None:
    mock_cls.return_value = _mock_client(_DATA_REQUEST)
    result = run_carbon_gate(str(FIXTURE_YAML), 0.0, "key", "http://localhost")
    assert result.passed is True
    assert result.predicted_gco2e is None
    assert "DataRequest" in result.message


@patch("entrypoint.CarbonClient")
def test_api_error_propagates(mock_cls: MagicMock) -> None:
    from carbon_sdk.models import CarbonSDKError

    client = _mock_client(_RECOMMENDATION)
    client.submit_workload.side_effect = CarbonSDKError(
        status=401, title="Unauthorized", detail="Invalid API key"
    )
    mock_cls.return_value = client

    with pytest.raises(CarbonSDKError):
        run_carbon_gate(str(FIXTURE_YAML), 1000.0, "bad-key", "http://localhost")
