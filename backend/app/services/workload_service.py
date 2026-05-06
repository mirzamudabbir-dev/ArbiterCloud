"""Orchestrates workload submission, profiling, and DataRequest issuance."""
import uuid

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import WorkloadClass, WorkloadStatus
from app.core.exceptions import NotFoundError, TenantIsolationError
from app.models.recommendation import DataRequest, Recommendation
from app.models.tenant import Tenant
from app.models.workload import Workload, WorkloadProfile
from app.schemas.workload import WorkloadCreate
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
) -> list[Workload]:
    query = select(Workload).where(Workload.tenant_id == tenant_id)
    if status_filter is not None:
        query = query.where(Workload.status == status_filter.value)
    if workload_class_filter is not None:
        query = query.where(Workload.workload_class == workload_class_filter.value)
    query = query.order_by(Workload.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    return list(result.scalars().all())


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
