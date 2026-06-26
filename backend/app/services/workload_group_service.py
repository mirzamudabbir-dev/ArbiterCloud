"""Group workload submission, MILP routing, and group lifecycle management."""
import uuid
from datetime import UTC, datetime

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.hardware.registry import HardwareRegistry
from app.core.enums import OperationalMode, WorkloadGroupStatus, WorkloadStatus
from app.core.exceptions import ModeViolationError, NotFoundError, TenantIsolationError
from app.models.audit import AuditLog
from app.models.carbon import Region
from app.models.catalog import Hardware
from app.models.recommendation import DataRequest
from app.models.tenant import Tenant
from app.models.workload import Workload, WorkloadProfile
from app.models.workload_group import GroupDataRequest, GroupRecommendation, WorkloadGroup
from app.schemas.workload_group import WorkloadGroupCreate, WorkloadGroupExecuteResponse
from app.services.optimizer.scoring import ObjectiveWeights
from app.services.optimizer.solvers.milp import GroupSolveResult, solve_group
from app.services.profiler import profile_workload

log = structlog.get_logger()

_DEFAULT_CARBON_GCO2_PER_KWH = 380.0


def _enqueue_group_optimizer(group_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    try:
        import redis
        from rq import Queue

        from app.config import Settings

        settings = Settings()
        conn = redis.Redis.from_url(settings.redis_url)
        q = Queue("optimizer", connection=conn)
        q.enqueue(
            "app.workers.optimizer_worker.optimize_group_job",
            str(group_id),
            str(tenant_id),
        )
        log.info("group_optimizer_job_enqueued", group_id=group_id, tenant_id=tenant_id)
    except Exception:
        log.warning("group_optimizer_enqueue_failed", group_id=group_id, tenant_id=tenant_id)


async def submit_workload_group(
    data: WorkloadGroupCreate,
    tenant: Tenant,
    db: AsyncSession,
    carbon_gco2_per_kwh: float = _DEFAULT_CARBON_GCO2_PER_KWH,
) -> tuple[WorkloadGroup, list[Workload], GroupDataRequest | None]:
    """Create a WorkloadGroup, profile all shards, and enqueue MILP optimization.

    Returns (group, shards, blocking_data_request | None).
    If any shard's confidence is below the tenant threshold, the group blocks on
    that shard and returns a GroupDataRequest instead of enqueuing.
    All operations run in the caller's transaction.
    """
    shard_specs = sorted(data.shards, key=lambda s: s.shard_index)
    if len(shard_specs) != len({s.shard_index for s in shard_specs}):
        from app.core.exceptions import CarbonPlatformError
        raise CarbonPlatformError("Duplicate shard_index values in group submission")

    group = WorkloadGroup(
        tenant_id=tenant.id,
        name=data.name,
        sharding_strategy=data.sharding_strategy.value,
        shard_count=len(shard_specs),
        co_location_required=data.co_location_required,
        shared_sla=data.shared_sla,
        status=WorkloadGroupStatus.COLLECTING.value,
    )
    db.add(group)
    await db.flush()

    log.info(
        "workload_group_created",
        group_id=group.id,
        tenant_id=tenant.id,
        shard_count=group.shard_count,
    )

    # Profile each shard in order; block on the first low-confidence shard.
    shards: list[Workload] = []
    for spec in shard_specs:
        shard_name = spec.name or f"{data.name}-shard-{spec.shard_index}"
        workload = Workload(
            tenant_id=tenant.id,
            name=shard_name,
            workload_class=spec.workload_class.value,
            model_id=spec.model_id,
            framework=spec.framework,
            status=WorkloadStatus.ANALYZING.value,
            submitted_config=spec.submitted_config,
            sla={},
            data_location=spec.data_location,
            data_size_gb=spec.data_size_gb,
            allowed_regions=spec.allowed_regions,
            meta=spec.meta,
            group_id=group.id,
            shard_index=spec.shard_index,
        )
        db.add(workload)
        await db.flush()
        shards.append(workload)

        profile = await profile_workload(workload, db, carbon_gco2_per_kwh)

        if profile.confidence < float(tenant.confidence_threshold):
            workload.status = WorkloadStatus.DATA_REQUESTED.value
            group.status = WorkloadGroupStatus.DATA_REQUESTED.value

            # Persist the low-confidence shard's DataRequest for visibility.
            shard_dr = DataRequest(
                tenant_id=tenant.id,
                workload_id=workload.id,
                reason="low_confidence",
                suggested_action="run_calibration",
                blocking_recommendation=True,
            )
            db.add(shard_dr)

            group_dr = GroupDataRequest(
                tenant_id=tenant.id,
                group_id=group.id,
                reason="low_confidence",
                suggested_action="run_calibration",
                blocking_shard_index=spec.shard_index,
                details={
                    "shard_id": str(workload.id),
                    "confidence": profile.confidence,
                    "threshold": float(tenant.confidence_threshold),
                },
            )
            db.add(group_dr)
            log.info(
                "group_data_request_issued",
                group_id=group.id,
                shard_index=spec.shard_index,
                confidence=profile.confidence,
            )
            return group, shards, group_dr

        db.add(profile)
        workload.status = WorkloadStatus.READY.value

    # All shards profiled successfully — compute group_confidence and enqueue.
    shard_profiles = await _load_shard_profiles(
        [s.id for s in shards], db
    )
    confidences = [float(p.confidence) for p in shard_profiles]
    group.group_confidence = min(confidences)
    group.status = WorkloadGroupStatus.READY.value

    log.info(
        "workload_group_ready",
        group_id=group.id,
        group_confidence=group.group_confidence,
    )
    _enqueue_group_optimizer(group.id, tenant.id)
    return group, shards, None


async def _load_shard_profiles(
    workload_ids: list[uuid.UUID],
    db: AsyncSession,
) -> list[WorkloadProfile]:
    result = await db.execute(
        select(WorkloadProfile).where(WorkloadProfile.workload_id.in_(workload_ids))
    )
    return list(result.scalars().all())


async def run_group_optimization(
    group_id: uuid.UUID,
    tenant_id: uuid.UUID,
    db: AsyncSession,
    carbon_gco2_per_kwh: float = _DEFAULT_CARBON_GCO2_PER_KWH,
    registry: HardwareRegistry | None = None,
) -> GroupRecommendation | GroupDataRequest:
    """Load group + shards, run MILP solver, and persist the result."""
    group = await _get_group(group_id, tenant_id, db)
    shards = await _get_group_shards(group_id, db)

    if not shards:
        raise NotFoundError(f"No shards found for group {group_id}")

    shard_profiles = await _load_shard_profiles([s.id for s in shards], db)
    profile_by_workload = {p.workload_id: p for p in shard_profiles}
    shard_confidences = [
        float(profile_by_workload[s.id].confidence)
        if s.id in profile_by_workload
        else 0.3
        for s in shards
    ]

    hw_result = await db.execute(select(Hardware))
    all_hardware = list(hw_result.scalars().all())

    region_result = await db.execute(select(Region))
    all_regions = list(region_result.scalars().all())

    # Load per-tenant weights from group's tenant settings.
    tenant_result = await db.get(Tenant, tenant_id)
    if tenant_result is None:
        raise NotFoundError(f"Tenant {tenant_id} not found")
    tenant = tenant_result
    raw = tenant.settings.get("optimizer_weights", {}) if isinstance(tenant.settings, dict) else {}
    if not isinstance(raw, dict):
        raw = {}
    weights = ObjectiveWeights(
        cost=float(raw.get("cost", 0.4)),
        carbon=float(raw.get("carbon", 0.3)),
        egress=float(raw.get("egress", 0.2)),
        locality=float(raw.get("locality", 0.1)),
    )

    group.status = WorkloadGroupStatus.OPTIMIZING.value
    await db.flush()

    result: GroupSolveResult = solve_group(
        group=group,
        shards=shards,
        all_hardware=all_hardware,
        all_regions=all_regions,
        weights=weights,
        carbon_gco2_per_kwh=carbon_gco2_per_kwh,
        tenant_confidence_threshold=float(tenant.confidence_threshold),
        shard_confidences=shard_confidences,
    )

    if not result.is_feasible:
        group.status = WorkloadGroupStatus.DATA_REQUESTED.value
        reason = result.infeasible_reason or "group_infeasible"
        suggested = (
            "review_sla_constraints"
            if "infeasible" in reason
            else "run_calibration"
        )
        group_dr = GroupDataRequest(
            tenant_id=tenant_id,
            group_id=group_id,
            reason=reason,
            suggested_action=suggested,
            blocking_shard_index=None,
            details={"infeasible_reason": reason},
        )
        db.add(group_dr)
        log.warning(
            "group_optimization_infeasible",
            group_id=group_id,
            reason=reason,
        )
        return group_dr

    best = result.best
    assert best is not None  # narrowing — is_feasible guarantees this

    # Build naive baseline: sum of what each shard would cost under its submitted config.
    naive_baseline = _build_naive_baseline(shards, shard_profiles)

    naive_cost = naive_baseline.get("total_cost_usd", best.total_cost_usd)
    naive_co2e = naive_baseline.get("total_co2e_kg", best.total_co2e_kg)
    cost_saved = float(naive_cost) - best.total_cost_usd  # type: ignore[arg-type]
    co2e_saved = float(naive_co2e) - best.total_co2e_kg  # type: ignore[arg-type]
    explanation = (
        f"All {len(shards)} shards co-located on {best.hardware_model} in "
        f"{best.region_code}. Total predicted savings: "
        f"${max(0.0, cost_saved):.2f} cost, "
        f"{max(0.0, co2e_saved):.3f} kg CO₂e vs. naive default. "
        f"Confidence: {best.confidence:.2f}. "
        f"Co-location enforced: all shards share the same hardware and region."
    )

    counterfactuals: dict[str, object] = {
        "alternatives": [
            {
                "rank": i + 2,
                "hardware_model": alt.hardware_model,
                "region": alt.region_code,
                "predicted_total_cost_usd": alt.total_cost_usd,
                "predicted_total_co2e_kg": alt.total_co2e_kg,
                "predicted_total_egress_cost_usd": alt.total_egress_cost_usd,
                "confidence": alt.confidence,
            }
            for i, alt in enumerate(result.alternatives)
        ]
    }

    group_rec = GroupRecommendation(
        tenant_id=tenant_id,
        group_id=group_id,
        config={
            "hardware_id": str(best.hardware_id),
            "hardware_model": best.hardware_model,
            "region": best.region_code,
        },
        per_shard_configs=None,
        predicted_total_cost_usd=best.total_cost_usd,
        predicted_total_co2e_kg=best.total_co2e_kg,
        predicted_total_egress_cost_usd=best.total_egress_cost_usd,
        confidence=best.confidence,
        explanation=explanation,
        naive_default_baseline=naive_baseline,
        counterfactual_alternatives=counterfactuals,
        generated_at=datetime.now(UTC),
    )
    db.add(group_rec)
    group.status = WorkloadGroupStatus.RECOMMENDED.value
    group.group_confidence = best.confidence

    log.info(
        "group_recommendation_created",
        group_id=group_id,
        tenant_id=tenant_id,
        region=best.region_code,
        hardware=best.hardware_model,
        confidence=best.confidence,
    )
    return group_rec


def _build_naive_baseline(
    shards: list[Workload],
    profiles: list[WorkloadProfile],
) -> dict[str, object]:
    profile_map = {p.workload_id: p for p in profiles}
    total_cost = sum(
        float(profile_map[s.id].estimated_cost_usd)
        for s in shards
        if s.id in profile_map
    )
    total_co2e = sum(
        float(profile_map[s.id].estimated_co2e_kg)
        for s in shards
        if s.id in profile_map
    )
    total_egress = sum(
        float(profile_map[s.id].estimated_egress_cost_usd)
        for s in shards
        if s.id in profile_map
    )
    return {
        "total_cost_usd": total_cost,
        "total_co2e_kg": total_co2e,
        "total_egress_cost_usd": total_egress,
        "shard_count": len(shards),
        "note": "sum of independent per-shard profiler estimates",
    }


async def _get_group(
    group_id: uuid.UUID,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> WorkloadGroup:
    result = await db.execute(
        select(WorkloadGroup).where(WorkloadGroup.id == group_id)
    )
    group = result.scalar_one_or_none()
    if group is None:
        raise NotFoundError(f"WorkloadGroup {group_id} not found")
    if group.tenant_id != tenant_id:
        raise TenantIsolationError("Cross-tenant access denied")
    return group


async def _get_group_shards(
    group_id: uuid.UUID,
    db: AsyncSession,
) -> list[Workload]:
    result = await db.execute(
        select(Workload)
        .where(Workload.group_id == group_id)
        .order_by(Workload.shard_index)
    )
    return list(result.scalars().all())


async def get_group_with_shards(
    group_id: uuid.UUID,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> tuple[WorkloadGroup, list[Workload]]:
    group = await _get_group(group_id, tenant_id, db)
    shards = await _get_group_shards(group_id, db)
    return group, shards


async def get_group_recommendation_response(
    group_id: uuid.UUID,
    db: AsyncSession,
) -> GroupRecommendation | GroupDataRequest | None:
    rec_result = await db.execute(
        select(GroupRecommendation).where(GroupRecommendation.group_id == group_id)
    )
    rec = rec_result.scalar_one_or_none()
    if rec is not None:
        return rec

    dr_result = await db.execute(
        select(GroupDataRequest).where(GroupDataRequest.group_id == group_id)
    )
    return dr_result.scalar_one_or_none()


async def list_workload_groups(
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> list[WorkloadGroup]:
    result = await db.execute(
        select(WorkloadGroup)
        .where(WorkloadGroup.tenant_id == tenant_id)
        .order_by(WorkloadGroup.created_at.desc())
    )
    return list(result.scalars().all())


async def cancel_workload_group(
    group_id: uuid.UUID,
    tenant_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    group = await _get_group(group_id, tenant_id, db)
    # OPTIMIZING is intentionally excluded: the MILP solver runs synchronously inside
    # the worker and cannot be interrupted mid-solve. The group will transition to
    # RECOMMENDED or DATA_REQUESTED once the worker finishes; if the worker crashes
    # it must be recovered via re-enqueue, not cancel.
    cancellable = {
        WorkloadGroupStatus.COLLECTING.value,
        WorkloadGroupStatus.READY.value,
        WorkloadGroupStatus.DATA_REQUESTED.value,
    }
    if group.status not in cancellable:
        from app.core.exceptions import CarbonPlatformError
        raise CarbonPlatformError(
            f"WorkloadGroup {group_id} cannot be cancelled in status '{group.status}'"
        )
    group.status = WorkloadGroupStatus.CANCELLED.value
    log.info("workload_group_cancelled", group_id=group_id, tenant_id=tenant_id)


async def apply_group_recommendation(
    group_id: uuid.UUID,
    tenant: Tenant,
    db: AsyncSession,
) -> WorkloadGroupExecuteResponse:
    group = await _get_group(group_id, tenant.id, db)

    if group.status != WorkloadGroupStatus.RECOMMENDED.value:
        raise NotFoundError(
            f"No recommendation available for group {group_id} (status: {group.status})"
        )
    if tenant.operational_mode == OperationalMode.SHADOW.value:
        raise ModeViolationError("shadow mode: apply is read-only")

    rec_result = await db.execute(
        select(GroupRecommendation).where(GroupRecommendation.group_id == group_id)
    )
    rec = rec_result.scalar_one_or_none()
    if rec is None:
        raise NotFoundError(f"GroupRecommendation not found for group {group_id}")

    group.status = WorkloadGroupStatus.RUNNING.value
    applied_at = datetime.now(UTC)

    db.add(
        AuditLog(
            tenant_id=tenant.id,
            action="group_recommendation.applied",
            resource_type="workload_group",
            resource_id=group_id,
            payload={
                "group_recommendation_id": str(rec.id),
                "mode": str(tenant.operational_mode),
                "hardware_model": rec.config.get("hardware_model"),
                "region": rec.config.get("region"),
            },
        )
    )

    log.info(
        "group_recommendation_applied",
        group_id=group_id,
        group_recommendation_id=rec.id,
        tenant_id=tenant.id,
        mode=tenant.operational_mode,
    )
    return WorkloadGroupExecuteResponse(
        group_id=group.id,
        group_recommendation_id=rec.id,
        applied_at=applied_at,
        mode=str(tenant.operational_mode),
    )
