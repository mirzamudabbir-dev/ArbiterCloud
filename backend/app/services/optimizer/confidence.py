"""Suppression check: confidence < threshold → DataRequest instead of Recommendation (§5.5)."""
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


class HasScoreAndConfidence(Protocol):
    score: float
    confidence: float


@dataclass
class SuppressionResult:
    should_suppress: bool
    reason: str
    suggested_action: str


def check_suppression(
    candidates: Sequence[HasScoreAndConfidence],
    threshold: float,
) -> SuppressionResult:
    """Return suppression decision for the candidate set.

    Suppresses when:
    - No compliant candidates exist (empty list).
    - The best-scored candidate's confidence is below the tenant threshold.

    'Best' = lowest objective score (brute_force_solve returns candidates sorted ascending).
    """
    if not candidates:
        return SuppressionResult(
            should_suppress=True,
            reason="no_compliant_candidates",
            suggested_action="add_allowed_regions_or_hardware",
        )

    best = min(candidates, key=lambda c: c.score)
    if best.confidence < threshold:
        return SuppressionResult(
            should_suppress=True,
            reason="optimizer_confidence_too_low",
            suggested_action="run_calibration",
        )

    return SuppressionResult(should_suppress=False, reason="", suggested_action="")


def check_equivalence_suppression(
    candidates: Sequence[HasScoreAndConfidence],
    threshold: float,
) -> SuppressionResult:
    """Suppression for the hardware-equivalence path (§IND-6).

    A confidence shortfall here means "no model identified" — not "model
    known but uncalibrated" — so reason/suggested_action point at
    classification, not calibration.
    """
    if not candidates:
        return SuppressionResult(
            should_suppress=True,
            reason="no_compliant_candidates",
            suggested_action="add_allowed_regions_or_hardware",
        )

    best = min(candidates, key=lambda c: c.score)
    if best.confidence < threshold:
        return SuppressionResult(
            should_suppress=True,
            reason="no_model_identified",
            suggested_action="classify_workload",
        )

    return SuppressionResult(should_suppress=False, reason="", suggested_action="")
