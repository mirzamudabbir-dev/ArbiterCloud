"""Unit tests for validation_service — compute_variance, record_validation, demotion logic."""
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.validation_service import (
    check_and_demote_if_needed,
    compute_rolling_30d,
    compute_rolling_90d,
    compute_variance,
    record_validation,
)

# ---------------------------------------------------------------------------
# compute_variance
# ---------------------------------------------------------------------------

def test_compute_variance_over_prediction() -> None:
    assert compute_variance(1.2, 1.0) == pytest.approx(0.2)


def test_compute_variance_under_prediction() -> None:
    assert compute_variance(0.8, 1.0) == pytest.approx(-0.2)


def test_compute_variance_exact_match() -> None:
    assert compute_variance(1.0, 1.0) == pytest.approx(0.0)


def test_compute_variance_zero_predicted() -> None:
    # Guard: predicted=0 should not raise; return 0.0
    assert compute_variance(5.0, 0.0) == 0.0


def test_compute_variance_large_over_run() -> None:
    # 50% over budget
    assert compute_variance(1.5, 1.0) == pytest.approx(0.5)


# ---------------------------------------------------------------------------
# record_validation — skip conditions
# ---------------------------------------------------------------------------

def _run(
    co2e: float | None = 0.5,
    cost: float | None = 10.0,
    latency: float | None = 3600.0,
) -> MagicMock:
    r = MagicMock()
    r.id = uuid.uuid4()
    r.tenant_id = uuid.uuid4()
    r.workload_id = uuid.uuid4()
    r.actual_co2e_kg = co2e
    r.actual_cost_usd = cost
    r.actual_latency_ms = latency
    return r


@pytest.mark.asyncio
async def test_record_validation_skips_missing_co2e() -> None:
    db = AsyncMock()
    result = await record_validation(_run(co2e=None), db)
    assert result is None
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_record_validation_skips_missing_cost() -> None:
    db = AsyncMock()
    result = await record_validation(_run(cost=None), db)
    assert result is None
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_record_validation_skips_no_recommendation() -> None:
    db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    db.execute.return_value = mock_result

    result = await record_validation(_run(), db)
    assert result is None
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_record_validation_computes_correct_variance() -> None:
    rec = MagicMock()
    rec.id = uuid.uuid4()
    rec.predicted_co2e_kg = 0.4
    rec.predicted_cost_usd = 8.0
    rec.predicted_latency_ms = 3000.0

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = rec
    db = AsyncMock()
    db.execute.return_value = mock_result

    run = _run(co2e=0.5, cost=10.0, latency=3600.0)
    vr = await record_validation(run, db)

    assert vr is not None
    # (0.5 - 0.4) / 0.4 = 0.25
    assert vr.variance_co2e == pytest.approx(0.25)
    # (10 - 8) / 8 = 0.25
    assert vr.variance_cost == pytest.approx(0.25)
    # (3600 - 3000) / 3000 = 0.2
    assert vr.variance_latency == pytest.approx(0.2)
    assert vr.tenant_id == run.tenant_id
    db.add.assert_called_once_with(vr)


@pytest.mark.asyncio
async def test_record_validation_latency_none_defaults_to_zero() -> None:
    rec = MagicMock()
    rec.id = uuid.uuid4()
    rec.predicted_co2e_kg = 0.4
    rec.predicted_cost_usd = 8.0
    rec.predicted_latency_ms = 3000.0

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = rec
    db = AsyncMock()
    db.execute.return_value = mock_result

    vr = await record_validation(_run(latency=None), db)
    assert vr is not None
    assert vr.variance_latency == 0.0


# ---------------------------------------------------------------------------
# compute_rolling_30d / compute_rolling_90d
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_compute_rolling_30d_delegates_to_compute_rolling() -> None:
    db = AsyncMock()
    with patch(
        "app.services.validation_service.compute_rolling",
        new_callable=AsyncMock,
        return_value=(0.12, 15),
    ) as mock_rolling:
        result = await compute_rolling_30d(uuid.uuid4(), db)
    assert result == (0.12, 15)
    mock_rolling.assert_called_once()
    assert mock_rolling.call_args.args[0] == 30


@pytest.mark.asyncio
async def test_compute_rolling_90d_delegates_to_compute_rolling() -> None:
    db = AsyncMock()
    with patch(
        "app.services.validation_service.compute_rolling",
        new_callable=AsyncMock,
        return_value=(0.08, 45),
    ) as mock_rolling:
        result = await compute_rolling_90d(uuid.uuid4(), db)
    assert result == (0.08, 45)
    mock_rolling.assert_called_once()
    assert mock_rolling.call_args.args[0] == 90


# ---------------------------------------------------------------------------
# check_and_demote_if_needed
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_check_and_demote_too_few_records() -> None:
    db = AsyncMock()
    with patch(
        "app.services.validation_service.compute_rolling_7d",
        return_value=(0.9, 2),  # high variance but only 2 records
    ):
        demoted = await check_and_demote_if_needed(uuid.uuid4(), db)
    assert demoted is False


@pytest.mark.asyncio
async def test_check_and_demote_below_threshold() -> None:
    db = AsyncMock()
    with patch(
        "app.services.validation_service.compute_rolling_7d",
        return_value=(0.10, 10),  # 10% — well below 25%
    ):
        demoted = await check_and_demote_if_needed(uuid.uuid4(), db)
    assert demoted is False


@pytest.mark.asyncio
async def test_check_and_demote_triggers_demotion() -> None:
    from app.core.enums import ModeChangeTrigger, OperationalMode
    from app.models.mode_change import ModeChange
    from app.models.tenant import Tenant

    tenant = MagicMock(spec=Tenant)
    tenant.operational_mode = OperationalMode.AUTONOMOUS

    mock_tenant_result = MagicMock()
    mock_tenant_result.scalar_one_or_none.return_value = tenant

    db = AsyncMock()
    db.execute.return_value = mock_tenant_result

    mock_change = MagicMock(spec=ModeChange)

    with patch(
        "app.services.validation_service.compute_rolling_7d",
        return_value=(0.35, 5),  # 35% > 25%, enough records
    ), patch(
        "app.services.mode_service.demote",
        new_callable=AsyncMock,
        return_value=mock_change,
    ) as mock_demote:
        demoted = await check_and_demote_if_needed(uuid.uuid4(), db)

    assert demoted is True
    mock_demote.assert_called_once()
    call_kwargs = mock_demote.call_args.kwargs
    assert call_kwargs["to_mode"] == OperationalMode.GATED
    assert call_kwargs["triggered_by"] == ModeChangeTrigger.AUTO_DEMOTION_VARIANCE
    from app.core.constants import SYSTEM_AGENT_ID
    assert call_kwargs["user_id"] == SYSTEM_AGENT_ID


@pytest.mark.asyncio
async def test_check_and_demote_shadow_mode_noop() -> None:
    """Tenant already at shadow — cannot demote further."""
    from app.core.enums import OperationalMode
    from app.models.tenant import Tenant

    tenant = MagicMock(spec=Tenant)
    tenant.operational_mode = OperationalMode.SHADOW

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = tenant
    db = AsyncMock()
    db.execute.return_value = mock_result

    with patch(
        "app.services.validation_service.compute_rolling_7d",
        return_value=(0.50, 10),
    ):
        demoted = await check_and_demote_if_needed(uuid.uuid4(), db)
    assert demoted is False
