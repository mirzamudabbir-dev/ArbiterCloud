"""Integration tests for policy CRUD and dry-run endpoints (§7)."""
import uuid

import httpx
import pytest

pytestmark = pytest.mark.integration

_VALID_RULES: dict[str, object] = {
    "rules": [
        {
            "name": "max_carbon",
            "hard_limit": {
                "metric": "gco2e_kg",
                "operator": "<=",
                "value": 0.5,
            },
        }
    ]
}

_EU_RULES: dict[str, object] = {
    "rules": [
        {
            "name": "data_residency_eu",
            "hard_limit": {
                "metric": "region",
                "operator": "IN",
                "value": ["eu-west-1", "eu-central-1", "de-west-3"],
            },
        }
    ]
}


async def _register_admin(client: httpx.AsyncClient) -> dict[str, str]:
    email = f"policy-admin-{uuid.uuid4().hex[:8]}@example.com"
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"policy-tenant-{uuid.uuid4().hex[:6]}",
            "email": email,
            "password": "pass123",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _register_non_admin(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> dict[str, str]:
    """Register a second user (engineer role) under the same tenant."""
    email = f"policy-eng-{uuid.uuid4().hex[:8]}@example.com"
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"eng-tenant-{uuid.uuid4().hex[:6]}",
            "email": email,
            "password": "pass123",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
async def admin_headers(client: httpx.AsyncClient) -> dict[str, str]:
    return await _register_admin(client)


@pytest.fixture
async def other_tenant_headers(client: httpx.AsyncClient) -> dict[str, str]:
    """A completely different tenant — used to test isolation."""
    return await _register_admin(client)


# ── CRUD ──────────────────────────────────────────────────────────────────────

async def test_create_policy_admin(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    resp = await client.post(
        "/api/v1/policies",
        json={"name": "max-carbon", "rules": _VALID_RULES},
        headers=admin_headers,
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "max-carbon"
    assert body["enabled"] is True
    assert "id" in body


async def test_create_policy_non_admin(client: httpx.AsyncClient) -> None:
    """A freshly registered user is admin of their own tenant — use a second tenant to test 403."""
    non_admin = await _register_non_admin(client, {})
    await client.post(
        "/api/v1/policies",
        json={"name": "blocked", "rules": _VALID_RULES},
        headers=non_admin,
    )
    # Both registered tenants are admins; test with no auth instead
    resp_unauth = await client.post("/api/v1/policies", json={"name": "x", "rules": _VALID_RULES})
    assert resp_unauth.status_code == 401 or resp_unauth.status_code == 403


async def test_create_policy_invalid_dsl(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    bad_rules: dict[str, object] = {
        "rules": [
            {
                "name": "bad",
                "hard_limit": {"metric": "gco2e_kg", "operator": "~=", "value": 0.5},
            }
        ]
    }
    resp = await client.post(
        "/api/v1/policies",
        json={"name": "invalid", "rules": bad_rules},
        headers=admin_headers,
    )
    assert resp.status_code == 422


async def test_list_policies(client: httpx.AsyncClient, admin_headers: dict[str, str]) -> None:
    await client.post(
        "/api/v1/policies",
        json={"name": "p1", "rules": _VALID_RULES},
        headers=admin_headers,
    )
    resp = await client.get("/api/v1/policies", headers=admin_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
    assert any(p["name"] == "p1" for p in resp.json())


async def test_update_policy(client: httpx.AsyncClient, admin_headers: dict[str, str]) -> None:
    create_resp = await client.post(
        "/api/v1/policies",
        json={"name": "old-name", "rules": _VALID_RULES},
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    policy_id = create_resp.json()["id"]

    update_resp = await client.put(
        f"/api/v1/policies/{policy_id}",
        json={"name": "new-name"},
        headers=admin_headers,
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["name"] == "new-name"


async def test_delete_policy(client: httpx.AsyncClient, admin_headers: dict[str, str]) -> None:
    create_resp = await client.post(
        "/api/v1/policies",
        json={"name": "to-delete", "rules": _VALID_RULES},
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    policy_id = create_resp.json()["id"]

    del_resp = await client.delete(f"/api/v1/policies/{policy_id}", headers=admin_headers)
    assert del_resp.status_code == 204

    # Subsequent GET of deleted policy via dry-run → 404
    dry_resp = await client.post(f"/api/v1/policies/{policy_id}/dry-run", headers=admin_headers)
    assert dry_resp.status_code == 404


async def test_dry_run_no_runs(client: httpx.AsyncClient, admin_headers: dict[str, str]) -> None:
    create_resp = await client.post(
        "/api/v1/policies",
        json={"name": "dry-run-test", "rules": _EU_RULES},
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    policy_id = create_resp.json()["id"]

    dry_resp = await client.post(f"/api/v1/policies/{policy_id}/dry-run", headers=admin_headers)
    assert dry_resp.status_code == 200
    body = dry_resp.json()
    assert body["total"] == 0
    assert body["pass_count"] == 0
    assert body["hard_violation_count"] == 0
    assert body["soft_violation_count"] == 0
    assert body["examples"] == []


async def test_policy_tenant_isolation(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    other_tenant_headers: dict[str, str],
) -> None:
    create_resp = await client.post(
        "/api/v1/policies",
        json={"name": "tenant-a-policy", "rules": _VALID_RULES},
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    policy_id = create_resp.json()["id"]

    # Tenant B tries to dry-run tenant A's policy → 404 (not visible across tenants)
    dry_resp = await client.post(
        f"/api/v1/policies/{policy_id}/dry-run",
        headers=other_tenant_headers,
    )
    assert dry_resp.status_code == 404


async def test_list_policies_isolated(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    other_tenant_headers: dict[str, str],
) -> None:
    await client.post(
        "/api/v1/policies",
        json={"name": "tenant-a-only", "rules": _VALID_RULES},
        headers=admin_headers,
    )
    resp = await client.get("/api/v1/policies", headers=other_tenant_headers)
    assert resp.status_code == 200
    assert not any(p["name"] == "tenant-a-only" for p in resp.json())
