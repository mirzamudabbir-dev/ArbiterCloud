"""Unit tests for calibration service — mock DB, no network."""
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.enums import CalibrationStatus
from app.models.calibration import CalibrationJob
from app.models.catalog import AIModel, Hardware
from app.models.workload import WorkloadRun
from app.services.calibration_service import _confidence_floor, run_calibration

_TENANT = uuid.uuid4()
_MODEL_ID = uuid.uuid4()
_HW_ID = uuid.uuid4()
_JOB_ID = uuid.uuid4()
_NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _job() -> CalibrationJob:
    j = MagicMock(spec=CalibrationJob)
    j.id = _JOB_ID
    j.tenant_id = _TENANT
    j.model_id = _MODEL_ID
    j.hardware_id = _HW_ID
    j.status = CalibrationStatus.QUEUED
    return j


def _hw(tdp: int = 400, flops: float = 312.0) -> Hardware:
    h = MagicMock(spec=Hardware)
    h.id = _HW_ID
    h.vendor = "NVIDIA"
    h.model = "A100-SXM4-40GB"
    h.tdp_watts = tdp
    h.flops_fp16 = flops
    return h


def _model() -> AIModel:
    m = MagicMock(spec=AIModel)
    m.id = _MODEL_ID
    m.default_precision = "fp16"
    return m


def _run(energy_kwh: float, duration_h: float = 1.0) -> WorkloadRun:
    r = MagicMock(spec=WorkloadRun)
    r.started_at = _NOW
    r.finished_at = _NOW + timedelta(hours=duration_h)
    r.actual_energy_kwh = energy_kwh
    return r


def _make_db(
    job: CalibrationJob,
    hw: Hardware | None,
    model: AIModel | None,
    runs: list,  # type: ignore[type-arg]
) -> AsyncMock:
    db = AsyncMock()
    call_count = 0

    async def execute_side_effect(stmt):  # type: ignore[no-untyped-def]
        nonlocal call_count
        call_count += 1
        result = MagicMock()
        if call_count == 1:
            result.scalar_one_or_none.return_value = job
        elif call_count == 2:
            result.scalar_one_or_none.return_value = hw
        elif call_count == 3:
            result.scalar_one_or_none.return_value = model
        elif call_count == 4:
            result.scalars.return_value.all.return_value = runs
        elif call_count == 5:
            result.scalar_one_or_none.return_value = None  # no existing profile
        return result

    db.execute.side_effect = execute_side_effect
    db.flush = AsyncMock()
    return db


# ── _confidence_floor ──────────────────────────────────────────────────────────

def test_confidence_floor_thresholds() -> None:
    assert _confidence_floor(3) == pytest.approx(0.55)
    assert _confidence_floor(5) == pytest.approx(0.65)
    assert _confidence_floor(10) == pytest.approx(0.75)
    assert _confidence_floor(20) == pytest.approx(0.85)
    assert _confidence_floor(50) == pytest.approx(0.85)


# ── run_calibration ────────────────────────────────────────────────────────────

async def test_calibration_creates_profile_from_runs() -> None:
    job = _job()
    hw = _hw(tdp=400)
    model = _model()
    # 5 runs at 0.8 utilization each: energy = 400 * 0.8 * 1.0 / 1000 = 0.32 kWh
    runs = [_run(energy_kwh=0.32) for _ in range(5)]
    db = _make_db(job, hw, model, runs)

    profile = await run_calibration(_JOB_ID, _TENANT, db)

    assert profile is not None
    assert profile.avg_utilization == pytest.approx(0.8)
    assert profile.confidence_floor == pytest.approx(0.65)
    assert profile.source == "calibration"
    assert job.status == CalibrationStatus.COMPLETED
    assert job.result_profile_id == profile.id


async def test_calibration_fails_when_insufficient_runs() -> None:
    job = _job()
    hw = _hw()
    model = _model()
    runs = [_run(energy_kwh=0.32), _run(energy_kwh=0.32)]  # only 2
    db = _make_db(job, hw, model, runs)

    profile = await run_calibration(_JOB_ID, _TENANT, db)

    assert profile is None
    assert job.status == CalibrationStatus.FAILED


async def test_calibration_returns_none_when_job_missing() -> None:
    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    db.execute.return_value = result

    profile = await run_calibration(_JOB_ID, _TENANT, db)

    assert profile is None


async def test_calibration_higher_confidence_with_more_runs() -> None:
    job = _job()
    hw = _hw(tdp=400)
    model = _model()
    runs = [_run(energy_kwh=0.32) for _ in range(20)]
    db = _make_db(job, hw, model, runs)

    profile = await run_calibration(_JOB_ID, _TENANT, db)

    assert profile is not None
    assert profile.confidence_floor == pytest.approx(0.85)


async def test_calibration_clamps_utilization_at_1() -> None:
    job = _job()
    hw = _hw(tdp=100)  # low TDP
    model = _model()
    # energy > max possible → clamps to 1.0
    runs = [_run(energy_kwh=999.0) for _ in range(5)]
    db = _make_db(job, hw, model, runs)

    profile = await run_calibration(_JOB_ID, _TENANT, db)

    assert profile is not None
    assert profile.avg_utilization == pytest.approx(1.0)
