"""Unit tests for hardware-equivalence scoring (§IND-6)."""
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.catalog import Hardware
from app.services.optimizer.equivalence import (
    CONFIDENCE_CLOSE_MATCH,
    CONFIDENCE_NO_CURRENT_HARDWARE,
    CONFIDENCE_SUBSTITUTE,
    UNIDENTIFIED_MODEL_NAME,
    _memory_tier,
    is_unidentified_workload,
    score_equivalent_hardware,
)


def _hardware(flops_class: str, memory_gb: int) -> Hardware:
    h = MagicMock(spec=Hardware)
    h.flops_class = flops_class
    h.memory_gb = memory_gb
    return h


@pytest.mark.parametrize(
    ("memory_gb", "expected_tier"),
    [
        (0, 0),
        (24, 0),
        (25, 1),
        (48, 1),
        (49, 2),
        (80, 2),
        (81, 3),
    ],
)
def test_memory_tier_boundaries(memory_gb: int, expected_tier: int) -> None:
    assert _memory_tier(memory_gb) == expected_tier


def test_no_current_hardware_returns_no_baseline_confidence() -> None:
    result = score_equivalent_hardware(None, "mid", 24)
    assert result.confidence == CONFIDENCE_NO_CURRENT_HARDWARE
    assert result.is_close_match is False


def test_same_flops_class_and_memory_tier_is_close_match() -> None:
    current = _hardware("mid", 24)
    result = score_equivalent_hardware(current, "mid", 24)
    assert result.confidence == CONFIDENCE_CLOSE_MATCH
    assert result.is_close_match is True


def test_same_flops_class_different_memory_tier_is_substitute() -> None:
    current = _hardware("mid", 24)
    result = score_equivalent_hardware(current, "mid", 80)
    assert result.confidence == CONFIDENCE_SUBSTITUTE
    assert result.is_close_match is False


def test_different_flops_class_same_memory_tier_is_substitute() -> None:
    current = _hardware("mid", 24)
    result = score_equivalent_hardware(current, "high", 24)
    assert result.confidence == CONFIDENCE_SUBSTITUTE
    assert result.is_close_match is False


def test_unknown_candidate_specs_is_substitute() -> None:
    """Registry HardwareUnit candidates have no flops_class/memory_gb."""
    current = _hardware("mid", 24)
    result = score_equivalent_hardware(current, None, None)
    assert result.confidence == CONFIDENCE_SUBSTITUTE
    assert result.is_close_match is False


def test_40gb_and_48gb_share_memory_tier_but_differ_in_flops_class() -> None:
    """A100-40GB ('high') vs A40-48GB ('mid') — same memory tier, different
    flops_class, so not a close match (flops_class equality dominates)."""
    current = _hardware("high", 40)
    result = score_equivalent_hardware(current, "mid", 48)
    assert result.confidence == CONFIDENCE_SUBSTITUTE
    assert result.is_close_match is False


def _mock_db_returning(name: str | None) -> AsyncMock:
    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = name
    db.execute.return_value = result
    return db


async def test_is_unidentified_workload_true_for_sentinel() -> None:
    db = _mock_db_returning(UNIDENTIFIED_MODEL_NAME)
    assert await is_unidentified_workload(uuid.uuid4(), db) is True


async def test_is_unidentified_workload_false_for_normal_model() -> None:
    db = _mock_db_returning("llama-3-8b")
    assert await is_unidentified_workload(uuid.uuid4(), db) is False


async def test_is_unidentified_workload_false_when_model_not_found() -> None:
    db = _mock_db_returning(None)
    assert await is_unidentified_workload(uuid.uuid4(), db) is False
