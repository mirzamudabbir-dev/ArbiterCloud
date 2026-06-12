"""Abstract base for billing adapters — Razorpay subscriptions/webhooks (§IND-9).

Provider-agnostic shape mirrors `app/adapters/compute_accounts/base.py`:
the platform talks to this interface, never directly to a payment provider's
SDK or REST API.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class BillingWebhookEvent:
    """Normalized fields extracted from a verified provider webhook payload."""

    type: str
    customer_id: str | None
    subscription_id: str | None
    status: str | None
    current_period_end: datetime | None
    client_reference_id: str | None


class BillingAdapter(ABC):
    """Abstract base all billing-provider adapters must implement."""

    provider: str

    @abstractmethod
    async def create_checkout_session(self, tenant_id: str, customer_email: str) -> str:
        """Return a hosted subscription URL for upgrading to the `pro` plan."""
        ...

    @abstractmethod
    async def cancel_subscription(self, subscription_id: str) -> None:
        """Cancel an active subscription with the provider."""
        ...

    @abstractmethod
    def verify_and_parse_webhook(self, payload: bytes, sig_header: str) -> BillingWebhookEvent:
        """Verify the webhook signature and return normalized event fields.

        Raises `BillingWebhookError` on signature mismatch or unparseable payload.
        """
        ...
