"""Integration tests for reporting endpoints — summary, shadow savings, export (§7)."""
import csv
import io
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app.db.session import get_session
from app.models.catalog import AIModel, Hardware
from app.models.recommendation import Recommendation
from app.models.workload import Workload

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _register(client: httpx.AsyncClient) -> dict[str, str]:
    uid = uuid.uuid4().hex[:8]
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"report-tenant-{uid}",
            "email": f"report-{uid}@example.com",
            "password": "pass123",
        },
    )
    assert resp.status_code == 201
    return resp.json()  # type: ignore[no-any-return]


async def _known_model_and_hw() -> tuple[uuid.UUID, uuid.UUID]:
    async with get_session(tenant_id=None) as session:
        model_result = await session.execute(
            select(AIModel).where(AIModel.name == "llama-3-8b")
        )
        model = model_result.scalar_one()
        hw_result = await session.execute(
            select(Hardware).where(Hardware.model == "A100-SXM4-80GB")
        )
        hw = hw_result.scalar_one()
    return model.id, hw.id


def _workload_payload(model_id: uuid.UUID, hw_id: uuid.UUID) -> dict[str, object]:
    return {
        "name": f"report-wl-{uuid.uuid4().hex[:6]}",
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
        "allowed_regions": ["us-east-1", "eu-west-1"],
    }


async def _seed_recommendations(
    tenant_id: uuid.UUID,
    count: int = 20,
) -> None:
    """Insert Recommendation rows directly — bypasses optimizer for speed."""
    model_id, hw_id = await _known_model_and_hw()
    now = datetime.now(UTC)

    async with get_session(tenant_id=tenant_id) as db:
        for _ in range(count):
            wl = Workload(
                tenant_id=tenant_id,
                name=f"seed-wl-{uuid.uuid4().hex[:6]}",
                workload_class="background_inference",
                model_id=model_id,
                framework="pytorch",
                status="pending",
                submitted_config={"hardware_id": str(hw_id), "region": "us-east-1"},
                sla={"max_cost_usd": 500.0},
                data_location="us-east-1",
                data_size_gb=5.0,
                allowed_regions=["us-east-1"],
            )
            db.add(wl)
            await db.flush()

            rec = Recommendation(
                tenant_id=tenant_id,
                workload_id=wl.id,
                rank=1,
                config={"hardware_id": str(hw_id), "region": "us-east-1", "precision": "bf16"},
                predicted_co2e_kg=0.5,
                predicted_cost_usd=10.0,
                predicted_egress_cost_usd=0.1,
                predicted_latency_ms=3_600_000.0,
                confidence=0.85,
                explanation="seeded for test",
                naive_default_baseline={
                    "baseline_hardware_id": str(hw_id),
                    "baseline_region": "us-east-1",
                    "baseline_cost_usd": 14.0,
                    "baseline_co2e_kg": 0.7,
                    "baseline_latency_ms": 4_000_000.0,
                },
                generated_at=now,
            )
            db.add(rec)


# ---------------------------------------------------------------------------
# GET /reports/summary
# ---------------------------------------------------------------------------

async def test_summary_returns_200(client: httpx.AsyncClient) -> None:
    reg = await _register(client)
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    resp = await client.get("/api/v1/reports/summary", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert "total_workloads" in body
    assert "recommendations_issued" in body
    assert "total_cost_savings_usd" in body
    assert "total_carbon_savings_kg" in body


async def test_summary_counts_seeded_data(client: httpx.AsyncClient) -> None:
    reg = await _register(client)
    tenant_id = uuid.UUID(reg["tenant_id"])
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    await _seed_recommendations(tenant_id, count=20)

    now = datetime.now(UTC)
    params = {
        "from_dt": (now - timedelta(hours=1)).isoformat(),
        "to_dt": (now + timedelta(minutes=1)).isoformat(),
    }
    resp = await client.get("/api/v1/reports/summary", params=params, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_workloads"] == 20
    assert body["recommendations_issued"] == 20


# ---------------------------------------------------------------------------
# GET /reports/shadow-savings
# ---------------------------------------------------------------------------

async def test_shadow_savings_returns_200(client: httpx.AsyncClient) -> None:
    reg = await _register(client)
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    resp = await client.get("/api/v1/reports/shadow-savings", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert "total_cost_savings_usd" in body
    assert "by_class" in body


async def test_shadow_savings_positive_with_seeded_data(client: httpx.AsyncClient) -> None:
    reg = await _register(client)
    tenant_id = uuid.UUID(reg["tenant_id"])
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    # Seed 20 recs with baseline_cost=14.0, predicted_cost=10.0 → saving=4.0 each
    await _seed_recommendations(tenant_id, count=20)

    resp = await client.get("/api/v1/reports/shadow-savings", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_cost_savings_usd"] == pytest.approx(80.0)   # 20 * 4.0
    assert body["total_carbon_savings_kg"] == pytest.approx(4.0)   # 20 * (0.7-0.5)
    assert len(body["by_class"]) == 1
    assert body["by_class"][0]["workload_class"] == "background_inference"
    assert body["by_class"][0]["recommendation_count"] == 20


# ---------------------------------------------------------------------------
# POST /reports/export + GET /reports/exports/{id}
# ---------------------------------------------------------------------------

async def _run_export_inline(export_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    """Bypass RQ — run the worker function directly in-process."""
    from app.workers.reporting_worker import _run
    await _run(export_id, tenant_id)


async def test_export_csv_flow(client: httpx.AsyncClient) -> None:
    reg = await _register(client)
    tenant_id = uuid.UUID(reg["tenant_id"])
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    await _seed_recommendations(tenant_id, count=5)

    # POST → 202
    post_resp = await client.post(
        "/api/v1/reports/export",
        json={"format": "csv"},
        headers=headers,
    )
    assert post_resp.status_code == 202
    export_id = uuid.UUID(post_resp.json()["id"])

    # Run worker inline
    await _run_export_inline(export_id, tenant_id)

    # GET → complete
    get_resp = await client.get(f"/api/v1/reports/exports/{export_id}", headers=headers)
    assert get_resp.status_code == 200
    body = get_resp.json()
    assert body["status"] == "complete"
    assert body["download_url"] is not None

    # Download CSV via real HTTP (presigned MinIO URL — not routed through ASGI)
    async with httpx.AsyncClient() as bare_client:
        download_resp = await bare_client.get(body["download_url"])
    assert download_resp.status_code == 200
    assert "csv" in download_resp.headers.get("content-type", "")

    rows = list(csv.reader(io.StringIO(download_resp.text)))
    assert rows[0] == [
        "workload_id",
        "workload_class",
        "predicted_cost_usd",
        "baseline_cost_usd",
        "cost_savings_usd",
        "predicted_co2e_kg",
        "baseline_co2e_kg",
        "carbon_savings_kg",
        "confidence",
        "generated_at",
        "variance_co2e_pct",
        "variance_cost_pct",
        "variance_latency_pct",
    ]
    assert len(rows) == 6  # header + 5 data rows


async def test_export_pdf_flow(client: httpx.AsyncClient) -> None:
    reg = await _register(client)
    tenant_id = uuid.UUID(reg["tenant_id"])
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    await _seed_recommendations(tenant_id, count=3)

    post_resp = await client.post(
        "/api/v1/reports/export",
        json={"format": "pdf"},
        headers=headers,
    )
    assert post_resp.status_code == 202
    export_id = uuid.UUID(post_resp.json()["id"])

    await _run_export_inline(export_id, tenant_id)

    get_resp = await client.get(f"/api/v1/reports/exports/{export_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["status"] == "complete"
    download_url = get_resp.json()["download_url"]

    async with httpx.AsyncClient() as bare_client:
        pdf_resp = await bare_client.get(download_url)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:4] == b"%PDF"


async def test_export_not_found_for_other_tenant(client: httpx.AsyncClient) -> None:
    reg_a = await _register(client)
    reg_b = await _register(client)
    headers_a = {"Authorization": f"Bearer {reg_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {reg_b['access_token']}"}

    post_resp = await client.post(
        "/api/v1/reports/export",
        json={"format": "csv"},
        headers=headers_a,
    )
    assert post_resp.status_code == 202
    export_id = post_resp.json()["id"]

    get_resp = await client.get(f"/api/v1/reports/exports/{export_id}", headers=headers_b)
    assert get_resp.status_code == 404


async def test_export_pending_before_worker_runs(client: httpx.AsyncClient) -> None:
    reg = await _register(client)
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    post_resp = await client.post(
        "/api/v1/reports/export",
        json={"format": "csv"},
        headers=headers,
    )
    assert post_resp.status_code == 202
    export_id = post_resp.json()["id"]

    get_resp = await client.get(f"/api/v1/reports/exports/{export_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["status"] == "pending"
