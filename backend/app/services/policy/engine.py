"""Policy CRUD, optimizer integration helpers, dry-run, and post-run evaluation (§5.7)."""
import uuid
from datetime import UTC, datetime

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import OperationalMode
from app.core.exceptions import NotFoundError, TenantIsolationError
from app.models.policy import Policy, PolicyEvaluation
from app.models.tenant import Tenant
from app.models.workload import Workload, WorkloadRun
from app.schemas.policy import PolicyCreate, PolicyUpdate
from app.services.optimizer.solvers.brute_force import CandidateSolution
from app.services.policy.dsl import parse_rules
from app.services.policy.evaluator import MetricsDict, evaluate_policy_against_metrics

log = structlog.get_logger()

_MODE_RANK: dict[str, int] = {
    OperationalMode.SHADOW: 0,
    OperationalMode.ADVISORY: 1,
    OperationalMode.GATED: 2,
    OperationalMode.AUTONOMOUS: 3,
}


# ── CRUD ──────────────────────────────────────────────────────────────────────

async def create_policy(data: PolicyCreate, tenant: Tenant, db: AsyncSession) -> Policy:
    parse_rules(data.rules)  # validate DSL before persisting; raises ValidationError on bad input
    policy = Policy(
        tenant_id=tenant.id,
        name=data.name,
        enabled=data.enabled,
        rules=data.rules,
        enforcement_mode=data.enforcement_mode,
        workload_class_scope=[wc.value for wc in data.workload_class_scope]
        if data.workload_class_scope
        else None,
    )
    db.add(policy)
    await db.flush()
    await db.refresh(policy)
    return policy


async def get_policy(policy_id: uuid.UUID, tenant_id: uuid.UUID, db: AsyncSession) -> Policy:
    result = await db.execute(select(Policy).where(Policy.id == policy_id))
    policy = result.scalar_one_or_none()
    if policy is None:
        raise NotFoundError(f"Policy {policy_id} not found")
    if policy.tenant_id != tenant_id:
        raise TenantIsolationError(f"Policy {policy_id} belongs to a different tenant")
    return policy


async def list_policies(tenant_id: uuid.UUID, db: AsyncSession) -> list[Policy]:
    result = await db.execute(select(Policy).where(Policy.tenant_id == tenant_id))
    return list(result.scalars().all())


async def update_policy(
    policy_id: uuid.UUID,
    data: PolicyUpdate,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> Policy:
    policy = await get_policy(policy_id, tenant_id, db)
    if data.name is not None:
        policy.name = data.name
    if data.enabled is not None:
        policy.enabled = data.enabled
    if data.rules is not None:
        parse_rules(data.rules)
        policy.rules = data.rules
    if data.enforcement_mode is not None:
        policy.enforcement_mode = data.enforcement_mode
    if data.workload_class_scope is not None:
        policy.workload_class_scope = [wc.value for wc in data.workload_class_scope]
    await db.flush()
    await db.refresh(policy)
    return policy


async def delete_policy(policy_id: uuid.UUID, tenant_id: uuid.UUID, db: AsyncSession) -> None:
    policy = await get_policy(policy_id, tenant_id, db)
    await db.delete(policy)


# ── Optimizer integration ─────────────────────────────────────────────────────

async def load_active_policies(tenant: Tenant, db: AsyncSession) -> list[Policy]:
    """Fetch enabled policies whose enforcement_mode rank <= tenant's current mode rank."""
    tenant_rank = _MODE_RANK.get(str(tenant.operational_mode), 0)
    result = await db.execute(
        select(Policy).where(
            Policy.tenant_id == tenant.id,
            Policy.enabled.is_(True),
        )
    )
    all_enabled = list(result.scalars().all())
    return [p for p in all_enabled if _MODE_RANK.get(str(p.enforcement_mode), 0) <= tenant_rank]


def candidate_metrics(c: CandidateSolution) -> MetricsDict:
    return {
        "gco2e_kg": c.co2e_kg,
        "cost_usd": c.cost_usd,
        "egress_cost_usd": c.egress_cost_usd,
        "latency_ms": c.latency_ms,
        "confidence": c.confidence,
        "region": c.region_code,
        "grid_intensity_gco2_per_kwh": 0.0,  # MVP placeholder; wired in v2 with CarbonService
    }


def apply_hard_limit_filter(
    candidates: list[CandidateSolution],
    policies: list[Policy],
    workload_class: str,
) -> tuple[list[CandidateSolution], list[dict[str, object]]]:
    """Return (passing_candidates, violation_details)."""
    passing: list[CandidateSolution] = []
    all_violations: list[dict[str, object]] = []
    for c in candidates:
        metrics = candidate_metrics(c)
        blocked = False
        for policy in policies:
            result = evaluate_policy_against_metrics(policy, metrics, workload_class)
            if result.hard_violations:
                all_violations.extend(result.hard_violations)
                blocked = True
                break
        if not blocked:
            passing.append(c)
    return passing, all_violations


def apply_soft_preference_scores(
    candidates: list[CandidateSolution],
    policies: list[Policy],
    workload_class: str,
) -> list[CandidateSolution]:
    """Add soft penalty to each candidate's score, re-sort ascending (lower = better)."""
    for c in candidates:
        metrics = candidate_metrics(c)
        total_penalty = 0.0
        for policy in policies:
            result = evaluate_policy_against_metrics(policy, metrics, workload_class)
            total_penalty += result.soft_score_penalty
        c.score += min(total_penalty, 1.0)
    candidates.sort(key=lambda x: x.score)
    return candidates


# ── Post-run evaluation ───────────────────────────────────────────────────────

def run_metrics(run: WorkloadRun) -> MetricsDict:
    return {
        "gco2e_kg": run.actual_co2e_kg or 0.0,
        "cost_usd": run.actual_cost_usd or 0.0,
        "egress_cost_usd": run.actual_egress_cost_usd or 0.0,
        "latency_ms": run.actual_latency_ms or 0.0,
        "confidence": 1.0,  # actuals have implicit confidence = 1
        "region": run.region or "",
        "grid_intensity_gco2_per_kwh": 0.0,
    }


async def evaluate_run_against_policies(
    run: WorkloadRun,
    workload: Workload,
    db: AsyncSession,
) -> list[PolicyEvaluation]:
    """Load active policies for tenant, evaluate each against actual run metrics, persist."""
    tenant_result = await db.execute(select(Tenant).where(Tenant.id == workload.tenant_id))
    tenant = tenant_result.scalar_one_or_none()
    if tenant is None:
        log.warning("policy_worker_tenant_not_found", workload_id=workload.id)
        return []

    policies = await load_active_policies(tenant, db)
    metrics = run_metrics(run)
    evaluations: list[PolicyEvaluation] = []

    for policy in policies:
        check = evaluate_policy_against_metrics(policy, metrics, workload.workload_class)
        evaluation = PolicyEvaluation(
            tenant_id=workload.tenant_id,
            workload_id=workload.id,
            policy_id=policy.id,
            result=check.result.value,
            details={
                "hard_violations": check.hard_violations,
                "soft_score_penalty": check.soft_score_penalty,
                "rule_name_hits": check.rule_name_hits,
            },
            evaluated_at=datetime.now(UTC),
        )
        db.add(evaluation)
        evaluations.append(evaluation)

    log.info(
        "policy_run_evaluated",
        workload_id=workload.id,
        run_id=run.id,
        policy_count=len(policies),
        evaluation_count=len(evaluations),
    )
    return evaluations


# ── Dry-run ───────────────────────────────────────────────────────────────────

async def dry_run_policy(
    policy: Policy,
    db: AsyncSession,
    limit: int = 50,
) -> dict[str, object]:
    """Evaluate policy against last `limit` completed WorkloadRun rows. No writes."""
    from app.core.enums import PolicyResult

    runs_result = await db.execute(
        select(WorkloadRun, Workload)
        .join(Workload, WorkloadRun.workload_id == Workload.id)
        .where(
            WorkloadRun.tenant_id == policy.tenant_id,
            WorkloadRun.actual_co2e_kg.is_not(None),
        )
        .order_by(WorkloadRun.started_at.desc())
        .limit(limit)
    )
    rows = list(runs_result.all())

    pass_count = 0
    soft_count = 0
    hard_count = 0
    examples: list[dict[str, object]] = []

    for run, workload in rows:
        metrics = run_metrics(run)
        check = evaluate_policy_against_metrics(policy, metrics, workload.workload_class)
        if check.result == PolicyResult.PASS_:
            pass_count += 1
        elif check.result == PolicyResult.SOFT_VIOLATION:
            soft_count += 1
        else:
            hard_count += 1
            if len(examples) < 5:
                examples.append(
                    {
                        "run_id": str(run.id),
                        "workload_class": workload.workload_class,
                        "violations": check.hard_violations,
                    }
                )

    return {
        "total": len(rows),
        "pass_count": pass_count,
        "soft_violation_count": soft_count,
        "hard_violation_count": hard_count,
        "examples": examples,
    }
