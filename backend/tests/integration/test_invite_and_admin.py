"""Integration tests for the invite system and admin endpoints.

Redis and DB must both be reachable for these tests to pass.
"""
import uuid

import httpx
import pytest

import app.api.v1.auth as auth_module

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def unique_email() -> str:
    return f"test-{uuid.uuid4().hex[:8]}@example.com"


async def _register(client: httpx.AsyncClient, email: str, **extra: object) -> dict:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"tenant_name": "test-org", "email": email, "password": "pass1234", **extra},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()  # type: ignore[no-any-return]


async def _admin_token(client: httpx.AsyncClient, email: str) -> str:
    data = await _register(client, email)
    return str(data["access_token"])


# ---------------------------------------------------------------------------
# Invite service — create / validate / consume / revoke
# ---------------------------------------------------------------------------


async def test_create_invite_returns_pending(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    token = await _admin_token(client, unique_email)
    resp = await client.post(
        "/api/v1/admin/invites",
        json={},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["status"] == "pending"
    assert "invite_url" in data
    assert data["token"] in data["invite_url"]


async def test_invite_url_contains_register_path(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    token = await _admin_token(client, unique_email)
    resp = await client.post(
        "/api/v1/admin/invites",
        json={"email": "specific@example.com"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert "/register?invite=" in data["invite_url"]
    assert data["email"] == "specific@example.com"


async def test_invite_appears_in_list(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    token = await _admin_token(client, unique_email)
    create_resp = await client.post(
        "/api/v1/admin/invites",
        json={},
        headers={"Authorization": f"Bearer {token}"},
    )
    invite_token_val = create_resp.json()["token"]

    list_resp = await client.get(
        "/api/v1/admin/invites",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert list_resp.status_code == 200
    tokens = [i["token"] for i in list_resp.json()["items"]]
    assert invite_token_val in tokens


async def test_invite_consumed_on_registration(
    client: httpx.AsyncClient,
    unique_email: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Invite consumption only happens when invite-only mode is active.
    admin_tok = await _admin_token(client, unique_email)
    create_resp = await client.post(
        "/api/v1/admin/invites",
        json={},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    invite_token_val = create_resp.json()["token"]

    monkeypatch.setattr(auth_module._settings, "arbiter_invite_only", True)
    new_email = f"new-{uuid.uuid4().hex[:8]}@example.com"
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": "consumer-org",
            "email": new_email,
            "password": "pass1234",
            "invite_token": invite_token_val,
        },
    )
    assert reg_resp.status_code == 201, reg_resp.text

    list_resp = await client.get(
        "/api/v1/admin/invites",
        params={"status": "used"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    used_tokens = [i["token"] for i in list_resp.json()["items"]]
    assert invite_token_val in used_tokens


async def test_revoke_invite_shows_revoked_status(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    admin_tok = await _admin_token(client, unique_email)
    create_resp = await client.post(
        "/api/v1/admin/invites",
        json={},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    invite_token_val = create_resp.json()["token"]

    del_resp = await client.delete(
        f"/api/v1/admin/invites/{invite_token_val}",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert del_resp.status_code == 204

    list_resp = await client.get(
        "/api/v1/admin/invites",
        params={"status": "revoked"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    revoked_tokens = [i["token"] for i in list_resp.json()["items"]]
    assert invite_token_val in revoked_tokens


async def test_revoked_invite_cannot_be_used_for_registration(
    client: httpx.AsyncClient, unique_email: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin_tok = await _admin_token(client, unique_email)
    create_resp = await client.post(
        "/api/v1/admin/invites",
        json={},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    invite_token_val = create_resp.json()["token"]

    await client.delete(
        f"/api/v1/admin/invites/{invite_token_val}",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )

    # Enable invite-only gate for this test
    monkeypatch.setattr(auth_module._settings, "arbiter_invite_only", True)
    new_email = f"blocked-{uuid.uuid4().hex[:8]}@example.com"
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": "blocked-org",
            "email": new_email,
            "password": "pass1234",
            "invite_token": invite_token_val,
        },
    )
    assert reg_resp.status_code == 403


# ---------------------------------------------------------------------------
# Invite-only registration guard
# ---------------------------------------------------------------------------


async def test_register_blocked_without_token_when_invite_only(
    client: httpx.AsyncClient,
    unique_email: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(auth_module._settings, "arbiter_invite_only", True)
    resp = await client.post(
        "/api/v1/auth/register",
        json={"tenant_name": "no-token-org", "email": unique_email, "password": "pass1234"},
    )
    assert resp.status_code == 403
    assert "invite" in resp.json()["detail"].lower()


async def test_register_blocked_with_invalid_token(
    client: httpx.AsyncClient,
    unique_email: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(auth_module._settings, "arbiter_invite_only", True)
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": "bad-token-org",
            "email": unique_email,
            "password": "pass1234",
            "invite_token": "deadbeef" * 8,
        },
    )
    assert resp.status_code == 403


async def test_register_succeeds_with_valid_token_when_invite_only(
    client: httpx.AsyncClient,
    unique_email: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin_tok = await _admin_token(client, unique_email)
    create_resp = await client.post(
        "/api/v1/admin/invites",
        json={},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    invite_token_val = create_resp.json()["token"]

    monkeypatch.setattr(auth_module._settings, "arbiter_invite_only", True)
    new_email = f"valid-{uuid.uuid4().hex[:8]}@example.com"
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": "valid-org",
            "email": new_email,
            "password": "pass1234",
            "invite_token": invite_token_val,
        },
    )
    assert reg_resp.status_code == 201, reg_resp.text


# ---------------------------------------------------------------------------
# Admin endpoints — access control
# ---------------------------------------------------------------------------


async def test_admin_invites_requires_auth(client: httpx.AsyncClient) -> None:
    resp = await client.get("/api/v1/admin/invites")
    assert resp.status_code == 401


async def test_admin_invites_requires_admin_role(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    # Register a user — they get admin role by default in the current system.
    # We downgrade them to engineer to test the 403 path.
    admin_tok = await _admin_token(client, unique_email)
    user_id = (await client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": "pass1234"},
    )).json()["user_id"]

    # Downgrade to engineer
    await client.patch(
        f"/api/v1/admin/users/{user_id}",
        json={"role": "engineer"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )

    # Re-login to get fresh token with new role
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": "pass1234"},
    )
    engineer_tok = login_resp.json()["access_token"]

    resp = await client.get(
        "/api/v1/admin/invites",
        headers={"Authorization": f"Bearer {engineer_tok}"},
    )
    assert resp.status_code == 403


async def test_admin_list_users(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    token = await _admin_token(client, unique_email)
    resp = await client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    users = resp.json()
    emails = [u["email"] for u in users]
    assert unique_email in emails


async def test_admin_list_tenants(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    token = await _admin_token(client, unique_email)
    resp = await client.get(
        "/api/v1/admin/tenants",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    tenants = resp.json()
    assert len(tenants) >= 1
    assert all("operational_mode" in t for t in tenants)


async def test_admin_tenant_mode_change_audited(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    token = await _admin_token(client, unique_email)
    tenant_id = (await client.get(
        "/api/v1/admin/tenants",
        headers={"Authorization": f"Bearer {token}"},
    )).json()[0]["id"]

    resp = await client.patch(
        f"/api/v1/admin/tenants/{tenant_id}/mode",
        json={"mode": "advisory", "reason": "passed 30-day shadow review"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["operational_mode"] == "advisory"

    # Audit log should contain the event
    audit_resp = await client.get(
        "/api/v1/admin/audit",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert audit_resp.status_code == 200
    actions = [e["action"] for e in audit_resp.json()["items"]]
    assert "mode.promoted" in actions


async def test_admin_update_user_role(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    token = await _admin_token(client, unique_email)
    users = (await client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {token}"},
    )).json()
    user_id = next(u["id"] for u in users if u["email"] == unique_email)

    resp = await client.patch(
        f"/api/v1/admin/users/{user_id}",
        json={"role": "engineer"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == "engineer"


async def test_admin_update_user_active_status(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    token = await _admin_token(client, unique_email)
    users = (await client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {token}"},
    )).json()
    user_id = next(u["id"] for u in users if u["email"] == unique_email)

    resp = await client.patch(
        f"/api/v1/admin/users/{user_id}",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False


async def test_admin_system_health_returns_four_services(
    client: httpx.AsyncClient, unique_email: str
) -> None:
    token = await _admin_token(client, unique_email)
    resp = await client.get(
        "/api/v1/admin/system",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert len(data["services"]) == 4
    names = {s["name"] for s in data["services"]}
    assert names == {"Database", "Redis", "Carbon Feed", "Queue"}
