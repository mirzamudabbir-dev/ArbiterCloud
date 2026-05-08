"""Integration tests — require a running backend.

Run with: CARBONCTL_BASE_URL=http://localhost:8000 CARBONCTL_API_KEY=<key> pytest -m integration
"""
from __future__ import annotations

import os
import time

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


def _poll_ready(client: CarbonClient, workload_id: str, max_wait: int = 30) -> None:
    deadline = time.time() + max_wait
    while time.time() < deadline:
        w = client.get_workload(workload_id)
        if w.status in ("ready", "error", "failed"):
            return
        time.sleep(1)


@pytest.mark.integration
@pytest.mark.skipif(not BASE_URL or not API_KEY, reason="CARBONCTL_BASE_URL / CARBONCTL_API_KEY not set")
def test_submit_and_get_recommendation(client: CarbonClient) -> None:
    workload = WorkloadSubmit(
        name="integration-test-job",
        workload_class="eval_experiment",
        model_id="bert-base-uncased",
        source_region="us-east-1",
        expected_duration_s=600,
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
    else:
        assert result.reason
        assert result.suggested_action


@pytest.mark.integration
@pytest.mark.skipif(not BASE_URL or not API_KEY, reason="CARBONCTL_BASE_URL / CARBONCTL_API_KEY not set")
def test_report_run(client: CarbonClient) -> None:
    workload = WorkloadSubmit(
        name="integration-run-report-test",
        workload_class="background_inference",
        model_id="bert-base-uncased",
        source_region="us-east-1",
    )
    submitted = client.submit_workload(workload)
    _poll_ready(client, submitted.id)

    run = RunReport(
        actual_co2e_kg=0.05,
        actual_cost_usd=1.20,
        actual_duration_s=540,
        region="us-east-1",
    )
    resp = client.report_run(submitted.id, run)
    assert resp is not None


@pytest.mark.integration
@pytest.mark.skipif(not BASE_URL or not API_KEY, reason="CARBONCTL_BASE_URL / CARBONCTL_API_KEY not set")
def test_shadow_savings_report(client: CarbonClient) -> None:
    report = client.shadow_savings_report()
    assert report.total_workloads >= 0
    assert report.estimated_co2e_savings_kg >= 0
    assert report.estimated_cost_savings_usd >= 0
