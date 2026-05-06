"""Integration tests for the optimizer engine and recommendation endpoint (§5.5, §7)."""
import uuid

import httpx
import pytest
from sqlalchemy import select

from app.db.session import get_session
from app.models.catalog import AIModel, Hardware
from app.models.recommendation import DataRequest, Recommendation
from app.models.tenant import Tenant
from app.models.workload import Workload

pytestmark = pytest.mark.integration


@pytest.fixture
async def auth_headers(client: httpx.AsyncClient) -> dict[str, str]:
    email = f"opt-test-{uuid.uuid4().hex[:8]}@example.com"
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"opt-tenant-{uuid.uuid4().hex[:6]}",
            "email": email,
            "password": "pass123",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
async def known_model_and_hw() -> tuple[uuid.UUID, uuid.UUID]:
    async with get_session(tenant_id=None) as session:
        model_result = await session.execute(select(AIModel).where(AIModel.name == "llama-3-8b"))
        model = model_result.scalar_one()
        hw_result = await session.execute(select(Hardware).where(Hardware.model == "A100-SXM4-80GB"))
        hw = hw_result.scalar_one()
    return model.id, hw.id


def _workload_payload(
    model_id: uuid.UUID,
    hw_id: uuid.UUID,
    *,
    allowed_regions: list[str] | None = None,
) -> dict[str, object]:
    return {
        "name": f"opt-test-{uuid.uuid4().hex[:6]}",
        "workload_class": "background_inference",
        "model_id": str(model_id),
        "framework": "pytorch",
        "submitted_config": {
            "hardware_id": str(hw_id),
            "region": "us-east-1",
            "precision": "bf16",
            "estimated_duration_hours": 1.0,
        },
        "sla": {"max_cost_usd": 1000.0, "max_latency_ms": 100_000_000},
        "data_location": "us-east-1",
        "data_size_gb": 10.0,
        "allowed_regions": allowed_regions or ["us-east-1", "eu-west-1"],
    }


async def _run_optimizer_inline(workload_id: uuid.UUID) -> None:
    """Bypass RQ and run the optimizer synchronously — for integration tests only."""
    from app.services.optimizer.engine import run_optimization

    async with get_session(tenant_id=None) as db:
        wl_result = await db.execute(select(Workload).where(Workload.id == workload_id))
        workload = wl_result.scalar_one()
        tenant_result = await db.execute(select(Tenant).where(Tenant.id == workload.tenant_id))
        tenant = tenant_result.scalar_one()

    async with get_session(tenant_id=workload.tenant_id) as db:
        await run_optimization(workload, tenant, db)


async def test_recommendation_endpoint_returns_recommendation(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    """background_inference workload → run optimizer → RecommendationOut with all §5.5 fields."""
    model_id, hw_id = known_model_and_hw
    resp = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["status"] == "ready"
    workload_id = uuid.UUID(resp.json()["id"])

    await _run_optimizer_inline(workload_id)

    rec = await client.get(
        f"/api/v1/workloads/{workload_id}/recommendation",
        headers=auth_headers,
    )
    assert rec.status_code == 200, rec.text
    body = rec.json()
    assert body["type"] == "recommendation"
    assert body["rank"] == 1
    assert "config" in body
    assert "hardware_id" in body["config"]
    assert "region" in body["config"]
    assert "naive_default_baseline" in body
    assert "counterfactual_alternatives" in body
    assert "explanation" in body
    assert body["confidence"] > 0.0
    assert body["predicted_co2e_kg"] > 0.0
    assert body["predicted_cost_usd"] > 0.0


async def test_recommendation_only_uses_allowed_regions(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    """Narrow allowed_regions → recommendation region must be in the allowed set."""
    model_id, hw_id = known_model_and_hw
    allowed = ["eu-west-1"]
    resp = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id, allowed_regions=allowed),
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    workload_id = uuid.UUID(resp.json()["id"])

    await _run_optimizer_inline(workload_id)

    rec = await client.get(
        f"/api/v1/workloads/{workload_id}/recommendation",
        headers=auth_headers,
    )
    assert rec.status_code == 200, rec.text
    body = rec.json()
    if body["type"] == "recommendation":
        assert body["config"]["region"] in allowed


async def test_naive_default_baseline_stored(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    """Recommendation must carry naive_default_baseline with submitted config snapshot."""
    model_id, hw_id = known_model_and_hw
    resp = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=auth_headers,
    )
    workload_id = uuid.UUID(resp.json()["id"])

    await _run_optimizer_inline(workload_id)

    rec = await client.get(
        f"/api/v1/workloads/{workload_id}/recommendation",
        headers=auth_headers,
    )
    body = rec.json()
    if body["type"] == "recommendation":
        baseline = body["naive_default_baseline"]
        assert "config" in baseline
        assert baseline["config"]["region"] == "us-east-1"


async def test_low_confidence_workload_returns_data_request(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    """Workload with no allowed regions → no compliant candidates → DataRequest from optimizer."""
    model_id, hw_id = known_model_and_hw
    resp = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id, allowed_regions=["nonexistent-region-xyz"]),
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    workload_id = uuid.UUID(resp.json()["id"])

    await _run_optimizer_inline(workload_id)

    rec = await client.get(
        f"/api/v1/workloads/{workload_id}/recommendation",
        headers=auth_headers,
    )
    assert rec.status_code == 200, rec.text
    body = rec.json()
    assert body["type"] == "data_request"
    assert body["reason"] == "no_compliant_candidates"
    assert body["blocking_recommendation"] is True
