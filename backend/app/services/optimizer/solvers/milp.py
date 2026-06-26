"""MILP portfolio solver for grouped workloads (§5.5 v2).

Co-located case only: all shards are assigned to the same (hardware, region) pair.
Uses PuLP with the default CBC solver (pure-Python, no external binary required for
small problem sizes — N hardware × M regions).

The non-co-located path raises NotImplementedError; this is documented in the
WORKLOAD_GROUPS_PROMPT.md as an explicit stretch goal for a future build.
"""
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

import pulp
import structlog

from app.models.carbon import Region
from app.models.catalog import Hardware
from app.models.workload import Workload
from app.models.workload_group import WorkloadGroup
from app.services.optimizer.locality import (
    compute_egress_cost,
    compute_locality_penalty,
    is_region_compliant,
)
from app.services.optimizer.scoring import ObjectiveWeights, normalize_metric

log = structlog.get_logger()

_COST_PER_KWH_USD = 0.10
_UTIL_HEURISTIC = 0.70

_CLASS_UTILIZATION: dict[str, float] = {
    "latency_critical_inference": 0.90,
    "background_inference":       0.60,
    "training":                   0.88,
    "fine_tuning":                0.78,
    "eval_experiment":            0.65,
}


@dataclass
class GroupCandidate:
    """A candidate (hardware, region) assignment for the entire group."""

    hardware_id: uuid.UUID
    hardware_model: str
    region_code: str
    total_energy_kwh: float
    total_co2e_kg: float
    total_cost_usd: float
    total_egress_cost_usd: float
    # latency = max shard latency (the longest shard determines group latency)
    max_latency_ms: float
    confidence: float          # min confidence across all shards
    locality_penalty: float    # shared — same region for all shards
    score: float = field(default=0.0)
    per_shard_breakdown: list[dict[str, object]] = field(default_factory=list)


@dataclass
class GroupSolveResult:
    best: GroupCandidate | None
    alternatives: list[GroupCandidate]
    infeasible_reason: str | None = None

    @property
    def is_feasible(self) -> bool:
        return self.best is not None


def _shard_egress_rates(shard: Workload, all_regions: list[Region]) -> dict[str, float]:
    source = next((r for r in all_regions if r.code == shard.data_location), None)
    if source is None:
        return {}
    return {k: float(v) for k, v in source.egress_cost_per_gb.items()}  # type: ignore[arg-type]


def _intersect_allowed_regions(shards: list[Workload]) -> set[str] | None:
    """Return the intersection of all shards' allowed_regions.

    An empty allowed_regions list on a shard means 'any region is ok' for that shard.
    Returns None if any shard has no restriction (intersection is unconstrained).
    """
    constrained = [set(s.allowed_regions) for s in shards if s.allowed_regions]
    if not constrained:
        return None  # all shards are unconstrained
    result = constrained[0]
    for s in constrained[1:]:
        result = result & s
    return result


def _compute_group_candidate(
    hw: Hardware,
    region: Region,
    shards: list[Workload],
    shard_egress_rates: list[dict[str, float]],
    carbon_gco2_per_kwh: float,
    shard_confidences: list[float],
) -> GroupCandidate:
    """Compute aggregated metrics for assigning all shards to this (hw, region)."""
    total_energy = 0.0
    total_co2e = 0.0
    total_cost = 0.0
    total_egress = 0.0
    max_latency = 0.0
    breakdown: list[dict[str, object]] = []

    for i, shard in enumerate(shards):
        workload_class = str(shard.workload_class)
        utilization = _CLASS_UTILIZATION.get(workload_class, _UTIL_HEURISTIC)
        duration_h = float(shard.submitted_config.get("estimated_duration_hours") or 1.0)  # type: ignore[arg-type]

        energy_kwh = (hw.tdp_watts * utilization * duration_h) / 1000.0
        co2e_kg = energy_kwh * carbon_gco2_per_kwh / 1000.0
        cost_usd = energy_kwh * _COST_PER_KWH_USD
        egress = compute_egress_cost(
            shard.data_location,
            region.code,
            shard.data_size_gb,
            shard_egress_rates[i],
        )
        latency_ms = duration_h * 3_600_000.0

        total_energy += energy_kwh
        total_co2e += co2e_kg
        total_cost += cost_usd
        total_egress += egress
        max_latency = max(max_latency, latency_ms)

        breakdown.append(
            {
                "shard_index": shard.shard_index,
                "energy_kwh": energy_kwh,
                "co2e_kg": co2e_kg,
                "cost_usd": cost_usd,
                "egress_cost_usd": egress,
                "latency_ms": latency_ms,
                "confidence": shard_confidences[i],
            }
        )

    # Co-location: all shards share the same region — locality penalty is per-group.
    locality_pen = compute_locality_penalty(shards[0].data_location, region.code)
    # If shards have different data_location, use worst-case (any shard not co-located).
    for s in shards[1:]:
        if compute_locality_penalty(s.data_location, region.code) > 0:
            locality_pen = 1.0
            break

    return GroupCandidate(
        hardware_id=hw.id,
        hardware_model=f"{hw.vendor} {hw.model}",
        region_code=region.code,
        total_energy_kwh=total_energy,
        total_co2e_kg=total_co2e,
        total_cost_usd=total_cost,
        total_egress_cost_usd=total_egress,
        max_latency_ms=max_latency,
        confidence=min(shard_confidences),
        locality_penalty=locality_pen,
        per_shard_breakdown=breakdown,
    )


def solve_group(
    group: WorkloadGroup,
    shards: list[Workload],
    all_hardware: list[Hardware],
    all_regions: list[Region],
    weights: ObjectiveWeights,
    carbon_gco2_per_kwh: float = 380.0,
    tenant_confidence_threshold: float = 0.5,
    shard_confidences: list[float] | None = None,
) -> GroupSolveResult:
    """Jointly optimize all shards in a group via a co-located MILP formulation.

    For the co-located case the problem collapses to selecting one (hardware, region)
    pair for the group. PuLP enforces SLA constraints declaratively and reports
    INFEASIBLE cleanly if no valid assignment exists.

    `shard_confidences` must be provided by the caller (from WorkloadProfile records).
    If omitted, a uniform fallback confidence of 0.3 is used for all shards.
    """
    if not group.co_location_required:
        raise NotImplementedError(
            "co_location_required=False (independent per-shard placement) is not yet "
            "implemented. Submit with co_location_required=True."
        )

    _t0 = time.perf_counter()
    log.info("milp_solver_start", group_id=group.id, shard_count=len(shards))

    if shard_confidences is None:
        shard_confidences = [0.3] * len(shards)

    group_confidence = min(shard_confidences)
    if group_confidence < tenant_confidence_threshold:
        log.info(
            "milp_solver_suppressed_low_confidence",
            group_id=group.id,
            group_confidence=group_confidence,
            threshold=tenant_confidence_threshold,
        )
        # Identify the worst shard for the DataRequest message.
        worst_idx = int(shard_confidences.index(min(shard_confidences)))
        return GroupSolveResult(
            best=None,
            alternatives=[],
            infeasible_reason=(
                f"group_confidence_too_low: shard {worst_idx} confidence "
                f"{shard_confidences[worst_idx]:.2f} < threshold {tenant_confidence_threshold:.2f}"
            ),
        )

    # Build allowed region set: intersection across all shards.
    # allowed_set is None when every shard is unconstrained (any region ok).
    allowed_set = _intersect_allowed_regions(shards)
    allowed_list = list(allowed_set) if allowed_set is not None else []
    compliant_regions = [
        r
        for r in all_regions
        if (allowed_set is None or r.code in allowed_set)
        and is_region_compliant(r.code, allowed_list)
    ]

    if not compliant_regions:
        return GroupSolveResult(
            best=None,
            alternatives=[],
            infeasible_reason=(
                "group_infeasible: no region satisfies the intersection of all shards' "
                "allowed_regions constraints"
            ),
        )

    # Pre-compute egress rates per shard once.
    egress_rates = [_shard_egress_rates(s, all_regions) for s in shards]

    # Build the full candidate matrix.
    candidates: list[GroupCandidate] = []
    for hw in all_hardware:
        for region in compliant_regions:
            cand = _compute_group_candidate(
                hw, region, shards, egress_rates, carbon_gco2_per_kwh, shard_confidences
            )
            candidates.append(cand)

    if not candidates:
        return GroupSolveResult(
            best=None,
            alternatives=[],
            infeasible_reason="group_infeasible: no hardware or region candidates available",
        )

    # SLA filtering — pull out the shared SLA.
    sla = group.shared_sla or {}
    max_cost_sla: float | None = (
        float(sla["max_cost_usd"]) if sla.get("max_cost_usd") is not None else None  # type: ignore[arg-type]
    )
    max_latency_sla: float | None = (
        float(sla["max_latency_ms"]) if sla.get("max_latency_ms") is not None else None  # type: ignore[arg-type]
    )

    # -------------------------------------------------------------------
    # MILP formulation (co-located case)
    # x[i] ∈ {0,1}: select candidate i
    # sum(x) = 1
    # Objective: minimize sum_i x[i] * score[i]
    # Constraints:
    #   sum_i x[i] * total_cost[i] <= max_cost_sla  (if set)
    #   sum_i x[i] * max_latency[i] <= max_latency_sla  (if set)
    # -------------------------------------------------------------------
    n = len(candidates)
    costs = [c.total_cost_usd + c.total_egress_cost_usd for c in candidates]
    co2es = [c.total_co2e_kg for c in candidates]
    egress_totals = [c.total_egress_cost_usd for c in candidates]
    locality_pens = [c.locality_penalty for c in candidates]

    norm_costs = normalize_metric(costs)
    norm_co2es = normalize_metric(co2es)
    norm_egress = normalize_metric(egress_totals)

    scores = [
        weights.cost * nc + weights.carbon * nco + weights.egress * ne + weights.locality * lp
        for nc, nco, ne, lp in zip(norm_costs, norm_co2es, norm_egress, locality_pens)
    ]
    for cand, s in zip(candidates, scores):
        cand.score = s

    prob = pulp.LpProblem("group_optimization", pulp.LpMinimize)
    x: list[Any] = [prob.add_variable(f"x_{i}", cat="Binary") for i in range(n)]

    # Objective
    prob += pulp.lpSum(x[i] * scores[i] for i in range(n))

    # Exactly one candidate selected
    prob += pulp.lpSum(x) == 1, "select_one"

    # SLA constraints
    if max_cost_sla is not None:
        prob += (
            pulp.lpSum(
                x[i] * (candidates[i].total_cost_usd + candidates[i].total_egress_cost_usd)
                for i in range(n)
            )
            <= max_cost_sla,
            "max_cost",
        )
    if max_latency_sla is not None:
        prob += (
            pulp.lpSum(x[i] * candidates[i].max_latency_ms for i in range(n))
            <= max_latency_sla,
            "max_latency",
        )

    # Pick the first actually-available solver (suppressing stdout).
    # PULP_CBC_CMD ships bundled with PuLP and is always present.
    available = pulp.listSolvers(onlyAvailable=True)
    solver_name = available[0] if available else "PULP_CBC_CMD"
    prob.solve(pulp.getSolver(solver_name, msg=0))

    elapsed = time.perf_counter() - _t0
    log.info(
        "milp_solver_done",
        group_id=group.id,
        status=pulp.LpStatus[prob.status],
        elapsed_s=round(elapsed, 4),
    )

    # pulp.constants.LpStatusOptimal == 1
    if prob.status != pulp.constants.LpStatusOptimal:
        # Determine which constraint caused infeasibility for a useful DataRequest message.
        reason = "group_infeasible"
        if max_cost_sla is not None:
            min_total_cost = min(
                c.total_cost_usd + c.total_egress_cost_usd for c in candidates
            )
            if min_total_cost > max_cost_sla:
                reason = (
                    f"group_infeasible: cheapest option (${min_total_cost:.2f}) "
                    f"exceeds shared_sla.max_cost_usd (${max_cost_sla:.2f})"
                )
        if max_latency_sla is not None:
            min_latency = min(c.max_latency_ms for c in candidates)
            if min_latency > max_latency_sla:
                reason = (
                    f"group_infeasible: shortest latency ({min_latency:.0f}ms) "
                    f"exceeds shared_sla.max_latency_ms ({max_latency_sla:.0f}ms)"
                )
        return GroupSolveResult(best=None, alternatives=[], infeasible_reason=reason)

    # Extract selected candidate
    selected_idx = next(i for i in range(n) if pulp.value(x[i]) > 0.5)
    best = candidates[selected_idx]

    # Build alternatives: top-2 non-selected by score, still SLA-compliant
    feasible_rest = sorted(
        (
            c
            for j, c in enumerate(candidates)
            if j != selected_idx
            and (max_cost_sla is None
                 or (c.total_cost_usd + c.total_egress_cost_usd) <= max_cost_sla)
            and (max_latency_sla is None or c.max_latency_ms <= max_latency_sla)
        ),
        key=lambda c: c.score,
    )
    alternatives = feasible_rest[:2]

    return GroupSolveResult(best=best, alternatives=alternatives)
