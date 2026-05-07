"""Unit tests for reporting_service — savings arithmetic (METHODOLOGY.md §2)."""
import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.reporting_service import get_shadow_savings


def _make_rec(
    tenant_id: uuid.UUID,
    workload_id: uuid.UUID,
    baseline_cost: float,
    baseline_co2e: float,
    predicted_cost: float,
    predicted_co2e: float,
) -> MagicMock:
    rec = MagicMock()
    rec.tenant_id = tenant_id
    rec.workload_id = workload_id
    rec.predicted_cost_usd = predicted_cost
    rec.predicted_co2e_kg = predicted_co2e
    rec.naive_default_baseline = {
        "baseline_cost_usd": baseline_cost,
        "baseline_co2e_kg": baseline_co2e,
    }
    rec.rank = 1
    rec.generated_at = datetime.now(UTC)
    return rec


def _make_tenant(tenant_id: uuid.UUID) -> MagicMock:
    t = MagicMock()
    t.id = tenant_id
    t.created_at = datetime(2026, 1, 1, tzinfo=UTC)
    return t


@pytest.mark.asyncio
async def test_shadow_savings_arithmetic() -> None:
    """20 recommendations with known baselines — savings must sum correctly."""
    tenant_id = uuid.uuid4()

    # 10 recs class A: baseline_cost=100, predicted_cost=70 → saving=30 each
    # 10 recs class B: baseline_cost=50,  predicted_cost=40 → saving=10 each
    # Total cost savings = 300 + 100 = 400
    recs_a = [
        (
            _make_rec(tenant_id, uuid.uuid4(), 100.0, 1.0, 70.0, 0.6),
            "background_inference",
        )
        for _ in range(10)
    ]
    recs_b = [
        (
            _make_rec(tenant_id, uuid.uuid4(), 50.0, 0.5, 40.0, 0.4),
            "training",
        )
        for _ in range(10)
    ]
    all_recs = recs_a + recs_b

    tenant = _make_tenant(tenant_id)

    db = AsyncMock()

    # First execute → tenant query
    tenant_mock = MagicMock()
    tenant_mock.scalar_one.return_value = tenant

    # Second execute → ModeChange query (no exit from shadow yet)
    mc_mock = MagicMock()
    mc_mock.scalar_one_or_none.return_value = None

    # Third execute → Recommendation + Workload join
    rec_mock = MagicMock()
    rec_mock.all.return_value = all_recs

    db.execute.side_effect = [tenant_mock, mc_mock, rec_mock]

    report = await get_shadow_savings(tenant_id, db)

    assert report.shadow_period_to is None  # still in shadow
    assert report.total_cost_savings_usd == pytest.approx(400.0)
    # carbon: 10*(1.0-0.6) + 10*(0.5-0.4) = 4.0 + 1.0 = 5.0
    assert report.total_carbon_savings_kg == pytest.approx(5.0)
    assert len(report.by_class) == 2

    by_class_map = {b.workload_class: b for b in report.by_class}
    assert by_class_map["background_inference"].cost_savings_usd == pytest.approx(300.0)
    assert by_class_map["background_inference"].carbon_savings_kg == pytest.approx(4.0)
    assert by_class_map["background_inference"].recommendation_count == 10
    assert by_class_map["training"].cost_savings_usd == pytest.approx(100.0)
    assert by_class_map["training"].carbon_savings_kg == pytest.approx(1.0)
    assert by_class_map["training"].recommendation_count == 10


@pytest.mark.asyncio
async def test_shadow_savings_by_class_sums_to_total() -> None:
    """by_class entries must sum to the reported totals."""
    tenant_id = uuid.uuid4()

    recs = [
        (_make_rec(tenant_id, uuid.uuid4(), 80.0 + i, 0.8 + i * 0.01, 60.0, 0.5), "eval_experiment")
        for i in range(20)
    ]

    tenant = _make_tenant(tenant_id)
    db = AsyncMock()

    tenant_mock = MagicMock()
    tenant_mock.scalar_one.return_value = tenant
    mc_mock = MagicMock()
    mc_mock.scalar_one_or_none.return_value = None
    rec_mock = MagicMock()
    rec_mock.all.return_value = recs
    db.execute.side_effect = [tenant_mock, mc_mock, rec_mock]

    report = await get_shadow_savings(tenant_id, db)

    class_total_cost = sum(b.cost_savings_usd for b in report.by_class)
    class_total_carbon = sum(b.carbon_savings_kg for b in report.by_class)
    assert class_total_cost == pytest.approx(report.total_cost_savings_usd)
    assert class_total_carbon == pytest.approx(report.total_carbon_savings_kg)


@pytest.mark.asyncio
async def test_shadow_savings_empty() -> None:
    """No recommendations → zero savings, empty by_class."""
    tenant_id = uuid.uuid4()
    tenant = _make_tenant(tenant_id)
    db = AsyncMock()

    tenant_mock = MagicMock()
    tenant_mock.scalar_one.return_value = tenant
    mc_mock = MagicMock()
    mc_mock.scalar_one_or_none.return_value = None
    rec_mock = MagicMock()
    rec_mock.all.return_value = []
    db.execute.side_effect = [tenant_mock, mc_mock, rec_mock]

    report = await get_shadow_savings(tenant_id, db)
    assert report.total_cost_savings_usd == pytest.approx(0.0)
    assert report.total_carbon_savings_kg == pytest.approx(0.0)
    assert report.by_class == []


@pytest.mark.asyncio
async def test_shadow_savings_shadow_end_set_when_mode_changed() -> None:
    """When tenant has exited shadow, shadow_period_to is populated."""
    tenant_id = uuid.uuid4()
    tenant = _make_tenant(tenant_id)

    shadow_exit_time = datetime(2026, 2, 1, tzinfo=UTC)
    mc = MagicMock()
    mc.created_at = shadow_exit_time

    db = AsyncMock()
    tenant_mock = MagicMock()
    tenant_mock.scalar_one.return_value = tenant
    mc_mock = MagicMock()
    mc_mock.scalar_one_or_none.return_value = mc
    rec_mock = MagicMock()
    rec_mock.all.return_value = []
    db.execute.side_effect = [tenant_mock, mc_mock, rec_mock]

    report = await get_shadow_savings(tenant_id, db)
    assert report.shadow_period_to == shadow_exit_time
