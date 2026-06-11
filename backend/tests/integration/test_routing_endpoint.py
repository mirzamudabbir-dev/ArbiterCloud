"""Integration tests for POST /api/v1/workloads/{id}/route (Feature 2)."""
import uuid

import httpx
import pytest

pytestmark = pytest.mark.integration


@pytest.fixture
async def auth_headers(client: httpx.AsyncClient) -> dict[str, str]:
    email = f"route-test-{uuid.uuid4().hex[:8]}@example.com"
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"route-tenant-{uuid.uuid4().hex[:6]}",
            "email": email,
            "password": "pass123",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
async def submitted_workload_id(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
) -> uuid.UUID:
    """Submit a workload and return its id."""
    from sqlalchemy import select

    from app.db.session import get_session
    from app.models.catalog import AIModel

    async with get_session(tenant_id=None) as session:
        result = await session.execute(select(AIModel).where(AIModel.name == "llama-3-8b"))
        model = result.scalar_one()

    resp = await client.post(
        "/api/v1/workloads",
        headers=auth_headers,
        json={
            "name": "route-test-job",
            "workload_class": "training",
            "model_id": str(model.id),
            "framework": "pytorch",
            "submitted_config": {"region": "us-east-1"},
            "sla": {"min_accuracy": 0.85, "max_latency_ms": 120000},
            "data_location": "us-east-1",
            "data_size_gb": 50.0,
            "allowed_regions": ["us-east-1", "eu-west-1"],
        },
    )
    assert resp.status_code == 201
    return uuid.UUID(resp.json()["id"])


async def test_route_returns_routing_decision(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    submitted_workload_id: uuid.UUID,
) -> None:
    resp = await client.post(
        f"/api/v1/workloads/{submitted_workload_id}/route",
        headers=auth_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "tier" in body
    assert body["tier"] in ("simple", "moderate", "complex")
    assert "recommended_model_id" in body
    assert "rationale" in body
    assert "score" in body
    assert "alternatives" in body


async def test_route_score_is_in_range(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    submitted_workload_id: uuid.UUID,
) -> None:
    resp = await client.post(
        f"/api/v1/workloads/{submitted_workload_id}/route",
        headers=auth_headers,
    )
    assert resp.status_code == 200
    score_value = resp.json()["score"]["value"]
    assert 0.0 <= score_value <= 1.0


async def test_route_unknown_workload_returns_404(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    resp = await client.post(
        f"/api/v1/workloads/{uuid.uuid4()}/route",
        headers=auth_headers,
    )
    assert resp.status_code == 404


async def test_route_requires_auth(
    client: httpx.AsyncClient,
    submitted_workload_id: uuid.UUID,
) -> None:
    resp = await client.post(f"/api/v1/workloads/{submitted_workload_id}/route")
    assert resp.status_code in (401, 403)
