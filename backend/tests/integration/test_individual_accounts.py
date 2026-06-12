"""Integration tests for the individual-accounts schema (step 16, §IND-3).

Requires a running PostgreSQL instance with migration 0009 applied.
"""
import uuid

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.enums import (
    AccountType,
    ExternalLinkStatus,
    ExternalProvider,
    OperationalMode,
    SubscriptionStatus,
    TenantPlan,
    WorkloadStatus,
)
from app.db.seed import seed_regions
from app.db.session import get_session
from app.models.billing import Subscription
from app.models.carbon import Region
from app.models.catalog import AIModel, Hardware
from app.models.external_account import ExternalAccountLink
from app.models.recommendation import DataRequest, Recommendation
from app.models.tenant import Tenant
from app.models.workload import Workload

pytestmark = pytest.mark.integration


@pytest.fixture
def unique_email() -> str:
    return f"test-{uuid.uuid4().hex[:8]}@example.com"


async def _create_tenant(name: str, account_type: str | None = None) -> Tenant:
    async with get_session(tenant_id=None) as session:
        kwargs: dict[str, object] = {}
        if account_type is not None:
            kwargs["account_type"] = account_type
        tenant = Tenant(
            id=uuid.uuid4(),
            name=name,
            plan=TenantPlan.FREE,
            operational_mode=OperationalMode.SHADOW,
            confidence_threshold=0.5,
            settings={},
            **kwargs,
        )
        session.add(tenant)
    return tenant


@pytest.mark.asyncio
async def test_tenant_account_type_defaults_to_organization() -> None:
    tenant = await _create_tenant("acct-default")

    async with get_session(tenant_id=None) as session:
        result = await session.execute(select(Tenant).where(Tenant.id == tenant.id))
        row = result.scalar_one()

    assert row.account_type == AccountType.ORGANIZATION


@pytest.mark.asyncio
async def test_tenant_account_type_can_be_individual() -> None:
    tenant = await _create_tenant("acct-individual", account_type=AccountType.INDIVIDUAL)

    async with get_session(tenant_id=None) as session:
        result = await session.execute(select(Tenant).where(Tenant.id == tenant.id))
        row = result.scalar_one()

    assert row.account_type == AccountType.INDIVIDUAL


@pytest.mark.asyncio
async def test_external_account_link_cross_tenant_isolation() -> None:
    tenant_a = await _create_tenant("link-a", account_type=AccountType.INDIVIDUAL)
    tenant_b = await _create_tenant("link-b", account_type=AccountType.INDIVIDUAL)

    async with get_session(tenant_id=None) as session:
        link_a = ExternalAccountLink(
            id=uuid.uuid4(),
            tenant_id=tenant_a.id,
            provider=ExternalProvider.RUNPOD,
            external_account_id="runpod-acct-a",
            encrypted_credential="enc-a",
            status=ExternalLinkStatus.CONNECTED,
        )
        link_b = ExternalAccountLink(
            id=uuid.uuid4(),
            tenant_id=tenant_b.id,
            provider=ExternalProvider.RUNPOD,
            external_account_id="runpod-acct-b",
            encrypted_credential="enc-b",
            status=ExternalLinkStatus.CONNECTED,
        )
        session.add_all([link_a, link_b])

    async with get_session(tenant_id=tenant_a.id) as session:
        result = await session.execute(select(ExternalAccountLink))
        rows = result.scalars().all()

    ids = {row.id for row in rows}
    assert link_a.id in ids
    assert link_b.id not in ids


@pytest.mark.asyncio
async def test_external_account_link_unique_per_tenant_and_provider() -> None:
    tenant = await _create_tenant("link-unique", account_type=AccountType.INDIVIDUAL)

    async with get_session(tenant_id=None) as session:
        session.add(
            ExternalAccountLink(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                provider=ExternalProvider.RUNPOD,
                external_account_id="runpod-acct-1",
                encrypted_credential="enc-1",
                status=ExternalLinkStatus.CONNECTED,
            )
        )

    with pytest.raises(IntegrityError):
        async with get_session(tenant_id=None) as session:
            session.add(
                ExternalAccountLink(
                    id=uuid.uuid4(),
                    tenant_id=tenant.id,
                    provider=ExternalProvider.RUNPOD,
                    external_account_id="runpod-acct-2",
                    encrypted_credential="enc-2",
                    status=ExternalLinkStatus.CONNECTED,
                )
            )


@pytest.mark.asyncio
async def test_subscription_cross_tenant_isolation() -> None:
    tenant_a = await _create_tenant("sub-a", account_type=AccountType.INDIVIDUAL)
    tenant_b = await _create_tenant("sub-b", account_type=AccountType.INDIVIDUAL)

    async with get_session(tenant_id=None) as session:
        sub_a = Subscription(
            id=uuid.uuid4(),
            tenant_id=tenant_a.id,
            razorpay_customer_id="cus_a",
            plan=TenantPlan.FREE,
            status=SubscriptionStatus.INCOMPLETE,
        )
        sub_b = Subscription(
            id=uuid.uuid4(),
            tenant_id=tenant_b.id,
            razorpay_customer_id="cus_b",
            plan=TenantPlan.FREE,
            status=SubscriptionStatus.INCOMPLETE,
        )
        session.add_all([sub_a, sub_b])

    async with get_session(tenant_id=tenant_a.id) as session:
        result = await session.execute(select(Subscription))
        rows = result.scalars().all()

    ids = {row.id for row in rows}
    assert sub_a.id in ids
    assert sub_b.id not in ids


@pytest.mark.asyncio
async def test_subscription_unique_per_tenant() -> None:
    tenant = await _create_tenant("sub-unique", account_type=AccountType.INDIVIDUAL)

    async with get_session(tenant_id=None) as session:
        session.add(
            Subscription(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                razorpay_customer_id="cus_1",
                plan=TenantPlan.FREE,
                status=SubscriptionStatus.INCOMPLETE,
            )
        )

    with pytest.raises(IntegrityError):
        async with get_session(tenant_id=None) as session:
            session.add(
                Subscription(
                    id=uuid.uuid4(),
                    tenant_id=tenant.id,
                    razorpay_customer_id="cus_2",
                    plan=TenantPlan.FREE,
                    status=SubscriptionStatus.INCOMPLETE,
                )
            )


@pytest.mark.asyncio
async def test_unidentified_workload_sentinel_model_seeded() -> None:
    async with get_session(tenant_id=None) as session:
        result = await session.execute(
            select(AIModel).where(AIModel.name == "unidentified-workload")
        )
        row = result.scalar_one()

    assert row.family == "unknown"
    assert row.architecture == "unknown"
    assert row.parameter_count == 0
    assert row.framework == "unknown"
    assert row.default_precision == "fp16"


@pytest.mark.asyncio
async def test_runpod_regions_seeded_with_real_avg_gco2_per_kwh() -> None:
    """Regression test: seed_regions() must apply each region's
    avg_gco2_per_kwh from regions.json, not silently fall back to the
    column's 380.0 server_default for newly-inserted rows (§IND-5)."""
    async with get_session(tenant_id=None) as session:
        await seed_regions(session)

    async with get_session(tenant_id=None) as session:
        result = await session.execute(
            select(Region).where(Region.code == "ca-montreal-1")
        )
        row = result.scalar_one()

    assert row.avg_gco2_per_kwh == pytest.approx(35.0)
    assert row.country == "CA"
    assert row.grid_zone == "CA-QC"


async def _create_workload(
    tenant_id: uuid.UUID,
    model_id: uuid.UUID,
    submitted_config: dict[str, object],
) -> Workload:
    workload = Workload(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name=f"unidentified-{uuid.uuid4().hex[:6]}",
        workload_class="background_inference",
        model_id=model_id,
        framework="pytorch",
        status=WorkloadStatus.ANALYZING.value,
        submitted_config=submitted_config,
        sla={},
        data_location="us-east-1",
        data_size_gb=1.0,
        allowed_regions=["us-east-1"],
        meta={},
    )
    async with get_session(tenant_id=None) as session:
        session.add(workload)
    return workload


async def _run_optimizer_inline(workload_id: uuid.UUID) -> Recommendation | DataRequest:
    from app.services.optimizer.engine import run_optimization

    async with get_session(tenant_id=None) as db:
        wl_result = await db.execute(select(Workload).where(Workload.id == workload_id))
        workload = wl_result.scalar_one()
        tenant_result = await db.execute(select(Tenant).where(Tenant.id == workload.tenant_id))
        tenant = tenant_result.scalar_one()

    async with get_session(tenant_id=workload.tenant_id) as db:
        return await run_optimization(workload, tenant, db)


@pytest.mark.asyncio
async def test_unidentified_workload_close_match_hardware_yields_recommendation() -> None:
    tenant = await _create_tenant("unident-close-match", account_type=AccountType.INDIVIDUAL)

    async with get_session(tenant_id=None) as session:
        sentinel_result = await session.execute(
            select(AIModel).where(AIModel.name == "unidentified-workload")
        )
        sentinel = sentinel_result.scalar_one()
        hw_result = await session.execute(
            select(Hardware).where(Hardware.model == "L4")
        )
        current_hw = hw_result.scalar_one()

    workload = await _create_workload(
        tenant.id,
        sentinel.id,
        {
            "hardware_id": str(current_hw.id),
            "region": "us-east-1",
            "estimated_duration_hours": 1.0,
        },
    )

    result = await _run_optimizer_inline(workload.id)

    assert isinstance(result, Recommendation)
    assert result.config["profile_source"] == "hardware_equivalence"
    assert result.confidence == pytest.approx(0.6)


@pytest.mark.asyncio
async def test_unidentified_workload_without_hardware_id_returns_data_request() -> None:
    tenant = await _create_tenant("unident-no-hw", account_type=AccountType.INDIVIDUAL)

    async with get_session(tenant_id=None) as session:
        sentinel_result = await session.execute(
            select(AIModel).where(AIModel.name == "unidentified-workload")
        )
        sentinel = sentinel_result.scalar_one()

    workload = await _create_workload(
        tenant.id,
        sentinel.id,
        {"region": "us-east-1", "estimated_duration_hours": 1.0},
    )

    result = await _run_optimizer_inline(workload.id)

    assert isinstance(result, DataRequest)
    assert result.reason == "no_model_identified"
    assert result.suggested_action == "classify_workload"


@pytest.mark.asyncio
async def test_all_runpod_regions_seeded() -> None:
    expected_codes = {
        "ca-montreal-1",
        "us-kansas-1",
        "us-california-1",
        "us-texas-1",
        "us-illinois-1",
        "us-northcarolina-1",
        "us-georgia-1",
        "eu-romania-1",
        "eu-netherlands-1",
        "eu-sweden-1",
        "eu-czech-1",
        "oc-australia-1",
        "ap-japan-1",
    }

    async with get_session(tenant_id=None) as session:
        await seed_regions(session)

    async with get_session(tenant_id=None) as session:
        result = await session.execute(
            select(Region).where(Region.code.in_(expected_codes))
        )
        rows = result.scalars().all()

    found_codes = {row.code for row in rows}
    assert found_codes == expected_codes
    for row in rows:
        assert row.country
        assert row.grid_zone
        assert row.avg_gco2_per_kwh > 0


@pytest.mark.asyncio
async def test_register_individual_without_tenant_name(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": unique_email, "password": "s3cr3tpass", "account_type": "individual"},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]

    me = await client.get(
        "/api/v1/tenants/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me.status_code == 200, me.text
    body = me.json()
    assert body["account_type"] == "individual"
    assert body["name"] == unique_email
    assert body["operational_mode"] == "shadow"


@pytest.mark.asyncio
async def test_register_without_account_type_defaults_to_organization(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"tenant_name": "org-default", "email": unique_email, "password": "s3cr3tpass"},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]

    me = await client.get(
        "/api/v1/tenants/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me.status_code == 200, me.text
    assert me.json()["account_type"] == "organization"


@pytest.mark.asyncio
async def test_register_organization_without_tenant_name_rejected(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": unique_email, "password": "s3cr3tpass"},
    )
    assert resp.status_code == 403, resp.text


@pytest.mark.asyncio
async def test_tenants_me_cross_tenant_isolation(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    other_email = f"other-{uuid.uuid4().hex[:8]}@example.com"

    reg_a = await client.post(
        "/api/v1/auth/register",
        json={"email": unique_email, "password": "s3cr3tpass", "account_type": "individual"},
    )
    token_a = reg_a.json()["access_token"]

    reg_b = await client.post(
        "/api/v1/auth/register",
        json={"email": other_email, "password": "s3cr3tpass", "account_type": "individual"},
    )
    tenant_b_id = reg_b.json()["tenant_id"]

    me_a = await client.get(
        "/api/v1/tenants/me",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert me_a.status_code == 200
    assert me_a.json()["id"] != tenant_b_id
