"""Integration tests for the Validation Service — runs, variance, auto-demotion (§5.6, §7)."""
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app.db.session import get_session
from app.models.catalog import AIModel, Hardware
from app.models.tenant import Tenant
from app.models.workload import Workload

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

async def _register(client: httpx.AsyncClient) -> dict[str, str]:
    uid = uuid.uuid4().hex[:8]
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"val-tenant-{uid}",
            "email": f"val-{uid}@example.com",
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
        "name": f"val-workload-{uuid.uuid4().hex[:6]}",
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


async def _run_optimizer_inline(workload_id: uuid.UUID) -> None:
    from app.services.optimizer.engine import run_optimization

    async with get_session(tenant_id=None) as db:
        wl = (await db.execute(select(Workload).where(Workload.id == workload_id))).scalar_one()
        tenant = (
            await db.execute(select(Tenant).where(Tenant.id == wl.tenant_id))
        ).scalar_one()

    async with get_session(tenant_id=wl.tenant_id) as db:
        await run_optimization(wl, tenant, db)


async def _run_validation_inline(workload_run_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    """Bypass RQ and run the validation service synchronously."""
    from app.models.workload import WorkloadRun
    from app.services.validation_service import check_and_demote_if_needed, record_validation

    async with get_session(tenant_id=tenant_id) as db:
        result = await db.execute(
            select(WorkloadRun).where(WorkloadRun.id == workload_run_id)
        )
        run = result.scalar_one()
        await record_validation(run, db)
        await check_and_demote_if_needed(tenant_id, db)


# ---------------------------------------------------------------------------
# Summary endpoint — unauthenticated baseline
# ---------------------------------------------------------------------------

async def test_validation_summary_returns_200(
    client: httpx.AsyncClient,
) -> None:
    """Fresh tenant has no records — summary should return 200 with zero counts."""
    reg = await _register(client)
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    resp = await client.get("/api/v1/validation/summary", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["window_days"] == 7
    assert body["metrics"]["record_count"] == 0
    assert body["sustained_variance"] == 0.0


async def test_validation_by_class_returns_empty_list(
    client: httpx.AsyncClient,
) -> None:
    reg = await _register(client)
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    resp = await client.get("/api/v1/validation/by-class", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == []


async def test_validation_by_model_returns_empty_list(
    client: httpx.AsyncClient,
) -> None:
    reg = await _register(client)
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    resp = await client.get("/api/v1/validation/by-model", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == []


# ---------------------------------------------------------------------------
# POST /workloads/{id}/runs
# ---------------------------------------------------------------------------

async def test_create_run_returns_201(
    client: httpx.AsyncClient,
) -> None:
    """POST /runs with a finished_at → 201 with WorkloadRunRead."""
    reg = await _register(client)
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    model_id, hw_id = await _known_model_and_hw()

    wl_resp = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=headers,
    )
    assert wl_resp.status_code == 201
    workload_id = wl_resp.json()["id"]

    now = datetime.now(UTC)
    run_resp = await client.post(
        f"/api/v1/workloads/{workload_id}/runs",
        json={
            "started_at": (now - timedelta(hours=1)).isoformat(),
            "finished_at": now.isoformat(),
            "actual_energy_kwh": 0.35,
            "actual_co2e_kg": 0.14,
            "actual_cost_usd": 0.45,
            "actual_egress_cost_usd": 0.02,
            "actual_latency_ms": 3_700_000.0,
            "hardware_used": "A100-SXM4-80GB",
            "region": "us-east-1",
        },
        headers=headers,
    )
    assert run_resp.status_code == 201, run_resp.text
    body = run_resp.json()
    assert body["workload_id"] == workload_id
    assert body["actual_co2e_kg"] == pytest.approx(0.14)
    assert body["hardware_used"] == "A100-SXM4-80GB"


async def test_create_run_wrong_tenant_returns_404(
    client: httpx.AsyncClient,
) -> None:
    """Run cannot be created against another tenant's workload."""
    reg_a = await _register(client)
    reg_b = await _register(client)
    headers_a = {"Authorization": f"Bearer {reg_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {reg_b['access_token']}"}
    model_id, hw_id = await _known_model_and_hw()

    wl_resp = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=headers_a,
    )
    assert wl_resp.status_code == 201
    workload_id = wl_resp.json()["id"]

    now = datetime.now(UTC)
    run_resp = await client.post(
        f"/api/v1/workloads/{workload_id}/runs",
        json={
            "started_at": (now - timedelta(hours=1)).isoformat(),
            "finished_at": now.isoformat(),
            "actual_co2e_kg": 0.1,
            "actual_cost_usd": 0.5,
            "hardware_used": "A100-SXM4-80GB",
            "region": "us-east-1",
        },
        headers=headers_b,  # wrong tenant
    )
    assert run_resp.status_code == 404


# ---------------------------------------------------------------------------
# Full happy path: workload → optimizer → run → validation → summary
# ---------------------------------------------------------------------------

async def test_validation_happy_path(
    client: httpx.AsyncClient,
) -> None:
    """Submit workload → run optimizer → POST run with actuals → validate → summary reflects it."""
    reg = await _register(client)
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    tenant_id = uuid.UUID(reg["tenant_id"])
    model_id, hw_id = await _known_model_and_hw()

    # Submit workload
    wl_resp = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=headers,
    )
    assert wl_resp.status_code == 201
    workload_id = uuid.UUID(wl_resp.json()["id"])

    # Run optimizer inline to produce a Recommendation
    await _run_optimizer_inline(workload_id)

    # Confirm recommendation exists
    rec_resp = await client.get(
        f"/api/v1/workloads/{workload_id}/recommendation",
        headers=headers,
    )
    assert rec_resp.status_code == 200
    assert rec_resp.json()["type"] == "recommendation"

    # POST a completed run with actuals close to the prediction (low variance)
    now = datetime.now(UTC)
    run_resp = await client.post(
        f"/api/v1/workloads/{workload_id}/runs",
        json={
            "started_at": (now - timedelta(hours=1)).isoformat(),
            "finished_at": now.isoformat(),
            "actual_energy_kwh": 0.35,
            "actual_co2e_kg": 0.13,
            "actual_cost_usd": 0.04,
            "actual_egress_cost_usd": 0.0,
            "actual_latency_ms": 3_650_000.0,
            "hardware_used": "A100-SXM4-80GB",
            "region": "us-east-1",
        },
        headers=headers,
    )
    assert run_resp.status_code == 201
    run_id = uuid.UUID(run_resp.json()["id"])

    # Run validation inline (bypasses RQ)
    await _run_validation_inline(run_id, tenant_id)

    # Summary should now have 1 record
    summary_resp = await client.get("/api/v1/validation/summary", headers=headers)
    assert summary_resp.status_code == 200
    body = summary_resp.json()
    assert body["metrics"]["record_count"] == 1
    assert "sustained_variance" in body

    # by-class should have 1 entry
    cls_resp = await client.get("/api/v1/validation/by-class", headers=headers)
    assert cls_resp.status_code == 200
    by_class = cls_resp.json()
    assert len(by_class) == 1
    assert by_class[0]["workload_class"] == "background_inference"

    # by-model should have 1 entry
    mdl_resp = await client.get("/api/v1/validation/by-model", headers=headers)
    assert mdl_resp.status_code == 200
    assert len(mdl_resp.json()) == 1


# ---------------------------------------------------------------------------
# High-variance → auto-demotion path
# ---------------------------------------------------------------------------

async def test_high_variance_triggers_demotion(
    client: httpx.AsyncClient,
) -> None:
    """3 high-variance runs over 7 days → tenant demoted one step."""
    from app.core.enums import OperationalMode
    from app.services import mode_service

    reg = await _register(client)
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    tenant_id = uuid.UUID(reg["tenant_id"])
    model_id, hw_id = await _known_model_and_hw()

    # Promote tenant to advisory (starts shadow → advisory)
    async with get_session(tenant_id=None) as db:
        tenant_result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
        _tenant_obj = tenant_result.scalar_one()
        user_id = uuid.UUID(reg["user_id"])

        async with get_session(tenant_id=None) as promote_db:
            await mode_service.promote(
                tenant_id=tenant_id,
                to_mode=OperationalMode.ADVISORY,
                user_id=user_id,
                reason="test setup",
                db=promote_db,
            )

    # Submit workload and run optimizer
    wl_resp = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=headers,
    )
    assert wl_resp.status_code == 201
    workload_id = uuid.UUID(wl_resp.json()["id"])
    await _run_optimizer_inline(workload_id)

    # Create 3 runs with very high variance actuals (2x predicted → ~100% variance)
    now = datetime.now(UTC)
    for i in range(3):
        run_resp = await client.post(
            f"/api/v1/workloads/{workload_id}/runs",
            json={
                "started_at": (now - timedelta(hours=3 + i)).isoformat(),
                "finished_at": (now - timedelta(hours=2 + i)).isoformat(),
                "actual_energy_kwh": 1.0,
                # 10x the typical prediction → massive co2e/cost variance
                "actual_co2e_kg": 10.0,
                "actual_cost_usd": 10.0,
                "actual_egress_cost_usd": 0.0,
                "actual_latency_ms": 3_600_000.0,
                "hardware_used": "A100-SXM4-80GB",
                "region": "us-east-1",
            },
            headers=headers,
        )
        assert run_resp.status_code == 201
        run_id = uuid.UUID(run_resp.json()["id"])
        await _run_validation_inline(run_id, tenant_id)

    # Tenant should now be demoted to shadow
    async with get_session(tenant_id=None) as db:
        result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant_after = result.scalar_one()

    assert tenant_after.operational_mode == OperationalMode.SHADOW
