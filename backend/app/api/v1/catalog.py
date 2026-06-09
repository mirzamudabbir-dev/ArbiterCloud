import uuid

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import CalibrationStatus
from app.deps import CurrentUser, get_current_user, get_db, get_unscoped_db
from app.models.calibration import CalibrationJob
from app.models.catalog import AIModel, EfficiencyProfile, Hardware
from app.schemas.catalog import (
    AIModelRead,
    CalibrationJobCreate,
    CalibrationJobRead,
    EfficiencyProfileRead,
    HardwareRead,
)

log = structlog.get_logger()


def _enqueue_calibration(job_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    try:
        import redis
        from rq import Queue

        from app.config import Settings

        conn = redis.Redis.from_url(Settings().redis_url)
        q = Queue("calibration", connection=conn)
        q.enqueue(
            "app.workers.calibration_worker.run_calibration_job",
            str(job_id),
            str(tenant_id),
        )
        log.info("calibration_job_enqueued", job_id=job_id, tenant_id=tenant_id)
    except Exception:
        log.warning("calibration_enqueue_failed", job_id=job_id, tenant_id=tenant_id)

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("/models", response_model=list[AIModelRead])
async def list_models(
    _: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_unscoped_db),
) -> list[AIModel]:
    result = await db.execute(select(AIModel))
    return list(result.scalars().all())


@router.get("/hardware", response_model=list[HardwareRead])
async def list_hardware(
    _: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_unscoped_db),
) -> list[Hardware]:
    result = await db.execute(select(Hardware))
    return list(result.scalars().all())


@router.get("/profiles", response_model=list[EfficiencyProfileRead])
async def list_profiles(
    _: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_unscoped_db),
    model_id: uuid.UUID | None = None,
    hardware_id: uuid.UUID | None = None,
) -> list[EfficiencyProfile]:
    stmt = select(EfficiencyProfile)
    if model_id is not None:
        stmt = stmt.where(EfficiencyProfile.model_id == model_id)
    if hardware_id is not None:
        stmt = stmt.where(EfficiencyProfile.hardware_id == hardware_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.post(
    "/calibration-jobs",
    response_model=CalibrationJobRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_calibration_job(
    body: CalibrationJobCreate,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CalibrationJob:
    job = CalibrationJob(
        model_id=body.model_id,
        hardware_id=body.hardware_id,
        tenant_id=user.tenant_id,
        status=CalibrationStatus.QUEUED,
    )
    db.add(job)
    await db.flush()
    _enqueue_calibration(job.id, user.tenant_id)
    return job


@router.get("/calibration-jobs/{job_id}", response_model=CalibrationJobRead)
async def get_calibration_job(
    job_id: uuid.UUID,
    _: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CalibrationJob:
    result = await db.execute(select(CalibrationJob).where(CalibrationJob.id == job_id))
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CalibrationJob not found",
        )
    return job
