import math
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalog import AIModel, EfficiencyProfile, Hardware

_PRECISION_GROUP: dict[str, int] = {
    "fp32": 0,
    "fp16": 1,
    "bf16": 1,
    "int8": 2,
    "int4": 3,
}

FLOPS_CLASS_RANK: dict[str, int] = {
    "low": 0,
    "mid": 1,
    "high": 2,
    "ultra": 3,
}


def _arch_family_dist(q_family: str, q_arch: str, c_family: str, c_arch: str) -> float:
    if q_family == c_family:
        return 0.0
    if q_arch == c_arch:
        return 0.5
    return 1.0


def _param_dist(q_params: int, c_params: int) -> float:
    if q_params <= 0 or c_params <= 0:
        return 1.0
    return min(abs(math.log10(q_params) - math.log10(c_params)) / 3.0, 1.0)


def _precision_dist(q_precision: str, c_precision: str) -> float:
    return abs(_PRECISION_GROUP.get(q_precision, 0) - _PRECISION_GROUP.get(c_precision, 0)) / 3.0


def _flops_dist(q_class: str, c_class: str) -> float:
    return abs(FLOPS_CLASS_RANK.get(q_class, 0) - FLOPS_CLASS_RANK.get(c_class, 0)) / 3.0


def _distance(
    qm: AIModel,
    qh: Hardware,
    profile: EfficiencyProfile,
    cm: AIModel,
    ch: Hardware,
) -> float:
    d_arch = _arch_family_dist(qm.family, qm.architecture, cm.family, cm.architecture)
    d_params = _param_dist(qm.parameter_count, cm.parameter_count)
    d_prec = _precision_dist(qm.default_precision, profile.precision)
    d_flops = _flops_dist(qh.flops_class, ch.flops_class)
    return 0.35 * d_arch + 0.35 * d_params + 0.15 * d_prec + 0.15 * d_flops


async def find_nearest_profile(
    model_id: uuid.UUID,
    hardware_id: uuid.UUID,
    db: AsyncSession,
) -> tuple[EfficiencyProfile | None, float]:
    qm_result = await db.execute(select(AIModel).where(AIModel.id == model_id))
    query_model = qm_result.scalar_one_or_none()

    qh_result = await db.execute(select(Hardware).where(Hardware.id == hardware_id))
    query_hw = qh_result.scalar_one_or_none()

    if query_model is None or query_hw is None:
        return (None, 0.5)

    rows_result = await db.execute(
        select(EfficiencyProfile, AIModel, Hardware)
        .join(AIModel, EfficiencyProfile.model_id == AIModel.id)
        .join(Hardware, EfficiencyProfile.hardware_id == Hardware.id)
    )
    rows = rows_result.all()

    if not rows:
        return (None, 0.5)

    for profile, _, _ in rows:
        if profile.model_id == model_id and profile.hardware_id == hardware_id:
            return (profile, 0.0)

    best_profile: EfficiencyProfile | None = None
    best_dist = float("inf")
    for profile, cm, ch in rows:
        d = _distance(query_model, query_hw, profile, cm, ch)
        if d < best_dist:
            best_dist = d
            best_profile = profile

    return (best_profile, best_dist * 0.5)
