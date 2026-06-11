"""Integration tests for the individual-accounts schema (step 16, §IND-3).

Requires a running PostgreSQL instance with migration 0009 applied.
"""
import uuid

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
)
from app.db.seed import seed_regions
from app.db.session import get_session
from app.models.billing import Subscription
from app.models.carbon import Region
from app.models.catalog import AIModel
from app.models.external_account import ExternalAccountLink
from app.models.tenant import Tenant

pytestmark = pytest.mark.integration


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
            stripe_customer_id="cus_a",
            plan=TenantPlan.FREE,
            status=SubscriptionStatus.INCOMPLETE,
        )
        sub_b = Subscription(
            id=uuid.uuid4(),
            tenant_id=tenant_b.id,
            stripe_customer_id="cus_b",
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
                stripe_customer_id="cus_1",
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
                    stripe_customer_id="cus_2",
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
