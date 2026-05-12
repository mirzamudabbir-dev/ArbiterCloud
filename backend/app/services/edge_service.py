"""Edge node registration, heartbeat, and assignment service (Feature 5)."""
import uuid
from datetime import UTC, datetime

import structlog
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.security import generate_api_key, hash_api_key
from app.models.audit import AuditLog
from app.models.edge import EdgeHeartbeat, EdgeNode, EdgeWorkloadAssignment
from app.schemas.edge import EdgeHeartbeatCreate, EdgeNodeRegister

log = structlog.get_logger()


async def register_node(
    data: EdgeNodeRegister,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID | None,
    db: AsyncSession,
) -> tuple[EdgeNode, str]:
    """Create a new edge node and return (node, raw_api_key). Raw key is shown once."""
    log.info("edge_node.register", tenant_id=tenant_id, name=data.name)

    raw_key = generate_api_key()
    node = EdgeNode(
        tenant_id=tenant_id,
        name=data.name,
        location=data.location,
        region_code=data.region_code,
        status="online",
        hardware_profile=[e.model_dump() for e in data.hardware_profile],
        api_key_hash=hash_api_key(raw_key),
        registered_at=datetime.now(UTC),
    )
    db.add(node)
    await db.flush()

    db.add(AuditLog(
        tenant_id=tenant_id,
        user_id=user_id,
        action="edge_node.registered",
        resource_type="edge_node",
        resource_id=node.id,
        payload={"name": data.name, "location": data.location, "region_code": data.region_code},
        created_at=datetime.now(UTC),
    ))

    log.info("edge_node.registered", tenant_id=tenant_id, node_id=node.id)
    return node, raw_key


async def record_heartbeat(
    node_id: uuid.UUID,
    tenant_id: uuid.UUID,
    data: EdgeHeartbeatCreate,
    db: AsyncSession,
) -> EdgeHeartbeat:
    """Insert a heartbeat record and update the node's last_heartbeat_at."""
    log.debug("edge_node.heartbeat", node_id=node_id, tenant_id=tenant_id)

    node = await get_node(node_id, tenant_id, db)
    now = datetime.now(UTC)
    node.last_heartbeat_at = now

    heartbeat = EdgeHeartbeat(
        node_id=node_id,
        received_at=now,
        available_capacity_pct=data.available_capacity_pct,
        current_load_pct=data.current_load_pct,
        active_workload_ids=data.active_workload_ids,
        metrics=data.metrics,
    )
    db.add(heartbeat)
    await db.flush()

    log.debug("edge_node.heartbeat_recorded", node_id=node_id, received_at=now)
    return heartbeat


async def list_nodes(
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> list[EdgeNode]:
    result = await db.execute(
        select(EdgeNode)
        .where(EdgeNode.tenant_id == tenant_id)
        .order_by(EdgeNode.registered_at.desc())
    )
    return list(result.scalars().all())


async def get_node(
    node_id: uuid.UUID,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> EdgeNode:
    result = await db.execute(
        select(EdgeNode)
        .where(EdgeNode.id == node_id)
        .where(EdgeNode.tenant_id == tenant_id)
    )
    node = result.scalar_one_or_none()
    if node is None:
        raise NotFoundError(f"Edge node {node_id} not found")
    return node


async def get_node_detail(
    node_id: uuid.UUID,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> tuple[EdgeNode, list[EdgeHeartbeat]]:
    """Return node and its 10 most-recent heartbeats."""
    node = await get_node(node_id, tenant_id, db)
    hb_result = await db.execute(
        select(EdgeHeartbeat)
        .where(EdgeHeartbeat.node_id == node_id)
        .order_by(desc(EdgeHeartbeat.received_at))
        .limit(10)
    )
    heartbeats = list(hb_result.scalars().all())
    return node, heartbeats


async def deregister_node(
    node_id: uuid.UUID,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID | None,
    db: AsyncSession,
) -> None:
    """Set node status to offline and write an audit entry."""
    log.info("edge_node.deregister", node_id=node_id, tenant_id=tenant_id)

    node = await get_node(node_id, tenant_id, db)
    node.status = "offline"

    db.add(AuditLog(
        tenant_id=tenant_id,
        user_id=user_id,
        action="edge_node.deregistered",
        resource_type="edge_node",
        resource_id=node_id,
        payload={"node_id": str(node_id)},
        created_at=datetime.now(UTC),
    ))

    log.info("edge_node.deregistered", node_id=node_id, tenant_id=tenant_id)


async def list_assignments(
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> list[EdgeWorkloadAssignment]:
    result = await db.execute(
        select(EdgeWorkloadAssignment)
        .where(EdgeWorkloadAssignment.tenant_id == tenant_id)
        .order_by(EdgeWorkloadAssignment.assigned_at.desc())
    )
    return list(result.scalars().all())
