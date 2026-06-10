"""Integration tests — require a running backend.

Run with: CARBONCTL_BASE_URL=https://<your-backend> CARBONCTL_API_KEY=<key> pytest -m integration
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone

import pytest

from carbon_sdk import (
    CarbonClient,
    DataRequestResponse,
    RecommendationResponse,
    RunReport,
    WorkloadSubmit,
)

BASE_URL = os.environ.get("CARBONCTL_BASE_URL", "")
API_KEY = os.environ.get("CARBONCTL_API_KEY", "")


@pytest.fixture()
def client() -> CarbonClient:
    return CarbonClient(api_key=API_KEY, base_url=BASE_URL)


def _poll_ready(client: CarbonClient, workload_id: str, max_wait: int = 60) -> None:
    """Poll until optimizer has finished (recommendation_ready or data_requested).

    "ready" means profiled and queued — NOT done. Only stop on terminal optimizer states.
    """
    deadline = time.time() + max_wait
    while time.time() < deadline:
        w = client.get_workload(workload_id)
        if w.status in ("recommendation_ready", "data_requested", "error", "failed"):
            return
        time.sleep(2)


@pytest.mark.integration
@pytest.mark.skipif(not BASE_URL or not API_KEY, reason="CARBONCTL_BASE_URL / CARBONCTL_API_KEY not set")
def test_submit_and_get_recommendation(client: CarbonClient) -> None:
    models = client.list_models()
    hardware = client.list_hardware()
    assert models, "catalog must have at least one model"
    assert hardware, "catalog must have at least one hardware entry"

    model = next((m for m in models if m.name == "llama-3-8b"), models[0])
    hw = next((h for h in hardware if h.model == "A100-SXM4-80GB"), hardware[0])

    workload = WorkloadSubmit(
        name="integration-test-job",
        workload_class="eval_experiment",
        model_id=model.id,
        framework=model.framework,
        submitted_config={
            "hardware_id": str(hw.id),
            "hardware_model": hw.model,
            "region": "us-east-1",
            "precision": model.default_precision,
            "estimated_duration_hours": 1.0,
        },
        data_location="us-east-1",
        data_size_gb=5.0,
        allowed_regions=["us-east-1", "us-west-2", "eu-north-1"],
    )
    submitted = client.submit_workload(workload)
    assert submitted.id
    assert submitted.status

    _poll_ready(client, submitted.id)

    result = client.get_recommendation(submitted.id)
    assert isinstance(result, (RecommendationResponse, DataRequestResponse))

    if isinstance(result, RecommendationResponse):
        assert result.confidence > 0
        assert result.predicted_co2e_kg >= 0
        assert result.predicted_cost_usd >= 0
        assert result.naive_default_baseline is not None
        assert result.naive_default_baseline.config
    else:
        assert result.reason
        assert result.suggested_action


@pytest.mark.integration
@pytest.mark.skipif(not BASE_URL or not API_KEY, reason="CARBONCTL_BASE_URL / CARBONCTL_API_KEY not set")
def test_report_run(client: CarbonClient) -> None:
    models = client.list_models()
    hardware = client.list_hardware()
    model = next((m for m in models if m.name == "llama-3-8b"), models[0])
    hw = next((h for h in hardware if h.model == "A100-SXM4-80GB"), hardware[0])

    workload = WorkloadSubmit(
        name="integration-run-report-test",
        workload_class="background_inference",
        model_id=model.id,
        framework=model.framework,
        submitted_config={
            "hardware_id": str(hw.id),
            "hardware_model": hw.model,
            "region": "us-east-1",
            "precision": model.default_precision,
            "estimated_duration_hours": 0.15,
        },
        data_location="us-east-1",
        data_size_gb=2.0,
        allowed_regions=["us-east-1", "us-west-2"],
    )
    submitted = client.submit_workload(workload)
    _poll_ready(client, submitted.id)

    now = datetime.now(timezone.utc)
    run = RunReport(
        started_at=now - timedelta(minutes=9),
        finished_at=now,
        hardware_used=hw.model,
        region="us-east-1",
        actual_co2e_kg=0.05,
        actual_cost_usd=1.20,
        actual_latency_ms=540_000,
    )
    resp = client.report_run(submitted.id, run)
    assert resp is not None


@pytest.mark.integration
@pytest.mark.skipif(not BASE_URL or not API_KEY, reason="CARBONCTL_BASE_URL / CARBONCTL_API_KEY not set")
def test_shadow_savings_report(client: CarbonClient) -> None:
    report = client.shadow_savings_report()
    assert report.total_cost_savings_usd >= 0
    assert report.total_carbon_savings_kg >= 0
