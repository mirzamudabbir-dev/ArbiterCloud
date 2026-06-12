"""Razorpay subscription/cancellation/webhook business logic (§IND-9, step 21)."""
import uuid

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.billing.base import BillingAdapter, BillingWebhookEvent
from app.core.enums import SubscriptionStatus, TenantPlan
from app.core.exceptions import NotFoundError
from app.models.audit import AuditLog
from app.models.billing import Subscription
from app.models.tenant import Tenant

log = structlog.get_logger()

# Razorpay subscription statuses: created, authenticated, active, pending,
# halted, cancelled, completed, expired, paused.
_PAST_DUE_STATUSES = {"pending", "halted"}
_CANCELED_STATUSES = {"cancelled", "completed", "expired"}


async def get_subscription(tenant: Tenant, db: AsyncSession) -> Subscription | None:
    result = await db.execute(
        select(Subscription).where(Subscription.tenant_id == tenant.id)
    )
    return result.scalar_one_or_none()


async def create_checkout_session(
    tenant: Tenant,
    user_email: str,
    adapter: BillingAdapter,
) -> str:
    return await adapter.create_checkout_session(
        tenant_id=str(tenant.id),
        customer_email=user_email,
    )


async def cancel_subscription(
    tenant: Tenant,
    db: AsyncSession,
    adapter: BillingAdapter,
) -> None:
    subscription = await get_subscription(tenant, db)
    if subscription is None or subscription.razorpay_subscription_id is None:
        raise NotFoundError("No active subscription found for this tenant")
    await adapter.cancel_subscription(subscription.razorpay_subscription_id)


async def _get_subscription_by_razorpay_id(
    razorpay_subscription_id: str, db: AsyncSession
) -> Subscription | None:
    result = await db.execute(
        select(Subscription).where(
            Subscription.razorpay_subscription_id == razorpay_subscription_id
        )
    )
    return result.scalar_one_or_none()


def _status_for_razorpay_status(status: str | None) -> SubscriptionStatus:
    if status == "active":
        return SubscriptionStatus.ACTIVE
    if status in _PAST_DUE_STATUSES:
        return SubscriptionStatus.PAST_DUE
    if status in _CANCELED_STATUSES:
        return SubscriptionStatus.CANCELED
    return SubscriptionStatus.INCOMPLETE


def _plan_for_status(status: SubscriptionStatus) -> TenantPlan:
    return TenantPlan.PRO if status == SubscriptionStatus.ACTIVE else TenantPlan.FREE


async def _audit(
    db: AsyncSession, tenant_id: uuid.UUID, action: str, subscription: Subscription
) -> None:
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            user_id=None,
            action=action,
            resource_type="subscription",
            resource_id=subscription.id,
            payload={"razorpay_subscription_id": subscription.razorpay_subscription_id},
        )
    )


async def handle_webhook_event(
    event: BillingWebhookEvent, db: AsyncSession
) -> None:
    if event.type == "subscription.activated":
        await _handle_subscription_activated(event, db)
    elif event.type in {"subscription.charged", "subscription.pending", "subscription.halted"}:
        await _handle_subscription_updated(event, db)
    elif event.type in {"subscription.cancelled", "subscription.completed"}:
        await _handle_subscription_canceled(event, db)
    else:
        log.info("billing_webhook_ignored", event_type=event.type)


async def _handle_subscription_activated(event: BillingWebhookEvent, db: AsyncSession) -> None:
    if event.client_reference_id is None:
        log.warning("billing_webhook_missing_tenant_reference", event_type=event.type)
        return
    tenant_id = uuid.UUID(event.client_reference_id)

    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()
    if tenant is None:
        log.warning("billing_webhook_unknown_tenant", tenant_id=tenant_id)
        return

    subscription = await get_subscription(tenant, db)
    if subscription is None:
        subscription = Subscription(tenant_id=tenant_id, razorpay_customer_id="")
        db.add(subscription)

    subscription.razorpay_customer_id = (
        event.customer_id or subscription.razorpay_customer_id
    )
    subscription.razorpay_subscription_id = event.subscription_id
    subscription.plan = TenantPlan.PRO
    subscription.status = SubscriptionStatus.ACTIVE
    subscription.current_period_end = event.current_period_end
    tenant.plan = TenantPlan.PRO
    await db.flush()

    await _audit(db, tenant_id, "billing.subscription_activated", subscription)
    log.info("billing.subscription_activated", tenant_id=tenant_id)


async def _handle_subscription_updated(event: BillingWebhookEvent, db: AsyncSession) -> None:
    if event.subscription_id is None:
        return
    subscription = await _get_subscription_by_razorpay_id(event.subscription_id, db)
    if subscription is None:
        log.warning(
            "billing_webhook_unknown_subscription",
            razorpay_subscription_id=event.subscription_id,
        )
        return

    result = await db.execute(select(Tenant).where(Tenant.id == subscription.tenant_id))
    tenant = result.scalar_one_or_none()

    subscription.status = _status_for_razorpay_status(event.status)
    subscription.plan = _plan_for_status(subscription.status)
    if event.current_period_end is not None:
        subscription.current_period_end = event.current_period_end
    if tenant is not None:
        tenant.plan = subscription.plan
    await db.flush()

    await _audit(db, subscription.tenant_id, "billing.subscription_updated", subscription)
    log.info("billing.subscription_updated", tenant_id=subscription.tenant_id, status=event.status)


async def _handle_subscription_canceled(event: BillingWebhookEvent, db: AsyncSession) -> None:
    if event.subscription_id is None:
        return
    subscription = await _get_subscription_by_razorpay_id(event.subscription_id, db)
    if subscription is None:
        log.warning(
            "billing_webhook_unknown_subscription",
            razorpay_subscription_id=event.subscription_id,
        )
        return

    result = await db.execute(select(Tenant).where(Tenant.id == subscription.tenant_id))
    tenant = result.scalar_one_or_none()

    subscription.status = SubscriptionStatus.CANCELED
    subscription.plan = TenantPlan.FREE
    if tenant is not None:
        tenant.plan = TenantPlan.FREE
    await db.flush()

    await _audit(db, subscription.tenant_id, "billing.subscription_canceled", subscription)
    log.info("billing.subscription_canceled", tenant_id=subscription.tenant_id)
