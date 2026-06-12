"""Integration tests for /billing endpoints (§IND-9, step 21)."""
import json
import uuid

import httpx
import pytest

from app.adapters.billing.base import BillingAdapter, BillingWebhookEvent
from app.core.exceptions import BillingWebhookError

pytestmark = pytest.mark.integration


class _FakeBillingAdapter(BillingAdapter):
    provider = "razorpay"

    async def create_checkout_session(self, tenant_id: str, customer_email: str) -> str:
        return f"https://rzp.io/i/{tenant_id}"

    async def cancel_subscription(self, subscription_id: str) -> None:
        return None

    def verify_and_parse_webhook(self, payload: bytes, sig_header: str) -> BillingWebhookEvent:
        if sig_header != "valid-signature":
            raise BillingWebhookError("invalid signature")
        event = json.loads(payload)
        entity = event["payload"]["subscription"]["entity"]
        notes = entity.get("notes", {})
        return BillingWebhookEvent(
            type=event["event"],
            customer_id=entity.get("customer_id"),
            subscription_id=entity.get("id"),
            status=entity.get("status"),
            current_period_end=None,
            client_reference_id=notes.get("tenant_id"),
        )


async def _register_tenant(client: httpx.AsyncClient) -> tuple[str, str]:
    suffix = uuid.uuid4().hex[:6]
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"billing-test-{suffix}",
            "email": f"billing-{suffix}@example.com",
            "password": "s3cr3tpass",
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    return str(body["access_token"]), str(body["tenant_id"])


@pytest.fixture(autouse=True)
def _override_billing_adapter():  # type: ignore[no-untyped-def]
    from app.deps import get_billing_adapter
    from app.main import app

    app.dependency_overrides[get_billing_adapter] = lambda: _FakeBillingAdapter()
    try:
        yield
    finally:
        app.dependency_overrides.pop(get_billing_adapter, None)


def _subscription_event(
    event_type: str,
    subscription_id: str,
    customer_id: str,
    status: str,
    tenant_id: str | None = None,
) -> bytes:
    entity: dict[str, object] = {
        "id": subscription_id,
        "customer_id": customer_id,
        "status": status,
    }
    if tenant_id is not None:
        entity["notes"] = {"tenant_id": tenant_id}
    return json.dumps(
        {
            "entity": "event",
            "event": event_type,
            "payload": {"subscription": {"entity": entity}},
        }
    ).encode()


async def test_checkout_session_returns_url(client: httpx.AsyncClient) -> None:
    token, tenant_id = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.post("/api/v1/billing/checkout-session", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["checkout_url"] == f"https://rzp.io/i/{tenant_id}"


async def test_subscription_defaults_to_free(client: httpx.AsyncClient) -> None:
    token, _ = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.get("/api/v1/billing/subscription", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["plan"] == "free"
    assert body["status"] is None
    assert body["razorpay_customer_id"] is None


async def test_cancel_subscription_returns_404_without_subscription(
    client: httpx.AsyncClient,
) -> None:
    token, _ = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.post("/api/v1/billing/cancel-subscription", headers=headers)
    assert resp.status_code == 404, resp.text


async def test_webhook_rejects_invalid_signature(client: httpx.AsyncClient) -> None:
    _, tenant_id = await _register_tenant(client)
    payload = _subscription_event(
        "subscription.activated", "sub_x", "cust_x", "active", tenant_id
    )

    resp = await client.post(
        "/api/v1/billing/webhook",
        content=payload,
        headers={"X-Razorpay-Signature": "bad-signature", "Content-Type": "application/json"},
    )
    assert resp.status_code == 400, resp.text


async def test_webhook_activates_subscription(client: httpx.AsyncClient) -> None:
    token, tenant_id = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}
    suffix = uuid.uuid4().hex[:8]
    customer_id, subscription_id = f"cust_{suffix}", f"sub_{suffix}"
    payload = _subscription_event(
        "subscription.activated", subscription_id, customer_id, "active", tenant_id
    )

    webhook_resp = await client.post(
        "/api/v1/billing/webhook",
        content=payload,
        headers={"X-Razorpay-Signature": "valid-signature", "Content-Type": "application/json"},
    )
    assert webhook_resp.status_code == 200, webhook_resp.text

    sub_resp = await client.get("/api/v1/billing/subscription", headers=headers)
    assert sub_resp.status_code == 200, sub_resp.text
    body = sub_resp.json()
    assert body["plan"] == "pro"
    assert body["status"] == "active"
    assert body["razorpay_customer_id"] == customer_id

    # Now cancellation should work since a subscription exists.
    cancel_resp = await client.post("/api/v1/billing/cancel-subscription", headers=headers)
    assert cancel_resp.status_code == 200, cancel_resp.text
    assert cancel_resp.json()["status"] == "cancellation_requested"


async def test_webhook_subscription_cancelled_resets_to_free(client: httpx.AsyncClient) -> None:
    token, tenant_id = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}
    suffix = uuid.uuid4().hex[:8]
    customer_id, subscription_id = f"cust_{suffix}", f"sub_{suffix}"

    activate_payload = _subscription_event(
        "subscription.activated", subscription_id, customer_id, "active", tenant_id
    )
    activate_resp = await client.post(
        "/api/v1/billing/webhook",
        content=activate_payload,
        headers={"X-Razorpay-Signature": "valid-signature", "Content-Type": "application/json"},
    )
    assert activate_resp.status_code == 200, activate_resp.text

    cancel_payload = _subscription_event(
        "subscription.cancelled", subscription_id, customer_id, "cancelled"
    )
    cancel_resp = await client.post(
        "/api/v1/billing/webhook",
        content=cancel_payload,
        headers={"X-Razorpay-Signature": "valid-signature", "Content-Type": "application/json"},
    )
    assert cancel_resp.status_code == 200, cancel_resp.text

    sub_resp = await client.get("/api/v1/billing/subscription", headers=headers)
    body = sub_resp.json()
    assert body["plan"] == "free"
    assert body["status"] == "canceled"


async def test_cross_tenant_subscription_isolation(client: httpx.AsyncClient) -> None:
    token_a, tenant_a_id = await _register_tenant(client)
    token_b, _ = await _register_tenant(client)
    headers_b = {"Authorization": f"Bearer {token_b}"}

    suffix = uuid.uuid4().hex[:8]
    payload = _subscription_event(
        "subscription.activated", f"sub_{suffix}", f"cust_{suffix}", "active", tenant_a_id
    )
    webhook_resp = await client.post(
        "/api/v1/billing/webhook",
        content=payload,
        headers={"X-Razorpay-Signature": "valid-signature", "Content-Type": "application/json"},
    )
    assert webhook_resp.status_code == 200, webhook_resp.text

    # Tenant B must still be on the free plan — tenant A's subscription is invisible.
    sub_resp = await client.get("/api/v1/billing/subscription", headers=headers_b)
    body = sub_resp.json()
    assert body["plan"] == "free"
    assert body["status"] is None
