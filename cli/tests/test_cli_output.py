"""CLI snapshot / output-format tests — fully offline, no backend required."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from carbon_sdk.models import (
    CounterfactualAlternatives,
    DataRequestResponse,
    NaiveDefaultBaseline,
    RecommendationResponse,
    ShadowSavingsReport,
    WorkloadResponse,
)
from carbonctl.main import app

runner = CliRunner()

_MODEL_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
_HW_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")

_WORKLOAD = WorkloadResponse(
    id="wl-abc123",
    name="test-job",
    workload_class="training",
    status="ready",
    tenant_id="tenant-1",
    created_at="2026-01-01T00:00:00Z",
    updated_at="2026-01-01T00:01:00Z",
)

_RECOMMENDATION = RecommendationResponse(
    type="recommendation",
    id="rec-xyz",
    rank=1,
    config={"hardware_id": str(_HW_ID), "hardware_model": "A100-SXM4-80GB", "region": "us-east-1", "precision": "bf16"},
    predicted_co2e_kg=0.42,
    predicted_cost_usd=3.10,
    predicted_egress_cost_usd=0.08,
    predicted_latency_ms=12000,
    confidence=0.82,
    explanation="A100-80GB in us-east-1 saves 31% cost vs naive default.",
    naive_default_baseline=NaiveDefaultBaseline(
        config={"hardware_id": str(_HW_ID), "region": "us-west-2", "precision": "fp16"},
        predicted_co2e_kg=0.61,
        predicted_cost_usd=4.50,
        predicted_egress_cost_usd=0.0,
    ),
    counterfactual_alternatives=CounterfactualAlternatives(alternatives=[]),
)

_DATA_REQUEST = DataRequestResponse(
    type="data_request",
    id="dr-001",
    reason="no_catalog_match",
    suggested_action="run_calibration",
    blocking_recommendation=True,
)

_SHADOW_REPORT = ShadowSavingsReport(
    shadow_period_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
    shadow_period_to=datetime(2026, 3, 31, tzinfo=timezone.utc),
    total_cost_savings_usd=350.0,
    total_carbon_savings_kg=14.2,
    by_class=[
        {"workload_class": "training", "cost_savings_usd": 250.0, "carbon_savings_kg": 10.1, "recommendation_count": 50},
        {"workload_class": "fine_tuning", "cost_savings_usd": 100.0, "carbon_savings_kg": 4.1, "recommendation_count": 48},
    ],
)

_VALID_YAML = f"""\
name: test-job
workload_class: training
model_id: "{_MODEL_ID}"
framework: pytorch
submitted_config:
  hardware_id: "{_HW_ID}"
  hardware_model: A100-SXM4-80GB
  region: us-east-1
  precision: bf16
  estimated_duration_hours: 2.0
data_location: us-east-1
data_size_gb: 10.0
allowed_regions:
  - us-east-1
  - us-west-2
"""


def _make_client(**overrides: Any) -> MagicMock:
    mock = MagicMock()
    mock.__enter__ = lambda s: mock
    mock.__exit__ = MagicMock(return_value=False)
    mock.submit_workload.return_value = _WORKLOAD
    mock.get_workload.return_value = _WORKLOAD
    mock.get_recommendation.return_value = _RECOMMENDATION
    mock.shadow_savings_report.return_value = _SHADOW_REPORT
    for attr, val in overrides.items():
        setattr(mock, attr, val)
    return mock


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CARBONCTL_API_KEY", "test-key")
    monkeypatch.setenv("CARBONCTL_BASE_URL", "http://localhost:8000")


def test_submit_shows_workload_id(tmp_path: Path) -> None:
    job = tmp_path / "job.yaml"
    job.write_text(_VALID_YAML)
    with patch("carbonctl.commands.submit.CarbonClient", return_value=_make_client()):
        result = runner.invoke(app, ["submit", str(job)])
    assert result.exit_code == 0, result.output
    assert "wl-abc123" in result.output
    assert "training" in result.output


def test_status_shows_recommendation() -> None:
    with patch("carbonctl.commands.status.CarbonClient", return_value=_make_client()):
        result = runner.invoke(app, ["status", "wl-abc123"])
    assert result.exit_code == 0, result.output
    assert "recommendation" in result.output
    assert "0.82" in result.output
    assert "A100-80GB" in result.output or "a100" in result.output.lower()


def test_status_shows_data_request() -> None:
    mock = _make_client()
    mock.get_recommendation.return_value = _DATA_REQUEST
    with patch("carbonctl.commands.status.CarbonClient", return_value=mock):
        result = runner.invoke(app, ["status", "wl-abc123"])
    assert result.exit_code == 0, result.output
    assert "data_request" in result.output
    assert "no_catalog_match" in result.output


def test_shadow_report_shows_savings() -> None:
    with patch("carbonctl.commands.shadow_report.CarbonClient", return_value=_make_client()):
        result = runner.invoke(app, ["shadow-report"])
    assert result.exit_code == 0, result.output
    assert "350" in result.output
    assert "14" in result.output
    assert "training" in result.output
