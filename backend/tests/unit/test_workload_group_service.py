"""Unit tests for workload group service helpers."""
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.enums import WorkloadGroupStatus
from app.models.workload import WorkloadProfile
from app.models.workload_group import WorkloadGroup
from app.schemas.workload_group import WorkloadGroupCreate
from app.services.optimizer.solvers.milp import _intersect_allowed_regions
from app.services.workload_group_service import (
    _build_naive_baseline,
    cancel_workload_group,
    get_group_recommendation_response,
)


# ---------------------------------------------------------------------------
# _intersect_allowed_regions helper
# ---------------------------------------------------------------------------

def _shard_mock(allowed_regions: list[str]) -> MagicMock:
    m = MagicMock()
    m.allowed_regions = allowed_regions
    return m


def test_intersect_all_unconstrained_returns_none() -> None:
    shards = [_shard_mock([]), _shard_mock([])]
    assert _intersect_allowed_regions(shards) is None


def test_intersect_one_constrained_returns_that_set() -> None:
    shards = [_shard_mock(["us-east-1", "eu-west-1"]), _shard_mock([])]
    result = _intersect_allowed_regions(shards)
    assert result == {"us-east-1", "eu-west-1"}


def test_intersect_disjoint_returns_empty_set() -> None:
    shards = [_shard_mock(["us-east-1"]), _shard_mock(["eu-west-1"])]
    result = _intersect_allowed_regions(shards)
    assert result == set()


def test_intersect_overlapping_returns_common() -> None:
    shards = [
        _shard_mock(["us-east-1", "eu-west-1"]),
        _shard_mock(["us-east-1", "ap-south-1"]),
    ]
    result = _intersect_allowed_regions(shards)
    assert result == {"us-east-1"}


# ---------------------------------------------------------------------------
# _build_naive_baseline
# ---------------------------------------------------------------------------

def _profile_mock(workload_id: uuid.UUID, cost: float, co2e: float, egress: float) -> MagicMock:
    p = MagicMock(spec=WorkloadProfile)
    p.workload_id = workload_id
    p.estimated_cost_usd = cost
    p.estimated_co2e_kg = co2e
    p.estimated_egress_cost_usd = egress
    return p


def _workload_mock(wid: uuid.UUID) -> MagicMock:
    w = MagicMock()
    w.id = wid
    return w


def test_build_naive_baseline_sums_across_shards() -> None:
    wid1, wid2 = uuid.uuid4(), uuid.uuid4()
    shards = [_workload_mock(wid1), _workload_mock(wid2)]
    profiles = [
        _profile_mock(wid1, cost=10.0, co2e=2.0, egress=0.5),
        _profile_mock(wid2, cost=8.0, co2e=1.5, egress=0.3),
    ]
    baseline = _build_naive_baseline(shards, profiles)
    assert abs(baseline["total_cost_usd"] - 18.0) < 1e-6  # type: ignore[operator]
    assert abs(baseline["total_co2e_kg"] - 3.5) < 1e-6  # type: ignore[operator]
    assert abs(baseline["total_egress_cost_usd"] - 0.8) < 1e-6  # type: ignore[operator]
    assert baseline["shard_count"] == 2


# ---------------------------------------------------------------------------
# cancel_workload_group
# ---------------------------------------------------------------------------

async def test_cancel_group_in_collecting_status_succeeds() -> None:
    group = MagicMock(spec=WorkloadGroup)
    group.id = uuid.uuid4()
    group.tenant_id = uuid.uuid4()
    group.status = WorkloadGroupStatus.COLLECTING.value

    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = group
    db.execute.return_value = result

    await cancel_workload_group(group.id, group.tenant_id, db)
    assert group.status == WorkloadGroupStatus.CANCELLED.value


async def test_cancel_group_in_running_status_raises() -> None:
    from app.core.exceptions import CarbonPlatformError

    group = MagicMock(spec=WorkloadGroup)
    group.id = uuid.uuid4()
    group.tenant_id = uuid.uuid4()
    group.status = WorkloadGroupStatus.RUNNING.value

    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = group
    db.execute.return_value = result

    with pytest.raises(CarbonPlatformError):
        await cancel_workload_group(group.id, group.tenant_id, db)


# ---------------------------------------------------------------------------
# get_group_recommendation_response
# ---------------------------------------------------------------------------

async def test_get_recommendation_response_returns_rec_when_present() -> None:
    from app.models.workload_group import GroupRecommendation

    group_id = uuid.uuid4()
    rec = MagicMock(spec=GroupRecommendation)

    db = AsyncMock()
    rec_result = MagicMock()
    rec_result.scalar_one_or_none.return_value = rec
    db.execute.return_value = rec_result

    result = await get_group_recommendation_response(group_id, db)
    assert result is rec


async def test_get_recommendation_response_falls_back_to_data_request() -> None:
    from app.models.workload_group import GroupDataRequest, GroupRecommendation

    group_id = uuid.uuid4()
    dr = MagicMock(spec=GroupDataRequest)

    db = AsyncMock()
    no_rec = MagicMock()
    no_rec.scalar_one_or_none.return_value = None
    dr_result = MagicMock()
    dr_result.scalar_one_or_none.return_value = dr
    db.execute.side_effect = [no_rec, dr_result]

    result = await get_group_recommendation_response(group_id, db)
    assert result is dr
