"""RunPod account-link endpoints (§IND-9)."""
import uuid

import structlog
from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.compute_accounts.base import ComputeAccountAdapter
from app.core.exceptions import NotFoundError
from app.deps import (
    CurrentUser,
    get_compute_account_adapter,
    get_current_tenant,
    get_current_user,
    get_db,
)
from app.models.external_account import ExternalAccountLink
from app.models.tenant import Tenant
from app.models.workload import Workload
from app.schemas.external_account import ExternalAccountLinkRead, RunPodConnectRequest
from app.services import account_link_service

log = structlog.get_logger()

router = APIRouter(prefix="/integrations", tags=["integrations"])


async def _to_read_model(
    link: ExternalAccountLink, db: AsyncSession, tenant_id: uuid.UUID
) -> ExternalAccountLinkRead:
    pod_count_result = await db.execute(
        select(func.count())
        .select_from(Workload)
        .where(Workload.tenant_id == tenant_id, Workload.external_ref.isnot(None))
    )
    pod_count = pod_count_result.scalar_one()
    return ExternalAccountLinkRead(
        id=link.id,
        provider=link.provider,
        external_account_id=link.external_account_id,
        status=link.status,
        last_synced_at=link.last_synced_at,
        last_sync_error=link.last_sync_error,
        pod_count=pod_count,
    )


@router.post("/runpod/connect", response_model=ExternalAccountLinkRead, status_code=201)
async def connect_runpod(
    body: RunPodConnectRequest,
    user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
    adapter: ComputeAccountAdapter = Depends(get_compute_account_adapter),
) -> ExternalAccountLinkRead:
    link = await account_link_service.connect_runpod(
        tenant.id, user.id, body.api_key, db, adapter
    )
    return await _to_read_model(link, db, tenant.id)


@router.get("/runpod", response_model=ExternalAccountLinkRead)
async def get_runpod_link(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> ExternalAccountLinkRead:
    link = await account_link_service.get_runpod_link(tenant.id, db)
    if link is None:
        raise NotFoundError("No RunPod account link found")
    return await _to_read_model(link, db, tenant.id)


@router.post("/runpod/sync", status_code=202)
async def sync_runpod(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await account_link_service.trigger_sync(tenant.id, db)
    return Response(status_code=202)


@router.delete("/runpod", status_code=204)
async def revoke_runpod(
    user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await account_link_service.revoke_runpod(tenant.id, user.id, db)
    return Response(status_code=204)
