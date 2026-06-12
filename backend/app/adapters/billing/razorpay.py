"""Razorpay billing adapter — Subscriptions, cancellation, webhooks (§IND-9, step 21).

Calls Razorpay's REST API directly via `httpx.AsyncClient` rather than an SDK,
mirroring the circuit-breaker / timeout / injectable-client conventions of
`app/adapters/compute_accounts/runpod.py`. Webhook signature verification
follows Razorpay's documented HMAC-SHA256-over-raw-body scheme using the
stdlib `hmac`/`hashlib` — no SDK dependency needed for that either.
"""
import hashlib
import hmac
import json
import time
from datetime import UTC, datetime

import httpx
import structlog

from app.adapters.billing.base import BillingAdapter, BillingWebhookEvent
from app.config import Settings
from app.core.exceptions import BillingWebhookError

log = structlog.get_logger()

_API_BASE = "https://api.razorpay.com/v1"
_TIMEOUT_SECONDS = 5.0
_CIRCUIT_FAILURE_THRESHOLD = 3
_CIRCUIT_RESET_SECONDS = 60.0

# Razorpay subscriptions require a finite total_count of billing cycles.
# 120 monthly cycles (10 years) approximates an indefinite subscription;
# renewing beyond that requires creating a new subscription — left as a
# follow-up, same as step 18's egress-matrix simplification.
_TOTAL_COUNT = 120


class _CircuitBreaker:
    """Opens after consecutive failures; stays open for a cooldown window."""

    def __init__(self, failure_threshold: int, reset_seconds: float) -> None:
        self._failure_threshold = failure_threshold
        self._reset_seconds = reset_seconds
        self._consecutive_failures = 0
        self._opened_at: float | None = None

    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        if time.monotonic() - self._opened_at >= self._reset_seconds:
            return False
        return True

    def record_success(self) -> None:
        self._consecutive_failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._consecutive_failures += 1
        if self._consecutive_failures >= self._failure_threshold:
            self._opened_at = time.monotonic()


class RazorpayBillingAdapter(BillingAdapter):
    provider = "razorpay"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client or httpx.AsyncClient(timeout=_TIMEOUT_SECONDS)
        self._circuit = _CircuitBreaker(_CIRCUIT_FAILURE_THRESHOLD, _CIRCUIT_RESET_SECONDS)

    async def _post(self, path: str, json_body: dict[str, object]) -> dict[str, object]:
        if self._circuit.is_open():
            log.warning("razorpay_adapter_circuit_open", path=path)
            raise BillingWebhookError("Razorpay API circuit is open")

        try:
            response = await self._client.post(
                f"{_API_BASE}/{path}",
                json=json_body,
                auth=(self._settings.razorpay_key_id, self._settings.razorpay_key_secret),
                timeout=_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            result = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            self._circuit.record_failure()
            log.error("razorpay_adapter_request_failed", path=path, error=str(exc))
            raise BillingWebhookError(f"Razorpay API request to {path} failed") from exc

        self._circuit.record_success()
        return result if isinstance(result, dict) else {}

    async def create_checkout_session(self, tenant_id: str, customer_email: str) -> str:
        body: dict[str, object] = {
            "plan_id": self._settings.razorpay_plan_id_pro,
            "total_count": _TOTAL_COUNT,
            "customer_notify": 1,
            "notes": {"tenant_id": tenant_id},
        }
        if customer_email:
            body["notify_info"] = {"notify_email": customer_email}
        data = await self._post("subscriptions", body)
        return str(data["short_url"])

    async def cancel_subscription(self, subscription_id: str) -> None:
        await self._post(f"subscriptions/{subscription_id}/cancel", {})

    def verify_and_parse_webhook(self, payload: bytes, sig_header: str) -> BillingWebhookEvent:
        expected = hmac.new(
            self._settings.razorpay_webhook_secret.encode(),
            payload,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, sig_header):
            raise BillingWebhookError("Webhook signature verification failed")

        try:
            event = json.loads(payload)
        except ValueError as exc:
            raise BillingWebhookError("Webhook payload is not valid JSON") from exc

        return self._to_billing_event(event)

    @staticmethod
    def _to_billing_event(event: dict[str, object]) -> BillingWebhookEvent:
        event_type = str(event.get("event", ""))
        payload = event.get("payload")
        subscription = (
            payload.get("subscription") if isinstance(payload, dict) else None
        )
        entity = subscription.get("entity") if isinstance(subscription, dict) else None
        entity = entity if isinstance(entity, dict) else {}

        current_end_raw = entity.get("current_end")
        current_period_end = (
            datetime.fromtimestamp(float(current_end_raw), tz=UTC)
            if current_end_raw is not None
            else None
        )

        notes = entity.get("notes")
        tenant_id = notes.get("tenant_id") if isinstance(notes, dict) else None

        subscription_id = entity.get("id")
        customer_id = entity.get("customer_id")

        return BillingWebhookEvent(
            type=event_type,
            customer_id=str(customer_id) if customer_id else None,
            subscription_id=str(subscription_id) if subscription_id else None,
            status=str(entity["status"]) if entity.get("status") else None,
            current_period_end=current_period_end,
            client_reference_id=str(tenant_id) if tenant_id else None,
        )
