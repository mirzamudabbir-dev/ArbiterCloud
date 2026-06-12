"""Unit tests for connect/billing models and client methods (step 22-B).

Uses pytest-httpx to mock the backend — no live server required.
"""
from __future__ import annotations

import uuid

import pytest
from pytest_httpx import HTTPXMock

from carbon_sdk import (
    CancelSubscriptionResponse,
    CarbonClient,
    CarbonSDKError,
    CheckoutSessionResponse,
    ExternalAccountLinkRead,
    SubscriptionRead,
)


@pytest.fixture()
def client() -> CarbonClient:
    return CarbonClient(api_key="test-key", base_url="http://testserver")


def test_external_account_link_read_round_trip() -> None:
    link_id = uuid.uuid4()
    data = {
        "id": str(link_id),
        "provider": "runpod",
        "external_account_id": "runpod-acct-1",
        "status": "connected",
        "last_synced_at": "2026-06-01T00:00:00Z",
        "last_sync_error": None,
        "pod_count": 3,
    }
    link = ExternalAccountLinkRead.model_validate(data)
    assert link.id == link_id
    assert link.provider == "runpod"
    assert link.status == "connected"
    assert link.pod_count == 3


def test_subscription_read_round_trip() -> None:
    data = {
        "plan": "pro",
        "status": "active",
        "current_period_end": "2026-07-01T00:00:00Z",
        "razorpay_customer_id": "cus_123",
    }
    sub = SubscriptionRead.model_validate(data)
    assert sub.plan == "pro"
    assert sub.status == "active"
    assert sub.razorpay_customer_id == "cus_123"


def test_connect_runpod(client: CarbonClient, httpx_mock: HTTPXMock) -> None:
    link_id = uuid.uuid4()
    httpx_mock.add_response(
        method="POST",
        url="http://testserver/api/v1/integrations/runpod/connect",
        json={
            "id": str(link_id),
            "provider": "runpod",
            "external_account_id": "runpod-acct-1",
            "status": "connected",
            "last_synced_at": None,
            "last_sync_error": None,
            "pod_count": 0,
        },
        status_code=201,
    )

    link = client.connect_runpod("rp-api-key")

    assert link.id == link_id
    assert link.status == "connected"


def test_get_runpod_link(client: CarbonClient, httpx_mock: HTTPXMock) -> None:
    link_id = uuid.uuid4()
    httpx_mock.add_response(
        method="GET",
        url="http://testserver/api/v1/integrations/runpod",
        json={
            "id": str(link_id),
            "provider": "runpod",
            "external_account_id": "runpod-acct-1",
            "status": "connected",
            "last_synced_at": "2026-06-01T00:00:00Z",
            "last_sync_error": None,
            "pod_count": 5,
        },
    )

    link = client.get_runpod_link()

    assert link.pod_count == 5


def test_get_runpod_link_not_found(client: CarbonClient, httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(
        method="GET",
        url="http://testserver/api/v1/integrations/runpod",
        json={
            "type": "not_found",
            "title": "Not Found",
            "status": 404,
            "detail": "No RunPod account link found",
            "code": "not_found",
        },
        status_code=404,
    )

    with pytest.raises(CarbonSDKError) as exc_info:
        client.get_runpod_link()

    assert exc_info.value.status == 404


def test_sync_runpod(client: CarbonClient, httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(
        method="POST",
        url="http://testserver/api/v1/integrations/runpod/sync",
        status_code=202,
    )

    client.sync_runpod()


def test_revoke_runpod(client: CarbonClient, httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(
        method="DELETE",
        url="http://testserver/api/v1/integrations/runpod",
        status_code=204,
    )

    client.revoke_runpod()


def test_get_subscription(client: CarbonClient, httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(
        method="GET",
        url="http://testserver/api/v1/billing/subscription",
        json={
            "plan": "free",
            "status": None,
            "current_period_end": None,
            "razorpay_customer_id": None,
        },
    )

    sub = client.get_subscription()

    assert sub.plan == "free"
    assert sub.status is None


def test_create_checkout_session(client: CarbonClient, httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(
        method="POST",
        url="http://testserver/api/v1/billing/checkout-session",
        json={"checkout_url": "https://checkout.razorpay.com/abc123"},
    )

    resp = client.create_checkout_session()

    assert isinstance(resp, CheckoutSessionResponse)
    assert resp.checkout_url.startswith("https://")


def test_cancel_subscription(client: CarbonClient, httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(
        method="POST",
        url="http://testserver/api/v1/billing/cancel-subscription",
        json={"status": "cancelled"},
    )

    resp = client.cancel_subscription()

    assert isinstance(resp, CancelSubscriptionResponse)
    assert resp.status == "cancelled"
