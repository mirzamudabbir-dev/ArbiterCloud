"""RQ worker entry point for calibration jobs — triggered on CalibrationJob creation."""
import asyncio
import uuid

import structlog

from app.db.session import get_session

log = structlog.get_logger()


def run_calibration_job(job_id_str: str, tenant_id_str: str) -> None:
    """RQ job function — bridges sync RQ context into the async calibration service."""
    asyncio.run(_run(uuid.UUID(job_id_str), uuid.UUID(tenant_id_str)))


async def _run(job_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    log.info("calibration_worker_start", job_id=job_id, tenant_id=tenant_id)
    try:
        async with get_session(tenant_id=tenant_id) as db:
            from app.services.calibration_service import run_calibration

            profile = await run_calibration(job_id, tenant_id, db)
            if profile is None:
                log.info("calibration_worker_no_profile", job_id=job_id)
    except Exception:
        log.exception("calibration_worker_error", job_id=job_id, tenant_id=tenant_id)
