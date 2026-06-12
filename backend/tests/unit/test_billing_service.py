"""Unit tests for billing_service — checkout, cancellation, webhook handling (§IND-9, step 21)."""
import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.adapters.billing.base import BillingWebhookEvent
from app.core.enums import SubscriptionStatus, TenantPlan
from app.core.exceptions import NotFoundError
from app.models.billing import Subscription
from app.models.tenant import Tenant
from app.services import billing_service

_TENANT_ID = uuid.uuid4()
_SUBSCRIPTION_ID = uuid.uuid4()


def _db_with_results(*results: object) -> AsyncMock:
    db = AsyncMock()
    side_effects = []
    for result in results:
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = result
        side_effects.append(mock_result)
    db.execute = AsyncMock(side_effect=side_effects)
    db.add = MagicMock()
    db.flush = AsyncMock()
    return db


def _tenant(plan: str = TenantPlan.FREE) -> MagicMock:
    tenant = MagicMock(spec=Tenant)
    tenant.id = _TENANT_ID
    tenant.plan = plan
    return tenant


def _subscription(
    plan: str = TenantPlan.PRO,
    status: str = SubscriptionStatus.ACTIVE,
    razorpay_subscription_id: str | None = "sub_123",
) -> MagicMock:
    sub = MagicMock(spec=Subscription)
    sub.id = _SUBSCRIPTION_ID
    sub.tenant_id = _TENANT_ID
    sub.razorpay_customer_id = "cust_123"
    sub.razorpay_subscription_id = razorpay_subscription_id
    sub.plan = plan
    sub.status = status
    sub.current_period_end = None
    return sub


def _audit_actions(db: AsyncMock) -> list[str]:
    return [
        call.args[0].action
        for call in db.add.call_args_list
        if type(call.args[0]).__name__ == "AuditLog"
    ]


# ── get_subscription ────────────────────────────────────────────────────────


async def test_get_subscription_returns_none_when_no_row() -> None:
    db = _db_with_results(None)
    tenant = _tenant()

    assert await billing_service.get_subscription(tenant, db) is None


# ── create_checkout_session / cancel_subscription ───────────────────────────


async def test_create_checkout_session_calls_adapter() -> None:
    tenant = _tenant()
    adapter = AsyncMock()
    adapter.create_checkout_session.return_value = "https://rzp.io/i/abc"

    url = await billing_service.create_checkout_session(tenant, "user@example.com", adapter)

    assert url == "https://rzp.io/i/abc"
    adapter.create_checkout_session.assert_awaited_once_with(
        tenant_id=str(_TENANT_ID),
        customer_email="user@example.com",
    )


async def test_cancel_subscription_raises_not_found_without_subscription() -> None:
    db = _db_with_results(None)
    tenant = _tenant()
    adapter = AsyncMock()

    with pytest.raises(NotFoundError):
        await billing_service.cancel_subscription(tenant, db, adapter)


async def test_cancel_subscription_raises_not_found_without_razorpay_id() -> None:
    db = _db_with_results(_subscription(razorpay_subscription_id=None))
    tenant = _tenant()
    adapter = AsyncMock()

    with pytest.raises(NotFoundError):
        await billing_service.cancel_subscription(tenant, db, adapter)


async def test_cancel_subscription_calls_adapter_with_subscription_id() -> None:
    db = _db_with_results(_subscription())
    tenant = _tenant()
    adapter = AsyncMock()

    await billing_service.cancel_subscription(tenant, db, adapter)

    adapter.cancel_subscription.assert_awaited_once_with("sub_123")


# ── handle_webhook_event: subscription.activated ────────────────────────────


async def test_subscription_activated_creates_subscription_and_activates_tenant() -> None:
    tenant = _tenant(plan=TenantPlan.FREE)
    db = _db_with_results(tenant, None)  # Tenant lookup, then no existing Subscription

    event = BillingWebhookEvent(
        type="subscription.activated",
        customer_id="cust_123",
        subscription_id="sub_123",
        status="active",
        current_period_end=datetime(2026, 7, 1, tzinfo=UTC),
        client_reference_id=str(_TENANT_ID),
    )

    await billing_service.handle_webhook_event(event, db)

    assert tenant.plan == TenantPlan.PRO
    new_subscription = next(
        call.args[0]
        for call in db.add.call_args_list
        if isinstance(call.args[0], Subscription)
    )
    assert new_subscription.tenant_id == _TENANT_ID
    assert new_subscription.razorpay_customer_id == "cust_123"
    assert new_subscription.razorpay_subscription_id == "sub_123"
    assert new_subscription.plan == TenantPlan.PRO
    assert new_subscription.status == SubscriptionStatus.ACTIVE
    assert _audit_actions(db) == ["billing.subscription_activated"]


async def test_subscription_activated_updates_existing_subscription() -> None:
    tenant = _tenant(plan=TenantPlan.FREE)
    existing = _subscription(plan=TenantPlan.FREE, status=SubscriptionStatus.INCOMPLETE)
    db = _db_with_results(tenant, existing)

    event = BillingWebhookEvent(
        type="subscription.activated",
        customer_id="cust_123",
        subscription_id="sub_new",
        status="active",
        current_period_end=None,
        client_reference_id=str(_TENANT_ID),
    )

    await billing_service.handle_webhook_event(event, db)

    assert existing.razorpay_subscription_id == "sub_new"
    assert existing.plan == TenantPlan.PRO
    assert existing.status == SubscriptionStatus.ACTIVE
    assert tenant.plan == TenantPlan.PRO


async def test_subscription_activated_missing_client_reference_is_noop() -> None:
    db = _db_with_results()

    event = BillingWebhookEvent(
        type="subscription.activated",
        customer_id="cust_123",
        subscription_id="sub_123",
        status="active",
        current_period_end=None,
        client_reference_id=None,
    )

    await billing_service.handle_webhook_event(event, db)

    db.execute.assert_not_called()
    db.add.assert_not_called()


async def test_subscription_activated_unknown_tenant_is_noop() -> None:
    db = _db_with_results(None)  # Tenant lookup returns None

    event = BillingWebhookEvent(
        type="subscription.activated",
        customer_id="cust_123",
        subscription_id="sub_123",
        status="active",
        current_period_end=None,
        client_reference_id=str(_TENANT_ID),
    )

    await billing_service.handle_webhook_event(event, db)

    db.add.assert_not_called()


# ── handle_webhook_event: subscription.charged / pending / halted ──────────


async def test_subscription_charged_refreshes_period_and_keeps_pro() -> None:
    subscription = _subscription(plan=TenantPlan.PRO, status=SubscriptionStatus.ACTIVE)
    tenant = _tenant(plan=TenantPlan.PRO)
    db = _db_with_results(subscription, tenant)

    event = BillingWebhookEvent(
        type="subscription.charged",
        customer_id="cust_123",
        subscription_id="sub_123",
        status="active",
        current_period_end=datetime(2026, 8, 1, tzinfo=UTC),
        client_reference_id=None,
    )

    await billing_service.handle_webhook_event(event, db)

    assert subscription.status == SubscriptionStatus.ACTIVE
    assert subscription.plan == TenantPlan.PRO
    assert subscription.current_period_end == datetime(2026, 8, 1, tzinfo=UTC)
    assert tenant.plan == TenantPlan.PRO
    assert _audit_actions(db) == ["billing.subscription_updated"]


async def test_subscription_halted_sets_past_due_and_free() -> None:
    subscription = _subscription(plan=TenantPlan.PRO, status=SubscriptionStatus.ACTIVE)
    tenant = _tenant(plan=TenantPlan.PRO)
    db = _db_with_results(subscription, tenant)

    event = BillingWebhookEvent(
        type="subscription.halted",
        customer_id="cust_123",
        subscription_id="sub_123",
        status="halted",
        current_period_end=None,
        client_reference_id=None,
    )

    await billing_service.handle_webhook_event(event, db)

    assert subscription.status == SubscriptionStatus.PAST_DUE
    assert subscription.plan == TenantPlan.FREE
    assert tenant.plan == TenantPlan.FREE


async def test_subscription_updated_unknown_subscription_is_noop() -> None:
    db = _db_with_results(None)

    event = BillingWebhookEvent(
        type="subscription.charged",
        customer_id="cust_123",
        subscription_id="sub_unknown",
        status="active",
        current_period_end=None,
        client_reference_id=None,
    )

    await billing_service.handle_webhook_event(event, db)

    db.add.assert_not_called()


# ── handle_webhook_event: subscription.cancelled / completed ───────────────


async def test_subscription_cancelled_sets_free_and_audits() -> None:
    subscription = _subscription(plan=TenantPlan.PRO, status=SubscriptionStatus.ACTIVE)
    tenant = _tenant(plan=TenantPlan.PRO)
    db = _db_with_results(subscription, tenant)

    event = BillingWebhookEvent(
        type="subscription.cancelled",
        customer_id="cust_123",
        subscription_id="sub_123",
        status="cancelled",
        current_period_end=None,
        client_reference_id=None,
    )

    await billing_service.handle_webhook_event(event, db)

    assert subscription.status == SubscriptionStatus.CANCELED
    assert subscription.plan == TenantPlan.FREE
    assert tenant.plan == TenantPlan.FREE
    assert _audit_actions(db) == ["billing.subscription_canceled"]


async def test_subscription_cancelled_unknown_subscription_is_noop() -> None:
    db = _db_with_results(None)

    event = BillingWebhookEvent(
        type="subscription.cancelled",
        customer_id="cust_123",
        subscription_id="sub_unknown",
        status="cancelled",
        current_period_end=None,
        client_reference_id=None,
    )

    await billing_service.handle_webhook_event(event, db)

    db.add.assert_not_called()


# ── handle_webhook_event: unhandled event types ──────────────────────────────


async def test_unhandled_event_type_is_ignored() -> None:
    db = _db_with_results()

    event = BillingWebhookEvent(
        type="subscription.authenticated",
        customer_id="cust_123",
        subscription_id=None,
        status=None,
        current_period_end=None,
        client_reference_id=None,
    )

    await billing_service.handle_webhook_event(event, db)

    db.execute.assert_not_called()
    db.add.assert_not_called()
