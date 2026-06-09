"""Unit tests for workload profiler — mock DB + mock similarity, no network."""
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.enums import ProfileSource
from app.models.catalog import EfficiencyProfile, Hardware
from app.models.workload import Workload
from app.services.profiler import profile_workload

_TENANT_ID = uuid.uuid4()
_MODEL_ID = uuid.uuid4()
_HW_ID = uuid.uuid4()
_CARBON = 380.0  # gCO2/kWh


def _workload(
    submitted_config: dict[str, object] | None = None,
    workload_class: str = "background_inference",
) -> Workload:
    w = MagicMock(spec=Workload)
    w.id = uuid.uuid4()
    w.tenant_id = _TENANT_ID
    w.model_id = _MODEL_ID
    w.data_size_gb = 10.0
    w.data_location = "us-east-1"
    w.workload_class = workload_class
    w.submitted_config = (
        {"hardware_id": str(_HW_ID)} if submitted_config is None else submitted_config
    )
    return w


def _hardware(tdp: int = 400) -> Hardware:
    h = MagicMock(spec=Hardware)
    h.tdp_watts = tdp
    return h


def _catalog_profile(confidence_floor: float = 0.75, avg_util: float = 0.8) -> EfficiencyProfile:
    p = MagicMock(spec=EfficiencyProfile)
    p.id = uuid.uuid4()
    p.confidence_floor = confidence_floor
    p.avg_utilization = avg_util
    return p


def _mock_db_hardware(hw: Hardware | None) -> AsyncMock:
    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = hw
    db.execute.return_value = result
    return db


async def test_telemetry_tier_uses_actual_kwh() -> None:
    w = _workload({"hardware_id": str(_HW_ID), "telemetry_kwh": 2.5})
    db = _mock_db_hardware(None)

    with patch("app.services.profiler.find_nearest_profile") as mock_sim:
        result = await profile_workload(w, db, _CARBON)

    mock_sim.assert_not_called()
    assert result.estimated_energy_kwh == pytest.approx(2.5)
    assert result.source == ProfileSource.TELEMETRY.value
    assert result.confidence == pytest.approx(0.9)


async def test_model_estimate_tier_on_exact_catalog_match() -> None:
    w = _workload({"hardware_id": str(_HW_ID), "estimated_duration_hours": 1.0})
    hw = _hardware(tdp=400)
    catalog_p = _catalog_profile(confidence_floor=0.75, avg_util=0.8)
    db = _mock_db_hardware(hw)

    mock_ret = AsyncMock(return_value=(catalog_p, 0.0))
    with patch("app.services.profiler.find_nearest_profile", new=mock_ret):
        result = await profile_workload(w, db, _CARBON)

    assert result.source == ProfileSource.MODEL_ESTIMATE.value
    assert result.confidence == pytest.approx(0.75)
    expected_kwh = (400 * 0.8 * 1.0) / 1000
    assert result.estimated_energy_kwh == pytest.approx(expected_kwh)
    assert result.similarity_neighbor_id is None


async def test_similarity_estimate_tier_on_neighbor_match() -> None:
    w = _workload({"hardware_id": str(_HW_ID), "estimated_duration_hours": 2.0})
    hw = _hardware(tdp=400)
    catalog_p = _catalog_profile(confidence_floor=0.7, avg_util=0.75)
    delta = 0.2
    db = _mock_db_hardware(hw)

    mock_ret = AsyncMock(return_value=(catalog_p, delta))
    with patch("app.services.profiler.find_nearest_profile", new=mock_ret):
        result = await profile_workload(w, db, _CARBON)

    assert result.source == ProfileSource.SIMILARITY_ESTIMATE.value
    assert result.confidence == pytest.approx(max(0.4, 0.6 - delta))
    assert result.similarity_neighbor_id == catalog_p.id


async def test_similarity_confidence_clamped_at_floor() -> None:
    """delta=0.49 → 0.6-0.49=0.11, clamped to 0.4."""
    w = _workload({"hardware_id": str(_HW_ID)})
    hw = _hardware()
    catalog_p = _catalog_profile(avg_util=0.7)
    db = _mock_db_hardware(hw)

    mock_ret = AsyncMock(return_value=(catalog_p, 0.49))
    with patch("app.services.profiler.find_nearest_profile", new=mock_ret):
        result = await profile_workload(w, db, _CARBON)

    assert result.source == ProfileSource.SIMILARITY_ESTIMATE.value
    assert result.confidence >= 0.4


async def test_fallback_tier_when_no_catalog_profile() -> None:
    w = _workload({"hardware_id": str(_HW_ID), "estimated_duration_hours": 1.0})
    hw = _hardware(tdp=400)
    db = _mock_db_hardware(hw)

    mock_ret = AsyncMock(return_value=(None, 0.5))
    with patch("app.services.profiler.find_nearest_profile", new=mock_ret):
        result = await profile_workload(w, db, _CARBON)

    assert result.source == ProfileSource.FALLBACK.value
    assert 0.2 <= result.confidence <= 0.4


async def test_fallback_tier_when_no_hardware_id() -> None:
    w = _workload({})  # no hardware_id in submitted_config
    db = AsyncMock()

    with patch("app.services.profiler.find_nearest_profile") as mock_sim:
        result = await profile_workload(w, db, _CARBON)

    mock_sim.assert_not_called()
    assert result.source == ProfileSource.FALLBACK.value
    assert result.confidence <= 0.3


async def test_co2e_computed_from_energy_and_carbon_intensity() -> None:
    w = _workload({"hardware_id": str(_HW_ID), "telemetry_kwh": 1.0})
    db = _mock_db_hardware(None)

    with patch("app.services.profiler.find_nearest_profile"):
        result = await profile_workload(w, db, _CARBON)

    expected_co2e = 1.0 * _CARBON / 1000.0
    assert result.estimated_co2e_kg == pytest.approx(expected_co2e)


async def test_egress_zero_for_same_region() -> None:
    w = _workload({"hardware_id": str(_HW_ID), "telemetry_kwh": 1.0, "region": "us-east-1"})
    w.data_size_gb = 50.0
    w.data_location = "us-east-1"
    db = _mock_db_hardware(None)

    with patch("app.services.profiler.find_nearest_profile"):
        result = await profile_workload(w, db, _CARBON)

    assert result.estimated_egress_cost_usd == pytest.approx(0.0)


async def test_egress_nonzero_for_cross_region() -> None:
    w = _workload({"hardware_id": str(_HW_ID), "telemetry_kwh": 1.0, "region": "eu-north-1"})
    w.data_size_gb = 50.0
    w.data_location = "us-east-1"
    db = _mock_db_hardware(None)

    with patch("app.services.profiler.find_nearest_profile"):
        result = await profile_workload(w, db, _CARBON)

    assert result.estimated_egress_cost_usd == pytest.approx(50.0 * 0.09)


async def test_fallback_utilization_uses_workload_class() -> None:
    hw = _hardware(tdp=400)
    db = _mock_db_hardware(hw)

    _cfg = {"hardware_id": str(_HW_ID), "estimated_duration_hours": 1.0}
    mock_ret = AsyncMock(return_value=(None, 0.5))
    with patch("app.services.profiler.find_nearest_profile", new=mock_ret):
        training = _workload(_cfg, workload_class="training")
        r_train = await profile_workload(training, db, _CARBON)

        inference = _workload(_cfg, workload_class="background_inference")
        r_inf = await profile_workload(inference, db, _CARBON)

        unknown = _workload(_cfg, workload_class="unknown_class")
        r_unk = await profile_workload(unknown, db, _CARBON)

    assert r_train.estimated_energy_kwh == pytest.approx((400 * 0.88 * 1.0) / 1000)
    assert r_inf.estimated_energy_kwh == pytest.approx((400 * 0.60 * 1.0) / 1000)
    assert r_unk.estimated_energy_kwh == pytest.approx((400 * 0.70 * 1.0) / 1000)


async def test_profile_has_correct_tenant_and_workload_ids() -> None:
    w = _workload({"hardware_id": str(_HW_ID), "telemetry_kwh": 1.0})
    db = _mock_db_hardware(None)

    with patch("app.services.profiler.find_nearest_profile"):
        result = await profile_workload(w, db, _CARBON)

    assert result.tenant_id == _TENANT_ID
    assert result.workload_id == w.id
