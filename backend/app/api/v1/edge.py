"""Edge node registration and heartbeat endpoints (Feature 5)."""
import uuid

import structlog
from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import CurrentUser, get_current_tenant, get_current_user, get_db
from app.models.tenant import Tenant
from app.schemas.edge import (
    EdgeHeartbeatCreate,
    EdgeHeartbeatResponse,
    EdgeNodeDetailResponse,
    EdgeNodeRegister,
    EdgeNodeRegistered,
    EdgeNodeResponse,
    EdgeWorkloadAssignmentResponse,
)
from app.services import edge_service

log = structlog.get_logger()

router = APIRouter(prefix="/edge", tags=["edge"])


@router.post("/nodes/register", response_model=EdgeNodeRegistered, status_code=201)
async def register_node(
    body: EdgeNodeRegister,
    user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> EdgeNodeRegistered:
    node, raw_key = await edge_service.register_node(body, tenant.id, user.id, db)
    return EdgeNodeRegistered(node_id=node.id, api_key=raw_key)


@router.post("/nodes/{node_id}/heartbeat", response_model=EdgeHeartbeatResponse)
async def heartbeat(
    node_id: uuid.UUID,
    body: EdgeHeartbeatCreate,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> EdgeHeartbeatResponse:
    hb = await edge_service.record_heartbeat(node_id, tenant.id, body, db)
    return EdgeHeartbeatResponse.model_validate(hb)


@router.get("/nodes", response_model=list[EdgeNodeResponse])
async def list_nodes(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[EdgeNodeResponse]:
    nodes = await edge_service.list_nodes(tenant.id, db)
    return [EdgeNodeResponse.model_validate(n) for n in nodes]


@router.get("/nodes/{node_id}", response_model=EdgeNodeDetailResponse)
async def get_node(
    node_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> EdgeNodeDetailResponse:
    node, heartbeats = await edge_service.get_node_detail(node_id, tenant.id, db)
    return EdgeNodeDetailResponse(
        id=node.id,
        tenant_id=node.tenant_id,
        name=node.name,
        location=node.location,
        region_code=node.region_code,
        status=node.status,
        hardware_profile=list(node.hardware_profile),
        last_heartbeat_at=node.last_heartbeat_at,
        registered_at=node.registered_at,
        recent_heartbeats=[EdgeHeartbeatResponse.model_validate(hb) for hb in heartbeats],
    )


@router.post("/nodes/{node_id}/deregister", status_code=204)
async def deregister_node(
    node_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await edge_service.deregister_node(node_id, tenant.id, user.id, db)
    return Response(status_code=204)


@router.get("/assignments", response_model=list[EdgeWorkloadAssignmentResponse])
async def list_assignments(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[EdgeWorkloadAssignmentResponse]:
    assignments = await edge_service.list_assignments(tenant.id, db)
    return [EdgeWorkloadAssignmentResponse.model_validate(a) for a in assignments]
