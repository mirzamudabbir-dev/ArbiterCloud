"""Pure unit tests for the similarity distance metric — no DB required."""
import uuid
from unittest.mock import AsyncMock, MagicMock

from app.models.catalog import AIModel, EfficiencyProfile, Hardware
from app.services.similarity import _param_dist, find_nearest_profile


def _model(
    model_id: uuid.UUID,
    family: str,
    arch: str,
    params: int,
    precision: str = "bf16",
) -> AIModel:
    m = MagicMock(spec=AIModel)
    m.id = model_id
    m.family = family
    m.architecture = arch
    m.parameter_count = params
    m.default_precision = precision
    return m


def _hardware(hw_id: uuid.UUID, flops_class: str) -> Hardware:
    h = MagicMock(spec=Hardware)
    h.id = hw_id
    h.flops_class = flops_class
    return h


def _profile(
    profile_id: uuid.UUID,
    model_id: uuid.UUID,
    hw_id: uuid.UUID,
    precision: str = "bf16",
) -> EfficiencyProfile:
    p = MagicMock(spec=EfficiencyProfile)
    p.id = profile_id
    p.model_id = model_id
    p.hardware_id = hw_id
    p.precision = precision
    p.confidence_floor = 0.9
    return p


def _mock_db(qm: object, qh: object, rows: list[object]) -> AsyncMock:
    db = AsyncMock()
    r_model, r_hw, r_rows = MagicMock(), MagicMock(), MagicMock()
    r_model.scalar_one_or_none.return_value = qm
    r_hw.scalar_one_or_none.return_value = qh
    r_rows.all.return_value = rows
    db.execute.side_effect = [r_model, r_hw, r_rows]
    return db


async def test_exact_match() -> None:
    model_id = uuid.uuid4()
    hw_id = uuid.uuid4()

    qm = _model(model_id, "llama-3", "transformer", 8_000_000_000)
    qh = _hardware(hw_id, "high")
    p = _profile(uuid.uuid4(), model_id, hw_id)

    db = _mock_db(qm, qh, [(p, qm, qh)])

    result_profile, penalty = await find_nearest_profile(model_id, hw_id, db)

    assert result_profile is p
    assert penalty == 0.0


async def test_family_only_match() -> None:
    model_id = uuid.uuid4()
    hw_id = uuid.uuid4()
    other_hw_id = uuid.uuid4()

    qm = _model(model_id, "llama-3", "transformer", 8_000_000_000, "bf16")
    qh = _hardware(hw_id, "mid")

    cm = _model(uuid.uuid4(), "llama-3", "transformer", 8_000_000_000, "bf16")
    ch = _hardware(other_hw_id, "high")
    cp = _profile(uuid.uuid4(), cm.id, other_hw_id, "bf16")

    db = _mock_db(qm, qh, [(cp, cm, ch)])

    result_profile, penalty = await find_nearest_profile(model_id, hw_id, db)

    assert result_profile is cp
    assert 0 < penalty < 0.3


async def test_no_catalog_entries() -> None:
    model_id = uuid.uuid4()
    hw_id = uuid.uuid4()

    qm = _model(model_id, "llama-3", "transformer", 8_000_000_000)
    qh = _hardware(hw_id, "mid")

    db = _mock_db(qm, qh, [])

    result_profile, penalty = await find_nearest_profile(model_id, hw_id, db)

    assert result_profile is None
    assert penalty == 0.5


def test_param_dist_zero_query_params_returns_max_distance() -> None:
    """A sentinel model (parameter_count=0) must not crash math.log10 (§IND-6)."""
    assert _param_dist(0, 8_000_000_000) == 1.0


def test_param_dist_zero_candidate_params_returns_max_distance() -> None:
    assert _param_dist(8_000_000_000, 0) == 1.0


def test_param_dist_both_zero_returns_max_distance() -> None:
    assert _param_dist(0, 0) == 1.0
