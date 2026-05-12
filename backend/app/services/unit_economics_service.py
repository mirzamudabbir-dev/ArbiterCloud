"""Business-metric attribution service — maps workload cost to outcome units."""
import uuid
from datetime import UTC, datetime

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.unit_economics import BusinessMetric, CostAttribution, OutcomeEvent
from app.models.workload import WorkloadRun
from app.schemas.unit_economics import (
    AttributionTrendPoint,
    AttributionTrendResponse,
    BusinessMetricCreate,
    OutcomeEventCreate,
)

log = structlog.get_logger()


async def create_metric(
    body: BusinessMetricCreate,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> BusinessMetric:
    log.info("create_metric", name=body.name, tenant_id=tenant_id)
    metric = BusinessMetric(
        tenant_id=tenant_id,
        name=body.name,
        unit=body.unit,
        description=body.description,
    )
    db.add(metric)
    await db.flush()  # populate metric.id before using it in AuditLog
    db.add(AuditLog(
        tenant_id=tenant_id,
        user_id=None,
        action="metric.created",
        resource_type="business_metric",
        resource_id=metric.id,
        payload={"name": body.name, "unit": body.unit},
        created_at=datetime.now(UTC),
    ))
    return metric


async def list_metrics(
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> list[BusinessMetric]:
    result = await db.execute(
        select(BusinessMetric)
        .where(BusinessMetric.tenant_id == tenant_id)
        .order_by(BusinessMetric.created_at.desc())
    )
    return list(result.scalars().all())


async def ingest_events(
    events: list[OutcomeEventCreate],
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> list[OutcomeEvent]:
    log.info("ingest_events", count=len(events), tenant_id=tenant_id)
    records = [
        OutcomeEvent(
            tenant_id=tenant_id,
            metric_id=e.metric_id,
            workload_run_id=e.workload_run_id,
            external_id=e.external_id,
            value=e.value,
            meta=e.metadata,
            occurred_at=e.occurred_at,
        )
        for e in events
    ]
    for record in records:
        db.add(record)
    await db.flush()
    return records


async def get_attribution(
    metric_id: uuid.UUID,
    from_dt: datetime,
    to_dt: datetime,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> list[CostAttribution]:
    result = await db.execute(
        select(CostAttribution)
        .where(
            CostAttribution.tenant_id == tenant_id,
            CostAttribution.metric_id == metric_id,
            CostAttribution.period_start >= from_dt,
            CostAttribution.period_end <= to_dt,
        )
        .order_by(CostAttribution.period_start.asc())
    )
    return list(result.scalars().all())


async def get_attribution_trend(
    metric_id: uuid.UUID,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> AttributionTrendResponse:
    result = await db.execute(
        select(CostAttribution)
        .where(
            CostAttribution.tenant_id == tenant_id,
            CostAttribution.metric_id == metric_id,
        )
        .order_by(CostAttribution.period_start.asc())
    )
    records = result.scalars().all()
    return AttributionTrendResponse(
        metric_id=metric_id,
        points=[
            AttributionTrendPoint(
                period_start=r.period_start,
                cost_per_unit=r.cost_per_unit,
                co2e_per_unit=r.co2e_per_unit,
                workload_count=r.workload_count,
            )
            for r in records
        ],
    )


async def compute_and_persist_attribution(
    metric_id: uuid.UUID,
    period_start: datetime,
    period_end: datetime,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> CostAttribution | None:
    """Join WorkloadRun costs to OutcomeEvents and upsert a CostAttribution record."""
    log.info(
        "compute_attribution_start",
        metric_id=metric_id,
        tenant_id=tenant_id,
        period_start=period_start.isoformat(),
    )

    ev_result = await db.execute(
        select(OutcomeEvent).where(
            OutcomeEvent.tenant_id == tenant_id,
            OutcomeEvent.metric_id == metric_id,
            OutcomeEvent.occurred_at >= period_start,
            OutcomeEvent.occurred_at < period_end,
        )
    )
    events = ev_result.scalars().all()

    if not events:
        log.info("compute_attribution_no_events", metric_id=metric_id, tenant_id=tenant_id)
        return None

    total_outcome_value = sum(e.value for e in events)
    if total_outcome_value == 0.0:
        log.warning("compute_attribution_zero_outcome", metric_id=metric_id, tenant_id=tenant_id)
        return None

    # Direct links: events that reference a specific WorkloadRun
    direct_run_ids: set[uuid.UUID] = {
        e.workload_run_id for e in events if e.workload_run_id is not None
    }
    runs_by_id: dict[uuid.UUID, WorkloadRun] = {}
    if direct_run_ids:
        runs_result = await db.execute(
            select(WorkloadRun).where(WorkloadRun.id.in_(list(direct_run_ids)))
        )
        for run in runs_result.scalars().all():
            runs_by_id[uuid.UUID(str(run.id))] = run

    # Fallback: time-window overlap for orphaned events
    fallback_runs: list[WorkloadRun] = []
    has_orphaned = any(e.workload_run_id is None for e in events)
    if has_orphaned:
        fb_query = select(WorkloadRun).where(
            WorkloadRun.tenant_id == tenant_id,
            WorkloadRun.started_at >= period_start,
            WorkloadRun.started_at < period_end,
        )
        if direct_run_ids:
            fb_query = fb_query.where(WorkloadRun.id.not_in(list(direct_run_ids)))
        fb_result = await db.execute(fb_query)
        fallback_runs = list(fb_result.scalars().all())

    total_cost_usd = sum(r.actual_cost_usd or 0.0 for r in runs_by_id.values()) + sum(
        r.actual_cost_usd or 0.0 for r in fallback_runs
    )
    total_co2e_kg = sum(r.actual_co2e_kg or 0.0 for r in runs_by_id.values()) + sum(
        r.actual_co2e_kg or 0.0 for r in fallback_runs
    )
    workload_count = len(runs_by_id) + len(fallback_runs)

    # Upsert: update if a record already exists for this window
    existing_result = await db.execute(
        select(CostAttribution).where(
            CostAttribution.tenant_id == tenant_id,
            CostAttribution.metric_id == metric_id,
            CostAttribution.period_start == period_start,
        )
    )
    attribution = existing_result.scalar_one_or_none()
    now = datetime.now(UTC)

    if attribution is None:
        attribution = CostAttribution(
            tenant_id=tenant_id,
            metric_id=metric_id,
            period_start=period_start,
            period_end=period_end,
            total_cost_usd=total_cost_usd,
            total_co2e_kg=total_co2e_kg,
            total_outcome_value=total_outcome_value,
            cost_per_unit=total_cost_usd / total_outcome_value,
            co2e_per_unit=total_co2e_kg / total_outcome_value,
            workload_count=workload_count,
            computed_at=now,
        )
        db.add(attribution)
        await db.flush()  # populate attribution.id before AuditLog
    else:
        attribution.period_end = period_end
        attribution.total_cost_usd = total_cost_usd
        attribution.total_co2e_kg = total_co2e_kg
        attribution.total_outcome_value = total_outcome_value
        attribution.cost_per_unit = total_cost_usd / total_outcome_value
        attribution.co2e_per_unit = total_co2e_kg / total_outcome_value
        attribution.workload_count = workload_count
        attribution.computed_at = now

    db.add(AuditLog(
        tenant_id=tenant_id,
        user_id=None,
        action="attribution.computed",
        resource_type="cost_attribution",
        resource_id=attribution.id,
        payload={
            "metric_id": str(metric_id),
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "cost_per_unit": attribution.cost_per_unit,
            "co2e_per_unit": attribution.co2e_per_unit,
            "workload_count": workload_count,
        },
        created_at=now,
    ))

    log.info(
        "compute_attribution_complete",
        metric_id=metric_id,
        tenant_id=tenant_id,
        cost_per_unit=attribution.cost_per_unit,
        workload_count=workload_count,
    )
    return attribution
