"""Integration tests for session-level tenant isolation.

Requires a running PostgreSQL instance with the migration applied.
Mark: integration (skipped in CI without a real DB).
"""
import uuid

import pytest

from app.core.enums import OperationalMode, TenantPlan, WorkloadClass, WorkloadStatus
from app.db.session import get_session
from app.models.tenant import Tenant
from app.models.workload import Workload

pytestmark = pytest.mark.integration


async def _create_tenant(name: str) -> Tenant:
    async with get_session(tenant_id=None) as session:
        tenant = Tenant(
            id=uuid.uuid4(),
            name=name,
            plan=TenantPlan.FREE,
            operational_mode=OperationalMode.SHADOW,
            confidence_threshold=0.5,
            settings={},
        )
        session.add(tenant)
    return tenant


async def _create_workload(tenant: Tenant, model_id: uuid.UUID, name: str) -> Workload:
    async with get_session(tenant_id=None) as session:
        workload = Workload(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            name=name,
            workload_class=WorkloadClass.TRAINING,
            model_id=model_id,
            framework="pytorch",
            status=WorkloadStatus.PENDING,
            submitted_config={},
            sla={},
            data_location="s3://test/data",
            data_size_gb=1.0,
            allowed_regions=[],
            meta={},
        )
        session.add(workload)
    return workload


@pytest.mark.asyncio
async def test_tenant_sees_only_own_workloads(tmp_model_id: uuid.UUID) -> None:
    """A scoped session must not return another tenant's workloads."""
    from sqlalchemy import select

    tenant_a = await _create_tenant("tenant-a")
    tenant_b = await _create_tenant("tenant-b")

    wl_a = await _create_workload(tenant_a, tmp_model_id, "job-a")
    _wl_b = await _create_workload(tenant_b, tmp_model_id, "job-b")

    async with get_session(tenant_id=tenant_a.id) as session:
        result = await session.execute(select(Workload))
        rows = result.scalars().all()

    ids = {w.id for w in rows}
    assert wl_a.id in ids
    assert _wl_b.id not in ids


@pytest.mark.asyncio
async def test_null_tenant_id_bypasses_filter(tmp_model_id: uuid.UUID) -> None:
    """tenant_id=None (admin/seed context) returns workloads from all tenants."""
    from sqlalchemy import select

    tenant_a = await _create_tenant("bypass-a")
    tenant_b = await _create_tenant("bypass-b")

    wl_a = await _create_workload(tenant_a, tmp_model_id, "bypass-job-a")
    wl_b = await _create_workload(tenant_b, tmp_model_id, "bypass-job-b")

    async with get_session(tenant_id=None) as session:
        result = await session.execute(
            select(Workload).where(Workload.name.in_(["bypass-job-a", "bypass-job-b"]))
        )
        rows = result.scalars().all()

    ids = {w.id for w in rows}
    assert wl_a.id in ids
    assert wl_b.id in ids


@pytest.mark.asyncio
async def test_cross_tenant_id_returns_empty(tmp_model_id: uuid.UUID) -> None:
    """Session scoped to tenant A must return 0 rows for tenant B's data."""
    from sqlalchemy import select

    tenant_a = await _create_tenant("cross-a")
    tenant_b = await _create_tenant("cross-b")

    await _create_workload(tenant_b, tmp_model_id, "cross-job-b")

    async with get_session(tenant_id=tenant_a.id) as session:
        result = await session.execute(
            select(Workload).where(Workload.tenant_id == tenant_b.id)
        )
        rows = result.scalars().all()

    assert rows == []
