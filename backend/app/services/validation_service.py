"""Computes and persists variance between predicted and actual workload metrics (§5.6)."""
import uuid
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import SYSTEM_AGENT_ID
from app.core.enums import ModeChangeTrigger, OperationalMode
from app.core.metrics import validation_variance as validation_variance_histogram
from app.models.recommendation import Recommendation
from app.models.tenant import Tenant
from app.models.validation import ValidationRecord
from app.models.workload import Workload, WorkloadRun
from app.schemas.validation import (
    ValidationByClass,
    ValidationByModel,
    ValidationSummary,
    VarianceHistogramBucket,
    VarianceMetrics,
)

log = structlog.get_logger()

_SUSTAINED_THRESHOLD = 0.25
_MIN_RECORDS_FOR_DEMOTION = 3
_WINDOW_7 = 7
_WINDOW_30 = 30
_WINDOW_90 = 90

_DEMOTION_MAP: dict[OperationalMode, OperationalMode] = {
    OperationalMode.AUTONOMOUS: OperationalMode.GATED,
    OperationalMode.GATED: OperationalMode.ADVISORY,
    OperationalMode.ADVISORY: OperationalMode.SHADOW,
}


def compute_variance(actual: float, predicted: float) -> float:
    """(actual - predicted) / predicted; returns 0.0 when predicted is zero."""
    if predicted == 0.0:
        return 0.0
    return (actual - predicted) / predicted


async def find_best_recommendation(
    workload_id: uuid.UUID,
    db: AsyncSession,
) -> Recommendation | None:
    """Return the rank=1 Recommendation for this workload, or None."""
    result = await db.execute(
        select(Recommendation).where(
            Recommendation.workload_id == workload_id,
            Recommendation.rank == 1,
        )
    )
    return result.scalar_one_or_none()


async def record_validation(
    run: WorkloadRun,
    db: AsyncSession,
) -> ValidationRecord | None:
    """Compute and persist variance for a completed run.

    Returns None when actuals are missing or no rank-1 Recommendation exists.
    """
    if run.actual_co2e_kg is None or run.actual_cost_usd is None:
        log.info(
            "validation_skipped_missing_actuals",
            workload_run_id=run.id,
            tenant_id=run.tenant_id,
        )
        return None

    rec = await find_best_recommendation(run.workload_id, db)
    if rec is None:
        log.info(
            "validation_skipped_no_recommendation",
            workload_run_id=run.id,
            workload_id=run.workload_id,
        )
        return None

    latency_variance = (
        compute_variance(run.actual_latency_ms, rec.predicted_latency_ms)
        if run.actual_latency_ms is not None
        else 0.0
    )

    record = ValidationRecord(
        tenant_id=run.tenant_id,
        workload_run_id=run.id,
        recommendation_id=rec.id,
        variance_co2e=compute_variance(run.actual_co2e_kg, rec.predicted_co2e_kg),
        variance_cost=compute_variance(run.actual_cost_usd, rec.predicted_cost_usd),
        variance_latency=latency_variance,
        recorded_at=datetime.now(UTC),
    )
    db.add(record)

    tid = str(run.tenant_id)
    validation_variance_histogram.labels(tenant_id=tid, metric="co2e").observe(
        abs(record.variance_co2e)
    )
    validation_variance_histogram.labels(tenant_id=tid, metric="cost").observe(
        abs(record.variance_cost)
    )
    validation_variance_histogram.labels(tenant_id=tid, metric="latency").observe(
        abs(record.variance_latency)
    )

    log.info(
        "validation_recorded",
        workload_run_id=run.id,
        tenant_id=run.tenant_id,
        variance_co2e=record.variance_co2e,
        variance_cost=record.variance_cost,
    )
    return record


async def compute_rolling(
    window_days: int,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> tuple[float, int]:
    """Return (mean_combined_variance, record_count) over the last `window_days` days.

    Combined variance = avg of |co2e variance| and |cost variance|.
    Latency is excluded — batch workloads routinely accept high latency variance.
    """
    cutoff = datetime.now(UTC) - timedelta(days=window_days)
    combined = (
        func.abs(ValidationRecord.variance_co2e) + func.abs(ValidationRecord.variance_cost)
    ) / 2
    result = await db.execute(
        select(
            func.avg(combined),
            func.count(),
        ).where(
            ValidationRecord.tenant_id == tenant_id,
            ValidationRecord.recorded_at >= cutoff,
        )
    )
    row = result.one()
    mean_variance = float(row[0]) if row[0] is not None else 0.0
    count = int(row[1])
    return mean_variance, count


async def compute_rolling_7d(tenant_id: uuid.UUID, db: AsyncSession) -> tuple[float, int]:
    return await compute_rolling(_WINDOW_7, tenant_id, db)


async def compute_rolling_30d(tenant_id: uuid.UUID, db: AsyncSession) -> tuple[float, int]:
    return await compute_rolling(_WINDOW_30, tenant_id, db)


async def compute_rolling_90d(tenant_id: uuid.UUID, db: AsyncSession) -> tuple[float, int]:
    return await compute_rolling(_WINDOW_90, tenant_id, db)


async def _compute_variance_metrics(
    tenant_id: uuid.UUID,
    window_days: int,
    db: AsyncSession,
) -> VarianceMetrics:
    cutoff = datetime.now(UTC) - timedelta(days=window_days)
    result = await db.execute(
        select(
            func.avg(ValidationRecord.variance_co2e),
            func.avg(ValidationRecord.variance_cost),
            func.avg(ValidationRecord.variance_latency),
            func.count(),
        ).where(
            ValidationRecord.tenant_id == tenant_id,
            ValidationRecord.recorded_at >= cutoff,
        )
    )
    row = result.one()
    return VarianceMetrics(
        mean_co2e=float(row[0]) if row[0] is not None else 0.0,
        mean_cost=float(row[1]) if row[1] is not None else 0.0,
        mean_latency=float(row[2]) if row[2] is not None else 0.0,
        record_count=int(row[3]) if row[3] else 0,
    )


async def check_and_demote_if_needed(
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> bool:
    """Demote tenant one step when sustained 7-day variance exceeds 25%.

    Requires at least 3 records in the window to prevent spurious demotion.
    Returns True if a demotion was triggered.
    """
    mean_variance, count = await compute_rolling_7d(tenant_id, db)
    if count < _MIN_RECORDS_FOR_DEMOTION:
        return False
    if mean_variance <= _SUSTAINED_THRESHOLD:
        return False

    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()
    if tenant is None:
        return False

    current_mode = OperationalMode(tenant.operational_mode)
    target_mode = _DEMOTION_MAP.get(current_mode)
    if target_mode is None:
        return False

    from app.services import mode_service

    await mode_service.demote(
        tenant_id=tenant_id,
        to_mode=target_mode,
        reason=(
            f"Sustained 7-day variance {mean_variance:.3f} exceeds "
            f"threshold {_SUSTAINED_THRESHOLD}"
        ),
        triggered_by=ModeChangeTrigger.AUTO_DEMOTION_VARIANCE,
        user_id=SYSTEM_AGENT_ID,
        db=db,
    )
    log.info(
        "auto_demotion_triggered",
        tenant_id=tenant_id,
        from_mode=current_mode,
        to_mode=target_mode,
        mean_variance=mean_variance,
        record_count=count,
    )
    return True


async def get_summary(
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> ValidationSummary:
    """Aggregate variance metrics over 7, 30, and 90-day windows for the tenant."""
    mean_variance, _ = await compute_rolling_7d(tenant_id, db)
    metrics_7d = await _compute_variance_metrics(tenant_id, _WINDOW_7, db)
    metrics_30d = await _compute_variance_metrics(tenant_id, _WINDOW_30, db)
    metrics_90d = await _compute_variance_metrics(tenant_id, _WINDOW_90, db)
    return ValidationSummary(
        tenant_id=tenant_id,
        window_days=_WINDOW_7,
        metrics=metrics_7d,
        sustained_variance=mean_variance,
        variance_7d=metrics_7d,
        variance_30d=metrics_30d,
        variance_90d=metrics_90d,
    )


async def get_by_class(
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> list[ValidationByClass]:
    """Variance breakdown by workload class over the last 7 days."""
    cutoff = datetime.now(UTC) - timedelta(days=_WINDOW_7)
    result = await db.execute(
        select(
            Workload.workload_class,
            func.avg(ValidationRecord.variance_co2e),
            func.avg(ValidationRecord.variance_cost),
            func.avg(ValidationRecord.variance_latency),
            func.count(),
        )
        .join(Recommendation, Recommendation.id == ValidationRecord.recommendation_id)
        .join(Workload, Workload.id == Recommendation.workload_id)
        .where(
            ValidationRecord.tenant_id == tenant_id,
            ValidationRecord.recorded_at >= cutoff,
        )
        .group_by(Workload.workload_class)
    )
    rows = result.all()
    return [
        ValidationByClass(
            workload_class=row[0],
            metrics=VarianceMetrics(
                mean_co2e=float(row[1]) if row[1] is not None else 0.0,
                mean_cost=float(row[2]) if row[2] is not None else 0.0,
                mean_latency=float(row[3]) if row[3] is not None else 0.0,
                record_count=int(row[4]),
            ),
        )
        for row in rows
    ]


async def get_by_model(
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> list[ValidationByModel]:
    """Variance breakdown by AI model over the last 7 days."""
    cutoff = datetime.now(UTC) - timedelta(days=_WINDOW_7)
    result = await db.execute(
        select(
            Workload.model_id,
            func.avg(ValidationRecord.variance_co2e),
            func.avg(ValidationRecord.variance_cost),
            func.avg(ValidationRecord.variance_latency),
            func.count(),
        )
        .join(Recommendation, Recommendation.id == ValidationRecord.recommendation_id)
        .join(Workload, Workload.id == Recommendation.workload_id)
        .where(
            ValidationRecord.tenant_id == tenant_id,
            ValidationRecord.recorded_at >= cutoff,
        )
        .group_by(Workload.model_id)
    )
    rows = result.all()
    return [
        ValidationByModel(
            model_id=uuid.UUID(str(row[0])),
            metrics=VarianceMetrics(
                mean_co2e=float(row[1]) if row[1] is not None else 0.0,
                mean_cost=float(row[2]) if row[2] is not None else 0.0,
                mean_latency=float(row[3]) if row[3] is not None else 0.0,
                record_count=int(row[4]),
            ),
        )
        for row in rows
    ]


_BUCKET_WIDTH = 0.1


async def get_histogram(
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> list[VarianceHistogramBucket]:
    """Distribution of CO₂e variance values in 0.1-wide buckets."""
    result = await db.execute(
        select(ValidationRecord.variance_co2e).where(
            ValidationRecord.tenant_id == tenant_id,
        )
    )
    values = [row[0] for row in result.all()]
    if not values:
        return []

    counts: dict[int, int] = {}
    for v in values:
        bucket_idx = int(v / _BUCKET_WIDTH)
        if v < 0 and v != bucket_idx * _BUCKET_WIDTH:
            bucket_idx -= 1
        counts[bucket_idx] = counts.get(bucket_idx, 0) + 1

    return [
        VarianceHistogramBucket(
            bucket_start=round(idx * _BUCKET_WIDTH, 10),
            bucket_end=round((idx + 1) * _BUCKET_WIDTH, 10),
            count=count,
        )
        for idx, count in sorted(counts.items())
    ]
