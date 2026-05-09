"""Routes workloads to model tiers based on intent score and SLA (Feature 2)."""
from __future__ import annotations

import structlog

from app.schemas.routing import IntentScore, RoutingDecision
from app.services.routing.tier_config import ModelTier

log = structlog.get_logger(__name__)


class ModelRouter:
    def __init__(self, tiers: list[ModelTier]) -> None:
        self._tiers = sorted(tiers, key=lambda t: t.min_complexity)

    def route(self, workload: object, score: IntentScore) -> RoutingDecision:
        min_accuracy: float = float(
            (getattr(workload, "sla", None) or {}).get("min_accuracy", 0.0)
        )

        chosen = self._select_tier(score.value, min_accuracy)
        alternatives = self._build_alternatives(chosen, score.value, min_accuracy)

        rationale = (
            f"Complexity score {score.value:.2f} → tier '{chosen.name}'. "
            f"Model '{chosen.model_ids[0]}' satisfies accuracy SLA "
            f"(ceiling={chosen.min_accuracy_ceiling:.2f}, required={min_accuracy:.2f})."
        )

        log.info(
            "routing_decision",
            tier=chosen.name,
            score=score.value,
            recommended_model=chosen.model_ids[0],
            min_accuracy_required=min_accuracy,
        )

        return RoutingDecision(
            recommended_model_id=chosen.model_ids[0],
            tier=chosen.name,
            score=score,
            rationale=rationale,
            alternatives=alternatives,
        )

    def _select_tier(self, score_value: float, min_accuracy: float) -> ModelTier:
        candidates = [
            t for t in self._tiers
            if t.min_complexity <= score_value < t.max_complexity
            and t.min_accuracy_ceiling >= min_accuracy
        ]
        if not candidates:
            # SLA guard: escalate to the cheapest tier that satisfies accuracy
            capable = [t for t in self._tiers if t.min_accuracy_ceiling >= min_accuracy]
            if capable:
                return capable[0]
            # all tiers insufficient → pick most capable
            return self._tiers[-1]
        return candidates[0]

    def _build_alternatives(
        self, chosen: ModelTier, score_value: float, min_accuracy: float
    ) -> list[dict[str, object]]:
        alts: list[dict[str, object]] = []
        for tier in self._tiers:
            if tier.name == chosen.name:
                continue
            if tier.min_accuracy_ceiling < min_accuracy:
                continue
            alts.append(
                {
                    "tier": tier.name,
                    "model_id": tier.model_ids[0],
                    "cost_weight": tier.cost_weight,
                    "note": (
                        "higher cost" if tier.cost_weight > chosen.cost_weight else "lower cost"
                    ),
                }
            )
        return alts
