"""Integration tests for edge node endpoints — requires running DB."""
import uuid

import httpx
import pytest

pytestmark = pytest.mark.integration

_HARDWARE_PROFILE = [
    {
        "vendor": "nvidia",
        "model": "A100-80GB",
        "count": 4,
        "tdp_watts": 400,
        "flops_fp16": 312.0,
    }
]


async def _register_tenant(client: httpx.AsyncClient) -> str:
    suffix = uuid.uuid4().hex[:6]
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"edge-test-{suffix}",
            "email": f"edge-{suffix}@example.com",
            "password": "s3cr3tpass",
        },
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["access_token"])


async def test_register_node_returns_node_id_and_key(client: httpx.AsyncClient) -> None:
    token = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.post(
        "/api/v1/edge/nodes/register",
        headers=headers,
        json={
            "name": "edge-node-01",
            "location": "datacenter-A",
            "region_code": "us-east-1",
            "hardware_profile": _HARDWARE_PROFILE,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert "node_id" in data
    assert "api_key" in data
    assert len(data["api_key"]) > 10


async def test_heartbeat_accepted(client: httpx.AsyncClient) -> None:
    token = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    reg_resp = await client.post(
        "/api/v1/edge/nodes/register",
        headers=headers,
        json={
            "name": "hb-node",
            "location": "dc-b",
            "region_code": "eu-west-1",
            "hardware_profile": _HARDWARE_PROFILE,
        },
    )
    assert reg_resp.status_code == 201, reg_resp.text
    node_id = reg_resp.json()["node_id"]

    hb_resp = await client.post(
        f"/api/v1/edge/nodes/{node_id}/heartbeat",
        headers=headers,
        json={
            "available_capacity_pct": 0.75,
            "current_load_pct": 0.25,
            "active_workload_ids": [],
            "metrics": {"power_w": 380, "temp_c": 72},
        },
    )
    assert hb_resp.status_code == 200, hb_resp.text
    hb_data = hb_resp.json()
    assert hb_data["node_id"] == node_id
    assert hb_data["available_capacity_pct"] == 0.75


async def test_list_nodes_scoped_to_tenant(client: httpx.AsyncClient) -> None:
    token_a = await _register_tenant(client)
    token_b = await _register_tenant(client)

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Tenant A registers a node
    await client.post(
        "/api/v1/edge/nodes/register",
        headers=headers_a,
        json={
            "name": "tenant-a-node",
            "location": "dc-a",
            "region_code": "us-east-1",
            "hardware_profile": _HARDWARE_PROFILE,
        },
    )

    # Tenant B should not see tenant A's node
    resp_b = await client.get("/api/v1/edge/nodes", headers=headers_b)
    assert resp_b.status_code == 200, resp_b.text
    node_names = [n["name"] for n in resp_b.json()]
    assert "tenant-a-node" not in node_names


async def test_deregister_node(client: httpx.AsyncClient) -> None:
    token = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    reg_resp = await client.post(
        "/api/v1/edge/nodes/register",
        headers=headers,
        json={
            "name": "to-deregister",
            "location": "dc-x",
            "region_code": "ap-southeast-1",
            "hardware_profile": _HARDWARE_PROFILE,
        },
    )
    assert reg_resp.status_code == 201, reg_resp.text
    node_id = reg_resp.json()["node_id"]

    dereg_resp = await client.post(
        f"/api/v1/edge/nodes/{node_id}/deregister",
        headers=headers,
    )
    assert dereg_resp.status_code == 204, dereg_resp.text

    # Node should now show status=offline
    detail_resp = await client.get(f"/api/v1/edge/nodes/{node_id}", headers=headers)
    assert detail_resp.status_code == 200, detail_resp.text
    assert detail_resp.json()["status"] == "offline"


async def test_node_detail_includes_recent_heartbeats(client: httpx.AsyncClient) -> None:
    token = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    reg_resp = await client.post(
        "/api/v1/edge/nodes/register",
        headers=headers,
        json={
            "name": "hb-detail-node",
            "location": "dc-hb",
            "region_code": "us-west-2",
            "hardware_profile": _HARDWARE_PROFILE,
        },
    )
    assert reg_resp.status_code == 201
    node_id = reg_resp.json()["node_id"]

    # Send two heartbeats
    for load in [0.3, 0.6]:
        hb_resp = await client.post(
            f"/api/v1/edge/nodes/{node_id}/heartbeat",
            headers=headers,
            json={
                "available_capacity_pct": 1.0 - load,
                "current_load_pct": load,
                "active_workload_ids": [],
                "metrics": {},
            },
        )
        assert hb_resp.status_code == 200

    detail_resp = await client.get(f"/api/v1/edge/nodes/{node_id}", headers=headers)
    assert detail_resp.status_code == 200, detail_resp.text
    data = detail_resp.json()
    assert "recent_heartbeats" in data
    assert len(data["recent_heartbeats"]) == 2
    # Most recent first
    assert data["recent_heartbeats"][0]["current_load_pct"] == 0.6


async def test_cross_tenant_cannot_access_node(client: httpx.AsyncClient) -> None:
    token_a = await _register_tenant(client)
    token_b = await _register_tenant(client)
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    reg_resp = await client.post(
        "/api/v1/edge/nodes/register",
        headers=headers_a,
        json={
            "name": "tenant-a-private",
            "location": "dc-priv",
            "region_code": "eu-central-1",
            "hardware_profile": _HARDWARE_PROFILE,
        },
    )
    assert reg_resp.status_code == 201
    node_id = reg_resp.json()["node_id"]

    # Tenant B must not retrieve or interact with tenant A's node
    assert (await client.get(f"/api/v1/edge/nodes/{node_id}", headers=headers_b)).status_code == 404
    assert (
        await client.post(
            f"/api/v1/edge/nodes/{node_id}/heartbeat",
            headers=headers_b,
            json={
                "available_capacity_pct": 1.0,
                "current_load_pct": 0.0,
                "active_workload_ids": [],
                "metrics": {},
            },
        )
    ).status_code == 404
    assert (
        await client.post(f"/api/v1/edge/nodes/{node_id}/deregister", headers=headers_b)
    ).status_code == 404


async def test_list_assignments_returns_empty_for_new_tenant(client: httpx.AsyncClient) -> None:
    token = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.get("/api/v1/edge/assignments", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json() == []


async def test_unknown_node_returns_404(client: httpx.AsyncClient) -> None:
    import uuid as _uuid

    token = await _register_tenant(client)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.get(f"/api/v1/edge/nodes/{_uuid.uuid4()}", headers=headers)
    assert resp.status_code == 404
