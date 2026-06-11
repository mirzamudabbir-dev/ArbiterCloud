"""Unit tests for the hardware-equivalence path inside brute_force_solve (§IND-6)."""
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.adapters.hardware.base import HardwareUnit
from app.adapters.hardware.registry import HardwareRegistry
from app.models.carbon import Region
from app.models.catalog import Hardware
from app.models.workload import Workload
from app.services.optimizer.equivalence import (
    CONFIDENCE_CLOSE_MATCH,
    CONFIDENCE_NO_CURRENT_HARDWARE,
    CONFIDENCE_SUBSTITUTE,
)
from app.services.optimizer.scoring import ObjectiveWeights
from app.services.optimizer.solvers.brute_force import brute_force_solve

_REGION_CODE = "us-east-1"


def _hardware(
    hw_id: uuid.UUID, vendor: str, model: str, flops_class: str, memory_gb: int
) -> MagicMock:
    h = MagicMock(spec=Hardware)
    h.id = hw_id
    h.vendor = vendor
    h.model = model
    h.tdp_watts = 350
    h.flops_class = flops_class
    h.memory_gb = memory_gb
    return h


def _region(code: str = _REGION_CODE) -> MagicMock:
    r = MagicMock(spec=Region)
    r.code = code
    r.avg_gco2_per_kwh = 380.0
    r.egress_cost_per_gb = {}
    return r


def _workload(model_id: uuid.UUID, hardware_id: object | None) -> MagicMock:
    w = MagicMock(spec=Workload)
    w.id = uuid.uuid4()
    w.model_id = model_id
    submitted_config: dict[str, object] = {"estimated_duration_hours": 1.0}
    if hardware_id is not None:
        submitted_config["hardware_id"] = hardware_id
    w.submitted_config = submitted_config
    w.data_location = _REGION_CODE
    w.data_size_gb = 1.0
    w.allowed_regions = [_REGION_CODE]
    w.sla = {}
    w.workload_class = "background_inference"
    return w


def _mock_db(
    all_hardware: list[Hardware],
    all_regions: list[Region],
    db_get_return: Hardware | None = None,
) -> AsyncMock:
    db = AsyncMock()
    hw_result = MagicMock()
    hw_result.scalars.return_value.all.return_value = all_hardware
    region_result = MagicMock()
    region_result.scalars.return_value.all.return_value = all_regions
    db.execute.side_effect = [hw_result, region_result]
    db.get = AsyncMock(return_value=db_get_return)
    return db


_WEIGHTS = ObjectiveWeights(cost=0.4, carbon=0.3, egress=0.2, locality=0.1)


async def test_close_match_candidate_gets_close_match_confidence() -> None:
    current_id = uuid.uuid4()
    candidate_id = uuid.uuid4()
    current = _hardware(current_id, "nvidia", "RTX-4090-24GB", "mid", 24)
    candidate = _hardware(candidate_id, "nvidia", "RTX-3090-24GB", "mid", 24)

    workload = _workload(uuid.uuid4(), str(current_id))
    db = _mock_db([current, candidate], [_region()])

    candidates = await brute_force_solve(
        workload, db, _WEIGHTS, registry=None, is_unidentified=True
    )

    by_id = {c.hardware_id: c for c in candidates}
    assert by_id[candidate_id].confidence == CONFIDENCE_CLOSE_MATCH
    assert by_id[candidate_id].profile_source == "hardware_equivalence"
    # current hardware itself is also a close match to itself
    assert by_id[current_id].confidence == CONFIDENCE_CLOSE_MATCH


async def test_different_flops_class_or_memory_tier_gets_substitute_confidence() -> None:
    current_id = uuid.uuid4()
    diff_class_id = uuid.uuid4()
    diff_memory_id = uuid.uuid4()
    current = _hardware(current_id, "nvidia", "RTX-4090-24GB", "mid", 24)
    diff_class = _hardware(diff_class_id, "nvidia", "A100-SXM4-80GB", "high", 80)
    diff_memory = _hardware(diff_memory_id, "nvidia", "A40-48GB", "mid", 48)

    workload = _workload(uuid.uuid4(), str(current_id))
    db = _mock_db([current, diff_class, diff_memory], [_region()])

    candidates = await brute_force_solve(
        workload, db, _WEIGHTS, registry=None, is_unidentified=True
    )

    by_id = {c.hardware_id: c for c in candidates}
    assert by_id[diff_class_id].confidence == CONFIDENCE_SUBSTITUTE
    assert by_id[diff_memory_id].confidence == CONFIDENCE_SUBSTITUTE


async def test_missing_hardware_id_yields_no_current_hardware_confidence() -> None:
    candidate = _hardware(uuid.uuid4(), "nvidia", "RTX-4090-24GB", "mid", 24)
    workload = _workload(uuid.uuid4(), None)
    db = _mock_db([candidate], [_region()])

    candidates = await brute_force_solve(
        workload, db, _WEIGHTS, registry=None, is_unidentified=True
    )

    assert all(c.confidence == CONFIDENCE_NO_CURRENT_HARDWARE for c in candidates)
    assert all(c.profile_source == "hardware_equivalence" for c in candidates)


async def test_current_hardware_id_not_in_loaded_set_falls_back_to_db_get_none() -> None:
    candidate = _hardware(uuid.uuid4(), "nvidia", "RTX-4090-24GB", "mid", 24)
    missing_id = uuid.uuid4()
    workload = _workload(uuid.uuid4(), str(missing_id))
    db = _mock_db([candidate], [_region()], db_get_return=None)

    candidates = await brute_force_solve(
        workload, db, _WEIGHTS, registry=None, is_unidentified=True
    )

    db.get.assert_awaited_once()
    assert all(c.confidence == CONFIDENCE_NO_CURRENT_HARDWARE for c in candidates)


async def test_malformed_hardware_id_raises_value_error() -> None:
    candidate = _hardware(uuid.uuid4(), "nvidia", "RTX-4090-24GB", "mid", 24)
    workload = _workload(uuid.uuid4(), "not-a-uuid")
    db = _mock_db([candidate], [_region()])

    with pytest.raises(ValueError):
        await brute_force_solve(workload, db, _WEIGHTS, registry=None, is_unidentified=True)


async def test_unidentified_path_never_calls_find_nearest_profile() -> None:
    """Regression test for the original math.log10(0) crash on the sentinel model."""
    current_id = uuid.uuid4()
    current = _hardware(current_id, "nvidia", "RTX-4090-24GB", "mid", 24)
    workload = _workload(uuid.uuid4(), str(current_id))
    db = _mock_db([current], [_region()])

    with patch(
        "app.services.optimizer.solvers.brute_force.find_nearest_profile",
        new=AsyncMock(side_effect=AssertionError("should not be called")),
    ):
        candidates = await brute_force_solve(
            workload, db, _WEIGHTS, registry=None, is_unidentified=True
        )

    assert len(candidates) == 1


async def test_registry_pass_uses_equivalence_scoring_when_unidentified() -> None:
    current_id = uuid.uuid4()
    current = _hardware(current_id, "nvidia", "RTX-4090-24GB", "mid", 24)
    workload = _workload(uuid.uuid4(), str(current_id))
    db = _mock_db([current], [_region()])

    unit = HardwareUnit(
        id="runpod:rtx4090:us-east-1",
        vendor="runpod",
        model="RTX-4090",
        region=_REGION_CODE,
        available=True,
        price_per_hour=0.5,
        flops_fp16=82.0,
        tdp_watts=450,
    )
    registry = MagicMock(spec=HardwareRegistry)
    registry.get_all_units = AsyncMock(return_value=[unit])

    candidates = await brute_force_solve(
        workload, db, _WEIGHTS, registry=registry, is_unidentified=True
    )

    registry_candidates = [c for c in candidates if c.hardware_model == "runpod RTX-4090"]
    assert len(registry_candidates) == 1
    assert registry_candidates[0].confidence == CONFIDENCE_SUBSTITUTE
    assert registry_candidates[0].profile_source == "hardware_equivalence"


async def test_registry_pass_no_current_hardware_when_unidentified() -> None:
    candidate = _hardware(uuid.uuid4(), "nvidia", "RTX-4090-24GB", "mid", 24)
    workload = _workload(uuid.uuid4(), None)
    db = _mock_db([candidate], [_region()])

    unit = HardwareUnit(
        id="runpod:rtx4090:us-east-1",
        vendor="runpod",
        model="RTX-4090",
        region=_REGION_CODE,
        available=True,
        price_per_hour=0.5,
        flops_fp16=82.0,
        tdp_watts=450,
    )
    registry = MagicMock(spec=HardwareRegistry)
    registry.get_all_units = AsyncMock(return_value=[unit])

    candidates = await brute_force_solve(
        workload, db, _WEIGHTS, registry=registry, is_unidentified=True
    )

    registry_candidates = [c for c in candidates if c.hardware_model == "runpod RTX-4090"]
    assert registry_candidates[0].confidence == CONFIDENCE_NO_CURRENT_HARDWARE


async def test_default_path_unaffected_and_carries_efficiency_profile_source() -> None:
    hw = _hardware(uuid.uuid4(), "nvidia", "RTX-4090-24GB", "mid", 24)
    workload = _workload(uuid.uuid4(), None)
    db = _mock_db([hw], [_region()])

    with patch(
        "app.services.optimizer.solvers.brute_force.find_nearest_profile",
        new=AsyncMock(return_value=(None, 1.0)),
    ):
        candidates = await brute_force_solve(
            workload, db, _WEIGHTS, registry=None, is_unidentified=False
        )

    assert len(candidates) == 1
    assert candidates[0].profile_source == "efficiency_profile"
    assert candidates[0].confidence == 0.3
