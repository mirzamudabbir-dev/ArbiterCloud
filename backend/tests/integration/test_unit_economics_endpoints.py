"""Integration tests for unit economics endpoints — requires running DB."""
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest

pytestmark = pytest.mark.integration


async def _register(client: httpx.AsyncClient, suffix: str) -> str:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"ue-test-{suffix}",
            "email": f"ue-{suffix}@example.com",
            "password": "s3cr3tpass",
        },
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["access_token"])


async def test_create_and_list_metric(client: httpx.AsyncClient) -> None:
    token = await _register(client, uuid.uuid4().hex[:6])
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.post(
        "/api/v1/unit-economics/metrics",
        headers=headers,
        json={
            "name": "successful_interaction",
            "unit": "interaction",
            "description": "Customer success",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["name"] == "successful_interaction"
    assert data["unit"] == "interaction"
    assert "id" in data

    list_resp = await client.get("/api/v1/unit-economics/metrics", headers=headers)
    assert list_resp.status_code == 200, list_resp.text
    metrics = list_resp.json()
    assert len(metrics) >= 1
    assert any(m["name"] == "successful_interaction" for m in metrics)


async def test_ingest_events_bulk(client: httpx.AsyncClient) -> None:
    token = await _register(client, uuid.uuid4().hex[:6])
    headers = {"Authorization": f"Bearer {token}"}

    # Create a metric first
    metric_resp = await client.post(
        "/api/v1/unit-economics/metrics",
        headers=headers,
        json={"name": "queries", "unit": "query"},
    )
    assert metric_resp.status_code == 201
    metric_id = metric_resp.json()["id"]

    now = datetime.now(UTC)
    resp = await client.post(
        "/api/v1/unit-economics/events",
        headers=headers,
        json={
            "events": [
                {"metric_id": metric_id, "value": 1.0, "occurred_at": now.isoformat()},
                {
                    "metric_id": metric_id,
                    "value": 2.0,
                    "occurred_at": (now + timedelta(seconds=1)).isoformat(),
                },
                {
                    "metric_id": metric_id,
                    "value": 1.5,
                    "occurred_at": (now + timedelta(seconds=2)).isoformat(),
                },
            ]
        },
    )
    assert resp.status_code == 201, resp.text
    events = resp.json()
    assert len(events) == 3
    assert all(e["metric_id"] == metric_id for e in events)


async def test_get_attribution_empty(client: httpx.AsyncClient) -> None:
    token = await _register(client, uuid.uuid4().hex[:6])
    headers = {"Authorization": f"Bearer {token}"}

    metric_resp = await client.post(
        "/api/v1/unit-economics/metrics",
        headers=headers,
        json={"name": "docs_processed", "unit": "document"},
    )
    metric_id = metric_resp.json()["id"]

    from_dt = (datetime.now(UTC) - timedelta(days=7)).isoformat()
    to_dt = datetime.now(UTC).isoformat()

    resp = await client.get(
        "/api/v1/unit-economics/attribution",
        headers=headers,
        params={"metric_id": metric_id, "from": from_dt, "to": to_dt},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json() == []


async def test_get_attribution_trend_empty(client: httpx.AsyncClient) -> None:
    token = await _register(client, uuid.uuid4().hex[:6])
    headers = {"Authorization": f"Bearer {token}"}

    metric_resp = await client.post(
        "/api/v1/unit-economics/metrics",
        headers=headers,
        json={"name": "revenue_events", "unit": "dollar"},
    )
    metric_id = metric_resp.json()["id"]

    resp = await client.get(
        "/api/v1/unit-economics/attribution/trend",
        headers=headers,
        params={"metric_id": metric_id},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["metric_id"] == metric_id
    assert data["points"] == []
