"""Unit tests for the MILP group portfolio solver (§5.5 v2)."""
import uuid
from unittest.mock import MagicMock

import pytest

from app.core.enums import ShardingStrategy, WorkloadGroupStatus
from app.models.carbon import Region
from app.models.catalog import Hardware
from app.models.workload import Workload
from app.models.workload_group import WorkloadGroup
from app.services.optimizer.scoring import ObjectiveWeights
from app.services.optimizer.solvers.milp import GroupCandidate, solve_group

_WEIGHTS = ObjectiveWeights(cost=0.4, carbon=0.3, egress=0.2, locality=0.1)


def _group(co_location_required: bool = True, shared_sla: dict | None = None) -> MagicMock:
    g = MagicMock(spec=WorkloadGroup)
    g.id = uuid.uuid4()
    g.tenant_id = uuid.uuid4()
    g.sharding_strategy = ShardingStrategy.DATA_PARALLEL
    g.shard_count = 2
    g.co_location_required = co_location_required
    g.shared_sla = shared_sla or {}
    g.status = WorkloadGroupStatus.READY
    return g


def _shard(
    data_location: str = "us-east-1",
    data_size_gb: float = 10.0,
    allowed_regions: list[str] | None = None,
    shard_index: int = 0,
) -> MagicMock:
    w = MagicMock(spec=Workload)
    w.id = uuid.uuid4()
    w.workload_class = "training"
    w.data_location = data_location
    w.data_size_gb = data_size_gb
    w.allowed_regions = allowed_regions or []
    w.submitted_config = {"estimated_duration_hours": 2.0}
    w.shard_index = shard_index
    return w


def _hw(tdp_watts: int = 350, vendor: str = "nvidia", model: str = "A100") -> MagicMock:
    h = MagicMock(spec=Hardware)
    h.id = uuid.uuid4()
    h.vendor = vendor
    h.model = model
    h.tdp_watts = tdp_watts
    return h


def _region(
    code: str = "us-east-1",
    gco2: float = 200.0,
    egress: dict | None = None,
) -> MagicMock:
    r = MagicMock(spec=Region)
    r.code = code
    r.avg_gco2_per_kwh = gco2
    r.egress_cost_per_gb = egress or {}
    return r


# ---------------------------------------------------------------------------
# Basic feasibility
# ---------------------------------------------------------------------------

def test_solve_group_returns_best_candidate_for_simple_fixture() -> None:
    """2-shard fixture, 3 regions — solver must pick the lowest-cost green region."""
    group = _group()
    shards = [_shard(shard_index=0), _shard(shard_index=1)]
    hw = [_hw(tdp_watts=300)]
    # green (low carbon, co-located) vs dirty (high carbon) vs expensive (high egress)
    regions = [
        _region("us-east-1", gco2=50.0),    # cheapest + greenest — should win
        _region("eu-west-1", gco2=500.0),
        _region("ap-south-1", gco2=700.0),
    ]

    result = solve_group(
        group=group,
        shards=shards,
        all_hardware=hw,
        all_regions=regions,
        weights=_WEIGHTS,
        carbon_gco2_per_kwh=380.0,
        tenant_confidence_threshold=0.3,
        shard_confidences=[0.8, 0.8],
    )

    assert result.is_feasible
    assert result.best is not None
    assert result.best.region_code == "us-east-1"


def test_solve_group_confidence_below_threshold_returns_infeasible() -> None:
    group = _group()
    shards = [_shard(shard_index=0), _shard(shard_index=1)]
    hw = [_hw()]
    regions = [_region()]

    result = solve_group(
        group=group,
        shards=shards,
        all_hardware=hw,
        all_regions=regions,
        weights=_WEIGHTS,
        tenant_confidence_threshold=0.9,
        shard_confidences=[0.8, 0.4],  # min=0.4 < 0.9
    )

    assert not result.is_feasible
    assert result.infeasible_reason is not None
    assert "low_confidence" in result.infeasible_reason or "confidence" in result.infeasible_reason


def test_group_confidence_is_minimum_across_shards() -> None:
    """group_confidence must be min(shard_confidences), not average."""
    group = _group()
    shards = [_shard(shard_index=0), _shard(shard_index=1)]
    hw = [_hw()]
    regions = [_region()]

    result = solve_group(
        group=group,
        shards=shards,
        all_hardware=hw,
        all_regions=regions,
        weights=_WEIGHTS,
        tenant_confidence_threshold=0.3,
        shard_confidences=[0.9, 0.55],
    )

    assert result.is_feasible
    assert result.best is not None
    assert abs(result.best.confidence - 0.55) < 1e-6


def test_infeasible_sla_cost_returns_group_data_request_not_exception() -> None:
    group = _group(shared_sla={"max_cost_usd": 0.0001})  # impossibly tight
    shards = [_shard(shard_index=0), _shard(shard_index=1)]
    hw = [_hw(tdp_watts=400)]
    regions = [_region()]

    result = solve_group(
        group=group,
        shards=shards,
        all_hardware=hw,
        all_regions=regions,
        weights=_WEIGHTS,
        tenant_confidence_threshold=0.3,
        shard_confidences=[0.8, 0.8],
    )

    assert not result.is_feasible
    assert result.infeasible_reason is not None
    assert "infeasible" in result.infeasible_reason


def test_co_location_not_required_raises_not_implemented() -> None:
    group = _group(co_location_required=False)
    shards = [_shard(shard_index=0), _shard(shard_index=1)]

    with pytest.raises(NotImplementedError):
        solve_group(
            group=group,
            shards=shards,
            all_hardware=[_hw()],
            all_regions=[_region()],
            weights=_WEIGHTS,
        )


def test_no_compliant_regions_after_intersection_is_infeasible() -> None:
    group = _group()
    # shard 0 only allows us-east-1, shard 1 only allows eu-west-1 — empty intersection
    shards = [
        _shard(shard_index=0, allowed_regions=["us-east-1"]),
        _shard(shard_index=1, allowed_regions=["eu-west-1"]),
    ]
    hw = [_hw()]
    regions = [_region("us-east-1"), _region("eu-west-1")]

    result = solve_group(
        group=group,
        shards=shards,
        all_hardware=hw,
        all_regions=regions,
        weights=_WEIGHTS,
        tenant_confidence_threshold=0.3,
        shard_confidences=[0.8, 0.8],
    )

    assert not result.is_feasible
    assert result.infeasible_reason is not None
    assert "region" in result.infeasible_reason.lower() or "infeasible" in result.infeasible_reason


def test_alternatives_returned_in_score_order() -> None:
    group = _group()
    shards = [_shard(shard_index=0), _shard(shard_index=1)]
    hw = [_hw(tdp_watts=300), _hw(tdp_watts=600, model="H100")]
    regions = [_region("us-east-1", gco2=50.0), _region("eu-west-1", gco2=400.0)]

    result = solve_group(
        group=group,
        shards=shards,
        all_hardware=hw,
        all_regions=regions,
        weights=_WEIGHTS,
        tenant_confidence_threshold=0.3,
        shard_confidences=[0.8, 0.8],
    )

    assert result.is_feasible
    if len(result.alternatives) > 1:
        assert result.alternatives[0].score <= result.alternatives[1].score


def test_per_shard_breakdown_populated_in_best_candidate() -> None:
    group = _group()
    shards = [_shard(shard_index=0), _shard(shard_index=1)]
    hw = [_hw()]
    regions = [_region()]

    result = solve_group(
        group=group,
        shards=shards,
        all_hardware=hw,
        all_regions=regions,
        weights=_WEIGHTS,
        tenant_confidence_threshold=0.3,
        shard_confidences=[0.75, 0.85],
    )

    assert result.is_feasible
    assert result.best is not None
    assert len(result.best.per_shard_breakdown) == 2
