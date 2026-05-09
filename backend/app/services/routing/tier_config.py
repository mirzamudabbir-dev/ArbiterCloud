"""Model tier definitions and configuration (Feature 2).

Tiers are loaded from ARBITER_TIER_CONFIG (JSON env var) with fallback to
hardcoded defaults. Tenants may override via Tenant.settings["tier_overrides"].
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelTier:
    name: str
    min_complexity: float
    max_complexity: float
    model_ids: list[str]
    cost_weight: float
    min_accuracy_ceiling: float = 1.0


COMPLEXITY_THRESHOLDS: dict[str, float] = {
    "simple": 0.35,
    "moderate": 0.70,
}

DEFAULT_TIERS: list[ModelTier] = [
    ModelTier(
        name="simple",
        min_complexity=0.0,
        max_complexity=COMPLEXITY_THRESHOLDS["simple"],
        model_ids=["gpt-3.5-turbo", "claude-haiku-4-5", "gemini-flash-1.5"],
        cost_weight=0.2,
        min_accuracy_ceiling=0.90,
    ),
    ModelTier(
        name="moderate",
        min_complexity=COMPLEXITY_THRESHOLDS["simple"],
        max_complexity=COMPLEXITY_THRESHOLDS["moderate"],
        model_ids=["gpt-4o-mini", "claude-sonnet-4-6", "gemini-pro-1.5"],
        cost_weight=0.6,
        min_accuracy_ceiling=0.97,
    ),
    ModelTier(
        name="complex",
        min_complexity=COMPLEXITY_THRESHOLDS["moderate"],
        max_complexity=1.0,
        model_ids=["gpt-4o", "claude-opus-4-7", "gemini-ultra-1.5"],
        cost_weight=1.0,
        min_accuracy_ceiling=1.0,
    ),
]


def load_tiers(tenant_overrides: dict[str, object] | None = None) -> list[ModelTier]:
    """Return tiers from env config or hardcoded defaults, with optional tenant overrides."""
    raw = os.environ.get("ARBITER_TIER_CONFIG")
    tiers: list[ModelTier] = DEFAULT_TIERS

    if raw:
        try:
            parsed = json.loads(raw)
            tiers = [ModelTier(**t) for t in parsed]
        except Exception:
            tiers = DEFAULT_TIERS

    if tenant_overrides:
        overrides: list[dict[str, object]] = tenant_overrides.get("tier_overrides", [])  # type: ignore[assignment]
        if overrides:
            try:
                tiers = [ModelTier(**t) for t in overrides]  # type: ignore[arg-type]
            except Exception:
                pass

    return sorted(tiers, key=lambda t: t.min_complexity)
