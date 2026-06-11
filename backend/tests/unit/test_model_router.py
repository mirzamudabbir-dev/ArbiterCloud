"""Unit tests for ModelRouter (Feature 2 — Intent-Aware Request Routing)."""
import types

from app.core.enums import WorkloadClass
from app.schemas.routing import IntentScore, RoutingDecision
from app.services.routing.intent_scorer import IntentScorer
from app.services.routing.model_router import ModelRouter
from app.services.routing.tier_config import DEFAULT_TIERS


def _make_workload(
    workload_class: WorkloadClass = WorkloadClass.BACKGROUND_INFERENCE,
    data_size_gb: float = 10.0,
    sla: dict | None = None,
) -> object:
    w = types.SimpleNamespace()
    w.workload_class = workload_class
    w.data_size_gb = data_size_gb
    w.sla = sla or {}
    return w


def _make_score(value: float) -> IntentScore:
    return IntentScore(
        value=value,
        signals={
            "token_estimate_signal": 0.5,
            "workload_class_weight": value,
            "sla_tightness": 0.0,
        },
        method="weighted_sum",
    )


# ---------------------------------------------------------------------------
# Basic routing
# ---------------------------------------------------------------------------


def test_router_returns_routing_decision() -> None:
    router = ModelRouter(tiers=DEFAULT_TIERS)
    result = router.route(_make_workload(), _make_score(0.2))  # type: ignore[arg-type]
    assert isinstance(result, RoutingDecision)


def test_simple_score_routes_to_simple_tier() -> None:
    router = ModelRouter(tiers=DEFAULT_TIERS)
    result = router.route(_make_workload(), _make_score(0.1))  # type: ignore[arg-type]
    assert result.tier == "simple"


def test_moderate_score_routes_to_moderate_tier() -> None:
    router = ModelRouter(tiers=DEFAULT_TIERS)
    result = router.route(_make_workload(), _make_score(0.5))  # type: ignore[arg-type]
    assert result.tier == "moderate"


def test_complex_score_routes_to_complex_tier() -> None:
    router = ModelRouter(tiers=DEFAULT_TIERS)
    result = router.route(_make_workload(), _make_score(0.9))  # type: ignore[arg-type]
    assert result.tier == "complex"


# ---------------------------------------------------------------------------
# SLA accuracy guard
# ---------------------------------------------------------------------------


def test_high_accuracy_sla_blocks_simple_tier() -> None:
    """sla.min_accuracy=0.99 must push routing away from simple tier."""
    router = ModelRouter(tiers=DEFAULT_TIERS)
    workload = _make_workload(sla={"min_accuracy": 0.99})
    result = router.route(workload, _make_score(0.1))  # type: ignore[arg-type]
    # simple tier has low accuracy ceiling; should be bumped to moderate/complex
    assert result.tier != "simple"


def test_no_accuracy_sla_allows_simple_tier() -> None:
    router = ModelRouter(tiers=DEFAULT_TIERS)
    workload = _make_workload(sla={})
    result = router.route(workload, _make_score(0.1))  # type: ignore[arg-type]
    assert result.tier == "simple"


# ---------------------------------------------------------------------------
# RoutingDecision fields
# ---------------------------------------------------------------------------


def test_routing_decision_has_all_fields() -> None:
    router = ModelRouter(tiers=DEFAULT_TIERS)
    result = router.route(_make_workload(), _make_score(0.5))  # type: ignore[arg-type]
    assert result.recommended_model_id is not None
    assert isinstance(result.rationale, str) and len(result.rationale) > 0
    assert isinstance(result.alternatives, list)
    assert result.score is not None


def test_alternatives_do_not_include_chosen_tier() -> None:
    router = ModelRouter(tiers=DEFAULT_TIERS)
    result = router.route(_make_workload(), _make_score(0.5))  # type: ignore[arg-type]
    alt_tiers = [a.get("tier") for a in result.alternatives]
    assert result.tier not in alt_tiers


# ---------------------------------------------------------------------------
# Round-trip: scorer → router
# ---------------------------------------------------------------------------


def test_scorer_to_router_pipeline() -> None:
    scorer = IntentScorer()
    router = ModelRouter(tiers=DEFAULT_TIERS)

    workload = _make_workload(WorkloadClass.TRAINING, data_size_gb=500.0)
    intent = scorer.score(workload)  # type: ignore[arg-type]
    decision = router.route(workload, intent)  # type: ignore[arg-type]

    assert 0.0 <= intent.value <= 1.0
    assert decision.tier in ("simple", "moderate", "complex")
    assert decision.recommended_model_id
