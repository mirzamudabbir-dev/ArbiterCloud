"""Unit economics attribution endpoints."""
import uuid
from datetime import datetime
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import CurrentUser, get_current_tenant, get_current_user, get_db
from app.models.tenant import Tenant
from app.schemas.unit_economics import (
    AttributionTrendResponse,
    BusinessMetricCreate,
    BusinessMetricRead,
    CostAttributionRead,
    OutcomeEventBulkCreate,
    OutcomeEventRead,
)
from app.services import unit_economics_service

log = structlog.get_logger()

router = APIRouter(prefix="/unit-economics", tags=["unit-economics"])


@router.post("/metrics", response_model=BusinessMetricRead, status_code=201)
async def create_metric(
    body: BusinessMetricCreate,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> BusinessMetricRead:
    metric = await unit_economics_service.create_metric(body, tenant.id, db)
    return BusinessMetricRead.model_validate(metric)


@router.get("/metrics", response_model=list[BusinessMetricRead])
async def list_metrics(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[BusinessMetricRead]:
    metrics = await unit_economics_service.list_metrics(tenant.id, db)
    return [BusinessMetricRead.model_validate(m) for m in metrics]


@router.post("/events", response_model=list[OutcomeEventRead], status_code=201)
async def ingest_events(
    body: OutcomeEventBulkCreate,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[OutcomeEventRead]:
    records = await unit_economics_service.ingest_events(body.events, tenant.id, db)
    _enqueue_attribution(body, tenant.id)
    return [OutcomeEventRead.model_validate(r) for r in records]


@router.get("/attribution", response_model=list[CostAttributionRead])
async def get_attribution(
    metric_id: uuid.UUID = Query(...),
    from_dt: Annotated[datetime, Query(alias="from")] = ...,  # type: ignore[assignment]
    to_dt: Annotated[datetime, Query(alias="to")] = ...,  # type: ignore[assignment]
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[CostAttributionRead]:
    attribution_records = await unit_economics_service.get_attribution(
        metric_id, from_dt, to_dt, tenant.id, db
    )
    return [CostAttributionRead.model_validate(r) for r in attribution_records]


@router.get("/attribution/trend", response_model=AttributionTrendResponse)
async def get_attribution_trend(
    metric_id: uuid.UUID = Query(...),
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> AttributionTrendResponse:
    return await unit_economics_service.get_attribution_trend(metric_id, tenant.id, db)


def _enqueue_attribution(body: OutcomeEventBulkCreate, tenant_id: uuid.UUID) -> None:
    metric_ids = {str(e.metric_id) for e in body.events}
    try:
        import redis as redis_lib
        from rq import Queue

        from app.config import Settings

        settings = Settings()
        redis_conn = redis_lib.Redis.from_url(settings.redis_url)
        q = Queue("attribution", connection=redis_conn)
        for mid in metric_ids:
            q.enqueue("app.workers.attribution_worker.compute_attribution_job", mid, str(tenant_id))
    except Exception:
        log.exception("attribution_enqueue_failed", tenant_id=tenant_id)
