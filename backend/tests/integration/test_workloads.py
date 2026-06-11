"""Integration tests for workload submission, profiling, and DataRequest flow."""
import uuid
from datetime import UTC, datetime

import httpx
import pytest

from app.db.session import get_session
from app.models.catalog import AIModel, Hardware
from app.models.recommendation import Recommendation

pytestmark = pytest.mark.integration


@pytest.fixture
async def auth_headers(client: httpx.AsyncClient) -> dict[str, str]:
    email = f"workload-test-{uuid.uuid4().hex[:8]}@example.com"
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"workload-tenant-{uuid.uuid4().hex[:6]}",
            "email": email,
            "password": "pass123",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
async def known_model_and_hw() -> tuple[uuid.UUID, uuid.UUID]:
    """Return (model_id, hardware_id) for a pair that has an efficiency profile in the catalog."""
    async with get_session(tenant_id=None) as session:
        from sqlalchemy import select

        model_result = await session.execute(select(AIModel).where(AIModel.name == "llama-3-8b"))
        model = model_result.scalar_one()

        hw_result = await session.execute(
            select(Hardware).where(Hardware.model == "A100-SXM4-80GB")
        )
        hw = hw_result.scalar_one()
    return model.id, hw.id


@pytest.fixture
async def unknown_model_id() -> uuid.UUID:
    """Insert a model with no efficiency profile."""
    mid = uuid.uuid4()
    async with get_session(tenant_id=None) as session:
        session.add(
            AIModel(
                id=mid,
                name=f"unknown-model-{mid.hex[:8]}",
                family="unknown-family",
                architecture="transformer",
                parameter_count=99_000_000_000,
                framework="pytorch",
                default_precision="fp32",
            )
        )
    return mid


def _workload_payload(
    model_id: uuid.UUID,
    hardware_id: uuid.UUID,
    *,
    workload_class: str = "training",
) -> dict[str, object]:
    return {
        "name": f"test-workload-{uuid.uuid4().hex[:6]}",
        "workload_class": workload_class,
        "model_id": str(model_id),
        "framework": "pytorch",
        "submitted_config": {
            "hardware_id": str(hardware_id),
            "region": "us-east-1",
            "precision": "bf16",
            "estimated_duration_hours": 2.0,
        },
        "sla": {"max_cost_usd": 100.0, "max_latency_ms": 3600000},
        "data_location": "us-east-1",
        "data_size_gb": 50.0,
        "allowed_regions": ["us-east-1", "eu-west-1"],
    }


async def test_submit_workload_returns_201(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    model_id, hw_id = known_model_and_hw
    resp = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["workload_class"] == "training"
    assert "id" in body


async def test_known_model_hw_gets_ready_status(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    """An exact catalog match should yield high enough confidence → status READY."""
    model_id, hw_id = known_model_and_hw
    resp = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["status"] == "ready"


async def test_unknown_model_gets_data_requested_status(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    unknown_model_id: uuid.UUID,
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    """No catalog match for unknown model → confidence below threshold → DATA_REQUESTED."""
    _, hw_id = known_model_and_hw
    resp = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(unknown_model_id, hw_id),
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["status"] == "data_requested"


async def test_recommendation_endpoint_returns_data_request(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    unknown_model_id: uuid.UUID,
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    _, hw_id = known_model_and_hw
    submit = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(unknown_model_id, hw_id),
        headers=auth_headers,
    )
    assert submit.status_code == 201, submit.text
    workload_id = submit.json()["id"]

    rec = await client.get(
        f"/api/v1/workloads/{workload_id}/recommendation",
        headers=auth_headers,
    )
    assert rec.status_code == 200, rec.text
    body = rec.json()
    assert body["type"] == "data_request"
    assert body["suggested_action"] == "run_calibration"
    assert body["blocking_recommendation"] is True


async def test_recommendation_returns_404_for_ready_workload_without_recommendation(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    """READY workload has no Recommendation yet (Step 7) → 404."""
    model_id, hw_id = known_model_and_hw
    submit = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=auth_headers,
    )
    assert submit.status_code == 201, submit.text
    workload_id = submit.json()["id"]

    rec = await client.get(
        f"/api/v1/workloads/{workload_id}/recommendation",
        headers=auth_headers,
    )
    assert rec.status_code == 404


async def test_list_workloads_returns_submitted_workload(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    model_id, hw_id = known_model_and_hw
    submit = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=auth_headers,
    )
    wid = submit.json()["id"]

    resp = await client.get("/api/v1/workloads", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    ids = [w["id"] for w in resp.json()["items"]]
    assert wid in ids


async def test_list_workloads_filter_by_status(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    model_id, hw_id = known_model_and_hw
    await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=auth_headers,
    )

    resp = await client.get(
        "/api/v1/workloads?status=ready",
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    for w in resp.json()["items"]:
        assert w["status"] == "ready"


async def test_get_workload_by_id(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    model_id, hw_id = known_model_and_hw
    submit = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=auth_headers,
    )
    wid = submit.json()["id"]

    resp = await client.get(f"/api/v1/workloads/{wid}", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["id"] == wid


async def test_get_workload_404_for_missing_id(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    resp = await client.get(
        f"/api/v1/workloads/{uuid.uuid4()}",
        headers=auth_headers,
    )
    assert resp.status_code == 404


async def test_cancel_pending_workload(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    """A workload in DATA_REQUESTED state cannot be cancelled (wrong terminal state).
    Submit an unknown model to land in data_requested, then verify cancel fails with 400."""
    _, hw_id = known_model_and_hw

    unknown_mid = uuid.uuid4()
    async with get_session(tenant_id=None) as session:

        session.add(
            AIModel(
                id=unknown_mid,
                name=f"cancel-test-model-{unknown_mid.hex[:8]}",
                family="unknown",
                architecture="transformer",
                parameter_count=1_000_000,
                framework="pytorch",
                default_precision="fp32",
            )
        )

    submit = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(unknown_mid, hw_id),
        headers=auth_headers,
    )
    wid = submit.json()["id"]
    assert submit.json()["status"] == "data_requested"

    resp = await client.delete(f"/api/v1/workloads/{wid}", headers=auth_headers)
    assert resp.status_code == 400


async def test_classifier_all_five_classes_accepted(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    """All 5 workload classes are accepted at submission."""
    model_id, hw_id = known_model_and_hw
    classes = [
        "latency_critical_inference",
        "background_inference",
        "training",
        "fine_tuning",
        "eval_experiment",
    ]
    for wc in classes:
        resp = await client.post(
            "/api/v1/workloads",
            json=_workload_payload(model_id, hw_id, workload_class=wc),
            headers=auth_headers,
        )
        assert resp.status_code == 201, f"Failed for class {wc}: {resp.text}"
        assert resp.json()["workload_class"] == wc


async def _make_recommendation(workload_id: uuid.UUID, tenant_id: uuid.UUID) -> uuid.UUID:
    """Insert a rank-1 Recommendation row directly for testing apply endpoint."""
    rec_id = uuid.uuid4()
    async with get_session(tenant_id=None) as session:
        session.add(
            Recommendation(
                id=rec_id,
                tenant_id=tenant_id,
                workload_id=workload_id,
                rank=1,
                config={"hardware_id": str(uuid.uuid4()), "region": "us-east-1"},
                predicted_co2e_kg=0.5,
                predicted_cost_usd=10.0,
                predicted_egress_cost_usd=0.1,
                predicted_latency_ms=3_600_000.0,
                confidence=0.85,
                explanation="test recommendation",
                naive_default_baseline={"hardware_id": str(uuid.uuid4()), "region": "us-east-1"},
                counterfactual_alternatives={},
                generated_at=datetime.now(UTC),
            )
        )
    return rec_id


async def test_apply_recommendation_shadow_returns_403(
    client: httpx.AsyncClient,
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    email = f"apply-shadow-{uuid.uuid4().hex[:8]}@example.com"
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"apply-shadow-{uuid.uuid4().hex[:6]}",
            "email": email,
            "password": "pass",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    model_id, hw_id = known_model_and_hw
    submit = await client.post(
        "/api/v1/workloads", json=_workload_payload(model_id, hw_id), headers=headers
    )
    assert submit.status_code == 201
    wid = submit.json()["id"]

    resp = await client.post(f"/api/v1/workloads/{wid}/recommendation/apply", headers=headers)
    assert resp.status_code == 403
    assert resp.json()["code"] == "shadow_mode_restriction"


async def test_apply_recommendation_no_recommendation_returns_404(
    client: httpx.AsyncClient,
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    email = f"apply-norec-{uuid.uuid4().hex[:8]}@example.com"
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"apply-norec-{uuid.uuid4().hex[:6]}",
            "email": email,
            "password": "pass",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    await client.post(
        "/api/v1/tenants/me/mode", json={"to_mode": "advisory", "reason": "test"}, headers=headers
    )

    model_id, hw_id = known_model_and_hw
    submit = await client.post(
        "/api/v1/workloads", json=_workload_payload(model_id, hw_id), headers=headers
    )
    wid = submit.json()["id"]

    resp = await client.post(f"/api/v1/workloads/{wid}/recommendation/apply", headers=headers)
    assert resp.status_code == 404


async def test_apply_recommendation_advisory_returns_200(
    client: httpx.AsyncClient,
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    email = f"apply-ok-{uuid.uuid4().hex[:8]}@example.com"
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"apply-ok-{uuid.uuid4().hex[:6]}",
            "email": email,
            "password": "pass",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    tenant_id = uuid.UUID(reg.json()["tenant_id"])
    headers = {"Authorization": f"Bearer {token}"}

    await client.post(
        "/api/v1/tenants/me/mode", json={"to_mode": "advisory", "reason": "test"}, headers=headers
    )

    model_id, hw_id = known_model_and_hw
    submit = await client.post(
        "/api/v1/workloads", json=_workload_payload(model_id, hw_id), headers=headers
    )
    assert submit.status_code == 201
    wid = uuid.UUID(submit.json()["id"])

    rec_id = await _make_recommendation(wid, tenant_id)

    resp = await client.post(f"/api/v1/workloads/{wid}/recommendation/apply", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["workload_id"] == str(wid)
    assert body["recommendation_id"] == str(rec_id)
    assert "applied_at" in body
    assert body["mode"] == "advisory"


async def test_cross_tenant_workload_not_visible(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    known_model_and_hw: tuple[uuid.UUID, uuid.UUID],
) -> None:
    model_id, hw_id = known_model_and_hw
    submit = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=auth_headers,
    )
    wid = submit.json()["id"]

    other_email = f"other-{uuid.uuid4().hex[:8]}@example.com"
    other_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"other-tenant-{uuid.uuid4().hex[:6]}",
            "email": other_email,
            "password": "pass123",
        },
    )
    other_token = other_resp.json()["access_token"]
    other_headers = {"Authorization": f"Bearer {other_token}"}

    resp = await client.get(f"/api/v1/workloads/{wid}", headers=other_headers)
    assert resp.status_code == 404
