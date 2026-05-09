"""Unit tests for unit_economics_service — attribution arithmetic and edge cases."""
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.unit_economics_service import (
    compute_and_persist_attribution,
    create_metric,
    ingest_events,
)


def _make_event(
    metric_id: uuid.UUID,
    value: float,
    occurred_at: datetime,
    workload_run_id: uuid.UUID | None = None,
) -> MagicMock:
    e = MagicMock()
    e.metric_id = metric_id
    e.workload_run_id = workload_run_id
    e.value = value
    e.occurred_at = occurred_at
    return e


def _make_run(actual_cost_usd: float | None, actual_co2e_kg: float | None) -> MagicMock:
    r = MagicMock()
    r.id = uuid.uuid4()
    r.actual_cost_usd = actual_cost_usd
    r.actual_co2e_kg = actual_co2e_kg
    r.started_at = datetime.now(UTC)
    return r


@pytest.mark.asyncio
async def test_compute_attribution_direct_links() -> None:
    """Events with direct workload_run_id links → correct cost_per_unit arithmetic."""
    tenant_id = uuid.uuid4()
    metric_id = uuid.uuid4()

    period_start = datetime(2026, 5, 8, 0, 0, tzinfo=UTC)
    period_end = datetime(2026, 5, 9, 0, 0, tzinfo=UTC)

    run_id_a = uuid.uuid4()
    run_id_b = uuid.uuid4()

    # 3 events: 2 linked to run_a (value 1.0 each), 1 linked to run_b (value 2.0)
    # total_outcome_value = 4.0
    events = [
        _make_event(metric_id, 1.0, period_start + timedelta(hours=1), run_id_a),
        _make_event(metric_id, 1.0, period_start + timedelta(hours=2), run_id_a),
        _make_event(metric_id, 2.0, period_start + timedelta(hours=3), run_id_b),
    ]

    run_a = _make_run(actual_cost_usd=8.0, actual_co2e_kg=0.4)
    run_a.id = run_id_a
    run_b = _make_run(actual_cost_usd=4.0, actual_co2e_kg=0.2)
    run_b.id = run_id_b
    # total_cost = 12.0, cost_per_unit = 12.0 / 4.0 = 3.0

    db = AsyncMock()

    ev_mock = MagicMock()
    ev_mock.scalars.return_value.all.return_value = events

    runs_mock = MagicMock()
    runs_mock.scalars.return_value.all.return_value = [run_a, run_b]

    existing_mock = MagicMock()
    existing_mock.scalar_one_or_none.return_value = None  # no existing attribution

    db.execute.side_effect = [ev_mock, runs_mock, existing_mock]
    db.flush = AsyncMock()

    attribution = await compute_and_persist_attribution(
        metric_id, period_start, period_end, tenant_id, db
    )

    assert attribution is not None
    assert attribution.cost_per_unit == pytest.approx(3.0)
    assert attribution.co2e_per_unit == pytest.approx(0.15)
    assert attribution.workload_count == 2
    assert attribution.total_outcome_value == pytest.approx(4.0)


@pytest.mark.asyncio
async def test_compute_attribution_zero_outcome_returns_none() -> None:
    """Zero total outcome value must not produce a division-by-zero attribution."""
    tenant_id = uuid.uuid4()
    metric_id = uuid.uuid4()
    period_start = datetime(2026, 5, 8, 0, 0, tzinfo=UTC)
    period_end = datetime(2026, 5, 9, 0, 0, tzinfo=UTC)

    events = [_make_event(metric_id, 0.0, period_start + timedelta(hours=1))]

    db = AsyncMock()
    ev_mock = MagicMock()
    ev_mock.scalars.return_value.all.return_value = events
    db.execute.side_effect = [ev_mock]

    result = await compute_and_persist_attribution(
        metric_id, period_start, period_end, tenant_id, db
    )
    assert result is None


@pytest.mark.asyncio
async def test_compute_attribution_no_events_returns_none() -> None:
    """No events in window → None, not an error."""
    tenant_id = uuid.uuid4()
    metric_id = uuid.uuid4()
    period_start = datetime(2026, 5, 8, 0, 0, tzinfo=UTC)
    period_end = datetime(2026, 5, 9, 0, 0, tzinfo=UTC)

    db = AsyncMock()
    ev_mock = MagicMock()
    ev_mock.scalars.return_value.all.return_value = []
    db.execute.side_effect = [ev_mock]

    result = await compute_and_persist_attribution(
        metric_id, period_start, period_end, tenant_id, db
    )
    assert result is None


@pytest.mark.asyncio
async def test_compute_attribution_time_window_fallback() -> None:
    """Orphaned events (no workload_run_id) matched via fallback time-window runs."""
    tenant_id = uuid.uuid4()
    metric_id = uuid.uuid4()
    period_start = datetime(2026, 5, 8, 0, 0, tzinfo=UTC)
    period_end = datetime(2026, 5, 9, 0, 0, tzinfo=UTC)

    events = [
        _make_event(metric_id, 5.0, period_start + timedelta(hours=1)),  # no run_id
    ]
    # total_outcome_value = 5.0

    fallback_run = _make_run(actual_cost_usd=50.0, actual_co2e_kg=2.5)
    # cost_per_unit = 50.0 / 5.0 = 10.0

    db = AsyncMock()

    ev_mock = MagicMock()
    ev_mock.scalars.return_value.all.return_value = events

    fb_mock = MagicMock()
    fb_mock.scalars.return_value.all.return_value = [fallback_run]

    existing_mock = MagicMock()
    existing_mock.scalar_one_or_none.return_value = None

    db.execute.side_effect = [ev_mock, fb_mock, existing_mock]
    db.flush = AsyncMock()

    attribution = await compute_and_persist_attribution(
        metric_id, period_start, period_end, tenant_id, db
    )

    assert attribution is not None
    assert attribution.cost_per_unit == pytest.approx(10.0)
    assert attribution.workload_count == 1


@pytest.mark.asyncio
async def test_create_metric_adds_audit_log() -> None:
    """create_metric should flush and add both the metric and an AuditLog."""
    from app.schemas.unit_economics import BusinessMetricCreate

    tenant_id = uuid.uuid4()
    body = BusinessMetricCreate(name="interactions", unit="interaction", description="")

    db = AsyncMock()
    db.flush = AsyncMock()

    metric = await create_metric(body, tenant_id, db)

    assert db.add.call_count == 2  # metric + audit log
    assert metric.name == "interactions"
    assert metric.tenant_id == tenant_id


@pytest.mark.asyncio
async def test_ingest_events_creates_records() -> None:
    """ingest_events should persist one OutcomeEvent per input."""
    from app.schemas.unit_economics import OutcomeEventCreate

    tenant_id = uuid.uuid4()
    metric_id = uuid.uuid4()
    events = [
        OutcomeEventCreate(metric_id=metric_id, value=1.0, occurred_at=datetime.now(UTC)),
        OutcomeEventCreate(metric_id=metric_id, value=2.0, occurred_at=datetime.now(UTC)),
    ]

    db = AsyncMock()
    db.flush = AsyncMock()

    records = await ingest_events(events, tenant_id, db)

    assert len(records) == 2
    assert db.add.call_count == 2
    assert all(r.tenant_id == tenant_id for r in records)
