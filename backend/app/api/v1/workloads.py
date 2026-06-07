"""Workload submission and management endpoints (§7)."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import OperationalMode, WorkloadClass, WorkloadStatus
from app.core.exceptions import NotFoundError
from app.deps import (
    CurrentUser,
    get_carbon_service,
    get_current_tenant,
    get_current_user,
    get_db,
    require_mode,
)
from app.models.recommendation import DataRequest
from app.models.tenant import Tenant
from app.models.workload import WorkloadProfile
from app.schemas.recommendation import DataRequestOut, RecommendationOut, RecommendationResponse
from app.schemas.routing import RoutingDecision
from app.schemas.workload import (
    PaginatedWorkloadRead,
    RecommendationApplyResponse,
    WorkloadCreate,
    WorkloadRead,
    WorkloadRunCreate,
    WorkloadRunRead,
)
from app.services.carbon_service import CarbonService
from app.services.routing.intent_scorer import IntentScorer
from app.services.routing.model_router import ModelRouter
from app.services.routing.tier_config import load_tiers
from app.schemas.workload import WorkloadProfileRead
from app.services.workload_service import (
    apply_recommendation,
    cancel_workload,
    create_run,
    get_recommendation_response,
    get_workload,
    list_workloads,
    submit_workload,
)

router = APIRouter(prefix="/workloads", tags=["workloads"])


@router.post("", response_model=WorkloadRead, status_code=201)
async def submit_workload_endpoint(
    body: WorkloadCreate,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
    carbon_svc: CarbonService = Depends(get_carbon_service),
) -> WorkloadRead:
    from datetime import UTC, datetime

    region = str(body.submitted_config.get("region", "us-east-1"))
    try:
        reading = await carbon_svc.get_intensity(region, datetime.now(UTC))
        carbon_gco2 = reading.gco2_per_kwh
    except Exception:
        carbon_gco2 = 380.0  # safe default when carbon service unavailable

    workload, _ = await submit_workload(body, tenant, db, carbon_gco2)
    return WorkloadRead.model_validate(workload)


@router.get("", response_model=PaginatedWorkloadRead)
async def list_workloads_endpoint(
    status: WorkloadStatus | None = Query(None),
    workload_class: WorkloadClass | None = Query(None),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> PaginatedWorkloadRead:
    workloads, total = await list_workloads(tenant.id, status, workload_class, page, page_size, db)
    return PaginatedWorkloadRead(
        items=[WorkloadRead.model_validate(w) for w in workloads],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{workload_id}", response_model=WorkloadRead)
async def get_workload_endpoint(
    workload_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> WorkloadRead:
    workload = await get_workload(workload_id, tenant.id, db)
    return WorkloadRead.model_validate(workload)


@router.get("/{workload_id}/profile", response_model=WorkloadProfileRead)
async def get_workload_profile_endpoint(
    workload_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> WorkloadProfileRead:
    from sqlalchemy import select
    await get_workload(workload_id, tenant.id, db)
    result = await db.execute(
        select(WorkloadProfile).where(WorkloadProfile.workload_id == workload_id)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise NotFoundError(f"No profile found for workload {workload_id}")
    return WorkloadProfileRead.model_validate(profile)


@router.get("/{workload_id}/recommendation")
async def get_recommendation_endpoint(
    workload_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> RecommendationResponse:
    await get_workload(workload_id, tenant.id, db)

    result = await get_recommendation_response(workload_id, db)
    if result is None:
        raise NotFoundError(
            "No recommendation available yet; submit the workload for analysis first"
        )
    if isinstance(result, DataRequest):
        return DataRequestOut.model_validate(result)
    return RecommendationOut.model_validate(result)


@router.delete("/{workload_id}", status_code=204)
async def cancel_workload_endpoint(
    workload_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await cancel_workload(workload_id, tenant.id, db)
    return Response(status_code=204)


@router.post("/{workload_id}/recommendation/apply", response_model=RecommendationApplyResponse)
async def apply_recommendation_endpoint(
    workload_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(require_mode(OperationalMode.ADVISORY)),
    db: AsyncSession = Depends(get_db),
) -> RecommendationApplyResponse:
    return await apply_recommendation(workload_id, tenant, db)


@router.post("/{workload_id}/runs", response_model=WorkloadRunRead, status_code=201)
async def create_run_endpoint(
    workload_id: uuid.UUID,
    body: WorkloadRunCreate,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> WorkloadRunRead:
    run = await create_run(workload_id, tenant.id, body, db)
    return WorkloadRunRead.model_validate(run)


@router.post("/{workload_id}/route", response_model=RoutingDecision)
async def route_workload_endpoint(
    workload_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> RoutingDecision:
    """Score workload complexity and return the cheapest capable model tier (Feature 2)."""
    workload = await get_workload(workload_id, tenant.id, db)

    tenant_settings: dict[str, object] = getattr(tenant, "settings", None) or {}
    tiers = load_tiers(tenant_settings)

    scorer = IntentScorer()
    router_svc = ModelRouter(tiers=tiers)

    intent = scorer.score(workload)
    return router_svc.route(workload, intent)
