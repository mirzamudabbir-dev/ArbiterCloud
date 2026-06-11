"""Unit tests for the optimizer engine — mocks brute_force_solve and DB."""
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.recommendation import DataRequest, Recommendation
from app.models.tenant import Tenant
from app.models.workload import Workload, WorkloadProfile
from app.services.optimizer.engine import _load_weights, run_optimization
from app.services.optimizer.solvers.brute_force import CandidateSolution

_TENANT_ID = uuid.uuid4()
_WORKLOAD_ID = uuid.uuid4()
_HW_ID = uuid.uuid4()


def _workload() -> MagicMock:
    w = MagicMock(spec=Workload)
    w.id = _WORKLOAD_ID
    w.tenant_id = _TENANT_ID
    w.model_id = uuid.uuid4()
    w.submitted_config = {"region": "us-east-1", "estimated_duration_hours": 1.0}
    w.data_location = "us-east-1"
    w.data_size_gb = 10.0
    w.allowed_regions = ["us-east-1", "eu-west-1"]
    w.sla = {"max_cost_usd": 1000.0, "max_latency_ms": 100_000_000}
    return w


def _tenant(threshold: float = 0.5) -> MagicMock:
    t = MagicMock(spec=Tenant)
    t.confidence_threshold = threshold
    t.settings = {}
    return t


def _candidate(confidence: float = 0.8, score: float = 0.1) -> CandidateSolution:
    return CandidateSolution(
        hardware_id=_HW_ID,
        hardware_model="NVIDIA A100",
        region_code="us-east-1",
        energy_kwh=0.32,
        co2e_kg=0.12,
        cost_usd=0.032,
        egress_cost_usd=0.0,
        latency_ms=3_600_000.0,
        confidence=confidence,
        locality_penalty=0.0,
        score=score,
    )


def _mock_db(profile: WorkloadProfile | None = None) -> AsyncMock:
    db = AsyncMock()
    db.add = MagicMock()  # AsyncSession.add() is synchronous
    result = MagicMock()
    result.scalar_one_or_none.return_value = profile
    db.execute.return_value = result
    return db


def _mock_profile() -> MagicMock:
    p = MagicMock(spec=WorkloadProfile)
    p.estimated_co2e_kg = 1.0
    p.estimated_cost_usd = 0.5
    p.estimated_egress_cost_usd = 0.9
    p.estimated_energy_kwh = 2.0
    p.confidence = 0.8
    p.source = "model_estimate"
    return p


async def test_run_optimization_no_candidates_creates_data_request() -> None:
    workload = _workload()
    tenant = _tenant()
    db = _mock_db()

    with patch(
        "app.services.optimizer.engine.brute_force_solve", new=AsyncMock(return_value=[])
    ):
        result = await run_optimization(workload, tenant, db)

    assert isinstance(result, DataRequest)
    assert result.reason == "no_compliant_candidates"
    assert result.blocking_recommendation is True
    assert result.workload_id == _WORKLOAD_ID
    assert result.tenant_id == _TENANT_ID
    db.add.assert_called_once_with(result)


async def test_run_optimization_low_confidence_creates_data_request() -> None:
    workload = _workload()
    tenant = _tenant(threshold=0.9)
    db = _mock_db()
    low_conf = _candidate(confidence=0.3, score=0.1)

    with patch(
        "app.services.optimizer.engine.brute_force_solve",
        new=AsyncMock(return_value=[low_conf]),
    ):
        result = await run_optimization(workload, tenant, db)

    assert isinstance(result, DataRequest)
    assert result.reason == "optimizer_confidence_too_low"
    assert result.suggested_action == "run_calibration"


async def test_run_optimization_good_candidates_creates_recommendation() -> None:
    workload = _workload()
    tenant = _tenant()
    db = _mock_db(profile=_mock_profile())
    good = _candidate(confidence=0.8, score=0.1)

    with patch(
        "app.services.optimizer.engine.brute_force_solve",
        new=AsyncMock(return_value=[good]),
    ):
        result = await run_optimization(workload, tenant, db)

    assert isinstance(result, Recommendation)
    assert result.rank == 1
    assert result.workload_id == _WORKLOAD_ID
    assert result.tenant_id == _TENANT_ID
    assert result.confidence == pytest.approx(0.8)
    db.add.assert_called_once_with(result)


async def test_run_optimization_recommendation_carries_required_fields() -> None:
    workload = _workload()
    tenant = _tenant()
    db = _mock_db(profile=_mock_profile())
    good = _candidate(confidence=0.75, score=0.05)

    with patch(
        "app.services.optimizer.engine.brute_force_solve",
        new=AsyncMock(return_value=[good]),
    ):
        result = await run_optimization(workload, tenant, db)

    assert isinstance(result, Recommendation)
    assert result.naive_default_baseline is not None
    assert isinstance(result.naive_default_baseline, dict)
    assert result.counterfactual_alternatives is not None
    assert isinstance(result.counterfactual_alternatives, dict)
    assert result.explanation != ""
    assert "hardware_id" in result.config
    assert "region" in result.config
    assert isinstance(result.generated_at, datetime)


async def test_run_optimization_top2_counterfactuals_included() -> None:
    workload = _workload()
    tenant = _tenant()
    db = _mock_db(profile=_mock_profile())

    candidates = [
        _candidate(confidence=0.8, score=0.1),
        _candidate(confidence=0.7, score=0.4),
        _candidate(confidence=0.6, score=0.6),
    ]

    with patch(
        "app.services.optimizer.engine.brute_force_solve",
        new=AsyncMock(return_value=candidates),
    ):
        result = await run_optimization(workload, tenant, db)

    assert isinstance(result, Recommendation)
    alts = result.counterfactual_alternatives.get("alternatives", [])
    assert len(alts) == 2  # type: ignore[arg-type]


def test_load_weights_falls_back_to_defaults_for_non_dict_optimizer_weights() -> None:
    weights = _load_weights({"optimizer_weights": ["not", "a", "dict"]})

    assert weights.cost == pytest.approx(0.4)
    assert weights.carbon == pytest.approx(0.3)
    assert weights.egress == pytest.approx(0.2)
    assert weights.locality == pytest.approx(0.1)


async def test_run_optimization_policy_hard_limit_blocks_all_creates_data_request() -> None:
    workload = _workload()
    tenant = _tenant()
    db = _mock_db()
    candidate = _candidate(confidence=0.8, score=0.1)

    with (
        patch(
            "app.services.optimizer.engine.brute_force_solve",
            new=AsyncMock(return_value=[candidate]),
        ),
        patch(
            "app.services.optimizer.engine.load_active_policies",
            new=AsyncMock(return_value=[MagicMock()]),
        ),
        patch(
            "app.services.optimizer.engine.apply_hard_limit_filter",
            return_value=([], [{"policy": "max_co2e_kg", "limit": 0.01}]),
        ),
    ):
        result = await run_optimization(workload, tenant, db)

    assert isinstance(result, DataRequest)
    assert result.reason == "policy_hard_limit"
    assert result.suggested_action == "review_policies"
    assert result.blocking_recommendation is True


async def test_run_optimization_policy_soft_preferences_applied_when_candidates_pass() -> None:
    workload = _workload()
    tenant = _tenant()
    db = _mock_db(profile=_mock_profile())
    candidate = _candidate(confidence=0.8, score=0.1)
    rescored = [_candidate(confidence=0.8, score=0.5)]

    with (
        patch(
            "app.services.optimizer.engine.brute_force_solve",
            new=AsyncMock(return_value=[candidate]),
        ),
        patch(
            "app.services.optimizer.engine.load_active_policies",
            new=AsyncMock(return_value=[MagicMock()]),
        ),
        patch(
            "app.services.optimizer.engine.apply_hard_limit_filter",
            return_value=([candidate], []),
        ),
        patch(
            "app.services.optimizer.engine.apply_soft_preference_scores",
            return_value=rescored,
        ) as mock_soft,
    ):
        result = await run_optimization(workload, tenant, db)

    mock_soft.assert_called_once()
    assert isinstance(result, Recommendation)
    assert result.confidence == pytest.approx(0.8)


async def test_run_optimization_unidentified_low_confidence_creates_data_request() -> None:
    workload = _workload()
    tenant = _tenant(threshold=0.5)
    db = _mock_db()
    candidate = _candidate(confidence=0.35, score=0.1)

    with (
        patch(
            "app.services.optimizer.engine.is_unidentified_workload",
            new=AsyncMock(return_value=True),
        ),
        patch(
            "app.services.optimizer.engine.brute_force_solve",
            new=AsyncMock(return_value=[candidate]),
        ),
    ):
        result = await run_optimization(workload, tenant, db)

    assert isinstance(result, DataRequest)
    assert result.reason == "no_model_identified"
    assert result.suggested_action == "classify_workload"


async def test_run_optimization_unidentified_close_match_creates_recommendation() -> None:
    workload = _workload()
    tenant = _tenant(threshold=0.5)
    db = _mock_db(profile=_mock_profile())
    candidate = _candidate(confidence=0.6, score=0.1)
    candidate.profile_source = "hardware_equivalence"

    with (
        patch(
            "app.services.optimizer.engine.is_unidentified_workload",
            new=AsyncMock(return_value=True),
        ),
        patch(
            "app.services.optimizer.engine.brute_force_solve",
            new=AsyncMock(return_value=[candidate]),
        ),
    ):
        result = await run_optimization(workload, tenant, db)

    assert isinstance(result, Recommendation)
    assert result.config["profile_source"] == "hardware_equivalence"


async def test_run_optimization_uses_tenant_weights() -> None:
    """Engine passes weights from tenant.settings to brute_force_solve."""
    workload = _workload()
    tenant = _tenant()
    tenant.settings = {
        "optimizer_weights": {"cost": 1.0, "carbon": 0.0, "egress": 0.0, "locality": 0.0}
    }
    db = _mock_db(profile=_mock_profile())

    with patch(
        "app.services.optimizer.engine.brute_force_solve",
        new=AsyncMock(return_value=[_candidate()]),
    ) as mock_solve:
        await run_optimization(workload, tenant, db)

    mock_solve.assert_called_once()
    _, kwargs = mock_solve.call_args
    weights = kwargs.get("weights") or mock_solve.call_args[0][2]
    assert weights.cost == pytest.approx(1.0)
    assert weights.carbon == pytest.approx(0.0)
