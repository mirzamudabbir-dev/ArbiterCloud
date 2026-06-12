from datetime import datetime

from pydantic import BaseModel

from app.core.enums import SubscriptionStatus, TenantPlan


class CheckoutSessionResponse(BaseModel):
    checkout_url: str


class CancelSubscriptionResponse(BaseModel):
    status: str


class SubscriptionRead(BaseModel):
    plan: TenantPlan
    status: SubscriptionStatus | None
    current_period_end: datetime | None
    razorpay_customer_id: str | None
