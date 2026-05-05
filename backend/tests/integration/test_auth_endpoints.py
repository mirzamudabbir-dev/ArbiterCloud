"""Integration tests for auth endpoints — requires running DB."""
import uuid

import httpx
import pytest

pytestmark = pytest.mark.integration


@pytest.fixture
def unique_email() -> str:
    return f"test-{uuid.uuid4().hex[:8]}@example.com"


async def test_register_creates_tenant_in_shadow_mode(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"tenant_name": "acme-corp", "email": unique_email, "password": "s3cr3tpass"},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert "user_id" in data
    assert "tenant_id" in data
    assert data["role"] == "admin"


async def test_register_then_get_mode_returns_shadow(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"tenant_name": "shadow-test", "email": unique_email, "password": "pass123"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    resp = await client.get(
        "/api/v1/tenants/me/mode",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["operational_mode"] == "shadow"


async def test_login_with_correct_credentials(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"tenant_name": "login-test", "email": unique_email, "password": "mypassword"},
    )
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": "mypassword"},
    )
    assert resp.status_code == 200, resp.text
    assert "access_token" in resp.json()
    assert "refresh_token" in resp.json()


async def test_login_wrong_password_returns_401(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"tenant_name": "bad-pass", "email": unique_email, "password": "correct"},
    )
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": "wrong"},
    )
    assert resp.status_code == 401


async def test_login_unknown_email_returns_401(client: httpx.AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@nowhere.com", "password": "irrelevant"},
    )
    assert resp.status_code == 401


async def test_refresh_returns_new_access_token(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"tenant_name": "refresh-test", "email": unique_email, "password": "pass"},
    )
    refresh_token = reg.json()["refresh_token"]

    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


async def test_protected_route_without_auth_returns_401(client: httpx.AsyncClient) -> None:
    resp = await client.get("/api/v1/tenants/me/mode")
    assert resp.status_code == 401


async def test_create_and_list_api_key(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"tenant_name": "apikey-test", "email": unique_email, "password": "pass"},
    )
    token = reg.json()["access_token"]

    create_resp = await client.post(
        "/api/v1/auth/api-keys",
        json={"name": "ci-key"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert create_resp.status_code == 201, create_resp.text
    key_data = create_resp.json()
    assert key_data["key"].startswith("cpk_")
    assert key_data["name"] == "ci-key"

    list_resp = await client.get(
        "/api/v1/auth/api-keys",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert list_resp.status_code == 200
    names = [k["name"] for k in list_resp.json()]
    assert "ci-key" in names


async def test_api_key_auth_reaches_protected_route(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"tenant_name": "ak-auth-test", "email": unique_email, "password": "pass"},
    )
    token = reg.json()["access_token"]
    create_resp = await client.post(
        "/api/v1/auth/api-keys",
        json={"name": "test-key"},
        headers={"Authorization": f"Bearer {token}"},
    )
    raw_key = create_resp.json()["key"]

    resp = await client.get(
        "/api/v1/tenants/me/mode",
        headers={"X-API-Key": raw_key},
    )
    assert resp.status_code == 200
    assert resp.json()["operational_mode"] == "shadow"


async def test_delete_api_key(client: httpx.AsyncClient, unique_email: str) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"tenant_name": "delete-key", "email": unique_email, "password": "pass"},
    )
    token = reg.json()["access_token"]
    create_resp = await client.post(
        "/api/v1/auth/api-keys",
        json={"name": "to-delete"},
        headers={"Authorization": f"Bearer {token}"},
    )
    key_id = create_resp.json()["id"]

    del_resp = await client.delete(
        f"/api/v1/auth/api-keys/{key_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert del_resp.status_code == 204

    # Key no longer works
    raw_key = create_resp.json()["key"]
    resp = await client.get("/api/v1/tenants/me/mode", headers={"X-API-Key": raw_key})
    assert resp.status_code == 401
