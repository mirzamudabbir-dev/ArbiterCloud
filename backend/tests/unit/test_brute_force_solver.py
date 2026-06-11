"""Unit tests for the default (non-equivalence) brute-force solver path (§5.5)."""
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

from app.adapters.hardware.base import HardwareUnit
from app.adapters.hardware.registry import HardwareRegistry
from app.models.carbon import Region
from app.models.catalog import EfficiencyProfile, Hardware
from app.models.workload import Workload
from app.services.optimizer.scoring import ObjectiveWeights
from app.services.optimizer.solvers.brute_force import (
    _estimate_confidence,
    _load_source_egress_rates,
    brute_force_solve,
)

_REGION_CODE = "us-east-1"
_WEIGHTS = ObjectiveWeights(cost=0.4, carbon=0.3, egress=0.2, locality=0.1)


def _hardware(hw_id: uuid.UUID, tdp_watts: int = 350) -> MagicMock:
    h = MagicMock(spec=Hardware)
    h.id = hw_id
    h.vendor = "nvidia"
    h.model = "A100"
    h.tdp_watts = tdp_watts
    h.flops_class = "high"
    h.memory_gb = 80
    return h


def _region(
    code: str = _REGION_CODE, egress_cost_per_gb: dict[str, object] | None = None
) -> MagicMock:
    r = MagicMock(spec=Region)
    r.code = code
    r.avg_gco2_per_kwh = 380.0
    r.egress_cost_per_gb = egress_cost_per_gb or {}
    return r


def _workload(
    *,
    allowed_regions: list[str] | None = None,
    sla: dict[str, object] | None = None,
    data_location: str = _REGION_CODE,
) -> MagicMock:
    w = MagicMock(spec=Workload)
    w.id = uuid.uuid4()
    w.model_id = uuid.uuid4()
    w.submitted_config = {"estimated_duration_hours": 1.0}
    w.data_location = data_location
    w.data_size_gb = 1.0
    w.allowed_regions = allowed_regions if allowed_regions is not None else [_REGION_CODE]
    w.sla = sla or {}
    w.workload_class = "background_inference"
    return w


def _mock_db(all_hardware: list[Hardware], all_regions: list[Region]) -> AsyncMock:
    db = AsyncMock()
    hw_result = MagicMock()
    hw_result.scalars.return_value.all.return_value = all_hardware
    region_result = MagicMock()
    region_result.scalars.return_value.all.return_value = all_regions
    db.execute.side_effect = [hw_result, region_result]
    return db


def _profile(confidence_floor: float = 0.85, avg_utilization: float = 0.75) -> MagicMock:
    p = MagicMock(spec=EfficiencyProfile)
    p.confidence_floor = confidence_floor
    p.avg_utilization = avg_utilization
    return p


def test_estimate_confidence_exact_match_returns_zero() -> None:
    assert _estimate_confidence(0.0) == 0.0


def test_estimate_confidence_near_neighbor_scales_with_delta() -> None:
    assert _estimate_confidence(0.1) == 0.5
    assert _estimate_confidence(0.3) == 0.4


def test_estimate_confidence_far_neighbor_returns_floor() -> None:
    assert _estimate_confidence(0.5) == 0.3
    assert _estimate_confidence(0.9) == 0.3


async def test_load_source_egress_rates_returns_rates_for_known_source() -> None:
    regions = [_region("us-east-1", {"eu-west-1": 0.05}), _region("eu-west-1")]
    rates = await _load_source_egress_rates("us-east-1", regions)
    assert rates == {"eu-west-1": 0.05}


async def test_load_source_egress_rates_returns_empty_for_unknown_source() -> None:
    regions = [_region("us-east-1")]
    rates = await _load_source_egress_rates("unknown-region", regions)
    assert rates == {}


async def test_no_compliant_regions_returns_empty() -> None:
    workload = _workload(allowed_regions=["eu-west-1"])
    db = _mock_db([_hardware(uuid.uuid4())], [_region("us-east-1")])

    candidates = await brute_force_solve(workload, db, _WEIGHTS)

    assert candidates == []


async def test_no_hardware_returns_empty() -> None:
    workload = _workload()
    db = _mock_db([], [_region()])

    candidates = await brute_force_solve(workload, db, _WEIGHTS)

    assert candidates == []


async def test_exact_efficiency_profile_match_uses_confidence_floor() -> None:
    hw = _hardware(uuid.uuid4())
    workload = _workload()
    db = _mock_db([hw], [_region()])
    ep = _profile(confidence_floor=0.85, avg_utilization=0.75)

    with patch(
        "app.services.optimizer.solvers.brute_force.find_nearest_profile",
        new=AsyncMock(return_value=(ep, 0.0)),
    ):
        candidates = await brute_force_solve(workload, db, _WEIGHTS)

    assert len(candidates) == 1
    assert candidates[0].confidence == 0.85
    assert candidates[0].profile_source == "efficiency_profile"


async def test_near_neighbor_profile_uses_estimate_confidence() -> None:
    hw = _hardware(uuid.uuid4())
    workload = _workload()
    db = _mock_db([hw], [_region()])
    ep = _profile(confidence_floor=0.85, avg_utilization=0.75)

    with patch(
        "app.services.optimizer.solvers.brute_force.find_nearest_profile",
        new=AsyncMock(return_value=(ep, 0.2)),
    ):
        candidates = await brute_force_solve(workload, db, _WEIGHTS)

    assert candidates[0].confidence == _estimate_confidence(0.2)


async def test_far_neighbor_profile_falls_back_to_class_utilization() -> None:
    hw = _hardware(uuid.uuid4())
    workload = _workload()
    db = _mock_db([hw], [_region()])
    ep = _profile(confidence_floor=0.85, avg_utilization=0.75)

    with patch(
        "app.services.optimizer.solvers.brute_force.find_nearest_profile",
        new=AsyncMock(return_value=(ep, 0.6)),
    ):
        candidates = await brute_force_solve(workload, db, _WEIGHTS)

    assert candidates[0].confidence == 0.3


async def test_max_cost_sla_filters_all_candidates_to_empty() -> None:
    hw = _hardware(uuid.uuid4())
    workload = _workload(sla={"max_cost_usd": 0.001})
    db = _mock_db([hw], [_region()])

    with patch(
        "app.services.optimizer.solvers.brute_force.find_nearest_profile",
        new=AsyncMock(return_value=(None, 1.0)),
    ):
        candidates = await brute_force_solve(workload, db, _WEIGHTS)

    assert candidates == []


async def test_max_latency_sla_filters_all_candidates_to_empty() -> None:
    hw = _hardware(uuid.uuid4())
    workload = _workload(sla={"max_latency_ms": 1.0})
    db = _mock_db([hw], [_region()])

    with patch(
        "app.services.optimizer.solvers.brute_force.find_nearest_profile",
        new=AsyncMock(return_value=(None, 1.0)),
    ):
        candidates = await brute_force_solve(workload, db, _WEIGHTS)

    assert candidates == []


def _registry_with_units(units: list[HardwareUnit]) -> MagicMock:
    registry = MagicMock(spec=HardwareRegistry)
    registry.get_all_units = AsyncMock(return_value=units)
    return registry


async def test_registry_unavailable_unit_is_skipped() -> None:
    hw = _hardware(uuid.uuid4())
    workload = _workload()
    db = _mock_db([hw], [_region()])
    unit = HardwareUnit(
        id="runpod:rtx4090:us-east-1",
        vendor="runpod",
        model="RTX-4090",
        region=_REGION_CODE,
        available=False,
        price_per_hour=0.5,
        flops_fp16=82.0,
        tdp_watts=450,
    )
    registry = _registry_with_units([unit])

    with patch(
        "app.services.optimizer.solvers.brute_force.find_nearest_profile",
        new=AsyncMock(return_value=(None, 1.0)),
    ):
        candidates = await brute_force_solve(workload, db, _WEIGHTS, registry=registry)

    assert all(c.hardware_model != "runpod RTX-4090" for c in candidates)


async def test_registry_edge_unit_gets_locality_bonus_and_edge_node_id() -> None:
    hw = _hardware(uuid.uuid4())
    workload = _workload(data_location=_REGION_CODE)
    db = _mock_db([hw], [_region()])
    unit = HardwareUnit(
        id="edge:node123:us-east-1",
        vendor="edge",
        model="Jetson-Orin",
        region=_REGION_CODE,
        available=True,
        price_per_hour=0.0,
        flops_fp16=10.0,
        tdp_watts=60,
    )
    registry = _registry_with_units([unit])

    with patch(
        "app.services.optimizer.solvers.brute_force.find_nearest_profile",
        new=AsyncMock(return_value=(None, 1.0)),
    ):
        candidates = await brute_force_solve(workload, db, _WEIGHTS, registry=registry)

    edge_candidates = [c for c in candidates if c.node_type == "edge"]
    assert len(edge_candidates) == 1
    cand = edge_candidates[0]
    assert cand.edge_node_id == "node123"
    # same-region edge node gets a negative locality penalty bonus
    assert cand.locality_penalty < 0


async def test_registry_non_unidentified_uses_fallback_confidence() -> None:
    hw = _hardware(uuid.uuid4())
    workload = _workload()
    db = _mock_db([hw], [_region()])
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
    registry = _registry_with_units([unit])

    with patch(
        "app.services.optimizer.solvers.brute_force.find_nearest_profile",
        new=AsyncMock(return_value=(None, 1.0)),
    ):
        candidates = await brute_force_solve(
            workload, db, _WEIGHTS, registry=registry, is_unidentified=False
        )

    registry_candidates = [c for c in candidates if c.hardware_model == "runpod RTX-4090"]
    assert len(registry_candidates) == 1
    assert registry_candidates[0].confidence == 0.3
    assert registry_candidates[0].profile_source == "efficiency_profile"


async def test_registry_latency_sla_filters_apply() -> None:
    hw = _hardware(uuid.uuid4())
    workload = _workload(sla={"max_latency_ms": 1.0})
    db = _mock_db([hw], [_region()])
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
    registry = _registry_with_units([unit])

    with patch(
        "app.services.optimizer.solvers.brute_force.find_nearest_profile",
        new=AsyncMock(return_value=(None, 1.0)),
    ):
        candidates = await brute_force_solve(workload, db, _WEIGHTS, registry=registry)

    assert candidates == []


async def test_registry_sla_filters_apply() -> None:
    hw = _hardware(uuid.uuid4())
    workload = _workload(sla={"max_cost_usd": 0.0001})
    db = _mock_db([hw], [_region()])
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
    registry = _registry_with_units([unit])

    with patch(
        "app.services.optimizer.solvers.brute_force.find_nearest_profile",
        new=AsyncMock(return_value=(None, 1.0)),
    ):
        candidates = await brute_force_solve(workload, db, _WEIGHTS, registry=registry)

    assert all(c.hardware_model != "runpod RTX-4090" for c in candidates)
