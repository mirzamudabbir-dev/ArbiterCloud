"""RQ worker entry point for validation jobs — triggered on WorkloadRun completion."""
import asyncio
import uuid

import structlog

from app.db.session import get_session

log = structlog.get_logger()


def validate_run_job(workload_run_id_str: str, tenant_id_str: str) -> None:
    """RQ job function — bridges sync RQ context into the async validation service."""
    asyncio.run(_run(uuid.UUID(workload_run_id_str), uuid.UUID(tenant_id_str)))


async def _run(workload_run_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    log.info("validation_worker_start", workload_run_id=workload_run_id, tenant_id=tenant_id)
    try:
        async with get_session(tenant_id=tenant_id) as db:
            from sqlalchemy import select

            from app.models.workload import WorkloadRun
            from app.services.validation_service import (
                check_and_demote_if_needed,
                record_validation,
            )

            result = await db.execute(
                select(WorkloadRun).where(WorkloadRun.id == workload_run_id)
            )
            run = result.scalar_one_or_none()
            if run is None:
                log.warning(
                    "validation_worker_run_not_found",
                    workload_run_id=workload_run_id,
                )
                return

            vr = await record_validation(run, db)
            if vr is not None:
                await check_and_demote_if_needed(tenant_id, db)
    except Exception:
        log.exception(
            "validation_worker_error",
            workload_run_id=workload_run_id,
            tenant_id=tenant_id,
        )
