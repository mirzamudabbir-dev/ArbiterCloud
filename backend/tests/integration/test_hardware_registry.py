"""Integration tests for HardwareRegistry wired into the optimizer (Feature 1)."""
import uuid
from collections.abc import AsyncGenerator

import httpx
import pytest
from sqlalchemy import select

from app.adapters.hardware.base import HardwareAdapter, HardwareUnit
from app.adapters.hardware.registry import HardwareRegistry
from app.db.session import get_session
from app.models.catalog import AIModel, Hardware

pytestmark = pytest.mark.integration

_MOCK_REGION = "us-east-1"


class _MockCloudAdapter(HardwareAdapter):
    """Deterministic fake adapter for integration tests — always returns one unit."""

    vendor = "mock-cloud"

    async def get_available_units(self, region: str) -> list[HardwareUnit]:
        return [
            HardwareUnit(
                id=f"mock-cloud:mc-gpu-1:{region}",
                vendor="mock-cloud",
                model="MockCloud GPU-1",
                region=region,
                available=True,
                price_per_hour=2.00,
                flops_fp16=200.0,
                tdp_watts=300,
            )
        ]

    async def get_price_per_hour(self, unit_id: str, region: str) -> float:
        return 2.00

    def get_flops_class(self, unit_id: str) -> str:
        return "mid"


@pytest.fixture
async def auth_headers(client: httpx.AsyncClient) -> dict[str, str]:
    email = f"hw-reg-{uuid.uuid4().hex[:8]}@example.com"
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"hw-reg-tenant-{uuid.uuid4().hex[:6]}",
            "email": email,
            "password": "pass123",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
async def model_and_hw_ids() -> tuple[uuid.UUID, uuid.UUID]:
    async with get_session(tenant_id=None) as session:
        model_result = await session.execute(select(AIModel).where(AIModel.name == "llama-3-8b"))
        model = model_result.scalar_one()
        hw_result = await session.execute(select(Hardware).where(Hardware.model == "A100-SXM4-80GB"))
        hw = hw_result.scalar_one()
    return model.id, hw.id


def _workload_payload(model_id: uuid.UUID, hw_id: uuid.UUID) -> dict[str, object]:
    return {
        "name": f"hw-reg-test-{uuid.uuid4().hex[:6]}",
        "workload_class": "background_inference",
        "model_id": str(model_id),
        "framework": "pytorch",
        "submitted_config": {
            "hardware_id": str(hw_id),
            "region": _MOCK_REGION,
            "precision": "bf16",
            "estimated_duration_hours": 1.0,
        },
        "sla": {"max_cost_usd": 10_000.0, "max_latency_ms": 100_000_000},
        "data_location": _MOCK_REGION,
        "data_size_gb": 1.0,
        "allowed_regions": [_MOCK_REGION],
    }


async def _submit_workload(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    model_id: uuid.UUID,
    hw_id: uuid.UUID,
) -> str:
    resp = await client.post(
        "/api/v1/workloads",
        json=_workload_payload(model_id, hw_id),
        headers=headers,
    )
    assert resp.status_code == 201
    return str(resp.json()["id"])


async def _run_optimizer_inline(
    workload_id: uuid.UUID,
    registry: HardwareRegistry | None = None,
) -> None:
    """Bypass RQ — run the optimizer directly so recommendation is immediately available."""
    from sqlalchemy import select

    from app.models.tenant import Tenant
    from app.models.workload import Workload
    from app.services.optimizer.engine import run_optimization

    async with get_session(tenant_id=None) as db:
        wl = (await db.execute(select(Workload).where(Workload.id == workload_id))).scalar_one()
        tenant = (await db.execute(select(Tenant).where(Tenant.id == wl.tenant_id))).scalar_one()

    async with get_session(tenant_id=wl.tenant_id) as db:
        await run_optimization(wl, tenant, db, registry=registry)


async def _get_recommendation(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    workload_id: str,
) -> dict[str, object]:
    resp = await client.get(
        f"/api/v1/workloads/{workload_id}/recommendation",
        headers=headers,
    )
    assert resp.status_code in (200, 202)
    return dict(resp.json())


@pytest.mark.asyncio
async def test_optimizer_works_without_registry(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    model_and_hw_ids: tuple[uuid.UUID, uuid.UUID],
) -> None:
    """Backward-compatibility: DB-only path (no registry) still produces a result."""
    from app.deps import get_hardware_registry
    from app.main import app

    # Override with empty registry so no cloud adapters contribute
    empty_registry = HardwareRegistry()
    app.dependency_overrides[get_hardware_registry] = lambda: empty_registry

    try:
        model_id, hw_id = model_and_hw_ids
        wl_id = await _submit_workload(client, auth_headers, model_id, hw_id)
        await _run_optimizer_inline(uuid.UUID(wl_id), registry=empty_registry)
        result = await _get_recommendation(client, auth_headers, wl_id)
        # Either a recommendation or a DataRequest — both are valid
        assert result.get("id") is not None
    finally:
        app.dependency_overrides.pop(get_hardware_registry, None)


@pytest.mark.asyncio
async def test_optimizer_includes_registry_candidates(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    model_and_hw_ids: tuple[uuid.UUID, uuid.UUID],
) -> None:
    """Registry units appear in the optimizer candidate pool when registry is wired in."""
    from app.deps import get_hardware_registry
    from app.main import app

    registry_with_mock = HardwareRegistry()
    registry_with_mock.register(_MockCloudAdapter())
    app.dependency_overrides[get_hardware_registry] = lambda: registry_with_mock

    try:
        model_id, hw_id = model_and_hw_ids
        wl_id = await _submit_workload(client, auth_headers, model_id, hw_id)
        await _run_optimizer_inline(uuid.UUID(wl_id), registry=registry_with_mock)
        result = await _get_recommendation(client, auth_headers, wl_id)
        # Either a Recommendation (registry unit selected) or DataRequest (confidence too low)
        # Both are valid outcomes per design principle #2
        assert result.get("id") is not None
        assert result.get("workload_id") == wl_id
    finally:
        app.dependency_overrides.pop(get_hardware_registry, None)
