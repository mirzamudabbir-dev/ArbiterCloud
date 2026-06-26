"""Workload group submission and management endpoints (§5.5 v2)."""
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import OperationalMode
from app.core.exceptions import NotFoundError
from app.deps import (
    CurrentUser,
    get_carbon_service,
    get_current_tenant,
    get_current_user,
    get_db,
    require_mode,
)
from app.models.tenant import Tenant
from app.models.workload_group import GroupDataRequest
from app.schemas.workload import WorkloadRead
from app.schemas.workload_group import (
    GroupDataRequestRead,
    GroupRecommendationRead,
    GroupRecommendationResponse,
    WorkloadGroupCreate,
    WorkloadGroupDetailRead,
    WorkloadGroupExecuteResponse,
    WorkloadGroupRead,
)
from app.services.carbon_service import CarbonService
from app.services.workload_group_service import (
    apply_group_recommendation,
    cancel_workload_group,
    get_group_recommendation_response,
    get_group_with_shards,
    list_workload_groups,
    submit_workload_group,
)

router = APIRouter(prefix="/workload-groups", tags=["workload-groups"])


@router.get("", response_model=list[WorkloadGroupRead])
async def list_groups_endpoint(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[WorkloadGroupRead]:
    groups = await list_workload_groups(tenant.id, db)
    return [WorkloadGroupRead.model_validate(g) for g in groups]


@router.post("", response_model=WorkloadGroupRead, status_code=201)
async def submit_group_endpoint(
    body: WorkloadGroupCreate,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
    carbon_svc: CarbonService = Depends(get_carbon_service),
) -> WorkloadGroupRead:
    # Derive region from submitted_config, then allowed_regions; fall back to us-east-1.
    first = body.shards[0] if body.shards else None
    region: str = (
        str(first.submitted_config.get("region"))
        if first and first.submitted_config.get("region")
        else (first.allowed_regions[0] if first and first.allowed_regions else "us-east-1")
    )
    try:
        reading = await carbon_svc.get_intensity(region, datetime.now(UTC))
        carbon_gco2 = reading.gco2_per_kwh
    except Exception:
        carbon_gco2 = 380.0

    group, _shards, _dr = await submit_workload_group(body, tenant, db, carbon_gco2)
    return WorkloadGroupRead.model_validate(group)


@router.get("/{group_id}", response_model=WorkloadGroupDetailRead)
async def get_group_endpoint(
    group_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> WorkloadGroupDetailRead:
    group, shards = await get_group_with_shards(group_id, tenant.id, db)
    return WorkloadGroupDetailRead(
        group=WorkloadGroupRead.model_validate(group),
        shards=[WorkloadRead.model_validate(s).model_dump() for s in shards],
    )


@router.get("/{group_id}/recommendation")
async def get_group_recommendation_endpoint(
    group_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> GroupRecommendationResponse:
    # Verify tenant ownership
    await get_group_with_shards(group_id, tenant.id, db)

    result = await get_group_recommendation_response(group_id, db)
    if result is None:
        raise NotFoundError(
            "No group recommendation available yet; the group may still be optimizing"
        )
    if isinstance(result, GroupDataRequest):
        return GroupDataRequestRead.model_validate(result)
    return GroupRecommendationRead.model_validate(result)


@router.post("/{group_id}/execute", response_model=WorkloadGroupExecuteResponse)
async def execute_group_endpoint(
    group_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(require_mode(OperationalMode.ADVISORY)),
    db: AsyncSession = Depends(get_db),
) -> WorkloadGroupExecuteResponse:
    return await apply_group_recommendation(group_id, tenant, db)


@router.delete("/{group_id}", status_code=204)
async def cancel_group_endpoint(
    group_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await cancel_workload_group(group_id, tenant.id, db)
    return Response(status_code=204)
