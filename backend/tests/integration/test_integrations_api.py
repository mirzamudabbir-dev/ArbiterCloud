"""Integration tests for /integrations/runpod endpoints — requires running DB (§IND-9)."""
import uuid

import httpx
import pytest

from app.adapters.compute_accounts.base import ComputeAccountAdapter, ExternalPod

pytestmark = pytest.mark.integration

_GOOD_ACCOUNT_ID = "runpod-account-xyz"


class _FakeComputeAccountAdapter(ComputeAccountAdapter):
    provider = "runpod"

    async def list_pods(self, credential: str) -> list[ExternalPod]:
        return []

    async def validate_credential(self, credential: str) -> str | None:
        if credential == "good-key":
            return _GOOD_ACCOUNT_ID
        return None


async def _register_tenant(client: httpx.AsyncClient) -> str:
    suffix = uuid.uuid4().hex[:6]
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"integrations-test-{suffix}",
            "email": f"integrations-{suffix}@example.com",
            "password": "s3cr3tpass",
        },
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["access_token"])


@pytest.fixture(autouse=True)
def _override_compute_adapter():  # type: ignore[no-untyped-def]
    from app.deps import get_compute_account_adapter
    from app.main import app

    app.dependency_overrides[get_compute_account_adapter] = lambda: _FakeComputeAccountAdapter()
    try:
        yield
    finally:
        app.dependency_overrides.pop(get_compute_account_adapter, None)


async def test_connect_with_invalid_credential_returns_400(client: httpx.AsyncClient) -> None:
    token = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.post(
        "/api/v1/integrations/runpod/connect",
        headers=headers,
        json={"api_key": "bad-key"},
    )
    assert resp.status_code == 400, resp.text


async def test_connect_get_sync_delete_flow(client: httpx.AsyncClient) -> None:
    token = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    connect_resp = await client.post(
        "/api/v1/integrations/runpod/connect",
        headers=headers,
        json={"api_key": "good-key"},
    )
    assert connect_resp.status_code == 201, connect_resp.text
    data = connect_resp.json()
    assert data["provider"] == "runpod"
    assert data["external_account_id"] == _GOOD_ACCOUNT_ID
    assert data["status"] == "connected"
    assert data["pod_count"] == 0

    get_resp = await client.get("/api/v1/integrations/runpod", headers=headers)
    assert get_resp.status_code == 200, get_resp.text
    assert get_resp.json()["external_account_id"] == _GOOD_ACCOUNT_ID

    sync_resp = await client.post("/api/v1/integrations/runpod/sync", headers=headers)
    assert sync_resp.status_code == 202, sync_resp.text

    delete_resp = await client.delete("/api/v1/integrations/runpod", headers=headers)
    assert delete_resp.status_code == 204, delete_resp.text

    # Row is kept for audit history (§IND-9) — status flips to revoked, credential cleared.
    get_after_delete_resp = await client.get("/api/v1/integrations/runpod", headers=headers)
    assert get_after_delete_resp.status_code == 200, get_after_delete_resp.text
    assert get_after_delete_resp.json()["status"] == "revoked"


async def test_get_runpod_link_returns_404_when_not_connected(client: httpx.AsyncClient) -> None:
    token = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.get("/api/v1/integrations/runpod", headers=headers)
    assert resp.status_code == 404


async def test_sync_returns_404_when_not_connected(client: httpx.AsyncClient) -> None:
    token = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.post("/api/v1/integrations/runpod/sync", headers=headers)
    assert resp.status_code == 404


async def test_cross_tenant_cannot_access_other_tenants_link(client: httpx.AsyncClient) -> None:
    token_a = await _register_tenant(client)
    token_b = await _register_tenant(client)
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    connect_resp = await client.post(
        "/api/v1/integrations/runpod/connect",
        headers=headers_a,
        json={"api_key": "good-key"},
    )
    assert connect_resp.status_code == 201, connect_resp.text

    # Tenant B has no link of its own — must not see tenant A's link.
    assert (await client.get("/api/v1/integrations/runpod", headers=headers_b)).status_code == 404
    assert (
        await client.delete("/api/v1/integrations/runpod", headers=headers_b)
    ).status_code == 404
