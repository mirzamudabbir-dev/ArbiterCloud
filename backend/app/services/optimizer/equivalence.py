"""Hardware-equivalence scoring for unidentified-workload (sentinel model) candidates (§IND-6)."""
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalog import AIModel, Hardware

UNIDENTIFIED_MODEL_NAME = "unidentified-workload"

CONFIDENCE_CLOSE_MATCH = 0.6          # same flops_class + same memory tier as current hardware
CONFIDENCE_SUBSTITUTE = 0.35          # candidate identified but not close (or specs unknown)
CONFIDENCE_NO_CURRENT_HARDWARE = 0.3  # no current-hardware reference at all

_MEMORY_TIER_BOUNDARIES_GB = (24, 48, 80)


def _memory_tier(memory_gb: int) -> int:
    for i, boundary in enumerate(_MEMORY_TIER_BOUNDARIES_GB):
        if memory_gb <= boundary:
            return i
    return len(_MEMORY_TIER_BOUNDARIES_GB)


@dataclass(frozen=True)
class EquivalenceResult:
    confidence: float
    is_close_match: bool


def score_equivalent_hardware(
    current: Hardware | None,
    candidate_flops_class: str | None,
    candidate_memory_gb: int | None,
) -> EquivalenceResult:
    """Score a candidate as a substitute for `current` hardware, purely on
    specs (flops_class tier, memory tier) — no model-specific throughput
    claims (§IND-6)."""
    if current is None:
        return EquivalenceResult(CONFIDENCE_NO_CURRENT_HARDWARE, False)

    if (
        candidate_flops_class is not None
        and candidate_flops_class == current.flops_class
        and candidate_memory_gb is not None
        and _memory_tier(candidate_memory_gb) == _memory_tier(current.memory_gb)
    ):
        return EquivalenceResult(CONFIDENCE_CLOSE_MATCH, True)

    return EquivalenceResult(CONFIDENCE_SUBSTITUTE, False)


async def is_unidentified_workload(model_id: uuid.UUID, db: AsyncSession) -> bool:
    """True if model_id resolves to the `unidentified-workload` sentinel."""
    result = await db.execute(select(AIModel.name).where(AIModel.id == model_id))
    return result.scalar_one_or_none() == UNIDENTIFIED_MODEL_NAME
