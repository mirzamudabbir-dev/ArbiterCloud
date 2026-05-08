"""CLI snapshot / output-format tests — fully offline, no backend required."""
from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from carbon_sdk.models import (
    DataRequestResponse,
    NaiveDefaultBaseline,
    RecommendationResponse,
    ShadowSavingsReport,
    WorkloadResponse,
)
from carbonctl.main import app

runner = CliRunner()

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
    config={"hardware_id": "a100-80gb", "region": "us-east-1", "precision": "bf16"},
    predicted_co2e_kg=0.42,
    predicted_cost_usd=3.10,
    predicted_egress_cost_usd=0.08,
    predicted_latency_ms=12000,
    confidence=0.82,
    explanation="A100-80GB in us-east-1 saves 31% cost vs naive default.",
    naive_default_baseline=NaiveDefaultBaseline(
        hardware_id="v100-32gb",
        region="us-west-2",
        estimated_co2e_kg=0.61,
        estimated_cost_usd=4.50,
    ),
)

_DATA_REQUEST = DataRequestResponse(
    type="data_request",
    id="dr-001",
    reason="no_catalog_match",
    suggested_action="run_calibration",
    blocking_recommendation=True,
)

_SHADOW_REPORT = ShadowSavingsReport(
    period_from="2026-01-01",
    period_to="2026-03-31",
    total_workloads=120,
    workloads_with_recommendation=98,
    estimated_co2e_savings_kg=14.2,
    estimated_cost_savings_usd=350.0,
    by_class=[
        {"workload_class": "training", "count": 50, "co2e_savings_kg": 10.1, "cost_savings_usd": 250.0},
        {"workload_class": "fine_tuning", "count": 48, "co2e_savings_kg": 4.1, "cost_savings_usd": 100.0},
    ],
)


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
def _env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CARBONCTL_API_KEY", "test-key")
    monkeypatch.setenv("CARBONCTL_BASE_URL", "http://localhost:8000")


def test_submit_shows_workload_id(tmp_path: Path) -> None:
    job = tmp_path / "job.yaml"
    job.write_text(
        "name: test-job\nworkload_class: training\nmodel_id: bert-base\nsource_region: us-east-1\n"
    )
    with patch("carbonctl.commands.submit.CarbonClient", return_value=_make_client()):
        result = runner.invoke(app, ["submit", str(job)])
    assert result.exit_code == 0, result.output
    assert "wl-abc123" in result.output
    assert "training" in result.output


def test_status_shows_recommendation(tmp_path: Path) -> None:
    with patch("carbonctl.commands.status.CarbonClient", return_value=_make_client()):
        result = runner.invoke(app, ["status", "wl-abc123"])
    assert result.exit_code == 0, result.output
    assert "recommendation" in result.output
    assert "0.82" in result.output
    assert "A100-80GB" in result.output or "a100" in result.output.lower()


def test_status_shows_data_request(tmp_path: Path) -> None:
    mock = _make_client()
    mock.get_recommendation.return_value = _DATA_REQUEST
    with patch("carbonctl.commands.status.CarbonClient", return_value=mock):
        result = runner.invoke(app, ["status", "wl-abc123"])
    assert result.exit_code == 0, result.output
    assert "data_request" in result.output
    assert "no_catalog_match" in result.output


def test_shadow_report_shows_savings(tmp_path: Path) -> None:
    with patch("carbonctl.commands.shadow_report.CarbonClient", return_value=_make_client()):
        result = runner.invoke(app, ["shadow-report"])
    assert result.exit_code == 0, result.output
    assert "350" in result.output
    assert "14" in result.output
    assert "training" in result.output
