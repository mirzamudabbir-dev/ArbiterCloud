"""Razorpay billing endpoints — checkout, cancellation, subscription, webhook (§IND-9)."""
import structlog
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.billing.base import BillingAdapter
from app.core.enums import SubscriptionStatus, TenantPlan
from app.deps import (
    CurrentUser,
    get_billing_adapter,
    get_current_tenant,
    get_current_user,
    get_db,
    get_unscoped_db,
)
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.billing import (
    CancelSubscriptionResponse,
    CheckoutSessionResponse,
    SubscriptionRead,
)
from app.services import billing_service

log = structlog.get_logger()

router = APIRouter(prefix="/billing", tags=["billing"])


@router.post("/checkout-session", response_model=CheckoutSessionResponse)
async def create_checkout_session(
    user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
    adapter: BillingAdapter = Depends(get_billing_adapter),
) -> CheckoutSessionResponse:
    customer_email = ""
    if user.id is not None:
        result = await db.execute(select(User).where(User.id == user.id))
        db_user = result.scalar_one_or_none()
        if db_user is not None:
            customer_email = db_user.email

    url = await billing_service.create_checkout_session(tenant, customer_email, adapter)
    return CheckoutSessionResponse(checkout_url=url)


@router.post("/cancel-subscription", response_model=CancelSubscriptionResponse)
async def cancel_subscription(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
    adapter: BillingAdapter = Depends(get_billing_adapter),
) -> CancelSubscriptionResponse:
    await billing_service.cancel_subscription(tenant, db, adapter)
    return CancelSubscriptionResponse(status="cancellation_requested")


@router.get("/subscription", response_model=SubscriptionRead)
async def get_subscription(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> SubscriptionRead:
    subscription = await billing_service.get_subscription(tenant, db)
    if subscription is None:
        return SubscriptionRead(
            plan=TenantPlan(tenant.plan),
            status=None,
            current_period_end=None,
            razorpay_customer_id=None,
        )
    return SubscriptionRead(
        plan=TenantPlan(subscription.plan),
        status=SubscriptionStatus(subscription.status),
        current_period_end=subscription.current_period_end,
        razorpay_customer_id=subscription.razorpay_customer_id,
    )


@router.post("/webhook", status_code=200)
async def razorpay_webhook(
    request: Request,
    db: AsyncSession = Depends(get_unscoped_db),
    adapter: BillingAdapter = Depends(get_billing_adapter),
) -> Response:
    payload = await request.body()
    sig_header = request.headers.get("x-razorpay-signature", "")
    event = adapter.verify_and_parse_webhook(payload, sig_header)
    await billing_service.handle_webhook_event(event, db)
    return Response(status_code=200)
