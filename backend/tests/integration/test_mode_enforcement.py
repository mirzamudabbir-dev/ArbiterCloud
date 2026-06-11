"""Integration tests for mode gating — requires running DB."""
import uuid

import httpx
import pytest

from app.config import Settings
from app.core.auth import create_access_token, hash_password
from app.core.enums import OperationalMode, UserRole
from app.db.session import get_session
from app.models.mode_change import ModeChange
from app.models.user import User

pytestmark = pytest.mark.integration

_settings = Settings()


async def _register(client: httpx.AsyncClient, tenant_name: str) -> dict[str, str]:
    email = f"{uuid.uuid4().hex[:8]}@test.com"
    resp = await client.post(
        "/api/v1/auth/register",
        json={"tenant_name": tenant_name, "email": email, "password": "testpass"},
    )
    assert resp.status_code == 201
    return resp.json()  # type: ignore[no-any-return]


async def _insert_engineer(tenant_id: uuid.UUID) -> User:
    """Directly insert an engineer user into the DB for testing non-admin paths."""

    user = User(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        email=f"eng-{uuid.uuid4().hex[:8]}@test.com",
        role=UserRole.ENGINEER,
        password_hash=hash_password("pass"),
    )
    async with get_session(tenant_id=None) as session:
        session.add(user)
    return user


async def test_get_mode_returns_shadow_after_register(client: httpx.AsyncClient) -> None:
    reg = await _register(client, "mode-shadow")
    resp = await client.get(
        "/api/v1/tenants/me/mode",
        headers={"Authorization": f"Bearer {reg['access_token']}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["operational_mode"] == "shadow"
    assert "tenant_id" in data


async def test_non_admin_post_mode_returns_403(client: httpx.AsyncClient) -> None:
    reg = await _register(client, "non-admin-mode")
    tenant_id = uuid.UUID(reg["tenant_id"])

    # Insert an engineer user for this tenant
    eng = await _insert_engineer(tenant_id)

    # Create a valid access token for the engineer
    eng_token = create_access_token(eng.id, tenant_id, UserRole.ENGINEER, _settings)

    resp = await client.post(
        "/api/v1/tenants/me/mode",
        json={"to_mode": "advisory", "reason": "test"},
        headers={"Authorization": f"Bearer {eng_token}"},
    )
    assert resp.status_code == 403
    body = resp.json()
    assert body["code"] == "authorization_error"


async def test_admin_promote_to_advisory_writes_mode_change(
    client: httpx.AsyncClient,
) -> None:
    from sqlalchemy import select

    reg = await _register(client, "promote-test")
    token = reg["access_token"]
    tenant_id = uuid.UUID(reg["tenant_id"])

    resp = await client.post(
        "/api/v1/tenants/me/mode",
        json={"to_mode": "advisory", "reason": "POC complete"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["operational_mode"] == "advisory"

    # Verify the ModeChange audit row exists
    async with get_session(tenant_id=None) as session:
        result = await session.execute(
            select(ModeChange).where(ModeChange.tenant_id == tenant_id)
        )
        rows = result.scalars().all()

    assert len(rows) == 1
    change = rows[0]
    assert change.from_mode == "shadow"
    assert change.to_mode == "advisory"
    assert change.triggered_by == "user_action"
    assert change.reason == "POC complete"


async def test_get_mode_after_promote_returns_advisory(client: httpx.AsyncClient) -> None:
    reg = await _register(client, "mode-read-after-promote")
    token = reg["access_token"]

    await client.post(
        "/api/v1/tenants/me/mode",
        json={"to_mode": "advisory", "reason": "test"},
        headers={"Authorization": f"Bearer {token}"},
    )

    resp = await client.get(
        "/api/v1/tenants/me/mode",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["operational_mode"] == "advisory"


async def test_shadow_mode_blocks_execute_endpoint(client: httpx.AsyncClient) -> None:
    """POST /workloads/{id}/execute must return 403 in shadow mode.

    The workloads router is added in Step 6. This test verifies require_mode
    enforcement via the mode rank logic directly — the HTTP test is completed
    in Step 6's test suite.
    """
    from app.deps import _MODE_RANK

    shadow_rank = _MODE_RANK[OperationalMode.SHADOW]
    advisory_rank = _MODE_RANK[OperationalMode.ADVISORY]
    assert shadow_rank < advisory_rank, (
        "Shadow must be ranked below advisory for execute gate to work"
    )


async def test_mode_changes_empty_for_new_tenant(client: httpx.AsyncClient) -> None:
    reg = await _register(client, "history-empty")
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    resp = await client.get("/api/v1/tenants/me/mode-changes", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == []


async def test_mode_changes_returns_history_after_promote(client: httpx.AsyncClient) -> None:
    reg = await _register(client, "history-after-promote")
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    await client.post(
        "/api/v1/tenants/me/mode",
        json={"to_mode": "advisory", "reason": "POC done"},
        headers=headers,
    )

    resp = await client.get("/api/v1/tenants/me/mode-changes", headers=headers)
    assert resp.status_code == 200
    records = resp.json()
    assert len(records) == 1
    assert records[0]["from_mode"] == "shadow"
    assert records[0]["to_mode"] == "advisory"
    assert records[0]["reason"] == "POC done"


async def test_demotion_succeeds_and_is_audited(client: httpx.AsyncClient) -> None:
    """§7: POST /tenants/me/mode "Promote/demote mode (admin only, audited)"."""
    reg = await _register(client, "demote-test")
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # First promote to advisory
    await client.post(
        "/api/v1/tenants/me/mode",
        json={"to_mode": "advisory", "reason": "promoting"},
        headers=headers,
    )

    # Now demote back to shadow
    resp = await client.post(
        "/api/v1/tenants/me/mode",
        json={"to_mode": "shadow", "reason": "demoting"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["operational_mode"] == "shadow"

    history = await client.get("/api/v1/tenants/me/mode-changes", headers=headers)
    assert history.status_code == 200
    records = history.json()
    assert len(records) == 2
    assert records[0]["from_mode"] == "advisory"
    assert records[0]["to_mode"] == "shadow"
    assert records[0]["reason"] == "demoting"


def _run_workload_payload(model_id: uuid.UUID) -> dict[str, object]:
    import uuid as _uuid
    return {
        "name": f"run-test-{_uuid.uuid4().hex[:6]}",
        "workload_class": "training",
        "model_id": str(model_id),
        "framework": "pytorch",
        "submitted_config": {
            "hardware_id": str(_uuid.uuid4()),
            "region": "us-east-1",
            "precision": "bf16",
            "estimated_duration_hours": 1.0,
        },
        "sla": {"max_cost_usd": 50.0},
        "data_location": "us-east-1",
        "data_size_gb": 10.0,
    }


_RUN_BODY: dict[str, object] = {
    "started_at": "2026-01-01T00:00:00Z",
    "hardware_used": "h100",
    "region": "us-east-1",
}


async def test_shadow_mode_allows_post_runs(
    client: httpx.AsyncClient,
    tmp_model_id: uuid.UUID,
) -> None:
    """Shadow-mode tenants must be able to report actual run outcomes.

    Run reporting is how variance is tracked — blocking it in shadow mode would
    break the core shadow-mode value proposition (predict without acting, then
    compare actuals to predictions). No mode gate on this endpoint.
    """
    reg = await _register(client, "shadow-allows-runs")
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    submit = await client.post(
        "/api/v1/workloads", json=_run_workload_payload(tmp_model_id), headers=headers
    )
    assert submit.status_code == 201, submit.text
    wid = submit.json()["id"]

    resp = await client.post(f"/api/v1/workloads/{wid}/runs", json=_RUN_BODY, headers=headers)
    assert resp.status_code == 201, resp.text


async def test_advisory_mode_allows_post_runs(
    client: httpx.AsyncClient,
    tmp_model_id: uuid.UUID,
) -> None:
    reg = await _register(client, "advisory-allows-runs")
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    await client.post(
        "/api/v1/tenants/me/mode",
        json={"to_mode": "advisory", "reason": "test"},
        headers=headers,
    )

    submit = await client.post(
        "/api/v1/workloads", json=_run_workload_payload(tmp_model_id), headers=headers
    )
    assert submit.status_code == 201, submit.text
    wid = submit.json()["id"]

    resp = await client.post(f"/api/v1/workloads/{wid}/runs", json=_RUN_BODY, headers=headers)
    assert resp.status_code == 201, resp.text


async def test_duplicate_promotion_same_mode_is_noop(client: httpx.AsyncClient) -> None:
    reg = await _register(client, "noop-promote")
    token = reg["access_token"]

    # promote to advisory
    r1 = await client.post(
        "/api/v1/tenants/me/mode",
        json={"to_mode": "advisory", "reason": "first"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r1.status_code == 200

    # promote to advisory again — same mode, treated as noop
    r2 = await client.post(
        "/api/v1/tenants/me/mode",
        json={"to_mode": "advisory", "reason": "second"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r2.status_code == 200
    assert r2.json()["operational_mode"] == "advisory"
