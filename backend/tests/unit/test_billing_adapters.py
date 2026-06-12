"""Unit tests for the Razorpay billing adapter (§IND-9, step 21)."""
import asyncio
import hashlib
import hmac
import json

import httpx
import pytest

from app.adapters.billing.razorpay import _CIRCUIT_FAILURE_THRESHOLD, RazorpayBillingAdapter
from app.config import Settings
from app.core.exceptions import BillingWebhookError


def _settings(**overrides: str) -> Settings:
    return Settings(
        razorpay_key_id="rzp_test_123",
        razorpay_key_secret="test_secret",
        razorpay_webhook_secret="whsec_test",
        razorpay_plan_id_pro="plan_pro_123",
        **overrides,
    )


def _mock_transport(response_json: object, status_code: int = 200) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=response_json)

    return httpx.MockTransport(handler)


def _sign(payload: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


# ---------------------------------------------------------------------------
# create_checkout_session
# ---------------------------------------------------------------------------


def test_create_checkout_session_returns_url() -> None:
    client = httpx.AsyncClient(
        transport=_mock_transport({"id": "sub_abc", "short_url": "https://rzp.io/i/abc"})
    )
    adapter = RazorpayBillingAdapter(_settings(), client=client)

    url = asyncio.run(
        adapter.create_checkout_session(tenant_id="tenant-1", customer_email="user@example.com")
    )

    assert url == "https://rzp.io/i/abc"


def test_create_checkout_session_sends_expected_fields() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"id": "sub_abc", "short_url": "https://rzp.io/i/abc"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = RazorpayBillingAdapter(_settings(), client=client)

    asyncio.run(
        adapter.create_checkout_session(tenant_id="tenant-1", customer_email="user@example.com")
    )

    assert captured["plan_id"] == "plan_pro_123"
    assert captured["customer_notify"] == 1
    assert captured["notes"] == {"tenant_id": "tenant-1"}
    assert captured["notify_info"] == {"notify_email": "user@example.com"}


def test_create_checkout_session_omits_notify_info_without_email() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"id": "sub_abc", "short_url": "https://rzp.io/i/abc"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = RazorpayBillingAdapter(_settings(), client=client)

    asyncio.run(adapter.create_checkout_session(tenant_id="tenant-1", customer_email=""))

    assert "notify_info" not in captured


def test_create_checkout_session_raises_on_http_error() -> None:
    client = httpx.AsyncClient(transport=_mock_transport({"error": "boom"}, status_code=400))
    adapter = RazorpayBillingAdapter(_settings(), client=client)

    with pytest.raises(BillingWebhookError):
        asyncio.run(
            adapter.create_checkout_session(tenant_id="tenant-1", customer_email="user@example.com")
        )


def test_create_checkout_session_circuit_opens_after_repeated_failures() -> None:
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(500, json={"error": "boom"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = RazorpayBillingAdapter(_settings(), client=client)

    for _ in range(_CIRCUIT_FAILURE_THRESHOLD):
        with pytest.raises(BillingWebhookError):
            asyncio.run(
                adapter.create_checkout_session(
                    tenant_id="tenant-1", customer_email="user@example.com"
                )
            )

    assert call_count == _CIRCUIT_FAILURE_THRESHOLD

    # Circuit is now open — further calls short-circuit without hitting the transport.
    with pytest.raises(BillingWebhookError):
        asyncio.run(
            adapter.create_checkout_session(
                tenant_id="tenant-1", customer_email="user@example.com"
            )
        )
    assert call_count == _CIRCUIT_FAILURE_THRESHOLD


# ---------------------------------------------------------------------------
# cancel_subscription
# ---------------------------------------------------------------------------


def test_cancel_subscription_calls_cancel_endpoint() -> None:
    captured_path: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_path.append(request.url.path)
        return httpx.Response(200, json={"id": "sub_abc", "status": "cancelled"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = RazorpayBillingAdapter(_settings(), client=client)

    asyncio.run(adapter.cancel_subscription("sub_abc"))

    assert captured_path == ["/v1/subscriptions/sub_abc/cancel"]


# ---------------------------------------------------------------------------
# verify_and_parse_webhook
# ---------------------------------------------------------------------------


def test_verify_and_parse_webhook_subscription_activated() -> None:
    settings = _settings()
    body = json.dumps(
        {
            "entity": "event",
            "event": "subscription.activated",
            "payload": {
                "subscription": {
                    "entity": {
                        "id": "sub_123",
                        "customer_id": "cust_123",
                        "status": "active",
                        "current_end": 1700000000,
                        "notes": {"tenant_id": "tenant-1"},
                    }
                }
            },
        }
    ).encode()
    sig_header = _sign(body, settings.razorpay_webhook_secret)

    adapter = RazorpayBillingAdapter(settings, client=httpx.AsyncClient())
    event = adapter.verify_and_parse_webhook(body, sig_header)

    assert event.type == "subscription.activated"
    assert event.subscription_id == "sub_123"
    assert event.customer_id == "cust_123"
    assert event.status == "active"
    assert event.client_reference_id == "tenant-1"
    assert event.current_period_end is not None


def test_verify_and_parse_webhook_subscription_cancelled() -> None:
    settings = _settings()
    body = json.dumps(
        {
            "entity": "event",
            "event": "subscription.cancelled",
            "payload": {
                "subscription": {
                    "entity": {
                        "id": "sub_123",
                        "customer_id": "cust_123",
                        "status": "cancelled",
                    }
                }
            },
        }
    ).encode()
    sig_header = _sign(body, settings.razorpay_webhook_secret)

    adapter = RazorpayBillingAdapter(settings, client=httpx.AsyncClient())
    event = adapter.verify_and_parse_webhook(body, sig_header)

    assert event.type == "subscription.cancelled"
    assert event.subscription_id == "sub_123"
    assert event.status == "cancelled"
    assert event.client_reference_id is None


def test_verify_and_parse_webhook_rejects_bad_signature() -> None:
    settings = _settings()
    body = json.dumps(
        {
            "entity": "event",
            "event": "subscription.cancelled",
            "payload": {"subscription": {"entity": {"id": "sub_123"}}},
        }
    ).encode()
    sig_header = _sign(body, "wrong-secret")

    adapter = RazorpayBillingAdapter(settings, client=httpx.AsyncClient())
    with pytest.raises(BillingWebhookError):
        adapter.verify_and_parse_webhook(body, sig_header)


def test_verify_and_parse_webhook_rejects_tampered_payload() -> None:
    settings = _settings()
    body = json.dumps(
        {
            "entity": "event",
            "event": "subscription.cancelled",
            "payload": {"subscription": {"entity": {"id": "sub_123"}}},
        }
    ).encode()
    sig_header = _sign(body, settings.razorpay_webhook_secret)

    tampered = json.dumps(
        {
            "entity": "event",
            "event": "subscription.cancelled",
            "payload": {"subscription": {"entity": {"id": "sub_999"}}},
        }
    ).encode()

    adapter = RazorpayBillingAdapter(settings, client=httpx.AsyncClient())
    with pytest.raises(BillingWebhookError):
        adapter.verify_and_parse_webhook(tampered, sig_header)
