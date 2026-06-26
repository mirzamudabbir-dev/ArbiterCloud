"""Optimization engine: orchestrates solve → suppress → persist (§5.5).

Single-workload path: brute_force_solve (unchanged from MVP).
Group path: MILP portfolio solver via run_group_optimization in workload_group_service.
"""
from datetime import UTC, datetime

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.hardware.registry import HardwareRegistry
from app.core.enums import WorkloadStatus
from app.core.metrics import recommendations_generated_total, recommendations_suppressed_total
from app.models.recommendation import DataRequest, Recommendation
from app.models.tenant import Tenant
from app.models.workload import Workload, WorkloadProfile
from app.services.optimizer.confidence import check_equivalence_suppression, check_suppression
from app.services.optimizer.equivalence import is_unidentified_workload
from app.services.optimizer.scoring import ObjectiveWeights
from app.services.optimizer.solvers.brute_force import CandidateSolution, brute_force_solve
from app.services.policy.engine import (
    apply_hard_limit_filter,
    apply_soft_preference_scores,
    load_active_policies,
)

log = structlog.get_logger()


def _load_weights(tenant_settings: dict[str, object]) -> ObjectiveWeights:
    raw = tenant_settings.get("optimizer_weights", {})
    if not isinstance(raw, dict):
        raw = {}
    return ObjectiveWeights(
        cost=float(raw.get("cost", 0.4)),
        carbon=float(raw.get("carbon", 0.3)),
        egress=float(raw.get("egress", 0.2)),
        locality=float(raw.get("locality", 0.1)),
    )


def _candidate_config(c: CandidateSolution) -> dict[str, object]:
    return {
        "hardware_id": str(c.hardware_id),
        "region": c.region_code,
        "hardware_model": c.hardware_model,
        "node_type": c.node_type,
        "edge_node_id": c.edge_node_id,
        "profile_source": c.profile_source,
    }


def _build_explanation(best: CandidateSolution, baseline_cost: float, baseline_co2e: float) -> str:
    cost_savings = max(0.0, baseline_cost - best.cost_usd)
    co2e_savings = max(0.0, baseline_co2e - best.co2e_kg)
    return (
        f"Run on {best.hardware_model} in {best.region_code}. "
        f"Estimated savings: ${cost_savings:.2f} cost, {co2e_savings:.3f} kg CO₂e "
        f"vs. submitted config. Confidence: {best.confidence:.2f}."
    )


async def run_optimization(
    workload: Workload,
    tenant: Tenant,
    db: AsyncSession,
    carbon_gco2_per_kwh: float = 380.0,
    registry: HardwareRegistry | None = None,
) -> Recommendation | DataRequest:
    """Run the optimizer for a workload and persist the result.

    Returns a Recommendation on success, or a DataRequest when suppression triggers.
    """
    weights = _load_weights(tenant.settings)
    is_unidentified = await is_unidentified_workload(workload.model_id, db)

    candidates = await brute_force_solve(
        workload,
        db,
        weights,
        carbon_gco2_per_kwh,
        registry=registry,
        is_unidentified=is_unidentified,
    )

    active_policies = await load_active_policies(tenant, db)
    if active_policies and candidates:
        candidates, policy_violations = apply_hard_limit_filter(
            candidates, active_policies, workload.workload_class
        )
        if not candidates:
            data_req = DataRequest(
                tenant_id=workload.tenant_id,
                workload_id=workload.id,
                reason="policy_hard_limit",
                suggested_action="review_policies",
                blocking_recommendation=True,
            )
            db.add(data_req)
            workload.status = WorkloadStatus.DATA_REQUESTED.value
            recommendations_suppressed_total.labels(
                tenant_id=str(workload.tenant_id),
                reason="policy_violation",
            ).inc()
            log.warning(
                "policy_hard_limit_blocked_all_candidates",
                workload_id=workload.id,
                violations=policy_violations,
            )
            return data_req
        candidates = apply_soft_preference_scores(
            candidates, active_policies, workload.workload_class
        )

    suppression = (
        check_equivalence_suppression(candidates, float(tenant.confidence_threshold))
        if is_unidentified
        else check_suppression(candidates, float(tenant.confidence_threshold))
    )

    if suppression.should_suppress:
        log.info(
            "optimizer_suppressed",
            workload_id=workload.id,
            tenant_id=workload.tenant_id,
            reason=suppression.reason,
        )
        recommendations_suppressed_total.labels(
            tenant_id=str(workload.tenant_id),
            reason="low_confidence",
        ).inc()
        data_req = DataRequest(
            tenant_id=workload.tenant_id,
            workload_id=workload.id,
            reason=suppression.reason,
            suggested_action=suppression.suggested_action,
            blocking_recommendation=True,
        )
        db.add(data_req)
        workload.status = WorkloadStatus.DATA_REQUESTED.value
        return data_req

    best = candidates[0]
    alternatives = candidates[1:3]

    profile_result = await db.execute(
        select(WorkloadProfile).where(WorkloadProfile.workload_id == workload.id)
    )
    profile = profile_result.scalar_one_or_none()

    naive_baseline: dict[str, object] = {"config": dict(workload.submitted_config)}
    if profile is not None:
        naive_baseline.update(
            {
                "predicted_co2e_kg": profile.estimated_co2e_kg,
                "predicted_cost_usd": profile.estimated_cost_usd,
                "predicted_egress_cost_usd": profile.estimated_egress_cost_usd,
                "predicted_energy_kwh": profile.estimated_energy_kwh,
                "confidence": profile.confidence,
                "source": profile.source,
            }
        )

    baseline_cost = float(profile.estimated_cost_usd) if profile is not None else best.cost_usd
    baseline_co2e = float(profile.estimated_co2e_kg) if profile is not None else best.co2e_kg

    counterfactuals: dict[str, object] = {
        "alternatives": [
            {
                "rank": i + 2,
                "config": _candidate_config(alt),
                "predicted_co2e_kg": alt.co2e_kg,
                "predicted_cost_usd": alt.cost_usd,
                "predicted_egress_cost_usd": alt.egress_cost_usd,
                "predicted_latency_ms": alt.latency_ms,
                "confidence": alt.confidence,
            }
            for i, alt in enumerate(alternatives)
        ]
    }

    rec = Recommendation(
        tenant_id=workload.tenant_id,
        workload_id=workload.id,
        rank=1,
        config=_candidate_config(best),
        predicted_co2e_kg=best.co2e_kg,
        predicted_cost_usd=best.cost_usd,
        predicted_egress_cost_usd=best.egress_cost_usd,
        predicted_latency_ms=best.latency_ms,
        confidence=best.confidence,
        explanation=_build_explanation(best, baseline_cost, baseline_co2e),
        naive_default_baseline=naive_baseline,
        counterfactual_alternatives=counterfactuals,
        generated_at=datetime.now(UTC),
    )
    db.add(rec)
    workload.status = WorkloadStatus.RECOMMENDATION_READY.value
    recommendations_generated_total.labels(
        tenant_id=str(workload.tenant_id),
        workload_class=str(workload.workload_class),
    ).inc()

    log.info(
        "optimizer_recommendation_created",
        workload_id=workload.id,
        tenant_id=workload.tenant_id,
        region=best.region_code,
        hardware=best.hardware_model,
        confidence=best.confidence,
    )
    return rec
