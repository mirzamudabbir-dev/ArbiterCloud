"""Build an EfficiencyProfile from accumulated WorkloadRun actuals (§5.1 calibration tier)."""
import uuid
from datetime import UTC, datetime

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import CalibrationStatus
from app.models.calibration import CalibrationJob
from app.models.catalog import AIModel, EfficiencyProfile, Hardware
from app.models.workload import Workload, WorkloadRun

log = structlog.get_logger()

_MIN_RUNS = 3


def _confidence_floor(n: int) -> float:
    if n >= 20:
        return 0.85
    if n >= 10:
        return 0.75
    if n >= 5:
        return 0.65
    return 0.55  # _MIN_RUNS threshold guarantees n >= 3


async def run_calibration(
    job_id: uuid.UUID,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> EfficiencyProfile | None:
    """Aggregate actuals for a CalibrationJob → upsert EfficiencyProfile.

    Returns the profile on success, None when there aren't enough completed runs.
    Updates CalibrationJob.status either way.
    """
    job_result = await db.execute(
        select(CalibrationJob).where(
            CalibrationJob.id == job_id,
            CalibrationJob.tenant_id == tenant_id,
        )
    )
    job = job_result.scalar_one_or_none()
    if job is None:
        log.warning("calibration_job_not_found", job_id=job_id, tenant_id=tenant_id)
        return None

    job.status = CalibrationStatus.RUNNING

    hw_result = await db.execute(
        select(Hardware).where(Hardware.id == job.hardware_id)
    )
    hw = hw_result.scalar_one_or_none()
    if hw is None:
        job.status = CalibrationStatus.FAILED
        log.warning("calibration_hardware_not_found", hardware_id=job.hardware_id)
        return None

    model_result = await db.execute(
        select(AIModel).where(AIModel.id == job.model_id)
    )
    model = model_result.scalar_one_or_none()
    if model is None:
        job.status = CalibrationStatus.FAILED
        log.warning("calibration_model_not_found", model_id=job.model_id)
        return None

    hardware_label = f"{hw.vendor} {hw.model}"
    runs_result = await db.execute(
        select(WorkloadRun)
        .join(Workload, WorkloadRun.workload_id == Workload.id)
        .where(
            WorkloadRun.tenant_id == tenant_id,
            Workload.model_id == job.model_id,
            WorkloadRun.hardware_used == hardware_label,
            WorkloadRun.actual_energy_kwh.is_not(None),
            WorkloadRun.finished_at.is_not(None),
        )
    )
    runs = list(runs_result.scalars().all())

    if len(runs) < _MIN_RUNS:
        log.info(
            "calibration_insufficient_runs",
            job_id=job_id,
            n=len(runs),
            required=_MIN_RUNS,
        )
        job.status = CalibrationStatus.FAILED
        return None

    utilizations: list[float] = []
    for run in runs:
        if run.finished_at is None:
            continue
        duration_h = (run.finished_at - run.started_at).total_seconds() / 3600.0
        if duration_h <= 0:
            continue
        max_kwh = hw.tdp_watts * duration_h / 1000.0
        if max_kwh > 0 and run.actual_energy_kwh is not None:
            utilizations.append(min(1.0, run.actual_energy_kwh / max_kwh))

    if not utilizations:
        job.status = CalibrationStatus.FAILED
        log.warning("calibration_no_valid_utilization", job_id=job_id)
        return None

    avg_util = sum(utilizations) / len(utilizations)
    n = len(utilizations)
    floor = _confidence_floor(n)
    flops_per_watt = (hw.flops_fp16 * 1e12 * avg_util) / hw.tdp_watts
    now = datetime.now(UTC)

    # Upsert: update existing calibration profile or create a new one.
    existing_result = await db.execute(
        select(EfficiencyProfile).where(
            EfficiencyProfile.model_id == job.model_id,
            EfficiencyProfile.hardware_id == job.hardware_id,
            EfficiencyProfile.source == "calibration",
        )
    )
    profile = existing_result.scalar_one_or_none()

    if profile is None:
        profile = EfficiencyProfile(
            model_id=job.model_id,
            hardware_id=job.hardware_id,
            precision=model.default_precision,
            throughput_per_sec=0.0,
            avg_utilization=avg_util,
            flops_per_watt=flops_per_watt,
            confidence_floor=floor,
            source="calibration",
            source_url=None,
            measured_at=now,
            last_validated_at=now,
        )
        db.add(profile)
    else:
        profile.avg_utilization = avg_util
        profile.flops_per_watt = flops_per_watt
        profile.confidence_floor = floor
        profile.last_validated_at = now

    await db.flush()
    job.status = CalibrationStatus.COMPLETED
    job.result_profile_id = profile.id

    log.info(
        "calibration_complete",
        job_id=job_id,
        n=n,
        avg_utilization=avg_util,
        confidence_floor=floor,
        profile_id=profile.id,
    )
    return profile
