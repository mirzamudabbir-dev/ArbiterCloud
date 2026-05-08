"""Orchestrates workload submission, profiling, and DataRequest issuance."""
import uuid
from datetime import UTC, datetime

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import OperationalMode, WorkloadClass, WorkloadStatus
from app.core.exceptions import ModeViolationError, NotFoundError, TenantIsolationError
from app.models.recommendation import DataRequest, Recommendation
from app.models.tenant import Tenant
from app.models.workload import Workload, WorkloadProfile, WorkloadRun
from app.schemas.workload import RecommendationApplyResponse, WorkloadCreate, WorkloadRunCreate
from app.services.profiler import profile_workload

log = structlog.get_logger()

_DEFAULT_CARBON_GCO2_PER_KWH = 380.0


def _enqueue_optimizer(workload_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    """Fire-and-forget: enqueue optimizer job on Redis. Logs and continues on failure."""
    try:
        import redis
        from rq import Queue

        from app.config import Settings

        settings = Settings()
        conn = redis.Redis.from_url(settings.redis_url)
        q = Queue("optimizer", connection=conn)
        q.enqueue(
            "app.workers.optimizer_worker.optimize_workload_job",
            str(workload_id),
            str(tenant_id),
        )
        log.info("optimizer_job_enqueued", workload_id=workload_id, tenant_id=tenant_id)
    except Exception:
        log.warning("optimizer_enqueue_failed", workload_id=workload_id, tenant_id=tenant_id)


async def submit_workload(
    data: WorkloadCreate,
    tenant: Tenant,
    db: AsyncSession,
    carbon_gco2_per_kwh: float = _DEFAULT_CARBON_GCO2_PER_KWH,
) -> tuple[Workload, WorkloadProfile | DataRequest]:
    """Create a workload, run the profiler, and issue a DataRequest if confidence is too low.

    Returns the workload and either its profile or the DataRequest that blocks it.
    """
    workload = Workload(
        tenant_id=tenant.id,
        name=data.name,
        workload_class=data.workload_class.value,
        model_id=data.model_id,
        framework=data.framework,
        status=WorkloadStatus.ANALYZING.value,
        submitted_config=data.submitted_config,
        sla=data.sla,
        data_location=data.data_location,
        data_size_gb=data.data_size_gb,
        allowed_regions=data.allowed_regions,
        meta=data.meta,
    )
    db.add(workload)
    await db.flush()

    log.info("workload_submitted", workload_id=workload.id, tenant_id=tenant.id)

    profile = await profile_workload(workload, db, carbon_gco2_per_kwh)

    if profile.confidence < tenant.confidence_threshold:
        workload.status = WorkloadStatus.DATA_REQUESTED.value
        data_req = DataRequest(
            tenant_id=tenant.id,
            workload_id=workload.id,
            reason="low_confidence",
            suggested_action="run_calibration",
            blocking_recommendation=True,
        )
        db.add(data_req)
        log.info(
            "data_request_issued",
            workload_id=workload.id,
            confidence=profile.confidence,
            threshold=tenant.confidence_threshold,
        )
        return workload, data_req

    db.add(profile)
    workload.status = WorkloadStatus.READY.value
    log.info(
        "workload_profiled",
        workload_id=workload.id,
        source=profile.source,
        confidence=profile.confidence,
    )
    _enqueue_optimizer(workload.id, tenant.id)
    return workload, profile


async def get_workload(
    workload_id: uuid.UUID,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> Workload:
    result = await db.execute(select(Workload).where(Workload.id == workload_id))
    workload = result.scalar_one_or_none()
    if workload is None:
        raise NotFoundError(f"Workload {workload_id} not found")
    if workload.tenant_id != tenant_id:
        raise TenantIsolationError("Cross-tenant access denied")
    return workload


async def list_workloads(
    tenant_id: uuid.UUID,
    status_filter: WorkloadStatus | None,
    workload_class_filter: WorkloadClass | None,
    page: int,
    page_size: int,
    db: AsyncSession,
) -> tuple[list[Workload], int]:
    from sqlalchemy import func

    base = select(Workload).where(Workload.tenant_id == tenant_id)
    if status_filter is not None:
        base = base.where(Workload.status == status_filter.value)
    if workload_class_filter is not None:
        base = base.where(Workload.workload_class == workload_class_filter.value)

    count_result = await db.execute(select(func.count()).select_from(base.subquery()))
    total: int = count_result.scalar_one()

    items_result = await db.execute(
        base.order_by(Workload.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    return list(items_result.scalars().all()), total


async def cancel_workload(
    workload_id: uuid.UUID,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    workload = await get_workload(workload_id, tenant_id, db)
    if workload.status not in (WorkloadStatus.PENDING.value, WorkloadStatus.ANALYZING.value):
        from app.core.exceptions import CarbonPlatformError
        raise CarbonPlatformError(
            f"Workload {workload_id} cannot be cancelled in status {workload.status}"
        )
    workload.status = WorkloadStatus.FAILED.value
    log.info("workload_cancelled", workload_id=workload_id, tenant_id=tenant_id)


def _enqueue_validation(workload_run_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    """Fire-and-forget: enqueue validation job on Redis. Logs and continues on failure."""
    try:
        import redis
        from rq import Queue

        from app.config import Settings

        settings = Settings()
        conn = redis.Redis.from_url(settings.redis_url)
        q = Queue("validation", connection=conn)
        q.enqueue(
            "app.workers.validation_worker.validate_run_job",
            str(workload_run_id),
            str(tenant_id),
        )
        log.info(
            "validation_job_enqueued",
            workload_run_id=workload_run_id,
            tenant_id=tenant_id,
        )
    except Exception:
        log.warning(
            "validation_enqueue_failed",
            workload_run_id=workload_run_id,
            tenant_id=tenant_id,
        )


async def create_run(
    workload_id: uuid.UUID,
    tenant_id: uuid.UUID,
    data: WorkloadRunCreate,
    db: AsyncSession,
) -> WorkloadRun:
    """Record a completed (or in-progress) run and enqueue validation if finished."""
    workload = await get_workload(workload_id, tenant_id, db)

    run = WorkloadRun(
        tenant_id=tenant_id,
        workload_id=workload.id,
        started_at=data.started_at,
        finished_at=data.finished_at,
        actual_energy_kwh=data.actual_energy_kwh,
        actual_co2e_kg=data.actual_co2e_kg,
        actual_cost_usd=data.actual_cost_usd,
        actual_egress_cost_usd=data.actual_egress_cost_usd,
        actual_latency_ms=data.actual_latency_ms,
        hardware_used=data.hardware_used,
        region=data.region,
    )
    db.add(run)
    await db.flush()

    log.info(
        "workload_run_created",
        workload_run_id=run.id,
        workload_id=workload_id,
        tenant_id=tenant_id,
        finished=data.finished_at is not None,
    )

    if data.finished_at is not None:
        _enqueue_validation(run.id, tenant_id)

    return run


async def apply_recommendation(
    workload_id: uuid.UUID,
    tenant: Tenant,
    db: AsyncSession,
) -> RecommendationApplyResponse:
    """Apply the rank-1 Recommendation for a workload.

    Blocks shadow mode (advisory or above required). Returns 404 if no recommendation exists.
    """
    workload = await get_workload(workload_id, tenant.id, db)

    result = await db.execute(
        select(Recommendation).where(
            Recommendation.workload_id == workload_id,
            Recommendation.rank == 1,
        )
    )
    rec = result.scalar_one_or_none()
    if rec is None:
        raise NotFoundError(f"No active recommendation for workload {workload_id}")

    if tenant.operational_mode == OperationalMode.SHADOW.value:
        raise ModeViolationError("shadow mode: apply is read-only")

    workload.status = WorkloadStatus.RUNNING.value
    applied_at = datetime.now(UTC)

    log.info(
        "recommendation_applied",
        workload_id=workload_id,
        recommendation_id=rec.id,
        tenant_id=tenant.id,
        mode=tenant.operational_mode,
    )

    return RecommendationApplyResponse(
        workload_id=workload.id,
        recommendation_id=rec.id,
        applied_at=applied_at,
        mode=OperationalMode(tenant.operational_mode),
    )


async def get_recommendation_response(
    workload_id: uuid.UUID,
    db: AsyncSession,
) -> Recommendation | DataRequest | None:
    """Return the Recommendation (rank=1) or DataRequest for this workload, or None."""
    rec_result = await db.execute(
        select(Recommendation).where(
            Recommendation.workload_id == workload_id,
            Recommendation.rank == 1,
        )
    )
    rec = rec_result.scalar_one_or_none()
    if rec is not None:
        return rec

    dr_result = await db.execute(
        select(DataRequest).where(DataRequest.workload_id == workload_id)
    )
    return dr_result.scalar_one_or_none()
