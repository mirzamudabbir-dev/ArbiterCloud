"""Reporting service — summary, shadow savings, export job management (§7, METHODOLOGY.md)."""
import uuid
from datetime import datetime, timedelta

import structlog
from sqlalchemy import Float, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.mode_change import ModeChange
from app.models.recommendation import DataRequest, Recommendation
from app.models.report import ReportExport
from app.models.tenant import Tenant
from app.models.validation import ValidationRecord
from app.models.workload import Workload, WorkloadRun
from app.schemas.reporting import (
    ReportExportCreate,
    ReportSummary,
    ShadowSavingsByClass,
    ShadowSavingsReport,
)

log = structlog.get_logger()


async def get_summary(
    tenant_id: uuid.UUID,
    from_dt: datetime,
    to_dt: datetime,
    db: AsyncSession,
) -> ReportSummary:
    total_workloads = int(
        (
            await db.execute(
                select(func.count(Workload.id)).where(
                    Workload.tenant_id == tenant_id,
                    Workload.created_at >= from_dt,
                    Workload.created_at <= to_dt,
                )
            )
        ).scalar_one()
    )

    recommendations_issued = int(
        (
            await db.execute(
                select(func.count(Recommendation.id)).where(
                    Recommendation.tenant_id == tenant_id,
                    Recommendation.generated_at >= from_dt,
                    Recommendation.generated_at <= to_dt,
                    Recommendation.rank == 1,
                )
            )
        ).scalar_one()
    )

    data_requests_issued = int(
        (
            await db.execute(
                select(func.count(DataRequest.id)).where(
                    DataRequest.tenant_id == tenant_id,
                    DataRequest.created_at >= from_dt,
                    DataRequest.created_at <= to_dt,
                )
            )
        ).scalar_one()
    )

    # Realized savings: rank-1 Recommendations joined to WorkloadRun (at least one run exists)
    baseline_cost = cast(
        Recommendation.naive_default_baseline["predicted_cost_usd"].astext, Float
    )
    baseline_co2e = cast(
        Recommendation.naive_default_baseline["predicted_co2e_kg"].astext, Float
    )
    savings_result = await db.execute(
        select(
            func.sum(baseline_cost - Recommendation.predicted_cost_usd),
            func.sum(baseline_co2e - Recommendation.predicted_co2e_kg),
        )
        .join(WorkloadRun, WorkloadRun.workload_id == Recommendation.workload_id)
        .where(
            Recommendation.tenant_id == tenant_id,
            Recommendation.rank == 1,
            Recommendation.generated_at >= from_dt,
            Recommendation.generated_at <= to_dt,
        )
    )
    savings_row = savings_result.one()
    total_cost_savings = float(savings_row[0]) if savings_row[0] is not None else 0.0
    total_carbon_savings = float(savings_row[1]) if savings_row[1] is not None else 0.0

    # 30-day rolling variance
    variance_cutoff = to_dt - timedelta(days=30)
    variance_result = await db.execute(
        select(
            func.avg(ValidationRecord.variance_cost),
            func.avg(ValidationRecord.variance_co2e),
        ).where(
            ValidationRecord.tenant_id == tenant_id,
            ValidationRecord.recorded_at >= variance_cutoff,
            ValidationRecord.recorded_at <= to_dt,
        )
    )
    variance_row = variance_result.one()
    avg_variance_cost = float(variance_row[0]) if variance_row[0] is not None else None
    avg_variance_carbon = float(variance_row[1]) if variance_row[1] is not None else None

    # SLA compliance: % WorkloadRuns where actual_latency_ms is not None
    total_runs = int(
        (
            await db.execute(
                select(func.count(WorkloadRun.id)).where(
                    WorkloadRun.tenant_id == tenant_id,
                )
            )
        ).scalar_one()
    )
    runs_with_latency = int(
        (
            await db.execute(
                select(func.count(WorkloadRun.id)).where(
                    WorkloadRun.tenant_id == tenant_id,
                    WorkloadRun.actual_latency_ms.isnot(None),
                )
            )
        ).scalar_one()
    )
    sla_compliance_pct = (runs_with_latency / total_runs * 100.0) if total_runs > 0 else None

    return ReportSummary(
        period_from=from_dt,
        period_to=to_dt,
        total_workloads=total_workloads,
        recommendations_issued=recommendations_issued,
        data_requests_issued=data_requests_issued,
        total_cost_savings_usd=total_cost_savings,
        total_carbon_savings_kg=total_carbon_savings,
        avg_variance_cost=avg_variance_cost,
        avg_variance_carbon=avg_variance_carbon,
        sla_compliance_pct=sla_compliance_pct,
    )


async def get_shadow_savings(
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> ShadowSavingsReport:
    tenant_result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = tenant_result.scalar_one()
    shadow_start = tenant.created_at

    # First ModeChange FROM shadow marks end of the shadow window
    mc_result = await db.execute(
        select(ModeChange)
        .where(
            ModeChange.tenant_id == tenant_id,
            ModeChange.from_mode == "shadow",
        )
        .order_by(ModeChange.created_at)
        .limit(1)
    )
    first_exit = mc_result.scalar_one_or_none()
    shadow_end: datetime | None = first_exit.created_at if first_exit is not None else None

    rec_query = (
        select(Recommendation, Workload.workload_class)
        .join(Workload, Workload.id == Recommendation.workload_id)
        .where(
            Recommendation.tenant_id == tenant_id,
            Recommendation.rank == 1,
            Recommendation.generated_at >= shadow_start,
        )
    )
    if shadow_end is not None:
        rec_query = rec_query.where(Recommendation.generated_at <= shadow_end)

    rows = (await db.execute(rec_query)).all()

    class_totals: dict[str, dict[str, float]] = {}
    for rec, wclass in rows:
        baseline = rec.naive_default_baseline
        cost_saving = float(baseline.get("baseline_cost_usd", 0)) - rec.predicted_cost_usd
        carbon_saving = float(baseline.get("baseline_co2e_kg", 0)) - rec.predicted_co2e_kg
        entry = class_totals.setdefault(wclass, {"cost": 0.0, "carbon": 0.0, "count": 0.0})
        entry["cost"] += cost_saving
        entry["carbon"] += carbon_saving
        entry["count"] += 1

    by_class = [
        ShadowSavingsByClass(
            workload_class=wc,
            cost_savings_usd=vals["cost"],
            carbon_savings_kg=vals["carbon"],
            recommendation_count=int(vals["count"]),
        )
        for wc, vals in class_totals.items()
    ]

    return ShadowSavingsReport(
        shadow_period_from=shadow_start,
        shadow_period_to=shadow_end,
        total_cost_savings_usd=sum(b.cost_savings_usd for b in by_class),
        total_carbon_savings_kg=sum(b.carbon_savings_kg for b in by_class),
        by_class=by_class,
    )


async def create_export_job(
    tenant_id: uuid.UUID,
    body: ReportExportCreate,
    user_id: uuid.UUID | None,
    db: AsyncSession,
) -> ReportExport:
    export = ReportExport(
        tenant_id=tenant_id,
        status="pending",
        format=body.format,
        period_from=body.period_from,
        period_to=body.period_to,
        requested_by=user_id,
    )
    db.add(export)
    await db.flush()
    await db.refresh(export)

    try:
        import redis as redis_lib
        from rq import Queue

        from app.config import Settings

        settings = Settings()
        r = redis_lib.Redis.from_url(settings.redis_url)
        q = Queue("reporting", connection=r)
        q.enqueue(
            "app.workers.reporting_worker.generate_report_job",
            str(export.id),
            str(tenant_id),
        )
    except Exception:
        log.exception("reporting_enqueue_failed", export_id=export.id, tenant_id=tenant_id)

    return export


async def get_export(
    tenant_id: uuid.UUID,
    export_id: uuid.UUID,
    db: AsyncSession,
) -> ReportExport:
    result = await db.execute(
        select(ReportExport).where(
            ReportExport.id == export_id,
            ReportExport.tenant_id == tenant_id,
        )
    )
    export = result.scalar_one_or_none()
    if export is None:
        raise NotFoundError(f"ReportExport {export_id} not found")
    return export
