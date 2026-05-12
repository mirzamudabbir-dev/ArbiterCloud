"""Unit tests for edge service and EdgeHardwareAdapter (Feature 5)."""
import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.adapters.hardware.edge import EdgeHardwareAdapter
from app.core.exceptions import NotFoundError
from app.models.edge import EdgeNode
from app.schemas.edge import EdgeHeartbeatCreate, EdgeNodeRegister, HardwareProfileEntry
from app.services import edge_service


def _make_node(
    tenant_id: uuid.UUID,
    status: str = "online",
    region_code: str = "us-east-1",
) -> EdgeNode:
    node = EdgeNode(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="test-node",
        location="DC1",
        region_code=region_code,
        status=status,
        hardware_profile=[
            {"vendor": "nvidia", "model": "A100-80GB", "count": 4, "tdp_watts": 400,
             "flops_fp16": 312.0}
        ],
        api_key_hash="fakehash",
        registered_at=datetime.now(UTC),
    )
    return node


# ---------------------------------------------------------------------------
# register_node
# ---------------------------------------------------------------------------


def _mock_db() -> MagicMock:
    """Return a mock db session with add() as sync and execute/flush as async."""
    db = MagicMock()
    db.add = MagicMock()
    db.execute = AsyncMock()
    db.flush = AsyncMock()
    return db


@pytest.mark.asyncio
async def test_register_node_creates_node_and_audit_log() -> None:
    tenant_id = uuid.uuid4()
    db = _mock_db()

    body = EdgeNodeRegister(
        name="edge-01",
        location="office-dc",
        region_code="us-east-1",
        hardware_profile=[
            HardwareProfileEntry(
                vendor="nvidia", model="A100-80GB", count=2, tdp_watts=400, flops_fp16=312.0
            )
        ],
    )

    with patch("app.services.edge_service.generate_api_key", return_value="rawkey123"):
        with patch("app.services.edge_service.hash_api_key", return_value="hashed123"):
            node, raw_key = await edge_service.register_node(body, tenant_id, None, db)

    assert raw_key == "rawkey123"
    assert node.name == "edge-01"
    assert node.tenant_id == tenant_id
    assert node.api_key_hash == "hashed123"
    assert node.status == "online"
    # Two db.add calls: the node and the AuditLog
    assert db.add.call_count == 2


# ---------------------------------------------------------------------------
# record_heartbeat
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_record_heartbeat_updates_node_last_seen() -> None:
    tenant_id = uuid.uuid4()
    node = _make_node(tenant_id)

    db = _mock_db()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = node
    db.execute = AsyncMock(return_value=mock_result)

    body = EdgeHeartbeatCreate(
        available_capacity_pct=0.8,
        current_load_pct=0.2,
        active_workload_ids=[],
        metrics={"power_w": 350},
    )

    hb = await edge_service.record_heartbeat(node.id, tenant_id, body, db)

    assert node.last_heartbeat_at is not None
    assert hb.available_capacity_pct == 0.8
    assert hb.current_load_pct == 0.2


# ---------------------------------------------------------------------------
# get_node
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_node_raises_not_found_when_missing() -> None:
    tenant_id = uuid.uuid4()
    db = _mock_db()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    db.execute = AsyncMock(return_value=mock_result)

    with pytest.raises(NotFoundError):
        await edge_service.get_node(uuid.uuid4(), tenant_id, db)


@pytest.mark.asyncio
async def test_get_node_detail_returns_node_and_heartbeats() -> None:
    tenant_id = uuid.uuid4()
    node = _make_node(tenant_id)

    db = _mock_db()
    node_result = MagicMock()
    node_result.scalar_one_or_none.return_value = node

    from app.models.edge import EdgeHeartbeat

    hb = EdgeHeartbeat(
        id=uuid.uuid4(),
        node_id=node.id,
        received_at=datetime.now(UTC),
        available_capacity_pct=0.9,
        current_load_pct=0.1,
        active_workload_ids=[],
        metrics={},
    )
    hb_result = MagicMock()
    hb_result.scalars.return_value.all.return_value = [hb]

    db.execute = AsyncMock(side_effect=[node_result, hb_result])

    returned_node, heartbeats = await edge_service.get_node_detail(node.id, tenant_id, db)

    assert returned_node.id == node.id
    assert len(heartbeats) == 1
    assert heartbeats[0].available_capacity_pct == 0.9


# ---------------------------------------------------------------------------
# deregister_node
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_deregister_sets_status_offline() -> None:
    tenant_id = uuid.uuid4()
    node = _make_node(tenant_id, status="online")

    db = _mock_db()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = node
    db.execute = AsyncMock(return_value=mock_result)

    await edge_service.deregister_node(node.id, tenant_id, None, db)

    assert node.status == "offline"
    # AuditLog add
    assert db.add.call_count >= 1


# ---------------------------------------------------------------------------
# EdgeHardwareAdapter
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_edge_adapter_returns_zero_price() -> None:
    db = _mock_db()
    adapter = EdgeHardwareAdapter(db)
    price = await adapter.get_price_per_hour("edge:some-id:A100:us-east-1", "us-east-1")
    assert price == 0.0


@pytest.mark.asyncio
async def test_edge_adapter_skips_offline_nodes() -> None:
    tenant_id = uuid.uuid4()
    online_node = _make_node(tenant_id, status="online")
    # Simulate DB returning only online nodes (offline ones excluded by WHERE clause)
    db = _mock_db()
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [online_node]
    db.execute = AsyncMock(return_value=mock_result)

    adapter = EdgeHardwareAdapter(db)
    units = await adapter.get_available_units("us-east-1")

    assert len(units) == 1
    assert units[0].vendor == "edge"
    assert units[0].price_per_hour == 0.0
    assert units[0].flops_fp16 == 312.0


@pytest.mark.asyncio
async def test_edge_adapter_flops_class() -> None:
    db = _mock_db()
    mock_result = MagicMock()

    high_node = _make_node(uuid.uuid4())
    high_node.hardware_profile = [
        {"vendor": "nvidia", "model": "H100", "count": 1, "tdp_watts": 700, "flops_fp16": 400.0}
    ]
    mock_result.scalars.return_value.all.return_value = [high_node]
    db.execute = AsyncMock(return_value=mock_result)

    adapter = EdgeHardwareAdapter(db)
    units = await adapter.get_available_units("us-west-2")

    assert len(units) == 1
    unit_id = units[0].id
    assert adapter.get_flops_class(unit_id) == "high"
